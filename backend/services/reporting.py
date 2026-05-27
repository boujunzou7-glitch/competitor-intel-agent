from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from backend.core.config import settings
from backend.storage import db


def _actions(value: str) -> list[str]:
    return [line.strip("- ").strip() for line in value.splitlines() if line.strip()]


def _fetch_report_insights(
    days: int,
    source_ids: list[str] | None,
    categories: list[str] | None,
    market: str | None,
    min_impact: int,
) -> list[dict]:
    return db.list_insights(
        limit=200,
        days=days,
        source_ids=source_ids or [],
        categories=categories or [],
        market=market,
        min_impact=min_impact,
    )


def _cycle_name(cycle: str) -> str:
    return {"daily": "日报", "weekly": "周报", "monthly": "月报", "custom": "自定义报告"}.get(cycle, "周报")


def _market_label(market: str | None) -> str:
    return {"domestic": "国内市场", "overseas": "海外市场", None: "国内优先，海外对照"}.get(market, "全部市场")


def _filter_text(
    source_ids: list[str] | None,
    categories: list[str] | None,
    market: str | None,
    min_impact: int,
) -> str:
    filters = []
    if source_ids:
        filters.append(f"竞品源 {len(source_ids)} 个")
    if categories:
        filters.append("赛道：" + "、".join(categories))
    if market:
        filters.append("市场：" + _market_label(market))
    if min_impact > 1:
        filters.append(f"影响分 >= {min_impact}")
    return "；".join(filters) if filters else "全部"


def _top(rows: list[dict], limit: int) -> list[dict]:
    return sorted(
        rows,
        key=lambda row: (
            row.get("impact_score", 0),
            row.get("opportunity_score", 0),
            row.get("confidence_score", 0),
        ),
        reverse=True,
    )[:limit]


def _counter(rows: list[dict], key: str) -> Counter:
    return Counter(row.get(key) or "未识别" for row in rows)


def _fmt_counter(counter: Counter, limit: int = 3) -> str:
    if not counter:
        return "暂无"
    return "、".join(f"{name} {count} 条" for name, count in counter.most_common(limit))


def _source_health_brief() -> dict:
    rows = db.list_source_health(limit=100)
    success = [row for row in rows if row.get("status") == "success"]
    failed = [row for row in rows if row.get("status") == "failed"]
    return {
        "total": len(rows),
        "success": len(success),
        "failed": len(failed),
        "failed_names": [row.get("source_name", "未知来源") for row in failed[:5]],
    }


def _report_metrics(insights: list[dict]) -> dict:
    high_impact = [row for row in insights if row.get("impact_score", 0) >= 4]
    opportunity_pool = [row for row in insights if row.get("enter_opportunity_pool")]
    low_confidence = [row for row in insights if row.get("confidence_score", 3) <= 2]
    return {
        "total": len(insights),
        "domestic": sum(1 for row in insights if row.get("market") == "domestic"),
        "overseas": sum(1 for row in insights if row.get("market") == "overseas"),
        "high_impact": len(high_impact),
        "opportunity_pool": len(opportunity_pool),
        "low_confidence": len(low_confidence),
        "avg_impact": round(mean([row.get("impact_score", 0) for row in insights]), 1) if insights else 0,
        "top_categories": _counter(insights, "category"),
        "top_modules": _counter(insights, "product_module"),
    }


def _append_market_focus(paragraphs: list[tuple[str, str]], title: str, rows: list[dict], limit: int) -> None:
    paragraphs.append(("heading1", title))
    if not rows:
        paragraphs.append(("body", "当前筛选范围内暂无匹配信号。"))
        return
    for idx, row in enumerate(_top(rows, limit), start=1):
        paragraphs.append(
            (
                "bullet",
                f"{idx}. {row['source_name']}｜{row['title']}｜{row['pm_takeaway']} "
                f"机会分 {row.get('opportunity_score', 3)}/5，置信度 {row.get('confidence_score', 3)}/5。",
            )
        )


