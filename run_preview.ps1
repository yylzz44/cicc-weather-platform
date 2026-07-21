# 中华财险重庆分公司气象风险日报本地预览脚本。
# 这个脚本由 run_preview.bat 调用，方便用户双击运行。

$ErrorActionPreference = "Stop"

# 设置控制台输出为 UTF-8，尽量避免中文提示乱码。
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

# 切换到脚本所在目录，确保双击时也能找到 generator、data、website 等目录。
Set-Location -LiteralPath $PSScriptRoot

function Wait-BeforeExit {
    # 普通双击时暂停窗口；自动化验证时可设置 CICC_SKIP_PAUSE=1 跳过暂停。
    if ($env:CICC_SKIP_PAUSE -ne "1") {
        Write-Host ""
        Read-Host "按回车键关闭此窗口"
    }
}

function Test-PythonCandidate {
    param(
        [string]$Candidate
    )

    # 真实运行 --version，避免把 WindowsApps 的空壳别名误判成可用 Python。
    try {
        $output = & $Candidate --version 2>&1
        if ($LASTEXITCODE -eq 0 -and (($output -join " ") -match "Python \d+\.\d+")) {
            return $true
        }
    }
    catch {
        return $false
    }

    return $false
}

function Find-PythonCommand {
    # 按优先级检测 PATH 中可用的 Python 启动命令。
    $commandCandidates = @("python", "py", "python3")

    foreach ($candidate in $commandCandidates) {
        $command = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($null -ne $command -and (Test-PythonCandidate $candidate)) {
            return $candidate
        }
    }

    # 如果 PATH 没修好，就检查几个明确的常见安装位置，避免要求用户手动改系统。
    $versionDirs = @("Python314", "Python313", "Python312", "Python311", "Python310", "Python39")
    $pathCandidates = @()

    foreach ($dir in $versionDirs) {
        $pathCandidates += Join-Path $env:LOCALAPPDATA "Programs\Python\$dir\python.exe"
        $pathCandidates += Join-Path $env:ProgramFiles "$dir\python.exe"
        if (${env:ProgramFiles(x86)}) {
            $pathCandidates += Join-Path ${env:ProgramFiles(x86)} "$dir\python.exe"
        }
    }

    $pathCandidates += Join-Path $env:LOCALAPPDATA "Programs\Python\Launcher\py.exe"

    foreach ($candidate in $pathCandidates) {
        if ((Test-Path -LiteralPath $candidate) -and (Test-PythonCandidate $candidate)) {
            return $candidate
        }
    }

    return $null
}

function Test-PreviewPortInUse {
    # 检查 8000 端口是否已经被本地程序监听。
    $connection = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
    return $null -ne $connection
}

function Show-PortOwner {
    # 显示占用 8000 端口的进程，方便用户关闭对应窗口或程序。
    $connections = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
    foreach ($connection in $connections) {
        $process = Get-Process -Id $connection.OwningProcess -ErrorAction SilentlyContinue
        $processName = if ($process) { $process.ProcessName } else { "未知进程" }
        Write-Host ("PID {0} - {1}" -f $connection.OwningProcess, $processName)
    }
}

try {
    Write-Host ""
    Write-Host "=========================================="
    Write-Host "中华财险重庆分公司气象风险日报本地预览"
    Write-Host "=========================================="
    Write-Host ""

    $pythonCommand = Find-PythonCommand

    if (-not $pythonCommand) {
        Write-Host "未检测到可直接使用的 Python 命令。"
        Write-Host ""
        Write-Host "请确认已经安装 Python，并且安装时勾选了 Add python.exe to PATH。"
        Write-Host "如果已经安装，请重新打开本窗口或重启电脑后再试。"
        Write-Host ""
        Write-Host "官方下载地址：https://www.python.org/downloads/windows/"
        Wait-BeforeExit
        exit 1
    }

    Write-Host "已检测到 Python 启动命令：$pythonCommand"
    & $pythonCommand --version
    Write-Host ""

    if (Test-PreviewPortInUse) {
        Write-Host "端口 8000 已经被占用，本地预览服务器无法启动。"
        Write-Host ""
        Write-Host "可能原因："
        Write-Host "1. 你已经打开过一次本地预览服务器。"
        Write-Host "2. 其他软件正在使用 8000 端口。"
        Write-Host ""
        Write-Host "当前占用 8000 端口的进程："
        Show-PortOwner
        Write-Host ""
        Write-Host "请先关闭占用端口的窗口或程序，然后重新双击 run_preview.bat。"
        Wait-BeforeExit
        exit 1
    }

    Write-Host "第一步：正在生成气象风险日报..."
    & $pythonCommand "generator\generate_report.py"
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "日报生成失败，请检查 data\mock_weather.json 是否为合法 JSON。"
        Wait-BeforeExit
        exit 1
    }

    Write-Host ""
    Write-Host "第二步：正在启动 website 本地网页服务器..."
    Write-Host "本地预览地址：http://localhost:8000/"
    Write-Host "如需停止服务器，请关闭新打开的“气象日报本地服务器”窗口。"
    Write-Host ""

    # 在新窗口中启动静态网页服务器，让用户可以看到服务器运行状态。
    $websiteDir = Join-Path $PSScriptRoot "website"
    # 如果 Python 是完整路径，传给 cmd.exe 时需要加引号。
    $serverPythonCommand = if (Test-Path -LiteralPath $pythonCommand) { "`"$pythonCommand`"" } else { $pythonCommand }
    $serverCommand = "cd /d `"$websiteDir`" && $serverPythonCommand -m http.server 8000"
    Start-Process -FilePath "cmd.exe" -ArgumentList @("/k", $serverCommand) -WindowStyle Normal

    # 等待服务器开始监听端口，避免浏览器打开过早。
    $serverReady = $false
    for ($i = 1; $i -le 10; $i++) {
        Start-Sleep -Seconds 1
        if (Test-PreviewPortInUse) {
            $serverReady = $true
            break
        }
    }

    if (-not $serverReady) {
        Write-Host "本地服务器没有按预期启动。"
        Write-Host "请查看新打开的“气象日报本地服务器”窗口中是否有错误信息。"
        Wait-BeforeExit
        exit 1
    }

    Write-Host "第三步：正在打开浏览器..."
    Start-Process "http://localhost:8000/"

    Write-Host ""
    Write-Host "已完成。浏览器应该已经打开本地预览网站。"
    Write-Host "如果网页没有显示，请确认“气象日报本地服务器”窗口没有报错。"
    Wait-BeforeExit
    exit 0
}
catch {
    # 捕获未预料的错误，并停留窗口给用户查看。
    Write-Host ""
    Write-Host "运行过程中出现错误："
    Write-Host $_.Exception.Message
    Wait-BeforeExit
    exit 1
}
