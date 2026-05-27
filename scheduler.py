from __future__ import annotations

import argparse
import time
from datetime import datetime, timedelta

from backend.services.pipeline import run_pipeline


def _next_run_at(hour: int, minute: int) -> datetime:
    now = datetime.now()
    candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= now:
        candidate += timedelta(days=1)
    return candidate


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the pipeline on a daily schedule.")
    parser.add_argument("--hour", type=int, default=9)
    parser.add_argument("--minute", type=int, default=0)
    parser.add_argument("--days", type=int, default=7)
    args = parser.parse_args()

    while True:
        next_run = _next_run_at(args.hour, args.minute)
        wait_seconds = max(1, int((next_run - datetime.now()).total_seconds()))
        print(f"Next run: {next_run.isoformat(timespec='seconds')}")
        time.sleep(wait_seconds)
        result = run_pipeline(days=args.days, make_report=True)
        print(f"Pipeline finished: {result.model_dump()}")


if __name__ == "__main__":
    main()

