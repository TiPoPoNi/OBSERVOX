"""Generate an isolated synthetic classroom demonstration session in local SQLite storage."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from observox.analytics.reporting import generate_synthetic_demo_session
from observox.config.settings import get_config
from observox.database.models import init_db
from observox.database.repository import DatabaseManager


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate synthetic OBSERVOX classroom demo session.")
    parser.add_argument("--title", type=str, default="[DEMO] Multimodal Classroom Dynamics", help="Demo session title.")
    parser.add_argument("--count", type=int, default=1, help="Number of demo sessions to generate.")
    args = parser.parse_args()

    cfg = get_config()
    cfg.ensure_directories()
    init_db(cfg.storage.database_path)
    db = DatabaseManager(cfg.storage.database_path)

    for i in range(max(1, args.count)):
        title = args.title if args.count == 1 else f"{args.title} #{i + 1}"
        sid = generate_synthetic_demo_session(db, title=title)
        print(f"[OK] Generated synthetic demo session: {sid} ({title})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
