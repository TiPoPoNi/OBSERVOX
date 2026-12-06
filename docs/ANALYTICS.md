# ADVANCED ANALYTICS AND LONGITUDINAL RESEARCH PLATFORM (PHASE 7)

## 1. Executive Summary & Epistemic Framework

OBSERVOX Phase 7 elevates classroom observation from isolated real-time processing to a comprehensive, longitudinal analytics and empirical research platform. Designed with strict empirical rigor, the platform enables educators, department heads, and educational researchers to evaluate classroom dynamics across sessions, weeks, and semesters without reducing complex pedagogy to simplistic numerical judgments.

```mermaid
flowchart TD
    subgraph Data Persistence Tier
        DB[("SQLite Database<br/>Sessions, Attendance, Timeline, Audio")] --> SA["Session Analytics Engine<br/>session_analytics.py"]
        DB --> LA["Longitudinal Analytics Engine<br/>longitudinal.py"]
    end

    subgraph Analytical Intelligence Tier
        SA --> SSum["Session Summary Profile<br/>Coverage %, Agreement, Quality"]
        LA --> Comp["Cross-Session Comparator<br/>Compatibility-Checked"]
        LA --> WM["Weekly & Monthly Aggregations<br/>ISO-Calendar Grouped"]
        LA --> Base["Instructor Baseline Profiler<br/>Empirical Means & Dispersions"]
        LA --> Qual["Sensor Quality Trends<br/>Clipping & Noise Tracking"]
    end

    subgraph Visualization Tier
        SSum --> Plotly["Interactive Plotly Suite<br/>visualizations.py"]
        Comp --> Plotly
        WM --> Plotly
        Plotly --> V1["Multimodal 3-Tier Timeline"]
        Plotly --> V2["Activity Distribution Histogram"]
        Plotly --> V3["Presence Gantt Chart"]
        Plotly --> V4["Modality Agreement Scatter"]
        Plotly --> V5["Longitudinal Comparison Bar"]
    end

    subgraph Export & Reporting Tier
        SSum --> Exp["Export Service<br/>export_service.py"]
        Exp --> R_HTML["Print-Ready HTML / PDF<br/>@media print Layout"]
        Exp --> R_JSON["Machine-Readable JSON<br/>Structured Schema"]
        Exp --> R_CSV["Comprehensive Multi-Section CSV<br/>Header, Attendance, Timeline"]
    end
```

### Critical Epistemic & Ethical Boundary
> [!IMPORTANT]
> **Classroom analytics describe observable physical signals (acoustic energy, face tracking continuity), not student learning, cognitive focus, or pedagogical quality.**
> 
> The platform enforces:
> - **No Incompatible Session Comparisons:** Never compare a lecture to an exam without explicit, prominent warnings explaining differing baseline dynamics.
> - **Transparent Coverage Metrics:** Every summary explicitly reports visual observation coverage percentage and sensor signal-to-noise ratios.
> - **Privacy Safeguards:** Participant metrics remain linked only to anonymous track IDs or approved local roster pseudonyms; biometric raw embeddings are never retained or exported.

---

## 2. Session Analytics Architecture

The session analytics engine (`observox.analytics.session_analytics`) ingests synchronized multimodal timelines and audio/visual metrics to construct an evidence-grounded session profile.

### 2.1 Core Metrics & Formulae

1. **Visual Observation Coverage (%):**
   The percentage of analysis windows where visual tracking actively maintained confident face presence:
   $$\text{Coverage}_{\text{vis}} = \frac{N(\text{visual\_presence} > 0.05)}{N_{\text{total\_windows}}} \times 100\%$$

2. **Audio Activity Timeline & Ratio:**
   Acoustic speech duration divided by active session duration:
   $$\text{Ratio}_{\text{aud}} = \frac{N(\text{audio\_activity} > 0.15)}{N_{\text{total\_windows}}}$$

3. **Multimodal Agreement & Divergence:**
   Window-by-window correlation and absolute error between visual presence and vocal activity:
   $$\text{Divergence} = \frac{1}{N} \sum_{i=1}^{N} \left| \text{visual\_presence}_i - \text{audio\_activity}_i \right|$$
   $$\text{Agreement} = 1.0 - \text{Divergence}$$
   - *High Agreement:* Visual presence and acoustic activity co-occur (e.g. active seminars, interactive Q&A).
   - *Low Agreement:* Disconnected signals (e.g. slide presentation with dark room, or silent individual reading exam).

