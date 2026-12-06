# APPLICATION SECURITY & HARDENING SPECIFICATION (PHASE 9)

## 1. Executive Summary & Security Posture

OBSERVOX processes sensitive classroom observations, acoustic signals, and student presence records. In accordance with security engineering best practices, the platform enforces defense-in-depth across the application stack, data access boundaries, filesystem interactions, and network APIs.

> [!CAUTION]
> **Residual Risk Disclosure:** No software system is 100% secure. OBSERVOX minimizes attack surfaces through strict least-privilege principles, input validation, and cryptographic controls, but relies on secure host operating system administration, network perimeter isolation, and secure physical camera/microphone deployment.

```mermaid
flowchart TD
    subgraph Client & Network Boundary
        Client["Untrusted Client / User"] --> HTTPS["TLS / HTTPS Transport"]
        HTTPS --> CORS["CORS & Origin Filtering"]
        HTTPS --> XSRF["XSRF & CSRF Protection (.streamlit/config.toml)"]
    end

    subgraph Input Sanitization & Attack Surface Hardening
        CORS --> INP["Input Security Tier (observox.utils.security)"]
        INP --> ST["Path Traversal Defense (sanitize_filename)"]
        INP --> SZ["Byte Quotas (validate_file_size: 500MB/100MB/10MB)"]
        INP --> MB["Magic Byte Sniffing (validate_file_magic_bytes)"]
        INP --> TMP["Safe Auto-Purging Temp Files (SafeTemporaryFile)"]
    end

    subgraph Authentication & Access Control
        MB --> AUTH["Auth & RBAC Tier (observox.auth)"]
        AUTH --> HASH["PBKDF2-HMAC-SHA256 (100k Iterations, 16B Salt)"]
        AUTH --> JWT["Signed HMAC-SHA256 Bearer Tokens"]
        AUTH --> RBAC["Role Hierarchy (Admin / Instructor / Auditor)"]
    end

    subgraph Application & Persistence Protection
        RBAC --> SQL["Parameterized SQL (Zero String Concatenation)"]
        SQL --> WAL["SQLite Engine (Foreign Keys ON, WAL Mode)"]
        SQL --> LOG["Structured Logging with Secret Redaction"]
        SQL --> AUD["Immutable Audit Trail (audit_events)"]
    end
```

---

## 2. Threat Modeling & Defense Matrix (OWASP / STRIDE)

| Threat Category | Potential Vector | OBSERVOX Mitigation Strategy | Verification Mechanism |
|---|---|---|---|
| **Injection** | Malicious SQL in session queries or search filters | 100% parameterized queries via `execute(query, params)`. Zero dynamic SQL string concatenation. | `tests/test_database.py`, `tests/test_backend_api.py` |
| **Path Traversal** | Filename manipulation (e.g. `../../etc/shadow`) in file uploads | `sanitize_filename()` strips all path separators, rejects reserved Windows device names (`CON`, `PRN`, `NUL`), and enforces alphanumeric safe-character masks. | `tests/test_security_privacy.py` |
| **MIME / Container Spoofing** | Disguising executables or scripts as `.mp4`, `.wav`, or `.csv` | `validate_file_magic_bytes()` sniffs initial header bytes against genuine container signatures (`ftyp`, `RIFF`, `WAVE`, binary NUL byte absence in CSV). | `tests/test_security_privacy.py` |
| **Denial of Service (DoS)** | Oversized video/audio upload exhausting RAM or disk | Strict byte quota enforcement (`validate_file_size`): Video $\le 500$ MB, Audio $\le 100$ MB, CSV $\le 10$ MB. | `tests/test_security_privacy.py` |
| **Credential Leakage** | Hardcoded secrets or credentials printed in log files | Zero hardcoded secrets in repository. `.env` Git-ignored. `SecretRedactingFormatter` automatically masks passwords, Bearer tokens, and API keys. | Codebase scan, `test_logging_credential_redaction` |
| **Broken Access Control** | Unauthorized session deletion or configuration changes | RBAC dependency injection (`require_roles(["admin"])`). Session deletion restricted to administrators. | `tests/test_backend_api.py` |
| **Sensitive Data Exposure** | Internal stack traces leaked in REST API errors | RFC 7807 error envelopes return sanitized human-readable error messages without leaking Python tracebacks or local filesystem paths. | `tests/test_backend_api.py` |

