from __future__ import annotations

from backend.models.schemas import PipelineResult
from backend.services.analyzer import analyze_item
from backend.services.collector import collect_source_with_health
from backend.services.reporting import save_report
from backend.services.sources import load_sources
from backend.storage import db


def run_pipeline(days: int = 7, make_report: bool = True, analyze_limit: int = 200) -> PipelineResult:
    db.init_db()
    sources = load_sources()
    collected_count = 0
    new_count = 0
    for source in sources:
        items, health_rows = collect_source_with_health(source)
        for health in health_rows:
            db.insert_source_health(health)
        collected_count += len(items)
        for item in items:
            inserted_id = db.insert_raw_item(item)
            if inserted_id:
                new_count += 1
    analyzed = 0
    for item in db.list_raw_items(limit=analyze_limit, only_unanalyzed=True):
        insight = analyze_item(item)
        if db.insert_insight(insight):
            analyzed += 1
    report_path = save_report(days=days) if make_report else None
    return PipelineResult(
        collected=collected_count,
        new_items=new_count,
        analyzed=analyzed,
        report_path=report_path,
    )
