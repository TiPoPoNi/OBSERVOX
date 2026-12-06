# OBSERVOX BACKEND REST API REFERENCE

## 1. Overview & Protocol Specification

The OBSERVOX REST API provides asynchronous, typed endpoints for classroom session orchestration, attendance tracking, synchronized multimodal analytics, multi-format reporting, and instructor feedback.

- **Base URL:** `http://localhost:8000`
- **Interactive Swagger Documentation:** `http://localhost:8000/docs`
- **ReDoc Technical Specification:** `http://localhost:8000/redoc`
- **OpenAPI Schema Definition:** `http://localhost:8000/openapi.json`
- **Specification Standard:** OpenAPI 3.1.0 / RFC 7807

---

## 2. Common Headers & Standard Response Envelopes

### 2.1 Request Headers
| Header | Type | Description |
|---|---|---|
| `Authorization` | `string` | Optional/Required Bearer access token: `Bearer <jwt_token>` (defaults to Guest Instructor when `AUTH_ENABLED=false`) |
| `X-Request-ID` | `string` | Optional client-provided correlation ID. Auto-generated as `req-<uuid>` if omitted |
| `Content-Type` | `string` | `application/json` for POST / PATCH bodies |

### 2.2 Response Headers
| Header | Example | Description |
|---|---|---|
| `X-Request-ID` | `req-a1b2c3d4e5f6` | Unique correlation ID for cross-system distributed tracing |
| `X-Process-Time` | `14.25ms` | Server-side execution duration |

### 2.3 Response Envelope Formats

#### Success Response (`APIResponse[T]`)
```json
{
  "status": "success",
  "data": { ... },
  "error": null,
  "detail": null,
  "timestamp": "2026-11-02T15:30:00.123456+00:00",
  "correlation_id": "req-a1b2c3d4e5f6"
}
```

#### Paginated Response (`APIResponse[PaginatedResponse[T]]`)
```json
{
  "status": "success",
  "data": {
    "items": [ ... ],
    "total": 42,
    "limit": 20,
    "offset": 0,
    "has_more": true
  },
  "timestamp": "2026-11-02T15:30:00.123456+00:00",
  "correlation_id": "req-a1b2c3d4e5f6"
}
```

#### Error Envelope (RFC 7807 Aligned)
```json
{
  "status": "error",
  "data": null,
  "error": "Resource not found",
  "detail": "Session 'session-20261102-01' not found.",
  "timestamp": "2026-11-02T15:30:00.123456+00:00",
  "correlation_id": "req-a1b2c3d4e5f6"
}
```

---

## 3. Endpoints Catalog

### 3.1 Health & Diagnostics

#### `GET /health` & `GET /api/v1/health`
Performs a deep diagnostic check of database latency, filesystem write status, and service uptime.

**Example Request:**
```bash
curl -X GET "http://localhost:8000/api/v1/health"
```

**Example Response (200 OK):**
```json
{
  "status": "success",
  "data": {
    "status": "ok",
    "timestamp": "2026-11-02T15:30:00Z",
    "version": "1.0.0",
    "database_status": "connected",
    "database_latency_ms": 1.45,
    "storage_status": "writable",
    "uptime_seconds": 3600.0
  },
  "correlation_id": "req-health-001"
}
```

---

### 3.2 Session Lifecycle

#### `POST /api/v1/sessions`
Create a new classroom observation session.

**Request Body (`SessionCreateIn`):**
```json
{
  "title": "CS101 Intro to Neural Networks",
  "session_type": "lecture",
  "session_id": "session-cs101-20261102",
  "settings": {
    "audio_threshold": 0.015,
    "target_fps": 15
  }
}
```

#### `GET /api/v1/sessions`
List sessions with pagination and filtering.

**Query Parameters:**
- `limit` (*int*, default 20, max 100): Page size.
- `offset` (*int*, default 0): Item offset.
- `status` (*string*, optional): Filter by `created`, `active`, `paused`, `completed`, `failed`.
- `session_type` (*string*, optional): Filter by `lecture`, `interactive_seminar`, `lab_workshop`, `quiet_study_or_exam`.
- `owner_id` (*string*, optional): Filter by instructor/owner ID.

#### `GET /api/v1/sessions/{session_id}`
Retrieve complete session details.

#### `PATCH /api/v1/sessions/{session_id}/status`
Transition session status (`active`, `paused`, `completed`, `failed`).

```json
{
  "status": "paused",
  "duration_seconds": 1800.0
}
```

#### `POST /api/v1/sessions/{session_id}/close`
Safely close and finalize an active session with idempotent completion safeguards.

```json
{
  "notes": "Session ended after final student Q&A."
}
```

