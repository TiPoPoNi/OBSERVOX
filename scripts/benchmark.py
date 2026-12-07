"""Unified entry point to execute measurable OBSERVOX benchmarks cleanly."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.run_all_benchmarks import main as run_benchmarks_main


def main() -> None:
    """Execute unified benchmark runner."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.parse_known_args()
    run_benchmarks_main()


if __name__ == "__main__":
    main()
