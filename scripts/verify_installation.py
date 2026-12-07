"""Verify local OBSERVOX environment, dependencies, models, FFmpeg, and database readiness."""

from __future__ import annotations

import importlib.util
import platform
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from observox.config.settings import APP_VERSION, get_config
from observox.database.repository import DatabaseManager


def main() -> int:
    print("=" * 72)
    print(f"OBSERVOX v{APP_VERSION} — Environment & Installation Verification")
    print("=" * 72)
    print(f"Python  : {platform.python_version()} ({sys.executable})")
    print(f"Platform: {platform.platform()}")

    required_mods = [
        "streamlit",
        "plotly",
        "pandas",
        "numpy",
        "cv2",
        "mediapipe",
        "soundfile",
        "librosa",
        "scipy",
        "sklearn",
        "fastapi",
        "pydantic",
        "dotenv",
    ]
    missing = []
    for mod in required_mods:
        spec = importlib.util.find_spec(mod)
        status = "OK" if spec else "MISSING"
        print(f"  - {mod:<14}: {status}")
        if not spec:
            missing.append(mod)

    ffmpeg_path = shutil.which("ffmpeg")
    print(f"\nFFmpeg binary : {ffmpeg_path or 'NOT FOUND (optional for MP4 audio demuxing)'}")

    cfg = get_config()
    cfg.ensure_directories()
    face_ok = cfg.storage.face_model_path.exists()
    print(f"MediaPipe task: {'OK' if face_ok else 'MISSING'} ({cfg.storage.face_model_path})")

    db = DatabaseManager(cfg.storage.database_path)
    latency_ms = db.ping()
    print(f"Database ping : OK ({latency_ms} ms, WAL SQLite at {cfg.storage.database_path})")

    val_errors = cfg.validate()
    if val_errors:
        print("Config errors :", val_errors)
        return 1
    print("Configuration : OK")
    print("=" * 72)

    if missing:
        print(f"[FAIL] Missing required packages: {missing}")
        return 1
    if not face_ok:
        print("[WARN] MediaPipe model missing. Run `python scripts/setup_models.py --download`.")
        return 1
    print("[SUCCESS] All core verification checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
