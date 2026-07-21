"""
多天气情景预览页面生成脚本。

该脚本只用于本地开发验收，不写入正式首页、不写入历史日报、不更新历史索引。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import generate_report as report


# 情景顺序固定，方便人工验收时逐个打开页面对比。
SCENARIOS = [
    {
        "key": "severe_convection",
        "name": "强对流",
        "data_file": report.DATA_FILE,
    },
    {
        "key": "heat",
        "name": "高温",
        "data_file": report.ROOT_DIR / "data" / "scenarios" / "heat.json",
    },
    {
        "key": "heavy_rain",
        "name": "强降雨",
        "data_file": report.ROOT_DIR / "data" / "scenarios" / "heavy_rain.json",
    },
    {
        "key": "fog",
        "name": "大雾",
        "data_file": report.ROOT_DIR / "data" / "scenarios" / "fog.json",
    },
    {
        "key": "cold_snow",
        "name": "低温冰雪",
        "data_file": report.ROOT_DIR / "data" / "scenarios" / "cold_snow.json",
    },
    {
        "key": "normal",
        "name": "普通天气",
        "data_file": report.ROOT_DIR / "data" / "scenarios" / "normal.json",
    },
]

SCENARIO_OUTPUT_DIR = report.WEBSITE_DIR / "scenario-previews"


def build_asset_versions() -> dict[str, str]:
    """从源码 assets 目录计算稳定资源版本，避免使用 website 中的旧副本。"""
    return {
        "STYLE_VERSION": report.get_asset_version(report.SOURCE_ASSETS_DIR / "style.css"),
        "SCRIPT_VERSION": report.get_asset_version(report.SOURCE_ASSETS_DIR / "main.js"),
        "MAP_POSITIONS_VERSION": report.get_asset_version(
            report.SOURCE_ASSETS_DIR / "maps" / "district-marker-positions.json"
        ),
    }


def render_scenario_page(
    scenario: dict[str, Any],
    report_data: dict[str, Any],
    view_model: dict[str, Any],
    asset_versions: dict[str, str],
) -> None:
    """使用正式日报模板生成单个情景页面。"""
    report_template = report.read_text(report.REPORT_TEMPLATE_FILE)
    common_values = report.build_legacy_template_values(report_data, view_model)
    common_values["REPORT_DATA_JSON"] = report.serialize_report_data_for_html(view_model)

    html = report.render_template(
        report_template,
        {
            **common_values,
            **asset_versions,
            **report.build_page_template_values(
                report_data,
                view_model,
                "../../assets",
                "../../history.html",
                asset_versions["MAP_POSITIONS_VERSION"],
            ),
        },
    )
    report.write_text(SCENARIO_OUTPUT_DIR / scenario["key"] / "index.html", html)


def render_preview_index(results: list[dict[str, Any]], asset_versions: dict[str, str]) -> None:
    """生成情景预览索引页，明确标注所有页面均为模拟数据。"""
    rows = []
    for item in results:
        rows.append(
            "\n".join(
                [
                    '<article class="archive-item scenario-preview-item">',
                    f'  <h2>{report.escape_text(item["name"])}</h2>',
                    f'  <p>weather_mode.primary：{report.escape_text(item["weather_mode"])}</p>',
                    f'  <p>总体风险：{report.escape_text(item["overall_risk_level"])}</p>',
                    f'  <p>主标题：{report.escape_text(item["hero_title"])}</p>',
                    f'  <p>数据文件：{report.escape_text(item["data_file"])}</p>',
                    f'  <a href="{report.escape_text(item["key"])}/index.html">打开预览</a>',
                    "</article>",
                ]
            )
        )

    html = "\n".join(
        [
            "<!doctype html>",
            '<html lang="zh-CN">',
            "  <head>",
            '    <meta charset="utf-8" />',
            '    <meta name="viewport" content="width=device-width, initial-scale=1" />',
            "    <title>多天气情景预览</title>",
            f'    <link rel="stylesheet" href="../assets/style.css?v={asset_versions["STYLE_VERSION"]}" />',
            "  </head>",
            '  <body data-weather-mode="normal" data-severity="low" data-risk-level="low" data-data-status="normal">',
            '    <main class="page report-page scenario-preview-index">',
            '      <header class="site-header">',
            '        <div class="brand">',
            '          <img class="logo" src="../assets/logo.png" alt="中华财险重庆分公司" />',
            "          <div>",
            '            <p class="eyebrow">中华财险重庆分公司</p>',
            "            <h1>多天气情景预览</h1>",
            "          </div>",
            "        </div>",
            "      </header>",
            '      <section class="mock-notice" aria-label="模拟数据说明">',
            "        <p>以下页面均为开发测试模拟情景，不代表真实天气。</p>",
            "      </section>",
            '      <section class="archive-list">',
            "\n".join(rows),
            "      </section>",
            "    </main>",
            "  </body>",
            "</html>",
        ]
    )
    report.write_text(SCENARIO_OUTPUT_DIR / "index.html", html)


def generate_scenario_previews() -> list[dict[str, Any]]:
    """依次生成六套情景预览，并返回索引页需要的摘要数据。"""
    asset_versions = build_asset_versions()
    results: list[dict[str, Any]] = []

    for index, scenario in enumerate(SCENARIOS, start=1):
        print(f"[{index}/6] 生成{scenario['name']}情景")
        try:
            report_data = report.load_report_data(scenario["data_file"])
            report.validate_report_data(report_data)
            view_model = report.build_view_model(report_data)
            render_scenario_page(scenario, report_data, view_model, asset_versions)
        except Exception as exc:
            raise RuntimeError(f"{scenario['name']}情景生成失败，数据文件：{scenario['data_file']}，原因：{exc}") from exc

        results.append(
            {
                "key": scenario["key"],
                "name": scenario["name"],
                "data_file": str(scenario["data_file"].relative_to(report.ROOT_DIR)),
                "weather_mode": view_model["weather_mode"]["primary"],
                "overall_risk_level": report_data.get("overall_risk_level", ""),
                "hero_title": view_model["hero"].get("title", ""),
                "module_priority": view_model["module_priority"],
            }
        )

    render_preview_index(results, asset_versions)
    print("已生成 website/scenario-previews/index.html 和六个情景预览页面。")
    return results


if __name__ == "__main__":
    try:
        generate_scenario_previews()
    except Exception as exc:
        print(f"情景预览生成失败：{exc}")
        raise
