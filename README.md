# 中华财险重庆分公司气象风险日报自动生成平台

本项目使用 Python 将每日气象风险数据生成静态多页面网站，并通过 GitHub Actions 发布到 GitHub Pages。当前阶段仅用于开发测试和发布链路验证。

> 当前所有天气、预警、风险和区县指标均为模拟数据，不代表真实官方气象实况、预报或预警结论，也不作为公众出行、生产调度或理赔定责依据。

## 技术架构

- Python 3.12：数据校验、视图模型、HTML生成和发布前检查。
- HTML、CSS、JavaScript：静态页面、响应式布局、地图标记和趋势图。
- GitHub Actions：手动或定时生成测试站。
- GitHub Pages：托管完整 `website/` 目录。
- 无 React、Vue、Node、npm 和第三方 Python 依赖。

## 主要目录

```text
cicc-weather-platform/
  assets/              网站静态资源、品牌素材和地图资源
  config/              页面和主题配置
  data/                当前模拟日报及六种模拟情景
  docs/                数据接入和地图来源审计
  generator/           日报、情景预览和发布校验脚本
  template/            静态HTML模板
  website/             GitHub Pages发布目录
  .github/workflows/   自动生成和Pages部署工作流
```

## 页面结构

- `index.html`：今日总览
- `map.html`：重庆区县风险地图
- `risks.html`：预警风险研判
- `districts.html`：37区县精细天气
- `forecast.html`：未来天气趋势
- `guidance.html`：保险防灾指引
- `report.html`：当前完整日报
- `history.html`：历史日报索引
- `reports/YYYY/MM/DD/index.html`：历史完整日报

## 本地预览

Windows 用户可直接双击：

```text
run_preview.bat
```

脚本会读取 `data/mock_weather.json`、重新生成网站、启动本地服务器并打开浏览器。默认预览地址为 `http://localhost:8000/`。

也可以手动生成：

```bash
python generator/generate_report.py
```

生成后应通过本地 HTTP 服务器访问 `website/`，不要直接使用 `file:///` 打开页面。

## 情景预览

六种天气情景只用于内部视觉和数据驱动测试：

```bash
python generator/generate_scenario_previews.py
```

生成入口为 `website/scenario-previews/index.html`。该入口不出现在首页和主导航，也不写入历史日报索引；所有情景页均明确标注为开发测试模拟数据。测试站阶段建议保留它们，便于内部验收。

## 发布前校验

```bash
python generator/validate_publish.py
```

校验内容包括八个根页面、历史日报、核心资源、本地链接、Linux文件名大小写、37区县数据、`REPORT_DATA_JSON`、模拟数据提示、乱码和本地绝对路径。

## GitHub Pages测试发布

工作流文件为 `.github/workflows/daily-report.yml`，流程如下：

1. 在 Ubuntu Runner 中检出仓库并配置 Python 3.12。
2. 运行 `generator/generate_report.py`，使用当前模拟数据生成 `website/`。
3. 运行 `generator/validate_publish.py`，校验通过后才继续。
4. 上传完整 `website/`，包括 `.nojekyll`、地图、坐标、历史日报和静态资源。
5. 使用 GitHub Pages deployment artifact 发布测试站。

工作流支持 GitHub Actions 页面手动运行，也在每天 `00:20 UTC` 定时运行，约为北京时间 `08:20`。GitHub 定时任务可能因平台负载出现延迟。

测试阶段使用 GitHub 默认 Pages 地址，不创建 `website/CNAME`，也不绑定 `www.ciccq.cn`。工作流使用 GitHub 自动提供的 `GITHUB_TOKEN`，不需要配置自定义 Secret。

### 历史日报持久化说明

当前工作流只生成并部署 Pages artifact，不会把生成结果提交回仓库。它会保留仓库中已经提交的 `website/reports/`，并在本次构建产物中更新当天报告；但未来数据真正每日变化后，如需让每次 Actions 生成的新历史日报永久进入下一次构建，必须另行设计经过审核的持久化方案。测试阶段暂不自动回写仓库。

## 数据授权状态

项目尚未取得覆盖现行37区县、允许自动获取和公开再发布的正式气象数据权限。目前不抓取重庆市气象台、中国气象局、中国天气网或中央气象台网页，也不使用未经授权的API Key。正式数据接入前应完成数据产品、接口、缓存、加工和公开展示授权确认，详见 `docs/official-data-integration-plan.md`。

## 地图合规状态

当前地图采用重庆市标准地图服务的官方标准地图 JPG，风险标记是独立HTML叠加层，坐标和风险均为开发测试用途。正式对外发布前，仍需向重庆市规划和自然资源主管部门确认审图号展示、公开使用和叠加风险标记的合规要求，详见 `docs/map-source-audit.md`。

## 品牌素材与服务信息

- `assets/logo.png`：中华财险品牌标识素材。
- `assets/qrcode.jpg`：中华财险重庆分公司微信公众号二维码素材。
- `95585`：中华财险全国统一服务热线。

公司标识、二维码和服务信息仅用于本项目页面展示。正式公开发布前，应由素材权利方确认版本、使用范围和展示规范。

## 正式发布前注意事项

- 将模拟数据替换为已授权数据，并保留来源、更新时间和授权状态。
- 完成地图公开展示与风险叠加的合规确认。
- 确认品牌Logo、微信公众号二维码和95585服务文案可公开使用。
- 确认历史日报长期保存和数据更正机制。
- 完成公司内部安全、合规、品牌和业务审核。
- 测试通过前不要创建 `CNAME` 或绑定正式域名。
