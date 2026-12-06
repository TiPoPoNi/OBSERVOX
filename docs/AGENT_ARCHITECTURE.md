# ADAPTIVE CLASSROOM INTELLIGENCE AGENT ARCHITECTURE (PHASE 6)

## 1. Executive Summary & Pedagogical Philosophy

The OBSERVOX Adaptive Classroom Intelligence Agent provides real-time, evidence-grounded decision support for educators. Moving beyond static thresholds, the agent integrates session context, historical patterns, and instructor feedback into an explainable, non-judgmental advisory system.

```mermaid
flowchart TD
    subgraph Observational Inputs
        W["Synchronized Window (5.0s)"] --> E["Feature Extraction & Metrics"]
        E --> C["Context Manager"]
    end

    subgraph Context & Preference Management
        C --> T["Session Profile (Lecture / Seminar / Exam)"]
        C --> F["Feedback Ledger (Dismissals / Cooldowns)"]
        T --> R["Adaptive Rule Engine"]
        F --> R
    end

    subgraph Recommendation Pipeline
        R --> G["Evidence Grounding & Verification"]
        G --> P["Prioritization & Cooldown Filter"]
        P --> L["Optional LLM Explainer (Offline Fallback)"]
        L --> Rec["Evidence-Grounded Recommendation"]
    end

    subgraph Instructor Feedback Loop
        Rec --> UI["Instructor Interface"]
        UI -->|Accept / Dismiss / Rate| FB["Adaptive Feedback Manager"]
        FB --> F
    end
```

### Critical Epistemic & Pedagogical Boundary
> [!IMPORTANT]
> **Recommendations are non-judgmental, observational suggestions grounded strictly in physical sensor metrics.**
> 
> The agent:
> - **DO NOT** judge an instructor's pedagogical competence or grading style.
> - **DO NOT** claim to measure student comprehension, attention, or interest.
> - **DO NOT** make autonomous consequential decisions (e.g. altering classroom recordings or assigning penalties).
> - **DO NOT** claim improved educational outcomes without formal, peer-reviewed empirical studies.

---

## 2. Context Management Architecture

The `RecommendationContextManager` maintains state across the session timeline to eliminate alert fatigue and ensure recommendations are contextually sensible:

### 2.1 Session Types & Contextual Suppression
Classroom dynamics vary fundamentally by educational activity:
- `lecture`: High visual attendance, continuous instructor speech, low student movement.
- `interactive_seminar`: High turn-taking vocal participation, elevated movement.
- `lab_workshop`: Frequent physical locomotion, localized peer acoustic bursts.
- `quiet_study_or_exam`: High visual attendance, near-complete acoustic silence.

**Contextual Suppression Guarantee:**
During `quiet_study_or_exam`, rules warning about low acoustic participation or silence (`prolonged_silence`, `sustained_low_activity`) are **automatically suppressed**, because silence is normal, expected, and pedagogically intended.

### 2.2 Anti-Fatigue Dynamic Cooldown Ledger
- Base cooldown period: 30.0 seconds per rule.
- Repeated triggers of the same rule are throttled.
- Adapted multipliers scale cooldown dynamically based on instructor feedback.

---

## 3. Evidence-Grounded Recommendation Rules

Every recommendation is grounded in quantified supporting evidence and verifiable metrics:

| Rule ID | Condition Name | Priority | Trigger Logic | Suggested Action |
| :--- | :--- | :---: | :--- | :--- |
| `sustained_low_activity` | Sustained Low Classroom Activity | Medium / Urgent | Multimodal score $< 30.0$ for 3+ consecutive windows ($\ge 15.0$s) | Formative question or think-pair-share prompt |
| `increasing_noise` | Elevated Classroom Ambient Noise | Warning | Audio activity $\ge 80.0\%$ | Soft chime or verbal refocusing transition |
| `reduced_visual_presence`| Reduced Visual Participant Presence | Warning | Visual coverage drops below 50.0% | Verify camera angle and room capture cone |
| `high_interaction` | High Multimodal Interaction Interval | Info | Audio $\ge 60\%$ and Movement $\ge 40\%$ | Harness momentum for peer problem solving |
| `missing_modality` | Partial Modality Sensor Observation | Warning | Confidence $\le 0.60$ due to missing stream | Verify physical hardware connections |
| `prolonged_silence` | Prolonged Classroom Silence | Info | Audio $< 5\%$ for 4+ windows while visually present | Pause for student open Q&A if lecturing |
| `poor_camera_visibility` | Suboptimal Camera Visibility / Framing | Warning | Visual confidence drops $< 0.50$ | Adjust room lighting or refocus lens |
| `sudden_activity_shift` | Sudden Classroom Activity Shift | Info | Score shift $|\Delta| \ge 40.0$ points | Confirm student activity instructions |

