from __future__ import annotations

import argparse
import json

from backend.services.pipeline import run_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Run competitor intelligence pipeline.")
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--no-report", action="store_true")
    parser.add_argument("--analyze-limit", type=int, default=200)
    args = parser.parse_args()
    result = run_pipeline(days=args.days, make_report=not args.no_report, analyze_limit=args.analyze_limit)
    print(json.dumps(result.model_dump(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
