# OBSERVOX Professional Design System & UI/UX Architecture

This document specifies the design tokens, visual hierarchy, component architecture, and epistemic principles governing the **OBSERVOX** multimodal classroom intelligence interface.

---

## 1. Design Philosophy & Core Principles

OBSERVOX is engineered for academic researchers, educational administrators, and classroom instructors. Its user interface rejects consumer dashboard gimmicks (unnecessary gradients, bouncy animations, card clutter, ungrounded gauges) in favor of a **clinical, high-density, accessible analytics platform**.

### Core Tenets

1. **Epistemic Integrity**  
   - Interfaces never present observable physical movement or sound as direct measurements of internal cognitive attention, comprehension, or emotion.
   - Metrics are explicitly designated as *Observable Physical Classroom Activity Proxies (0–100)*.
2. **Zero Fake Data**  
   - Every metric, chart coordinate, indicator, and table cell queries the underlying SQLite/PostgreSQL database, ML model registry, or live telemetry stream.
   - Empty states are explicit, actionable, and informative.
3. **Privacy-First Visibility**  
   - System state prominently verifies local-first offline inference (`100% Local & Privacy-Preserving`).
   - Ephemeral spatial tracking IDs (`#P_1`, `#P_2`) are clearly differentiated from verified student identities.
   - Explicit participant notification and privacy consent is programmatically verified before recording starts.
4. **Clinical Precision & Accessibility**  
   - All text and interactive elements satisfy **WCAG AA contrast standards** ($\ge 4.5:1$ against adjacent backgrounds).
   - Numeric quantities, durations, and financial/temporal data employ **tabular figures** (`tnum` / monospaced numerals) to eliminate layout jitter.

---

## 2. Design Tokens & Color System

The design system is constructed on a refined Slate neutral palette paired with an accessible cobalt primary accent and semantic status tokens.

### 2.1 Color Palette

| Token Name | Hex Code | Purpose | WCAG Contrast |
| :--- | :--- | :--- | :--- |
| `COLOR_PRIMARY` | `#2563eb` | Primary actions, key trendlines, active tabs | 4.8:1 on `#ffffff` |
| `COLOR_PRIMARY_HOVER` | `#1d4ed8` | Interactive button hover states | 6.5:1 on `#ffffff` |
| `COLOR_PRIMARY_LIGHT` | `#eff6ff` | Subtle active card backgrounds | — |
| `COLOR_TEXT_PRIMARY` | `#0f172a` | Headers, KPIs, high-contrast text | 16.2:1 on `#ffffff` |
| `COLOR_TEXT_SECONDARY` | `#334155` | Body copy, descriptions, table contents | 9.5:1 on `#ffffff` |
| `COLOR_TEXT_MUTED` | `#64748b` | Captions, axis labels, subtitles | 4.6:1 on `#ffffff` |
| `COLOR_BG_CANVAS` | `#f8fafc` | Page canvas background | Neutral |
| `COLOR_BG_CARD` | `#ffffff` | Card and container surfaces | Neutral |
| `COLOR_BG_MUTED` | `#f1f5f9` | Subdued tags, code blocks, chips | Neutral |
| `COLOR_BORDER_SUBTLE` | `#e2e8f0` | Card borders, table dividers | Neutral |
| `COLOR_BORDER_STRONG` | `#cbd5e1` | Active input borders, scrollbar thumbs | Neutral |

### 2.2 Semantic Status Tokens

| Status | Text Color | Background Color | Border Color | Accent Color | Intent / Usage |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Success** | `#065f46` | `#ecfdf5` | `#a7f3d0` | `#10b981` | Present attendance, normal noise level, verified offline status |
| **Warning** | `#92400e` | `#fffbeb` | `#fde68a` | `#f59e0b` | Unmapped attendees, temporary disappearance, caution alerts |
| **Danger** | `#991b1b` | `#fef2f2` | `#fecaca` | `#ef4444` | Live recording active, insufficient presence, critical noise spike |
| **Info** | `#1e40af` | `#eff6ff` | `#bfdbfe` | `#3b82f6` | Guidance notices, heuristic rule source, general information |
| **Neutral** | `#334155` | `#f8fafc` | `#e2e8f0` | `#64748b` | Standby states, completed sessions, unassigned metrics |

