# System Architecture Specification (`OBSERVOX v2.0.0`)

OBSERVOX (**Multimodal Attendance & Engagement Agent**) is an explainable, local-first classroom intelligence and teacher-assisted attendance platform.

The architecture separates public static browser demonstration (`docs_site/` deployed on GitHub Pages) from the full local Python API & processing engine: API transport (`FastAPI`), service orchestration (`SessionService`, `ProcessingService`, `ExportService`), local perceptual analysis (`Vision`, `Audio`, `Fusion`, deterministic `RecommendationEngine`), optional research ML models (`intelligence/`, `mlops/`), and durable SQLite/PostgreSQL persistence.

---

## Architecture Diagram Index

All diagrams are maintained as standalone Mermaid sources under [`docs/architecture/`](architecture/):

| Diagram | Source | Scope |
|---|---|---|
| **1. System Architecture** | [`system-architecture.mmd`](architecture/system-architecture.mmd) | Multi-layer runtime boundary across UI, API, services, perceptual core, MLOps, and storage |
| **2. Component Architecture** | [`component-architecture.mmd`](architecture/component-architecture.mmd) | Internal package dependency map inside `src/observox/` |
| **3. Data Flow** | [`data-flow.mmd`](architecture/data-flow.mmd) | Consent gating, raw media disposal, numerical aggregation, and instructor review |
| **4. Multimodal Pipeline** | [`multimodal-pipeline.mmd`](architecture/multimodal-pipeline.mmd) | Dual-branch visual + audio feature extraction, temporal alignment, and fusion strategies |
| **5. Recommendation Workflow** | [`recommendation-workflow.mmd`](architecture/recommendation-workflow.mmd) | Deterministic classroom rules, sensor diagnostics, evidence traces, and optional LLM formatting |
| **6. Database ER Diagram** | [`database-erd.mmd`](architecture/database-erd.mmd) | Migrated SQLite schema (`v001`–`v003`) across 14 tables and foreign-key cascades |
| **7. Session Lifecycle** | [`session-lifecycle.mmd`](architecture/session-lifecycle.mmd) | State machine transitions from `Created` through `Completed`, `Reviewed`, and `Purged` |
| **8. Sequence Diagram** | [`sequence-diagram.mmd`](architecture/sequence-diagram.mmd) | End-to-end runtime sequence from instructor consent to audit-logged confirmation |
| **9. Deployment Architecture** | [`deployment-architecture.mmd`](architecture/deployment-architecture.mmd) | Separation between Mode A (private local hardware) and Mode B (public synthetic demo) |
| **10. CI/CD Pipeline** | [`cicd-pipeline.mmd`](architecture/cicd-pipeline.mmd) | Automated linting, pytest suites, security audits, and Docker build workflows |

---

## High-Level System Overview

```mermaid
flowchart TB
    subgraph ClientLayer["Presentation & API Clients"]
        GH["GitHub Pages Static Web App (docs_site/ — Synthetic JS Demo)"]
        CLI["Python CLI / Benchmark Scripts"]
        API_CLIENT["HTTP REST / FastAPI Client (:8000)"]
    end

    subgraph EdgeSecurity["Edge & Input Validation"]
        SEC["Security Controls (observox.utils.security)"]
        PRIV["Privacy & Consent Controls (observox.privacy)"]
        AUTH["PBKDF2 + HMAC Bearer + RBAC (observox.auth)"]
    end

    subgraph ApplicationServices["Service Orchestration Tier"]
        FASTAPI["FastAPI Backend (src/observox/api)"]
        SESS_SVC["SessionService"]
        PROC_SVC["ProcessingService"]
        EXP_SVC["ExportService"]
    end

    subgraph MultimodalCore["Local-First Multimodal Engine"]
        VIS["Vision Engine (MediaPipe BlazeFace + ByteTrack IoU)"]
        AUD["Audio Engine (RMS, ZCR, Spectral VAD + SNR)"]
        FUS["Multimodal Synchronizer & Fusion Engine"]
        REC["Deterministic Pedagogical Recommendation Engine"]
    end

    subgraph Persistence["Storage & Audit Layer"]
        DB["DatabaseManager & Repositories (WAL SQLite / PostgreSQL Abstraction)"]
        FS["Local Artifacts (data/models, exports, logs)"]
    end

    GH -.->|Client-Side Synthetic Demo Only| API_CLIENT
    API_CLIENT --> AUTH --> FASTAPI --> SESS_SVC
    SESS_SVC --> PRIV
    PROC_SVC --> VIS --> FUS
    PROC_SVC --> AUD --> FUS
    FUS --> REC --> DB
    EXP_SVC --> FS
    SESS_SVC --> DB
    DB --> FS
```

---

## Core Architectural Principles

1. **Privacy-by-Design & Zero Biometrics:** MediaPipe extracts relative bounding boxes `[x, y, w, h]` and confidence values only; no facial embeddings or cross-session identifiers are generated.
2. **Epistemic Transparency:** Automated tracking records `Present Estimate` pending instructor verification. Output labels describe observable activity patterns (`Quiet Listening`, `Interactive Turn-Taking`) rather than mental states.
3. **Resilient Multimodal Fusion:** The `Confidence-Aware` fusion engine down-weights degraded channels (e.g., camera dark/occluded or mic clipping/high noise) instead of failing when one sensor drops out.
4. **Repository Isolation & Migration Versioning:** Forward-only SQL migrations (`v001`–`v003`) are managed by `MigrationRunner`, keeping schema evolution atomic and deterministic.
5. **Strict Mode Separation (`is_demo`):** Synthetic classroom fixtures (`is_demo=1`) used in public sandboxes are explicitly flagged and filtered separately from private local sessions (`is_demo=0`).