def build_integrated_report(
    days: int = 7,
    title: str | None = None,
    source_ids: list[str] | None = None,
    categories: list[str] | None = None,
    market: str | None = None,
    min_impact: int = 1,
    cycle: str = "weekly",
) -> tuple[str, list[tuple[str, str]]]:
    insights = _fetch_report_insights(days, source_ids, categories, market, min_impact)
    metrics = _report_metrics(insights)
    health = _source_health_brief()
    cycle_name = _cycle_name(cycle)
    report_title = title or f"电商 AIGC 竞品情报{cycle_name} - 近 {days} 天"
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    domestic = [row for row in insights if row.get("market") == "domestic"]
    overseas = [row for row in insights if row.get("market") == "overseas"]

    paragraphs: list[tuple[str, str]] = [
        ("title", report_title),
        ("meta", f"生成时间：{created_at}"),
        ("meta", f"报告范围：{_market_label(market)}；筛选条件：{_filter_text(source_ids, categories, market, min_impact)}"),
        ("heading1", "0. 本期仪表盘"),
        (
            "body",
            f"覆盖洞察 {metrics['total']} 条，其中国内 {metrics['domestic']} 条、海外 {metrics['overseas']} 条；"
            f"高影响信号 {metrics['high_impact']} 条，进入机会池 {metrics['opportunity_pool']} 条，"
            f"平均影响分 {metrics['avg_impact']}/5。",
        ),
        (
            "body",
            f"采集健康：最近 {health['total']} 个监控任务中，成功 {health['success']} 个、失败 {health['failed']} 个。"
            + (f"需关注失败源：{'、'.join(health['failed_names'])}。" if health["failed_names"] else ""),
        ),
        ("heading1", "一、执行摘要"),
    ]

    if not insights:
        paragraphs.append(("body", "暂无可用洞察。请先运行采集分析任务，或放宽时间范围、市场和影响分筛选条件。"))
        return report_title, paragraphs

    domestic_brief = (
        f"国内市场已有 {metrics['domestic']} 条可跟进信号"
        if metrics["domestic"]
        else "国内市场本期暂未出现高影响信号"
    )
    overseas_brief = (
        f"海外 benchmark 提供 {metrics['overseas']} 条对照信号"
        if metrics["overseas"]
        else "海外 benchmark 本期暂无匹配信号"
    )
    paragraphs.extend(
        [
            (
                "body",
                f"{domestic_brief}，{overseas_brief}。赛道分布为：{_fmt_counter(metrics['top_categories'])}；"
                f"产品模块分布为：{_fmt_counter(metrics['top_modules'])}。",
            ),
            (
                "body",
                "建议把本报告用于产品例会、机会池更新和下一轮调研排期，而不是逐条新闻归档；优先处理高影响、高机会分且置信度较高的信号。",
            ),
        ]
    )

    _append_market_focus(paragraphs, "二、国内市场优先观察", domestic, 6)
    _append_market_focus(paragraphs, "三、海外 benchmark 对照", overseas, 4)

    paragraphs.append(("heading1", "四、趋势与机会池"))
    opportunity_rows = [
        row
        for row in insights
        if row.get("enter_opportunity_pool") or row.get("opportunity_score", 0) >= 4 or row.get("impact_score", 0) >= 4
    ]
    if opportunity_rows:
        for row in _top(opportunity_rows, 6):
            paragraphs.append(
                (
                    "bullet",
                    f"{row.get('product_module', '综合模块')}｜{row.get('inspiration') or row['pm_takeaway']} "
                    f"来源：{row['source_name']}。",
                )
            )
    else:
        paragraphs.append(("body", "本期暂无明显高机会信号，建议继续观察下一周期是否出现正式发布、案例或商业化动作。"))

    paragraphs.append(("heading1", "五、风险与不确定性"))
    if metrics["low_confidence"] or health["failed"]:
        if metrics["low_confidence"]:
            paragraphs.append(("bullet", f"有 {metrics['low_confidence']} 条洞察置信度偏低，需要二次人工复核原始页面。"))
        if health["failed"]:
            paragraphs.append(("bullet", "部分监控源采集失败，可能导致本期覆盖不完整，建议优先检查官方页面结构变化或访问超时。"))
    else:
        paragraphs.append(("body", "当前洞察置信度和采集健康度整体可接受，主要风险来自公开页面信息粒度不足。"))

    paragraphs.append(("heading1", "六、下周期行动清单"))
    action_seen = set()
    for row in _top(insights, 30):
        for action in _actions(row["suggested_actions"]):
            if action and action not in action_seen:
                action_seen.add(action)
                paragraphs.append(("bullet", action))
            if len(action_seen) >= 8:
                break
        if len(action_seen) >= 8:
            break
    if not action_seen:
        paragraphs.append(("bullet", "补充更多国内官方 changelog、帮助中心和产品博客源，提高信号覆盖。"))

    paragraphs.append(("heading1", "七、证据附录"))
    for row in _top(insights, 10):
        paragraphs.append(
            (
                "bullet",
                f"{row['source_name']}｜{row['title']}｜{row.get('category', '综合动态')}｜{row['url']}",
            )
        )
    return report_title, paragraphs