---

## 3. Typography & Spacing Scale

### 3.1 Typeface Scale

```css
font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
```

- **H1 (Header Banner):** `1.55rem` (24.8px), `font-weight: 700`, `letter-spacing: -0.01em`
- **H2 (Section Headings):** `1.35rem` (21.6px), `font-weight: 700`
- **H3 (Subsections):** `1.05rem` (16.8px), `font-weight: 600`
- **Metric Values:** `1.65rem`–`1.75rem` (28px), `font-weight: 700`, `font-variant-numeric: tabular-nums`
- **Metric Labels:** `0.78rem`–`0.82rem` (13px), `font-weight: 600`, `text-transform: uppercase`, `letter-spacing: 0.04em`
- **Body Regular:** `0.88rem`–`0.92rem` (14px–14.7px), `font-weight: 400`, `line-height: 1.5`
- **Captions & Metadata:** `0.75rem`–`0.80rem` (12px–12.8px), `font-weight: 400`
- **Monospace (Code / IDs / Timestamps):** `'SFMono-Regular', Consolas, Menlo, monospace`, `font-size: 0.85em`

### 3.2 Spacing & Radii Tokens

- **Radius SM:** `4px` (Chips, tags, small action buttons)
- **Radius MD:** `8px` (Cards, metric containers, table wrappers, tabs)
- **Radius LG:** `12px` (Empty state containers, modals, popovers)
- **Elevation Subtle:** `0 1px 3px 0 rgba(15, 23, 42, 0.05), 0 1px 2px -1px rgba(15, 23, 42, 0.05)`
- **Elevation MD:** `0 4px 6px -1px rgba(15, 23, 42, 0.07), 0 2px 4px -2px rgba(15, 23, 42, 0.05)`

---

## 4. Reusable UI Components

