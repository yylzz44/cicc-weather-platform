"""GitHub Pages 上传前的静态站点校验脚本。"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT_DIR = Path(__file__).resolve().parents[1]
WEBSITE_DIR = ROOT_DIR / "website"

REQUIRED_FILES = (
    "index.html",
    "map.html",
    "risks.html",
    "districts.html",
    "forecast.html",
    "guidance.html",
    "report.html",
    "history.html",
    ".nojekyll",
    "assets/style.css",
    "assets/main.js",
    "assets/maps/chongqing-administrative-2026.jpg",
    "assets/maps/district-marker-positions.json",
)

TEXT_SUFFIXES = {".html", ".css", ".js", ".json"}
REFERENCE_ATTRIBUTES = {"href", "src", "poster", "data-marker-positions-url"}
FORBIDDEN_LOCAL_PATTERNS = (
    (re.compile(r"file:///", re.IGNORECASE), "file:/// 本地链接"),
    (re.compile(r"https?://(?:localhost|127\.0\.0\.1)(?=[:/])", re.IGNORECASE), "本地服务器链接"),
    (re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]"), "Windows 绝对路径"),
)
CSS_URL_PATTERN = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.IGNORECASE)
CONTINUOUS_QUESTION_MARKS = re.compile(r"\?{3,}")


class PublishHTMLParser(HTMLParser):
    """收集页面资源引用和内嵌的 REPORT_DATA_JSON。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.references: list[str] = []
        self.report_data_parts: list[str] = []
        self.in_report_data = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        for name, value in attrs:
            if name in REFERENCE_ATTRIBUTES and value:
                self.references.append(value)
        if tag == "script" and attr_map.get("id") == "report-data":
            self.in_report_data = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self.in_report_data:
            self.in_report_data = False

    def handle_data(self, data: str) -> None:
        if self.in_report_data:
            self.report_data_parts.append(data)


def read_utf8(path: Path) -> str:
    """严格按 UTF-8 读取文本，编码错误会直接终止发布。"""
    return path.read_text(encoding="utf-8")


def has_exact_case(path: Path) -> bool:
    """即使在 Windows 上，也按 Linux 规则检查路径大小写。"""
    try:
        relative = path.relative_to(WEBSITE_DIR.resolve())
    except ValueError:
        return False

    current = WEBSITE_DIR.resolve()
    for part in relative.parts:
        if not current.is_dir() or part not in {entry.name for entry in current.iterdir()}:
            return False
        current /= part
    return True


def validate_reference(source: Path, raw_reference: str, errors: list[str]) -> None:
    """检查单个本地链接是否存在、未越界且大小写准确。"""
    if "\\" in raw_reference:
        errors.append(f"{source.relative_to(ROOT_DIR)} 使用了反斜杠链接：{raw_reference}")
        return

    parsed = urlsplit(raw_reference)
    if parsed.scheme or raw_reference.startswith("//"):
        return

    reference_path = unquote(parsed.path)
    if not reference_path:
        return

    if reference_path.startswith("/"):
        target = WEBSITE_DIR / reference_path.lstrip("/")
    else:
        target = source.parent / Path(*Path(reference_path).parts)

    target = target.resolve()
    try:
        target.relative_to(WEBSITE_DIR.resolve())
    except ValueError:
        errors.append(f"{source.relative_to(ROOT_DIR)} 的链接越出 website：{raw_reference}")
        return

    if target.is_dir():
        target /= "index.html"
    if not target.is_file():
        errors.append(f"{source.relative_to(ROOT_DIR)} 引用了不存在的文件：{raw_reference}")
    elif not has_exact_case(target):
        errors.append(f"{source.relative_to(ROOT_DIR)} 的链接大小写与文件不一致：{raw_reference}")


def parse_html(path: Path) -> PublishHTMLParser:
    """解析单个 HTML 页面。"""
    parser = PublishHTMLParser()
    parser.feed(read_utf8(path))
    parser.close()
    return parser


