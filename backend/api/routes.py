from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse

from backend.models.schemas import DashboardStats, ReportRequest, RunRequest
from backend.services.distributor import distribute_report
from backend.services.pipeline import run_pipeline
from backend.services.reporting import save_docx_report, save_report
from backend.services.sources import load_sources
from backend.storage import db

router = APIRouter()


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/stats", response_model=DashboardStats)
def stats() -> dict:
    db.init_db()
    return db.stats(source_count=len(load_sources()))


@router.get("/sources")
def sources() -> list[dict]:
    return [source.model_dump() for source in load_sources()]


@router.get("/items")
def items(limit: int = 50) -> list[dict]:
    db.init_db()
    return db.list_raw_items(limit=limit)


@router.get("/insights")
def insights(
    limit: int = 50,
    days: int | None = None,
    source_ids: str | None = None,
    categories: str | None = None,
    market: str | None = None,
    min_impact: int = 1,
) -> list[dict]:
    db.init_db()
    return db.list_insights(
        limit=limit,
        days=days,
        source_ids=_split_csv(source_ids),
        categories=_split_csv(categories),
        market=market,
        min_impact=min_impact,
    )


@router.get("/source-health")
def source_health(limit: int = 100) -> list[dict]:
    db.init_db()
    return db.list_source_health(limit=limit)


@router.get("/categories")
def categories() -> list[str]:
    db.init_db()
    return db.list_categories()


@router.post("/run")
def run(request: RunRequest) -> dict:
    return run_pipeline(
        days=request.days,
        make_report=request.make_report,
        analyze_limit=request.analyze_limit,
    ).model_dump()


@router.post("/reports")
def create_report(request: ReportRequest) -> dict:
    db.init_db()
    path = save_report(
        days=request.days,
        title=request.title,
        source_ids=request.source_ids,
        categories=request.categories,
        market=None if request.market == "all" else request.market,
        min_impact=request.min_impact,
        cycle=request.cycle,
    )
    return {"path": path}


@router.post("/reports/download")
def download_report(request: ReportRequest) -> FileResponse:
    db.init_db()
    path = save_docx_report(
        days=request.days,
        title=request.title,
        source_ids=request.source_ids,
        categories=request.categories,
        market=None if request.market == "all" else request.market,
        min_impact=request.min_impact,
        cycle=request.cycle,
    )
    filename = Path(path).name
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=filename,
    )


@router.get("/reports/latest", response_class=PlainTextResponse)
def latest_report() -> str:
    report = db.latest_report()
    if not report:
        raise HTTPException(status_code=404, detail="No report has been generated yet.")
    path = Path(report["path"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="Report file is missing.")
    if path.suffix.lower() != ".md":
        return f"Latest report is a binary file: {path.name}\nPath: {path}"
    return path.read_text(encoding="utf-8")


@router.post("/reports/latest/distribute")
def distribute_latest() -> dict:
    report = db.latest_report()
    if not report:
        raise HTTPException(status_code=404, detail="No report has been generated yet.")
    return distribute_report(report["path"])


def _split_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]
