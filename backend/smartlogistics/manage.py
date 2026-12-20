"""Command-line tasks.

    python -m smartlogistics.manage init-db [--reset] [--seed | --seed-if-empty] [--anchor YYYY-MM-DD]
    python -m smartlogistics.manage run [--host 127.0.0.1] [--port 8000]
    python -m smartlogistics.manage openapi [--output ../docs/api/openapi.json]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from .config import ROOT_DIR, Config


def _load_dotenv() -> None:
    env_file = ROOT_DIR / ".env"
    if env_file.is_file():
        from dotenv import load_dotenv

        load_dotenv(env_file, override=False)


def _remove_database(path: str) -> None:
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(path + suffix)
        if candidate.exists():
            candidate.unlink()


def init_db(cfg: Config, *, reset: bool, seed: bool, seed_if_empty: bool, anchor: date | None) -> None:
    from . import clock, db
    from .seed import seed_database

    if reset and cfg.database_path != ":memory:":
        _remove_database(cfg.database_path)
    conn = db.connect(cfg.database_path)
    try:
        applied = db.migrate(conn, cfg.migrations_dir)
        print(f"Migrations applied: {', '.join(applied) if applied else 'none (up to date)'}")
        empty = conn.execute("SELECT COUNT(*) FROM agencies").fetchone()[0] == 0
        if seed or (seed_if_empty and empty):
            if not empty:
                print("Database is not empty: use --reset to seed again.", file=sys.stderr)
                raise SystemExit(1)
            counts = seed_database(conn, anchor=anchor or clock.today(), password=cfg.seed_demo_password)
            print("Demo data:", ", ".join(f"{k}={v}" for k, v in counts.items()))
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> None:
    _load_dotenv()
    parser = argparse.ArgumentParser(prog="smartlogistics.manage")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init-db", help="apply migrations and optionally load the demo dataset")
    init.add_argument("--reset", action="store_true", help="delete the database file first")
    init.add_argument("--seed", action="store_true", help="load the synthetic demo dataset")
    init.add_argument("--seed-if-empty", action="store_true", help="load the demo dataset only on an empty database")
    init.add_argument("--anchor", type=date.fromisoformat, help="last day of the demo history (default: today)")
    run = sub.add_parser("run", help="development server")
    run.add_argument("--host", default="127.0.0.1")
    run.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    spec = sub.add_parser("openapi", help="write the OpenAPI document")
    spec.add_argument("--output", default=str(ROOT_DIR / "docs" / "api" / "openapi.json"))
    args = parser.parse_args(argv)

    cfg = Config.from_env()
    if args.command == "init-db":
        init_db(cfg, reset=args.reset, seed=args.seed, seed_if_empty=args.seed_if_empty, anchor=args.anchor)
    elif args.command == "run":
        from . import create_app

        create_app(cfg).run(host=args.host, port=args.port, debug=False)
    elif args.command == "openapi":
        from . import __version__
        from .api.openapi import build_spec

        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(json.dumps(build_spec(__version__), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