---

## 3. Secrets and Configuration Management

### 3.1 Zero Hardcoded Secrets Policy
- All secrets, API keys, and sensitive tokens are resolved exclusively from environment variables via `os.getenv()`.
- `.env` and `.env.local` are explicitly excluded from version control in `.gitignore`.
- `.env.example` provides non-sensitive placeholders for operational deployment.

### 3.2 Automated Log Credential Redaction
All logging through `observox.config.logging_config` passes through `SecretRedactingFormatter`, which utilizes regular expression filters to mask:
- Plaintext passwords: `password: [REDACTED]`
- Bearer tokens: `Bearer [REDACTED_TOKEN]`
- Password hashes: `[REDACTED_PASSWORD_HASH]`
- API keys and tokens: `api_key: [REDACTED]`

---

## 4. Input Security & Safe File Lifecycle

### 4.1 Filename Sanitization (`sanitize_filename`)
User-provided filenames are treated as untrusted input. The sanitizer:
1. Strips all directory components using `os.path.basename`.
2. Replaces all characters outside `^[a-zA-Z0-9_.-]+$` with underscores.
3. Detects and prepends reserved Windows device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1-9`, `LPT1-9`).
4. Rejects hidden files (prepends `file_` to leading dots).
5. Truncates length to 100 characters while preserving valid extensions.

### 4.2 MIME & Container Sniffing (`validate_file_magic_bytes`)
OBSERVOX does not trust file extensions alone:
- **MP4:** Requires `ftyp` container box within the first 32 bytes.
- **AVI:** Requires `RIFF` header and `AVI ` format identifier.
- **WAV:** Requires `RIFF` header and `WAVE` format identifier.
- **CSV:** Validates UTF-8 / ASCII encoding and strictly rejects any binary `\x00` (NUL) bytes to prevent executable injection.

### 4.3 Safe Temporary File Lifecycle (`SafeTemporaryFile`)
Temporary media files are created via a context manager that guarantees unlinking on block completion or uncaught exception, preventing disk leakage.

---

## 5. Deployment & Infrastructure Hardening

### 5.1 Streamlit Web Application Hardening (`.streamlit/config.toml`)
```toml
[server]
enableCORS = false
enableXsrfProtection = true
maxUploadSize = 500
headless = true

[browser]
gatherUsageStats = false

[client]
toolbarMode = "minimal"
showErrorDetails = false
```

### 5.2 Dependency Vulnerability Audit
A static scan of the active virtual environment confirms all primary dependencies are current:
- `fastapi==0.162.0`
- `pydantic==2.14.2`
- `starlette==1.10.0`
- `streamlit==1.66.1`
- `opencv-python==5.0.0.93`
- `scikit-learn==1.9.1`
- `numpy==2.4.6`
- `scipy==1.17.1`

---

## 6. Documented Residual Risks

1. **Local Physical Camera & Microphone Interception:**
   OBSERVOX processes inputs from physical OS devices (webcams and microphones). If the host operating system is compromised at the kernel or driver level, audio/video streams could be intercepted prior to reaching OBSERVOX.
2. **Offline Model Adversarial Attacks:**
   MediaPipe face detection and Scikit-Learn classifiers are susceptible to physical adversarial perturbations (e.g. printed adversarial patterns or high-frequency acoustic noise).
3. **Multi-User Co-location on Shared Hosts:**
   When running SQLite in multi-user environments without OS-level file permissions, local OS users with read access to the filesystem could inspect the database file. Production multi-user deployments must utilize file system access control lists (ACLs) or migrate to `PostgreSQLEngine`.

