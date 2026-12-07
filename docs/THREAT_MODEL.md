# Threat Model & Risk Assessment (`OBSERVOX v2.0.0`)

## 1. System Scope & Trust Boundaries

OBSERVOX is a local-first classroom intelligence application deployed either on an instructor workstation (Streamlit UI + SQLite) or as an internal microservice (FastAPI backend + SQLite/PostgreSQL).

```mermaid
flowchart LR
    subgraph Untrusted Inputs
        U1["Uploaded Media (MP4/AVI/MOV/WAV)"]
        U2["Roster CSV Uploads"]
        U3["HTTP API Clients"]
        U4["Local Config / Environment"]
    end

    subgraph Trust Boundary 1: Application Perimeter
        SEC["observox.utils.security\n(Filename, Byte Limit, Magic Bytes)"]
        AUTH["observox.auth\n(PBKDF2 + HMAC Bearer + RBAC)"]
        APP["Streamlit UI / FastAPI Routes"]
    end

    subgraph Trust Boundary 2: Processing & Persistence
        PROC["Vision + Audio + Fusion\n(Local CPU, No Cloud Media)"]
        DB[("SQLite / PostgreSQL\nParameterized Queries + Audit")]
        LLM["Optional LLM Explainer\n(Sanitized Numeric Summaries Only)"]
    end

    U1 --> SEC --> PROC
    U2 --> SEC --> DB
    U3 --> AUTH --> APP --> DB
    U4 --> APP
    PROC --> DB
    DB -->|Opt-in Aggregates Only| LLM
```

---

## 2. STRIDE Threat Analysis

| Category | Threat Scenario | Existing Control | Residual Risk & Operational Guidance |
|---|---|---|---|
| **Spoofing** | Forged API caller attempts to create/delete sessions or alter attendance | HMAC-SHA256 bearer token validation + PBKDF2-HMAC-SHA256 credentials (`src/observox/auth`) | Always override `AUTH_SECRET_KEY` and bootstrap admin credentials in `.env` for networked deployments; terminate TLS at reverse proxy. |
| **Tampering** | Malicious executable uploaded as `.mp4`/`.wav`, CSV formula injection, or SQL injection | Magic-byte inspection (`validate_file_magic_bytes`), UTF-8/NUL checks on CSV, CSV formula quoting, 100% parameterized SQL queries | Container demuxers (`OpenCV`/`ffmpeg`) remain complex C/C++ parsers; run server containers with non-root user and memory/CPU cgroup limits. |
| **Repudiation** | Dispute over whether participant attendance was manually overridden | `confirm_or_correct_attendance` logs `actor`, `previous_status`, `new_status`, `reason`, and UTC timestamp in `attendance_corrections`; deletions record in `audit_events` | Back up database volumes cleanly; restrict host filesystem write access so local users cannot tamper with `.db` files directly. |
| **Information Disclosure** | Unauthorized access to classroom rosters, session analytics, or API secrets | Environment-based secrets, `SecretRedactingFormatter` log sanitizer, `showErrorDetails = false` in Streamlit, RFC 7807 sanitized FastAPI errors, XSRF protection | SQLite database files are unencrypted on disk by default. Use OS full-disk encryption (BitLocker/FileVault/LUKS) and strict OS file permissions (`0600`). |
| **Denial of Service** | 10 GB upload or malformed stream exhausts RAM/disk | `save_uploaded_file_chunked` enforces hard caps (500 MB video / 100 MB audio / 10 MB CSV) in 1 MB streaming chunks before persistence | Place NGINX/reverse-proxy `client_max_body_size` and rate-limiting in front of public/campus FastAPI instances. |
| **Elevation of Privilege** | Instructor/auditor invokes admin deletion or modifies global settings | Route-level RBAC dependencies (`require_roles(["admin"])` on destructive operations) | Local single-user Streamlit desktop mode assumes physical console trust for the operating instructor account. |

---

## 3. ML & Media-Specific Risks

- **Offline Integrity (`allow_network_download=False`):** By default, missing MediaPipe `.task` bundles fail fast rather than fetching unverified payloads over HTTP at runtime. Run `python scripts/setup_models.py` explicitly to download and verify the SHA-256 hash (`39081b9...`).
- **Unsafe Model Deserialization Awareness:** `joblib`/`pickle` classifier artifacts in `models/trained_models/` must never be loaded from untrusted third-party sources. `ModelRegistry.verify_integrity()` validates SHA-256 digests against `manifest.json` before use.
- **No Raw Media Egress:** Even when optional LLM narrative assistance is configured via environment keys, only aggregated numeric session descriptors (activity percentages, average SNR, dominant pattern label) cross the boundary—never images, bounding boxes mapped to students, or audio waveforms.

---

## 4. Security Checklist for Deployers

- [ ] Copy `.env.example` to `.env` and set a strong random `AUTH_SECRET_KEY` (at least 32 random bytes).
- [ ] Run containers or services as an unprivileged OS user behind HTTPS/TLS.
- [ ] Verify `DELETE_RAW_MEDIA_AFTER_PROCESSING=true` and `OBSERVOX_ALLOW_MODEL_DOWNLOAD=false` in production `.env`.
- [ ] Enable OS disk encryption on the workstation or volume hosting SQLite/PostgreSQL data.
- [ ] Periodically inspect `audit_events` and run `pip-audit -r requirements.txt` before upgrades.