---

## 4. Recommendation Schema & Explainability Contract

Every recommendation conforms to the typed `Recommendation` schema:

```json
{
  "id": "rec-session_01-sustained_low_activity-15000",
  "session_id": "session_01",
  "timestamp": 15.0,
  "condition": "Sustained Low Classroom Activity",
  "explanation": "Observed multimodal activity has remained below 30.0 for 3 consecutive intervals (15.0s), averaging 22.3.",
  "reasoning": "Observed multimodal activity has remained below 30.0 for 3 consecutive intervals (15.0s), averaging 22.3.",
  "suggestion": "Consider introducing a brief formative question, a quick think-pair-share prompt, or an interactive comprehension check to re-engage the room.",
  "suggested_action": "Introduce an interactive formative check or think-pair-share prompt.",
  "confidence": "High",
  "rule_source": "sustained_low_activity",
  "priority": "Medium",
  "supporting_metrics": {
    "consecutive_windows": 3,
    "avg_activity": 22.3,
    "threshold": 30.0,
    "duration_seconds": 15.0
  },
  "supporting_evidence": [
    "Observed activity score averaged 22.3/100 over 3 intervals (15.0s)",
    "Activity remained below the 30.0 threshold consistently",
    "Visual presence averaged 0.85",
    "Acoustic activity averaged 0.12"
  ],
  "expiration_timestamp": 135.0,
  "ttl_seconds": 120.0,
  "feedback_status": "pending",
  "epistemic_disclaimer": "Evidence-grounded observational suggestion only. Does not judge pedagogical quality or evaluate internal student cognition."
}
```

---

## 5. Adaptive Feedback Loop

Educators interact with recommendations through non-destructive feedback mechanisms:
- `accept`: Acknowledges the recommendation was helpful and implemented.
- `dismiss`: Hides the suggestion. Increments the rule's dismissal counter.
- `mark_useful`: Gives a positive utility rating (4–5 stars).
- `mark_irrelevant`: Flags rule as unhelpful for this instructor's classroom context.

### Safe Preference Adaptation
- **Cooldown Scaling:** Each dismissal increases the rule's cooldown multiplier by $1.5\times$ (up to $3.0\times$ max) to prevent alert fatigue.
- **Session Suppression:** If an instructor dismisses a rule 3 consecutive times, the rule is **temporarily suppressed** for the remainder of that session.
- **Strict Model Safety:** Feedback updates instructor preference profiles **ONLY**. Feedback is **NEVER** used to automatically retrain computer vision or acoustic feature extractors, preventing concept drift and unverified data corruption.

---

## 6. Evaluation Framework

The agent's operational quality is evaluated via `RecommendationAgentEvaluator`:
- **Acceptance Rate:** $\frac{\text{Accepted Suggestions}}{\text{Total Feedback Events}}$
- **Dismissal Rate:** $\frac{\text{Dismissed Suggestions}}{\text{Total Feedback Events}}$
- **Instructor-Rated Usefulness:** $\frac{\text{Ratings} \ge 4}{\text{Total Rated Suggestions}}$
- **Repetition Rate:** Frequency of rule triggers per 10 minutes of classroom time.
- **False Alert Frequency:** Dismissed recommendations per session.

---

## 7. Optional Privacy-Preserving LLM Explainer

When enabled, `LLMRecommendationExplainer` translates structured numerical evidence into conversational advice:
1. **Zero Raw Media:** Never transmits video frames, facial landmarks, audio waveforms, student names, or identifying metadata. Only sanitized aggregate metrics and condition names are sent.
2. **Deterministic Offline Fallback:** If disabled, unconfigured, or offline, generates explanations from rule templates with zero latency.
3. **Strict Timeout & Cost Controls:** 3.0-second timeout budget, 120-token ceiling, and SHA-256 caching for identical conditions.
4. **Advisory Role Only:** The explainer acts purely as a phrasing assistant; all recommendation generation and prioritization remain fully deterministic.

