from __future__ import annotations

import sqlite3
import json
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from backend.core.config import settings
from backend.models.schemas import Insight, RawItem, SourceHealth


def _connect(path: Path | None = None) -> sqlite3.Connection:
    db_path = path or settings.database_path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS raw_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id TEXT NOT NULL,
                source_name TEXT NOT NULL,
                market TEXT DEFAULT 'overseas',
                target_type TEXT DEFAULT '',
                target_url TEXT DEFAULT '',
                quality_tier TEXT DEFAULT 'medium',
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                content TEXT NOT NULL,
                published_at TEXT,
                collected_at TEXT NOT NULL,
                fingerprint TEXT NOT NULL UNIQUE
            );

            CREATE TABLE IF NOT EXISTS insights (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL UNIQUE,
                source_name TEXT NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                summary TEXT NOT NULL,
                category TEXT NOT NULL,
                user_segment TEXT DEFAULT '未识别',
                product_module TEXT DEFAULT '综合',
                competitor_intent TEXT DEFAULT '未识别',
                impact_score INTEGER NOT NULL,
                confidence_score INTEGER DEFAULT 3,
                pm_takeaway TEXT NOT NULL,
                inspiration TEXT DEFAULT '',
                opportunity_score INTEGER DEFAULT 3,
                enter_opportunity_pool INTEGER DEFAULT 0,
                agent_scores TEXT DEFAULT '{}',
                suggested_actions TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(item_id) REFERENCES raw_items(id)
            );

            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                path TEXT NOT NULL,
                days INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS source_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id TEXT NOT NULL,
                source_name TEXT NOT NULL,
                market TEXT DEFAULT 'overseas',
                target_type TEXT NOT NULL,
                target_url TEXT NOT NULL,
                quality_tier TEXT NOT NULL,
                status TEXT NOT NULL,
                collected_count INTEGER NOT NULL,
                error_message TEXT,
                started_at TEXT NOT NULL,
                finished_at TEXT NOT NULL
            );
            """
        )
        _ensure_columns(
            conn,
            "raw_items",
            {
                "target_type": "TEXT DEFAULT ''",
                "target_url": "TEXT DEFAULT ''",
                "quality_tier": "TEXT DEFAULT 'medium'",
                "market": "TEXT DEFAULT 'overseas'",
            },
        )
        _ensure_columns(
            conn,
            "source_runs",
            {
                "market": "TEXT DEFAULT 'overseas'",
            },
        )
        _ensure_columns(
            conn,
            "insights",
            {
                "user_segment": "TEXT DEFAULT '未识别'",
                "product_module": "TEXT DEFAULT '综合'",
                "competitor_intent": "TEXT DEFAULT '未识别'",
                "confidence_score": "INTEGER DEFAULT 3",
                "inspiration": "TEXT DEFAULT ''",
                "opportunity_score": "INTEGER DEFAULT 3",
                "enter_opportunity_pool": "INTEGER DEFAULT 0",
                "agent_scores": "TEXT DEFAULT '{}'",
            },
        )


def _ensure_columns(conn: sqlite3.Connection, table: str, columns: dict[str, str]) -> None:
    existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    for name, definition in columns.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")


def insert_raw_item(item: RawItem) -> int | None:
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO raw_items (
                source_id, source_name, market, target_type, target_url, quality_tier, title, url, content,
                published_at, collected_at, fingerprint
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item.source_id,
                item.source_name,
                item.market,
                getattr(item, "target_type", ""),
                getattr(item, "target_url", ""),
                getattr(item, "quality_tier", "medium"),
                item.title,
                item.url,
                item.content,
                item.published_at,
                item.collected_at,
                item.fingerprint,
            ),
        )
        if cursor.rowcount == 0:
            return None
        return int(cursor.lastrowid)


def list_raw_items(limit: int = 100, only_unanalyzed: bool = False) -> list[dict]:
    query = "SELECT * FROM raw_items"
    if only_unanalyzed:
        query += " WHERE id NOT IN (SELECT item_id FROM insights)"
    query += " ORDER BY CASE market WHEN 'domestic' THEN 0 ELSE 1 END, collected_at DESC LIMIT ?"
    with get_connection() as conn:
        return [dict(row) for row in conn.execute(query, (limit,)).fetchall()]


def get_raw_item(item_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM raw_items WHERE id = ?", (item_id,)).fetchone()
        return dict(row) if row else None


def insert_insight(insight: Insight) -> int | None:
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO insights (
                item_id, source_name, title, url, summary, category,
                user_segment, product_module, competitor_intent, impact_score,
                confidence_score, pm_takeaway, inspiration, opportunity_score,
                enter_opportunity_pool, agent_scores, suggested_actions, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                insight.item_id,
                insight.source_name,
                insight.title,
                insight.url,
                insight.summary,
                insight.category,
                insight.user_segment,
                insight.product_module,
                insight.competitor_intent,
                insight.impact_score,
                insight.confidence_score,
                insight.pm_takeaway,
                insight.inspiration,
                insight.opportunity_score,
                1 if insight.enter_opportunity_pool else 0,
                json.dumps(insight.agent_scores, ensure_ascii=False),
                "\n".join(insight.suggested_actions),
                insight.created_at,
            ),
        )
        if cursor.rowcount == 0:
            return None
        return int(cursor.lastrowid)


def list_insights(
    limit: int = 100,
    days: int | None = None,
    source_ids: list[str] | None = None,
    categories: list[str] | None = None,
    market: str | None = None,
    min_impact: int = 1,
) -> list[dict]:
    query = """
        SELECT
            insights.*,
            raw_items.source_id AS source_id,
            raw_items.market AS market,
            raw_items.content AS raw_content,
            raw_items.published_at AS published_at
        FROM insights
        LEFT JOIN raw_items ON raw_items.id = insights.item_id
    """
    clauses: list[str] = []
    params: list = []
    if days:
        clauses.append("datetime(insights.created_at) >= datetime('now', ?)")
        params.append(f"-{days} days")
    if source_ids:
        clauses.append(f"raw_items.source_id IN ({','.join('?' for _ in source_ids)})")
        params.extend(source_ids)
    if categories:
        clauses.append(f"insights.category IN ({','.join('?' for _ in categories)})")
        params.extend(categories)
    if market:
        clauses.append("raw_items.market = ?")
        params.append(market)
    if min_impact > 1:
        clauses.append("insights.impact_score >= ?")
        params.append(min_impact)
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY insights.impact_score DESC, insights.created_at DESC LIMIT ?"
    params.append(limit)
    with get_connection() as conn:
        rows = conn.execute(query, tuple(params)).fetchall()
        return [dict(row) for row in rows]


def insert_source_health(health: SourceHealth) -> int:
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO source_runs (
                source_id, source_name, market, target_type, target_url, quality_tier,
                status, collected_count, error_message, started_at, finished_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                health.source_id,
                health.source_name,
                health.market,
                health.target_type,
                health.target_url,
                health.quality_tier,
                health.status,
                health.collected_count,
                health.error_message,
                health.started_at,
                health.finished_at,
            ),
        )
        return int(cursor.lastrowid)


def list_source_health(limit: int = 100) -> list[dict]:
    query = """
        SELECT sr.*
        FROM source_runs sr
        JOIN (
            SELECT source_id, target_url, MAX(finished_at) AS latest_finished_at
            FROM source_runs
            GROUP BY source_id, target_url
        ) latest
          ON sr.source_id = latest.source_id
         AND sr.target_url = latest.target_url
         AND sr.finished_at = latest.latest_finished_at
        ORDER BY sr.finished_at DESC
        LIMIT ?
    """
    with get_connection() as conn:
        return [dict(row) for row in conn.execute(query, (limit,)).fetchall()]


def list_categories() -> list[str]:
    with get_connection() as conn:
        rows = conn.execute("SELECT DISTINCT category FROM insights ORDER BY category").fetchall()
        return [row["category"] for row in rows]


def insert_report(title: str, path: str, days: int, created_at: str) -> int:
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO reports (title, path, days, created_at) VALUES (?, ?, ?, ?)",
            (title, path, days, created_at),
        )
        return int(cursor.lastrowid)


def latest_report() -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM reports ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        return dict(row) if row else None


def stats(source_count: int) -> dict:
    with get_connection() as conn:
        raw_count = conn.execute("SELECT COUNT(*) AS n FROM raw_items").fetchone()["n"]
        insight_count = conn.execute("SELECT COUNT(*) AS n FROM insights").fetchone()["n"]
    report = latest_report()
    return {
        "sources": source_count,
        "raw_items": raw_count,
        "insights": insight_count,
        "latest_report": report["path"] if report else None,
    }
