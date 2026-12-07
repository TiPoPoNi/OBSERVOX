# OBSERVOX — Baseline Verification & Test Results

**Execution Date:** December 7, 2026  
**Baseline State:** Working tree on `upgrade/v2.0.0` (branched from `main` `025206b`)  
**Host OS:** Windows (`win32`)  
**Python Runtime:** CPython `3.11.15` (with `.venv\Lib\site-packages`)

---

## 1. Automated Pytest Baseline (`pytest --cov`)

Command executed:
```powershell
$env:PYTHONPATH = "$(Resolve-Path .venv\Lib\site-packages);$(Resolve-Path src)"
& "C:\Users\rishi\AppData\Roaming\uv\python\cpython-3.11.15-windows-x86_64-none\python.exe" -m pytest --cov=src/observox --cov=src/attendance_agent --cov-report=term-missing -q
```

Measured output:
- **Tests Collected / Executed:** 186
- **Passed:** 186 (100% pass rate)
- **Failed:** 0
- **Skipped:** 0
- **Execution Time:** 40.89s
- **Total Statement Coverage (`src/observox` + `src/attendance_agent`):** **75%** (7,131 statements, 1,768 missed)

Key coverage observations:
- Core algorithms (`vision/presence.py` 95%, `vision/tracker.py` 91%, `fusion/synchronizer.py` 94%, `intelligence/dataset.py` 99%, `agent/rules.py` 93%, `services/session_service.py` 97%) are strongly tested.
- UI views (`src/observox/ui/views/*.py`) have **0% coverage** (845 uncovered statements), explaining why the startup crash in `app.py` went undetected.

---

## 2. Application Startup Smoke Test (`streamlit.testing.v1.AppTest`)

Command executed:
```python
from streamlit.testing.v1 import AppTest
at = AppTest.from_file("app.py", default_timeout=30)
at.run()
```

Measured output: **FAILED (Fatal Crash at Startup)**
```text
File "app.py", line 61, in main
  logger = setup_logger("observox.app", config.storage.log_dir / "observox.log")
File "src\observox\config\logging_config.py", line 59, in setup_logger
  level = getattr(logging, log_level.upper(), logging.INFO)
AttributeError: 'WindowsPath' object has no attribute 'upper'
```

---

## 3. CLI Demonstration Scripts Baseline

All 4 standalone demo scripts executed with exit code 0:
- `scripts/demo_vision.py`: Exit 0 (10 frames, 3 tracks evaluated, occlusion recovery verified)
- `scripts/demo_audio.py`: Exit 0 (30s synthetic audio across 6 x 5.0s windows)
- `scripts/demo_fusion.py`: Exit 0 (4 windows, mean activity `71.3/100`)
- `scripts/demo_recommendations.py`: Exit 0 (5 persisted recommendations verified)

---

## 4. Static Analysis & Security Baseline

- **`ruff check src tests scripts app.py --statistics`:** Found **1,811** total lint issues (1,399 auto-fixable). Critical subset `--select F821,E9,F63,F7,F81,F82,F841` reported **26** errors including 5 undefined names (`F821`), notably:
  - `src/observox/database/repositories/session.py:181` (`datetime` undefined in `close_session`)
  - `src/observox/audio/features.py:102` (`Tuple` undefined)
  - `src/observox/vision/tracker.py:379` (`Any` undefined)
  - `tests/test_pipeline_e2e.py:132` (`List` undefined)
- **`pip-audit -r requirements.txt`:** `No known vulnerabilities found`.
- **Host System Check:** `ffmpeg` binary not in Windows PATH (degrades gracefully on WAV-only; required for video-to-audio extraction); Google Chrome & Microsoft Edge installed.