---

### 3.3 Attendance & Roster Management

#### `GET /api/v1/sessions/{session_id}/attendance`
Retrieve aggregated attendance statistics and individual participant roster mappings.

**Example Response (200 OK):**
```json
{
  "status": "success",
  "data": {
    "session_id": "session-cs101-20261102",
    "total_participants": 28,
    "present_count": 25,
    "insufficient_count": 2,
    "pending_count": 1,
    "average_presence_percentage": 89.4,
    "records": [
      {
        "id": 1,
        "session_id": "session-cs101-20261102",
        "track_id": 101,
        "status": "present",
        "roster_name": "Alice Smith",
        "student_id": "STU-001",
        "first_seen": 12.0,
        "last_seen": 3540.0,
        "presence_duration_seconds": 3200.0,
        "presence_percentage": 94.1,
        "detection_intervals": 14,
        "notes": "Row 1 Left",
        "created_at": "2026-11-02T10:00:00Z",
        "updated_at": "2026-11-02T11:00:00Z"
      }
    ]
  }
}
```

#### `POST /api/v1/sessions/{session_id}/roster`
Map an anonymous computer vision track ID to a student roster identity.

```json
{
  "track_id": 102,
  "roster_name": "Bob Jones",
  "student_id": "STU-002",
  "notes": "Row 2 Center"
}
```

---

### 3.4 Analytics & Longitudinal Trends

#### `GET /api/v1/sessions/{session_id}/analytics`
Compiles observation coverage %, audio activity ratio, modality agreement score, mean activity score, and technical quality indicators (SNR dB, clipping, high noise %).

#### `GET /api/v1/analytics/compare`
Compares two sessions across baseline metrics with explicit compatibility guardrails.
- `session_a_id`: Baseline session ID.
- `session_b_id`: Target session ID.

#### `GET /api/v1/analytics/longitudinal`
Returns weekly and monthly trend aggregations and sensor quality drift tracking across historical sessions.

---

### 3.5 Reports & Data Exports

#### `GET /api/v1/sessions/{session_id}/reports/html`
Streams a responsive, publication-grade HTML observation report with embedded `@media print` CSS layout.

#### `GET /api/v1/sessions/{session_id}/reports/json`
Downloads a machine-readable JSON file containing session metadata, attendance records, timeline intervals, and recommendations.

#### `GET /api/v1/sessions/{session_id}/reports/csv`
Downloads a comprehensive multi-section CSV export containing session headers, attendance rosters, and chronological fusion timeline scores.

---

### 3.6 Pedagogical Recommendations & Feedback

#### `GET /api/v1/sessions/{session_id}/recommendations`
Lists recommendations logged for the session, optionally filtered by `priority=High|Medium|Low`.

#### `POST /api/v1/recommendations/{recommendation_id}/feedback?session_id={session_id}`
Logs instructor response to an automated recommendation.

**Request Body (`FeedbackIn`):**
```json
{
  "action": "accept",
  "rating": 5,
  "comment": "Re-engaged students with an open-ended question.",
  "rule_name": "sustained_low_activity"
}
```

#### `GET /api/v1/feedback/stats`
Retrieves aggregated acceptance and dismissal metrics across all instructor interactions.

---

### 3.7 Authentication & User Management

#### `POST /api/v1/auth/register`
Create a new user account with PBKDF2 password hashing.

```json
{
  "username": "dr_rishi",
  "email": "rishi@university.edu",
  "password": "SuperSecurePassword2026!",
  "full_name": "Dr. Rishi",
  "role": "instructor"
}
```

#### `POST /api/v1/auth/login`
Authenticate with credentials to receive a signed Bearer token.

```json
{
  "username": "dr_rishi",
  "password": "SuperSecurePassword2026!"
}
```

**Response (200 OK):**
```json
{
  "status": "success",
  "data": {
    "access_token": "eyJhbGciOi...<signed_jwt_token>",
    "token_type": "bearer",
    "expires_in_seconds": 86400,
    "user_id": "usr-a1b2c3d4",
    "username": "dr_rishi",
    "role": "instructor"
  }
}
```

#### `GET /api/v1/auth/me`
Retrieve user profile of the active Bearer token.

---

### 3.8 Audit Trail & Compliance

#### `GET /api/v1/audit`
Query immutable system audit log records (restricted to `admin` and `auditor` roles).

**Query Parameters:**
- `limit`, `offset`: Pagination.
- `actor_id`: Filter by actor/user.
- `entity_type`: Filter by `session`, `user`, `attendance`, `recommendation`.
- `event_type`: Filter by `session_created`, `session_closed`, `user_login`, `data_export`.

