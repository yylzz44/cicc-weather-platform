"""
中华财险重庆分公司气象风险日报生成器。

当前生成器继续兼容第一版静态模板，同时为下一版页面准备完整的数据处理层和页面视图模型。
"""

from __future__ import annotations

import copy
import hashlib
import html
import json
import shutil
from datetime import date
from pathlib import Path
from typing import Any


# 项目根目录，用于统一定位 data、template、assets、website 等目录。
ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT_DIR / "data" / "mock_weather.json"
REPORT_TEMPLATE_FILE = ROOT_DIR / "template" / "report_template.html"
ARCHIVE_TEMPLATE_FILE = ROOT_DIR / "template" / "archive_template.html"
SITE_PAGE_TEMPLATE_FILE = ROOT_DIR / "template" / "site_page_template.html"
SOURCE_ASSETS_DIR = ROOT_DIR / "assets"
WEBSITE_DIR = ROOT_DIR / "website"
WEBSITE_ASSETS_DIR = WEBSITE_DIR / "assets"
REPORTS_DIR = WEBSITE_DIR / "reports"
REPORT_INDEX_FILE = REPORTS_DIR / "index.json"

SUPPORTED_WEATHER_MODES = {
    "normal",
    "heat",
    "heavy_rain",
    "severe_convection",
    "fog",
    "cold_snow",
}

SUPPORTED_DISTRICT_RISK_LEVELS = {"low", "moderate", "high", "very_high"}

RISK_LEVEL_RANK = {
    "low": 1,
    "moderate": 2,
    "high": 3,
    "very_high": 4,
}

DISPLAY_LABELS = {
    "data_status": {
        "normal": "正常",
        "partial": "部分数据",
        "delayed": "数据延迟",
        "manual": "人工补录",
        "not_connected": "未接入",
    },
    "weather_mode": {
        "normal": "常规天气",
        "heat": "高温",
        "heavy_rain": "强降雨",
        "severe_convection": "强对流",
        "fog": "大雾",
        "cold_snow": "低温冰雪",
    },
    "severity": {
        "low": "低",
        "moderate": "中等",
        "high": "高",
        "very_high": "极高",
    },
    "risk_level": {
        "low": "低风险",
        "moderate": "中等风险",
        "high": "高风险",
        "very_high": "极高风险",
    },
    "metric_status": {
        "normal": "正常",
        "attention": "关注",
        "warning": "警惕",
        "danger": "危险",
    },
    "trend": {
        "rising": "上升",
        "stable": "稳定",
        "falling": "下降",
    },
    "risk_type": {
        "low_risk": "低风险",
        "heat": "高温",
        "heavy_rain": "强降雨",
        "short_term_heavy_rain": "短时强降水",
        "thunderstorm": "雷电",
        "strong_wind": "大风",
        "hail": "冰雹",
        "fog": "大雾",
        "road_icing": "道路结冰",
        "urban_waterlogging": "城市内涝",
        "geological_disaster": "地质灾害",
        "mountain_flood": "山洪",
        "forest_fire": "森林火险",
        "agriculture": "农业风险",
        "agriculture_weather": "农业气象风险",
        "vehicle_traffic": "车辆涉水和交通风险",
        "traffic": "交通风险",
    },
    "source_type": {
        "mock_dataset": "开发测试模拟数据",
        "planned_official_source": "计划接入官方来源",
        "official_observation": "官方实况数据",
        "official_forecast": "官方预报数据",
        "official_warning": "官方预警数据",
    },
    "source_status": {
        "normal": "正常",
        "partial": "部分可用",
        "delayed": "数据延迟",
        "manual": "人工补录",
        "not_connected": "未接入",
    },
    "region_group": {
        "central": "中心城区及周边",
        "west": "渝西片区",
        "northeast": "渝东北片区",
        "southeast": "渝东南片区",
    },
}

MODULE_PRIORITY_BY_WEATHER_MODE = {
    "normal": [
        "district_map",
        "forecast_trend",
        "district_table",
        "primary_risks",
        "secondary_risks",
        "guidance",
    ],
    "heat": [
        "primary_risks",
        "district_map",
        "forecast_trend",
        "guidance",
        "secondary_risks",
        "district_table",
    ],
    "heavy_rain": [
        "district_map",
        "primary_risks",
        "secondary_risks",
        "forecast_trend",
        "guidance",
        "district_table",
    ],
    "severe_convection": [
        "district_map",
        "primary_risks",
        "secondary_risks",
        "forecast_trend",
        "district_table",
        "guidance",
    ],
    "fog": [
        "district_map",
        "primary_risks",
        "guidance",
        "district_table",
        "forecast_trend",
        "secondary_risks",
    ],
    "cold_snow": [
        "district_map",
        "primary_risks",
        "secondary_risks",
        "guidance",
        "forecast_trend",
        "district_table",
    ],
}

SITE_NAV_ITEMS = [
    ("overview", "今日总览", "index.html"),
    ("map", "区县地图", "map.html"),
    ("risks", "预警风险", "risks.html"),
    ("districts", "区县天气", "districts.html"),
    ("forecast", "未来趋势", "forecast.html"),
    ("guidance", "防灾指引", "guidance.html"),
    ("report", "完整日报", "report.html"),
    ("history", "历史日报", "history.html"),
]


def read_text(path: Path) -> str:
    """读取 UTF-8 文本文件。"""
    return path.read_text(encoding="utf-8")


def get_asset_version(path: Path) -> str:
    """根据静态资源文件内容生成稳定版本号，用于浏览器缓存更新。"""
    if not path.exists():
        raise FileNotFoundError(f"静态资源文件不存在，无法生成缓存版本号：{path}")
    if not path.is_file():
        raise FileNotFoundError(f"静态资源路径不是文件，无法生成缓存版本号：{path}")

    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest[:12]


