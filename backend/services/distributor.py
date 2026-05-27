from __future__ import annotations

import json
import urllib.request
from pathlib import Path

from backend.core.config import settings


def distribute_report(path: str) -> dict:
    markdown = Path(path).read_text(encoding="utf-8")
    if not settings.webhook_url:
        return {"sent": False, "reason": "DISTRIBUTION_WEBHOOK_URL is not configured"}
    payload = {"text": markdown[:3500], "report_path": path}
    req = urllib.request.Request(
        settings.webhook_url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=settings.request_timeout_seconds) as resp:
        return {"sent": True, "status": resp.status}

