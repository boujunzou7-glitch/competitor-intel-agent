from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class SourceTarget(BaseModel):
    type: Literal["rss", "html"]
    url: str | None = None
    quality_tier: Literal["high", "medium", "low"] = "medium"
    parser: str | None = None


class CompetitorSource(BaseModel):
    id: str
    name: str
    domain: str
    market: Literal["domestic", "overseas"] = "overseas"
    category: str = "ecommerce_ai"
    priority: int = Field(default=3, ge=1, le=5)
    targets: list[SourceTarget]


class RawItem(BaseModel):
    id: int | None = None
    source_id: str
    source_name: str
    market: str = "overseas"
    target_type: str = ""
    target_url: str = ""
    quality_tier: str = "medium"
    title: str
    url: str
    content: str
    published_at: str | None = None
    collected_at: str | None = None
    fingerprint: str


class SourceHealth(BaseModel):
    source_id: str
    source_name: str
    market: str
    target_type: str
    target_url: str
    quality_tier: str
    status: Literal["success", "failed", "skipped"]
    collected_count: int = 0
    error_message: str | None = None
    started_at: str
    finished_at: str


class Insight(BaseModel):
    id: int | None = None
    item_id: int
    source_name: str
    title: str
    url: str
    summary: str
    category: str
    user_segment: str = "未识别"
    product_module: str = "综合"
    competitor_intent: str = "未识别"
    impact_score: int = Field(ge=1, le=5)
    confidence_score: int = Field(default=3, ge=1, le=5)
    pm_takeaway: str
    inspiration: str = ""
    opportunity_score: int = Field(default=3, ge=1, le=5)
    enter_opportunity_pool: bool = False
    agent_scores: dict[str, int] = Field(default_factory=dict)
    suggested_actions: list[str] = Field(default_factory=list)
    created_at: str | None = None


class PipelineResult(BaseModel):
    collected: int
    new_items: int
    analyzed: int
    report_path: str | None = None


class ReportRequest(BaseModel):
    days: int = Field(default=7, ge=1, le=90)
    title: str | None = None
    market: Literal["all", "domestic", "overseas"] = "all"
    source_ids: list[str] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)
    min_impact: int = Field(default=1, ge=1, le=5)
    cycle: Literal["daily", "weekly", "monthly", "custom"] = "weekly"


class RunRequest(BaseModel):
    days: int = Field(default=7, ge=1, le=90)
    make_report: bool = True
    analyze_limit: int = Field(default=200, ge=0, le=500)


class DashboardStats(BaseModel):
    sources: int
    raw_items: int
    insights: int
    latest_report: str | None = None
    updated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
