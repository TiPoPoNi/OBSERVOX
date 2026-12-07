"""Verify or explicitly download offline MediaPipe model weights."""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from observox.config.settings import get_config

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_detector/"
    "blaze_face_short_range/float16/1/blaze_face_short_range.task"
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify or setup offline MediaPipe face detector weights.")
    parser.add_argument("--download", action="store_true", help="Download model weights if missing locally.")
    args = parser.parse_args()

    cfg = get_config()
    model_path = cfg.storage.face_model_path

    if model_path.exists():
        digest = sha256_file(model_path)
        size_kb = model_path.stat().st_size / 1024.0
        print(f"[OK] MediaPipe FaceDetector weights verified at: {model_path}")
        print(f"     Size: {size_kb:.1f} KB | SHA-256: {digest}")
        return 0

    if not args.download:
        print(f"[MISSING] Model weights not found at: {model_path}")
        print("Re-run with `--download` to fetch weights from storage.googleapis.com.")
        return 1

    model_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading MediaPipe FaceDetector weights from:\n  {MODEL_URL}\nto:\n  {model_path}")
    urllib.request.urlretrieve(MODEL_URL, str(model_path))
    print(f"[OK] Downloaded successfully ({model_path.stat().st_size / 1024.0:.1f} KB).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
