# OBSERVOX BACKEND & DATABASE ARCHITECTURE (PHASE 8)

## 1. Executive Summary & Design Principles

OBSERVOX Phase 8 decouples presentation, application business logic, and persistence. While preserving the local single-user Streamlit application, it establishes an enterprise-grade backend infrastructure featuring:

1. **FastAPI REST API Service:** Scalable, typed, asynchronous endpoints covering session management, attendance tracking, multimodal analytics, multi-format reporting, recommendations, and audit queries.
2. **Database Engine & Dialect Abstraction:** High-performance local SQLite engine with WAL journaling, transaction isolation, and foreign key enforcement, designed with pluggable adapters ready for PostgreSQL scale-out.
3. **Reversible Migration Engine:** Zero-dependency, idempotent migration runner tracking schema evolution non-destructively over existing databases.
4. **Domain Repository Pattern:** Modular repositories isolating SQL operations from UI components, enforcing safe parameterized queries and atomic rollbacks.
5. **Authentication Preparation & RBAC:** PBKDF2-HMAC-SHA256 password hashing, signed Bearer access tokens, and Role-Based Access Control (`admin`, `instructor`, `auditor`) with seamless demo mode fallback.

```mermaid
flowchart TD
    subgraph Presentation Layer
        UI["Streamlit Web App<br/>app.py"]
        API_Client["External Clients / LMS / Mobile<br/>(Future Integration)"]
    end

    subgraph Backend API Service Tier (FastAPI)
        R_Health["Health & Diagnostics<br/>/api/v1/health"]
        R_Sess["Session Lifecycle<br/>/api/v1/sessions"]
        R_Att["Attendance & Roster<br/>/api/v1/sessions/{id}/attendance"]
        R_Ana["Analytics & Longitudinal<br/>/api/v1/analytics"]
        R_Rep["Reports & Exports<br/>/api/v1/sessions/{id}/reports"]
        R_Rec["Recommendations & Feedback<br/>/api/v1/recommendations"]
        R_Auth["Authentication & RBAC<br/>/api/v1/auth"]
        R_Aud["Audit Trail Queries<br/>/api/v1/audit"]
        
        MW["Middlewares<br/>CorrelationId (X-Request-ID) | ProcessTime (X-Process-Time) | Global Error Envelopes"]
    end

    subgraph Service & Domain Logic Tier
        SS["SessionService"]
        PS["ProcessingService"]
        ES["ExportService"]
        FB["AdaptiveFeedbackManager"]
        RE["AdaptiveRecommendationEngine"]
    end

    subgraph Data Access & Persistence Tier
        DM["DatabaseManager Facade"]
        SR["SessionRepository"]
        AR["AttendanceRepository"]
        OR["ObservationRepository<br/>(Tracking / Audio / Fusion)"]
        RR["RecommendationRepository"]
        FR["FeedbackRepository"]
        MR["ModelRepository"]
        AUR["AuditRepository"]
        UR["UserRepository"]
        
        MIG["MigrationRunner<br/>(schema_migrations)"]
        ENG["DatabaseEngine<br/>SQLiteEngine (WAL) | PostgreSQLEngine"]
    end

    UI --> DM
    UI --> SS
    API_Client --> MW
    MW --> R_Health & R_Sess & R_Att & R_Ana & R_Rep & R_Rec & R_Auth & R_Aud
    R_Sess & R_Att & R_Ana & R_Rep & R_Rec --> SS & PS & ES & FB & RE
    SS & PS & ES & FB & RE --> DM
    DM --> SR & AR & OR & RR & FR & MR & AUR & UR
    SR & AR & OR & RR & FR & MR & AUR & UR --> ENG
    MIG --> ENG
```

---

## 2. Database Architecture & Schema Evolution

### 2.1 Database Abstraction Layer (`DatabaseEngine`)
The database connection lifecycle is decoupled from direct SQLite calls via `DatabaseEngine`:
- **`SQLiteEngine`:** Concrete engine used for local, zero-setup deployment. Configures:
  - `PRAGMA foreign_keys = ON;` (relational integrity enforcement).
  - `PRAGMA journal_mode = WAL;` (Write-Ahead Logging for high-concurrency read performance).
  - `sqlite3.Row` factory for dict-like column access.
  - Automatic atomic transaction commit on block exit and rollback on exception.
- **`PostgreSQLEngine`:** Prepared database adapter for multi-tenant enterprise deployments using connection pooling and PostgreSQL dialects.

### 2.2 Entity Relationship Model

```mermaid
erDiagram
    users ||--o{ sessions : owns
    users ||--o{ instructor_feedback : submits
    users ||--o{ audit_events : triggers
    sessions ||--o{ participants : enrolls
    sessions ||--o{ attendance_records : tracks
    sessions ||--o{ tracking_events : records
    sessions ||--o{ audio_metrics : logs
    sessions ||--o{ fusion_scores : computes
    sessions ||--o{ recommendations : generates
    sessions ||--o{ instructor_feedback : receives
    recommendations ||--o{ instructor_feedback : evaluates

    users {
        string id PK
        string username UK
        string email UK
        string password_hash
        string full_name
        string role
        int is_active
        string created_at
        string updated_at
    }

    sessions {
        string id PK
        string title
        string session_type
        string owner_id FK
        string status
        string start_time
        string end_time
        real duration_seconds
        string settings_json
        string created_at
        string updated_at
    }

    participants {
        int id PK
        string session_id FK
        int track_id
        string roster_name
        string student_id
        string notes
        string created_at
    }

    attendance_records {
        int id PK
        string session_id FK
        int participant_id FK
        int track_id
        string status
        real first_seen
        real last_seen
        real presence_duration_seconds
        real presence_percentage
        int detection_intervals
        string created_at
        string updated_at
    }

    recommendations {
        string id PK
        string session_id FK
        real timestamp
        string condition
        string explanation
        string suggestion
        string confidence
        string rule_source
        string priority
        string supporting_metrics
    }

    instructor_feedback {
        string id PK
        string recommendation_id FK
        string session_id FK
        string user_id FK
        string action
        int rating
        string comment
        string rule_name
        string created_at
    }

    model_metadata {
        string id PK
        string model_name
        string model_type
        string version
        string hyperparameters
        string metrics
        string artifact_path
        int is_active
        string created_at
    }

    audit_events {
        string id PK
        string timestamp
        string actor_id
        string event_type
        string entity_type
        string entity_id
        string action
        string details
        string ip_address
        string status
    }
```

