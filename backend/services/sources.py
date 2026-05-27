from __future__ import annotations

import json

from backend.core.config import settings
from backend.models.schemas import CompetitorSource


def load_sources() -> list[CompetitorSource]:
    if not settings.sources_path.exists():
        raise FileNotFoundError(f"Missing source config: {settings.sources_path}")
    data = json.loads(settings.sources_path.read_text(encoding="utf-8"))
    return [CompetitorSource(**item) for item in data["sources"]]