def build_markdown_report(
    days: int = 7,
    title: str | None = None,
    source_ids: list[str] | None = None,
    categories: list[str] | None = None,
    market: str | None = None,
    min_impact: int = 1,
    cycle: str = "weekly",
) -> tuple[str, str]:
    report_title, paragraphs = build_integrated_report(
        days=days,
        title=title,
        source_ids=source_ids,
        categories=categories,
        market=market,
        min_impact=min_impact,
        cycle=cycle,
    )
    lines: list[str] = []
    for style, text in paragraphs:
        if style == "title":
            lines.extend([f"# {text}", ""])
        elif style == "heading1":
            lines.extend([f"## {text}", ""])
        elif style == "meta":
            lines.append(f"- {text}")
        elif style == "bullet":
            lines.append(f"- {text}")
        else:
            lines.extend([text, ""])
    return report_title, "\n".join(lines).strip() + "\n"


def save_report(
    days: int = 7,
    title: str | None = None,
    source_ids: list[str] | None = None,
    categories: list[str] | None = None,
    market: str | None = None,
    min_impact: int = 1,
    cycle: str = "weekly",
) -> str:
    settings.reports_dir.mkdir(parents=True, exist_ok=True)
    report_title, markdown = build_markdown_report(
        days=days,
        title=title,
        source_ids=source_ids,
        categories=categories,
        market=market,
        min_impact=min_impact,
        cycle=cycle,
    )
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    path = settings.reports_dir / f"competitor_report_{stamp}.md"
    path.write_text(markdown, encoding="utf-8")
    db.insert_report(report_title, str(path), days, datetime.now().isoformat())
    return str(path)


def save_docx_report(
    days: int = 7,
    title: str | None = None,
    source_ids: list[str] | None = None,
    categories: list[str] | None = None,
    market: str | None = None,
    min_impact: int = 1,
    cycle: str = "weekly",
) -> str:
    settings.reports_dir.mkdir(parents=True, exist_ok=True)
    report_title, paragraphs = build_integrated_report(
        days=days,
        title=title,
        source_ids=source_ids,
        categories=categories,
        market=market,
        min_impact=min_impact,
        cycle=cycle,
    )
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    path = settings.reports_dir / f"competitor_report_{stamp}.docx"
    _write_docx(path, paragraphs)
    db.insert_report(report_title, str(path), days, datetime.now().isoformat())
    return str(path)


def _write_docx(path: Path, paragraphs: list[tuple[str, str]]) -> None:
    body = "\n".join(_paragraph_xml(style, text) for style, text in paragraphs)
    document_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    {body}
    <w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>
  </w:body>
</w:document>
"""
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>
"""
    rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
"""
    with ZipFile(path, "w", ZIP_DEFLATED) as docx:
        docx.writestr("[Content_Types].xml", content_types)
        docx.writestr("_rels/.rels", rels)
        docx.writestr("word/document.xml", document_xml)


def _paragraph_xml(style: str, text: str) -> str:
    sizes = {"title": "32", "heading1": "26", "meta": "20", "body": "22", "bullet": "22"}
    bold = style in {"title", "heading1"}
    prefix = "• " if style == "bullet" else ""
    text_xml = escape(prefix + text)
    run_props = f"<w:rPr>{'<w:b/>' if bold else ''}<w:sz w:val=\"{sizes.get(style, '22')}\"/></w:rPr>"
    spacing = '<w:spacing w:after="160"/>'
    return f"<w:p><w:pPr>{spacing}</w:pPr><w:r>{run_props}<w:t>{text_xml}</w:t></w:r></w:p>"
