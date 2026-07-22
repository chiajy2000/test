"""Command-line entrypoint.

    python -m lawscraper.cli init-db
    python -m lawscraper.cli run --source fixtures
    python -m lawscraper.cli run --source justia --state ca --limit 50
    python -m lawscraper.cli stats
    python -m lawscraper.cli export --format csv --out data/firms.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date, timedelta

from .config import Config, load_config
from .db import Database
from .pipeline import Pipeline
from .ratelimit import PoliteFetcher
from .sources.avvo import AvvoDiscoverySource
from .sources.base import DiscoverySource
from .sources.fixtures import SEED_FIXTURE, FixtureDiscoverySource
from .sources.google_places import GooglePlacesEnrichment
from .sources.justia import JustiaDiscoverySource
from .sources.website import WebsiteEnrichment
from .sources.websearch import WebSearchDiscoverySource
from .sources.yelp import YelpEnrichment

EXPORT_FIELDS = [
    "name", "website", "phone", "city", "state", "zip_code",
    "practice_areas", "states_practiced", "founded_year",
    "headcount_total", "lawyer_count", "non_lawyer_count",
    "google_rating", "google_review_count", "yelp_rating", "yelp_review_count",
    "source", "first_seen", "last_seen",
]


def _build_discovery(name: str, config: Config, fetcher: PoliteFetcher) -> DiscoverySource:
    if name == "fixtures":
        return FixtureDiscoverySource()
    if name == "seed":
        return FixtureDiscoverySource(SEED_FIXTURE)
    if name == "justia":
        return JustiaDiscoverySource(config, fetcher)
    if name == "avvo":
        return AvvoDiscoverySource(config, fetcher)
    if name == "websearch":
        return WebSearchDiscoverySource(config)
    raise SystemExit(
        f"Unknown source: {name!r} (choices: fixtures, seed, justia, avvo, websearch)"
    )


def _build_enrichers(config: Config, fetcher: PoliteFetcher) -> list:
    enrichers = []
    if config.enrichment_enabled("google_places"):
        enrichers.append(
            GooglePlacesEnrichment(config.google_api_key, config.max_sample_reviews,
                                   config.rate_limit.timeout_seconds)
        )
    if config.enrichment_enabled("yelp"):
        enrichers.append(
            YelpEnrichment(config.yelp_api_key, config.max_sample_reviews,
                           config.rate_limit.timeout_seconds)
        )
    if config.enrichment_enabled("website"):
        enrichers.append(WebsiteEnrichment(fetcher))
    return enrichers


def cmd_init_db(args, config: Config) -> int:
    db = Database(config.db_path)
    db.init_schema()
    db.close()
    print(f"Initialised database at {config.db_path}")
    return 0


def cmd_run(args, config: Config) -> int:
    if args.state:
        config.states = [s.strip().lower() for s in args.state.split(",")]
    if args.practice_area:
        config.practice_areas = [args.practice_area]

    fetcher = PoliteFetcher(config.rate_limit)
    db = Database(config.db_path)
    db.init_schema()

    source_name = args.source or config.default_source
    discovery = _build_discovery(source_name, config, fetcher)
    enrichers = [] if getattr(args, "no_enrich", False) else _build_enrichers(config, fetcher)

    if isinstance(discovery, WebSearchDiscoverySource):
        client = discovery.client
        if client is None:
            print("! websearch: no search API key set (SERPER/SERPAPI/BRAVE/"
                  "TAVILY/GOOGLE_CSE) — set one in .env to discover real firms.")
        else:
            print(f"Web-search provider: {client.name}")

    active = [e.name for e in enrichers if e.available]
    print(f"Enrichers active: {', '.join(active) or 'none (no API keys / all disabled)'}")

    pipeline = Pipeline(config, db, discovery, enrichers)
    result = pipeline.run(limit=args.limit)
    print(result.summary())
    if result.new_firm_names:
        print("New firms this run:")
        for name in result.new_firm_names:
            print(f"  + {name}")

    _report_coverage(db, config)
    db.close()
    return 0


def _report_coverage(db: Database, config: Config) -> None:
    """Show cumulative firms-per-state vs the target and flag shortfalls."""
    target = config.target_per_state
    by_state = db.stats()["by_state"]
    print(f"\nCoverage (target ≥ {target} firms/state):")
    shortfalls = []
    for st in config.states:
        count = by_state.get(st, 0)
        mark = "ok" if count >= target else "SHORT"
        if count < target:
            shortfalls.append((st, count))
        print(f"  {st}: {count:>3}  [{mark}]")
    if shortfalls:
        listed = ", ".join(f"{st}({c})" for st, c in shortfalls)
        print(f"  ! Below target: {listed} — widen states/pages or add sources.")


def cmd_stats(args, config: Config) -> int:
    db = Database(config.db_path)
    db.init_schema()
    stats = db.stats()
    print(f"Total firms: {stats['total_firms']}")
    print("By state:")
    for state, count in stats["by_state"].items():
        print(f"  {state}: {count}")
    yday = (date.today() - timedelta(days=1)).isoformat()
    recent_new = db.new_firms_since(yday)
    print(f"New in last 24h: {len(recent_new)}")
    print("Recent runs:")
    for r in stats["recent_runs"]:
        print(f"  {r['run_date']} [{r['source']}] "
              f"discovered={r['discovered']} new={r['new_firms']} updated={r['updated']}")
    db.close()
    return 0


def cmd_export(args, config: Config) -> int:
    db = Database(config.db_path)
    db.init_schema()
    rows = [db.row_to_dict(r) for r in db.all_firms()]
    db.close()

    if args.format == "json":
        out = json.dumps(rows, indent=2)
        _write(args.out, out)
    else:  # csv
        import io
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=EXPORT_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            row = dict(row)
            for f in ("practice_areas", "states_practiced"):
                if isinstance(row.get(f), list):
                    row[f] = "; ".join(row[f])
            writer.writerow(row)
        _write(args.out, buf.getvalue())
    print(f"Exported {len(rows)} firms to {args.out or 'stdout'} ({args.format})")
    return 0


def _write(path: str | None, content: str) -> None:
    if path:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
    else:
        sys.stdout.write(content + "\n")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="lawscraper", description="Consumer law firm scraping engine")
    p.add_argument("--config", help="Path to config.yaml")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="Create the database schema")

    run = sub.add_parser("run", help="Run the discover→enrich→filter→store pipeline")
    run.add_argument("--source",
                     help="Discovery source (fixtures|seed|justia|avvo|websearch)")
    run.add_argument("--state", help="Comma-separated state codes to crawl (overrides config)")
    run.add_argument("--practice-area", help="Practice area to target (overrides config)")
    run.add_argument("--limit", type=int, help="Max firms to process")
    run.add_argument("--no-enrich", action="store_true",
                     help="Skip all enrichment (fast discovery-only / coverage run)")

    sub.add_parser("stats", help="Show database statistics")

    exp = sub.add_parser("export", help="Export firms to CSV/JSON")
    exp.add_argument("--format", choices=["csv", "json"], default="csv")
    exp.add_argument("--out", help="Output path (default: stdout)")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = load_config(args.config)

    handlers = {
        "init-db": cmd_init_db,
        "run": cmd_run,
        "stats": cmd_stats,
        "export": cmd_export,
    }
    return handlers[args.command](args, config)


if __name__ == "__main__":
    raise SystemExit(main())