### 2.3 Migration System (`MigrationRunner`)
The migration framework manages versioned schema evolution through an append-only `schema_migrations` table:
- **`v001_initial_schema`:** Baseline entities (`sessions`, `participants`, `attendance_records`, `tracking_events`, `audio_metrics`, `fusion_scores`, `recommendations`) and performance B-Tree indexes.
- **`v002_phase8_extensions`:** Non-destructive column additions (`session_type`, `owner_id`, `settings_json` on `sessions`), `users`, `instructor_feedback`, `model_metadata`, `audit_events`, and auxiliary indexes.
- **Idempotency & Reversibility:** Running migrations repeatedly is a safe no-op. Full rollback down to any previous version is supported.

---

## 3. Session Lifecycle & Crash Recovery

The `SessionRepository` and `SessionService` enforce strict lifecycle invariants:

```mermaid
stateDiagram-v2
    [*] --> CREATED : POST /api/v1/sessions
    CREATED --> ACTIVE : Processing started
    ACTIVE --> PAUSED : Video source paused / transient pause
    PAUSED --> ACTIVE : Video source resumed
    ACTIVE --> COMPLETED : POST /api/v1/sessions/{id}/close
    PAUSED --> COMPLETED : POST /api/v1/sessions/{id}/close
    ACTIVE --> FAILED : Hardware crash / unhandled failure
    PAUSED --> FAILED : System crash
    FAILED --> COMPLETED : Recovery reconciliation
    COMPLETED --> [*]
```

### 3.1 Idempotent & Safe Session Closure
- Redundant calls to `/close` verify if the session is already in `completed` status, returning the completed record without re-calculating or corrupting final durations.
- Durations are automatically derived from the difference between ISO UTC start and end timestamps.

### 3.2 Interrupted Processing Crash Recovery
When the application server restarts after an ungraceful shutdown (power loss, OS crash), `db.sessions.get_unclosed_sessions()` queries all sessions lingering in `active` or `paused` state:
- Identifies the latest recorded timestamp across `fusion_scores` and `audio_metrics`.
- Reconciles participant presence duration up to the last valid observation quantum.
- Transitions session status to `completed` with a recovery audit log entry.

---

## 4. Authentication Preparation & Security Architecture

### 4.1 Cryptographic Password Security
User passwords are never stored in plaintext. They are hashed using **PBKDF2-HMAC-SHA256**:
- 100,000 hash iterations.
- 16 bytes (128 bits) of cryptographically secure random salt generated via `os.urandom`.
- Formatted as `pbkdf2_sha256$100000$<salt_hex>$<key_hex>`.
- Verification performed in constant time via `hmac.compare_digest` to prevent timing attacks.

### 4.2 Stateless Bearer Access Tokens
- Signed using HMAC-SHA256 (`HS256`).
- Standard payload claims: `sub` (User ID), `username`, `role`, `iat` (issued at), `exp` (expiration timestamp).
- Base64URL encoding with tamper-evident digital signatures.

### 4.3 Role-Based Access Control (RBAC)
Three distinct access tiers are enforced:
1. **`admin`:** Full administrative access (user management, model activation, system health, audit logs, session management).
2. **`instructor`:** Classroom observation, attendance roster mapping, recommendation feedback, session lifecycle, export downloads.
3. **`auditor`:** Read-only compliance inspection (audit trails, aggregated analytics, attendance records).

### 4.4 Demo / Single-User Mode Fallback
By default, `AUTH_ENABLED=false` in development and single-user Streamlit deployments. In this mode, incoming requests without an `Authorization: Bearer` header automatically resolve to an internal `GuestInstructor` administrator context. This ensures existing workflows, local demos, and historical test fixtures run seamlessly without requiring manual login tokens, while production deployments can enable strict token authentication instantly by setting `AUTH_ENABLED=true`.

---

## 5. Reliability & Production Hardening

1. **Request Correlation Tracking:**
   Every HTTP request is intercepted by `CorrelationIdMiddleware`, assigning a unique `X-Request-ID` (e.g. `req-a1b2c3d4e5f6`) which is propagated into response headers, application logs, and database audit entries.
2. **Process Timing:**
   `ProcessTimeMiddleware` records request duration in milliseconds and appends `X-Process-Time: 12.4ms` to response headers.
3. **Structured RFC 7807 Error Envelopes:**
   All exceptions—including Pydantic validation errors (422), resource not found (404), conflicts (409), unauthorized access (401/403), and internal errors (500)—are formatted into a consistent JSON response:
   ```json
   {
     "status": "error",
     "error": "Resource not found",
     "detail": "Session 'session-20261102-01' not found.",
     "timestamp": "2026-11-02T15:30:00Z",
     "correlation_id": "req-98f7e6d5c4b3"
   }
   ```
4. **Pagination Envelopes:**
   Listing endpoints for sessions, users, and audit logs accept `limit` and `offset` query parameters, returning standard pagination metadata: `items`, `total`, `limit`, `offset`, and `has_more`.

