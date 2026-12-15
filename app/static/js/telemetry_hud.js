/* Discreet Presenter & CIO Drawer (Shift+P) — Strictly DOM textContent (zero innerHTML XSS). */

window.IDVAHud = (() => {
  function toggle() {
    document.getElementById("presenter-drawer")?.classList.toggle("open");
  }

  function render(state) {
    const clockEl = document.getElementById("pd-clock-meta");
    const modelsEl = document.getElementById("pd-models");
    const telEl = document.getElementById("pd-telemetry");
    const modeBtn = document.getElementById("pd-mode-btn");
    const strip = document.getElementById("replay-strip");
    const stripPill = document.getElementById("replay-status-pill");
    if (!state) return;

    if (modeBtn) {
      modeBtn.textContent = `Mode: ${state.mode}`;
      modeBtn.className = "btn btn-sm " + (state.mode === "LIVE" ? "btn-green" : "btn-primary");
    }
    if (strip) {
      strip.classList.toggle("visible", state.mode === "REPLAY");
    }
    if (stripPill && state.replay_manifest) {
      stripPill.textContent = state.replay_manifest.ready
        ? `Golden Captures Verified (${state.replay_manifest.captured_at_utc})`
        : "Awaiting Golden Capture";
    }
    if (clockEl) {
      clockEl.textContent =
        `Active Mode: ${state.mode}\nStory Clock: ${state.story_now}\n` +
        `Survey Binder: ${state.survey_binder?.status_headline || ""}`;
    }

    const m = state.models || {};
    if (modelsEl) {
      modelsEl.textContent = [
        `Clinical STT : ${m.stt || ""}`,
        `Agent Model  : ${m.enterprise_gemini || ""}`,
        `Decisions API: ${m.decisions || ""} (100% synthetic)`,
        `Live Voice   : ${m.live || ""} (zero stored transcripts)`,
        `Translate    : ${m.live_translate || ""} (pinned ES=${m.pinned_voices?.es || "Aoede"}, EN=${m.pinned_voices?.en || "Kore"})`,
      ].join("\n");
    }

    if (telEl) {
      const entries = state.telemetry || [];
      if (!entries.length) {
        telEl.textContent = "No API telemetry events logged yet.";
        return;
      }
      const frag = document.createDocumentFragment();
      entries.forEach((ev) => {
        const div = document.createElement("div");
        div.className = "pd-entry";
        div.textContent =
          `[${ev.mode || ""} · ${ev.status || ""}] ${ev.service || ""} (${ev.latency_ms ?? 0} ms)\n` +
          `${ev.model_or_api || ""} @ ${ev.endpoint_region || ""}\n` +
          `${ev.detail || ""}`;
        frag.appendChild(div);
      });
      telEl.replaceChildren(frag);
    }
  }

  function init() {
    document.getElementById("presenter-open-btn")?.addEventListener("click", toggle);
    document.getElementById("presenter-close-btn")?.addEventListener("click", toggle);
  }

  return { init, toggle, render };
})();
