# Security Policy

## Supported Versions

| Version | Supported | Notes |
| --- | --- | --- |
| `2.0.x` | Yes | Active maintenance, security patches, and dependency updates |
| `1.0.x` | Legacy | Superseded by `v2.0.0`; upgrade recommended |

## Security Architecture Highlights

OBSERVOX (`Multimodal Attendance & Engagement Agent`) enforces defense-in-depth across file uploads, local SQLite/PostgreSQL storage, REST API endpoints, and ML model loading:

1. **No Hardcoded Credentials & Log Redaction:** All secrets and JWT signing keys are loaded from environment variables (see `.env.example`). `SecretRedactingFormatter` masks bearer tokens, API keys, passwords, and hashes before log emission.
2. **Untrusted Input Hardening:** File uploads undergo filename sanitization (`sanitize_filename`), chunked byte-quota enforcement (`save_uploaded_file_chunked`: 500 MB video, 100 MB audio, 10 MB CSV), and binary magic-byte inspection (`validate_file_magic_bytes`).
3. **Parameterized Persistence:** Every SQL query uses bound parameters (`?`) with SQLite `FOREIGN KEY` constraints enforced and WAL journaling enabled.
4. **Offline-First Model Integrity:** Default MediaPipe configuration keeps `allow_network_download=False` and verifies SHA-256 checksums (`scripts/setup_models.py` / `ModelRegistry.verify_integrity`) before inference.
5. **Authentication & RBAC (FastAPI):** PBKDF2-HMAC-SHA256 password hashing (100,000 iterations, random 16-byte salt), HMAC-SHA256 bearer tokens, role hierarchy (`admin`, `instructor`, `auditor`), and RFC 7807 sanitized error envelopes.

For the full threat model and detailed hardening specification, see [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md), [docs/SECURITY.md](docs/SECURITY.md), and [docs/PRIVACY.md](docs/PRIVACY.md).

## Reporting a Vulnerability

Please **do not** open public GitHub issues for suspected security vulnerabilities.

Instead, report potential issues privately via GitHub Security Advisories for `TiPoPoNi/multimodal-attendance-agent` or contact the repository maintainer directly with:

- Affected component or file path
- Minimal reproduction steps or proof-of-concept
- Potential impact assessment (data exposure, privilege escalation, DoS, path traversal)
- Environment details (OS, Python version, deployment mode)

We aim to acknowledge reports within 72 hours and publish coordinated remediation guidance or patches promptly.

## Verification Checks

Maintainers verify dependency hygiene and security invariants locally before releases via:

```bash
pip-audit -r requirements.txt
pytest tests/test_security_privacy.py tests/test_backend_api.py -q
```
