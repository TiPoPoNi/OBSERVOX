# OBSERVOX — Feature Inventory & Preservation Matrix

This document tracks all legitimate capabilities from the v1.0.0 baseline (`main` @ `025206b`), intermediate `observox` subsystems, and target v2.0.0 release.

---

## Feature Preservation Matrix

| ID | Feature / Capability | Baseline v1.0.0 Status | Current Working Tree Status | v2.0.0 Target & Verification Action | Preserved? |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **F-01** | Local MediaPipe BlazeFace detection (`blaze_face_short_range.task`) | Working | Upgraded (`observox.vision.detector` + CLAHE/blur) | Enforce strict offline default (`allow_network_download=False`), preserve inference | Yes |
| **F-02** | Anonymous IoU face tracking (`#1, #2...`) without biometric embeddings | Working | Upgraded (`ByteTrack`-style two-stage IoU + velocity) | Fix `Any` import annotation; preserve no-biometrics guarantee | Yes |
| **F-03** | Presence-based sustained attendance (`Present`, `Insufficient`, `Pending`, `Not Detected`) | Working | Preserved (`observox.vision.presence`) | Connect explicitly to Teacher Confirmation & Correction workflow | Yes |
| **F-04** | Manual teacher roster mapping | Working | Preserved in `AttendanceRepository` & UI | Add CSV roster import, search/filter, & correction audit history | Yes |
| **F-05** | Acoustic analysis (RMS, ZCR, noise classification, VAD, silence) | Working | Expanded (`vad.py`, `features.py`, `quality.py`, `discussion.py`) | Fix `Tuple` import in `features.py`; surface audio quality/SNR in UI & upload audio option | Yes |
| **F-06** | Video-audio `ffmpeg` demuxing | Working | Wrapped in `ProcessingService` | Keep graceful fallback when `ffmpeg` missing; expose status in Diagnostics | Yes |
| **F-07** | Temporal window synchronization & clock drift handling | Working | Upgraded (`ModalityFeatureContract`, offset/drift) | Add configurable analysis window selector in Multimodal Analytics | Yes |
| **F-08** | Explainable multimodal fusion (`0-100` physical proxy + attribution) | Working | Upgraded (`ConfidenceAwareFusionEngine`, `Early`, `Late`) | Expose missing-modality & data-quality indicators cleanly in UI | Yes |
| **F-09** | Deterministic offline pedagogical recommendation rules + cooldowns | Working | Upgraded (8 rules, context manager, feedback) | Build dedicated AI Teaching Assistant workspace (`06-ai-recommendations.png`) | Yes |
| **F-10** | Synthetic classroom demo generator (isolated from private data) | Working | Preserved (`generate_synthetic_demo_session`) | Tag `is_demo=1` explicitly in DB schema & clear Demo Mode UI banner | Yes |
| **F-11** | Multi-table SQLite persistence + parameterized queries | Working | Upgraded (`MigrationRunner`, Repository facade, WAL mode) | Fix `datetime` bug in `close_session()`; add `attendance_corrections` & `app_settings` | Yes |
| **F-12** | Analytical reports & CSV/JSON/HTML exports | Partial (CSV only in UI) | Backend supports HTML, JSON, full CSV | Expose Printable HTML Report preview + download alongside CSV/JSON in UI | Yes |
| **F-13** | Dashboard UI (`app.py` 7 tabs) | Broken upload & unwired pipeline | Crashes on startup (`setup_logger` arg bug) | Fix crash; adopt clean sidebar nav + 10 cohesive workspaces matching v2.0.0 spec | Yes |
| **F-14** | CLI Demo scripts (`demo_vision.py`, `demo_audio.py`, `demo_fusion.py`, `demo_recommendations.py`) | 1 broken (`demo_recommendations`) | All 4 working | Add automated smoke test coverage in `tests/test_scripts_smoke.py` | Yes |
| **F-15** | Backward-compatible `attendance_agent.*` imports | Original package | Preserved via re-export shims | Maintain 100% shim compatibility for all legacy imports & tests | Yes |
| **F-16** | FastAPI REST backend & RBAC endpoints (`observox.api`) | N/A | Implemented (`api/app.py`, tests passing) | Preserve cleanly as optional local API tier (`uvicorn observox.api.app:app`) | Yes |
| **F-17** | ML Classifier / Anomaly Detector & MLOps (`observox.intelligence`, `observox.mlops`) | N/A | Implemented (isolated from heuristic core UI claims) | Preserve in Research workspace; replace hardcoded values with real artifact metrics | Yes |
| **F-18** | Longitudinal comparison & trends (`observox.analytics.longitudinal`) | N/A | Implemented in Python/API only | Expose in new **Session History** workspace (`07-session-history.png`) | Yes |
| **F-19** | Settings & Privacy Center | Non-functional sliders | Partial (`cam_idx`, `target_sr` unused) | Bind all controls to config & `app_settings`, add Reset to Defaults, split Privacy Center | Yes |
| **F-20** | System Diagnostics | N/A | Not implemented in UI | Implement full `views/diagnostics.py` (`11-system-diagnostics.png`) | New |
