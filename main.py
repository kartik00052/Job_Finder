from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from datetime import datetime
from pathlib import Path

from src.config import DB_PATH, ENABLED_SOURCES, LOGS_DIR, MAX_JOBS_PER_SOURCE, REPORT_PATH
from src.pipeline import run_pipeline
from src.sources import available_sources


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Find, score and track real internships/jobs for the candidate resume.",
    )
    parser.add_argument(
        "--sources",
        default="all",
        help=f"Comma-separated sources or 'all'. Available: {', '.join(available_sources())}",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=MAX_JOBS_PER_SOURCE,
        help="Maximum relevant jobs to keep per source (default: %(default)s)",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Regenerate the dashboard from the existing database without fetching.",
    )
    parser.add_argument("--db", type=Path, default=DB_PATH, help="SQLite database path")
    parser.add_argument("--report", type=Path, default=REPORT_PATH, help="HTML dashboard path")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    parser.add_argument("--list-sources", action="store_true", help="List available sources and exit")
    return parser


def configure_logging(verbose: bool = False) -> Path:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOGS_DIR / f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    handlers: list[logging.Handler] = [
        logging.FileHandler(log_path, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ]
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        handlers=handlers,
        force=True,
    )
    return log_path


def parse_sources(value: str) -> list[str]:
    if value.strip().lower() == "all":
        return list(ENABLED_SOURCES)
    requested = [item.strip() for item in value.split(",") if item.strip()]
    unknown = sorted(set(requested) - set(available_sources()))
    if unknown:
        raise SystemExit(f"Unknown source(s): {', '.join(unknown)}. Available: {', '.join(available_sources())}")
    return requested


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass

    parser = build_parser()
    args = parser.parse_args()
    if args.list_sources:
        print("\n".join(available_sources()))
        return
    if args.limit < 1:
        parser.error("--limit must be at least 1")

    log_path = configure_logging(args.verbose)
    sources = parse_sources(args.sources)
    logging.getLogger(__name__).info("Starting run with sources: %s", ", ".join(sources))

    try:
        result = asyncio.run(
            run_pipeline(
                sources=sources,
                limit=args.limit,
                report_only=args.report_only,
                db_path=args.db,
                report_path=args.report,
            )
        )
    except KeyboardInterrupt:
        print("Interrupted.")
        raise SystemExit(130)
    except Exception as exc:
        logging.getLogger(__name__).exception("Fatal pipeline error")
        print(f"Pipeline failed: {exc}", file=sys.stderr)
        raise SystemExit(1)

    print("")
    print(f"Dashboard : {result.get('report')}")
    print(f"Jobs kept : {result.get('jobs', 0)}")
    print(f"New       : {result.get('new', 0)}")
    print(f"Refreshed : {result.get('updated', 0)}")
    print(f"Marked stale: {result.get('stale', 0)}")
    print(f"Log file  : {log_path}")
    failed = [item for item in result.get("sources", []) if item.get("status") == "failed"]
    if failed:
        print("Source warnings:")
        for item in failed:
            print(f"  - {item.get('name')}: {item.get('error')}")
    print("")


if __name__ == "__main__":
    main()