def validate_required_files(errors: list[str]) -> list[Path]:
    """检查根页面、核心资源和历史日报。"""
    for relative_path in REQUIRED_FILES:
        path = WEBSITE_DIR / relative_path
        if not path.is_file():
            errors.append(f"缺少发布文件：website/{relative_path}")

    history_reports = sorted(WEBSITE_DIR.glob("reports/*/*/*/index.html"))
    if not history_reports:
        errors.append("website/reports 中没有 YYYY/MM/DD/index.html 历史日报")
    return history_reports


def validate_text_files(errors: list[str]) -> None:
    """检查乱码、本地绝对路径和本地服务器链接。"""
    for path in WEBSITE_DIR.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            content = read_utf8(path)
        except UnicodeDecodeError as exc:
            errors.append(f"{path.relative_to(ROOT_DIR)} 不是有效 UTF-8：{exc}")
            continue

        if CONTINUOUS_QUESTION_MARKS.search(content):
            errors.append(f"{path.relative_to(ROOT_DIR)} 含有连续 ASCII 问号，疑似乱码")
        for pattern, label in FORBIDDEN_LOCAL_PATTERNS:
            if pattern.search(content):
                errors.append(f"{path.relative_to(ROOT_DIR)} 含有{label}")


def validate_links(errors: list[str]) -> None:
    """检查全部 HTML 与 CSS 中引用的本地文件。"""
    for html_file in WEBSITE_DIR.rglob("*.html"):
        parser = parse_html(html_file)
        for reference in parser.references:
            validate_reference(html_file, reference, errors)

    for css_file in WEBSITE_DIR.rglob("*.css"):
        for match in CSS_URL_PATTERN.finditer(read_utf8(css_file)):
            validate_reference(css_file, match.group(2).strip(), errors)


def validate_report_data(errors: list[str]) -> None:
    """检查首页内嵌数据仍为37区县模拟数据。"""
    index_file = WEBSITE_DIR / "index.html"
    if not index_file.is_file():
        return

    parser = parse_html(index_file)
    report_json = "".join(parser.report_data_parts).strip()
    if not report_json:
        errors.append("website/index.html 缺少 REPORT_DATA_JSON")
        return

    try:
        report_data = json.loads(report_json)
    except json.JSONDecodeError as exc:
        errors.append(f"website/index.html 的 REPORT_DATA_JSON 无法解析：{exc}")
        return

    districts = report_data.get("districts")
    division = report_data.get("administrative_division")
    if not isinstance(districts, list) or len(districts) != 37:
        errors.append("REPORT_DATA_JSON 的 districts 必须正好包含37项")
    if not isinstance(division, dict) or division.get("district_count") != 37:
        errors.append("REPORT_DATA_JSON 的 administrative_division.district_count 必须为37")
    if report_data.get("meta", {}).get("is_mock") is not True:
        errors.append("测试发布数据必须明确标记 meta.is_mock=true")


def validate_mock_notices(errors: list[str]) -> None:
    """确保八个根页面都明确说明当前使用模拟数据。"""
    for relative_path in REQUIRED_FILES[:8]:
        path = WEBSITE_DIR / relative_path
        if path.is_file() and "模拟数据" not in read_utf8(path):
            errors.append(f"website/{relative_path} 缺少模拟数据提示")


def main() -> None:
    """运行全部发布校验，发现问题时以非零状态退出。"""
    errors: list[str] = []
    history_reports = validate_required_files(errors)
    validate_text_files(errors)
    validate_links(errors)
    validate_report_data(errors)
    validate_mock_notices(errors)

    if errors:
        print("发布前校验失败：")
        for error in errors:
            print(f"- {error}")
        raise SystemExit(1)

    html_count = sum(1 for _ in WEBSITE_DIR.rglob("*.html"))
    print(f"发布前校验通过：{html_count} 个HTML页面，{len(history_reports)} 个历史日报。")


if __name__ == "__main__":
    main()
