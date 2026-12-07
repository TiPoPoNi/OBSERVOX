/* OBSERVOX v2.0.0 — GitHub Pages Interactive Classroom Intelligence Sandbox */
(function () {
  "use strict";

  const STORAGE_KEY = "observox_pages_state_v2";
  const THEME_KEY = "observox_pages_theme_v2";

  // Seeded deterministic PRNG (Mulberry32) so simulations are reproducible
  function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
      let t = (a += 0x6d2b79f5);
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function escapeHtml(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fuseWindow(visPct, audPct, movPct, sensorState) {
    let vConf = sensorState === "no_camera" ? 0.0 : sensorState === "noisy" ? 0.72 : 0.94;
    let aConf = sensorState === "no_mic" ? 0.0 : sensorState === "noisy" ? 0.42 : 0.92;
    const hasVis = sensorState !== "no_camera";
    const hasAud = sensorState !== "no_mic";

    const v = hasVis ? visPct : 0;
    const a = hasAud ? audPct : 0;
    const m = hasVis ? movPct : 0;

    let effWv = hasVis ? 0.4 * Math.max(0.35, vConf) : 0;
    let effWa = hasAud ? 0.4 * Math.max(0.35, aConf) : 0;
    let effWm = hasVis ? 0.2 * Math.max(0.35, vConf) : 0;
    const sumW = effWv + effWa + effWm || 1;
    effWv /= sumW;
    effWa /= sumW;
    effWm /= sumW;

    const activity = Math.max(0, Math.min(100, v * effWv + a * effWa + m * effWm));
    let confidence = 0.5;
    if (hasVis && hasAud) {
      confidence = sensorState === "noisy" ? 0.54 : 0.92;
    } else if (hasVis || hasAud) {
      confidence = 0.56;
    }

    return {
      visual: Number(v.toFixed(1)),
      audio: Number(a.toFixed(1)),
      motion: Number(m.toFixed(1)),
      activity_score: Number(activity.toFixed(1)),
      confidence: Number(confidence.toFixed(2)),
      c_vis: Number((v * effWv).toFixed(1)),
      c_aud: Number((a * effWa).toFixed(1)),
      c_mov: Number((m * effWm).toFixed(1)),
    };
  }

  function evaluateRecommendations(windows, mode, sensorState) {
    const recs = [];
    const avgAct = windows.reduce((s, w) => s + w.activity_score, 0) / Math.max(1, windows.length);
    const avgAud = windows.reduce((s, w) => s + w.audio, 0) / Math.max(1, windows.length);
    const avgVis = windows.reduce((s, w) => s + w.visual, 0) / Math.max(1, windows.length);

    if (sensorState === "no_camera") {
      recs.push({
        priority: "Warning",
        title: "Missing Visual Stream",
        rule: "rule_missing_visual_modality",
        explanation: "Confidence-aware fusion shifted 100% weight to acoustic channel because visual input was absent.",
        suggestion: "Verify local camera angle or lighting if visual presence counts are required.",
      });
    }
    if (sensorState === "no_mic" || sensorState === "noisy") {
      recs.push({
        priority: sensorState === "no_mic" ? "Warning" : "Medium",
        title: sensorState === "no_mic" ? "Missing Acoustic Channel" : "Elevated Acoustic Noise (Low SNR)",
        rule: sensorState === "no_mic" ? "rule_missing_audio_modality" : "rule_noisy_classroom",
        explanation: sensorState === "no_mic"
          ? "Audio input absent; fusion confidence capped at 0.56."
          : "Background SNR degraded (~5 dB); acoustic weight down-weighted.",
        suggestion: "Check classroom microphone placement or dampen HVAC noise near mic.",
      });
    }
    if (avgAct < 35) {
      recs.push({
        priority: "Medium",
        title: "Sustained Low Observed Activity",
        rule: "rule_sustained_low_activity",
        explanation: `Mean activity proxy was ${avgAct.toFixed(1)}/100 under ${mode.replace(/_/g, " ")}. Note: quietness often reflects attentive listening or reading.`,
        suggestion: "Consider inserting a quick poll, Q&A pause, or peer discussion checkpoint.",
      });
    } else if (avgAud >= 60 && avgVis >= 65) {
      recs.push({
        priority: "Info",
        title: "Active Discussion / Turn-Taking Pattern",
        rule: "rule_interactive_burst",
        explanation: `Balanced acoustic (${avgAud.toFixed(1)}%) and visual (${avgVis.toFixed(1)}%) signals across observed windows.`,
        suggestion: "High observable responsiveness — maintain current pacing and summarize key takeaways.",
      });
    } else {
      recs.push({
        priority: "Info",
        title: "Steady Observational Baseline",
        rule: "rule_steady_observation",
        explanation: `Mean activity proxy ${avgAct.toFixed(1)}/100 with stable modality coverage.`,
        suggestion: "No immediate pacing disruption detected; continue planned lesson segment.",
      });
    }
    return recs;
  }

  function buildSyntheticSession(idx, opts) {
    const o = opts || {};
    const seed = 4200 + idx * 97 + Math.round((o.visualBase || 72) * 3);
    const rand = mulberry32(seed);
    const title = o.title || `[DEMO] Multimodal Classroom Dynamics #${idx}`;
    const mode = o.mode || "lecture";
    const sensorState = o.sensorState || "optimal";
    const visualBase = o.visualBase != null ? o.visualBase : 74;
    const audioBase = o.audioBase != null ? o.audioBase : 42 + (idx % 3) * 14;

    const windows = [];
    for (let i = 0; i < 20; i++) {
      const wave = Math.sin((i / 20) * Math.PI * 2) * 14;
      const vPct = Math.max(5, Math.min(98, visualBase + wave * 0.5 + (rand() - 0.5) * 10));
      const aPct = Math.max(4, Math.min(96, audioBase + wave + (rand() - 0.5) * 16));
      const mPct = Math.max(5, Math.min(85, 24 + Math.abs(wave) * 1.1 + (rand() - 0.5) * 12));
      const fused = fuseWindow(vPct, aPct, mPct, sensorState);
      windows.push({ t: i * 5, ...fused });
    }

    const rosterNames = [
      ["DEMO-001", "Synthetic Student A (Alice)", 95, "Present"],
      ["DEMO-002", "Synthetic Student B (Bob)", 90, "Present"],
      ["DEMO-003", "Synthetic Student C (Charlie)", 80, "Present"],
      ["DEMO-004", "Synthetic Student D (Diana)", 58, "Insufficient Presence"],
      ["DEMO-005", "Synthetic Student E (Evan)", 48, "Insufficient Presence"],
    ];

    const attendance = rosterNames.map((r, pos) => ({
      track_id: pos + 1,
      student_id: r[0],
      roster_name: r[1],
      presence_pct: r[2],
      duration_sec: Math.round((r[2] / 100) * 100),
      status: pos === 0 ? "Confirmed Present" : r[3],
      confirmed: pos === 0,
      confirmed_by: pos === 0 ? "Prof. Sharma (Demo)" : null,
      notes: `Synthetic track #P_${pos + 1}`,
    }));

    const corrections = [
      {
        ts: "2026-12-07T05:10:00Z",
        track_id: 1,
        roster_name: "Synthetic Student A (Alice)",
        prev: "Present",
        next: "Confirmed Present",
        reason: "Verified seated in front section during attendance roll call",
        actor: "Prof. Sharma (Demo)",
      },
    ];

    return {
      id: `demo-session-web-${idx}-${seed % 1000}`,
      title,
      mode,
      sensorState,
      created_at: new Date(Date.now() - idx * 86400000).toISOString(),
      windows,
      recommendations: evaluateRecommendations(windows, mode, sensorState),
      attendance,
      corrections,
    };
  }

  function loadInitialState() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && Array.isArray(parsed.sessions) && parsed.sessions.length > 0) {
          return parsed;
        }
      }
    } catch (_e) {
      /* ignore corrupted localStorage */
    }
    const s1 = buildSyntheticSession(3, { title: "[DEMO] Systems Engineering Lecture #3", mode: "lecture", visualBase: 76, audioBase: 48 });
    const s2 = buildSyntheticSession(2, { title: "[DEMO] Active Algorithms Seminar #2", mode: "interactive_seminar", visualBase: 82, audioBase: 66 });
    const s3 = buildSyntheticSession(1, { title: "[DEMO] Quiet Lab Checkout #1", mode: "lab_workshop", visualBase: 64, audioBase: 26 });
    return { sessions: [s1, s2, s3], selectedId: s1.id };
  }

  let state = loadInitialState();
  let liveSim = { active: false, paused: false, timer: null, windows: [], step: 0, opts: null };

  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (_e) {
      /* ignore quota error */
    }
  }

  function getSelectedSession() {
    return state.sessions.find((s) => s.id === state.selectedId) || state.sessions[0] || null;
  }

  // Fallback verified benchmark metrics copied directly from benchmark_master_results.json & benchmark_performance_report.json
  let benchmarks = {
    clf: {
      logistic_regression: { accuracy: 0.965, macro_precision: 0.9689, macro_recall: 0.9582, macro_f1: 0.9626, inference_latency_us: 872.8, peak_memory_mb: 0.24 },
      random_forest: { accuracy: 0.965, macro_precision: 0.9732, macro_recall: 0.9571, macro_f1: 0.9642, inference_latency_us: 39213.9, peak_memory_mb: 0.4 },
      gradient_boosting: { accuracy: 0.96, macro_precision: 0.961, macro_recall: 0.9499, macro_f1: 0.9544, inference_latency_us: 50120.6, peak_memory_mb: 1.62 },
    },
    anom: {
      baseline_3sigma: { accuracy: 0.935, precision: 0.6977, recall: 1.0, f1: 0.8219, latency_us_per_window: 0.6 },
      improved_isolation_forest: { accuracy: 0.905, precision: 0.6122, recall: 1.0, f1: 0.7595, latency_us_per_window: 222.57 },
    },
    vad: [
      { label: "Clean Lecture Speech (15+ dB SNR)", precision: 0.9545, recall: 1.0, f1: 0.9767, rtf: 0.04 },
      { label: "Moderate Ambient Noise (10 dB SNR)", precision: 0.9544, recall: 1.0, f1: 0.9767, rtf: 0.0391 },
      { label: "Challenging HVAC Noise (5 dB SNR)", precision: 0.9597, recall: 1.0, f1: 0.9794, rtf: 0.0381 },
      { label: "Pure Classroom Quiet / Silence", precision: 1.0, recall: 1.0, f1: 1.0, rtf: 0.0423 },
      { label: "Interactive Turn-Taking Discussion", precision: 0.9254, recall: 1.0, f1: 0.9612, rtf: 0.0422 },
    ],
    detector: { standard_ms: 11.42, standard_fps: 87.5, clahe_ms: 16.45, clahe_fps: 60.8 },
    perf: [
      { label: "15 Minutes (180 win)", wall: 20.27, speedup: 44.4, fps: 444.0, ram: 12.51 },
      { label: "30 Minutes (360 win)", wall: 37.57, speedup: 47.9, fps: 479.1, ram: 23.45 },
      { label: "60 Minutes (720 win)", wall: 92.17, speedup: 39.1, fps: 390.6, ram: 45.28 },
    ],
  };

  async function tryLoadBenchmarkJson() {
    try {
      const [mRes, pRes] = await Promise.all([
        fetch("./data/benchmark_master_results.json"),
        fetch("./data/benchmark_performance_report.json"),
      ]);
      if (mRes.ok) {
        const mj = await mRes.json();
        const c = mj.components || {};
        if (c.activity_classification) benchmarks.clf = c.activity_classification;
        if (c.anomaly_detection) benchmarks.anom = c.anomaly_detection;
        if (c.vision_and_tracking && c.vision_and_tracking.detector_benchmarks) {
          const d = c.vision_and_tracking.detector_benchmarks;
          benchmarks.detector = { standard_ms: d.standard_latency_ms, standard_fps: d.standard_fps, clahe_ms: d.clahe_latency_ms, clahe_fps: d.clahe_fps };
        }
        if (c.voice_activity_and_audio_features) {
          const vObj = c.voice_activity_and_audio_features;
          const rows = [];
          ["clean_speech", "moderate_noise_snr10", "high_noise_snr5", "pure_silence", "interactive_discussion"].forEach((k) => {
            if (vObj[k]) {
              rows.push({
                label: vObj[k].label,
                precision: vObj[k].metrics.precision,
                recall: vObj[k].metrics.recall,
                f1: vObj[k].metrics.f1,
                rtf: vObj[k].rtf,
              });
            }
          });
          if (rows.length) benchmarks.vad = rows;
        }
      }
      if (pRes.ok) {
        const pj = await pRes.json();
        const s = pj.sessions || {};
        const pRows = [];
        [["15m", "15 Minutes (180 win)"], ["30m", "30 Minutes (360 win)"], ["60m", "60 Minutes (720 win)"]].forEach(([k, lbl]) => {
          if (s[k]) {
            pRows.push({
              label: lbl,
              wall: s[k].total_wall_clock_seconds,
              speedup: s[k].speedup_vs_realtime,
              fps: s[k].effective_fps,
              ram: s[k].peak_ram_mb,
            });
          }
        });
        if (pRows.length) benchmarks.perf = pRows;
      }
      renderBenchmarks();
    } catch (_e) {
      /* file:// preview cleanly uses loaded fallback constants */
    }
  }

  // Lightweight SVG Line Chart Builder
  function buildLineSvg(seriesList, xLabels, yTitle) {
    const W = 680;
    const H = 250;
    const padL = 44;
    const padR = 16;
    const padT = 22;
    const padB = 34;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    let grid = "";
    [0, 25, 50, 75, 100].forEach((val) => {
      const y = padT + plotH - (val / 100) * plotH;
      grid += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="var(--border-subtle)" stroke-dasharray="3 3"/>`;
      grid += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10" fill="var(--text-muted)">${val}</text>`;
    });

    let paths = "";
    seriesList.forEach((ser) => {
      const n = ser.values.length;
      if (!n) return;
      const pts = ser.values.map((v, i) => {
        const x = n === 1 ? padL + plotW / 2 : padL + (i / (n - 1)) * plotW;
        const y = padT + plotH - (Math.max(0, Math.min(100, v)) / 100) * plotH;
        return [x.toFixed(1), y.toFixed(1)];
      });
      const d = pts.map((p, i) => `${i === 0 ? "M" : "L"}${p[0]},${p[1]}`).join(" ");
      paths += `<path d="${d}" fill="none" stroke="${ser.color}" stroke-width="2.4" stroke-linejoin="round"/>`;
      pts.forEach((p) => {
        paths += `<circle cx="${p[0]}" cy="${p[1]}" r="3" fill="${ser.color}"/>`;
      });
    });

    const legend = seriesList
      .map(
        (ser, idx) =>
          `<g transform="translate(${padL + idx * 165}, 13)"><rect width="10" height="10" rx="2" fill="${ser.color}"/><text x="14" y="9" font-size="11" fill="var(--text-secondary)">${escapeHtml(ser.name)}</text></g>`
      )
      .join("");

    const xMarks = [0, Math.floor((xLabels.length - 1) / 2), xLabels.length - 1]
      .filter((v, i, arr) => v >= 0 && arr.indexOf(v) === i)
      .map((idx) => {
        const x = xLabels.length <= 1 ? padL + plotW / 2 : padL + (idx / (xLabels.length - 1)) * plotW;
        return `<text x="${x}" y="${H - 10}" text-anchor="middle" font-size="10" fill="var(--text-muted)">${xLabels[idx]}s</text>`;
      })
      .join("");

    return `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${escapeHtml(yTitle)}">
      <rect x="${padL}" y="${padT + plotH * 0.7}" width="${plotW}" height="${plotH * 0.3}" fill="var(--bg-muted)" opacity="0.45"/>
      <rect x="${padL}" y="${padT + plotH * 0.3}" width="${plotW}" height="${plotH * 0.4}" fill="var(--success-bg)" opacity="0.5"/>
      ${grid}${paths}${legend}${xMarks}
    </svg>`;
  }

  function buildStackedBarsSvg(windows) {
    const W = 680;
    const H = 250;
    const padL = 44;
    const padR = 16;
    const padT = 22;
    const padB = 34;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const n = windows.length || 1;
    const barW = Math.max(8, plotW / n - 4);

    let bars = "";
    windows.forEach((w, i) => {
      const x = padL + i * (plotW / n) + 2;
      const hV = (w.c_vis / 100) * plotH;
      const hA = (w.c_aud / 100) * plotH;
      const hM = (w.c_mov / 100) * plotH;
      const yV = padT + plotH - hV;
      const yA = yV - hA;
      const yM = yA - hM;
      bars += `<rect x="${x.toFixed(1)}" y="${yV.toFixed(1)}" width="${barW.toFixed(1)}" height="${hV.toFixed(1)}" fill="#2563eb"/>`;
      bars += `<rect x="${x.toFixed(1)}" y="${yA.toFixed(1)}" width="${barW.toFixed(1)}" height="${hA.toFixed(1)}" fill="#059669"/>`;
      bars += `<rect x="${x.toFixed(1)}" y="${yM.toFixed(1)}" width="${barW.toFixed(1)}" height="${hM.toFixed(1)}" fill="#d97706"/>`;
    });

    return `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Constituent Contributions">
      <line x1="${padL}" y1="${padT + plotH}" x2="${W - padR}" y2="${padT + plotH}" stroke="var(--border-strong)"/>
      ${bars}
      <g transform="translate(${padL}, 13)">
        <rect width="10" height="10" rx="2" fill="#2563eb"/><text x="14" y="9" font-size="11" fill="var(--text-secondary)">Vision Pts</text>
        <rect x="95" width="10" height="10" rx="2" fill="#059669"/><text x="109" y="9" font-size="11" fill="var(--text-secondary)">Audio Pts</text>
        <rect x="185" width="10" height="10" rx="2" fill="#d97706"/><text x="199" y="9" font-size="11" fill="var(--text-secondary)">Motion Pts</text>
      </g>
    </svg>`;
  }

  function renderSessionSelectors() {
    const optsHtml = state.sessions
      .map((s) => `<option value="${escapeHtml(s.id)}" ${s.id === state.selectedId ? "selected" : ""}>${escapeHtml(s.title)}</option>`)
      .join("");
    document.getElementById("analyticsSessionSel").innerHTML = optsHtml;
    document.getElementById("attendanceSessionSel").innerHTML = optsHtml;
  }

  function renderOverview() {
    const sess = getSelectedSession();
    const totalSessions = state.sessions.length;
    const totalConfirmed = state.sessions.reduce((acc, s) => acc + s.attendance.filter((r) => r.confirmed).length, 0);
    const totalTracks = state.sessions.reduce((acc, s) => acc + s.attendance.length, 0);
    const activeWins = liveSim.active ? liveSim.windows : (sess ? sess.windows : []);
    const avgAct = activeWins.length ? activeWins.reduce((a, w) => a + w.activity_score, 0) / activeWins.length : 0;
    const avgConf = activeWins.length ? activeWins.reduce((a, w) => a + w.confidence, 0) / activeWins.length : 0;

    document.getElementById("overviewKpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">Demo Sessions</div><div class="kpi-value">${totalSessions}</div><div class="kpi-delta">Stored in browser localStorage</div></div>
      <div class="kpi-card"><div class="kpi-label">Confirmed Attendance</div><div class="kpi-value">${totalConfirmed} / ${totalTracks}</div><div class="kpi-delta">Human-in-the-loop reviewed</div></div>
      <div class="kpi-card"><div class="kpi-label">Active Activity Proxy</div><div class="kpi-value">${avgAct.toFixed(1)} / 100</div><div class="kpi-delta">Observable physical baseline</div></div>
      <div class="kpi-card"><div class="kpi-label">Mean Fusion Confidence</div><div class="kpi-value">${Math.round(avgConf * 100)}%</div><div class="kpi-delta">${liveSim.active ? "Live simulation running" : "Selected session windows"}</div></div>
    `;

    document.getElementById("overviewChart").innerHTML = buildLineSvg(
      [{ name: "Fused Activity Proxy (0-100)", values: activeWins.map((w) => w.activity_score), color: "#2563eb" }],
      activeWins.map((w) => w.t),
      "Classroom Activity Proxy Timeline"
    );

    const recs = liveSim.active
      ? evaluateRecommendations(activeWins, document.getElementById("simMode").value, document.getElementById("simSensorState").value)
      : (sess ? sess.recommendations : []);

    document.getElementById("overviewRecs").innerHTML = recs
      .map(
        (r) => `<div style="border-left:4px solid var(--primary);background:var(--bg-muted);padding:0.7rem 0.85rem;border-radius:6px;margin-bottom:0.6rem;">
          <div style="display:flex;justify-content:space-between;gap:8px;margin-bottom:0.25rem;">
            <strong>${escapeHtml(r.title)}</strong>
            <span class="pill info">${escapeHtml(r.priority)}</span>
          </div>
          <div style="font-size:0.82rem;color:var(--text-secondary);margin-bottom:0.25rem;">${escapeHtml(r.explanation)}</div>
          <div style="font-size:0.82rem;font-weight:600;">💡 ${escapeHtml(r.suggestion)}</div>
        </div>`
      )
      .join("");

    document.getElementById("sessionsTableWrap").innerHTML = `
      <table>
        <thead><tr><th>Origin</th><th>Title</th><th>Mode</th><th>Windows</th><th>Mean Activity</th><th>Action</th></tr></thead>
        <tbody>
          ${state.sessions
            .map((s) => {
              const mAct = s.windows.reduce((a, w) => a + w.activity_score, 0) / Math.max(1, s.windows.length);
              return `<tr>
                <td><span class="pill warning">SYNTHETIC</span></td>
                <td><strong>${escapeHtml(s.title)}</strong></td>
                <td>${escapeHtml(s.mode.replace(/_/g, " "))}</td>
                <td>${s.windows.length}</td>
                <td>${mAct.toFixed(1)} / 100</td>
                <td><button class="btn" data-select-sess="${escapeHtml(s.id)}">Inspect</button></td>
              </tr>`;
            })
            .join("")}
        </tbody>
      </table>`;

    document.querySelectorAll("[data-select-sess]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedId = btn.getAttribute("data-select-sess");
        saveState();
        renderAll();
      });
    });
  }

  function renderAnalytics() {
    const sess = getSelectedSession();
    if (!sess) return;
    const w = sess.windows;
    const mAct = w.reduce((a, x) => a + x.activity_score, 0) / Math.max(1, w.length);
    const mVis = w.reduce((a, x) => a + x.visual, 0) / Math.max(1, w.length);
    const mAud = w.reduce((a, x) => a + x.audio, 0) / Math.max(1, w.length);
    const mConf = w.reduce((a, x) => a + x.confidence, 0) / Math.max(1, w.length);

    document.getElementById("analyticsKpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">Mean Activity Proxy</div><div class="kpi-value">${mAct.toFixed(1)} / 100</div></div>
      <div class="kpi-card"><div class="kpi-label">Visual Coverage Mean</div><div class="kpi-value">${mVis.toFixed(1)}%</div></div>
      <div class="kpi-card"><div class="kpi-label">Acoustic Activity Mean</div><div class="kpi-value">${mAud.toFixed(1)}%</div></div>
      <div class="kpi-card"><div class="kpi-label">Signal Confidence</div><div class="kpi-value">${Math.round(mConf * 100)}%</div></div>
    `;

    document.getElementById("modalityChart").innerHTML = buildLineSvg(
      [
        { name: "Visual Coverage %", values: w.map((x) => x.visual), color: "#2563eb" },
        { name: "Acoustic Activity %", values: w.map((x) => x.audio), color: "#059669" },
        { name: "Motion Level %", values: w.map((x) => x.motion), color: "#d97706" },
      ],
      w.map((x) => x.t),
      "Synchronized Modality Signals"
    );

    document.getElementById("contributionChart").innerHTML = buildStackedBarsSvg(w);
  }

  function renderAttendance() {
    const sess = getSelectedSession();
    if (!sess) return;
    const search = document.getElementById("attSearch").value.trim().toLowerCase();
    const filter = document.getElementById("attFilter").value;

    const rows = sess.attendance.filter((r) => {
      if (filter === "confirmed" && !r.confirmed) return false;
      if (filter === "pending" && r.confirmed) return false;
      if (search && !`${r.roster_name} ${r.student_id} #p_${r.track_id}`.toLowerCase().includes(search)) return false;
      return true;
    });

    const confCnt = sess.attendance.filter((r) => r.confirmed).length;
    const presentCnt = sess.attendance.filter((r) => r.status.toLowerCase().includes("present")).length;

    document.getElementById("attendanceKpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">Observed Tracks</div><div class="kpi-value">${sess.attendance.length}</div></div>
      <div class="kpi-card"><div class="kpi-label">Present Estimate</div><div class="kpi-value">${presentCnt}</div></div>
      <div class="kpi-card"><div class="kpi-label">Teacher Confirmed</div><div class="kpi-value">${confCnt}</div></div>
      <div class="kpi-card"><div class="kpi-label">Audit Corrections</div><div class="kpi-value">${sess.corrections.length}</div></div>
    `;

    document.getElementById("attendanceTableWrap").innerHTML = `
      <table>
        <thead><tr><th>Track</th><th>Demo Roster Name</th><th>ID</th><th>Presence</th><th>Status</th><th>Review</th><th>Action</th></tr></thead>
        <tbody>
          ${rows
            .map(
              (r) => `<tr>
                <td><code>#P_${r.track_id}</code></td>
                <td>${escapeHtml(r.roster_name)}</td>
                <td>${escapeHtml(r.student_id)}</td>
                <td>${r.presence_pct}% (${r.duration_sec}s)</td>
                <td><span class="pill ${r.status.includes("Present") ? "success" : "warning"}">${escapeHtml(r.status)}</span></td>
                <td>${r.confirmed ? `Verified (${escapeHtml(r.confirmed_by || "Instructor")})` : "Estimate Pending"}</td>
                <td>
                  <button class="btn" data-confirm-track="${r.track_id}">${r.confirmed ? "Excused Override" : "Confirm Present"}</button>
                </td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>`;

    document.querySelectorAll("[data-confirm-track]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tid = Number(btn.getAttribute("data-confirm-track"));
        const target = sess.attendance.find((r) => r.track_id === tid);
        if (!target) return;
        const prev = target.status;
        const nextStatus = target.confirmed ? "Excused" : "Confirmed Present";
        target.status = nextStatus;
        target.confirmed = true;
        target.confirmed_by = "Browser Reviewer";
        sess.corrections.unshift({
          ts: new Date().toISOString().slice(0, 19) + "Z",
          track_id: tid,
          roster_name: target.roster_name,
          prev,
          next: nextStatus,
          reason: nextStatus === "Confirmed Present" ? "Manual browser demonstration confirmation" : "Manual excused override",
          actor: "Browser Reviewer",
        });
        saveState();
        renderAll();
      });
    });

    document.getElementById("correctionsTableWrap").innerHTML = `
      <table>
        <thead><tr><th>Timestamp</th><th>Track</th><th>Student</th><th>Previous</th><th>New</th><th>Reason</th></tr></thead>
        <tbody>
          ${sess.corrections
            .map(
              (c) => `<tr>
                <td><code>${escapeHtml(c.ts)}</code></td>
                <td>#P_${c.track_id}</td>
                <td>${escapeHtml(c.roster_name)}</td>
                <td>${escapeHtml(c.prev)}</td>
                <td><strong>${escapeHtml(c.next)}</strong></td>
                <td>${escapeHtml(c.reason)}</td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>`;
  }

  function renderBenchmarks() {
    const rf = benchmarks.clf.random_forest;
    const lr = benchmarks.clf.logistic_regression;
    const s3 = benchmarks.anom.baseline_3sigma;
    const p60 = benchmarks.perf[benchmarks.perf.length - 1] || { speedup: 39.1, ram: 45.28 };

    document.getElementById("benchmarkKpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">Classifier Top Accuracy</div><div class="kpi-value">${(rf.accuracy * 100).toFixed(1)}%</div><div class="kpi-delta">LogReg &amp; RandomForest (200 held-out)</div></div>
      <div class="kpi-card"><div class="kpi-label">LogReg Single-Win Latency</div><div class="kpi-value">${(lr.inference_latency_us / 1000).toFixed(2)} ms</div><div class="kpi-delta">~45x faster than RandomForest</div></div>
      <div class="kpi-card"><div class="kpi-label">Anomaly F1 (3-Sigma)</div><div class="kpi-value">${s3.f1.toFixed(4)}</div><div class="kpi-delta">Beat IsolationForest (${benchmarks.anom.improved_isolation_forest.f1.toFixed(4)})</div></div>
      <div class="kpi-card"><div class="kpi-label">60-Min Scaling</div><div class="kpi-value">${p60.speedup}x RT</div><div class="kpi-delta">${p60.ram} MB Peak RAM</div></div>
    `;

    document.getElementById("clfBenchTable").innerHTML = `
      <table>
        <thead><tr><th>Architecture</th><th>Accuracy</th><th>Macro Precision</th><th>Macro F1</th><th>Latency</th><th>Peak RAM</th></tr></thead>
        <tbody>
          ${Object.entries(benchmarks.clf)
            .map(
              ([k, m]) => `<tr>
                <td><strong>${escapeHtml(k.replace(/_/g, " "))}</strong></td>
                <td>${(m.accuracy * 100).toFixed(2)}%</td>
                <td>${(m.macro_precision * 100).toFixed(2)}%</td>
                <td>${m.macro_f1.toFixed(4)}</td>
                <td>${m.inference_latency_us.toFixed(1)} &mu;s</td>
                <td>${m.peak_memory_mb.toFixed(2)} MB</td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>`;

    document.getElementById("anomBenchTable").innerHTML = `
      <table>
        <thead><tr><th>Detector</th><th>Accuracy</th><th>Precision</th><th>Recall</th><th>F1</th><th>Latency</th></tr></thead>
        <tbody>
          ${Object.entries(benchmarks.anom)
            .map(
              ([k, m]) => `<tr>
                <td><strong>${escapeHtml(k.replace(/_/g, " "))}</strong></td>
                <td>${(m.accuracy * 100).toFixed(1)}%</td>
                <td>${(m.precision * 100).toFixed(2)}%</td>
                <td>${(m.recall * 100).toFixed(1)}%</td>
                <td>${m.f1.toFixed(4)}</td>
                <td>${m.latency_us_per_window.toFixed(2)} &mu;s</td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>`;

    document.getElementById("vadBenchTable").innerHTML = `
      <table>
        <thead><tr><th>Acoustic Regime / Detector</th><th>Precision</th><th>Recall</th><th>F1</th><th>Speed / RTF</th></tr></thead>
        <tbody>
          <tr><td>MediaPipe BlazeFace (Std)</td><td>—</td><td>—</td><td>—</td><td>${benchmarks.detector.standard_ms} ms (${benchmarks.detector.standard_fps} FPS)</td></tr>
          <tr><td>MediaPipe + CLAHE</td><td>—</td><td>—</td><td>—</td><td>${benchmarks.detector.clahe_ms} ms (${benchmarks.detector.clahe_fps} FPS)</td></tr>
          ${benchmarks.vad
            .map(
              (v) => `<tr>
                <td>${escapeHtml(v.label)}</td>
                <td>${(v.precision * 100).toFixed(2)}%</td>
                <td>${(v.recall * 100).toFixed(1)}%</td>
                <td>${v.f1.toFixed(4)}</td>
                <td>${v.rtf.toFixed(4)}x RTF</td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>`;

    document.getElementById("perfBenchTable").innerHTML = `
      <table>
        <thead><tr><th>Simulated Session</th><th>Wall Time</th><th>Speedup vs Real-Time</th><th>Effective FPS</th><th>Peak Traced RAM</th></tr></thead>
        <tbody>
          ${benchmarks.perf
            .map(
              (p) => `<tr>
                <td><strong>${escapeHtml(p.label)}</strong></td>
                <td>${p.wall}s</td>
                <td>${p.speedup}x</td>
                <td>${p.fps} FPS</td>
                <td>${p.ram} MB</td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>`;
  }

  function renderGallery() {
    const items = [
      ["./assets/screenshots/01-dashboard-overview.png", "Overview Dashboard (Historical Local v2.0.0)"],
      ["./assets/screenshots/02-live-session-studio.png", "Session Studio Controls (Historical Local v2.0.0)"],
      ["./assets/screenshots/03-attendance-manager.png", "Attendance Manager & Audit Trail (Historical Local v2.0.0)"],
      ["./assets/screenshots/04-multimodal-analytics.png", "Multimodal Signal Analytics (Historical Local v2.0.0)"],
      ["./assets/demo/analytics-dark-theme.png", "Night Studio Dark Theme (Historical Local v2.0.0)"],
      ["./assets/screenshots/08-research-mlops.png", "Research & MLOps Governance (Historical Local v2.0.0)"],
    ];
    document.getElementById("galleryGrid").innerHTML = items
      .map(
        ([src, cap]) => `<div class="gallery-item">
          <img src="${src}" alt="${escapeHtml(cap)}" loading="lazy" data-modal-src="${src}" data-modal-cap="${escapeHtml(cap)}" />
          <div class="gallery-cap"><strong>${escapeHtml(cap)}</strong></div>
        </div>`
      )
      .join("");

    document.querySelectorAll("[data-modal-src]").forEach((img) => {
      img.addEventListener("click", () => {
        document.getElementById("modalImg").src = img.getAttribute("data-modal-src");
        document.getElementById("modalCaption").textContent = img.getAttribute("data-modal-cap");
        document.getElementById("imgModal").classList.add("open");
      });
    });
  }

  function downloadBlob(filename, content, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  function switchTab(tabId) {
    document.querySelectorAll(".tab-panel").forEach((el) => el.classList.remove("active"));
    document.querySelectorAll(".nav-btn").forEach((el) => el.classList.remove("active"));
    const panel = document.getElementById(`tab-${tabId}`);
    const navBtn = document.querySelector(`.nav-btn[data-tab="${tabId}"]`);
    if (panel) panel.classList.add("active");
    if (navBtn) navBtn.classList.add("active");
    document.getElementById("sidebar").classList.remove("open");
    try {
      window.location.hash = tabId;
    } catch (_e) {
      /* ignore */
    }
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme === "dark" ? "dark" : "light");
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch (_e) {
      /* ignore */
    }
  }

  function renderAll() {
    renderSessionSelectors();
    renderOverview();
    renderAnalytics();
    renderAttendance();
    renderBenchmarks();
  }

  // Simulation controls
  function startLiveSim() {
    if (liveSim.active && !liveSim.paused) return;
    if (!liveSim.active) {
      liveSim.active = true;
      liveSim.paused = false;
      liveSim.step = 0;
      liveSim.windows = [];
      liveSim.opts = {
        title: document.getElementById("simTitle").value.trim() || "[DEMO] Browser Simulation",
        mode: document.getElementById("simMode").value,
        sensorState: document.getElementById("simSensorState").value,
        visualBase: Number(document.getElementById("simVisual").value),
        audioBase: Number(document.getElementById("simAudio").value),
      };
    } else {
      liveSim.paused = false;
    }

    document.getElementById("simStartBtn").disabled = true;
    document.getElementById("simPauseBtn").disabled = false;
    document.getElementById("simStopBtn").disabled = false;
    document.getElementById("simStatePill").textContent = "RECORDING (SIM)";
    document.getElementById("simStatusText").textContent = "Streaming synthetic 5s observation windows...";

    const rand = mulberry32(Date.now() & 0xffff);
    clearInterval(liveSim.timer);
    liveSim.timer = setInterval(() => {
      if (!liveSim.active || liveSim.paused) return;
      const i = liveSim.step;
      const wave = Math.sin(i * 0.6) * 12;
      const v = Math.max(4, Math.min(98, liveSim.opts.visualBase + wave * 0.5 + (rand() - 0.5) * 10));
      const a = Math.max(4, Math.min(96, liveSim.opts.audioBase + wave + (rand() - 0.5) * 14));
      const m = Math.max(5, Math.min(80, 22 + Math.abs(wave) + (rand() - 0.5) * 8));
      const fused = fuseWindow(v, a, m, liveSim.opts.sensorState);
      liveSim.windows.push({ t: i * 5, ...fused });
      liveSim.step += 1;
      document.getElementById("simStatusText").textContent = `Window ${liveSim.step}/20 captured (${liveSim.step * 5}s synthetic)`;
      renderOverview();
      if (liveSim.step >= 20) finalizeLiveSim();
    }, 350);
  }

  function pauseLiveSim() {
    liveSim.paused = true;
    document.getElementById("simStartBtn").disabled = false;
    document.getElementById("simStartBtn").textContent = "▶ Resume";
    document.getElementById("simPauseBtn").disabled = true;
    document.getElementById("simStatePill").textContent = "PAUSED";
    document.getElementById("simStatusText").textContent = `Paused at window ${liveSim.step}/20.`;
  }

  function finalizeLiveSim() {
    clearInterval(liveSim.timer);
    if (!liveSim.active) return;
    const wins = liveSim.windows.length ? liveSim.windows : buildSyntheticSession(state.sessions.length + 1, liveSim.opts).windows;
    const newSess = buildSyntheticSession(state.sessions.length + 1, liveSim.opts);
    newSess.windows = wins;
    newSess.recommendations = evaluateRecommendations(wins, liveSim.opts.mode, liveSim.opts.sensorState);
    state.sessions.unshift(newSess);
    state.selectedId = newSess.id;
    liveSim = { active: false, paused: false, timer: null, windows: [], step: 0, opts: null };

    document.getElementById("simStartBtn").disabled = false;
    document.getElementById("simStartBtn").textContent = "▶ Start Live Simulation";
    document.getElementById("simPauseBtn").disabled = true;
    document.getElementById("simStopBtn").disabled = true;
    document.getElementById("simStatePill").textContent = "SYNTHETIC DEMO";
    document.getElementById("simStatusText").textContent = `Saved session "${newSess.title}" (${wins.length} windows).`;

    saveState();
    renderAll();
  }

  // Event bindings
  document.getElementById("navList").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-tab]");
    if (btn) switchTab(btn.getAttribute("data-tab"));
  });

  document.getElementById("mobileMenuBtn").addEventListener("click", () => {
    document.getElementById("sidebar").classList.toggle("open");
  });

  const toggleThemeHandler = () => {
    const cur = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
    applyTheme(cur === "dark" ? "light" : "dark");
  };
  document.getElementById("themeToggleBtn").addEventListener("click", toggleThemeHandler);
  document.getElementById("mobileThemeBtn").addEventListener("click", toggleThemeHandler);

  document.getElementById("sidebarGenBtn").addEventListener("click", () => {
    const nextIdx = state.sessions.length + 1;
    const s = buildSyntheticSession(nextIdx, {
      title: `[DEMO] Classroom Dynamics #${nextIdx}`,
      mode: nextIdx % 2 === 0 ? "interactive_seminar" : "lecture",
    });
    state.sessions.unshift(s);
    state.selectedId = s.id;
    saveState();
    renderAll();
  });

  document.getElementById("resetDemoBtn").addEventListener("click", () => {
    localStorage.removeItem(STORAGE_KEY);
    state = loadInitialState();
    renderAll();
  });

  document.getElementById("simVisual").addEventListener("input", (e) => {
    document.getElementById("simVisualVal").textContent = `${e.target.value}%`;
  });
  document.getElementById("simAudio").addEventListener("input", (e) => {
    document.getElementById("simAudioVal").textContent = `${e.target.value}%`;
  });
  document.getElementById("simStartBtn").addEventListener("click", startLiveSim);
  document.getElementById("simPauseBtn").addEventListener("click", pauseLiveSim);
  document.getElementById("simStopBtn").addEventListener("click", finalizeLiveSim);

  document.getElementById("analyticsSessionSel").addEventListener("change", (e) => {
    state.selectedId = e.target.value;
    saveState();
    renderAll();
  });
  document.getElementById("attendanceSessionSel").addEventListener("change", (e) => {
    state.selectedId = e.target.value;
    saveState();
    renderAll();
  });

  document.getElementById("attSearch").addEventListener("input", renderAttendance);
  document.getElementById("attFilter").addEventListener("change", renderAttendance);

  document.getElementById("exportSessionCsvBtn").addEventListener("click", () => {
    const s = getSelectedSession();
    if (!s) return;
    const header = "time_sec,visual_pct,audio_pct,motion_pct,activity_score,confidence\n";
    const rows = s.windows.map((w) => `${w.t},${w.visual},${w.audio},${w.motion},${w.activity_score},${w.confidence}`).join("\n");
    downloadBlob(`${s.id}_windows.csv`, header + rows, "text/csv;charset=utf-8");
  });

  document.getElementById("exportSessionJsonBtn").addEventListener("click", () => {
    const s = getSelectedSession();
    if (!s) return;
    downloadBlob(`${s.id}_report.json`, JSON.stringify(s, null, 2), "application/json");
  });

  document.getElementById("exportAttendanceCsvBtn").addEventListener("click", () => {
    const s = getSelectedSession();
    if (!s) return;
    const header = "track_id,student_id,roster_name,presence_pct,duration_sec,status,confirmed\n";
    const rows = s.attendance.map((r) => `${r.track_id},${r.student_id},"${r.roster_name}",${r.presence_pct},${r.duration_sec},"${r.status}",${r.confirmed}`).join("\n");
    downloadBlob(`${s.id}_attendance.csv`, header + rows, "text/csv;charset=utf-8");
  });

  document.getElementById("deleteSelectedSessionBtn").addEventListener("click", () => {
    if (state.sessions.length <= 1) return;
    state.sessions = state.sessions.filter((s) => s.id !== state.selectedId);
    state.selectedId = state.sessions[0].id;
    saveState();
    renderAll();
  });

  document.getElementById("closeModalBtn").addEventListener("click", () => {
    document.getElementById("imgModal").classList.remove("open");
  });
  document.getElementById("imgModal").addEventListener("click", (e) => {
    if (e.target.id === "imgModal") document.getElementById("imgModal").classList.remove("open");
  });

  // Boot
  const savedTheme = localStorage.getItem(THEME_KEY) || "light";
  applyTheme(savedTheme);
  const hashTab = window.location.hash ? window.location.hash.replace("#", "") : "overview";
  switchTab(hashTab || "overview");
  renderGallery();
  renderAll();
  tryLoadBenchmarkJson();
})();
