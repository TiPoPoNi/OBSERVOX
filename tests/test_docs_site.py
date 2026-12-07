"""Verification tests for the GitHub Pages static web application and Streamlit removal."""

from __future__ import annotations

import json
import re

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DOCS_SITE_DIR = PROJECT_ROOT / "docs_site"


def test_streamlit_removed_from_active_project() -> None:
    """Confirm Streamlit entrypoint, UI module, config directory, and requirement are removed."""
    assert not (PROJECT_ROOT / "app.py").exists()
    assert not (PROJECT_ROOT / ".streamlit").exists()
    assert not (PROJECT_ROOT / "src" / "observox" / "ui").exists()

    req_text = (PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    assert "streamlit" not in req_text


def test_docs_site_core_files_exist() -> None:
    """Confirm HTML, CSS, JS, and benchmark JSON assets exist inside docs_site."""
    for rel in [
        "index.html",
        "styles.css",
        "app.js",
        "data/benchmark_master_results.json",
        "data/benchmark_ml_results.json",
        "data/benchmark_performance_report.json",
    ]:
        fpath = DOCS_SITE_DIR / rel
        assert fpath.is_file(), f"Missing required docs_site file: {fpath}"
        assert fpath.stat().st_size > 0


def test_docs_site_asset_links_resolve_locally() -> None:
    """Ensure every local asset path referenced in docs_site/ resolves cleanly inside the Pages artifact."""
    html_text = (DOCS_SITE_DIR / "index.html").read_text(encoding="utf-8")
    js_text = (DOCS_SITE_DIR / "app.js").read_text(encoding="utf-8")

    # Local href/src attributes in index.html
    for match in re.findall(r'(?:href|src)="(\./[^"]+)"', html_text):
        rel = match.removeprefix("./")
        assert (DOCS_SITE_DIR / rel).exists(), f"Broken link in index.html: {match}"

    # Local asset paths referenced in app.js
    for match in re.findall(r'"(\./(?:assets|data)/[^"]+)"', js_text):
        rel = match.removeprefix("./")
        assert (DOCS_SITE_DIR / rel).exists(), f"Broken asset reference in app.js: {match}"


def test_docs_site_benchmark_data_matches_repository_artifacts() -> None:
    """Verify docs_site benchmark JSON files match root verified benchmark outputs identically."""
    for name in [
        "benchmark_master_results.json",
        "benchmark_ml_results.json",
        "benchmark_performance_report.json",
    ]:
        root_json = json.loads((PROJECT_ROOT / name).read_text(encoding="utf-8"))
        site_json = json.loads((DOCS_SITE_DIR / "data" / name).read_text(encoding="utf-8"))
        assert site_json == root_json


def test_docs_site_excludes_banned_external_hosts() -> None:
    """Confirm GitHub Pages site does not link or rely on banned hosting platforms."""
    combined = (
        (DOCS_SITE_DIR / "index.html").read_text(encoding="utf-8")
        + "\n"
        + (DOCS_SITE_DIR / "app.js").read_text(encoding="utf-8")
    ).lower()
    for banned in ("streamlit.app", "vercel.app", "render.com", "railway.app", "huggingface.co"):
        assert banned not in combined, f"Found unexpected hosting reference '{banned}' in docs_site"
