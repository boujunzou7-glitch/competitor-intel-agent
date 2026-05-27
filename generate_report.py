from __future__ import annotations

import argparse
import json
from pathlib import Path

from backend.services.pipeline import run_pipeline
from backend.services.reporting import save_docx_report, save_report
from backend.storage import db


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a PM-style competitor intelligence report.")
    parser.add_argument("--days", type=int, default=7, help="Report lookback window, 1-90 days.")
    parser.add_argument("--cycle", choices=["daily", "weekly", "monthly", "custom"], default="weekly")
    parser.add_argument("--market", choices=["all", "domestic", "overseas"], default="all")
    parser.add_argument("--min-impact", type=int, default=3, choices=[1, 2, 3, 4, 5])
    parser.add_argument("--format", choices=["docx", "md", "both"], default="both")
    parser.add_argument("--refresh", action="store_true", help="Run collection and analysis before report generation.")
    parser.add_argument("--analyze-limit", type=int, default=20)
    args = parser.parse_args()

    db.init_db()
    pipeline_result = None
    if args.refresh:
        pipeline_result = run_pipeline(days=args.days, make_report=False, analyze_limit=args.analyze_limit).model_dump()

    market = None if args.market == "all" else args.market
    paths: dict[str, str] = {}
    if args.format in {"md", "both"}:
        paths["markdown"] = save_report(
            days=args.days,
            market=market,
            min_impact=args.min_impact,
            cycle=args.cycle,
        )
    if args.format in {"docx", "both"}:
        paths["word"] = save_docx_report(
            days=args.days,
            market=market,
            min_impact=args.min_impact,
            cycle=args.cycle,
        )

    result = {
        "pipeline": pipeline_result,
        "report_paths": {key: str(Path(value).resolve()) for key, value in paths.items()},
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
