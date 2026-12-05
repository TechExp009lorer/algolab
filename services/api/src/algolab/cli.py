"""Operational command-line interface: ``python -m algolab.cli <command>``."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

FIXTURES_DIR = Path(__file__).parent / "marketdata" / "fixtures"


def cmd_generate_demo_data(args: argparse.Namespace) -> int:
    from algolab.marketdata.demo_generator import FIXTURE_VERSION, generate_all

    output = Path(args.output) if args.output else FIXTURES_DIR / FIXTURE_VERSION
    manifest = generate_all(output)
    datasets = manifest["datasets"]
    assert isinstance(datasets, list)
    print(f"Wrote {len(datasets)} DEMO DATA datasets to {output}")
    for d in datasets:
        print(f"  {d['file']:<22} {d['rows']:>6} rows  {d['first']} -> {d['last']}")
    return 0


def cmd_seed(args: argparse.Namespace) -> int:
    from algolab.services.seed import seed_reference_data

    summary = seed_reference_data(load_demo=not args.skip_demo)
    print(json.dumps(summary, indent=2, default=str))
    return 0


def cmd_scheduler_health(args: argparse.Namespace) -> int:
    """Exit non-zero unless the Celery beat heartbeat file was touched within ``--max-age`` seconds."""
    from algolab.config import get_settings

    path = Path(args.heartbeat_file) if args.heartbeat_file else get_settings().beat_heartbeat_file
    try:
        age = time.time() - path.stat().st_mtime
    except FileNotFoundError:
        print(f"unhealthy: no scheduler heartbeat at {path}", file=sys.stderr)
        return 1
    if age > args.max_age:
        print(f"unhealthy: last scheduler heartbeat {age:.0f}s ago (limit {args.max_age}s)", file=sys.stderr)
        return 1
    print(f"healthy: last scheduler heartbeat {age:.0f}s ago")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="algolab", description="AlgoLab operational commands")
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate-demo-data", help="(Re)generate the synthetic DEMO DATA fixtures")
    gen.add_argument("--output", help="output directory (default: package fixtures/<version>)")
    gen.set_defaults(func=cmd_generate_demo_data)

    seed = sub.add_parser("seed", help="Seed instruments, strategies, data sources and demo datasets (idempotent)")
    seed.add_argument("--skip-demo", action="store_true", help="do not load demo fixture candles")
    seed.set_defaults(func=cmd_seed)

    health = sub.add_parser("scheduler-health", help="Check the Celery beat heartbeat (container healthcheck)")
    health.add_argument("--max-age", type=float, default=120.0, help="maximum heartbeat age in seconds")
    health.add_argument("--heartbeat-file", help="heartbeat path (default: BEAT_HEARTBEAT_FILE setting)")
    health.set_defaults(func=cmd_scheduler_health)

    args = parser.parse_args(argv)
    result: int = args.func(args)
    return result


if __name__ == "__main__":
    sys.exit(main())