4. **Technical Recording Quality Indicators:**
   - **Mean SNR (dB):** Logarithmic signal-to-noise ratio calculated from RMS speech vs. estimated noise floor:
     $$\text{SNR}_{\text{dB}} = 20 \log_{10}\left(\frac{\text{RMS}_{\text{speech}}}{\text{RMS}_{\text{noise\_floor}} + \epsilon}\right)$$
   - **Audio Clipping Events:** Count of audio analysis frames exceeding $0.98$ absolute peak amplitude.
   - **High Noise Windows:** Percentage of session windows where noise floor exceeds $0.20$ normalized RMS.

---

## 3. Longitudinal Analytics Engine

The longitudinal analytics engine (`observox.analytics.longitudinal`) enables multi-session evaluations across weeks, terms, and cohorts.

### 3.1 Cross-Session Comparison with Compatibility Guardrails
Sessions can only be meaningfully compared if they share pedagogical structures. When comparing sessions with divergent types (e.g. `lecture` vs. `quiet_study_or_exam`), the comparator explicitly injects an incompatibility warning:

```text
Caution: Incompatible session types: Comparing 'lecture' to 'quiet_study_or_exam'. Acoustic and movement baseline expectations differ fundamentally.
```

### 3.2 Weekly & Monthly ISO Aggregations
Sessions are partitioned by ISO calendar weeks (`YYYY-Www`) and months (`YYYY-MM`), computing:
- Total sessions conducted and total cumulative duration (hours).
- Mean multimodal activity score ($\mu_{\text{act}}$).
- Mean presence percentage across enrolled cohorts.
- Recommendation volume and frequency.

### 3.3 Instructor Baseline Profiling
Generates empirical baseline distributions across an instructor's previous sessions:
- Metric Means ($\mu$) and Standard Deviations ($\sigma$).
- Interquartile Range (IQR) for non-parametric outlier detection.
- Helps identify when a session deviates significantly from that instructor's normal teaching style, rather than comparing against arbitrary institution-wide quotas.

### 3.4 Recording Quality & Sensor Drift Tracking
Tracks physical environmental conditions over time:
- Mean background noise levels across calendar weeks.
- Clipping incident rates across hardware configurations.
- Alerts administrators when classroom microphones or cameras suffer hardware degradation.

---

## 4. Plotly Interactive Visualizations Catalog

The visualization suite (`observox.analytics.visualizations`) uses Plotly to deliver publication-quality, evidence-grounded interactive figures:

| Chart Function | Purpose | Chart Type | Key Visual Encodings |
|---|---|---|---|
| `create_multimodal_timeline_chart` | Real-time / post-session timeline | 3-Tier Multi-Axis Line | Visual Presence (Blue, dashed), Audio Activity (Green, dotted), Multimodal Score (Red, solid) with 0-100 normalized axis |
| `create_activity_distribution_chart` | Session activity profile | Histogram with Mean Line | 10-point score bins, vertical dashed line at empirical mean, hover counts |
| `create_attendance_timeline_gantt` | Anonymous participant attendance | Horizontal Gantt Bar | Participant/Track rows, green horizontal intervals indicating first/last detected presence |
| `create_modality_agreement_scatter` | Visual vs. audio cross-plot | Scatter Plot | X = Visual Presence, Y = Audio Activity, Marker Color = Activity Score, Hover = Window timestamp |
| `create_longitudinal_comparison_chart` | Multi-session trend comparison | Grouped Bar Chart | Sessions on X-axis, Mean Activity Score (Blue) vs. Average Presence % (Green) |

---

## 5. Reporting & Export Service

The reporting system (`observox.analytics.reporting` and `observox.services.export_service`) delivers comprehensive export capabilities:

### 5.1 Print-Ready Responsive HTML / PDF Report
- Self-contained HTML with embedded CSS `@media print` rules.
- Automatic page breaks avoiding clipped cards or split tables.
- Styled executive KPI summary cards (duration, attendance %, activity score, visual coverage %, SNR).
- Formatted tables for attendance roster records and chronological recommendation logs.
- Prominent epistemic notice on every page header.
- Fully compatible with browser "Save as PDF" at 300 DPI layout.

### 5.2 Structured Machine-Readable JSON Export
Includes complete metadata, session details, aggregated metrics, participant attendance records, full multimodal timeline intervals, and generated recommendations.

### 5.3 Multi-Section Comprehensive CSV Report
A single standardized CSV containing:
1. `=== OBSERVOX COMPLETE CLASSROOM OBSERVATION REPORT ===` metadata section.
2. `=== ATTENDANCE RECORDS ===` section with track ID, roster name, student ID, status, and presence %.
3. `=== MULTIMODAL ACTIVITY TIMELINE ===` section with timestamped windows, visual, acoustic, and movement scores.