All components are encapsulated in [`src/observox/ui/styles/design_system.py`](file:///c:/Users/rishi/OneDrive/Documents/2.Projects/Skill%20wallet%20Gen%20ai/src/observox/ui/styles/design_system.py).

### 4.1 Global Design System CSS Injection
`inject_design_system_css()`: Injects custom CSS rules resetting padding, standardizing tab headers, establishing typography scales, and applying elevation shadows to `div[data-testid="stMetric"]`.

### 4.2 Status Badge (`render_status_badge`)
Generates an accessible inline pill badge with semantic color coding.
```python
render_status_badge("LIVE RECORDING", "danger")
render_status_badge("PRESENT", "success")
```

### 4.3 Section Heading (`render_section_heading`)
Renders a standardized header with title, subtitle, and an optional status pill.
```python
render_section_heading(
    title="Attendance Ledger & Roster Workspace",
    subtitle="Sustained classroom presence verification...",
    badge_text="Audited Presence",
    badge_status="success",
)
```

### 4.4 Alert Box (`render_alert_box`)
Subtly bordered, left-accented alert box with semantic iconography.
```python
render_alert_box(
    title="Unfinalized Sessions Detected (2)",
    message="There are 2 sessions marked active without proper closure.",
    level="warning",
    icon="⚠️",
)
```

### 4.5 Empty State Container (`render_empty_state`)
Centered dashed-border container with clear instructions when no data is available.
```python
render_empty_state(
    title="No Recorded Sessions Found",
    description="Start a live recording session or load a synthetic classroom demo...",
    icon="📂",
)
```

### 4.6 Themed Plotly Figure (`get_themed_plotly_layout`)
Returns standard Plotly layout parameters:
- Completely transparent plot and paper backgrounds (`rgba(0,0,0,0)`).
- Inter font stack.
- Subtle gridlines (`#e2e8f0`).
- Responsive horizontal legends placed above the chart canvas.

---

## 5. Workspaces Specification

The platform is structured into 7 dedicated workspaces accessible via the top navigation tabs:

```
[ 📊 Overview ] [ 📹 Live Session ] [ 📋 Attendance ] [ 🧠 Intelligence & Activity ] [ 🔬 Research & MLOps ] [ 📑 Reports & Exports ] [ ⚙️ Settings & Privacy ]
```

### 1. Dashboard Overview (`views/overview.py`)
- **System Telemetry Bar:** Displays real-time state, total recorded sessions, attendees, average presence rate, latest activity score proxy, and multimodal signal quality index.
- **Active Recording Banner:** Appears dynamically when an observation session is actively running.
- **Recent Sessions Table:** Formatted tabular view with status badges, start times, durations, and clean column configurations.

### 2. Live Session Workspace (`views/session.py`)
- **Session Controller:** Start, Pause, Resume, and Stop controls with explicit participant consent verification checkbox.
- **Session Finalization Safety:** Popover confirmation dialog preventing accidental session termination.
- **Media Ingestion Engine:** Supports Synthetic Classroom Simulation, Pre-Recorded Video Upload (with file size, extension, and magic-byte security checks), and Live Webcam.
- **Real-Time Telemetry:** Live detection counters, tracking IDs (`#P_1`), status, and spatial coordinates.

### 3. Attendance Workspace (`views/attendance.py`)
- **Presence Ledger:** Lists ephemeral track IDs, verified student names, student IDs, presence durations, and detection intervals.
- **Teacher-Operated Manual Roster Mapping:** Interactive form allowing teachers to associate track IDs with names without automated biometric recognition.
- **Multi-Format Downloads:** Direct CSV and JSON export buttons.

### 4. Intelligence & Multimodal Analytics (`views/analytics.py`)
- **Observable Activity Trajectories:** 0–100 score timeline with shaded activity zones (Low `<30`, Moderate `30–70`, High `>70`).
- **Modality Attribution:** Stacked bar chart attributing score points across Vision, Audio, and Motion.
- **Historical Baseline Comparison:** Evaluates current session activity against longitudinal classroom historical averages.
- **Evidence-Backed Recommendations:** Contextual pedagogical suggestion cards with teacher feedback buttons (`👍 Helpful` / `👎 Not Relevant`) persisted in SQLite.

### 5. Research & MLOps Platform (`views/research.py`)
- **Empirical Model Benchmarks:** Comparison table across Logistic Regression, Random Forest, and Gradient Boosting on 5-Fold GroupKFold splits.
- **Feature Importance Analysis:** Horizontal bar chart visualizing Gini and permutation importances across speech ratio, presence coverage, and motion variance.
- **Model Registry Governance:** Lifecycle stage promotion interface (`Development` $\to$ `Staging` $\to$ `Production` $\to$ `Archived`) with SHA-256 cryptographic checksums.
- **Experiment Tracking Ledger:** Run history tracking hyperparameters, git commit hashes, and validation scores.

### 6. Reports & Multi-Format Exports (`views/reports.py`)
- **Executive Report Card:** Printable summary containing duration, attendees, presence rates, and activity score.
- **Donut & Timeline Visualizations:** Attendance status distribution alongside activity timeline.
- **Export Formats:** Full Multi-Section Session CSV, Attendance Ledger Only CSV, and JSON payload.

### 7. Settings & Privacy Governance (`views/settings.py`)
- **Vision & Audio Hardware:** Device index, MediaPipe detection confidence slider, IoU thresholds, inactive frame limits, and RMS audio sensitivity.
- **Multimodal Weights:** Interactive weight sliders with real-time normalized sum calculation.
- **Data Retention & Pruning:** Prunes records older than $N$ days with a mandatory confirmation safety checkbox.
- **Privacy Audit Checklist:** Visual compliance checklist verifying local offline execution and zero biometric enrollment.

---

## 6. Usability & Safety Verification

1. **Destructive Actions Safeguards:**
   - Database purge and session termination require explicit confirmation checkboxes or popover confirmations.
2. **Form Validation:**
   - Empty roster names are rejected with clear error prompts.
   - Video uploads undergo MIME, file size, and extension validation.
3. **Responsive Layouts:**
   - Grid layouts use proportional columns (`st.columns([3, 1])`, `st.columns([1, 2])`) that collapse gracefully on compact viewports.