def write_text(path: Path, content: str) -> None:
    """写入 UTF-8 文本文件，并自动创建父目录。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def escape_text(value: object) -> str:
    """对页面文本做基础转义，避免模拟数据里的特殊字符破坏 HTML。"""
    return html.escape(str(value), quote=True)


def render_template(template: str, values: dict[str, str]) -> str:
    """使用最简单的占位符替换，避免第一版引入模板框架。"""
    rendered = template
    for key, value in values.items():
        rendered = rendered.replace("{{" + key + "}}", value)
    return rendered


def render_list(items: list[str], class_name: str = "") -> str:
    """把字符串列表渲染为 HTML 列表项。"""
    class_attr = f' class="{class_name}"' if class_name else ""
    return "\n".join(f"<li{class_attr}>{escape_text(item)}</li>" for item in items)


def render_warnings(warnings: list[dict[str, str]]) -> str:
    """把预警样例数据渲染为卡片，后续可替换为真实预警数据。"""
    if not warnings:
        return '<p class="empty">暂无预警样例。</p>'

    cards = []
    for warning in warnings:
        cards.append(
            "\n".join(
                [
                    '<article class="warning-card">',
                    f'  <span class="warning-level">{escape_text(warning.get("level", "未知"))}</span>',
                    f'  <h3>{escape_text(warning.get("type", "气象"))}风险</h3>',
                    f'  <p>{escape_text(warning.get("area", "重庆市"))}</p>',
                    "</article>",
                ]
            )
        )
    return "\n".join(cards)


def build_display_labels() -> dict[str, dict[str, str]]:
    """构建用户可见枚举中文标签，程序枚举值仍保留英文。"""
    return copy.deepcopy(DISPLAY_LABELS)


def label_for(display_labels: dict[str, dict[str, str]], category: str, value: object) -> str:
    """把程序枚举转换成中文显示标签，未知值不直接暴露给用户。"""
    if value in (None, ""):
        return "未标注"
    return display_labels.get(category, {}).get(str(value), "未标注")


def label_list(
    display_labels: dict[str, dict[str, str]],
    category: str,
    values: list[Any],
) -> list[str]:
    """把枚举列表转换成中文标签列表，并去除空值和重复项。"""
    labels = []
    seen = set()
    for value in values:
        label = label_for(display_labels, category, value)
        if label not in seen:
            labels.append(label)
            seen.add(label)
    return labels


def load_report_data(data_file: Path = DATA_FILE) -> dict[str, Any]:
    """读取日报输入 JSON，并确认顶层结构是对象。"""
    try:
        report_data = json.loads(data_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"日报数据不是合法 JSON：第 {exc.lineno} 行，第 {exc.colno} 列。") from exc

    if not isinstance(report_data, dict):
        raise ValueError("日报数据顶层必须是 JSON 对象。")

    return report_data


def require_mapping(data: dict[str, Any], key: str) -> dict[str, Any]:
    """读取必需的对象字段，缺失或类型错误时抛出清晰错误。"""
    value = data.get(key)
    if not isinstance(value, dict):
        raise ValueError(f"日报数据缺少必需对象字段：{key}。")
    return value


def require_list(data: dict[str, Any], key: str) -> list[Any]:
    """读取必需的数组字段，缺失或类型错误时抛出清晰错误。"""
    value = data.get(key)
    if not isinstance(value, list):
        raise ValueError(f"日报数据缺少必需数组字段：{key}。")
    return value


def parse_iso_date(value: Any, field_name: str) -> date:
    """解析 ISO 日期字符串，用于校验未来预报日期是否连续。"""
    if not isinstance(value, str):
        raise ValueError(f"{field_name} 必须是 YYYY-MM-DD 字符串。")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} 日期格式不正确：{value}。") from exc


def priority_value(item: dict[str, Any]) -> tuple[int, int | float]:
    """返回排序用优先级；缺少 priority 的项目排在最后。"""
    priority = item.get("priority")
    if isinstance(priority, (int, float)):
        return (0, priority)
    return (1, float("inf"))


def sort_by_priority(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """按 priority 从小到大排序，缺少 priority 的项目排在最后。"""
    return sorted(copy.deepcopy(items), key=priority_value)


def sort_risks(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """按 priority 从小到大、score 从高到低排序风险列表。"""
    return sorted(
        copy.deepcopy(items),
        key=lambda item: (
            priority_value(item)[0],
            priority_value(item)[1],
            -safe_number(item.get("score")),
        ),
    )


def safe_number(value: Any, default: float = 0) -> float:
    """把数字字段安全转为 float；非数字时返回默认值。"""
    if isinstance(value, (int, float)):
        return float(value)
    return default


def validate_report_data(report_data: dict[str, Any]) -> None:
    """校验日报输入数据的关键结构，避免后续模板拿到不完整数据。"""
    required_objects = [
        "meta",
        "administrative_division",
        "weather_mode",
        "hero",
        "guidance",
        "service",
        "disclaimer",
    ]
    required_lists = [
        "metrics",
        "districts",
        "primary_risks",
        "secondary_risks",
        "forecast_10d",
        "sources",
    ]

    for key in required_objects:
        require_mapping(report_data, key)
    for key in required_lists:
        require_list(report_data, key)

    meta = report_data["meta"]
    if "is_mock" not in meta:
        raise ValueError("meta.is_mock 必须存在。")

    weather_mode = report_data["weather_mode"]
    primary_mode = weather_mode.get("primary")
    if primary_mode not in SUPPORTED_WEATHER_MODES:
        allowed = "、".join(sorted(SUPPORTED_WEATHER_MODES))
        raise ValueError(f"weather_mode.primary 不合法：{primary_mode}。允许值：{allowed}。")

    administrative_division = report_data["administrative_division"]
    district_count = administrative_division.get("district_count")
    if not isinstance(district_count, int) or district_count <= 0:
        raise ValueError("administrative_division.district_count \u5fc5\u987b\u662f\u6b63\u6574\u6570\u3002")

    districts = report_data["districts"]
    if len(districts) != district_count:
        raise ValueError(
            f"districts \u6570\u91cf\u5fc5\u987b\u7b49\u4e8e administrative_division.district_count\uff0c"
            f"\u5f53\u524d districts \u4e3a {len(districts)} \u4e2a\uff0cdistrict_count \u4e3a {district_count}\u3002"
        )

    names = [district.get("name") for district in districts]
    duplicate_names = sorted({name for name in names if names.count(name) > 1})
    if duplicate_names:
        raise ValueError(f"districts \u4e2d\u5b58\u5728\u91cd\u590d\u533a\u53bf\u540d\u79f0\uff1a{'\u3001'.join(map(str, duplicate_names))}\u3002")

    codes = [district.get("code") for district in districts]
    duplicate_codes = sorted({code for code in codes if codes.count(code) > 1})
    if duplicate_codes:
        raise ValueError(f"districts \u4e2d\u5b58\u5728\u91cd\u590d\u884c\u653f\u533a\u5212\u4ee3\u7801\uff1a{'\u3001'.join(map(str, duplicate_codes))}\u3002")

    if administrative_division.get("version") == "cq_2026_current":
        if district_count != 37:
            raise ValueError("cq_2026_current \u884c\u653f\u533a\u5212\u7248\u672c\u7684 district_count \u5fc5\u987b\u4e3a 37\u3002")
        if "\u4e24\u6c5f\u65b0\u533a" not in names:
            raise ValueError("cq_2026_current \u884c\u653f\u533a\u5212\u7248\u672c\u5fc5\u987b\u5305\u542b\u4e24\u6c5f\u65b0\u533a\u3002")
        if "500157" not in codes:
            raise ValueError("cq_2026_current \u884c\u653f\u533a\u5212\u7248\u672c\u5fc5\u987b\u5305\u542b code 500157\u3002")
        forbidden_names = [name for name in ("\u6c5f\u5317\u533a", "\u6e1d\u5317\u533a") if name in names]
        if forbidden_names:
            raise ValueError(
                f"cq_2026_current \u884c\u653f\u533a\u5212\u7248\u672c\u4e0d\u80fd\u5305\u542b\u5df2\u5e9f\u6b62\u533a\u53bf\uff1a{'\u3001'.join(forbidden_names)}\u3002"
            )

    for district in districts:
        name = district.get("name", "未知区县")
        risk_level = district.get("risk_level")
        if risk_level not in SUPPORTED_DISTRICT_RISK_LEVELS:
            allowed = "、".join(sorted(SUPPORTED_DISTRICT_RISK_LEVELS))
            raise ValueError(f"{name} 的 risk_level 不合法：{risk_level}。允许值：{allowed}。")

        risk_score = district.get("risk_score")
        if not isinstance(risk_score, (int, float)) or risk_score < 0 or risk_score > 100:
            raise ValueError(f"{name} 的 risk_score 必须是 0 到 100 的数字。")

    metrics = report_data["metrics"]
    for metric in metrics:
        priority = metric.get("priority")
        if priority is not None and not isinstance(priority, (int, float)):
            metric_id = metric.get("id", "未知指标")
            raise ValueError(f"metrics 中 {metric_id} 的 priority 必须是数字。")

    forecast_10d = report_data["forecast_10d"]
    if len(forecast_10d) != 10:
        raise ValueError(f"forecast_10d 必须包含 10 天，当前为 {len(forecast_10d)} 天。")

    forecast_dates = [
        parse_iso_date(day.get("date"), f"forecast_10d[{index}].date")
        for index, day in enumerate(forecast_10d)
    ]
    for index in range(1, len(forecast_dates)):
        if (forecast_dates[index] - forecast_dates[index - 1]).days != 1:
            raise ValueError("forecast_10d 日期必须连续。")


def build_district_summary(districts: list[dict[str, Any]]) -> dict[str, Any]:
    """根据区县数据生成摘要，不修改区县原始风险值。"""
    high_risk_districts = [
        district
        for district in districts
        if district.get("risk_level") in {"high", "very_high"}
    ]
    very_high_risk_districts = [
        district for district in districts if district.get("risk_level") == "very_high"
    ]
    focus_districts = [district for district in districts if district.get("is_focus") is True]
    top_risk_district = max(districts, key=lambda item: safe_number(item.get("risk_score")))

    return {
        "total_count": len(districts),
        "focus_count": len(focus_districts),
        "high_risk_count": len(high_risk_districts),
        "very_high_risk_count": len(very_high_risk_districts),
        "max_risk_score": top_risk_district.get("risk_score"),
        "top_risk_district": top_risk_district,
    }


def group_districts_by_region(districts: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """按 region_group 分组区县，保持输入顺序，便于未来地图和表格使用。"""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for district in districts:
        region_group = str(district.get("region_group", "unknown"))
        grouped.setdefault(region_group, []).append(district)
    return grouped


def build_forecast_summary(forecast_10d: list[dict[str, Any]]) -> dict[str, Any]:
    """从 10 天预报中派生趋势摘要，不自行预测未来天气。"""
    max_temperature = max(safe_number(day.get("temp_max")) for day in forecast_10d)
    min_temperature = min(safe_number(day.get("temp_min")) for day in forecast_10d)
    max_precipitation = max(safe_number(day.get("precipitation")) for day in forecast_10d)
    highest_risk_day = max(
        forecast_10d,
        key=lambda day: RISK_LEVEL_RANK.get(str(day.get("risk_level")), 0),
    )
    extreme_day_count = sum(1 for day in forecast_10d if day.get("is_extreme") is True)
    rainy_day_count = sum(1 for day in forecast_10d if safe_number(day.get("precipitation")) > 0)

    return {
        "period_start": forecast_10d[0].get("date"),
        "period_end": forecast_10d[-1].get("date"),
        "max_temperature": max_temperature,
        "min_temperature": min_temperature,
        "max_precipitation": max_precipitation,
        "highest_risk_level": highest_risk_day.get("risk_level"),
        "extreme_day_count": extreme_day_count,
        "rainy_day_count": rainy_day_count,
    }


def build_page_state(report_data: dict[str, Any], view_model: dict[str, Any]) -> dict[str, Any]:
    """生成未来模板使用的页面状态，不包含颜色、CSS 或动画信息。"""
    weather_mode = report_data["weather_mode"]
    meta = report_data["meta"]
    primary_weather_mode = weather_mode.get("primary")

    return {
        "theme_key": primary_weather_mode,
        "primary_weather_mode": primary_weather_mode,
        "severity": weather_mode.get("severity"),
        "has_primary_risks": bool(view_model["primary_risks"]),
        "has_secondary_risks": bool(view_model["secondary_risks"]),
        "has_focus_districts": bool(view_model["focus_districts"]),
        "has_extreme_forecast": any(day.get("is_extreme") is True for day in view_model["forecast_10d"]),
        "is_mock": bool(meta.get("is_mock")),
        "data_status": meta.get("data_status"),
    }


def build_view_model(report_data: dict[str, Any]) -> dict[str, Any]:
    """把日报输入 JSON 整理成未来 HTML 模板可直接消费的页面视图模型。"""
    display_labels = build_display_labels()
    metrics = sort_by_priority(report_data["metrics"])
    featured_metrics = metrics[:6]

    # 区县保留原始顺序，避免生成器改变未来地图与表格的基础排列。
    all_districts = copy.deepcopy(report_data["districts"])
    focus_districts = sorted(
        [copy.deepcopy(district) for district in all_districts if district.get("is_focus") is True],
        key=lambda item: safe_number(item.get("risk_score")),
        reverse=True,
    )
    high_risk_districts = sorted(
        [
            copy.deepcopy(district)
            for district in all_districts
            if district.get("risk_level") in {"high", "very_high"}
        ],
        key=lambda item: safe_number(item.get("risk_score")),
        reverse=True,
    )

    primary_risks = sort_risks(report_data["primary_risks"])
    secondary_risks = sort_risks(report_data["secondary_risks"])
    forecast_10d = copy.deepcopy(report_data["forecast_10d"])

    view_model: dict[str, Any] = {
        "meta": copy.deepcopy(report_data["meta"]),
        "display_labels": display_labels,
        "administrative_division": copy.deepcopy(report_data["administrative_division"]),
        "weather_mode": copy.deepcopy(report_data["weather_mode"]),
        "hero": copy.deepcopy(report_data["hero"]),
        "metrics": metrics,
        "featured_metrics": featured_metrics,
        "districts": all_districts,
        "all_districts": all_districts,
        "focus_districts": focus_districts,
        "high_risk_districts": high_risk_districts,
        "districts_by_region": group_districts_by_region(all_districts),
        "district_summary": build_district_summary(all_districts),
        "primary_risks": primary_risks,
        "featured_primary_risks": primary_risks[:3],
        "secondary_risks": secondary_risks,
        "featured_secondary_risks": secondary_risks[:4],
        "forecast_10d": forecast_10d,
        "forecast_7d": forecast_10d[:7],
        "forecast_summary": build_forecast_summary(forecast_10d),
        "guidance": copy.deepcopy(report_data["guidance"]),
        "service": copy.deepcopy(report_data["service"]),
        "sources": copy.deepcopy(report_data["sources"]),
        "disclaimer": copy.deepcopy(report_data["disclaimer"]),
        "module_priority": MODULE_PRIORITY_BY_WEATHER_MODE[report_data["weather_mode"]["primary"]],
    }
    view_model["page_state"] = build_page_state(report_data, view_model)

    return view_model


def serialize_report_data_for_html(view_model: dict[str, Any]) -> str:
    """把 view_model 安全序列化为未来可嵌入 HTML 的 JSON 字符串。"""
    report_json = json.dumps(view_model, ensure_ascii=False, separators=(",", ":"))
    return report_json.replace("</", "<\\/")


def attr_value(value: object) -> str:
    """转义 HTML 属性值，保持 data-* 输出安全。"""
    return escape_text(value)


def render_site_navigation(active_key: str, link_prefix: str = "") -> str:
    """使用固定白名单生成网站导航，并为当前页面设置可访问状态。"""
    valid_keys = {item[0] for item in SITE_NAV_ITEMS}
    if active_key not in valid_keys:
        raise ValueError(f"未知导航页面 key：{active_key}。")

    links = []
    for key, label, path in SITE_NAV_ITEMS:
        active_class = " is-active" if key == active_key else ""
        current_attr = ' aria-current="page"' if key == active_key else ""
        links.append(
            f'<a class="site-nav-link{active_class}" href="{attr_value(link_prefix + path)}"{current_attr}>{escape_text(label)}</a>'
        )
    return "\n".join(links)


def render_low_risk_state(view_model: dict[str, Any]) -> str:
    """为没有主要和次生风险的天气生成统一、克制的完整状态区。"""
    hero = view_model["hero"]
    return "\n".join(
        [
            '<section class="low-risk-state" aria-label="今日低风险状态">',
            '  <p class="eyebrow">今日风险状态</p>',
            f'  <h2>{escape_text(hero.get("risk_level_text", "低风险"))}</h2>',
            f'  <p>{escape_text(hero.get("key_judgement", "当前未识别到需要重点展示的气象风险。"))}</p>',
            '  <p>仍请关注官方临近预报和预警更新，页面其他天气信息保持正常展示。</p>',
            "</section>",
        ]
    )


def render_text_list(items: list[Any], class_name: str = "") -> str:
    """渲染普通文本列表，所有文本都经过 HTML 转义。"""
    if not items:
        return '<p class="empty">暂无数据。</p>'
    class_attr = f' class="{attr_value(class_name)}"' if class_name else ""
    return "\n".join(f"<li{class_attr}>{escape_text(item)}</li>" for item in items)


def render_badges(items: list[Any], class_name: str = "tag") -> str:
    """渲染短标签列表，用于区域、风险类型等轻量信息。"""
    if not items:
        return '<span class="empty">暂无</span>'
    return "\n".join(
        f'<span class="{attr_value(class_name)}">{escape_text(item)}</span>' for item in items
    )


def render_value_with_unit(value: object, unit: object = "") -> str:
    """渲染数值和单位，避免把单位硬编码进数字字段。"""
    value_html = f'<span class="metric-value">{escape_text(value)}</span>'
    if unit in (None, ""):
        return value_html
    return f'{value_html}<span class="metric-unit">{escape_text(unit)}</span>'


def render_featured_metrics(view_model: dict[str, Any]) -> str:
    """根据 featured_metrics 生成首屏核心指标 HTML。"""
    display_labels = view_model["display_labels"]
    cards = []
    for metric in view_model["featured_metrics"]:
        status_label = label_for(display_labels, "metric_status", metric.get("status"))
        trend_label = label_for(display_labels, "trend", metric.get("trend"))
        cards.append(
            "\n".join(
                [
                    f'<article class="metric-card" data-status="{attr_value(metric.get("status", ""))}" data-metric-id="{attr_value(metric.get("id", ""))}">',
                    f'  <p class="metric-label">{escape_text(metric.get("label", ""))}</p>',
                    f'  <div class="metric-reading">{render_value_with_unit(metric.get("value", ""), metric.get("unit", ""))}</div>',
                    f'  <p class="metric-description">{escape_text(metric.get("description", ""))}</p>',
                    f'  <p class="metric-trend">状态：{escape_text(status_label)} / 趋势：{escape_text(trend_label)}</p>',
                    "</article>",
                ]
            )
        )
    return "\n".join(cards)


def render_district_overview(
    view_model: dict[str, Any],
    asset_prefix: str,
    map_positions_version: str,
    focus_limit: int | None = None,
    show_filters: bool = False,
    detail_link: str = "",
) -> str:
    """生成区县风险地图模块的静态摘要和重点区县列表。"""
    display_labels = view_model["display_labels"]
    summary = view_model["district_summary"]
    top_district = summary["top_risk_district"]
    focus_items = []
    focus_districts = view_model["focus_districts"]
    if focus_limit is not None:
        focus_districts = focus_districts[:focus_limit]

    for district in focus_districts:
        risk_level_label = label_for(display_labels, "risk_level", district.get("risk_level"))
        primary_risk_label = label_for(display_labels, "risk_type", district.get("primary_risk"))
        focus_items.append(
            "\n".join(
                [
                    f'<article class="district-focus-item" tabindex="0" data-district-code="{attr_value(district.get("code", ""))}" data-region="{attr_value(district.get("region_group", ""))}" data-risk-level="{attr_value(district.get("risk_level", ""))}">',
                    f'  <h3>{escape_text(district.get("name", ""))}</h3>',
                    f'  <p class="district-weather">天气：{escape_text(district.get("weather", ""))}</p>',
                    f'  <p class="district-risk-line">风险等级：{escape_text(risk_level_label)} / 风险分值：{escape_text(district.get("risk_score", ""))}</p>',
                    f'  <p class="district-primary-risk">主要风险：{escape_text(primary_risk_label)}</p>',
                    f'  <p class="district-reason">{escape_text(district.get("reason", ""))}</p>',
                    "</article>",
                ]
            )
        )

    filters_html = ""
    if show_filters:
        filters_html = "\n".join(
            [
                '<form class="filter-bar map-filter-bar" data-map-filters>',
                '  <label>区域分组<select name="region"><option value="all">全部区域</option><option value="central">中心城区及周边</option><option value="west">渝西片区</option><option value="northeast">渝东北片区</option><option value="southeast">渝东南片区</option></select></label>',
                '  <label>风险等级<select name="risk"><option value="all">全部等级</option><option value="very_high">极高风险</option><option value="high">高风险</option><option value="moderate">中等风险</option><option value="low">低风险</option></select></label>',
                '  <p class="filter-result" aria-live="polite">显示全部重点区县</p>',
                "</form>",
            ]
        )

    detail_link_html = ""
    if detail_link:
        detail_link_html = f'<a class="section-link" href="{attr_value(detail_link)}">查看完整区县地图</a>'

    map_image_html = (
        f'<img class="official-map-image" src="{attr_value(asset_prefix)}/maps/chongqing-administrative-2026.jpg" width="2718" height="2422" loading="lazy" alt="重庆市2026新区划版本行政区划标准地图" />'
    )
    map_source_note_html = (
        '<p class="map-source-note">地图来源：重庆市规划和自然资源局重庆市标准地图服务；地图版本：2026新区划版本；当前风险标记：开发测试模拟数据，不代表真实气象风险分布；正式发布状态：待合规确认。</p>'
    )
    if detail_link:
        map_image_html = (
            f'<a class="overview-map-image-link" href="{attr_value(detail_link)}" aria-label="查看完整区县地图">{map_image_html}</a>'
        )
        map_source_note_html = (
            '<p class="map-source-note"><span class="map-source-note-full">地图来源：重庆市规划和自然资源局重庆市标准地图服务；地图版本：2026新区划版本；当前风险标记：开发测试模拟数据，不代表真实气象风险分布；正式发布状态：待合规确认。</span><span class="map-source-note-mobile">官方标准地图原图；风险标记为开发测试模拟数据。</span></p>'
        )

    section_classes = "report-section district-map-section"
    if focus_limit is not None:
        section_classes += " is-overview"

    return "\n".join(
        [
            f'<section class="{section_classes}" data-module-key="district_map">',
            "  <div class=\"section-heading\">",
            "    <h2>重庆区县气象风险地图</h2>",
            "    <p>官方标准地图原图保持不变，风险标记为独立网页叠加层；当前为开发测试模拟数据。</p>",
            f"    {detail_link_html}",
            "  </div>",
            filters_html,
            '  <div class="risk-map-layout">',
            '    <div class="risk-map-panel">',
            f'  <div id="chongqing-risk-map" class="risk-map-stage" aria-label="重庆官方标准地图与重点区县风险标记" data-map-asset-id="chongqing-administrative-2026" data-marker-positions-url="{attr_value(asset_prefix)}/maps/district-marker-positions.json?v={attr_value(map_positions_version)}">',
            f'    {map_image_html}',
            '    <div class="map-load-error" hidden>地图图片加载失败，右侧重点区县静态信息仍可继续查看。</div>',
            '    <div class="risk-map-markers" aria-label="重点区县风险标记层"></div>',
            '    <div class="risk-map-tooltip" role="tooltip" hidden></div>',
            "  </div>",
            f'  {map_source_note_html}',
            "    </div>",
            '    <aside class="risk-map-summary-panel" aria-label="地图风险摘要">',
            '  <div class="risk-map-legend" aria-label="风险等级图例">',
            '    <span data-risk-level="low">低风险</span>',
            '    <span data-risk-level="moderate">中等风险</span>',
            '    <span data-risk-level="high">高风险</span>',
            '    <span data-risk-level="very_high">极高风险</span>',
            "  </div>",
            "  <div class=\"district-overview\">",
            f'    <p class="district-stat-total">区县总数：<strong>{escape_text(summary.get("total_count", ""))}</strong></p>',
            f'    <p class="district-stat-focus">重点关注区县：<strong>{escape_text(summary.get("focus_count", ""))}</strong></p>',
            f'    <p class="district-stat-high">高风险区县：<strong>{escape_text(summary.get("high_risk_count", ""))}</strong></p>',
            f'    <p class="district-stat-very-high">极高风险区县：<strong>{escape_text(summary.get("very_high_risk_count", ""))}</strong></p>',
            f'    <p class="district-stat-top">最高风险区县：<strong>{escape_text(top_district.get("name", ""))}</strong></p>',
            f'    <p class="district-stat-max-score">最高风险分值：<strong>{escape_text(summary.get("max_risk_score", ""))}</strong></p>',
            "  </div>",
            '      <p class="map-use-note">当前地图展示已校准位置的重点关注区县标记；未进行区县边界填色，也不代表官方实时风险地图。</p>',
            '      <p class="marker-load-error" hidden>风险标记暂不可用，静态重点区县信息仍可继续查看。</p>',
            "    </aside>",
            "  </div>",
            "  <div class=\"focus-district-list\">",
            "    <h3>重点关注区县</h3>",
            "\n".join(focus_items) if focus_items else '<p class="empty">暂无重点关注区县。</p>',
            "  </div>",
            "</section>",
        ]
    )


def render_primary_risks(view_model: dict[str, Any]) -> str:
    """渲染全部当天存在的主要气象风险。"""
    display_labels = view_model["display_labels"]
    risk_cards = []
    for risk in view_model["primary_risks"]:
        risk_level_label = label_for(display_labels, "risk_level", risk.get("level"))
        risk_cards.append(
            "\n".join(
                [
                    f'<article class="risk-card primary-risk-card" data-risk-type="{attr_value(risk.get("type", ""))}" data-risk-level="{attr_value(risk.get("level", ""))}" data-risk-score="{attr_value(risk.get("score", ""))}">',
                    f'  <h3>{escape_text(risk.get("title", ""))}</h3>',
                    f'  <p class="risk-level-line">等级：{escape_text(risk_level_label)} / 分值：{escape_text(risk.get("score", ""))}</p>',
                    f'  <p class="risk-summary">{escape_text(risk.get("summary", ""))}</p>',
                    "  <div class=\"risk-detail-block\"><strong>影响区域</strong>",
                    f'    <div class="risk-area-list">{render_badges(risk.get("affected_areas", []))}</div>',
                    "  </div>",
                    "  <div class=\"risk-detail-block\"><strong>判断依据</strong>",
                    f'    <ul class="plain-list">{render_text_list(risk.get("evidence", []))}</ul>',
                    "  </div>",
                    f'  <p class="risk-duration">持续时间：{escape_text(risk.get("duration", ""))}</p>',
                    "</article>",
                ]
            )
        )

    return "\n".join(
        [
            '<section class="report-section primary-risks-section" data-module-key="primary_risks">',
            "  <div class=\"section-heading\">",
            "    <h2>今日主要气象风险</h2>",
            "    <p>仅展示当天数据中实际存在的主要风险。</p>",
            "  </div>",
            "\n".join(risk_cards) if risk_cards else '<p class="empty">暂无主要气象风险。</p>',
            "</section>",
        ]
    )


def render_secondary_risks(view_model: dict[str, Any]) -> str:
    """渲染全部次生灾害和保险业务相关风险。"""
    display_labels = view_model["display_labels"]
    risk_cards = []
    for risk in view_model["secondary_risks"]:
        risk_level_label = label_for(display_labels, "risk_level", risk.get("level"))
        risk_cards.append(
            "\n".join(
                [
                    f'<article class="risk-card secondary-risk-card" data-risk-type="{attr_value(risk.get("type", ""))}" data-risk-level="{attr_value(risk.get("level", ""))}" data-risk-score="{attr_value(risk.get("score", ""))}">',
                    f'  <h3>{escape_text(risk.get("title", ""))}</h3>',
                    f'  <p>等级：{escape_text(risk_level_label)} / 分值：{escape_text(risk.get("score", ""))}</p>',
                    f'  <p>{escape_text(risk.get("summary", ""))}</p>',
                    "  <div><strong>影响区域</strong>",
                    f'    <div class="risk-area-list">{render_badges(risk.get("affected_areas", []))}</div>',
                    "  </div>",
                    f'  <p>触发条件：{escape_text(risk.get("trigger", ""))}</p>',
                    f'  <p>保险关注点：{escape_text(risk.get("insurance_focus", ""))}</p>',
                    "</article>",
                ]
            )
        )

    return "\n".join(
        [
            '<section class="report-section secondary-risks-section" data-module-key="secondary_risks">',
            "  <div class=\"section-heading\">",
            "    <h2>次生灾害综合风险</h2>",
            "    <p>结合气象条件和保险业务场景生成的风险关注点。</p>",
            "  </div>",
            "\n".join(risk_cards) if risk_cards else '<p class="empty">暂无次生灾害风险。</p>',
            "</section>",
        ]
    )


def render_forecast_10d_summary(view_model: dict[str, Any]) -> str:
    """渲染未来 10 天静态趋势摘要，并提供 JavaScript SVG 图表挂载点。"""
    display_labels = view_model["display_labels"]
    summary = view_model["forecast_summary"]
    forecast_items = []
    for day in view_model["forecast_10d"]:
        extreme_text = "是" if day.get("is_extreme") else "否"
        main_risk_label = label_for(display_labels, "risk_type", day.get("main_risk"))
        risk_level_label = label_for(display_labels, "risk_level", day.get("risk_level"))
        forecast_items.append(
            "\n".join(
                [
                    f'<li class="forecast-10d-item" data-risk-level="{attr_value(day.get("risk_level", ""))}">',
                    f'  <span>{escape_text(day.get("date_text", ""))} {escape_text(day.get("weekday", ""))}</span>',
                    f'  <span>{escape_text(day.get("weather_day", ""))} / {escape_text(day.get("weather_night", ""))}</span>',
                    f'  <span>{escape_text(day.get("temp_min", ""))}℃ - {escape_text(day.get("temp_max", ""))}℃</span>',
                    f'  <span>降水：{escape_text(day.get("precipitation", ""))}mm，概率 {escape_text(day.get("precipitation_probability", ""))}%</span>',
                    f'  <span>主要风险：{escape_text(main_risk_label)}，风险等级：{escape_text(risk_level_label)}，极端标记：{extreme_text}</span>',
                    "</li>",
                ]
            )
        )
    highest_risk_label = label_for(display_labels, "risk_level", summary.get("highest_risk_level"))

    return "\n".join(
        [
            '<section class="report-section forecast-trend-section" data-module-key="forecast_trend">',
            "  <div class=\"section-heading\">",
            "    <h2>未来10天天气趋势</h2>",
            "    <p>展示未来10天最高温、最低温及降水变化趋势。</p>",
            "  </div>",
            '  <div id="forecast-trend-chart" class="forecast-chart-shell" aria-label="未来10天天气趋势图" role="img">',
            '    <p class="chart-error" hidden>趋势图暂不可用，请参考下方预报数据。</p>',
            "  </div>",
            "  <div class=\"forecast-summary\">",
            f'    <div class="forecast-summary-item forecast-summary-period"><span>预报周期</span><strong>{escape_text(summary.get("period_start", ""))} 至 {escape_text(summary.get("period_end", ""))}</strong></div>',
            f'    <div class="forecast-summary-item"><span>最高温</span><strong>{escape_text(summary.get("max_temperature", ""))}℃</strong></div>',
            f'    <div class="forecast-summary-item"><span>最低温</span><strong>{escape_text(summary.get("min_temperature", ""))}℃</strong></div>',
            f'    <div class="forecast-summary-item"><span>最大降水</span><strong>{escape_text(summary.get("max_precipitation", ""))}mm</strong></div>',
            f'    <div class="forecast-summary-item"><span>最高风险等级</span><strong>{escape_text(highest_risk_label)}</strong></div>',
            f'    <div class="forecast-summary-item"><span>极端天气天数</span><strong>{escape_text(summary.get("extreme_day_count", ""))}</strong></div>',
            f'    <div class="forecast-summary-item"><span>有雨天数</span><strong>{escape_text(summary.get("rainy_day_count", ""))}</strong></div>',
            "  </div>",
            f'  <ul class="forecast-10d-list">{"".join(forecast_items)}</ul>',
            "</section>",
        ]
    )


def render_forecast_7d(view_model: dict[str, Any]) -> str:
    """直接使用 forecast_10d 前 7 条渲染未来 7 天天气速览。"""
    display_labels = view_model["display_labels"]
    day_cards = []
    for day in view_model["forecast_7d"]:
        extreme_text = "极端天气关注" if day.get("is_extreme") else "常规关注"
        main_risk_label = label_for(display_labels, "risk_type", day.get("main_risk"))
        risk_level_label = label_for(display_labels, "risk_level", day.get("risk_level"))
        day_cards.append(
            "\n".join(
                [
                    f'<article class="forecast-day-card" data-risk-level="{attr_value(day.get("risk_level", ""))}">',
                    f'  <h3>{escape_text(day.get("date_text", ""))} {escape_text(day.get("weekday", ""))}</h3>',
                    f'  <p>白天：{escape_text(day.get("weather_day", ""))}</p>',
                    f'  <p>夜间：{escape_text(day.get("weather_night", ""))}</p>',
                    f'  <p>气温：{escape_text(day.get("temp_min", ""))}℃ - {escape_text(day.get("temp_max", ""))}℃</p>',
                    f'  <p>降水概率：{escape_text(day.get("precipitation_probability", ""))}%</p>',
                    f'  <p>主要风险：{escape_text(main_risk_label)}</p>',
                    f'  <p>风险等级：{escape_text(risk_level_label)}</p>',
                    f'  <p>{escape_text(extreme_text)}</p>',
                    "</article>",
                ]
            )
        )

    return "\n".join(
        [
            '<section class="report-section future-7d-section">',
            "  <div class=\"section-heading\">",
            "    <h2>未来7天天气速览</h2>",
            "    <p>由未来10天数据的前7天直接生成。</p>",
            "  </div>",
            f'  <div class="forecast-7d-list">{"".join(day_cards)}</div>',
            "</section>",
        ]
    )


def render_district_table(view_model: dict[str, Any], interactive: bool = False) -> str:
    """渲染全部区县精细天气；详细页可附加筛选、排序和详情面板。"""
    display_labels = view_model["display_labels"]
    total_count = view_model["district_summary"]["total_count"]
    rows = []
    for district in view_model["all_districts"]:
        region_label = label_for(display_labels, "region_group", district.get("region_group"))
        risk_level_label = label_for(display_labels, "risk_level", district.get("risk_level"))
        primary_risk_label = label_for(display_labels, "risk_type", district.get("primary_risk"))
        row_class = " is-focus" if district.get("is_focus") else ""
        tabindex = ' tabindex="0"' if interactive else ""
        rows.append(
            "\n".join(
                [
                    f'<tr class="district-data-row{row_class}"{tabindex} data-district-code="{attr_value(district.get("code", ""))}" data-district-name="{attr_value(district.get("name", ""))}" data-region="{attr_value(district.get("region_group", ""))}" data-risk-level="{attr_value(district.get("risk_level", ""))}" data-risk-score="{attr_value(district.get("risk_score", ""))}" data-temp-max="{attr_value(district.get("temp_max", ""))}" data-precipitation="{attr_value(district.get("precipitation", ""))}" data-is-focus="{str(bool(district.get("is_focus"))).lower()}">',
                    f'  <th scope="row">{escape_text(district.get("name", ""))}</th>',
                    f'  <td>{escape_text(region_label)}</td>',
                    f'  <td>{escape_text(district.get("weather", ""))}</td>',
                    f'  <td>{escape_text(district.get("temp_current", ""))}℃</td>',
                    f'  <td>{escape_text(district.get("temp_min", ""))}℃</td>',
                    f'  <td>{escape_text(district.get("temp_max", ""))}℃</td>',
                    f'  <td>{escape_text(district.get("precipitation", ""))}mm</td>',
                    f'  <td>{escape_text(district.get("precipitation_probability", ""))}%</td>',
                    f'  <td>{escape_text(district.get("wind_direction", ""))}</td>',
                    f'  <td>{escape_text(district.get("wind_level", ""))}级</td>',
                    f'  <td>{escape_text(district.get("humidity", ""))}%</td>',
                    f'  <td>{escape_text(district.get("visibility", ""))}km</td>',
                    f'  <td>{escape_text(risk_level_label)}</td>',
                    f'  <td>{escape_text(district.get("risk_score", ""))}</td>',
                    f'  <td>{escape_text(primary_risk_label)}</td>',
                    "</tr>",
                ]
            )
        )

    controls_html = ""
    detail_html = ""
    if interactive:
        first_district = view_model["all_districts"][0]
        first_risk_label = label_for(
            display_labels, "risk_level", first_district.get("risk_level")
        )
        first_primary_risk_label = label_for(
            display_labels, "risk_type", first_district.get("primary_risk")
        )
        controls_html = "\n".join(
            [
                '<form class="filter-bar district-filter-bar" data-district-filters role="search">',
                '  <label class="search-field">搜索区县<input type="search" name="query" placeholder="输入区县名称" autocomplete="off" /></label>',
                '  <label>区域分组<select name="region"><option value="all">全部区域</option><option value="central">中心城区及周边</option><option value="west">渝西片区</option><option value="northeast">渝东北片区</option><option value="southeast">渝东南片区</option></select></label>',
                '  <label>风险等级<select name="risk"><option value="all">全部等级</option><option value="very_high">极高风险</option><option value="high">高风险</option><option value="moderate">中等风险</option><option value="low">低风险</option></select></label>',
                '  <label>排序方式<select name="sort"><option value="risk_desc">风险分数从高到低</option><option value="risk_asc">风险分数从低到高</option><option value="temp_desc">最高温从高到低</option><option value="temp_asc">最高温从低到高</option><option value="precip_desc">降水从高到低</option><option value="precip_asc">降水从低到高</option><option value="original">原始顺序</option></select></label>',
                f'  <p class="filter-result" aria-live="polite">显示 {escape_text(total_count)} 个区县</p>',
                "</form>",
            ]
        )
        detail_html = "\n".join(
            [
                '<aside class="district-detail-panel" data-district-detail aria-live="polite">',
                '  <p class="eyebrow">区县详情</p>',
                f'  <h3 data-detail-field="name">{escape_text(first_district.get("name", ""))}</h3>',
                '  <dl class="district-detail-grid">',
                f'    <div><dt>天气</dt><dd data-detail-field="weather">{escape_text(first_district.get("weather", ""))}</dd></div>',
                f'    <div><dt>当前温度</dt><dd data-detail-field="temp_current">{escape_text(first_district.get("temp_current", ""))}℃</dd></div>',
                f'    <div><dt>最低 / 最高温</dt><dd data-detail-field="temperature_range">{escape_text(first_district.get("temp_min", ""))}℃ / {escape_text(first_district.get("temp_max", ""))}℃</dd></div>',
                f'    <div><dt>降水 / 概率</dt><dd data-detail-field="precipitation">{escape_text(first_district.get("precipitation", ""))}mm / {escape_text(first_district.get("precipitation_probability", ""))}%</dd></div>',
                f'    <div><dt>风向 / 风力</dt><dd data-detail-field="wind">{escape_text(first_district.get("wind_direction", ""))} / {escape_text(first_district.get("wind_level", ""))}级</dd></div>',
                f'    <div><dt>湿度 / 能见度</dt><dd data-detail-field="environment">{escape_text(first_district.get("humidity", ""))}% / {escape_text(first_district.get("visibility", ""))}km</dd></div>',
                f'    <div><dt>风险等级 / 分数</dt><dd data-detail-field="risk">{escape_text(first_risk_label)} / {escape_text(first_district.get("risk_score", ""))}</dd></div>',
                f'    <div><dt>主要风险</dt><dd data-detail-field="primary_risk">{escape_text(first_primary_risk_label)}</dd></div>',
                "  </dl>",
                f'  <p class="district-detail-reason" data-detail-field="reason">{escape_text(first_district.get("reason", ""))}</p>',
                "</aside>",
            ]
        )

    return "\n".join(
        [
            '<section class="report-section district-table-section" data-module-key="district_table">',
            "  <div class=\"section-heading\">",
            f"    <h2>{escape_text(total_count)}区县精细天气信息</h2>",
            "    <p>全部区县均来自日报输入数据，未在生成器中补造。</p>",
            "  </div>",
            controls_html,
            detail_html,
            '  <div class="district-table-wrap">',
            "    <table class=\"district-weather-table\">",
            "      <thead>",
            "        <tr>",
            "          <th>区县</th><th>区域</th><th>天气</th><th>当前温度</th><th>最低温</th><th>最高温</th><th>降水</th><th>降水概率</th><th>风向</th><th>风力</th><th>湿度</th><th>能见度</th><th>风险等级</th><th>风险分数</th><th>主要风险</th>",
            "        </tr>",
            "      </thead>",
            f'      <tbody>{"".join(rows)}</tbody>',
            "    </table>",
            "  </div>",
            "</section>",
        ]
    )


def render_guidance(view_model: dict[str, Any]) -> str:
    """分别渲染企业、农业、个人三类保险防灾指引。"""
    group_labels = [
        ("corporate", "团体客户 / 企业客户"),
        ("agriculture", "农业客户"),
        ("personal", "个人客户"),
    ]
    cards = []
    guidance = view_model["guidance"]
    for key, fallback_title in group_labels:
        group = guidance.get(key, {})
        items = []
        for item in group.get("items", []):
            items.append(
                f'<li data-related-risk="{attr_value(item.get("related_risk", ""))}" data-priority="{attr_value(item.get("priority", ""))}">{escape_text(item.get("text", ""))}</li>'
            )
        cards.append(
            "\n".join(
                [
                    f'<article class="guidance-card" data-guidance-type="{attr_value(key)}">',
                    f'  <h3>{escape_text(group.get("title", fallback_title))}</h3>',
                    f'  <p>{escape_text(group.get("summary", ""))}</p>',
                    f'  <ul class="plain-list">{"".join(items)}</ul>',
                    "</article>",
                ]
            )
        )

    return "\n".join(
        [
            '<section class="report-section guidance-section" data-module-key="guidance">',
            "  <div class=\"section-heading\">",
            "    <h2>保险防灾指引</h2>",
            "    <p>按客户类型拆分，建议内容随当天风险数据变化。</p>",
            "  </div>",
            "\n".join(cards),
            "</section>",
        ]
    )


def render_sources(view_model: dict[str, Any]) -> str:
    """渲染全部数据来源，诚实区分模拟数据与计划接入来源。"""
    display_labels = view_model["display_labels"]
    cards = []
    for source in view_model["sources"]:
        source_type_label = label_for(display_labels, "source_type", source.get("source_type"))
        source_status_label = label_for(display_labels, "source_status", source.get("status"))
        cards.append(
            "\n".join(
                [
                    f'<article class="source-card" data-source-type="{attr_value(source.get("source_type", ""))}" data-status="{attr_value(source.get("status", ""))}">',
                    f'  <h3>{escape_text(source.get("organization", ""))}</h3>',
                    f'  <p>来源名称：{escape_text(source.get("source_name", ""))}</p>',
                    f'  <p>来源类型：{escape_text(source_type_label)}</p>',
                    f'  <p>更新时间：{escape_text(source.get("update_time") or "未接入")}</p>',
                    f'  <p>状态：{escape_text(source_status_label)}</p>',
                    f'  <p>{escape_text(source.get("note", ""))}</p>',
                    "</article>",
                ]
            )
        )

    return "\n".join(cards)


def render_service(view_model: dict[str, Any], asset_prefix: str) -> str:
    """渲染 95585 服务区和公众号二维码，路径兼容首页与历史日报。"""
    service = view_model["service"]
    return "\n".join(
        [
            '<div class="service-content">',
            "  <div>",
            f'    <p class="service-hotline">{escape_text(service.get("hotline", ""))}</p>',
            f'    <h2>{escape_text(service.get("hotline_label", ""))}</h2>',
            f'    <p class="service-description">{escape_text(service.get("hotline_description", ""))}</p>',
            f'    <p class="service-report-tip">{escape_text(service.get("report_tip", ""))}</p>',
            "  </div>",
            '  <div class="qr-block">',
            f'    <img src="{attr_value(asset_prefix)}/qrcode.jpg" alt="{escape_text(service.get("wechat_label", "微信公众号二维码"))}" />',
            f'    <span>{escape_text(service.get("wechat_label", ""))}</span>',
            "  </div>",
            "</div>",
        ]
    )


def render_disclaimer(view_model: dict[str, Any]) -> str:
    """渲染模拟数据说明、使用说明和数据新鲜度说明。"""
    disclaimer = view_model["disclaimer"]
    return "\n".join(
        [
            f'<p>{escape_text(disclaimer.get("mock_data_notice", ""))}</p>',
            f'<p>{escape_text(disclaimer.get("usage_notice", ""))}</p>',
            f'<p>{escape_text(disclaimer.get("data_freshness_notice", ""))}</p>',
        ]
    )


def render_page_intro(eyebrow: str, title: str, description: str) -> str:
    """生成详细页面统一标题区。"""
    return "\n".join(
        [
            '<header class="page-intro">',
            f'  <p class="eyebrow">{escape_text(eyebrow)}</p>',
            f'  <h1>{escape_text(title)}</h1>',
            f'  <p>{escape_text(description)}</p>',
            "</header>",
        ]
    )


def render_overview_hero(view_model: dict[str, Any]) -> str:
    """生成首页简化Hero，只保留当天最重要的判断和入口。"""
    hero = view_model["hero"]
    return "\n".join(
        [
            '<section class="report-hero overview-hero">',
            f'  <p class="eyebrow">{escape_text(hero.get("eyebrow", ""))}</p>',
            f'  <h1>{escape_text(hero.get("title", ""))}</h1>',
            f'  <p class="hero-subtitle">{escape_text(hero.get("subtitle", ""))}</p>',
            '  <div class="hero-judgement">',
            f'    <strong>{escape_text(hero.get("risk_level_text", ""))}</strong>',
            f'    <p>{escape_text(hero.get("key_judgement", ""))}</p>',
            "  </div>",
            '  <dl class="hero-facts">',
            f'    <div><dt>影响区域</dt><dd>{escape_text(hero.get("affected_area_text", ""))}</dd></div>',
            f'    <div><dt>持续时间</dt><dd>{escape_text(hero.get("duration_text", ""))}</dd></div>',
            "  </dl>",
            '  <a class="hero-action" href="report.html">查看完整日报</a>',
            "</section>",
        ]
    )


def render_forecast_overview(view_model: dict[str, Any]) -> str:
    """生成首页简化趋势，复用详细页相同的SVG挂载点和数据。"""
    summary = view_model["forecast_summary"]
    display_labels = view_model["display_labels"]
    day_items = []
    for day in view_model["forecast_10d"][:5]:
        risk_label = label_for(display_labels, "risk_type", day.get("main_risk"))
        day_items.append(
            "\n".join(
                [
                    f'<li data-risk-level="{attr_value(day.get("risk_level", ""))}">',
                    f'  <strong>{escape_text(day.get("date_text", ""))}</strong>',
                    f'  <span>{escape_text(day.get("weather_day", ""))}</span>',
                    f'  <span>{escape_text(day.get("temp_min", ""))}℃ / {escape_text(day.get("temp_max", ""))}℃</span>',
                    f'  <span>{escape_text(risk_label)}</span>',
                    "</li>",
                ]
            )
        )

    return "\n".join(
        [
            '<section class="report-section forecast-overview-section">',
            '  <div class="section-heading"><div><p class="eyebrow">未来天气</p><h2>未来趋势概览</h2></div><a class="section-link" href="forecast.html">查看完整10天趋势</a></div>',
            '  <div id="forecast-trend-chart" class="forecast-chart-shell is-compact" aria-label="未来10天天气趋势图" role="img">',
            '    <p class="chart-error" hidden>趋势图暂不可用，请参考下方天气概览。</p>',
            "  </div>",
            '  <div class="overview-stat-row">',
            f'    <div><span>最高温</span><strong>{escape_text(summary.get("max_temperature", ""))}℃</strong></div>',
            f'    <div><span>最低温</span><strong>{escape_text(summary.get("min_temperature", ""))}℃</strong></div>',
            f'    <div><span>最大降水</span><strong>{escape_text(summary.get("max_precipitation", ""))}mm</strong></div>',
            "  </div>",
            f'  <ul class="forecast-overview-days">{"".join(day_items)}</ul>',
            "</section>",
        ]
    )


def render_guidance_overview(view_model: dict[str, Any]) -> str:
    """每类客户只展示当天优先级最高的一条建议。"""
    groups = [
        ("corporate", "企业客户"),
        ("agriculture", "农业客户"),
        ("personal", "个人客户"),
    ]
    items = []
    for key, fallback_label in groups:
        group = view_model["guidance"].get(key, {})
        advice_items = sorted(group.get("items", []), key=lambda item: priority_value(item))
        advice = advice_items[0].get("text", "暂无专项建议。") if advice_items else "暂无专项建议。"
        items.append(
            "\n".join(
                [
                    f'<article data-guidance-type="{attr_value(key)}">',
                    f'  <p class="eyebrow">{escape_text(fallback_label)}</p>',
                    f'  <h3>{escape_text(group.get("title", fallback_label))}</h3>',
                    f'  <p>{escape_text(advice)}</p>',
                    "</article>",
                ]
            )
        )
    return "\n".join(
        [
            '<section class="report-section guidance-overview-section">',
            '  <div class="section-heading"><div><p class="eyebrow">保险防灾</p><h2>今日优先行动</h2></div><a class="section-link" href="guidance.html">查看完整防灾指引</a></div>',
            f'  <div class="guidance-overview-grid">{"".join(items)}</div>',
            "</section>",
        ]
    )


def render_overview_page_content(
    view_model: dict[str, Any],
    asset_prefix: str,
    map_positions_version: str,
) -> str:
    """生成今日总览首页内容。"""
    risk_content = render_low_risk_state(view_model)
    risk_content = risk_content.replace(
        "</section>",
        '  <a class="section-link section-link-bottom" href="forecast.html">查看天气详情</a>\n</section>',
        1,
    )
    if view_model["primary_risks"] or view_model["secondary_risks"]:
        risk_view_model = {**view_model, "primary_risks": view_model["featured_primary_risks"]}
        risk_content = render_primary_risks(risk_view_model).replace(
            "仅展示当天数据中实际存在的主要风险。",
            "首页展示优先级最高的三项风险。",
        )
        risk_content = risk_content.replace(
            "</section>",
            '  <a class="section-link section-link-bottom" href="risks.html">查看全部风险研判</a>\n</section>',
            1,
        )

    return "\n".join(
        [
            render_overview_hero(view_model),
            '<section class="featured-metrics overview-metrics" aria-label="今日核心气象指标">',
            '  <div class="section-heading"><div><p class="eyebrow">关键数据</p><h2>今日核心指标</h2></div></div>',
            f'  <div class="metrics-grid">{render_featured_metrics(view_model)}</div>',
            "</section>",
            render_district_overview(
                view_model,
                asset_prefix,
                map_positions_version,
                focus_limit=5,
                detail_link="map.html",
            ),
            risk_content,
            render_forecast_overview(view_model),
            render_guidance_overview(view_model),
            '<section class="service-section service-compact">',
            '  <div class="section-heading"><div><p class="eyebrow">全天候服务</p><h2>95585服务入口</h2></div></div>',
            render_service(view_model, asset_prefix),
            "</section>",
        ]
    )


def render_map_page_content(
    view_model: dict[str, Any],
    asset_prefix: str,
    map_positions_version: str,
) -> str:
    """生成区县地图详细页。"""
    return "\n".join(
        [
            render_page_intro(
                "区县风险空间分布",
                "重庆37区县气象风险地图",
                "在官方标准地图原图上叠加当天重点区县风险标记，并提供区域与风险等级筛选。",
            ),
            render_district_overview(
                view_model,
                asset_prefix,
                map_positions_version,
                show_filters=True,
            ),
        ]
    )


def render_risks_page_content(view_model: dict[str, Any]) -> str:
    """生成主要风险、次生风险及来源边界详细页。"""
    hero = view_model["hero"]
    if not view_model["primary_risks"] and not view_model["secondary_risks"]:
        risks_html = render_low_risk_state(view_model)
    else:
        risks_html = "\n".join(
            [render_primary_risks(view_model), render_secondary_risks(view_model)]
        )

    focus_badges = render_badges([item.get("name", "") for item in view_model["focus_districts"]])
    return "\n".join(
        [
            render_page_intro(
                "预警与风险研判",
                "今日气象风险研判",
                "集中查看主要气象风险、次生灾害风险、影响区县、判断依据和保险关注点。",
            ),
            '<section class="risk-judgement-band">',
            f'  <strong>{escape_text(hero.get("risk_level_text", ""))}</strong>',
            f'  <h2>{escape_text(hero.get("key_judgement", ""))}</h2>',
            f'  <p>{escape_text(hero.get("summary", ""))}</p>',
            f'  <p>主要影响时段：{escape_text(hero.get("duration_text", ""))}</p>',
            "</section>",
            risks_html,
            '<section class="report-section affected-districts-section">',
            '  <div class="section-heading"><h2>重点影响区县</h2><p>由当天区县风险排序和重点关注标记生成。</p></div>',
            f'  <div class="risk-area-list">{focus_badges}</div>',
            "</section>",
            '<section class="report-section provenance-section">',
            '  <div class="section-heading"><h2>信息来源边界</h2></div>',
            '  <div class="provenance-grid">',
            '    <div><strong>官方数据</strong><p>天气预报、预警与联合风险产品应以页面列明的官方来源为准。</p></div>',
            '    <div><strong>系统规则分析</strong><p>风险分数、重点区县和页面主题由本平台根据日报数据计算。</p></div>',
            '    <div><strong>中华财险提示</strong><p>保险关注点和防灾建议属于中华财险风险提示，不替代官方指令。</p></div>',
            "  </div>",
            "</section>",
        ]
    )


def render_districts_page_content(view_model: dict[str, Any]) -> str:
    """生成37区县搜索、筛选、排序和详情页。"""
    return "\n".join(
        [
            render_page_intro(
                "37区县精细天气",
                "区县天气查询与风险排序",
                "搜索区县，并按区域、风险、温度或降水快速比较当天精细天气信息。",
            ),
            render_district_table(view_model, interactive=True),
        ]
    )


def render_forecast_page_content(view_model: dict[str, Any]) -> str:
    """生成完整未来10天趋势和7天天气速览页。"""
    return "\n".join(
        [
            render_page_intro(
                "未来天气",
                "未来10天天气趋势",
                "查看最高温、最低温、降水变化、极端天气日和未来7天天气速览。",
            ),
            render_forecast_10d_summary(view_model),
            render_forecast_7d(view_model),
        ]
    )


def render_guidance_page_content(view_model: dict[str, Any]) -> str:
    """生成企业、农业、个人三类静态指引和JavaScript增强切换。"""
    group_labels = [
        ("corporate", "企业客户"),
        ("agriculture", "农业客户"),
        ("personal", "个人客户"),
    ]
    tabs = []
    panels = []
    for index, (key, fallback_title) in enumerate(group_labels):
        group = view_model["guidance"].get(key, {})
        selected = "true" if index == 0 else "false"
        tabs.append(
            f'<button type="button" role="tab" id="guidance-tab-{attr_value(key)}" aria-controls="guidance-panel-{attr_value(key)}" aria-selected="{selected}" data-guidance-tab="{attr_value(key)}">{escape_text(fallback_title)}</button>'
        )
        advice_items = []
        for item in group.get("items", []):
            related_label = label_for(
                view_model["display_labels"], "risk_type", item.get("related_risk")
            )
            advice_items.append(
                "\n".join(
                    [
                        f'<li data-priority="{attr_value(item.get("priority", ""))}">',
                        f'  <span class="advice-priority">优先级 {escape_text(item.get("priority", ""))}</span>',
                        f'  <p>{escape_text(item.get("text", ""))}</p>',
                        f'  <span class="advice-risk">对应风险：{escape_text(related_label)}</span>',
                        "</li>",
                    ]
                )
            )
        panels.append(
            "\n".join(
                [
                    f'<section class="guidance-panel" role="tabpanel" id="guidance-panel-{attr_value(key)}" aria-labelledby="guidance-tab-{attr_value(key)}" data-guidance-panel="{attr_value(key)}">',
                    f'  <h2>{escape_text(group.get("title", fallback_title))}</h2>',
                    f'  <p>{escape_text(group.get("summary", ""))}</p>',
                    f'  <ol class="guidance-detail-list">{"".join(advice_items)}</ol>',
                    '  <p class="guidance-service-note">如发生气象灾害损失，请在确保安全后留存现场资料，并拨打95585咨询报案与理赔服务。</p>',
                    "</section>",
                ]
            )
        )

    return "\n".join(
        [
            render_page_intro(
                "保险防灾服务",
                "分客户类型防灾指引",
                "建议直接读取当天日报数据，并随主要气象风险切换优先级和对应风险。",
            ),
            '<section class="guidance-browser" data-guidance-browser>',
            f'  <div class="guidance-tabs" role="tablist" aria-label="客户类型">{"".join(tabs)}</div>',
            f'  <div class="guidance-panels">{"".join(panels)}</div>',
            "</section>",
        ]
    )


def render_main_modules(
    view_model: dict[str, Any],
    asset_prefix: str,
    map_positions_version: str,
) -> str:
    """按 module_priority 白名单顺序拼接中段模块 HTML。"""
    module_renderers = {
        "district_map": render_district_overview,
        "primary_risks": render_primary_risks,
        "secondary_risks": render_secondary_risks,
        "forecast_trend": render_forecast_10d_summary,
        "district_table": render_district_table,
        "guidance": render_guidance,
    }
    rendered_modules = []
    seen_modules: set[str] = set()

    for module_key in view_model["module_priority"]:
        if module_key not in module_renderers:
            raise ValueError(f"未知模块 key：{module_key}。")
        if module_key in seen_modules:
            raise ValueError(f"module_priority 中存在重复模块：{module_key}。")
        seen_modules.add(module_key)
        if module_key == "district_map":
            rendered_modules.append(
                render_district_overview(view_model, asset_prefix, map_positions_version)
            )
        else:
            rendered_modules.append(module_renderers[module_key](view_model))

    return "\n".join(rendered_modules)


def build_page_template_values(
    report_data: dict[str, Any],
    view_model: dict[str, Any],
    asset_prefix: str,
    archive_link: str,
    map_positions_version: str,
) -> dict[str, str]:
    """生成新版日报模板需要的所有占位符。"""
    meta = view_model["meta"]
    page_state = view_model["page_state"]
    hero = view_model["hero"]
    display_labels = view_model["display_labels"]
    mock_notice = meta.get("mock_notice", "") if meta.get("is_mock") else ""
    data_status_label = label_for(display_labels, "data_status", meta.get("data_status"))
    hero_risk_level_label = hero.get("risk_level_text") or label_for(
        display_labels, "risk_level", hero.get("risk_level")
    )
    navigation_prefix = archive_link[: -len("history.html")] if archive_link.endswith("history.html") else ""

    return {
        "asset_prefix": asset_prefix,
        "archive_link": archive_link,
        "site_title": escape_text(f"完整日报｜{report_data['city']}气象风险日报"),
        "page_description": escape_text(
            f"{meta.get('report_date_text', report_data['report_date'])}{report_data['city']}完整气象风险日报，包含区县地图、风险研判、未来趋势和保险防灾指引。"
        ),
        "SITE_NAV_HTML": render_site_navigation("report", navigation_prefix),
        "company_name": escape_text(report_data["company_name"]),
        "report_name": escape_text(f"{report_data['city']}气象风险日报"),
        "report_date": escape_text(meta.get("report_date_text", report_data["report_date"])),
        "update_time": escape_text(meta.get("update_time", report_data["issue_time"])),
        "generated_time": escape_text(meta.get("generated_time", "")),
        "data_status": escape_text(data_status_label),
        "data_status_raw": attr_value(meta.get("data_status", "")),
        "mock_notice": escape_text(mock_notice),
        "weather_mode": attr_value(page_state.get("primary_weather_mode", "")),
        "severity": attr_value(page_state.get("severity", "")),
        "risk_level": attr_value(hero.get("risk_level", "")),
        "hero_eyebrow": escape_text(hero.get("eyebrow", "")),
        "hero_title": escape_text(hero.get("title", "")),
        "hero_subtitle": escape_text(hero.get("subtitle", "")),
        "hero_summary": escape_text(hero.get("summary", "")),
        "hero_key_judgement": escape_text(hero.get("key_judgement", "")),
        "hero_affected_area_text": escape_text(hero.get("affected_area_text", "")),
        "hero_duration_text": escape_text(hero.get("duration_text", "")),
        "hero_risk_level_text": escape_text(hero_risk_level_label),
        "FEATURED_METRICS_HTML": render_featured_metrics(view_model),
        "MAIN_MODULES_HTML": render_main_modules(
            view_model,
            asset_prefix,
            map_positions_version,
        ),
        "FORECAST_7D_HTML": render_forecast_7d(view_model),
        "SERVICE_HTML": render_service(view_model, asset_prefix),
        "SOURCES_HTML": render_sources(view_model),
        "DISCLAIMER_HTML": render_disclaimer(view_model),
        "REPORT_DATA_JSON": serialize_report_data_for_html(view_model),
    }


def build_legacy_template_values(report_data: dict[str, Any], view_model: dict[str, Any]) -> dict[str, str]:
    """继续准备旧模板需要的变量，保证当前页面生成链路不失效。"""
    return {
        "title": escape_text(f"{report_data['city']}气象风险日报"),
        "company_name": escape_text(report_data["company_name"]),
        "report_date": escape_text(report_data["report_date"]),
        "issue_time": escape_text(report_data["issue_time"]),
        "city": escape_text(report_data["city"]),
        "overall_risk_level": escape_text(report_data["overall_risk_level"]),
        "weather_summary": escape_text(report_data["weather_summary"]),
        "temperature_range": f'{escape_text(report_data["temperature"]["min"])}℃ - {escape_text(report_data["temperature"]["max"])}℃',
        "precipitation": escape_text(report_data["precipitation"]),
        "wind": escape_text(report_data["wind"]),
        "warnings": render_warnings(report_data.get("warnings", [])),
        "focus_areas": render_list(report_data.get("focus_areas", []), "tag"),
        "insurance_tips": render_list(report_data.get("insurance_tips", [])),
        "data_sources": render_list(report_data.get("data_sources", [])),
        "REPORT_DATA_JSON": serialize_report_data_for_html(view_model),
    }


def render_site_page(
    site_template: str,
    report_data: dict[str, Any],
    view_model: dict[str, Any],
    page_key: str,
    page_title: str,
    page_description: str,
    page_content_html: str,
    asset_versions: dict[str, str],
) -> str:
    """把页面内容放入统一网站外壳，不重新读取或分析日报数据。"""
    meta = view_model["meta"]
    hero = view_model["hero"]
    page_state = view_model["page_state"]
    display_labels = view_model["display_labels"]
    data_status_label = label_for(display_labels, "data_status", meta.get("data_status"))
    mock_notice = meta.get("mock_notice", "") if meta.get("is_mock") else ""

    values = {
        "PAGE_TITLE": escape_text(page_title),
        "PAGE_DESCRIPTION": escape_text(page_description),
        "PAGE_KEY": attr_value(page_key),
        "PAGE_CONTENT_HTML": page_content_html,
        "SITE_NAV_HTML": render_site_navigation(page_key),
        "asset_prefix": "assets",
        "company_name": escape_text(report_data["company_name"]),
        "report_name": escape_text(f"{report_data['city']}气象风险日报"),
        "report_date": escape_text(meta.get("report_date_text", report_data["report_date"])),
        "update_time": escape_text(meta.get("update_time", report_data["issue_time"])),
        "generated_time": escape_text(meta.get("generated_time", "")),
        "data_status": escape_text(data_status_label),
        "data_status_raw": attr_value(meta.get("data_status", "")),
        "mock_notice": escape_text(mock_notice),
        "weather_mode": attr_value(page_state.get("primary_weather_mode", "")),
        "severity": attr_value(page_state.get("severity", "")),
        "risk_level": attr_value(hero.get("risk_level", "")),
        "REPORT_DATA_JSON": serialize_report_data_for_html(view_model),
        **asset_versions,
    }
    return render_template(site_template, values)


def generate_current_site_pages(
    site_template: str,
    report_data: dict[str, Any],
    view_model: dict[str, Any],
    asset_versions: dict[str, str],
) -> list[str]:
    """通过明确白名单一次生成当前日期的六个网站浏览页面。"""
    map_positions_version = asset_versions["MAP_POSITIONS_VERSION"]
    page_specs = {
        "overview": {
            "filename": "index.html",
            "title": "今日总览｜重庆市气象风险日报",
            "description": "查看今日重庆主要天气、核心风险、重点区县、未来趋势和中华财险防灾提示。",
            "renderer": lambda: render_overview_page_content(
                view_model, "assets", map_positions_version
            ),
        },
        "map": {
            "filename": "map.html",
            "title": "区县风险地图｜重庆市气象风险日报",
            "description": "查看重庆37区县气象风险地图、重点区县标记、风险统计和区域筛选。",
            "renderer": lambda: render_map_page_content(
                view_model, "assets", map_positions_version
            ),
        },
        "risks": {
            "filename": "risks.html",
            "title": "预警风险研判｜重庆市气象风险日报",
            "description": "查看今日主要气象风险、次生灾害风险、影响区县、证据和保险关注点。",
            "renderer": lambda: render_risks_page_content(view_model),
        },
        "districts": {
            "filename": "districts.html",
            "title": "区县精细天气｜重庆市气象风险日报",
            "description": "搜索和比较重庆37区县天气、温度、降水、风力、湿度、能见度和风险排序。",
            "renderer": lambda: render_districts_page_content(view_model),
        },
        "forecast": {
            "filename": "forecast.html",
            "title": "未来天气趋势｜重庆市气象风险日报",
            "description": "查看重庆未来10天温度与降水趋势、极端天气日和未来7天天气速览。",
            "renderer": lambda: render_forecast_page_content(view_model),
        },
        "guidance": {
            "filename": "guidance.html",
            "title": "保险防灾指引｜重庆市气象风险日报",
            "description": "查看企业、农业和个人客户根据今日气象风险生成的中华财险防灾指引。",
            "renderer": lambda: render_guidance_page_content(view_model),
        },
    }

    generated_files = []
    for page_key, spec in page_specs.items():
        try:
            content_html = spec["renderer"]()
            page_html = render_site_page(
                site_template,
                report_data,
                view_model,
                page_key,
                spec["title"],
                spec["description"],
                content_html,
                asset_versions,
            )
            write_text(WEBSITE_DIR / spec["filename"], page_html)
            generated_files.append(spec["filename"])
        except Exception as exc:
            raise RuntimeError(f"页面 {spec['filename']} 生成失败：{exc}") from exc

    return generated_files


def copy_assets() -> None:
    """把项目 assets 目录复制到 website/assets，方便 GitHub Pages 直接展示。"""
    if WEBSITE_ASSETS_DIR.exists():
        shutil.rmtree(WEBSITE_ASSETS_DIR)
    shutil.copytree(SOURCE_ASSETS_DIR, WEBSITE_ASSETS_DIR)


def load_history() -> list[dict[str, str]]:
    """读取历史报告索引；如果不存在，就从空列表开始。"""
    if not REPORT_INDEX_FILE.exists():
        return []
    return json.loads(REPORT_INDEX_FILE.read_text(encoding="utf-8"))


def save_history(history: list[dict[str, str]]) -> None:
    """保存历史报告索引，供历史页面和后续功能使用。"""
    REPORT_INDEX_FILE.parent.mkdir(parents=True, exist_ok=True)
    REPORT_INDEX_FILE.write_text(
        json.dumps(history, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def update_history(
    report_date: str,
    title: str,
    path: str,
    overall_risk: str,
    primary_weather: str,
    report_heading: str,
) -> list[dict[str, str]]:
    """把当天报告写入历史索引，重复生成同一天时会覆盖旧记录。"""
    history = [item for item in load_history() if item.get("date") != report_date]
    history.append(
        {
            "date": report_date,
            "title": title,
            "path": path,
            "overall_risk": overall_risk,
            "primary_weather": primary_weather,
            "report_heading": report_heading,
        }
    )
    history.sort(key=lambda item: item["date"], reverse=True)
    save_history(history)
    return history


def build_archive_items(history: list[dict[str, str]]) -> str:
    """把历史索引渲染为历史页面中的链接列表。"""
    if not history:
        return '<p class="empty">暂无历史日报。</p>'

    items = []
    for item in history:
        items.append(
            "\n".join(
                [
                    '<li class="archive-item">',
                    f'  <p class="archive-date">{escape_text(item.get("date", ""))}</p>',
                    f'  <h2>{escape_text(item.get("report_heading") or item.get("title", "完整气象风险日报"))}</h2>',
                    '  <dl class="archive-summary">',
                    f'    <div><dt>总体风险</dt><dd>{escape_text(item.get("overall_risk", "未记录"))}</dd></div>',
                    f'    <div><dt>主要天气</dt><dd>{escape_text(item.get("primary_weather", "未记录"))}</dd></div>',
                    "  </dl>",
                    f'  <a class="section-link" href="{escape_text(item["path"])}">打开完整日报</a>',
                    "</li>",
                ]
            )
        )
    return "\n".join(items)


def build_report() -> dict[str, Any]:
    """一次读取日报并生成当前多页面网站、完整日报和历史归档。"""
    print("[1/8] 读取日报数据")
    report_data = load_report_data()

    print("[2/8] 校验数据结构")
    validate_report_data(report_data)

    print("[3/8] 构建页面视图模型")
    view_model = build_view_model(report_data)
    report_data_json = serialize_report_data_for_html(view_model)
    report_template = read_text(REPORT_TEMPLATE_FILE)
    archive_template = read_text(ARCHIVE_TEMPLATE_FILE)
    site_template = read_text(SITE_PAGE_TEMPLATE_FILE)

    print("[4/8] 计算静态资源版本")
    report_date = report_data["report_date"]
    year, month, day = report_date.split("-")
    report_title = f"{report_data['city']}气象风险日报"
    history_report_path = f"reports/{year}/{month}/{day}/index.html"
    history_report_file = WEBSITE_DIR / history_report_path
    asset_versions = {
        "STYLE_VERSION": get_asset_version(SOURCE_ASSETS_DIR / "style.css"),
        "SCRIPT_VERSION": get_asset_version(SOURCE_ASSETS_DIR / "main.js"),
        "MAP_POSITIONS_VERSION": get_asset_version(
            SOURCE_ASSETS_DIR / "maps" / "district-marker-positions.json"
        ),
    }

    print("[5/8] 生成当前网站浏览页面")
    generated_site_pages = generate_current_site_pages(
        site_template,
        report_data,
        view_model,
        asset_versions,
    )

    common_values = build_legacy_template_values(report_data, view_model)
    common_values["REPORT_DATA_JSON"] = report_data_json

    print("[6/8] 生成当前完整日报和历史完整日报")
    current_report_html = render_template(
        report_template,
        {
            **common_values,
            **asset_versions,
            **build_page_template_values(
                report_data,
                view_model,
                "assets",
                "history.html",
                asset_versions["MAP_POSITIONS_VERSION"],
            ),
        },
    )
    history_report_html = render_template(
        report_template,
        {
            **common_values,
            **asset_versions,
            **build_page_template_values(
                report_data,
                view_model,
                "../../../../assets",
                "../../../../history.html",
                asset_versions["MAP_POSITIONS_VERSION"],
            ),
        },
    )

    write_text(WEBSITE_DIR / "report.html", current_report_html)
    write_text(history_report_file, history_report_html)

    print("[7/8] 更新历史归档")
    primary_weather_label = label_for(
        view_model["display_labels"],
        "weather_mode",
        view_model["weather_mode"].get("primary"),
    )
    history = update_history(
        report_date,
        report_title,
        history_report_path,
        view_model["hero"].get("risk_level_text", report_data.get("overall_risk_level", "")),
        primary_weather_label,
        view_model["hero"].get("title", report_title),
    )
    archive_html = render_template(
        archive_template,
        {
            "PAGE_TITLE": "历史日报｜重庆市气象风险日报",
            "PAGE_DESCRIPTION": "查看中华财险重庆分公司重庆市气象风险日报历史归档和完整日报。",
            "title": "历史气象风险日报",
            "company_name": escape_text(report_data["company_name"]),
            "report_name": escape_text(report_title),
            "report_date": escape_text(view_model["meta"].get("report_date_text", report_date)),
            "update_time": escape_text(view_model["meta"].get("update_time", "")),
            "generated_time": escape_text(view_model["meta"].get("generated_time", "")),
            "data_status": escape_text(
                label_for(
                    view_model["display_labels"],
                    "data_status",
                    view_model["meta"].get("data_status"),
                )
            ),
            "data_status_raw": attr_value(view_model["meta"].get("data_status", "")),
            "mock_notice": escape_text(
                view_model["meta"].get("mock_notice", "")
                if view_model["meta"].get("is_mock")
                else ""
            ),
            "weather_mode": attr_value(view_model["page_state"].get("primary_weather_mode", "")),
            "severity": attr_value(view_model["page_state"].get("severity", "")),
            "risk_level": attr_value(view_model["hero"].get("risk_level", "")),
            "SITE_NAV_HTML": render_site_navigation("history"),
            "archive_items": build_archive_items(history),
            "asset_prefix": "assets",
            "REPORT_DATA_JSON": report_data_json,
            **asset_versions,
        },
    )
    write_text(WEBSITE_DIR / "history.html", archive_html)

    print("[8/8] 复制静态资源")
    # GitHub Pages 不需要 Jekyll 处理，保留静态文件原样发布。
    write_text(WEBSITE_DIR / ".nojekyll", "")
    copy_assets()

    print(f"已生成当前浏览页面：{', '.join(generated_site_pages)}")

    return view_model


if __name__ == "__main__":
    try:
        build_report()
        print("已生成多页面网站、当前完整日报、历史索引和历史完整日报。")
    except Exception as exc:
        print(f"生成失败：{exc}")
        raise
