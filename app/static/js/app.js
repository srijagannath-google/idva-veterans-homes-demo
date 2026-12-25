/* ==========================================================================
   IDVA ValorCare — Executive 7-Screen Clinical & Operations Portal
   Pure DOM builders • Live microphone voice dictation • Uncluttered presentation
   ========================================================================== */
(function () {
  "use strict";

  const state = {
    data: null,
    screen: "home",
    activeHomeId: "quincy",
    intakeView: "interview",
    intakeLanguage: "en",
    intakeLiveTranscript: "",
    intakeSessionActive: false,
    intakeSpeaking: false,
    intakeListening: false,
    intakeVoiceAudioEnabled: true,
    intakeSpokenPreview: "",
    intakeShowTranscript: false,
    intakeAutoPlaying: false,
    intakePacketOpen: false,
    intakeRulesOpen: false,
    intakeUploading: false,
    intakePendingUploadCategory: "",
    intakeReplaceMediaId: "",
    intakePacketPreviewHomeId: "",
    admissionsHomeFilter: "all",
    admissionsStageFilter: "all",
    selectedApplicationPacketId: null,
    trackerApplicantKey: "sullivan",
    censusHomeFilter: "all",
    censusTagFilter: "all",
    censusSearch: "",
    selectedResidentId: "miller",
    censusDetailModalResidentId: null,
    residentModalTab: "overview",
    handoffFilter: "all",
    handoffSearch: "",
    handoffMicActive: false,
    handoffTranscript: "",
    handoffSignError: "",
    handoffSignDraft: {
      assessment: "",
      recommendation: "",
      providerName: "",
      providerTime: "",
      conflictAck: false,
    },
    emarResidentId: "miller",
    wristbandVerified: false,
    roundingResidentId: "oconnor",
    roundingSubTab: "bedside",
    roundingMicActive: false,
    roundingTranscript: "",
    roundingVitalsDraft: null,
    roundingChipsDraft: null,
    execTab: "overview",
    execHomeFilter: "all",
    execRole: "DIRECTOR",
    execDrilldownHomeId: null,
    publicLookupCode: "",
    publicLookupLastName: "",
    publicLookupMessage: "",
    publicLookupTone: "neutral",
    scheduleTab: "shifts",
    scheduleHomeFilter: "all",
    scheduleCalendarView: "week",
    scheduleSelectedDay: "wed",
    scheduleSelectedHomeId: "quincy",
    scheduleSelectedShiftId: null,
    scheduleShiftPeriod: "all",
    scheduleOpenOnly: false,
    scheduleActivityCat: "all",
    profileSwitcherOpen: false,
    stateConfigOpen: false,
    stateConfigLoading: false,
    stateConfigUploading: false,
    stateConfigSearch: "",
    stateConfigRefreshWeb: true,
    stateConfigSelectedCode: "",
    stateConfigPreview: null,
    stateConfigForm: null,
    stateConfigDocRole: "policy",
    bqAgentInput: "",
    bqAgentLoading: false,
    bqAgentResult: null,
    bqAgentHistory: [],
    bqShowSql: false,
    handoffShowAllHomes: false,
    emarShowAllHomes: false,
    recEditId: null,
    recEditNote: "",
    scheduleVisitType: "all",
    scheduleBackfillShiftId: null,
    scheduleAddFormOpen: false,
    vcHasAttachment: false,
    vcMicActive: false,
    vcSessionActive: false,
    vcHistory: [],
    vaStatus: null,
    vaLoading: false,
    vaForm: {
      firstName: "Alfredo",
      lastName: "Armstrong",
      birthDate: "1993-06-08",
      streetAddressLine1: "17020 Tortoise St",
      city: "Round Rock",
      state: "TX",
      zipCode: "78664",
      country: "USA",
    },
    vaRefDataset: "service-branches",
    vaRefBypassCache: false,
    vaIntakeGuid: "",
    vaLastResponse: null,
    vaProfileResponse: null,
    vaClaimsResponse: null,
  };

  let toastTimer = null;
  let activeRecognition = null;
  let activeMicStopFn = null;
  let activeMicSilenceTimer = null;
  let activeMediaRecorder = null;
  let activeMediaStream = null;
  let activeAudioCtx = null;

  // -------------------------------------------------------------------------
  // Plain-English Display Helper (keeps internal statutes & form codes out of UI)
  // -------------------------------------------------------------------------
  function cleanDisplayText(raw) {
    if (raw === null || raw === undefined) return "";
    let s = String(raw);
    // Preserve raw filenames/URLs (e.g., download links ending in .pdf)
    if (/\.pdf(\s*\(v\d+\))?$/i.test(s.trim()) && !s.includes(" ")) return s;

    // Remove "No Login Required" / "Unauthenticated" phrasing
    s = s.replace(/\s*[—–\-•|]\s*No Login Required/gi, "");
    s = s.replace(/\(\s*No Login Required\s*\)/gi, "");
    s = s.replace(/\bNo Login Required\b/gi, "Open Access");
    s = s.replace(/\bNo Login\s*[•|]\s*/gi, "");
    s = s.replace(/\bPublic Access\s*\(No Login\)/gi, "Veteran & Family Portal");
    s = s.replace(/\bUnauthenticated\s+/gi, "");

    // Translate internal Illinois & Federal form numbers to plain English
    s = s.replace(/\bIL\s*497-0290\s*\(Form\s*26-1803\)\s*(&|and|\/)\s*IL\s*497-0462\s*\(Form\s*25-2100\)/gi, "Admission & Health Application");
    s = s.replace(/\bIL\s*497-0290\s*(&|and|\/)\s*(IL\s*)?497-0462/gi, "Admission & Health Application");
    s = s.replace(/\bIL\s*497-0290\s*\(Form\s*26-1803\)/gi, "Admission Application");
    s = s.replace(/\bIL\s*497-0462\s*\(Form\s*25-2100\)/gi, "Health Questionnaire");
    s = s.replace(/\bIL\s*497-0290\b/gi, "Admission Application");
    s = s.replace(/\bIL\s*497-0462\b/gi, "Health Questionnaire");
    s = s.replace(/\(\s*Form\s*26-1803\s*\)/gi, "");
    s = s.replace(/\(\s*Form\s*25-2100\s*\)/gi, "");
    s = s.replace(/\bForms?\s*26-1803\s*(&|and)\s*25-2100\b/gi, "Admission & Health Forms");
    s = s.replace(/\bForm\s*26-1803\b/gi, "Admission Application");
    s = s.replace(/\bForm\s*25-2100\b/gi, "Health Questionnaire");
    s = s.replace(/\bVA\s*(Form\s*)?10-10EZ\s*\/\s*10-10SH\b/gi, "VA Healthcare Forms");
    s = s.replace(/\bVA\s*(Form\s*)?10-10EZ\s*&\s*10-10SH\b/gi, "VA Healthcare Forms");
    s = s.replace(/\bVA\s*Form\s*10-10EZ\b/gi, "VA Healthcare Form");

    // Strip internal statutory & regulatory citations
    s = s.replace(/\(\s*(?:20|210|755)\s+ILCS[^)]*\)/gi, "");
    s = s.replace(/\(\s*(?:77|95)\s+Ill\.?\s*Adm(?:in)?\.?\s*Code[^)]*\)/gi, "");
    s = s.replace(/\(\s*95\s+IAC[^)]*\)/gi, "");
    s = s.replace(/\(\s*(?:38|42)\s+CFR[^)]*\)/gi, "");
    s = s.replace(/\(\s*P\.A\.\s*100-0632[^)]*\)/gi, "");
    s = s.replace(/\(\s*§\s*\d+(?:\.\d+)?[^)]*\)/gi, "");
    s = s.replace(/\(\s*Part\s*108[^)]*\)/gi, "");
    s = s.replace(/\bunder\s+(?:Illinois\s+)?(?:38|42)\s+CFR\s*§?\s*[\d\.a-z()]+/gi, "");
    s = s.replace(/\bunder\s+(?:Illinois\s+)?P\.A\.\s*100-0632\b/gi, "under state health guidelines");
    s = s.replace(/\bper\s+(?:20|210|755)\s+ILCS\s*[\d\/\.\-\(\)a-z]+/gi, "");
    s = s.replace(/(?:20|210|755)\s+ILCS\s*[\d\/\.\-\(\)a-z]+(?:\s*,\s*[\d\.a-z]+)?/gi, "");
    s = s.replace(/(?:77|95)\s+Ill\.?\s*Adm(?:in)?\.?\s*Code\s*(?:Part\s*\d+|§\s*[\d\.a-z()]+)?/gi, "");
    s = s.replace(/\b95\s+IAC\s+Part\s*108\b/gi, "");
    s = s.replace(/(?:38|42)\s+CFR\s*(?:Part\s*\d+|§\s*[\d\.a-z()]+)?/gi, "");
    s = s.replace(/\bP\.A\.\s*100-0632\b(?:\s+24[\-\s]?h(?:our)?\s+notice|\s+notice)?/gi, "24-Hour Health Notice");
    s = s.replace(/\bMDS\s*3\.0\s*Section\s*K\b/gi, "Clinical nutrition review");
    s = s.replace(/\bIITAA\s*2\.1\s*\/?\s*/gi, "");
    s = s.replace(/\bPart\s*108\b/gi, "Income-Based Fee");
    s = s.replace(/§\s*\d+(?:\.\d+)?(?:\([a-z0-9]+\))?/gi, "");
    s = s.replace(/\bOffice of the Adjutant\b/gi, "Admissions Office");
    s = s.replace(/\bstatutory\s+eligibility\b/gi, "eligibility");
    s = s.replace(/\bstatutory\b/gi, "eligibility");

    // Deduplicate adjacent repeated words/phrases created by replacements
    s = s.replace(/\b(24-Hour Health Notice)(?:\s+24[\-\s]?h(?:our)?\s+notice|\s+notice)+\b/gi, "$1");
    s = s.replace(/\b(Notice)\s+\1\b/gi, "$1");
    s = s.replace(/\b(eligibility)\s+\1\b/gi, "$1");
    s = s.replace(/\/\s*Clinical nutrition review\b/g, "— clinical nutrition review");

    // Clean up orphaned separators / spaces / empty parens
    s = s.replace(/\(\s*[;•,\-\/]*\s*\)/g, "");
    s = s.replace(/\s*[•|]\s*(?=[•|]|$)/g, "");
    s = s.replace(/^\s*[•|—–\-:]\s*/, "");
    s = s.replace(/\s{2,}/g, " ").trim();
    return s;
  }

  // -------------------------------------------------------------------------
  // Pure DOM Builders
  // -------------------------------------------------------------------------
  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    const skipClean = tag === "code" || tag === "pre" || tag === "option";
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === null || v === undefined || v === false) continue;
        if (k === "class") node.className = v;
        else if (k === "text") node.textContent = skipClean ? String(v) : cleanDisplayText(v);
        else if (k === "style" && typeof v === "string") node.setAttribute("style", v);
        else if (k.startsWith("on") && typeof v === "function") {
          node.addEventListener(k.slice(2).toLowerCase(), v);
        } else if (v === true) {
          node.setAttribute(k, "");
        } else {
          node.setAttribute(k, String(v));
        }
      }
    }
    if (children !== undefined && children !== null) {
      const list = Array.isArray(children) ? children : [children];
      for (const child of list) {
        if (child === null || child === undefined || child === false) continue;
        if (typeof child === "string" || typeof child === "number") {
          const txt = typeof child === "string" && !skipClean ? cleanDisplayText(child) : String(child);
          node.appendChild(document.createTextNode(txt));
        } else {
          node.appendChild(child);
        }
      }
    }
    return node;
  }

  function icon(name, extraClass) {
    return el("span", {
      class: "material-symbols-outlined" + (extraClass ? " " + extraClass : ""),
      "aria-hidden": "true",
      text: name,
    });
  }

  function activateOnKey(fn) {
    return function (e) {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        fn(e);
      }
    };
  }

  function pill(text, tone, iconName) {
    const kids = [];
    if (iconName) kids.push(icon(iconName));
    kids.push(el("span", { text: text }));
    return el("span", { class: "vc-pill " + (tone || "neutral") }, kids);
  }

  function waveform() {
    return el("span", { class: "vc-waveform", "aria-hidden": "true" }, [
      el("span", { class: "vc-wave-bar" }),
      el("span", { class: "vc-wave-bar" }),
      el("span", { class: "vc-wave-bar" }),
      el("span", { class: "vc-wave-bar" }),
      el("span", { class: "vc-wave-bar" }),
    ]);
  }

  function mountSvg(container, svgMarkup) {
    container.replaceChildren();
    if (!svgMarkup || typeof svgMarkup !== "string") return;
    try {
      const parser = new DOMParser();
      const doc = parser.parseFromString(svgMarkup, "image/svg+xml");
      const svgEl = doc.documentElement;
      if (svgEl && svgEl.nodeName.toLowerCase() === "svg") {
        container.appendChild(document.importNode(svgEl, true));
      }
    } catch (_err) {
      // Ignore malformed SVG
    }
  }

  function showToast(message) {
    const toast = document.getElementById("vc-toast");
    if (!toast) return;
    toast.textContent = cleanDisplayText(message);
    toast.hidden = false;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      toast.hidden = true;
    }, 2500);
  }

  // -------------------------------------------------------------------------
  // Real Audio Output (Server WAV TTS via <audio>) + Always-Open Hands-Free Mic
  // -------------------------------------------------------------------------
  const SILENT_WAV_DATA_URI =
    "data:audio/wav;base64,UklGRigAAABXQVZFZm10IBIAAAABAAEARKwAAIhYAQACABAAAABkYXRhAgAAAAEA";
  const vcAudioPlayer = new Audio();
  vcAudioPlayer.preload = "auto";

  let activeAudioBlobUrl = null;
  let activeSpeechResolve = null;
  let activeSpeechAbort = null;
  let intakeSilenceTimer = null;
  let intakeMicReconnectTimer = null;
  let intakeMicPausedForTurn = false;
  let voiceAudioUnlocked = false;

  function speechLangFor(code) {
    const map = { es: "es-US", pl: "pl-PL", tl: "fil-PH", zh: "zh-CN", en: "en-US" };
    return map[code] || "en-US";
  }

  function unlockVoicePlayback() {
    if (!voiceAudioUnlocked) {
      voiceAudioUnlocked = true;
      try {
        vcAudioPlayer.muted = true;
        vcAudioPlayer.src = SILENT_WAV_DATA_URI;
        const p = vcAudioPlayer.play();
        if (p && typeof p.then === "function") {
          p.then(function () {
            vcAudioPlayer.pause();
            vcAudioPlayer.muted = false;
          }).catch(function () {
            vcAudioPlayer.muted = false;
          });
        } else {
          vcAudioPlayer.muted = false;
        }
      } catch (_err) {
        vcAudioPlayer.muted = false;
      }
    }
    if ("speechSynthesis" in window) {
      try {
        window.speechSynthesis.getVoices();
        window.speechSynthesis.resume();
      } catch (_err) {
        // Ignore
      }
    }
  }

  function clearHandsFreeTimers() {
    if (intakeSilenceTimer) {
      clearTimeout(intakeSilenceTimer);
      intakeSilenceTimer = null;
    }
    if (intakeMicReconnectTimer) {
      clearTimeout(intakeMicReconnectTimer);
      intakeMicReconnectTimer = null;
    }
  }

  function stopSpeaking() {
    if (activeSpeechAbort) {
      try {
        activeSpeechAbort.abort();
      } catch (_err) {
        // Ignore abort errors
      }
      activeSpeechAbort = null;
    }
    try {
      vcAudioPlayer.onended = null;
      vcAudioPlayer.onerror = null;
      vcAudioPlayer.pause();
      vcAudioPlayer.currentTime = 0;
    } catch (_err) {
      // Ignore pause errors
    }
    if (activeAudioBlobUrl) {
      try {
        URL.revokeObjectURL(activeAudioBlobUrl);
      } catch (_err) {
        // Ignore
      }
      activeAudioBlobUrl = null;
    }
    if ("speechSynthesis" in window) {
      try {
        window.speechSynthesis.cancel();
      } catch (_err) {
        // Ignore
      }
    }
    if (activeSpeechResolve) {
      const done = activeSpeechResolve;
      activeSpeechResolve = null;
      done();
    }
  }

  function playBrowserSpeechBackup(text, langCode) {
    if (!("speechSynthesis" in window) || !text) return Promise.resolve();
    return new Promise(function (resolve) {
      let settled = false;
      const finish = function () {
        if (settled) return;
        settled = true;
        resolve();
      };
      try {
        const u = new SpeechSynthesisUtterance(text);
        u.lang = speechLangFor(langCode);
        u.rate = 1.05;
        u.onend = finish;
        u.onerror = finish;
        setTimeout(finish, Math.min(Math.max(text.length * 85, 4500), 22000));
        window.speechSynthesis.speak(u);
      } catch (_err) {
        finish();
      }
    });
  }

  async function speakUtteranceAsync(text, langCode, opts) {
    if (!state.intakeVoiceAudioEnabled || !text) return;
    if (opts && opts.requireDrawerOpen) {
      const dr = document.getElementById("valorcare-chat-drawer");
      if (!dr || dr.hidden) return;
    }
    stopSpeaking();
    const controller = new AbortController();
    activeSpeechAbort = controller;
    const fetchTimeout = setTimeout(function () {
      try { controller.abort(); } catch (_err) { /* ignore */ }
    }, 11000);
    try {
      const res = await fetch("/api/valorcare/voice/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: text, language: langCode || "en" }),
        signal: controller.signal,
      });
      clearTimeout(fetchTimeout);
      if (controller.signal.aborted) return;
      if (opts && opts.requireDrawerOpen) {
        const dr2 = document.getElementById("valorcare-chat-drawer");
        if (!dr2 || dr2.hidden) return;
      }
      if (!res.ok) {
        await playBrowserSpeechBackup(text, langCode);
        return;
      }
      const wavBlob = await res.blob();
      if (controller.signal.aborted) return;
      if (opts && opts.requireDrawerOpen) {
        const dr3 = document.getElementById("valorcare-chat-drawer");
        if (!dr3 || dr3.hidden) return;
      }
      const blobUrl = URL.createObjectURL(wavBlob);
      activeAudioBlobUrl = blobUrl;

      await new Promise(function (resolve) {
        let settled = false;
        const finish = function () {
          if (settled) return;
          settled = true;
          vcAudioPlayer.onended = null;
          vcAudioPlayer.onerror = null;
          if (activeAudioBlobUrl === blobUrl) {
            try {
              URL.revokeObjectURL(blobUrl);
            } catch (_err) {
              // Ignore
            }
            activeAudioBlobUrl = null;
          }
          if (activeSpeechResolve === finish) activeSpeechResolve = null;
          resolve();
        };
        activeSpeechResolve = finish;
        vcAudioPlayer.muted = false;
        vcAudioPlayer.volume = 1.0;
        vcAudioPlayer.preservesPitch = true;
        vcAudioPlayer.playbackRate = 1.0;
        vcAudioPlayer.onended = finish;
        vcAudioPlayer.onerror = finish;
        vcAudioPlayer.src = blobUrl;
        vcAudioPlayer.playbackRate = 1.0;
        const playPromise = vcAudioPlayer.play();
        if (playPromise && typeof playPromise.catch === "function") {
          playPromise.catch(function () {
            finish();
          });
        }
      });
    } catch (_err) {
      clearTimeout(fetchTimeout);
      if (!controller.signal.aborted) {
        await playBrowserSpeechBackup(text, langCode);
      }
    } finally {
      clearTimeout(fetchTimeout);
      if (activeSpeechAbort === controller) activeSpeechAbort = null;
    }
  }

  function speakUtterance(text, langCode, opts) {
    if (!text) return;
    unlockVoicePlayback();
    speakUtteranceAsync(text, langCode, opts);
  }

  function cleanupMediaRecorder() {
    if (activeMediaRecorder) {
      try {
        activeMediaRecorder.ondataavailable = null;
        activeMediaRecorder.onstop = null;
        if (activeMediaRecorder.state !== "inactive") activeMediaRecorder.stop();
      } catch (_err) {
        // Ignore recorder stop errors
      }
      activeMediaRecorder = null;
    }
    if (activeMediaStream) {
      try {
        activeMediaStream.getTracks().forEach(function (t) { t.stop(); });
      } catch (_err) {
        // Ignore track stop errors
      }
      activeMediaStream = null;
    }
    if (activeAudioCtx) {
      try { activeAudioCtx.close(); } catch (_err) { /* ignore */ }
      activeAudioCtx = null;
    }
  }

  function stopLiveMic() {
    clearHandsFreeTimers();
    if (activeMicSilenceTimer) {
      clearTimeout(activeMicSilenceTimer);
      activeMicSilenceTimer = null;
    }
    activeMicStopFn = null;
    if (activeRecognition) {
      try {
        activeRecognition.onresult = null;
        activeRecognition.onend = null;
        activeRecognition.onerror = null;
        activeRecognition.stop();
      } catch (_err) {
        // Ignore stop errors
      }
      activeRecognition = null;
    }
    cleanupMediaRecorder();
  }

  function finishLiveMic() {
    if (activeMicStopFn) {
      const fn = activeMicStopFn;
      activeMicStopFn = null;
      fn();
      return true;
    }
    stopLiveMic();
    return false;
  }

  function startAudioRecorderMic(langCode, onUpdate, onFinish, opts) {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === "undefined") {
      showToast("Microphone recording is unavailable in this browser — type your message instead.");
      if (onFinish) onFinish("", "unsupported");
      return false;
    }

    let finished = false;
    const chunks = [];
    let silenceWatcher = null;
    let maxTimer = null;

    function complete(text, err) {
      if (finished) return;
      finished = true;
      if (silenceWatcher) clearInterval(silenceWatcher);
      if (maxTimer) clearTimeout(maxTimer);
      activeMicStopFn = null;
      cleanupMediaRecorder();
      if (onFinish) onFinish((text || "").trim(), err || null);
    }

    navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
      if (finished) {
        stream.getTracks().forEach(function (t) { t.stop(); });
        return;
      }
      activeMediaStream = stream;
      const preferredMime =
        typeof MediaRecorder.isTypeSupported === "function" && MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
          ? "audio/webm;codecs=opus"
          : (typeof MediaRecorder.isTypeSupported === "function" && MediaRecorder.isTypeSupported("audio/webm")
              ? "audio/webm"
              : "");
      const recorder = preferredMime ? new MediaRecorder(stream, { mimeType: preferredMime }) : new MediaRecorder(stream);
      activeMediaRecorder = recorder;

      recorder.ondataavailable = function (ev) {
        if (ev.data && ev.data.size > 0) chunks.push(ev.data);
      };

      recorder.onstop = async function () {
        const recordedMime = recorder.mimeType || preferredMime || "audio/webm";
        const blob = new Blob(chunks, { type: recordedMime });
        cleanupMediaRecorder();
        if (blob.size < 128) {
          complete("", "no-speech");
          return;
        }
        try {
          if (onUpdate) onUpdate("Transcribing voice…");
          const fd = new FormData();
          fd.append("file", blob, "voice.webm");
          fd.append("language", langCode || "en");
          const res = await fetch("/api/valorcare/voice/transcribe", { method: "POST", body: fd });
          const data = await res.json();
          if (res.ok && data && typeof data.transcript === "string" && data.transcript.trim()) {
            const tx = data.transcript.trim();
            if (onUpdate) onUpdate(tx);
            complete(tx, null);
          } else {
            if (onUpdate) onUpdate("");
            complete("", "no-speech");
          }
        } catch (_err) {
          if (onUpdate) onUpdate("");
          complete("", "transcribe-error");
        }
      };

      const stopAndTranscribe = function () {
        if (finished) return;
        if (silenceWatcher) clearInterval(silenceWatcher);
        if (maxTimer) clearTimeout(maxTimer);
        activeMicStopFn = null;
        try {
          if (recorder.state !== "inactive") recorder.stop();
          else complete("", "no-speech");
        } catch (_err) {
          complete("", "recorder-error");
        }
      };
      activeMicStopFn = stopAndTranscribe;

      // Auto-stop after silence once voice energy has been heard (1800ms avoids cutting off last names)
      const autoSilenceMs = (opts && opts.autoStopSilenceMs) || 1800;
      try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (AudioCtx) {
          const ctx = new AudioCtx();
          activeAudioCtx = ctx;
          const src = ctx.createMediaStreamSource(stream);
          const analyser = ctx.createAnalyser();
          analyser.fftSize = 1024;
          src.connect(analyser);
          const dataArr = new Uint8Array(analyser.fftSize);
          let heardSpeech = false;
          let lastSpeechAt = Date.now();
          silenceWatcher = setInterval(function () {
            if (finished || recorder.state === "inactive") return;
            analyser.getByteTimeDomainData(dataArr);
            let peak = 0;
            for (let i = 0; i < dataArr.length; i += 1) {
              const v = Math.abs(dataArr[i] - 128);
              if (v > peak) peak = v;
            }
            if (peak > 10) {
              heardSpeech = true;
              lastSpeechAt = Date.now();
            } else if (heardSpeech && Date.now() - lastSpeechAt >= autoSilenceMs) {
              stopAndTranscribe();
            }
          }, 150);
        }
      } catch (_err) {
        // Fallback to manual stop or maxTimer
      }

      maxTimer = setTimeout(stopAndTranscribe, 6500);
      recorder.start(250);
    }).catch(function () {
      showToast("Microphone permission unavailable — allow mic access in your browser address bar.");
      complete("", "not-allowed");
    });
    return true;
  }

  function startLiveMic(langCode, onUpdate, onFinish, fallbackText, opts) {
    stopLiveMic();
    const enableBackup = !(opts && opts.enableAudioBackup === false);
    const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Rec) {
      if (enableBackup) {
        return startAudioRecorderMic(langCode, onUpdate, onFinish, opts);
      }
      showToast("Browser microphone not detected — type your answer or use Sample Voice.");
      if (fallbackText) {
        onUpdate(fallbackText);
        if (onFinish) onFinish(fallbackText, null);
      }
      return false;
    }

    const continuousMode = opts && opts.continuous === false ? false : true;
    const autoStopSilenceMs = opts && opts.autoStopSilenceMs ? Number(opts.autoStopSilenceMs) : 0;
    let finalTranscript = "";
    let lastInterim = "";
    let settled = false;

    function getCurrentText() {
      return (finalTranscript + " " + lastInterim).replace(/\s+/g, " ").trim();
    }

    function settle(text, errType) {
      if (settled) return;
      settled = true;
      if (activeMicSilenceTimer) {
        clearTimeout(activeMicSilenceTimer);
        activeMicSilenceTimer = null;
      }
      activeMicStopFn = null;
      if (activeRecognition) {
        try {
          activeRecognition.onresult = null;
          activeRecognition.onend = null;
          activeRecognition.onerror = null;
          activeRecognition.stop();
        } catch (_err) {
          // Ignore stop errors
        }
        activeRecognition = null;
      }
      if (onFinish) onFinish((text || "").trim(), errType || null);
    }

    try {
      const rec = new Rec();
      rec.lang = speechLangFor(langCode);
      rec.continuous = continuousMode;
      rec.interimResults = true;

      const gracefulStop = function () {
        if (settled) return;
        const alreadyHeard = getCurrentText();
        if (alreadyHeard) {
          settle(alreadyHeard, null);
          return;
        }
        // Let Chrome flush any pending recognition chunk for up to 450ms
        try { rec.stop(); } catch (_err) { /* ignore */ }
        setTimeout(function () {
          settle(getCurrentText(), null);
        }, 450);
      };
      activeMicStopFn = gracefulStop;

      rec.onresult = function (event) {
        let interim = "";
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const chunk = event.results[i][0].transcript;
          if (event.results[i].isFinal) finalTranscript += chunk + " ";
          else interim += chunk;
        }
        lastInterim = interim;
        const liveCombined = getCurrentText();
        if (onUpdate) onUpdate(liveCombined);
        if (autoStopSilenceMs > 0 && liveCombined) {
          if (activeMicSilenceTimer) clearTimeout(activeMicSilenceTimer);
          activeMicSilenceTimer = setTimeout(function () {
            gracefulStop();
          }, autoStopSilenceMs);
        }
      };

      rec.onerror = function (event) {
        const errType = event ? event.error : "error";
        if (errType === "not-allowed" || errType === "audio-capture") {
          showToast("Microphone permission unavailable — allow mic access in your browser address bar.");
          settle(getCurrentText(), errType);
          return;
        }
        if (errType === "no-speech" && opts && opts.keepOpen) {
          // Expected silence timeout in always-open mode; handled smoothly on onend
          return;
        }
        // If browser Web Speech service fails (e.g., network/proxy block), switch seamlessly to real audio recorder!
        if (
          enableBackup &&
          !getCurrentText() &&
          (errType === "network" || errType === "service-not-allowed" || errType === "language-not-supported")
        ) {
          settled = true;
          activeMicStopFn = null;
          activeRecognition = null;
          try {
            rec.onresult = null;
            rec.onend = null;
            rec.onerror = null;
            rec.stop();
          } catch (_err) { /* ignore */ }
          showToast("Switching to direct microphone recording — speak now and pause when done.");
          startAudioRecorderMic(langCode, onUpdate, onFinish, opts);
          return;
        }
        settle(getCurrentText(), errType);
      };

      rec.onend = function () {
        if (settled) return;
        settle(getCurrentText(), null);
      };

      activeRecognition = rec;
      rec.start();
      return true;
    } catch (_err) {
      activeRecognition = null;
      activeMicStopFn = null;
      if (enableBackup) {
        return startAudioRecorderMic(langCode, onUpdate, onFinish, opts);
      }
      showToast("Microphone unavailable — type your answer below or run Sample Voice.");
      return false;
    }
  }

  // -------------------------------------------------------------------------
  // API Helpers & State Sync
  // -------------------------------------------------------------------------
  async function apiGet(url) {
    const res = await fetch(url, { headers: { Accept: "application/json" } });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Request failed");
    return data;
  }

  async function apiPost(url, body) {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body || {}),
    });
    const data = await res.json();
    return { ok: res.ok, status: res.status, data: data };
  }

  function getHomeById(id) {
    if (!state.data) return null;
    return state.data.homes.find((h) => h.id === id) || state.data.homes[0];
  }

  function getResidentById(id) {
    if (!state.data) return null;
    return state.data.residents.find((r) => r.id === id) || state.data.residents[0];
  }

  function residentsWithMeds() {
    if (!state.data) return [];
    return state.data.residents.filter((r) => (r.medications || []).length > 0);
  }

  function roundingQueueResidents() {
    if (!state.data) return [];
    return state.data.residents
      .filter((r) => r.rounding && r.rounding.in_queue)
      .sort((a, b) => (a.rounding.priority || 9) - (b.rounding.priority || 9));
  }

  function resetRoundingDraftFor(res) {
    if (!res) return;
    state.roundingResidentId = res.id;
    state.roundingSubTab = "bedside";
    state.roundingVitalsDraft = {
      bp: res.vitals.bp,
      hr: res.vitals.hr,
      spo2: res.vitals.spo2,
      pain: res.vitals.pain,
    };
    state.roundingChipsDraft = (res.rounding.chips || []).map((c) => ({
      label: c.label,
      active: !!c.active,
    }));
    state.roundingTranscript = "";
    state.roundingMicActive = false;
  }

  function getAuthSession() {
    return (state.data && state.data.auth_session) || null;
  }

  function getActiveProfile() {
    const auth = getAuthSession();
    return (
      (auth && auth.active_profile) || {
        id: "nurse_alvarez",
        name: "Maria Alvarez, RN",
        short_name: "M. Alvarez, RN",
        initials: "MA",
        avatar_tone: "navy",
        role_group: "nurse",
        role_label: "Charge Nurse (RN)",
        rbac_role: "NURSE",
        home_id: "quincy",
        home_name: "Quincy Veterans' Home",
        home_short: "Quincy",
        unit_label: "Oak Ridge Wing & Skilled Rehab",
        shift_label: "Day Shift • 07:00–15:00",
        allowed_screens: ["home", "census", "handoff", "emar", "schedule", "intake"],
      }
    );
  }

  function applyProfileScope(prof) {
    if (!prof || !state.data) return;
    state.execRole = prof.rbac_role || "DIRECTOR";
    const assignedHome = prof.home_id && prof.home_id !== "all" ? prof.home_id : "quincy";
    state.activeHomeId = assignedHome;
    state.censusHomeFilter = prof.role_group === "nurse" && prof.home_id !== "all" ? prof.home_id : "all";
    state.scheduleSelectedHomeId = assignedHome;
    state.scheduleHomeFilter = prof.role_group === "nurse" && prof.home_id !== "all" ? prof.home_id : "all";
    state.handoffShowAllHomes = false;
    state.emarShowAllHomes = false;
    state.recEditId = null;
    state.recEditNote = "";
    state.censusDetailModalResidentId = null;

    const scopedRes =
      prof.role_group === "nurse" && prof.home_id !== "all"
        ? state.data.residents.filter((r) => r.home_id === prof.home_id)
        : state.data.residents;
    if (scopedRes.length > 0) {
      state.selectedResidentId = scopedRes[0].id;
      const medRes = scopedRes.find((r) => (r.medications || []).length > 0) || scopedRes[0];
      state.emarResidentId = medRes.id;
    }
    if (prof.role_group === "public") {
      state.scheduleTab = "visits";
      state.intakeView = "interview";
    } else if (prof.role_group === "family") {
      state.scheduleTab = "visits";
      state.intakeView = "interview";
    } else if (prof.role_group === "admin") {
      state.intakeView = "interview";
      state.scheduleTab = "visits";
    } else if (prof.role_group === "executive") {
      state.execTab = "overview";
      state.scheduleTab = "shifts";
      state.intakeView = "queue";
    } else {
      state.intakeView = "interview";
      state.scheduleTab = "shifts";
    }
  }

  async function switchLoginProfile(profileId) {
    stopLiveMic();
    stopSpeaking();
    const resp = await apiPost("/api/valorcare/auth/switch", { profile_id: profileId });
    if (!resp.ok || !resp.data.state) {
      showToast("Unable to switch profile.");
      return;
    }
    state.data = resp.data.state;
    state.profileSwitcherOpen = false;
    const prof = getActiveProfile();
    applyProfileScope(prof);
    state.screen = prof.default_screen || "home";
    showToast(resp.data.message || "Signed in as " + prof.name);
    updateRailAndTopbar();
    renderScreen();
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  async function checkInForShift() {
    const prof = getActiveProfile();
    const resp = await apiPost("/api/valorcare/shift/checkin", { profile_id: prof.id });
    if (!resp.ok || !resp.data.state) {
      showToast("Unable to complete shift check-in.");
      return;
    }
    state.data = resp.data.state;
    showToast(resp.data.message || "Checked in for shift — priorities ready.");
    updateRailAndTopbar();
    renderScreen();
  }

  async function decideRecommendation(recId, decision, humanNote, actionTarget) {
    const prof = getActiveProfile();
    const resp = await apiPost("/api/valorcare/shift/recommendation", {
      profile_id: prof.id,
      recommendation_id: recId,
      decision: decision,
      human_note: humanNote || "",
    });
    if (!resp.ok || !resp.data.state) {
      showToast((resp.data && resp.data.detail) || "Please enter a brief clinical/admin note before saving an override.");
      return;
    }
    state.data = resp.data.state;
    state.recEditId = null;
    state.recEditNote = "";
    showToast(resp.data.message || "Human decision recorded.");
    updateRailAndTopbar();
    if (actionTarget && actionTarget.screen) {
      navigateTo(actionTarget.screen, {
        residentId: actionTarget.resident_id,
        residentModalTab: actionTarget.resident_modal_tab,
        intakeView: actionTarget.intake_view,
        scheduleTab: actionTarget.schedule_tab,
        scheduleHomeFilter: actionTarget.schedule_home_filter,
        execTab: actionTarget.exec_tab,
      });
      return;
    }
    renderScreen();
  }

  async function refreshState(roleOverride) {
    const activeRole = roleOverride || state.execRole;
    state.data = await apiGet("/api/valorcare/state?role=" + encodeURIComponent(activeRole));
    state.intakeLanguage = state.data.intake_staging.language || state.intakeLanguage;
    applyProfileScope(getActiveProfile());
    if (!state.roundingVitalsDraft) {
      const firstQ = roundingQueueResidents()[0] || state.data.residents[0];
      resetRoundingDraftFor(firstQ);
    }
    updateRailAndTopbar();
    renderScreen();
  }

  function navigateTo(screenName, opts) {
    stopLiveMic();
    stopSpeaking();
    state.intakeSessionActive = false;
    state.intakeSpeaking = false;
    state.intakeListening = false;
    state.intakeAutoPlaying = false;
    state.handoffMicActive = false;
    state.roundingMicActive = false;
    const profForNav = getActiveProfile();
    const allowedForNav = profForNav.allowed_screens || ["home", "intake", "census", "handoff", "emar", "schedule", "executive"];
    const effectiveScreen = screenName === "rounding" ? "census" : screenName;
    if (!allowedForNav.includes(effectiveScreen)) {
      state.screen = profForNav.default_screen || "home";
      updateRailAndTopbar();
      renderScreen();
      return;
    }
    if (screenName === "rounding") {
      state.screen = "census";
      const targetId = (opts && opts.residentId) || state.roundingResidentId || "oconnor";
      const targetRes = getResidentById(targetId);
      if (targetRes) {
        state.selectedResidentId = targetRes.id;
        state.censusDetailModalResidentId = targetRes.id;
        state.residentModalTab = (opts && opts.residentModalTab) || "checkin";
        resetRoundingDraftFor(targetRes);
      }
      updateRailAndTopbar();
      renderScreen();
      window.scrollTo({ top: 0, behavior: "instant" });
      return;
    }
    state.screen = screenName;
    if (opts && opts.residentModalTab) {
      state.residentModalTab = opts.residentModalTab;
    }
    if (opts && opts.intakeView) {
      state.intakeView = opts.intakeView;
    }
    if (opts && opts.admissionsHomeFilter) {
      state.admissionsHomeFilter = opts.admissionsHomeFilter;
    }
    if (opts && opts.applicantKey) {
      state.trackerApplicantKey = opts.applicantKey;
    }
    if (opts && opts.scheduleTab) {
      state.scheduleTab = opts.scheduleTab;
      state.scheduleAddFormOpen = false;
      state.scheduleBackfillShiftId = null;
    }
    if (opts && opts.scheduleHomeFilter) {
      state.scheduleHomeFilter = opts.scheduleHomeFilter;
      if (opts.scheduleHomeFilter !== "all") state.scheduleSelectedHomeId = opts.scheduleHomeFilter;
    }
    if (opts && opts.execTab) {
      state.execTab = opts.execTab;
    }
    if (opts && opts.selectedApplicationPacketId) {
      state.selectedApplicationPacketId = opts.selectedApplicationPacketId;
    }
    if (opts && opts.residentId) {
      state.selectedResidentId = opts.residentId;
      if (screenName === "census") {
        const res = getResidentById(opts.residentId);
        if (res) {
          state.censusDetailModalResidentId = res.id;
          state.residentModalTab = (opts && opts.residentModalTab) || "overview";
          resetRoundingDraftFor(res);
        }
      }
      if (screenName === "emar") {
        const res = getResidentById(opts.residentId);
        if (res && (res.medications || []).length > 0) state.emarResidentId = res.id;
      }
      if (screenName === "rounding") {
        const res = getResidentById(opts.residentId);
        if (res) resetRoundingDraftFor(res);
      }
    } else if (screenName === "census") {
      state.censusDetailModalResidentId = null;
    }
    updateRailAndTopbar();
    renderScreen();
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  // -------------------------------------------------------------------------
  // Persistent Left Rail & Contextual Top Header
  // -------------------------------------------------------------------------
  function getStateConfig() {
    const sc = state.data && state.data.state_config;
    if (sc && sc.state_code) return sc;
    return {
      state_code: "IL",
      state_name: "Illinois",
      agency_name: "Illinois Department of Veterans' Affairs",
      agency_abbr: "IDVA",
      portal_title: "VA Unified Care Portal",
      homes_plural: "Illinois Veterans' Homes",
      official_url: "https://veterans.illinois.gov/services-benefits/homes.html",
      hq_phone: "(217) 782-6641",
      benefits_phone: "1-800-437-9824",
      visiting_hours: "8:00 AM – 8:00 PM daily",
      eligibility_summary: "",
      fee_summary: "",
      required_documents: [],
      policy_highlights: [],
      sources: [],
      homes: (state.data && state.data.homes) || [],
    };
  }

  function getStatePalette(code, themeOverride) {
    if (themeOverride && themeOverride.primary) {
      return {
        primary: themeOverride.primary,
        primary_dark: themeOverride.primary_dark || themeOverride.primary,
        accent: themeOverride.accent || "#0071e3",
        gold: themeOverride.gold || "#d4af37",
        surface_tint: themeOverride.surface_tint || "#eef3f9",
        hero_gradient:
          themeOverride.hero_gradient ||
          "linear-gradient(135deg, " + (themeOverride.primary_dark || themeOverride.primary) + " 0%, " + themeOverride.primary + " 58%, " + (themeOverride.accent || "#0071e3") + " 100%)",
      };
    }
    const palettes = {
      IL: { primary: "#005180", primary_dark: "#003E62", accent: "#C3371E", gold: "#d4af37", surface_tint: "#eef3f9" },
      TX: { primary: "#002868", primary_dark: "#001b47", accent: "#BF0A30", gold: "#d4af37", surface_tint: "#eef2f8" },
      CA: { primary: "#003262", primary_dark: "#002142", accent: "#B47B00", gold: "#FDB515", surface_tint: "#f4f6fa" },
      FL: { primary: "#003B6F", primary_dark: "#00264a", accent: "#D35400", gold: "#F39C12", surface_tint: "#f0f5fa" },
      OH: { primary: "#002B5C", primary_dark: "#001d3f", accent: "#BB0000", gold: "#D4AF37", surface_tint: "#f1f4f9" },
      MI: { primary: "#00274C", primary_dark: "#001a33", accent: "#006644", gold: "#FFCB05", surface_tint: "#eff5f3" },
      WI: { primary: "#1B365D", primary_dark: "#112440", accent: "#C5050C", gold: "#D4AF37", surface_tint: "#f2f5f9" },
      IN: { primary: "#002D62", primary_dark: "#001e42", accent: "#B57B00", gold: "#F2A900", surface_tint: "#f3f5fa" },
      PA: { primary: "#002D72", primary_dark: "#001e4d", accent: "#1E6B52", gold: "#FFB81C", surface_tint: "#f1f5f9" },
      NY: { primary: "#002D72", primary_dark: "#001c4a", accent: "#007398", gold: "#F2A900", surface_tint: "#eef5f9" },
      VA: { primary: "#002B5C", primary_dark: "#001b3a", accent: "#C8102E", gold: "#D4AF37", surface_tint: "#f2f4f8" },
    };
    const p = palettes[(code || "").toUpperCase()] || { primary: "#003e6b", primary_dark: "#002644", accent: "#0071e3", gold: "#d4af37", surface_tint: "#eef3f9" };
    p.hero_gradient = "linear-gradient(135deg, " + p.primary_dark + " 0%, " + p.primary + " 58%, " + p.accent + " 100%)";
    return p;
  }

  function applyStateTheme(sc) {
    const pal = getStatePalette(sc.state_code, sc.theme);
    const root = document.documentElement;
    root.style.setProperty("--soi-global-navy", pal.primary_dark);
    root.style.setProperty("--soi-civic-blue", pal.primary);
    root.style.setProperty("--soi-crimson", pal.accent);
    root.style.setProperty("--soi-crimson-dark", pal.primary_dark);
    root.style.setProperty("--vc-primary", pal.primary);
    root.style.setProperty("--vc-primary-container", pal.primary_dark);
    root.style.setProperty("--lg-accent", pal.primary);
    root.style.setProperty("--lg-accent-hover", pal.primary_dark);
    root.style.setProperty("--lg-accent-deep", pal.primary_dark);
    root.style.setProperty("--lg-crimson", pal.accent);
    root.style.setProperty("--vc-bg", pal.surface_tint);
    root.style.setProperty("--vc-state-hero-gradient", pal.hero_gradient);
  }

  function escapeSvgText(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function buildStateHeaderLogoDataUri(sc) {
    const pal = getStatePalette(sc.state_code, sc.theme);
    const code = escapeSvgText(sc.state_code || "US");
    const abbr = escapeSvgText(sc.agency_abbr || (sc.state_code + " VA"));
    const stName = escapeSvgText((sc.state_name || "State") + " Veterans' Affairs");
    const svg =
      '<svg xmlns="http://www.w3.org/2000/svg" width="218" height="44" viewBox="0 0 218 44">' +
      '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="' + pal.primary + '"/>' +
      '<stop offset="100%" stop-color="' + pal.accent + '"/>' +
      "</linearGradient></defs>" +
      '<rect x="1" y="2" width="40" height="40" rx="12" fill="url(#g)"/>' +
      '<path d="M21 9l2.4 5.1 5.6.7-4.1 3.9 1 5.5L21 21.6 16.1 24.2l1-5.5-4.1-3.9 5.6-.7z" fill="' + pal.gold + '" opacity="0.96"/>' +
      '<text x="21" y="36" text-anchor="middle" font-family="-apple-system,BlinkMacSystemFont,sans-serif" font-size="9.5" font-weight="800" fill="#ffffff" letter-spacing="0.8">' + code + "</text>" +
      '<text x="50" y="19" font-family="-apple-system,BlinkMacSystemFont,sans-serif" font-size="14" font-weight="800" fill="#0f172a" letter-spacing="-0.3">' + abbr + "</text>" +
      '<text x="50" y="34" font-family="-apple-system,BlinkMacSystemFont,sans-serif" font-size="10.5" font-weight="600" fill="#475569">' + stName.slice(0, 26) + "</text>" +
      "</svg>";
    return "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
  }

  function buildStateSealDataUri(sc) {
    const pal = getStatePalette(sc.state_code, sc.theme);
    const code = escapeSvgText(sc.state_code || "US");
    const svg =
      '<svg xmlns="http://www.w3.org/2000/svg" width="60" height="60" viewBox="0 0 60 60">' +
      '<defs><linearGradient id="sg" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0%" stop-color="' + pal.primary + '"/>' +
      '<stop offset="100%" stop-color="' + pal.accent + '"/>' +
      "</linearGradient></defs>" +
      '<circle cx="30" cy="30" r="28" fill="url(#sg)" stroke="' + pal.gold + '" stroke-width="2.5"/>' +
      '<circle cx="30" cy="30" r="23" fill="none" stroke="rgba(255,255,255,0.45)" stroke-width="1"/>' +
      '<path d="M30 13l3.1 6.6 7.3.9-5.3 5 1.3 7.2L30 29.2l-6.4 3.5 1.3-7.2-5.3-5 7.3-.9z" fill="' + pal.gold + '"/>' +
      '<text x="30" y="47" text-anchor="middle" font-family="-apple-system,BlinkMacSystemFont,sans-serif" font-size="11" font-weight="800" fill="#ffffff" letter-spacing="1">' + code + " VA</text>" +
      "</svg>";
    return "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
  }

  function syncStateChrome() {
    const sc = getStateConfig();
    const prof = getActiveProfile();
    const isSuperAdmin = prof && prof.role_group === "super_admin";
    const homesList = (state.data && state.data.homes) || [];

    // Reconfigure entire portal color scheme dynamically from active state theme
    applyStateTheme(sc);

    // State Config header pill is strictly visible ONLY to Super Admin
    const stateConfigBtn = document.getElementById("vc-state-config-btn");
    if (stateConfigBtn) stateConfigBtn.hidden = !isSuperAdmin;

    // Update synthetic sandbox banner to reflect active state
    const bannerTxt = document.getElementById("vc-synthetic-banner-text");
    if (bannerTxt) {
      bannerTxt.textContent =
        "PROTOTYPE SANDBOX · 100% SYNTHETIC ILLUSTRATIVE DATA · NOT AN OFFICIAL STATE OF " +
        String(sc.state_name || "ILLINOIS").toUpperCase() +
        " SYSTEM";
    }

    // Dynamically update header logo, footer seal & browser favicon per selected state (supporting uploaded custom logos!)
    const headerLogo = document.getElementById("vc-header-logo-img");
    const footerSeal = document.getElementById("vc-footer-seal-img");
    const favicon = document.querySelector('link[rel="icon"]');
    const customLogo = sc.theme && sc.theme.logo_url;
    const customSeal = sc.theme && sc.theme.seal_url;

    const logoSrc = customLogo
      ? customLogo
      : sc.state_code === "IL"
      ? "/static/img/idva_logo_header.png"
      : buildStateHeaderLogoDataUri(sc);
    const sealSrc = customSeal
      ? customSeal
      : sc.state_code === "IL"
      ? "/static/img/idva_seal.png"
      : buildStateSealDataUri(sc);

    if (headerLogo) {
      headerLogo.src = logoSrc;
      headerLogo.alt = (sc.agency_name || sc.state_name) + " Emblem";
    }
    if (footerSeal) {
      footerSeal.src = sealSrc;
      footerSeal.alt = sc.state_name + " Veterans' Homes Seal";
    }
    if (favicon) favicon.setAttribute("href", sealSrc);

    const pillLbl = document.getElementById("vc-state-pill-label");
    if (pillLbl) pillLbl.textContent = sc.state_name + " (" + sc.state_code + ")";

    const kicker = document.getElementById("vc-portal-kicker");
    if (kicker) kicker.textContent = sc.portal_title || "VA Unified Care Portal";

    const phoneLink = document.getElementById("vc-agency-phone-link");
    if (phoneLink) {
      const ph = sc.hq_phone || sc.benefits_phone || "(217) 782-6641";
      phoneLink.textContent = (sc.agency_abbr || sc.state_code) + ": " + ph;
      phoneLink.setAttribute("href", "tel:" + ph.replace(/[^0-9+]/g, ""));
    }

    const fAgency = document.getElementById("vc-footer-agency-name");
    if (fAgency) fAgency.textContent = (sc.portal_title || sc.agency_name) + " (Prototype)";
    const fPhone = document.getElementById("vc-footer-agency-phone");
    if (fPhone) fPhone.textContent = "For Executive Review Only • " + (sc.hq_phone || sc.benefits_phone || "");
    const fHead = document.getElementById("vc-footer-homes-heading");
    if (fHead) fHead.textContent = sc.homes_plural || (sc.state_name + " Veterans' Homes");
    const fList = document.getElementById("vc-footer-homes-list");
    if (fList && homesList.length) {
      fList.replaceChildren(
        ...homesList.slice(0, 6).map(function (h) {
          return el("li", { text: h.full_name + (h.county ? " — " + h.county : "") });
        })
      );
    }
    const fSite = document.getElementById("vc-footer-main-site");
    if (fSite && sc.official_url) {
      fSite.setAttribute("href", sc.official_url);
      fSite.textContent = (sc.agency_abbr || sc.state_name) + " Official Site";
    }

    // Keep Ask ValorCare quick-prompt chips aligned to the active state
    const qChips = document.querySelectorAll(".vc-quick-chip");
    if (qChips.length >= 4) {
      qChips[0].setAttribute("data-q", "Who is eligible for " + sc.homes_plural + "?");
      qChips[1].setAttribute("data-q", "Compare all " + sc.homes_plural + " and care levels");
      qChips[1].textContent = "Compare " + homesList.length + " " + sc.state_code + " homes";
      qChips[2].setAttribute("data-q", "How much does it cost at " + sc.homes_plural + " and what if I have a 70% VA rating?");
      qChips[3].setAttribute("data-q", "What documents do I need to apply in " + sc.state_name + "?");
    }
  }

  function initStateConfigFormFromCfg(cfg) {
    const pal = getStatePalette(cfg.state_code, cfg.theme);
    const cinfo = cfg.custom_info || {};
    state.stateConfigForm = {
      state_code: cfg.state_code,
      portal_title: cinfo.portal_title || cfg.portal_title || "VA Unified Care Portal",
      agency_name: cinfo.agency_name || cfg.agency_name || "",
      agency_abbr: cinfo.agency_abbr || cfg.agency_abbr || "",
      tagline: (cfg.theme && cfg.theme.tagline) || cinfo.tagline || "",
      hq_phone: cinfo.hq_phone || cfg.hq_phone || "",
      official_url: cinfo.official_url || cfg.official_url || "",
      admin_notes: cinfo.admin_notes || cfg.admin_notes || "",
      primary: pal.primary,
      accent: pal.accent,
      gold: pal.gold,
    };
  }

  async function loadStateConfigPreview(stateCode) {
    state.stateConfigSelectedCode = stateCode;
    // Optimistically update preview immediately from available_states so selection feels instant
    const allStates = (state.data && state.data.available_states) || [];
    const summary = allStates.find(function (s) { return s.code === stateCode; });
    if (summary) {
      const pal = getStatePalette(summary.code);
      const optimistic = {
        state_code: summary.code,
        state_name: summary.name,
        agency_name: summary.agency,
        agency_abbr: summary.abbr,
        portal_title: summary.name + " Veterans' Care Portal",
        official_url: summary.url,
        hq_phone: "",
        theme: {
          primary: summary.primary_color || pal.primary,
          primary_dark: pal.primary_dark,
          accent: summary.accent_color || pal.accent,
          gold: pal.gold,
          tagline: "Serving " + summary.name + "'s Veterans & Families",
        },
        custom_info: {},
        uploaded_documents: [],
      };
      state.stateConfigPreview = optimistic;
      initStateConfigFormFromCfg(optimistic);
    }
    state.stateConfigLoading = true;
    renderScreen();
    try {
      const data = await apiGet("/api/config/state/preview/" + encodeURIComponent(stateCode));
      if (data && data.state_config) {
        state.stateConfigPreview = data.state_config;
        initStateConfigFormFromCfg(data.state_config);
      }
    } catch (err) {
      showToast("Loaded baseline preview for " + stateCode + ".");
    } finally {
      state.stateConfigLoading = false;
      renderScreen();
    }
  }

  async function applyStateSelection(stateCode, refreshFromWeb, useDiscover) {
    state.stateConfigLoading = true;
    renderScreen();
    try {
      const form = state.stateConfigForm && state.stateConfigForm.state_code === stateCode ? state.stateConfigForm : null;
      const customInfo = form
        ? {
            portal_title: form.portal_title,
            agency_name: form.agency_name,
            agency_abbr: form.agency_abbr,
            tagline: form.tagline,
            hq_phone: form.hq_phone,
            official_url: form.official_url,
            admin_notes: form.admin_notes,
            primary: form.primary,
            accent: form.accent,
            gold: form.gold,
          }
        : undefined;
      const endpoint = useDiscover ? "/api/config/state/discover" : "/api/config/state";
      const resp = await apiPost(endpoint, {
        state_code: stateCode,
        refresh_from_web: Boolean(refreshFromWeb),
        custom_info: customInfo,
      });
      if (!resp.ok || !resp.data || !resp.data.state) {
        showToast((resp.data && (resp.data.detail || resp.data.error)) || "Could not reconfigure state.");
        return;
      }
      state.data = resp.data.state;
      state.stateConfigPreview = resp.data.state_config || state.data.state_config;
      initStateConfigFormFromCfg(state.stateConfigPreview);
      const homes = state.data.homes || [];
      if (homes.length) state.activeHomeId = homes[0].id;
      state.bqAgentResult = null;
      updateRailAndTopbar();
      renderScreen();
      const sc = getStateConfig();
      showToast(
        "Reconfigured entire portal for " +
          sc.state_name +
          " (" +
          sc.agency_abbr +
          ") — branding, theme colors, logo & " +
          homes.length +
          " Veterans' " +
          (homes.length === 1 ? "Home" : "Homes") +
          " updated."
      );
    } catch (err) {
      showToast("Unable to reconfigure state right now. Please try again.");
    } finally {
      state.stateConfigLoading = false;
      renderScreen();
    }
  }

  async function uploadStateDocFile(stateCode, file, docRole) {
    if (!file) return;
    state.stateConfigUploading = true;
    renderScreen();
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("state_code", stateCode);
      fd.append("doc_role", docRole || "policy");
      const r = await fetch("/api/config/state/documents", { method: "POST", body: fd });
      const data = await r.json().catch(function () { return {}; });
      if (!r.ok || !data.ok) {
        showToast(data.detail || "Unable to upload state document.");
        return;
      }
      state.stateConfigPreview = data.state_config;
      if (getStateConfig().state_code === stateCode && state.data) {
        state.data.state_config = data.state_config;
        syncStateChrome();
      }
      initStateConfigFormFromCfg(data.state_config);
      showToast("Uploaded " + file.name + " for " + stateCode + ".");
    } catch (err) {
      showToast("Document upload failed.");
    } finally {
      state.stateConfigUploading = false;
      renderScreen();
    }
  }

  async function deleteStateDocFile(stateCode, docId) {
    try {
      const r = await fetch(
        "/api/config/state/documents/" + encodeURIComponent(docId) + "?state_code=" + encodeURIComponent(stateCode),
        { method: "DELETE" }
      );
      const data = await r.json().catch(function () { return {}; });
      if (!r.ok || !data.ok) {
        showToast(data.detail || "Unable to remove document.");
        return;
      }
      state.stateConfigPreview = data.state_config;
      if (getStateConfig().state_code === stateCode && state.data) {
        state.data.state_config = data.state_config;
        syncStateChrome();
      }
      showToast("Removed state document.");
      renderScreen();
    } catch (err) {
      showToast("Could not delete document.");
    }
  }

  // =========================================================================
  // SUPER ADMIN ONLY: Dedicated Multi-State Configuration & Branding Page
  // =========================================================================
  function renderStateConfigScreen(main) {
    const prof = getActiveProfile();
    if (!prof || prof.role_group !== "super_admin") {
      main.appendChild(
        el("section", { class: "vc-card vc-stack-sm", style: "max-width:640px; margin:24px auto; text-align:center;" }, [
          icon("lock", "text-error"),
          el("h2", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "Super Admin Access Required" }),
          el("p", {
            class: "font-body text-body-md text-muted",
            style: "margin:0;",
            text: "Multi-state configuration, state document ingestion, and portal-wide theme reconfiguration are restricted to Platform Super Admins.",
          }),
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-primary",
            style: "align-self:center;",
            text: "Return to Home",
            onClick: function () { navigateTo(prof.default_screen || "home"); },
          }),
        ])
      );
      return;
    }

    const activeSc = getStateConfig();
    const selectedCode = state.stateConfigSelectedCode || activeSc.state_code;
    const previewSc =
      state.stateConfigPreview && state.stateConfigPreview.state_code === selectedCode
        ? state.stateConfigPreview
        : activeSc.state_code === selectedCode
        ? activeSc
        : activeSc;

    if (!state.stateConfigForm || state.stateConfigForm.state_code !== previewSc.state_code) {
      initStateConfigFormFromCfg(previewSc);
    }
    const form = state.stateConfigForm;
    const pal = getStatePalette(previewSc.state_code, {
      primary: form.primary,
      primary_dark: (previewSc.theme && previewSc.theme.primary_dark) || form.primary,
      accent: form.accent,
      gold: form.gold,
    });
    const previewLogoSrc =
      (previewSc.theme && previewSc.theme.logo_url) ||
      (previewSc.state_code === "IL" ? "/static/img/idva_logo_header.png" : buildStateHeaderLogoDataUri(previewSc));
    const uploadedDocs = previewSc.uploaded_documents || [];
    const allStates = (state.data && state.data.available_states) || [];
    if (!allStates.length && !state.stateConfigFetchingList) {
      state.stateConfigFetchingList = true;
      apiGet("/api/config/states")
        .then(function (d) {
          if (d && d.states && state.data) {
            state.data.available_states = d.states;
            if (d.state_config && !state.data.state_config) {
              state.data.state_config = d.state_config;
            }
          }
        })
        .catch(function () {})
        .finally(function () {
          state.stateConfigFetchingList = false;
          renderScreen();
        });
    }
    const query = (state.stateConfigSearch || "").trim().toLowerCase();
    const filteredStates = allStates.filter(function (s) {
      if (!query) return true;
      return (
        s.name.toLowerCase().includes(query) ||
        s.code.toLowerCase().includes(query) ||
        (s.agency || "").toLowerCase().includes(query)
      );
    });

    // 1. Live State Branding Preview Hero Banner
    main.appendChild(
      el(
        "section",
        {
          class: "vc-sa-hero",
          style: "background:" + pal.hero_gradient + ";",
          "aria-label": "Selected state branding preview",
        },
        [
          el("div", { class: "vc-row", style: "gap:16px; align-items:center; flex:1; min-width:260px;" }, [
            el(
              "div",
              {
                style: "background:rgba(255,255,255,0.95); padding:8px 12px; border-radius:14px; display:flex; align-items:center; box-shadow:0 6px 18px rgba(0,0,0,0.18);",
              },
              [
                el("img", {
                  src: previewLogoSrc,
                  alt: previewSc.agency_name + " Logo Preview",
                  style: "height:42px; max-width:210px; object-fit:contain;",
                }),
              ]
            ),
            el("div", { class: "vc-stack-xs", style: "gap:3px;" }, [
              el("div", { class: "vc-row", style: "gap:8px; flex-wrap:wrap;" }, [
                el("span", {
                  class: "vc-sa-swatch",
                  text: "SUPER ADMIN • PORTAL-WIDE CONFIG",
                }),
                activeSc.state_code === previewSc.state_code
                  ? el("span", { class: "vc-sa-swatch", style: "background:rgba(22,163,74,0.35);", text: "● LIVE ACTIVE STATE" })
                  : el("span", { class: "vc-sa-swatch", style: "background:rgba(245,158,11,0.35);", text: "PREVIEWING " + previewSc.state_code }),
              ]),
              el("h2", {
                class: "font-headline text-headline-lg",
                style: "margin:0; color:#ffffff;",
                text: previewSc.state_name + " (" + previewSc.state_code + ") — " + (form.agency_name || previewSc.agency_name),
              }),
              el("span", {
                class: "font-body text-body-sm",
                style: "color:rgba(255,255,255,0.9);",
                text: form.tagline || (previewSc.theme && previewSc.theme.tagline) || "Serving State Veterans & Military Families",
              }),
            ]),
          ]),
          el("div", { class: "vc-stack-xs", style: "align-items:flex-end; gap:8px;" }, [
            el("div", { class: "vc-sa-swatch-row" }, [
              el("span", { class: "vc-sa-swatch" }, [
                el("span", { class: "vc-sa-swatch-dot", style: "background:" + form.primary + ";" }),
                el("span", { text: "Primary " + form.primary }),
              ]),
              el("span", { class: "vc-sa-swatch" }, [
                el("span", { class: "vc-sa-swatch-dot", style: "background:" + form.accent + ";" }),
                el("span", { text: "Accent " + form.accent }),
              ]),
              el("span", { class: "vc-sa-swatch" }, [
                el("span", { class: "vc-sa-swatch-dot", style: "background:" + form.gold + ";" }),
                el("span", { text: "Gold " + form.gold }),
              ]),
            ]),
            el("div", { class: "vc-row", style: "gap:8px; flex-wrap:wrap;" }, [
              el(
                "button",
                {
                  type: "button",
                  id: "vc-sa-discover-btn",
                  class: "vc-btn",
                  style: "background:#ffffff; color:#0f172a; font-weight:700;",
                  disabled: state.stateConfigLoading,
                  onClick: function () {
                    applyStateSelection(previewSc.state_code, true, true);
                  },
                },
                [
                  icon(state.stateConfigLoading ? "hourglass_top" : "auto_awesome"),
                  el("span", {
                    text: state.stateConfigLoading
                      ? "Discovering & Reconfiguring…"
                      : "AI Discover Branding & Reconfigure Portal",
                  }),
                ]
              ),
              el(
                "button",
                {
                  type: "button",
                  id: "vc-apply-state-btn",
                  class: "vc-btn",
                  style: "background:rgba(15,23,42,0.34); color:#ffffff; border:1px solid rgba(255,255,255,0.4);",
                  disabled: state.stateConfigLoading,
                  onClick: function () {
                    applyStateSelection(previewSc.state_code, false, false);
                  },
                },
                [icon("check_circle"), el("span", { text: "Save & Activate " + previewSc.state_code })]
              ),
            ]),
          ]),
        ]
      )
    );

    // 2. Two-Column Super Admin Workspace: Left = 50-State Selector, Right = State Info + Docs + Branding
    const fileInput = el("input", {
      type: "file",
      id: "vc-sa-doc-file",
      hidden: true,
      accept: ".pdf,.txt,.md,.json,.csv,.png,.jpg,.jpeg,.svg,.webp",
      onChange: function (e) {
        const f = e.target.files && e.target.files[0];
        if (f) uploadStateDocFile(previewSc.state_code, f, state.stateConfigDocRole);
        e.target.value = "";
      },
    });

    // Build reusable state-tile renderer so filtering NEVER destroys input focus!
    const stateGridEl = el("div", {
      class: "vc-state-grid",
      style: "max-height:400px; overflow-y:auto;",
      role: "listbox",
      "aria-label": "Select U.S. State",
    });

    function populateStateTiles(filterText) {
      const q = String(filterText || "").trim().toLowerCase();
      const matches = allStates.filter(function (s) {
        if (!q) return true;
        return (
          s.name.toLowerCase().includes(q) ||
          s.code.toLowerCase().includes(q) ||
          (s.agency || "").toLowerCase().includes(q)
        );
      });
      if (!matches.length) {
        stateGridEl.replaceChildren(
          el("span", { class: "font-body text-body-sm text-muted", style: "padding:10px;", text: "No matching states found." })
        );
        return;
      }
      stateGridEl.replaceChildren(
        ...matches.map(function (st) {
          const isSel = st.code === previewSc.state_code;
          const isLive = st.code === activeSc.state_code;
          return el(
            "button",
            {
              type: "button",
              class: "vc-state-tile" + (isSel ? " active" : ""),
              disabled: state.stateConfigLoading,
              onClick: function () {
                loadStateConfigPreview(st.code);
              },
            },
            [
              el("div", { class: "vc-row-between", style: "width:100%;" }, [
                el("div", { class: "vc-row", style: "gap:6px;" }, [
                  el("span", {
                    style:
                      "width:10px; height:10px; border-radius:999px; display:inline-block; background:" +
                      (st.primary_color || "#005180") +
                      "; border:1.5px solid " +
                      (st.accent_color || "#C3371E") +
                      ";",
                  }),
                  el("strong", { class: "font-title text-title-sm", text: st.name }),
                ]),
                el("span", { class: "font-mono text-mono-sm text-primary", style: "font-size:11px;", text: st.code }),
              ]),
              el("span", {
                class: "font-body text-body-sm text-muted",
                style: "font-size:11px;",
                text: isLive ? "● Active Portal State" : st.pack_status === "curated" ? "Verified Pack" : "Live .gov Discovery",
              }),
            ]
          );
        })
      );
    }
    populateStateTiles(state.stateConfigSearch || "");

    const stateDropdownEl = el(
      "select",
      {
        id: "vc-sa-state-select",
        class: "vc-select",
        style: "width:100%; min-height:42px; font-weight:600;",
        "aria-label": "Choose U.S. State",
        onChange: function (e) {
          if (e.target.value) loadStateConfigPreview(e.target.value);
        },
      },
      allStates.map(function (st) {
        return el("option", {
          value: st.code,
          text: st.name + " (" + st.code + ") — " + st.agency,
        });
      })
    );
    stateDropdownEl.value = previewSc.state_code;

    const stateSearchInput = el("input", {
      type: "text",
      id: "vc-sa-state-search",
      class: "vc-input",
      placeholder: "Type to filter states (e.g. Texas, California, Florida, Ohio)...",
      value: state.stateConfigSearch || "",
      onInput: function (e) {
        state.stateConfigSearch = e.target.value;
        populateStateTiles(e.target.value);
      },
    });
    stateSearchInput.value = state.stateConfigSearch || "";

    main.appendChild(
      el("section", { class: "vc-grid-12" }, [
        // LEFT COLUMN (5 cols): 50-State Selector (Dropdown + Instant Filterable Grid)
        el("div", { class: "vc-card vc-span-5 vc-stack-sm" }, [
          el("div", { class: "vc-row-between" }, [
            el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
              el("h3", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "1. Select U.S. State" }),
              el("span", { class: "font-body text-body-sm text-muted", text: "Pick from the dropdown or filter & click any of the 50 states below." }),
            ]),
            pill("50 States", "secondary"),
          ]),
          stateDropdownEl,
          stateSearchInput,
          stateGridEl,
        ]),

        // RIGHT COLUMN (7 cols): State-Specific Info, Color Scheme & Document/Logo Uploads
        el("div", { class: "vc-stack-sm vc-span-7" }, [
          // Card A: State-Specific Information & Brand Color Scheme
          el("div", { class: "vc-card vc-stack-sm" }, [
            el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:8px;" }, [
              el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
                el("h3", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "2. State Information & Brand Theme" }),
                el("span", { class: "font-body text-body-sm text-muted", text: "Customize agency info, notes/statutes, and color scheme — or let AI discover them automatically." }),
              ]),
              pill(
                previewSc.source_mode === "live_web_grounded" ? "Live .gov Grounded" : "State Pack Ready",
                "success",
                "verified"
              ),
            ]),
            el("div", { class: "vc-grid-2", style: "gap:10px;" }, [
              el("label", { class: "vc-stack-xs", style: "gap:4px;" }, [
                el("span", { class: "font-label text-label-sm text-muted", text: "Portal Title" }),
                el("input", {
                  type: "text",
                  class: "vc-input",
                  value: form.portal_title,
                  onInput: function (e) { form.portal_title = e.target.value; },
                }),
              ]),
              el("label", { class: "vc-stack-xs", style: "gap:4px;" }, [
                el("span", { class: "font-label text-label-sm text-muted", text: "State Agency Name" }),
                el("input", {
                  type: "text",
                  class: "vc-input",
                  value: form.agency_name,
                  onInput: function (e) { form.agency_name = e.target.value; },
                }),
              ]),
              el("label", { class: "vc-stack-xs", style: "gap:4px;" }, [
                el("span", { class: "font-label text-label-sm text-muted", text: "Agency Tagline / Motto" }),
                el("input", {
                  type: "text",
                  class: "vc-input",
                  value: form.tagline,
                  onInput: function (e) { form.tagline = e.target.value; },
                }),
              ]),
              el("label", { class: "vc-stack-xs", style: "gap:4px;" }, [
                el("span", { class: "font-label text-label-sm text-muted", text: "Official .gov Phone & URL" }),
                el("input", {
                  type: "text",
                  class: "vc-input",
                  value: form.hq_phone,
                  onInput: function (e) { form.hq_phone = e.target.value; },
                }),
              ]),
            ]),
            el("label", { class: "vc-stack-xs", style: "gap:4px;" }, [
              el("span", { class: "font-label text-label-sm text-muted", text: "State-Specific Context, Eligibility Rules & Branding Notes (used by AI Discovery)" }),
              el("textarea", {
                class: "vc-input",
                rows: "3",
                placeholder: "Add state-specific residency rules, fee exemptions, special homes, or official brand hex codes (e.g. #002868, #BF0A30)...",
                text: form.admin_notes,
                onInput: function (e) { form.admin_notes = e.target.value; },
              }),
            ]),
            el("div", { class: "vc-grid-3", style: "gap:10px;" }, [
              el("div", { class: "vc-color-input-wrap" }, [
                el("input", {
                  type: "color",
                  value: form.primary,
                  "aria-label": "Primary state color",
                  onInput: function (e) { form.primary = e.target.value.toUpperCase(); renderScreen(); },
                }),
                el("div", { class: "vc-stack-xs", style: "gap:0;" }, [
                  el("span", { class: "font-label text-label-sm text-on-surface", text: "Primary" }),
                  el("span", { class: "font-mono text-mono-sm text-muted", text: form.primary }),
                ]),
              ]),
              el("div", { class: "vc-color-input-wrap" }, [
                el("input", {
                  type: "color",
                  value: form.accent,
                  "aria-label": "Accent state color",
                  onInput: function (e) { form.accent = e.target.value.toUpperCase(); renderScreen(); },
                }),
                el("div", { class: "vc-stack-xs", style: "gap:0;" }, [
                  el("span", { class: "font-label text-label-sm text-on-surface", text: "Accent" }),
                  el("span", { class: "font-mono text-mono-sm text-muted", text: form.accent }),
                ]),
              ]),
              el("div", { class: "vc-color-input-wrap" }, [
                el("input", {
                  type: "color",
                  value: form.gold,
                  "aria-label": "Emblem gold color",
                  onInput: function (e) { form.gold = e.target.value.toUpperCase(); renderScreen(); },
                }),
                el("div", { class: "vc-stack-xs", style: "gap:0;" }, [
                  el("span", { class: "font-label text-label-sm text-on-surface", text: "Emblem Gold" }),
                  el("span", { class: "font-mono text-mono-sm text-muted", text: form.gold }),
                ]),
              ]),
            ]),
          ]),

          // Card B: State Documents & Official Logo/Seal Upload
          el("div", { class: "vc-card vc-stack-sm" }, [
            el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:8px;" }, [
              el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
                el("h3", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "3. State Documents, Policies & Logo Upload" }),
                el("span", { class: "font-body text-body-sm text-muted", text: "Upload state statutes, admissions guides (PDF/TXT/MD), or official state logo/seal (PNG/SVG)." }),
              ]),
              pill(uploadedDocs.length + " Uploaded", uploadedDocs.length ? "success" : "neutral"),
            ]),
            fileInput,
            el("div", { class: "vc-sa-dropzone" }, [
              el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:10px;" }, [
                el("div", { class: "vc-row", style: "gap:8px; flex-wrap:wrap;" }, [
                  el(
                    "select",
                    {
                      class: "vc-select",
                      "aria-label": "Document type",
                      value: state.stateConfigDocRole,
                      onChange: function (e) { state.stateConfigDocRole = e.target.value; },
                    },
                    [
                      el("option", { value: "policy", text: "State Policy / Statute Document (PDF/TXT/MD)" }),
                      el("option", { value: "branding", text: "State Branding / Color Guide (PDF/TXT/MD)" }),
                      el("option", { value: "logo", text: "Official State Header Logo (PNG/SVG/JPG)" }),
                      el("option", { value: "seal", text: "Official State Footer Seal (PNG/SVG/JPG)" }),
                    ]
                  ),
                  el(
                    "button",
                    {
                      type: "button",
                      class: "vc-btn vc-btn-primary vc-btn-sm",
                      disabled: state.stateConfigUploading,
                      onClick: function () { fileInput.click(); },
                    },
                    [
                      icon(state.stateConfigUploading ? "hourglass_top" : "upload_file"),
                      el("span", { text: state.stateConfigUploading ? "Uploading…" : "Upload Document / Logo" }),
                    ]
                  ),
                ]),
                el("span", { class: "font-mono text-mono-sm text-muted", text: "Max 15 MB • Auto-extracted for AI Discovery" }),
              ]),
              uploadedDocs.length
                ? el(
                    "div",
                    { class: "vc-stack-xs", style: "gap:6px;" },
                    uploadedDocs.map(function (doc) {
                      return el("div", { class: "vc-sa-doc-row" }, [
                        el("div", { class: "vc-row", style: "gap:10px; min-width:0; flex:1;" }, [
                          icon(doc.is_image ? "image" : "description", "text-primary"),
                          el("div", { class: "vc-stack-xs", style: "gap:1px; min-width:0;" }, [
                            el("strong", { class: "font-title text-title-sm text-on-surface truncate", text: doc.filename }),
                            el("span", { class: "font-body text-body-sm text-muted truncate", text: doc.doc_role.toUpperCase() + " • " + (doc.text_preview || "") }),
                          ]),
                        ]),
                        el("div", { class: "vc-row", style: "gap:6px; flex-shrink:0;" }, [
                          el("a", {
                            href: doc.url,
                            target: "_blank",
                            rel: "noopener noreferrer",
                            class: "vc-btn vc-btn-outline vc-btn-sm",
                            style: "text-decoration:none;",
                            text: "View",
                          }),
                          el("button", {
                            type: "button",
                            class: "vc-btn vc-btn-outline vc-btn-sm",
                            style: "color:var(--vc-error);",
                            text: "Remove",
                            onClick: function () { deleteStateDocFile(previewSc.state_code, doc.id); },
                          }),
                        ]),
                      ]);
                    })
                  )
                : el("span", {
                    class: "font-body text-body-sm text-muted",
                    text: "No custom state documents uploaded yet for " + previewSc.state_name + ". Upload a policy PDF, branding guide, or official logo to enrich portal reconfiguration.",
                  }),
            ]),
          ]),
        ]),
      ])
    );
  }

  function updateRailAndTopbar() {
    if (!state.data) return;
    const badges = state.data.badges;
    const auth = getAuthSession();
    const prof = getActiveProfile();
    const scoped = (auth && auth.scoped_badges) || {};
    const home = getHomeById(state.activeHomeId);

    const railSub = document.getElementById("rail-home-subtitle");
    if (railSub) {
      railSub.textContent = cleanDisplayText(prof.home_short + " • " + prof.unit_label);
    }
    const railRole = document.getElementById("rail-user-role");
    if (railRole) railRole.textContent = cleanDisplayText(prof.role_label).toUpperCase();
    const railAvatar = document.getElementById("rail-user-avatar");
    if (railAvatar) {
      railAvatar.textContent = prof.initials || "ID";
      railAvatar.className = "vc-user-avatar " + (prof.avatar_tone || "navy");
    }
    const railNurse = document.getElementById("rail-charge-nurse");
    if (railNurse) railNurse.textContent = cleanDisplayText(prof.name);
    const railShift = document.getElementById("rail-shift-hours");
    if (railShift) railShift.textContent = cleanDisplayText(prof.shift_label);

    const topAvatar = document.getElementById("topbar-user-avatar");
    if (topAvatar) {
      topAvatar.textContent = prof.initials || "ID";
      topAvatar.className = "vc-user-avatar sm " + (prof.avatar_tone || "navy");
    }
    const isPublic = prof.role_group === "public";
    const isGuestOrFamily = isPublic || prof.role_group === "family";
    const topName = document.getElementById("topbar-user-name");
    if (topName) topName.textContent = prof.short_name || prof.name;
    const topScope = document.getElementById("topbar-user-scope");
    if (topScope) {
      const roleShort = prof.role_label.replace(new RegExp("^" + prof.home_short + "\\s*", "i"), "").trim() || prof.role_label;
      topScope.textContent = isPublic
        ? "Veteran & Family • Switch View"
        : roleShort.startsWith("&")
        ? prof.role_label
        : prof.home_short + " • " + (prof.shift_period ? prof.shift_period + " Shift" : roleShort);
    }
    const railSwitchLabel = document.querySelector("#vc-rail-switch-user span:last-child");
    if (railSwitchLabel) railSwitchLabel.textContent = isPublic ? "Staff Sign In / Switch" : "Switch Login";

    const personaSel = document.getElementById("vc-persona");
    if (personaSel) {
      const staffOpt = personaSel.querySelector('option[value="staff"]');
      if (staffOpt) staffOpt.disabled = isGuestOrFamily;
      if (isGuestOrFamily && personaSel.value === "staff") {
        personaSel.value = "family";
        updateDrawerPersona("family");
      }
    }

    const bIntake = document.getElementById("nav-badge-intake");
    if (bIntake) {
      const pendingAdm = Number(badges.pending_admissions_count || 0);
      bIntake.textContent = String(pendingAdm);
      bIntake.hidden = pendingAdm === 0 || isGuestOrFamily;
    }
    const bCensus = document.getElementById("nav-badge-census");
    if (bCensus) {
      const resCnt = prof.role_group === "nurse" && scoped.residents_count != null ? scoped.residents_count : badges.census_count;
      bCensus.textContent = String(resCnt);
    }
    const bHandoff = document.getElementById("nav-badge-handoff");
    if (bHandoff) {
      const sbarCnt = prof.role_group === "nurse" && scoped.unread_sbar_count != null ? scoped.unread_sbar_count : badges.unread_sbar_count;
      bHandoff.textContent = String(sbarCnt);
      bHandoff.hidden = sbarCnt === 0;
    }
    const bEmar = document.getElementById("nav-badge-emar");
    if (bEmar) {
      const medCnt = prof.role_group === "nurse" && scoped.meds_due_count != null ? scoped.meds_due_count : badges.meds_due_count;
      bEmar.textContent = String(medCnt);
      bEmar.hidden = medCnt === 0;
    }
    const bRound = document.getElementById("nav-badge-rounding");
    if (bRound) bRound.hidden = badges.overdue_turn_count === 0;
    const bSched = document.getElementById("nav-badge-schedule");
    if (bSched) {
      const openSh = prof.role_group === "nurse" && scoped.open_shifts_count != null ? scoped.open_shifts_count : Number(badges.open_shifts_count || 0);
      bSched.textContent = String(openSh);
      bSched.hidden = openSh === 0 || isGuestOrFamily;
    }

    const allowed = prof.allowed_screens || ["home", "intake", "census", "handoff", "emar", "schedule", "executive"];
    document.querySelectorAll(".vc-nav-item").forEach(function (btn) {
      const target = btn.getAttribute("data-screen");
      btn.hidden = !allowed.includes(target);
      if (target === state.screen) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    });

    const titleEl = document.getElementById("vc-page-title");
    const subEl = document.getElementById("vc-page-subtitle");
    const actionsEl = document.getElementById("vc-topbar-actions");

    syncStateChrome();
    const sc = getStateConfig();
    const homesCount = ((state.data && state.data.homes) || []).length;
    const homeTitleMap = {
      public: {
        title: (sc.homes_plural || "Illinois Veterans' Homes") + " — Apply Online",
        sub: "",
        pillText: homesCount + " State " + (homesCount === 1 ? "Home" : "Homes") + " Open",
        pillTone: "success",
      },
      nurse: {
        title: "Nurse Shift Desk — " + prof.home_name,
        sub: prof.unit_label + " • " + prof.shift_label + " • Pre-Rounds Priorities & Care Workflows",
        pillText: auth && auth.checked_in ? "Checked In • " + auth.checked_in_at : "Shift Check-In Ready",
        pillTone: auth && auth.checked_in ? "success" : "warning",
      },
      admin: {
        title: "Home Administration & Admissions Desk",
        sub: prof.name + " • Multi-Home Packets, Waitlists, Tours & Billing Safeguards",
        pillText: (badges.pending_admissions_count || 0) + " Active Packets",
        pillTone: "tertiary",
      },
      executive: {
        title: "Illinois Veterans' Homes — Executive Portal",
        sub: "Illinois Department of Veterans' Affairs • Statewide 5-Home Leadership Hub",
        pillText: "All 5 Homes Reporting",
        pillTone: "success",
      },
      family: {
        title: "Veteran & Family Care Portal",
        sub: prof.home_name + " • " + prof.unit_label,
        pillText: "Privacy-Scoped View",
        pillTone: "success",
      },
    };

    const headerMap = {
      home: homeTitleMap[prof.role_group] || homeTitleMap.executive,
      intake: {
        title: isGuestOrFamily ? "Veteran Application & Waitlist Portal" : "Admissions, Multi-Home Intake & Waitlists",
        sub:
          isGuestOrFamily
            ? "Start a bilingual application for one or multiple Illinois Veterans' Homes or check your waitlist position — no staff login needed"
            : "Apply once to multiple Illinois Veterans' Homes • Auto-packaged for each Adjutant • Live waitlist status",
        pillText: isGuestOrFamily ? "Public Self-Service" : (badges.pending_admissions_count || 0) + " In Queue",
        pillTone: isGuestOrFamily ? "success" : "tertiary",
      },
      census: {
        title: prof.role_group === "nurse" ? prof.home_short + " Home Residents" : "Veteran Residents",
        sub:
          prof.role_group === "nurse"
            ? "Assigned unit directory, care profiles, bedside vitals & family outreach (" + prof.home_name + ")"
            : "Resident directory, care profiles, bedside vitals & family outreach across all 5 Illinois Veterans' Homes",
        cta: isGuestOrFamily ? null : "intake",
      },
      handoff: {
        title: "Shift Handoff & Voice SBAR",
        sub: (prof.role_group === "nurse" ? prof.home_name + " • " + prof.unit_label + " (" + prof.shift_label + ")" : (home ? home.default_wing : "Oak Ridge Wing")) + " • Hands-free bedside dictation & safety checks",
        pillText: (prof.role_group === "nurse" && scoped.residents_count != null ? scoped.residents_count : badges.census_count) + " Residents",
        pillTone: "secondary",
      },
      emar: {
        title: "Medication Pass (eMAR)",
        sub: (prof.role_group === "nurse" ? prof.home_name + " • " : "") + "08:00 Morning Pass • 5-Rights Verification & Pre-Med Vitals",
        pillText: (prof.role_group === "nurse" && scoped.meds_due_count != null ? scoped.meds_due_count : badges.meds_due_count) + " Meds Due",
        pillTone: "secondary",
      },
      rounding: {
        title: "Resident Vitals & Bedside Check-In",
        sub: "Hands-free bedside voice charting, Q2H turns & family updates",
        pillText: badges.census_count + " Residents",
        pillTone: "secondary",
      },
      schedule: {
        title: isGuestOrFamily ? "Family Visits, Tours & Daily Activities" : "Unified Facility Schedule",
        sub:
          isGuestOrFamily
            ? "Visiting hours (08:00–20:00 daily), facility tours, and resident activities across Illinois Veterans' Homes"
            : "Staff shift roster & float backfill • Resident therapy & activities • Family visits & admission tours",
        pillText:
          isGuestOrFamily
            ? "Visiting 08:00–20:00"
            : Number(badges.open_shifts_count || 0) > 0
            ? badges.open_shifts_count + " Open Shifts"
            : "100% Shift Coverage",
        pillTone: isGuestOrFamily ? "success" : Number(badges.open_shifts_count || 0) > 0 ? "warning" : "success",
      },
      executive: {
        title: (sc.agency_abbr || sc.state_code) + " Statewide Executive Dashboard",
        sub: (sc.agency_name || "State Veterans' Affairs") + " • Live Executive Insights, Visual Analytics & Operational Oversight",
        pillText: "All " + homesCount + " Homes Reporting",
        pillTone: "success",
      },
      state_config: {
        title: "Multi-State Configuration & Branding Studio",
        sub: "Super Admin Only • Select state, upload state documents/logos, auto-discover branding & reconfigure entire portal",
        pillText: "Super Admin Only",
        pillTone: "tertiary",
      },
    };

    const meta = headerMap[state.screen] || headerMap.home;
    if (titleEl) titleEl.textContent = cleanDisplayText(meta.title);
    if (subEl) {
      const cleanSub = cleanDisplayText(meta.sub);
      subEl.textContent = cleanSub;
      subEl.hidden = !cleanSub;
    }
    document.title = meta.title + " | VA Unified Care Portal";

    if (actionsEl) {
      actionsEl.replaceChildren();
      if (meta.cta === "intake") {
        actionsEl.appendChild(
          el(
            "button",
            {
              type: "button",
              class: "vc-btn vc-btn-primary",
              onClick: function () { navigateTo("intake"); },
            },
            [icon("person_add"), el("span", { text: "Admit Veteran" })]
          )
        );
      } else {
        actionsEl.appendChild(pill(meta.pillText, meta.pillTone));
      }
    }
  }

  function renderScreen() {
    const main = document.getElementById("vc-main");
    if (!main || !state.data) return;
    main.replaceChildren();

    switch (state.screen) {
      case "home":
        renderHomeScreen(main);
        break;
      case "intake":
        renderIntakeScreen(main);
        break;
      case "census":
        renderCensusScreen(main);
        break;
      case "handoff":
        renderHandoffScreen(main);
        break;
      case "emar":
        renderEmarScreen(main);
        break;
      case "rounding":
        renderRoundingScreen(main);
        break;
      case "schedule":
        renderScheduleScreen(main);
        break;
      case "executive":
        renderExecutiveScreen(main);
        break;
      case "state_config":
        renderStateConfigScreen(main);
        break;
      default:
        renderHomeScreen(main);
    }

    if (state.execDrilldownHomeId) {
      renderExecutiveHomeDrilldownModal(main);
    }

    if (state.profileSwitcherOpen) {
      renderProfileSwitcherModal(main);
    }
  }

  function renderProfileSwitcherModal(container) {
    const auth = getAuthSession();
    if (!auth) return;
    const active = getActiveProfile();
    const profiles = auth.profiles || [];
    const groups = [
      {
        title: "Veteran & Family Admissions Portal",
        sub: "Start a new application or check your waitlist status",
        filter: function (p) { return p.role_group === "public"; },
      },
      {
        title: "Quincy Home — Oak Ridge Wing (Same-Location Shift Handoff Pair)",
        sub: "Switch between Day RN & Evening RN in the exact same wing to demonstrate live handoff",
        filter: function (p) { return p.role_group === "nurse" && p.home_id === "quincy"; },
      },
      {
        title: "LaSalle Home — Memory Care Wing A (Same-Location Shift Handoff Pair)",
        sub: "Switch between Day RN & Evening Nurse on Ray Delgado's Memory Care unit",
        filter: function (p) { return p.role_group === "nurse" && p.home_id === "lasalle"; },
      },
      {
        title: "Administration & Executive Leadership",
        sub: "Home admissions operations or data-first statewide Executive Dashboard with BigQuery Data Agent",
        filter: function (p) { return p.role_group === "admin" || p.role_group === "executive"; },
      },
      {
        title: "Platform Super Admin (Exclusive Multi-State Config)",
        sub: "Configure active state, upload state documents/logos, discover branding & reconfigure entire portal",
        filter: function (p) { return p.role_group === "super_admin"; },
      },
      {
        title: "Signed-In Family Member (Privacy-Scoped)",
        sub: "Loved one's care updates & visits only — zero staff or other resident records",
        filter: function (p) { return p.role_group === "family"; },
      },
    ];

    const bodySections = groups.map(function (grp) {
      const items = profiles.filter(grp.filter);
      if (items.length === 0) return null;
      return el("div", { class: "vc-stack-xs" }, [
        el("div", { class: "vc-row-between" }, [
          el("span", { class: "font-label text-label-md text-primary", text: grp.title.toUpperCase() }),
          el("span", { class: "font-body text-body-sm text-muted", text: grp.sub }),
        ]),
        el(
          "div",
          { class: "vc-profile-grid" },
          items.map(function (p) {
            const isCurrent = p.id === active.id;
            const isCheckedIn = !!(auth.shift_checkins && auth.shift_checkins[p.id]);
            return el(
              "button",
              {
                type: "button",
                class: "vc-profile-option" + (isCurrent ? " active" : ""),
                onClick: function () { switchLoginProfile(p.id); },
              },
              [
                el("div", { class: "vc-row-between", style: "width:100%; flex-wrap:nowrap; align-items:flex-start;" }, [
                  el("div", { class: "vc-row", style: "gap:10px; align-items:center; min-width:0; flex:1;" }, [
                    el("span", { class: "vc-user-avatar " + (p.avatar_tone || "navy"), text: p.initials }),
                    el("div", { class: "vc-stack-xs", style: "gap:1px; min-width:0;" }, [
                      el("strong", { class: "font-title text-title-md text-on-surface", text: p.name }),
                      el("span", { class: "font-body text-body-sm text-muted", text: p.role_label + " • " + p.home_name }),
                    ]),
                  ]),
                  el("div", { style: "flex-shrink:0;" }, [
                    isCurrent
                      ? pill("Signed In ✓", "success")
                      : isCheckedIn
                      ? pill("On Shift", "secondary")
                      : pill("Switch →", "neutral"),
                  ]),
                ]),
                el("span", { class: "font-body text-body-sm text-muted", text: p.scope_summary }),
              ]
            );
          })
        ),
      ]);
    });

    container.appendChild(
      el(
        "div",
        {
          class: "vc-modal-backdrop",
          role: "dialog",
          "aria-modal": "true",
          "aria-label": "Switch portal login profile",
          onClick: function (e) {
            if (e.target === e.currentTarget) {
              state.profileSwitcherOpen = false;
              renderScreen();
            }
          },
        },
        [
          el("div", { class: "vc-modal-sheet", style: "max-width:880px;" }, [
            el("div", { class: "vc-modal-head" }, [
              el("div", { class: "vc-stack-xs", style: "gap:3px;" }, [
                el("span", { class: "font-mono text-mono-sm", style: "color:#bfdbfe;", text: "ROLE-BASED LOGIN SIMULATION" }),
                el("h2", { class: "font-headline text-headline-md", style: "margin:0; color:#ffffff;", text: "Switch Signed-In User" }),
                el("span", { class: "font-body text-body-sm", style: "color:#e2e8f0;", text: "Choose a nurse, home administrator, executive leader, or family member to see how data, navigation & AI recommendations adapt." }),
              ]),
              el(
                "button",
                {
                  type: "button",
                  class: "vc-btn vc-btn-sm",
                  style: "background:rgba(255,255,255,0.16); color:#ffffff; border:1px solid rgba(255,255,255,0.3);",
                  onClick: function () {
                    state.profileSwitcherOpen = false;
                    renderScreen();
                  },
                },
                [icon("close"), el("span", { text: "Close" })]
              ),
            ]),
            el("div", { class: "vc-modal-body" }, bodySections),
          ]),
        ]
      )
    );
  }

  // =========================================================================
  // Shared Human-in-the-Loop AI Recommendations & Pre-Rounds Priority Board
  // =========================================================================
  function renderHumanInTheLoopRecommendations(main, auth, prof, headingTitle, headingSub) {
    const recs = (auth && auth.recommendations) || [];
    const summary = (auth && auth.recommendation_summary) || { total: recs.length, pending: recs.length, approved: 0, declined: 0, autonomous_actions_taken: 0 };
    const audit = (auth && auth.human_decision_audit) || [];

    const cards = recs.map(function (rec) {
      const sevClass = rec.priority === "URGENT" ? "urgent" : rec.priority === "HIGH" ? "high" : "";
      const decClass =
        rec.decision_status === "approved" || rec.decision_status === "modified"
          ? " decided-approved"
          : rec.decision_status === "declined"
          ? " decided-declined"
          : "";
      const priTone = rec.priority === "URGENT" ? "error" : rec.priority === "HIGH" ? "warning" : "secondary";
      const isEditing = state.recEditId === rec.id;

      let decisionBlock;
      if (rec.decision_status === "pending") {
        decisionBlock = el("div", { class: "vc-stack-sm", style: "gap:10px;" }, [
          el("div", { class: "vc-row", style: "gap:8px;" }, [
            el(
              "button",
              {
                type: "button",
                class: "vc-btn vc-btn-primary vc-btn-sm",
                onClick: function () { decideRecommendation(rec.id, "approved", "", rec.action_target); },
              },
              [icon("check_circle"), el("span", { text: "Approve & " + ((rec.action_target && rec.action_target.cta) || "Open") })]
            ),
            el(
              "button",
              {
                type: "button",
                class: "vc-btn vc-btn-outline vc-btn-sm",
                onClick: function () { decideRecommendation(rec.id, "approved", ""); },
              },
              [icon("thumb_up"), el("span", { text: "Accept Advisory & Keep Open" })]
            ),
            el(
              "button",
              {
                type: "button",
                class: "vc-btn vc-btn-outline vc-btn-sm",
                onClick: function () {
                  state.recEditId = isEditing ? null : rec.id;
                  state.recEditNote = "";
                  renderScreen();
                },
              },
              [icon("edit_note"), el("span", { text: isEditing ? "Cancel Note" : "Modify / Override" })]
            ),
            el(
              "button",
              {
                type: "button",
                class: "vc-btn vc-btn-outline vc-btn-sm",
                style: "color:var(--vc-on-surface-variant);",
                onClick: function () { decideRecommendation(rec.id, "declined", "Declined by clinician — no action taken."); },
              },
              [icon("close"), el("span", { text: "Decline" })]
            ),
          ]),
          isEditing
            ? el("div", { class: "vc-card-low vc-stack-xs", style: "gap:8px;" }, [
                el("label", { class: "vc-field" }, [
                  el("span", { class: "vc-field-label", text: "Your Clinical / Operational Decision Note (Overrides AI Suggestion)" }),
                  el("textarea", {
                    id: "rec-override-" + rec.id,
                    name: "rec_override_" + rec.id,
                    class: "vc-textarea",
                    rows: "2",
                    placeholder: "Enter your decision or adjusted plan...",
                    value: state.recEditNote,
                    onInput: function (e) { state.recEditNote = e.target.value; },
                  }),
                ]),
                el("div", { class: "vc-row", style: "justify-content:flex-end;" }, [
                  el(
                    "button",
                    {
                      type: "button",
                      class: "vc-btn vc-btn-primary vc-btn-sm",
                      onClick: function () {
                        const ta = document.getElementById("rec-override-" + rec.id);
                        const txt = ((ta && ta.value) || state.recEditNote || "").trim();
                        decideRecommendation(rec.id, "modified", txt);
                      },
                    },
                    [icon("verified_user"), el("span", { text: "Save Human Override" })]
                  ),
                ]),
              ])
            : null,
        ]);
      } else {
        const decTone = rec.decision_status === "declined" ? "neutral" : "success";
        const decVerb =
          rec.decision_status === "approved"
            ? "Approved by "
            : rec.decision_status === "modified"
            ? "Human Override by "
            : "Declined by ";
        decisionBlock = el("div", { class: "vc-row-between", style: "padding-top:6px; border-top:1px solid var(--vc-outline-variant);" }, [
          el("div", { class: "vc-stack-xs", style: "gap:3px;" }, [
            el("div", { class: "vc-row", style: "gap:6px;" }, [
              pill(decVerb + (rec.decided_by || prof.name) + (rec.decided_at ? " • " + rec.decided_at : ""), decTone, rec.decision_status === "declined" ? "block" : "verified_user"),
            ]),
            rec.human_note
              ? el("span", { class: "font-body text-body-sm text-on-surface", text: "Staff Note: " + rec.human_note })
              : null,
          ]),
          el("div", { class: "vc-row", style: "gap:6px;" }, [
            rec.decision_status !== "declined" && rec.action_target && rec.action_target.screen
              ? el("button", {
                  type: "button",
                  class: "vc-btn vc-btn-primary vc-btn-sm",
                  text: rec.action_target.cta || "Open Workspace",
                  onClick: function () {
                    navigateTo(rec.action_target.screen, {
                      residentId: rec.action_target.resident_id,
                      residentModalTab: rec.action_target.resident_modal_tab,
                      intakeView: rec.action_target.intake_view,
                      scheduleTab: rec.action_target.schedule_tab,
                      scheduleHomeFilter: rec.action_target.schedule_home_filter,
                      execTab: rec.action_target.exec_tab,
                    });
                  },
                })
              : null,
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-outline vc-btn-sm",
              text: "Reopen",
              onClick: function () { decideRecommendation(rec.id, "pending", ""); },
            }),
          ]),
        ]);
      }

      return el("article", { class: "vc-priority-card " + sevClass + decClass }, [
        el("div", { class: "vc-row-between" }, [
          el("div", { class: "vc-row", style: "gap:10px; align-items:center;" }, [
            el("span", { class: "vc-priority-rank " + sevClass, text: "#" + rec.rank }),
            el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
              el("strong", { class: "font-title text-title-md text-on-surface", text: rec.title }),
              el("span", { class: "font-body text-body-sm text-muted", text: rec.subject + " • " + rec.category }),
            ]),
          ]),
          el("div", { class: "vc-row", style: "gap:6px;" }, [
            rec.already_resolved ? pill("Floor Action Completed ✓", "success") : null,
            pill(rec.priority, priTone),
          ]),
        ]),

        el("p", { class: "font-body text-body-md text-on-surface", style: "margin:0;", text: rec.clinical_facts }),

        el("div", { class: "vc-ai-rec-box" }, [
          el("div", { class: "vc-ai-rec-head" }, [
            el("span", { class: "vc-row", style: "gap:6px; align-items:center;" }, [
              icon("auto_awesome", "text-primary"),
              el("strong", { class: "font-label text-label-md text-primary", text: "AI-GENERATED RECOMMENDATION" }),
            ]),
            pill(
              rec.decision_status === "pending" ? "Advisory Only • Human Decision Required" : "Human Reviewed ✓",
              rec.decision_status === "pending" ? "warning" : "success"
            ),
          ]),
          el("p", { class: "font-body text-body-md text-on-surface", style: "margin:0; font-weight:600;", text: rec.ai_recommendation }),
          el("span", { class: "font-body text-body-sm text-muted", text: "Why flagged: " + rec.rationale }),
        ]),

        decisionBlock,
      ]);
    });

    main.appendChild(
      el("section", { class: "vc-stack-sm", "aria-label": headingTitle }, [
        el("div", { class: "vc-row-between" }, [
          el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
            el("h2", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: headingTitle }),
            el("span", { class: "font-body text-body-sm text-muted", text: headingSub }),
          ]),
          el("div", { class: "vc-row", style: "gap:6px;" }, [
            pill(summary.pending + " Pending Review", summary.pending > 0 ? "warning" : "success"),
            pill(summary.approved + " Approved", "success"),
          ]),
        ]),

        el("div", { class: "vc-stack-sm" }, cards),

        audit.length > 0
          ? el("div", { class: "vc-card-low vc-stack-xs" }, [
              el("div", { class: "vc-row-between" }, [
                el("span", { class: "font-label text-label-md text-primary", text: "HUMAN DECISION AUDIT TRAIL (THIS SHIFT)" }),
                pill(audit.length + " Logged", "neutral"),
              ]),
              el(
                "div",
                { class: "vc-stack-xs", style: "gap:6px;" },
                audit.slice(0, 4).map(function (entry) {
                  return el("div", { class: "vc-row-between", style: "padding:4px 0; border-bottom:1px solid var(--vc-outline-variant);" }, [
                    el("span", { class: "font-body text-body-sm text-on-surface", text: entry.actor + " (" + entry.role + ") — " + entry.title }),
                    el("span", { class: "font-mono text-mono-sm text-muted", text: entry.timestamp }),
                  ]);
                })
              ),
            ])
          : null,
      ])
    );
  }

  // =========================================================================
  // SCREEN 1: Role-Personalized Executive & Clinical Home Page
  // =========================================================================
  function renderHomeScreen(main) {
    const homes = state.data.homes;
    const activeHome = getHomeById(state.activeHomeId);
    const badges = state.data.badges;
    const sw = state.data.statewide_summary;
    const auth = getAuthSession();
    const prof = getActiveProfile();
    const scoped = (auth && auth.scoped_badges) || {};
    const recs = (auth && auth.recommendations) || [];

    // -----------------------------------------------------------------------
    // PROFILE VIEW 0: UNAUTHENTICATED PUBLIC PORTAL (No Login Required)
    // -----------------------------------------------------------------------
    if (prof.role_group === "public") {
      const sc = getStateConfig();
      const stHomes = (state.data && state.data.homes) || [];
      main.appendChild(
        el("section", { class: "vc-checkin-hero", "aria-label": "Public veteran admissions portal" }, [
          el("div", { class: "vc-row-between", style: "align-items:flex-start;" }, [
            el("div", { class: "vc-stack-xs", style: "gap:5px;" }, [
              el("span", { class: "font-mono text-mono-sm", style: "color:#bfdbfe;", text: (sc.agency_name || "STATE VETERANS AFFAIRS").toUpperCase() + " • ADMISSIONS PORTAL" }),
              el("h2", { class: "font-headline text-headline-lg", style: "margin:0; color:#ffffff;", text: "Apply for a " + sc.state_name + " Veterans' Home" }),
            ]),
            el(
              "button",
              {
                type: "button",
                id: "vc-public-start-intake",
                class: "vc-btn",
                style: "background:#ffffff; color:#002855; font-weight:700; min-height:46px; padding:10px 20px; flex-shrink:0;",
                onClick: function () { navigateTo("intake", { intakeView: "interview" }); },
              },
              [icon("record_voice_over"), el("span", { text: "Start New Veteran Application" })]
            ),
          ]),
          el("div", { class: "vc-row", style: "gap:10px; padding-top:8px; border-top:1px solid rgba(255,255,255,0.18);" }, [
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-sm",
              style: "background:rgba(255,255,255,0.16); color:#ffffff; border:1px solid rgba(255,255,255,0.28);",
              text: "Check My Application & Waitlist Status",
              onClick: function () { navigateTo("intake", { intakeView: "waitlist" }); },
            }),
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-sm",
              style: "background:rgba(255,255,255,0.16); color:#ffffff; border:1px solid rgba(255,255,255,0.28);",
              text: "Ask ValorCare",
              onClick: function () { openValorCareDrawer("family"); },
            }),
            el("span", {
              class: "vc-pill",
              style: "background:rgba(220,252,231,0.18); color:#bbf7d0;",
              text: "Daily Visiting Hours: 08:00–20:00",
            }),
          ]),
        ])
      );

      main.appendChild(
        el("section", { class: "vc-stack-sm", "aria-label": "Choose a State Veterans Home" }, [
          el("div", { class: "vc-row-between" }, [
            el("h3", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "Our " + stHomes.length + " " + (sc.homes_plural || (sc.state_name + " Veterans' Homes")) }),
            el("span", { class: "font-body text-body-sm text-muted", text: "Apply to one or multiple homes in a single application." }),
          ]),
          sc.state_code !== "IL" && (sc.eligibility_summary || sc.fee_summary)
            ? el("div", { class: "vc-card vc-grid-2", style: "gap:14px;" }, [
                el("div", { class: "vc-stack-xs" }, [
                  el("span", { class: "font-label text-label-sm text-primary", text: sc.state_name.toUpperCase() + " ELIGIBILITY & POLICY" }),
                  el("p", { class: "font-body text-body-sm text-on-surface", style: "margin:0;", text: sc.eligibility_summary }),
                  (sc.policy_highlights || []).length
                    ? el(
                        "ul",
                        { style: "margin:4px 0 0 18px; padding:0; font-size:13px; color:var(--vc-on-surface-variant);" },
                        sc.policy_highlights.map(function (hl) { return el("li", { text: hl }); })
                      )
                    : null,
                ]),
                el("div", { class: "vc-stack-xs" }, [
                  el("span", { class: "font-label text-label-sm text-primary", text: "FEES & REQUIRED APPLICATION DOCUMENTS" }),
                  el("p", { class: "font-body text-body-sm text-on-surface", style: "margin:0;", text: sc.fee_summary }),
                  (sc.required_documents || []).length
                    ? el(
                        "ul",
                        { style: "margin:4px 0 0 18px; padding:0; font-size:13px; color:var(--vc-on-surface-variant);" },
                        sc.required_documents.map(function (doc) { return el("li", { text: doc }); })
                      )
                    : null,
                ]),
              ])
            : null,
          el(
            "div",
            { class: "vc-resident-grid" },
            homes.map(function (h) {
              const carePills = (h.care_level_labels || ["Skilled Nursing"]).map(function (lbl) { return pill(lbl, "secondary"); });
              if (h.accepts_spouses) carePills.push(pill("Spouses Welcome", "success"));
              return el("article", { class: "vc-card", style: "justify-content:space-between; gap:12px;" }, [
                el("div", { class: "vc-stack-xs", style: "gap:6px;" }, [
                  el("div", { class: "vc-row-between" }, [
                    el("strong", { class: "font-title text-title-md text-on-surface", text: h.full_name }),
                    pill(h.region || "Illinois", "neutral"),
                  ]),
                  el("span", { class: "font-mono text-mono-sm text-muted", text: h.address }),
                  el("div", { class: "vc-row", style: "gap:5px;" }, carePills),
                ]),
                el(
                  "button",
                  {
                    type: "button",
                    class: "vc-btn vc-btn-outline vc-btn-sm",
                    onClick: async function () {
                      const resp = await apiPost("/api/valorcare/intake/configure", { home_id: h.id });
                      if (resp.ok && resp.data.state) state.data = resp.data.state;
                      navigateTo("intake", { intakeView: "interview" });
                    },
                  },
                  [el("span", { text: "Apply to " + h.short_name }), icon("arrow_forward")]
                ),
              ]);
            })
          ),
        ])
      );
      return;
    }

    // -----------------------------------------------------------------------
    // PROFILE VIEW A: NURSE SHIFT DESK (Quincy & LaSalle Shift Handoff Pairs)
    // -----------------------------------------------------------------------
    if (prof.role_group === "nurse") {
      const checkedIn = !!(auth && auth.checked_in);
      const urgentCnt = recs.filter((r) => r.priority === "URGENT" || r.priority === "HIGH").length;

      if (!checkedIn) {
        main.appendChild(
          el("section", { class: "vc-checkin-hero", "aria-label": "Nurse shift check-in" }, [
            el("div", { class: "vc-row-between", style: "align-items:flex-start;" }, [
              el("div", { class: "vc-stack-xs", style: "gap:4px;" }, [
                el("span", { class: "font-mono text-mono-sm", style: "color:#bfdbfe;", text: prof.home_name.toUpperCase() + " • " + prof.shift_label.toUpperCase() }),
                el("h2", { class: "font-headline text-headline-lg", style: "margin:0; color:#ffffff;", text: "Good morning, " + prof.name }),
                el("p", {
                  class: "font-body text-body-md",
                  style: "margin:0; color:#e2e8f0; max-width:680px;",
                  text: "Check in for your shift on " + prof.unit_label + " to review your top pre-rounds priorities and AI-drafted clinical recommendations before starting floor rounds.",
                }),
              ]),
              el(
                "button",
                {
                  type: "button",
                  id: "vc-shift-checkin-btn",
                  class: "vc-btn",
                  style: "background:#ffffff; color:#002855; font-weight:700; min-height:46px; padding:10px 20px; flex-shrink:0;",
                  onClick: checkInForShift,
                },
                [icon("how_to_reg"), el("span", { text: "Check In for Shift & View Priorities" })]
              ),
            ]),

            el("div", { class: "vc-row", style: "gap:10px; padding-top:6px; border-top:1px solid rgba(255,255,255,0.18);" }, [
              el("span", { class: "vc-pill", style: "background:rgba(255,255,255,0.16); color:#ffffff;", text: (scoped.residents_count || 0) + " Assigned Residents" }),
              el("span", { class: "vc-pill", style: "background:rgba(254,226,226,0.22); color:#fecaca;", text: urgentCnt + " Urgent / High Priorities Ready" }),
              el("span", { class: "vc-pill", style: "background:rgba(255,255,255,0.16); color:#ffffff;", text: (scoped.meds_due_count || 0) + " Morning Meds Due" }),
            ]),
          ])
        );
      } else {
        main.appendChild(
          el("section", { class: "vc-checkin-hero checked-in", "aria-label": "Shift checked in status" }, [
            el("div", { class: "vc-row-between" }, [
              el("div", { class: "vc-row", style: "gap:12px; align-items:center;" }, [
                el("span", { class: "vc-user-avatar " + (prof.avatar_tone || "navy"), text: prof.initials }),
                el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
                  el("div", { class: "vc-row", style: "gap:8px;" }, [
                    el("strong", { class: "font-headline text-headline-md text-on-surface", text: prof.name + " — On Duty" }),
                    pill("Checked In • " + (auth.checked_in_at || "07:42 CST"), "success", "check_circle"),
                  ]),
                  el("span", { class: "font-body text-body-sm text-muted", text: prof.home_name + " • " + prof.unit_label + " • " + prof.shift_label }),
                ]),
              ]),
              el("div", { class: "vc-row", style: "gap:8px;" }, [
                el("button", { type: "button", class: "vc-btn vc-btn-primary vc-btn-sm", text: "My Residents (" + (scoped.residents_count || 0) + ")", onClick: function () { navigateTo("census"); } }),
                el("button", { type: "button", class: "vc-btn vc-btn-outline vc-btn-sm", text: "Shift Handoff", onClick: function () { navigateTo("handoff"); } }),
                el("button", { type: "button", class: "vc-btn vc-btn-outline vc-btn-sm", text: "Med Pass (eMAR)", onClick: function () { navigateTo("emar"); } }),
                prof.handoff_partner_id
                  ? el(
                      "button",
                      {
                        type: "button",
                        class: "vc-btn vc-btn-outline vc-btn-sm",
                        style: "border-color:var(--vc-primary); color:var(--vc-primary);",
                        onClick: function () { switchLoginProfile(prof.handoff_partner_id); },
                      },
                      [icon("swap_horiz"), el("span", { text: prof.handoff_partner_label || "Switch Shift Partner" })]
                    )
                  : null,
              ]),
            ]),
          ])
        );

        renderHumanInTheLoopRecommendations(
          main,
          auth,
          prof,
          "Top Pre-Rounds Priorities — " + prof.home_short + " Unit",
          "Review AI-generated recommendations before walking the floor. Approve, modify, or decline each item."
        );
      }

      // Nurse Assigned Unit Pulse Cards (scoped to THIS nurse's home!)
      const unitHome = getHomeById(prof.home_id);
      main.appendChild(
        el("section", { class: "vc-grid-4", "aria-label": "Assigned unit snapshot" }, [
          el("div", { class: "vc-card", style: "gap:6px;" }, [
            el("span", { class: "font-label text-label-md text-muted", text: "My Assigned Residents" }),
            el("div", { class: "vc-row-between" }, [
              el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: String(scoped.residents_count || 0) }),
              pill(prof.home_short + " Unit", "secondary"),
            ]),
          ]),
          el("div", { class: "vc-card", style: "gap:6px;" }, [
            el("span", { class: "font-label text-label-md text-muted", text: "Unread Unit SBARs" }),
            el("div", { class: "vc-row-between" }, [
              el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: String(scoped.unread_sbar_count || 0) }),
              pill((scoped.unread_sbar_count || 0) > 0 ? "Review Due" : "All Signed", (scoped.unread_sbar_count || 0) > 0 ? "warning" : "success"),
            ]),
          ]),
          el("div", { class: "vc-card", style: "gap:6px;" }, [
            el("span", { class: "font-label text-label-md text-muted", text: "08:00 Meds Due" }),
            el("div", { class: "vc-row-between" }, [
              el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: String(scoped.meds_due_count || 0) }),
              pill("eMAR Open", "warning"),
            ]),
          ]),
          el("div", { class: "vc-card", style: "gap:6px;" }, [
            el("span", { class: "font-label text-label-md text-muted", text: prof.home_short + " Occupancy" }),
            el("div", { class: "vc-row-between" }, [
              el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: unitHome ? unitHome.occupied + " / " + unitHome.capacity : "—" }),
              pill(unitHome ? unitHome.staffing_pct + "% Staffed" : "Active", "success"),
            ]),
          ]),
        ])
      );

      // Quick Floor Workflows for this Nurse
      main.appendChild(
        el("section", { class: "vc-journey-grid", "aria-label": "Nursing floor workflows" }, [
          el("article", { class: "vc-journey-card" }, [
            el("div", { class: "vc-stack-sm" }, [
              el("div", { class: "vc-row-between" }, [
                el("span", { class: "vc-journey-icon primary" }, [icon("groups")]),
                pill((scoped.residents_count || 0) + " in " + prof.home_short, "secondary"),
              ]),
              el("h3", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "My Unit Residents & Bedside Vitals" }),
              el("p", {
                class: "font-body text-body-md text-muted",
                style: "margin:0;",
                text: "Open any resident card in " + prof.home_name + " to chart hands-free bedside vitals, check safety precautions, or place bilingual family updates.",
              }),
            ]),
            el("div", { class: "vc-row" }, [
              el("button", { type: "button", class: "vc-btn vc-btn-primary", text: "Open Unit Residents", onClick: function () { navigateTo("census"); } }),
              el("button", { type: "button", class: "vc-btn vc-btn-outline", text: "Shift Schedule", onClick: function () { navigateTo("schedule"); } }),
            ]),
          ]),
          el("article", { class: "vc-journey-card" }, [
            el("div", { class: "vc-stack-sm" }, [
              el("div", { class: "vc-row-between" }, [
                el("span", { class: "vc-journey-icon primary" }, [icon("mic")]),
                pill((scoped.unread_sbar_count || 0) + " SBARs • " + (scoped.meds_due_count || 0) + " Meds", "warning"),
              ]),
              el("h3", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "Voice Shift Handoff & Morning eMAR" }),
              el("p", {
                class: "font-body text-body-md text-muted",
                style: "margin:0;",
                text: "Dictate SBAR updates hands-free with automatic 24-hour medication conflict checks, then complete 5-Rights barcode verification on morning Med Pass.",
              }),
            ]),
            el("div", { class: "vc-row" }, [
              el("button", { type: "button", class: "vc-btn vc-btn-primary", text: "Open Shift Handoff", onClick: function () { navigateTo("handoff"); } }),
              el("button", { type: "button", class: "vc-btn vc-btn-outline", text: "Open Med Pass (eMAR)", onClick: function () { navigateTo("emar"); } }),
            ]),
          ]),
        ])
      );
      return;
    }

    // -----------------------------------------------------------------------
    // PROFILE VIEW B: NURSING HOME ADMIN STAFF (Patricia Hayes)
    // -----------------------------------------------------------------------
    if (prof.role_group === "admin") {
      const apps = state.data.admissions_applications || [];
      const pendingApps = apps.filter((a) => ["PACKET_SUBMITTED", "ADJUTANT_REVIEW", "ARC_CLINICAL_REVIEW"].includes(a.stage)).length;
      const bedOffers = apps.filter((a) => a.stage === "BED_OFFERED").length;
      const ss = state.data.schedule_summary || {};
      const residentDirCount = (state.data.badges && state.data.badges.census_count != null)
        ? state.data.badges.census_count
        : (state.data.residents || []).length;
      const benefitAlert = state.data.benefit_alert || null;
      const adminBillPaused = benefitAlert && benefitAlert.billing_status === "PAUSED_NOTICE_QUEUED";

      main.appendChild(
        el("section", { class: "vc-grid-4", "aria-label": "Admissions and administration metrics" }, [
          el("div", { class: "vc-card", style: "gap:6px;" }, [
            el("span", { class: "font-label text-label-md text-muted", text: "Packets Awaiting Review" }),
            el("div", { class: "vc-row-between" }, [
              el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: String(pendingApps) }),
              pill("Applications", "tertiary"),
            ]),
          ]),
          el("div", { class: "vc-card", style: "gap:6px;" }, [
            el("span", { class: "font-label text-label-md text-muted", text: "Active Bed Offers" }),
            el("div", { class: "vc-row-between" }, [
              el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: String(bedOffers) }),
              pill("48h Window", "warning"),
            ]),
          ]),
          el("div", { class: "vc-card", style: "gap:6px;" }, [
            el("span", { class: "font-label text-label-md text-muted", text: "Visits & Tours Today" }),
            el("div", { class: "vc-row-between" }, [
              el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: String(ss.total_visits || 0) }),
              pill((ss.checked_in_visits || 0) + " Checked In", "success"),
            ]),
          ]),
          el("div", { class: "vc-card", style: "gap:6px;" }, [
            el("span", { class: "font-label text-label-md text-muted", text: "Statewide Occupancy" }),
            el("div", { class: "vc-row-between" }, [
              el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: sw.occupied + " / " + sw.capacity }),
              pill(sw.occupancy_pct + "%", "secondary"),
            ]),
          ]),
        ])
      );

      renderHumanInTheLoopRecommendations(
        main,
        auth,
        prof,
        "Admissions & Home Administration Priorities",
        "AI-drafted packet checks, billing protections & tour coordination — human coordinator approval required before any action."
      );

      if (benefitAlert) {
        main.appendChild(
          el("section", { class: "vc-card", "aria-label": "VA 70% family billing protection" }, [
            el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:12px;" }, [
              el("div", { class: "vc-stack-xs", style: "flex:1; min-width:260px;" }, [
                el("div", { class: "vc-row", style: "gap:8px;" }, [
                  icon("verified_user", "text-primary"),
                  el("h3", { class: "font-title text-title-md text-on-surface", style: "margin:0;", text: "VA 70%+ Family Billing Protection — " + benefitAlert.resident_display_name }),
                  pill(adminBillPaused ? "Bill Paused ✓" : "Business Office Action", adminBillPaused ? "success" : "warning"),
                ]),
                el("p", {
                  class: "font-body text-body-md text-muted text-pretty",
                  style: "margin:0;",
                  text: "VA service-connected rating updated " + benefitAlert.prior_va_rating_pct + "% → " + benefitAlert.new_va_rating_pct + "%+ ($" + Number(benefitAlert.monthly_family_charge_usd).toLocaleString("en-US", { minimumFractionDigits: 2 }) + "/mo maintenance charge). Verify eligibility and pause family billing while queueing the bilingual Spanish notice.",
                }),
              ]),
              el("button", {
                type: "button",
                class: "vc-btn " + (adminBillPaused ? "vc-btn-success" : "vc-btn-primary"),
                disabled: Boolean(adminBillPaused),
                onClick: async function () {
                  const resp = await apiPost("/api/valorcare/executive/pause-bill", { role: "BUSINESS_OFFICE" });
                  if (resp.ok && resp.data.state) {
                    state.data = resp.data.state;
                    showToast("VA 70%+ fee exemption verified — Carmen Delgado's maintenance bill paused & Spanish notice queued.");
                    renderScreen();
                  } else {
                    showToast((resp.data && resp.data.detail) || "Unable to update billing hold.");
                  }
                },
              }, [
                icon(adminBillPaused ? "check_circle" : "pause_circle"),
                el("span", { text: adminBillPaused ? "Bill Paused & Spanish Notice Queued" : "Verify & Pause Maintenance Fee" }),
              ]),
            ]),
          ])
        );
      }

      main.appendChild(
        el("section", { class: "vc-journey-grid", "aria-label": "Administration workflows" }, [
          el("article", { class: "vc-journey-card" }, [
            el("div", { class: "vc-stack-sm" }, [
              el("div", { class: "vc-row-between" }, [
                el("span", { class: "vc-journey-icon primary" }, [icon("record_voice_over")]),
                pill("Bilingual Multi-Home", "tertiary"),
              ]),
              el("h3", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "Multi-Home Admissions & Facility Queue" }),
              el("p", {
                class: "font-body text-body-md text-muted",
                style: "margin:0;",
                text: "Run one live voice intake, auto-package applications for each chosen Illinois Veterans' Home, verify documents, and advance waitlist offers.",
              }),
            ]),
            el("div", { class: "vc-row" }, [
              el("button", { type: "button", class: "vc-btn vc-btn-primary", text: "Open Admissions Queue", onClick: function () { navigateTo("intake", { intakeView: "queue" }); } }),
              el("button", { type: "button", class: "vc-btn vc-btn-outline", text: "Start Live Intake", onClick: function () { navigateTo("intake", { intakeView: "interview" }); } }),
              el("button", { type: "button", class: "vc-btn vc-btn-outline", text: "Waitlist Tracker", onClick: function () { navigateTo("intake", { intakeView: "waitlist" }); } }),
            ]),
          ]),
          el("article", { class: "vc-journey-card" }, [
            el("div", { class: "vc-stack-sm" }, [
              el("div", { class: "vc-row-between" }, [
                el("span", { class: "vc-journey-icon success" }, [icon("calendar_month")]),
                pill("All 5 Homes", "success"),
              ]),
              el("h3", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "Resident Directory & Family Tours" }),
              el("p", {
                class: "font-body text-body-md text-muted",
                style: "margin:0;",
                text: "Look up veteran family contacts across all 5 homes and coordinate Adjutant tours, move-ins, and daily resident activities.",
              }),
            ]),
            el("div", { class: "vc-row" }, [
              el("button", { type: "button", class: "vc-btn vc-btn-primary", text: "Visits & Tours Calendar", onClick: function () { navigateTo("schedule", { scheduleTab: "visits" }); } }),
              el("button", { type: "button", class: "vc-btn vc-btn-outline", text: "Resident Directory (" + residentDirCount + ")", onClick: function () { navigateTo("census"); } }),
            ]),
          ]),
        ])
      );
      return;
    }

    // -----------------------------------------------------------------------
    // PROFILE VIEW C: VETERAN & FAMILY PORTAL (Sarah Miller & Carmen Delgado ES/EN)
    // -----------------------------------------------------------------------
    if (prof.role_group === "family") {
      const lovedOne = getResidentById(prof.family_resident_id || "miller");
      const isDelgado = prof.id === "family_delgado" || (lovedOne && lovedOne.id === "delgado");
      const isEs = (state.familyLang || prof.default_language || "en") === "es";
      const homeTitle = (prof.home_name || "Illinois Veterans' Home").toUpperCase();
      const vitalsCellStyle = "display:flex; flex-direction:column; gap:4px;";
      main.appendChild(
        el("section", { class: "vc-checkin-hero", "aria-label": "Family portal welcome" }, [
          el("div", { class: "vc-row-between", style: "align-items:flex-start; gap:12px;" }, [
            el("div", { class: "vc-stack-xs", style: "gap:4px;" }, [
              el("span", {
                class: "font-mono text-mono-sm",
                style: "color:#bfdbfe;",
                text: isEs ? homeTitle + " • PORTAL FAMILIAR PRIVADO" : homeTitle + " • PRIVACY-SCOPED FAMILY VIEW",
              }),
              el("h2", {
                class: "font-headline text-headline-lg",
                style: "margin:0; color:#ffffff;",
                text: (isEs ? "Bienvenida, " : "Welcome, ") + prof.name,
              }),
              el("p", {
                class: "font-body text-body-md",
                style: "margin:0; color:#e2e8f0; max-width:680px;",
                text: isDelgado
                  ? (isEs
                      ? "Mostrando actualizaciones privadas únicamente para su esposo, Raymond 'Ray' Delgado (LaSalle Memory Care • Hab. 214-A). Nunca se muestran registros de otros residentes ni del personal."
                      : "Showing private updates strictly for your husband, Raymond 'Ray' Delgado (LaSalle Memory Care • Rm 214-A). Other residents' records and staff data are never visible here.")
                  : "Showing private updates strictly for your father, " + (lovedOne ? residentDisplayName(lovedOne.name) + " (USMC • Rm " + lovedOne.room + ")" : "Arthur Miller") + ". Other residents' records and staff data are never visible here.",
              }),
            ]),
            el("div", { class: "vc-row", style: "gap:8px; flex-shrink:0;" }, [
              isDelgado
                ? el("button", {
                    type: "button",
                    class: "vc-btn vc-btn-sm",
                    style: "background:rgba(255,255,255,0.18); color:#ffffff; border:1px solid rgba(255,255,255,0.35);",
                    text: isEs ? "Switch to English" : "Cambiar a Español",
                    onClick: function () {
                      state.familyLang = isEs ? "en" : "es";
                      renderScreen();
                    },
                  })
                : null,
              el(
                "button",
                {
                  type: "button",
                  class: "vc-btn",
                  style: "background:#ffffff; color:#002855; font-weight:700;",
                  onClick: function () { openValorCareDrawer("family"); },
                },
                [icon("record_voice_over"), el("span", { text: isEs ? "Hablar con la Guía (Voz)" : "Ask Care Guide (Live Voice)" })]
              ),
            ]),
          ]),
        ])
      );

      if (lovedOne) {
        main.appendChild(
          el("section", { class: "vc-card vc-stack-sm", "aria-label": "Morning wellness update" }, [
            el("div", { class: "vc-row-between" }, [
              el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
                el("span", { class: "font-label text-label-md text-primary", text: isEs ? "RESUMEN DE BIENESTAR MATUTINO" : "MORNING WELLNESS SUMMARY" }),
                el("h3", {
                  class: "font-headline text-headline-md text-on-surface",
                  style: "margin:0;",
                  text: residentDisplayName(lovedOne.name) + " • " + (lovedOne.wing || "Oak Ridge Wing") + " — Rm " + lovedOne.room,
                }),
              ]),
              pill(isEs ? "Descansando Cómodamente" : "Resting Comfortably", "success"),
            ]),
            el("div", { class: "vc-grid-4", style: "gap:10px;" }, [
              el("div", { class: "vc-card-low", style: vitalsCellStyle }, [
                el("span", { class: "font-label text-label-sm text-muted", text: isEs ? "PRESIÓN ARTERIAL" : "BLOOD PRESSURE" }),
                el("strong", { class: "font-mono text-title-md text-on-surface", text: (lovedOne.vitals && lovedOne.vitals.bp) || "138/84" }),
              ]),
              el("div", { class: "vc-card-low", style: vitalsCellStyle }, [
                el("span", { class: "font-label text-label-sm text-muted", text: isEs ? "FRECUENCIA CARDÍACA" : "HEART RATE" }),
                el("strong", { class: "font-mono text-title-md text-on-surface", text: (lovedOne.vitals && lovedOne.vitals.hr) || "68 bpm" }),
              ]),
              el("div", { class: "vc-card-low", style: vitalsCellStyle }, [
                el("span", { class: "font-label text-label-sm text-muted", text: isEs ? "OXÍGENO (SpO2)" : "OXYGEN (SpO2)" }),
                el("strong", { class: "font-mono text-title-md text-on-surface", text: (lovedOne.vitals && lovedOne.vitals.spo2) || "96%" }),
              ]),
              el("div", { class: "vc-card-low", style: vitalsCellStyle }, [
                el("span", { class: "font-label text-label-sm text-muted", text: isEs ? "ENFERMERA DE TURNO" : "ON-DUTY NURSE" }),
                el("strong", { class: "font-title text-title-sm text-on-surface", text: lovedOne.primary_nurse || (isDelgado ? "Sarah Mitchell, RN" : "Maria Alvarez, RN") }),
              ]),
            ]),
            isDelgado
              ? el("div", { class: "vc-card-low vc-stack-xs", style: "border-left:4px solid var(--vc-success);" }, [
                  el("strong", {
                    class: "font-title text-title-sm text-success",
                    text: isEs ? "Protección de Cuota Familiar ($0/mes) Confirmada ✓" : "VA 70%+ Family Fee Protection ($0/month) Confirmed ✓",
                  }),
                  el("p", {
                    class: "font-body text-body-md text-on-surface",
                    style: "margin:0;",
                    text: isEs
                      ? "La calificación de discapacidad conectada al servicio de VA de Ray (70%+) exime la cuota mensual de mantenimiento ($0/mes). Resumen de llamada familiar: le encanta la sopa de pollo tibia y el café negro por la mañana."
                      : "Ray's 70%+ VA service-connected disability rating exempts the monthly maintenance fee ($0/month). Bilingual family call recap: Ray enjoys warm chicken soup and morning black coffee.",
                  }),
                ])
              : null,
            el("p", {
              class: "font-body text-body-md text-muted",
              style: "margin:0;",
              text: isEs
                ? "Horario de Visitas Diarias: 08:00–20:00 en LaSalle Veterans' Home."
                : "Today's Schedule: Physical Therapy at 10:00 (Rehab Gym) • Lunch at 12:00 (Dining Room) • Daily Visiting Hours: 08:00–20:00.",
            }),
            el("div", { class: "vc-row" }, [
              el("button", {
                type: "button",
                class: "vc-btn vc-btn-primary",
                text: isEs ? "Ver Visitas y Actividades Diarias" : "View Visits & Daily Activities",
                onClick: function () { navigateTo("schedule", { scheduleTab: "visits" }); },
              }),
            ]),
          ])
        );
      }
      return;
    }

    // -----------------------------------------------------------------------
    // PROFILE VIEW D: EXECUTIVE LEADER (Director Terry Prince — All 5 Homes)
    // -----------------------------------------------------------------------
    const homeCareBadges = (activeHome && activeHome.care_level_labels ? activeHome.care_level_labels : ["Skilled Nursing"]).map(
      function (lbl) { return pill(lbl, "secondary"); }
    );
    if (activeHome) {
      homeCareBadges.push(
        pill(
          activeHome.accepts_spouses ? "Spouses Welcome" : "Veterans & Gold Star",
          activeHome.accepts_spouses ? "success" : "neutral"
        )
      );
      if (activeHome.prince_home_status === "RENOVATING_PAUSED") {
        homeCareBadges.push(pill("Prince Home Renovating", "warning"));
      }
    }

    main.appendChild(
      el("section", { class: "vc-card", "aria-label": "Select Illinois Veterans Home" }, [
        el("div", { class: "vc-row-between" }, [
          el("h2", { class: "font-title text-title-md text-on-surface", style: "margin:0;", text: "Illinois Veterans' Homes" }),
          el("span", {
            id: "selected-home-address",
            class: "font-mono text-mono-sm text-muted",
            text: activeHome ? activeHome.address : "",
          }),
        ]),
        el(
          "div",
          { class: "vc-row", role: "group", "aria-label": "Illinois Veterans Homes" },
          homes.map(function (h) {
            const isSelected = h.id === state.activeHomeId;
            return el("button", {
              type: "button",
              class: "vc-chip" + (isSelected ? " active" : ""),
              text: h.short_name + " (" + h.occupied + "/" + h.capacity + ")",
              onClick: function () {
                state.activeHomeId = h.id;
                updateRailAndTopbar();
                renderScreen();
              },
            });
          })
        ),
        activeHome
          ? el("div", { class: "vc-home-snapshot" }, [
              el("div", { class: "vc-row", style: "gap:6px; flex:1; min-width:260px;" }, homeCareBadges),
              el(
                "button",
                {
                  type: "button",
                  class: "vc-btn vc-btn-outline vc-btn-sm",
                  onClick: async function () {
                    const resp = await apiPost("/api/valorcare/intake/configure", { home_id: activeHome.id });
                    if (resp.ok && resp.data.state) state.data = resp.data.state;
                    navigateTo("intake");
                  },
                },
                [el("span", { text: "Start Intake for " + activeHome.short_name }), icon("arrow_forward")]
              ),
            ])
          : null,
      ])
    );

    // 2. Calm 4-Metric Statewide Pulse Bar
    main.appendChild(
      el("section", { class: "vc-grid-4", "aria-label": "Statewide operational snapshot" }, [
        el("div", { class: "vc-card", style: "gap:6px;" }, [
          el("span", { class: "font-label text-label-md text-muted", text: "Statewide Occupancy" }),
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: sw.occupied + " / " + sw.capacity }),
            pill(sw.occupancy_pct + "%", "secondary"),
          ]),
        ]),
        el("div", { class: "vc-card", style: "gap:6px;" }, [
          el("span", { class: "font-label text-label-md text-muted", text: "Staff Coverage" }),
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: sw.staffing_pct + "%" }),
            pill("On Target", "success"),
          ]),
        ]),
        el("div", { class: "vc-card", style: "gap:6px;" }, [
          el("span", { class: "font-label text-label-md text-muted", text: "eMAR On-Time" }),
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: sw.emar_pct + "%" }),
            pill(sw.emar_mom_delta, "success"),
          ]),
        ]),
        el("div", { class: "vc-card", style: "gap:6px;" }, [
          el("span", { class: "font-label text-label-md text-muted", text: "Family Satisfaction" }),
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: sw.family_satisfaction }),
            pill("VA 5-Star", "tertiary"),
          ]),
        ]),
      ])
    );

    // 3. Executive AI Recommendations (Director Approval Required)
    renderHumanInTheLoopRecommendations(
      main,
      auth,
      prof,
      "Statewide Executive Briefing & AI Recommendations",
      "Cross-facility occupancy, float staffing & VA survey priorities — Director authorization required for every decision."
    );

    // 4. Clean 2x2 Care & Operations Quick Launch
    main.appendChild(
      el("section", { class: "vc-journey-grid", "aria-label": "Start a care or operations workflow" }, [
        el("article", { class: "vc-journey-card" }, [
          el("div", { class: "vc-stack-sm" }, [
            el("div", { class: "vc-row-between" }, [
              el("span", { class: "vc-journey-icon tertiary" }, [icon("analytics")]),
              pill("5 Homes Live", "secondary"),
            ]),
            el("h3", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "Statewide 5-Home Overview" }),
            el("p", {
              class: "font-body text-body-md text-muted text-pretty",
              style: "margin:0;",
              text: "Monitor occupancy against the 90% per-diem goal, nursing coverage, survey readiness, and VA 70%+ family billing protection.",
            }),
          ]),
          el("div", { class: "vc-row" }, [
            el("button", { type: "button", class: "vc-btn vc-btn-primary", text: "Open Executive Dashboard", onClick: function () { navigateTo("executive"); } }),
            el("button", { type: "button", class: "vc-btn vc-btn-outline", text: "5-Home Schedule", onClick: function () { navigateTo("schedule", { scheduleHomeFilter: "all" }); } }),
          ]),
        ]),
        el("article", { class: "vc-journey-card" }, [
          el("div", { class: "vc-stack-sm" }, [
            el("div", { class: "vc-row-between" }, [
              el("span", { class: "vc-journey-icon primary" }, [icon("record_voice_over")]),
              pill((badges.pending_admissions_count || 0) + " In Queue", "tertiary"),
            ]),
            el("h3", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "Multi-Home Admissions & Residents" }),
            el("p", {
              class: "font-body text-body-md text-muted text-pretty",
              style: "margin:0;",
              text: "Review statewide veteran intake packets, waitlist volumes, resident directory profiles, and family satisfaction across all 5 homes.",
            }),
          ]),
          el("div", { class: "vc-row" }, [
            el("button", { type: "button", class: "vc-btn vc-btn-primary", text: "Admissions & Queue", onClick: function () { navigateTo("intake", { intakeView: "queue" }); } }),
            el("button", { type: "button", class: "vc-btn vc-btn-outline", text: "All Residents (13)", onClick: function () { navigateTo("census"); } }),
          ]),
        ]),
      ])
    );
  }

  // =========================================================================
  // SCREEN 2: Veteran Intake — Two-Way Bilingual Conversation + Live Extraction
  // =========================================================================
  function renderIntakeScreen(main) {
    const staging = state.data.intake_staging;
    const homes = state.data.homes;
    const overlay = state.data.overlay;
    const assets = state.data.discharge_assets;
    const allApps = state.data.admissions_applications || [];
    const activeQueueCount = allApps.filter(function (a) {
      return a.stage !== "WITHDRAWN_ADMITTED_ELSEWHERE" && a.stage !== "WITHDRAWN_BY_APPLICANT" && a.stage !== "ADMITTED";
    }).length;

    const prof = getActiveProfile();
    const isPublicOrFamily = prof.role_group === "public" || prof.role_group === "family";
    if (isPublicOrFamily && state.intakeView !== "interview" && state.intakeView !== "waitlist") {
      state.intakeView = "interview";
    }

    // Clean tab bar: Public/Family sees New Application + Waitlist Tracker; Staff also sees Home Admissions Queue & Transfer Check
    const intakeTabButtons = [
      el(
        "button",
        {
          type: "button",
          role: "tab",
          class: "vc-seg-tab",
          "aria-selected": String(state.intakeView === "interview"),
          onClick: function () { state.intakeView = "interview"; renderScreen(); },
        },
        [icon("record_voice_over"), el("span", { text: "New Application Interview" })]
      ),
    ];
    if (!isPublicOrFamily) {
      intakeTabButtons.push(
        el(
          "button",
          {
            type: "button",
            role: "tab",
            class: "vc-seg-tab",
            "aria-selected": String(state.intakeView === "queue"),
            onClick: function () { state.intakeView = "queue"; renderScreen(); },
          },
          [icon("fact_check"), el("span", { text: "Home Admissions Queue (" + activeQueueCount + ")" })]
        )
      );
    }
    intakeTabButtons.push(
      el(
        "button",
        {
          type: "button",
          role: "tab",
          class: "vc-seg-tab",
          "aria-selected": String(state.intakeView === "waitlist"),
          onClick: function () { state.intakeView = "waitlist"; renderScreen(); },
        },
        [icon("hourglass_top"), el("span", { text: "Veteran Waitlist & Tracker" })]
      )
    );
    if (!isPublicOrFamily) {
      intakeTabButtons.push(
        el(
          "button",
          {
            type: "button",
            role: "tab",
            class: "vc-seg-tab",
            "aria-selected": String(state.intakeView === "transfer"),
            onClick: function () { state.intakeView = "transfer"; renderScreen(); },
          },
          [icon("document_scanner"), el("span", { text: "Transfer Safety Check" })]
        )
      );
    }

    main.appendChild(
      el("div", { class: "vc-row-between" }, [
        el("div", { class: "vc-seg-tabs", role: "tablist" }, intakeTabButtons),
        pill("Multi-Home Application Ready", "success", "verified_user"),
      ])
    );

    if (state.intakeView === "queue") {
      renderAdmissionsQueueView(main);
      if (state.selectedApplicationPacketId) {
        const picked = allApps.find(function (a) { return a.id === state.selectedApplicationPacketId; });
        if (picked) renderApplicationPacketModal(main, picked);
      }
      return;
    }

    if (state.intakeView === "waitlist") {
      renderVeteranWaitlistTracker(main);
      if (state.selectedApplicationPacketId) {
        const picked = allApps.find(function (a) { return a.id === state.selectedApplicationPacketId; });
        if (picked) renderApplicationPacketModal(main, picked);
      }
      return;
    }

    if (state.intakeView === "transfer") {
      renderTransferSafetyReview(main, overlay, assets);
      return;
    }

    // ---- VIEW A: ULTRA-CLEAN SINGLE-STAGE MULTI-HOME ADMISSION INTERVIEW ----
    const turns = staging.conversation_turns || [];
    const mediaList = staging.uploaded_media || [];
    const form26 = staging.idva_form_2026 || {};
    const reqDocs = form26.required_docs || {};
    const doneMilestones = new Set(staging.milestones_completed || []);
    const rulesEval = staging.rules_evaluation || {};
    const multiEval = staging.multi_home_evaluation || {};
    const perHomeFit = multiEval.per_home_fit || {};
    const wlSummary = state.data.home_waitlist_summary || {};
    const selectedHomes = Array.isArray(staging.selected_homes) && staging.selected_homes.length
      ? staging.selected_homes
      : [staging.home_id || "quincy"];
    const nextPromptObj = rulesEval.next_prompt || null;
    const scriptedTotal = (staging.scripted_next_turns || []).length;
    const scriptedRemaining = Math.max(scriptedTotal - Number(staging.conversation_step || 0), 0);
    const hasCapturedInfo = turns.length > 0 || mediaList.length > 0 || !!staging.submitted_multi_home;
    const applicantType = staging.applicant_type || "veteran";
    const careLevelCode = staging.care_level_code || "skilled_nursing";
    const selectedHome = getHomeById(staging.home_id);

    async function configureIntake(patch) {
      const resp = await apiPost("/api/valorcare/intake/configure", patch);
      if (resp.ok && resp.data.state) {
        state.data = resp.data.state;
        if (patch.home_id) state.activeHomeId = patch.home_id;
        else if (patch.selected_homes && patch.selected_homes.length) state.activeHomeId = patch.selected_homes[0];
        updateRailAndTopbar();
        renderScreen();
      }
    }

    function toggleHomeSelection(homeId) {
      const fit = perHomeFit[homeId];
      if (fit && !fit.eligible) {
        showToast(fit.short_name + ": " + fit.reason);
        configureIntake({ home_id: homeId });
        return;
      }
      const next = selectedHomes.slice();
      const idx = next.indexOf(homeId);
      if (idx >= 0) {
        if (next.length === 1) {
          showToast("Keep at least one Illinois Veterans' Home selected.");
          return;
        }
        next.splice(idx, 1);
      } else {
        next.push(homeId);
      }
      configureIntake({ selected_homes: next, language: state.intakeLanguage });
    }

    const multiHomeStrip = el("div", { class: "vc-multihome-strip", "aria-label": "Select Illinois Veterans Homes to apply to" }, [
      el("div", { class: "vc-row-between", style: "align-items:flex-start;" }, [
        el("div", { class: "vc-stack-xs", style: "gap:1px; flex:1; min-width:260px;" }, [
          el("span", { class: "font-label text-label-md text-on-surface", text: "Apply to One or Multiple Illinois Veterans' Homes" }),
          el("span", { class: "font-body text-body-md text-muted", style: "font-size:12px;", text: "Answer the questions once — your completed application packet is automatically prepared and sent to each Illinois Veterans' Home you choose." }),
        ]),
        pill(selectedHomes.length + (selectedHomes.length === 1 ? " Home Selected" : " Homes Selected"), "primary", "send"),
      ]),
      el(
        "div",
        { class: "vc-home-toggle-row" },
        homes.map(function (h) {
          const isPicked = selectedHomes.indexOf(h.id) >= 0;
          const fit = perHomeFit[h.id] || { eligible: true, reason: "" };
          const hWl = wlSummary[h.id] || {};
          const carePool = (hWl.by_care_level || {})[careLevelCode];
          const capacity = Number(h.capacity || 0);
          const occupied = Number(h.occupied || 0);
          const bedsOpen = h.beds_open !== undefined && h.beds_open !== null
            ? Number(h.beds_open)
            : Math.max(capacity - occupied, 0);
          const occPct = capacity > 0 ? Math.round((occupied / capacity) * 100) : 0;
          const waitlistCount = carePool
            ? Number(carePool.total_waitlisted || 0)
            : Number(hWl.total_waitlisted || h.waitlisted || 0);
          const ineligReason = applicantType === "spouse"
            ? "Veterans & Gold Star only"
            : careLevelCode === "independent_living"
              ? "No Independent Living"
              : "No Memory Care unit";

          const cardChildren = [
            el("div", { class: "vc-home-toggle-top" }, [
              el("span", { class: "font-label text-label-md", text: h.short_name.replace(" Home", "") }),
              icon(!fit.eligible ? "lock" : isPicked ? "check_circle" : "add_circle_outline"),
            ]),
            el("div", { class: "vc-home-toggle-metrics", "aria-label": "Facility bed availability, occupancy, and waitlist" }, [
              el("div", { class: "vc-home-metric" }, [
                el("span", { class: "vc-home-metric-label", text: "Available" }),
                el("span", { class: "vc-home-metric-val font-mono" + (bedsOpen > 0 ? " is-open" : ""), text: String(bedsOpen) }),
              ]),
              el("div", { class: "vc-home-metric" }, [
                el("span", { class: "vc-home-metric-label", text: "Occupancy" }),
                el("span", { class: "vc-home-metric-val font-mono", text: occPct + "%" }),
              ]),
              el("div", { class: "vc-home-metric" }, [
                el("span", { class: "vc-home-metric-label", text: "Waitlist" }),
                el("span", { class: "vc-home-metric-val font-mono", text: String(waitlistCount) }),
              ]),
            ]),
            el("div", { class: "vc-home-occ-track", "aria-hidden": "true" }, [
              el("div", { class: "vc-home-occ-fill", style: "width:" + Math.min(Math.max(occPct, 0), 100) + "%;" }),
            ]),
            el("span", {
              class: "font-mono text-mono-sm text-muted",
              style: "font-size:10.5px;",
              text: !fit.eligible
                ? ineligReason + " • " + occupied + "/" + capacity + " beds"
                : occupied + "/" + capacity + " occupied • " + bedsOpen + " open",
            }),
          ];

          return el(
            "button",
            {
              type: "button",
              class: "vc-home-toggle" + (isPicked ? " selected" : "") + (!fit.eligible ? " ineligible" : ""),
              "aria-pressed": String(isPicked),
              title: fit.reason || h.full_name,
              onClick: function () { toggleHomeSelection(h.id); },
            },
            cardChildren
          );
        })
      ),
    ]);

    const applicantSelect = el(
      "select",
      {
        id: "intake-applicant-type",
        name: "applicant_type",
        class: "vc-select",
        style: "width:auto; min-height:38px; padding:4px 10px;",
        "aria-label": "Applicant category",
        onChange: function (e) {
          configureIntake({ applicant_type: e.target.value });
        },
      },
      [
        el("option", { value: "veteran", selected: applicantType === "veteran", text: "Applicant: Veteran" }),
        el("option", { value: "spouse", selected: applicantType === "spouse", text: "Applicant: Spouse / Widow(er)" }),
        el("option", { value: "gold_star_parent", selected: applicantType === "gold_star_parent", text: "Applicant: Gold Star Family" }),
      ]
    );

    const careOptions = [
      el("option", { value: "skilled_nursing", selected: careLevelCode === "skilled_nursing", text: "Care: Skilled Nursing" }),
      el("option", { value: "memory_care", selected: careLevelCode === "memory_care", text: "Care: Memory Care" }),
      el("option", { value: "independent_living", selected: careLevelCode === "independent_living", text: "Care: Independent Living" }),
    ];
    if (staging.home_id === "manteno" || careLevelCode === "prince_home") {
      careOptions.push(
        el("option", { value: "prince_home", selected: careLevelCode === "prince_home", text: "Program: Prince Home (Manteno)" })
      );
    }
    const careSelect = el(
      "select",
      {
        id: "intake-care-level",
        name: "care_level",
        class: "vc-select",
        style: "width:auto; min-height:38px; padding:4px 10px;",
        "aria-label": "Care level",
        onChange: function (e) {
          configureIntake({ care_level: e.target.value });
        },
      },
      careOptions
    );

    const langSelect = el(
      "select",
      {
        id: "intake-language",
        name: "intake_language",
        class: "vc-select tertiary-select",
        style: "width:auto; min-height:40px; padding:4px 10px;",
        "aria-label": "Conversation language",
        onChange: function (e) {
          state.intakeLanguage = e.target.value;
          configureIntake({ language: e.target.value });
        },
      },
      [
        el("option", { value: "es", selected: state.intakeLanguage === "es", text: "Español ⇄ EN" }),
        el("option", { value: "en", selected: state.intakeLanguage === "en", text: "English" }),
        el("option", { value: "pl", selected: state.intakeLanguage === "pl", text: "Polski ⇄ EN" }),
        el("option", { value: "tl", selected: state.intakeLanguage === "tl", text: "Tagalog ⇄ EN" }),
        el("option", { value: "zh", selected: state.intakeLanguage === "zh", text: "中文 ⇄ EN" }),
      ]
    );

    function endTwoWayInterview() {
      intakeMicPausedForTurn = true;
      clearHandsFreeTimers();
      stopLiveMic();
      stopSpeaking();
      state.intakeSessionActive = false;
      state.intakeSpeaking = false;
      state.intakeListening = false;
      state.intakeAutoPlaying = false;
      state.intakeLiveTranscript = "";
      state.intakeSpokenPreview = "";
      renderScreen();
    }

    function scrollConvoToBottom() {
      const feed = document.getElementById("vc-convo-feed");
      if (feed) feed.scrollTop = feed.scrollHeight;
    }

    async function speakGuideReplyAndContinue(replyTurn, continueListening) {
      if (!replyTurn) {
        if (continueListening && state.intakeSessionActive) listenForNextTurn();
        return;
      }
      const speakText = replyTurn.speak_text || replyTurn.translated_text || replyTurn.spoken_text || "";
      const speakLang = replyTurn.speak_lang || state.intakeLanguage || "en";
      if (state.intakeVoiceAudioEnabled && speakText) {
        intakeMicPausedForTurn = true;
        stopLiveMic();
        state.intakeSpeaking = true;
        state.intakeListening = false;
        state.intakeSpokenPreview = speakText;
        renderScreen();
        scrollConvoToBottom();
        await speakUtteranceAsync(speakText, speakLang);
        state.intakeSpeaking = false;
        state.intakeSpokenPreview = "";
      }
      renderScreen();
      scrollConvoToBottom();
      // Keep the hands-free voice channel continuously open until the user explicitly terminates it!
      if (continueListening && state.intakeSessionActive) {
        listenForNextTurn();
      }
    }

    async function submitTurn(text, forcedSpeaker, continueLoop) {
      unlockVoicePlayback();
      const autoRespond = forcedSpeaker !== "staff";
      intakeMicPausedForTurn = true;
      clearHandsFreeTimers();
      stopLiveMic();
      state.intakeListening = false;
      const resp = await apiPost("/api/valorcare/intake/turn", {
        speaker: forcedSpeaker || "auto",
        text: text,
        language: state.intakeLanguage,
        home_id: staging.home_id,
        auto_respond: autoRespond,
      });
      if (resp.ok && resp.data.state) {
        state.data = resp.data.state;
        state.intakeLiveTranscript = "";
        renderScreen();
        scrollConvoToBottom();
        if (resp.data.assistant_reply) {
          await speakGuideReplyAndContinue(resp.data.assistant_reply, !!continueLoop);
        } else if (continueLoop && state.intakeSessionActive) {
          listenForNextTurn();
        }
      } else if (continueLoop && state.intakeSessionActive) {
        listenForNextTurn();
      }
    }

    function listenForNextTurn() {
      if (!state.intakeSessionActive) return;
      clearHandsFreeTimers();
      stopSpeaking();
      intakeMicPausedForTurn = false;
      state.intakeSpeaking = false;
      state.intakeListening = true;
      state.intakeLiveTranscript = "";
      renderScreen();

      let latestHeard = "";
      const commitHeardTurn = function () {
        const clean = latestHeard.trim();
        if (!clean || !state.intakeSessionActive || intakeMicPausedForTurn) return;
        intakeMicPausedForTurn = true;
        clearHandsFreeTimers();
        stopLiveMic();
        state.intakeListening = false;
        state.intakeLiveTranscript = "";
        submitTurn(clean, "family", true);
      };

      const micLang = state.intakeLanguage === "en" ? "en" : state.intakeLanguage;
      const started = startLiveMic(
        micLang,
        function (liveText) {
          latestHeard = liveText || "";
          state.intakeLiveTranscript = latestHeard;
          const preview = document.getElementById("intake-live-preview");
          if (preview) {
            preview.textContent = latestHeard
              ? '"' + latestHeard + '"'
              : "Live voice call open — speak naturally, pause when done…";
          }
          // Hands-free auto-commit after 1.6s of natural pause (no clicking Send needed!)
          if (intakeSilenceTimer) clearTimeout(intakeSilenceTimer);
          if (latestHeard.trim().length > 0) {
            intakeSilenceTimer = setTimeout(commitHeardTurn, 1600);
          }
        },
        function (finalText, errCode) {
          if (intakeMicPausedForTurn || !state.intakeSessionActive) return;
          if (errCode === "not-allowed" || errCode === "service-not-allowed" || errCode === "audio-capture") {
            state.intakeSessionActive = false;
            state.intakeListening = false;
            renderScreen();
            return;
          }
          const cleanText = (finalText || latestHeard || "").trim();
          if (cleanText) {
            latestHeard = cleanText;
            commitHeardTurn();
            return;
          }
          // Browser timed out on silence — silently reopen mic so the call stays continuously open!
          intakeMicReconnectTimer = setTimeout(function () {
            if (state.intakeSessionActive && !state.intakeSpeaking && !intakeMicPausedForTurn) {
              listenForNextTurn();
            }
          }, 250);
        },
        "He is Hector R. Navarro, honorable U.S. Army Vietnam veteran, Illinois resident over 20 years, applying to Quincy, LaSalle, and Manteno.",
        { continuous: true, keepOpen: true }
      );
      if (!started) {
        state.intakeSessionActive = false;
        state.intakeListening = false;
        renderScreen();
      }
    }

    async function startOrToggleTwoWayInterview() {
      unlockVoicePlayback();
      // If a live voice call is already open, clicking the primary button terminates it cleanly
      if (state.intakeSessionActive) {
        endTwoWayInterview();
        return;
      }
      // Start a brand-new always-open live two-way voice call: Guide greets & speaks aloud, then keeps mic open!
      stopLiveMic();
      stopSpeaking();
      intakeMicPausedForTurn = true;
      state.intakeAutoPlaying = false;
      state.intakeSessionActive = true;
      state.intakeSpeaking = true;
      state.intakeListening = false;
      state.intakeSpokenPreview = "Starting Care & Admissions Voice Guide…";
      renderScreen();

      const resp = await apiPost("/api/valorcare/intake/turn", {
        start_session: true,
        language: state.intakeLanguage,
        home_id: staging.home_id,
      });
      if (resp.ok && resp.data.state) {
        state.data = resp.data.state;
        renderScreen();
        scrollConvoToBottom();
        await speakGuideReplyAndContinue(resp.data.assistant_reply || resp.data.turn, true);
      } else {
        state.intakeSpeaking = false;
        listenForNextTurn();
      }
    }

    async function playSeamlessDemoExchange() {
      unlockVoicePlayback();
      if (state.intakeAutoPlaying) {
        endTwoWayInterview();
        return;
      }
      stopLiveMic();
      stopSpeaking();
      state.intakeSessionActive = false;
      state.intakeAutoPlaying = true;
      renderScreen();
      for (let step = 0; step < scriptedTotal; step += 1) {
        if (!state.intakeAutoPlaying) break;
        const resp = await apiPost("/api/valorcare/intake/turn", {
          advance_script: true,
          language: state.intakeLanguage,
          home_id: staging.home_id,
        });
        if (!resp.ok || !resp.data.state || !resp.data.turn) break;
        state.data = resp.data.state;
        const turn = resp.data.turn;
        const isStaffTurn = turn.speaker === "staff" || turn.speaker === "nurse" || turn.speaker === "guide";
        const spokenText = isStaffTurn
          ? turn.translated_text || turn.spoken_text
          : turn.spoken_text;
        const speakLang = state.intakeLanguage || "en";
        state.intakeSpeaking = isStaffTurn;
        state.intakeSpokenPreview = spokenText;
        renderScreen();
        scrollConvoToBottom();
        if (state.intakeVoiceAudioEnabled) {
          await speakUtteranceAsync(spokenText, speakLang);
        } else {
          await new Promise(function (resolve) { setTimeout(resolve, 1100); });
        }
        state.intakeSpeaking = false;
        if (!state.intakeAutoPlaying) break;
        if (resp.data.remaining_scripted > 0) {
          await new Promise(function (resolve) { setTimeout(resolve, 350); });
        }
      }
      state.intakeAutoPlaying = false;
      state.intakeSpeaking = false;
      state.intakeSpokenPreview = "";
      renderScreen();
    }

    async function attachRequiredDoc(filename, docCategory, summary) {
      const resp = await apiPost("/api/valorcare/intake/media", {
        filename: filename,
        media_type: "pdf",
        meta_summary: summary,
        doc_category: docCategory,
      });
      if (resp.ok && resp.data.state) {
        state.data = resp.data.state;
        showToast(filename + " scanned and linked to the 2026 IDVA Application.");
        renderScreen();
      }
    }

    const isMicOn = state.intakeListening || state.intakeAutoPlaying;
    const isGuideSpeaking = state.intakeSpeaking;
    const customInput = el("input", {
      id: "intake-turn-input",
      name: "intake_turn_input",
      type: "text",
      class: "vc-input",
      style: "flex:1; min-height:44px;",
      placeholder: "Or type a question or answer here…",
    });
    const sendTypedTurn = function () {
      const txt = customInput.value.trim();
      if (!txt) return;
      customInput.value = "";
      submitTurn(txt, "family", state.intakeSessionActive);
    };
    customInput.addEventListener("keydown", function (e) {
      if (e.key === "Enter") sendTypedTurn();
    });

    const filePicker = el("input", {
      type: "file",
      hidden: true,
      id: "vc-intake-file-picker",
      accept: ".pdf,.png,.jpg,.jpeg,.webp,.txt,.docx",
      onChange: async function (e) {
        const f = e.target.files && e.target.files[0];
        if (!f) return;
        const cat = state.intakePendingUploadCategory || "";
        const repId = state.intakeReplaceMediaId || "";
        state.intakePendingUploadCategory = "";
        state.intakeReplaceMediaId = "";
        state.intakeUploading = true;
        renderScreen();
        try {
          const fd = new FormData();
          fd.append("file", f);
          if (cat) fd.append("doc_category", cat);
          if (repId) fd.append("replace_media_id", repId);
          const res = await fetch("/api/valorcare/intake/upload", { method: "POST", body: fd });
          const payload = await res.json();
          state.intakeUploading = false;
          if (res.ok && payload.state) {
            state.data = payload.state;
            const verNum = (payload.item && payload.item.version) || 1;
            const extSummary =
              payload.replaced
                ? "Replaced with v" + verNum + " (" + f.name + ") — " + ((payload.extracted && payload.extracted.document_summary) || "re-extracted into packet")
                : ((payload.extracted && payload.extracted.document_summary) || ("Extracted & attached " + f.name));
            showToast(extSummary);
            updateRailAndTopbar();
            renderScreen();
          } else {
            showToast((payload && payload.detail) || "Unable to process uploaded document.");
            renderScreen();
          }
        } catch (_err) {
          state.intakeUploading = false;
          showToast("Upload failed. Please check the file and try again.");
          renderScreen();
        }
      },
    });

    function openDocFilePicker(category, replaceId) {
      state.intakePendingUploadCategory = category || "";
      state.intakeReplaceMediaId = replaceId || "";
      filePicker.value = "";
      filePicker.click();
    }

    async function deleteUploadedDoc(mediaId, filename) {
      if (!mediaId) return;
      try {
        const res = await fetch("/api/valorcare/intake/media/" + encodeURIComponent(mediaId), {
          method: "DELETE",
        });
        const payload = await res.json();
        if (res.ok && payload.state) {
          state.data = payload.state;
          showToast("Deleted " + (filename || "document") + " from admission packet.");
          updateRailAndTopbar();
          renderScreen();
        } else {
          showToast((payload && payload.detail) || "Unable to delete uploaded document.");
        }
      } catch (_err) {
        showToast("Unable to delete document right now.");
      }
    }

    // Slim 5-milestone progress strip mapped directly to the official 8-page 2026 IDVA Application & Health Questionnaire
    const milestonesDef = [
      { id: "eligibility", label: "1. Eligibility & Service" },
      { id: "family_care", label: "2. Family & Care Level" },
      { id: "benefits_directives", label: "3. Benefits & Directives" },
      { id: "health_adls", label: "4. Health, ADLs & Safety" },
      { id: "packet_docs", label: "5. Required Packet Docs" },
    ];
    const milestoneStrip = el(
      "div",
      { class: "vc-milestone-bar", "aria-label": "2026 IDVA Application progress" },
      milestonesDef.map(function (m) {
        const isDone = doneMilestones.has(m.id);
        return el("span", { class: "vc-milestone-pill" + (isDone ? " done" : "") }, [
          icon(isDone ? "check_circle" : "radio_button_unchecked"),
          el("span", { text: m.label }),
        ]);
      })
    );

    // Subtle 1-line guided prompt coach (hidden during an active hands-free voice call to keep the stage calm)
    const coachBar = !state.intakeSessionActive && nextPromptObj
      ? el("div", { class: "vc-coach-bar" }, [
          el("div", { class: "vc-stack-xs", style: "flex:1; min-width:220px;" }, [
            el("span", { class: "font-label text-label-sm text-primary", text: "NEXT GUIDED TOPIC • " + nextPromptObj.label.toUpperCase() }),
            el("span", { class: "font-body text-body-md text-on-surface", text: '"' + nextPromptObj.prompt + '"' }),
          ]),
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-secondary vc-btn-sm",
            text: "Ask This",
            onClick: function () {
              unlockVoicePlayback();
              speakUtterance(nextPromptObj.prompt, "en");
              submitTurn(nextPromptObj.prompt, "staff", false);
            },
          }),
        ])
      : null;

    // Live Extracted Key Facts Board (replaces scrolling chat transcript during voice interview!)
    const liveFacts = staging.live_extracted_facts || [];
    const optionalTranscriptDrawer =
      state.intakeShowTranscript && turns.length > 0
        ? el(
            "div",
            { class: "vc-convo-feed", id: "vc-convo-feed", style: "margin-top:8px;" },
            turns.map(function (t) {
              const isStaff = t.speaker === "staff" || t.speaker === "nurse" || t.speaker === "guide";
              const replayText = t.speak_text || t.translated_text || t.spoken_text;
              const replayLang = t.speak_lang || state.intakeLanguage || "en";
              return el("div", { class: "vc-bubble " + (isStaff ? "nurse" : "family") }, [
                el("div", { class: "vc-row-between" }, [
                  el("span", {
                    class: "font-label text-label-sm " + (isStaff ? "text-primary" : "text-secondary"),
                    text: t.speaker_label,
                  }),
                  el("div", { class: "vc-row", style: "gap:6px;" }, [
                    isStaff
                      ? el("button", {
                          type: "button",
                          class: "vc-btn vc-btn-outline vc-btn-sm",
                          style: "min-height:26px; padding:2px 8px; font-size:11px;",
                          title: "Play spoken prompt aloud",
                          onClick: function () {
                            unlockVoicePlayback();
                            speakUtterance(replayText, replayLang);
                          },
                        }, [icon("volume_up"), el("span", { text: "Listen" })])
                      : null,
                    el("span", { class: "font-mono text-mono-sm text-muted", text: t.time }),
                  ]),
                ]),
                el("p", { class: "font-body text-body-md text-on-surface text-pretty", style: "margin:0;", text: '"' + t.spoken_text + '"' }),
                t.translated_text
                  ? el("div", { class: "vc-bubble-tr" }, [
                      el("strong", { text: isStaff ? "Translated: " : "English Translation: " }),
                      '"' + t.translated_text + '"',
                    ])
                  : null,
              ]);
            })
          )
        : null;

    const vaEnrichInline = staging.va_live_enrichment || null;
    const vaDiscInline = Array.isArray(staging.va_discrepancies) ? staging.va_discrepancies : [];
    const vaInlineBanner = vaEnrichInline
      ? vaDiscInline.length > 0
        ? el(
            "div",
            {
              class: "vc-stack-xs",
              role: "alert",
              style:
                "padding:12px 14px; border-radius:12px; background:rgba(180,83,9,0.08); border:2px solid var(--vc-warning, #b45309);",
            },
            [
              el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:8px;" }, [
                el("div", { class: "vc-row", style: "gap:8px; align-items:center;" }, [
                  icon("warning", "text-warning"),
                  el("strong", { text: "Federal VA Validation Alert — Review Before Submitting" }),
                ]),
                pill(vaDiscInline.length + " Mismatch(es) Detected", "warning"),
              ]),
            ].concat(
              vaDiscInline.map(function (d) {
                return el(
                  "div",
                  {
                    class: "vc-stack-xs",
                    style: "padding:8px 10px; border-radius:8px; background:rgba(255,255,255,0.75); border:1px solid rgba(180,83,9,0.28);",
                  },
                  [
                    el("div", { class: "vc-row-between", style: "gap:8px; flex-wrap:wrap;" }, [
                      el("strong", { text: d.field }),
                      pill("Spoken: " + d.spoken + " • Federal VA: " + d.va_record, "warning", "warning"),
                    ]),
                    el("span", { class: "font-body text-body-md", style: "font-size:12.5px;", text: d.message }),
                  ]
                );
              })
            )
          )
        : el(
            "div",
            {
              class: "vc-row-between",
              style:
                "padding:9px 12px; border-radius:10px; background:rgba(21,128,61,0.07); border:1px solid rgba(21,128,61,0.3); flex-wrap:wrap; gap:8px;",
            },
            [
              el("div", { class: "vc-row", style: "gap:8px; align-items:center; flex-wrap:wrap;" }, [
                icon("verified_user", "text-success"),
                el("strong", { style: "font-size:13px;", text: "Verified Against Federal VA Records" }),
                pill("Title 38: " + (vaEnrichInline.confirmation_status || "CONFIRMED"), "success"),
                vaEnrichInline.service_history && vaEnrichInline.service_history.summary
                  ? pill(vaEnrichInline.service_history.summary, "primary")
                  : null,
                vaEnrichInline.combined_disability_rating !== null && vaEnrichInline.combined_disability_rating !== undefined
                  ? pill("VA Rating: " + vaEnrichInline.combined_disability_rating + "%", vaEnrichInline.combined_disability_rating >= 70 ? "success" : "primary")
                  : null,
              ]),
            ]
          )
      : null;

    const convoContent =
      liveFacts.length === 0
        ? el(
            "div",
            {
              class: "vc-card-low",
              style: "padding:28px 24px; text-align:center; display:flex; flex-direction:column; align-items:center; gap:8px;",
            },
            [
              icon("fact_check", "text-primary"),
              el("span", { class: "font-title text-title-md text-on-surface", text: "Key Facts Extracted Live From Voice & Documents" }),
              el("p", {
                class: "font-body text-body-md text-muted text-pretty",
                style: "margin:0; max-width:560px;",
                text: "Upload a DD-214, H&P, or POA below — or click Start Live Two-Way Interview — and verified eligibility, medications, allergies, and representative facts appear here automatically.",
              }),
            ]
          )
        : el("div", { class: "vc-facts-stage", "aria-label": "Key facts extracted from voice interview" }, [
            el("div", { class: "vc-row-between" }, [
              el("div", { class: "vc-row", style: "gap:8px;" }, [
                icon("fact_check", "text-primary"),
                el("span", { class: "font-title text-title-md text-on-surface", text: "Key Facts Extracted Live" }),
                pill(liveFacts.length + " Captured", vaDiscInline.length > 0 ? "warning" : "success"),
              ]),
              turns.length > 0
                ? el("button", {
                    type: "button",
                    class: "vc-btn vc-btn-outline vc-btn-sm",
                    style: "min-height:32px; padding:3px 10px;",
                    text: state.intakeShowTranscript ? "Hide Transcript" : "View Transcript",
                    onClick: function () {
                      state.intakeShowTranscript = !state.intakeShowTranscript;
                      renderScreen();
                    },
                  })
                : null,
            ]),
            vaInlineBanner,
            el(
              "div",
              { class: "vc-facts-grid" },
              liveFacts.map(function (fact) {
                const tone = fact.tone || "success";
                const iconTone =
                  tone === "error" ? "text-error" : tone === "warning" ? "text-warning" : tone === "secondary" ? "text-primary" : "text-success";
                const statusIcon = tone === "error" ? "error" : tone === "warning" ? "warning" : "check_circle";
                return el("div", { class: "vc-fact-card " + tone }, [
                  el("div", { class: "vc-fact-head" }, [
                    el("div", { class: "vc-row", style: "gap:6px;" }, [
                      icon(fact.icon || "check_circle", iconTone),
                      el("span", { class: "font-label text-label-sm " + iconTone, text: fact.label.toUpperCase() }),
                    ]),
                    icon(statusIcon, iconTone),
                  ]),
                  el("span", { class: "font-title text-title-md text-on-surface", text: fact.value }),
                  fact.detail
                    ? el("span", { class: "font-body text-body-md text-muted", style: "font-size:12px; line-height:17px;", text: fact.detail })
                    : null,
                ]);
              })
            ),
            optionalTranscriptDrawer,
          ]);

    // Live Home & Statewide Eligibility Rule Banner (clean 1-line when aligned; actionable card when redirect/exclusion)
    const ruleStatus = rulesEval.status || "ELIGIBLE";
    const isRuleAlert = ruleStatus !== "ELIGIBLE";
    const ruleTone = ruleStatus === "EXCLUDED" ? "error" : isRuleAlert ? "warning" : "success";
    const suggestedHomes = rulesEval.suggested_homes || [];

    const ruleBanner = el("div", { class: "vc-rule-banner " + ruleTone, role: "status" }, [
      el("div", { class: "vc-row-between", style: "width:100%; align-items:flex-start;" }, [
        el("div", { class: "vc-row", style: "gap:10px; flex:1; flex-wrap:nowrap; align-items:flex-start;" }, [
          icon(ruleStatus === "EXCLUDED" ? "block" : isRuleAlert ? "swap_horiz" : "verified"),
          el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
            el("span", {
              class: "font-label text-label-md",
              text: rulesEval.headline || "IDVA Home & Statewide Eligibility Rules Active",
            }),
            el("span", {
              class: "font-body text-body-md text-pretty",
              text: isRuleAlert
                ? rulesEval.detail || ""
                : (rulesEval.estimated_monthly_fee_note || "Income-only fee (assets excluded), capped at the current annual IDVA per-capita cost of care; $0 at 70%+ VA rating."),
            }),
          ]),
        ]),
        el("button", {
          type: "button",
          class: "vc-btn vc-btn-outline vc-btn-sm",
          text: state.intakeRulesOpen ? "Hide Rules" : "Home & IDVA Rules",
          onClick: function () {
            state.intakeRulesOpen = !state.intakeRulesOpen;
            renderScreen();
          },
        }),
      ]),
      suggestedHomes.length > 0
        ? el(
            "div",
            { class: "vc-row", style: "padding-top:4px; gap:8px;" },
            suggestedHomes.map(function (sh) {
              return el(
                "button",
                {
                  type: "button",
                  class: "vc-btn vc-btn-primary vc-btn-sm",
                  onClick: function () {
                    const nextCare = careLevelCode === "prince_home" ? "independent_living" : careLevelCode;
                    showToast("Switched intake to " + sh.short_name + " per IDVA eligibility rules.");
                    configureIntake({ home_id: sh.id, care_level: nextCare });
                  },
                },
                [icon("swap_horiz"), el("span", { text: "Switch to " + sh.short_name })]
              );
            })
          )
        : null,
    ]);

    // Optional Collapsible Overall + Per-Home Rules Checklist (only visible when toggled!)
    const rulesDrawerPanel = state.intakeRulesOpen
      ? el("div", { class: "vc-card-low vc-grid-2", style: "gap:14px;" }, [
          el("div", { class: "vc-stack-xs" }, [
            el("span", { class: "font-label text-label-sm text-primary", text: "ILLINOIS ELIGIBILITY GUIDELINES" }),
            ...(rulesEval.overall_checks || []).map(function (chk) {
              const ic = chk.status === "verified" ? "check_circle" : chk.status === "alert" ? "error" : "radio_button_unchecked";
              const cls = chk.status === "verified" ? "text-success" : chk.status === "alert" ? "text-error" : "text-muted";
              return el("div", { class: "vc-rule-item" }, [
                icon(ic, cls),
                el("div", { class: "vc-stack-xs", style: "gap:1px;" }, [
                  el("span", { class: "font-label text-label-sm text-on-surface", text: chk.title }),
                  el("span", { class: "font-body text-body-md text-muted", style: "font-size:12px; line-height:17px;", text: chk.detail }),
                ]),
              ]);
            }),
          ]),
          el("div", { class: "vc-stack-xs" }, [
            el("span", {
              class: "font-label text-label-sm text-primary",
              text: (selectedHome ? selectedHome.short_name.toUpperCase() : "HOME") + " SPECIFIC RULES & LEAVE POLICY",
            }),
            ...(rulesEval.home_checks || []).map(function (chk) {
              const ic = chk.status === "verified" ? "check_circle" : chk.status === "alert" ? "warning" : "info";
              const cls = chk.status === "verified" ? "text-success" : chk.status === "alert" ? "text-warning" : "text-primary";
              return el("div", { class: "vc-rule-item" }, [
                icon(ic, cls),
                el("div", { class: "vc-stack-xs", style: "gap:1px;" }, [
                  el("span", { class: "font-label text-label-sm text-on-surface", text: chk.title }),
                  el("span", { class: "font-body text-body-md text-muted", style: "font-size:12px; line-height:17px;", text: chk.detail }),
                ]),
              ]);
            }),
          ]),
        ])
      : null;

    const submittedApps = (staging.submitted_application_ids || [])
      .map(function (aid) { return allApps.find(function (a) { return a.id === aid; }); })
      .filter(Boolean);

    const submittedBanner = staging.submitted_multi_home && submittedApps.length
      ? el("div", { class: "vc-rule-banner success", role: "status" }, [
          el("div", { class: "vc-row-between" }, [
            el("div", { class: "vc-row", style: "gap:10px; align-items:flex-start;" }, [
              icon("mark_email_read"),
              el("div", { class: "vc-stack-xs", style: "gap:3px;" }, [
                el("span", {
                  class: "font-label text-label-md",
                  text: submittedApps.length + " Official Application Packets Auto-Generated & Submitted",
                }),
                el("span", {
                  class: "font-body text-body-md text-pretty",
                  text:
                    staging.full_name +
                    ": " +
                    submittedApps
                      .map(function (a) { return a.home_short_name.replace(" Home", "") + " (" + a.packet_id + " • " + a.stage_short_label + ")"; })
                      .join("  •  "),
                }),
              ]),
            ]),
            el("div", { class: "vc-row" }, [
              el("button", {
                type: "button",
                class: "vc-btn vc-btn-primary vc-btn-sm",
                text: "Track My Waitlist Status →",
                onClick: function () {
                  state.trackerApplicantKey = submittedApps[0].applicant_key;
                  state.intakeView = "waitlist";
                  renderScreen();
                },
              }),
              el("button", {
                type: "button",
                class: "vc-btn vc-btn-outline vc-btn-sm",
                text: "Open Home Admissions Queue",
                onClick: function () {
                  state.admissionsHomeFilter = "all";
                  state.admissionsStageFilter = "all";
                  state.intakeView = "queue";
                  renderScreen();
                },
              }),
            ]),
          ]),
        ])
      : null;

    const stageCard = el(
      "section",
      {
        class: "vc-card vc-card-lg",
        style: "max-width: 960px; width: 100%; margin: 0 auto;",
      },
      [
        // Clean header with Language picker
        el("div", { class: "vc-card-header", style: "align-items:flex-start;" }, [
          el("div", { class: "vc-stack-xs", style: "flex:1; min-width:260px;" }, [
            el("h2", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "2027 " + getStateConfig().state_name + " Veterans' Home Admission Interview" }),
            el("p", {
              class: "font-body text-body-md text-muted",
              style: "margin:0;",
              text: "Complete one guided interview — your completed application packets are automatically assembled and routed to every Illinois Veterans' Home you choose.",
            }),
          ]),
          el("div", { class: "vc-row", style: "flex-shrink:0;" }, [langSelect]),
        ]),

        // Compact Applicant Category & Care Level Context Strip (drives real-time multi-home statutory eligibility!)
        el("div", { class: "vc-row-between", style: "gap:10px;" }, [
          el("div", { class: "vc-row" }, [applicantSelect, careSelect]),
          el("span", {
            class: "font-mono text-mono-sm text-muted",
            text: "Waitlist: First-Come, First-Served • Wartime & Veteran Priority",
          }),
        ]),

        // Clean Multi-Home Selector Strip (pick 1 to 5 Illinois Veterans' Homes)
        multiHomeStrip,

        // Live Home & Statewide Eligibility Rule Banner (+ optional expandable checklist)
        ruleBanner,
        rulesDrawerPanel,

        // Slim 5-step milestone bar
        milestoneStrip,

        // Interactive Two-Way Live Voice Hero (Guide Speaks Aloud ⇄ Listens Hands-Free)
        el("div", {
          class:
            "vc-voice-hero" +
            (isGuideSpeaking ? " speaking" : state.intakeListening ? " listening" : ""),
        }, [
          el("div", { class: "vc-row-between" }, [
            el("div", { class: "vc-row", style: "flex:1; min-width:220px;" }, [
              waveform(),
              el("span", {
                id: "intake-live-preview",
                class:
                  "font-label text-label-md " +
                  (state.intakeListening ? "text-error" : "text-primary"),
                text: isGuideSpeaking
                  ? "Admissions Guide Speaking… " + (state.intakeSpokenPreview ? '"' + state.intakeSpokenPreview.slice(0, 88) + (state.intakeSpokenPreview.length > 88 ? '…"' : '"') : "")
                  : state.intakeAutoPlaying
                  ? "Playing two-way sample admission interview…"
                  : state.intakeListening
                  ? state.intakeLiveTranscript
                    ? '"' + state.intakeLiveTranscript + '"'
                    : "Live voice call open — speak naturally, pause when done (no clicking needed)…"
                  : state.intakeSessionActive
                  ? "Live voice call open — listening continuously until you click End Interview…"
                  : "Press Start Live Two-Way Interview — voice stays open hands-free until you end the call",
              }),
            ]),
            el("div", { class: "vc-row", style: "gap:6px;" }, [
              el("button", {
                type: "button",
                class: "vc-btn vc-btn-outline vc-btn-sm",
                style: "min-height:32px; padding:3px 10px;",
                title: state.intakeVoiceAudioEnabled ? "Mute spoken guide voice" : "Enable spoken guide voice",
                onClick: function () {
                  state.intakeVoiceAudioEnabled = !state.intakeVoiceAudioEnabled;
                  if (!state.intakeVoiceAudioEnabled) stopSpeaking();
                  showToast(state.intakeVoiceAudioEnabled ? "Spoken Voice Guide On" : "Spoken Voice Guide Muted");
                  renderScreen();
                },
              }, [
                icon(state.intakeVoiceAudioEnabled ? "volume_up" : "volume_off"),
                el("span", { text: state.intakeVoiceAudioEnabled ? "Voice On" : "Muted" }),
              ]),
              el("span", { class: "font-mono text-mono-sm text-muted", text: state.intakeLanguage === "en" ? "EN" : state.intakeLanguage.toUpperCase() + " ⇄ EN" }),
            ]),
          ]),
          el("div", { class: "vc-row" }, [
            isGuideSpeaking
              ? el(
                  "button",
                  {
                    type: "button",
                    class: "vc-btn vc-btn-primary",
                    style: "flex:1;",
                    onClick: function () {
                      stopSpeaking();
                      state.intakeSpeaking = false;
                      if (state.intakeSessionActive) listenForNextTurn();
                      else renderScreen();
                    },
                  },
                  [icon("mic"), el("span", { text: "Interrupt & Speak Now" })]
                )
              : el(
                  "button",
                  {
                    type: "button",
                    class: "vc-btn " + (state.intakeSessionActive ? "vc-btn-error" : "vc-btn-primary"),
                    style: "flex:1;",
                    onClick: startOrToggleTwoWayInterview,
                  },
                  [
                    icon(state.intakeSessionActive ? "call_end" : "mic"),
                    el("span", {
                      text: state.intakeSessionActive
                        ? "End Live Voice Call"
                        : "Start Live Two-Way Interview",
                    }),
                  ]
                ),
            state.intakeSessionActive && isGuideSpeaking
              ? el(
                  "button",
                  {
                    type: "button",
                    class: "vc-btn vc-btn-outline",
                    onClick: endTwoWayInterview,
                  },
                  [icon("call_end", "text-error"), el("span", { text: "End Call" })]
                )
              : state.intakeAutoPlaying
              ? el(
                  "button",
                  {
                    type: "button",
                    class: "vc-btn vc-btn-outline",
                    onClick: endTwoWayInterview,
                  },
                  [icon("stop_circle", "text-error"), el("span", { text: "Stop Sample" })]
                )
              : !state.intakeSessionActive && scriptedRemaining > 0
              ? el(
                  "button",
                  {
                    type: "button",
                    class: "vc-btn vc-btn-outline",
                    onClick: playSeamlessDemoExchange,
                  },
                  [
                    icon("play_arrow", "text-primary"),
                    el("span", { text: "Run Sample Interview" }),
                  ]
                )
              : null,
          ]),
        ]),

        // Clean Conversation Canvas
        convoContent,

        // Guided Next Topic Coach (only when topics remain)
        coachBar,

        // Simple Message Bar
        el("div", { class: "vc-row", style: "flex-wrap:nowrap;" }, [
          customInput,
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-primary",
            text: "Send",
            onClick: sendTypedTurn,
          }),
        ]),

        // Uploaded Documents & Official State of Illinois Packet Checklist (View, Replace Version, Delete)
        (function () {
          const uploadSlots = staging.upload_slots || [];
          const perHomePackets = staging.per_home_packets || {};
          const verifiedSlotsCount = uploadSlots.filter(function (s) { return s.verified; }).length;
          const shownIds = new Set();
          uploadSlots.forEach(function (s) {
            if (s.uploaded_file && s.uploaded_file.id) shownIds.add(s.uploaded_file.id);
          });
          const extraMedia = mediaList.filter(function (m) { return !shownIds.has(m.id); });

          function buildDocActions(fileObj, slotKey) {
            return el("div", { class: "vc-row", style: "gap:6px; flex-wrap:wrap; flex-shrink:0;" }, [
              fileObj.url
                ? el(
                    "a",
                    {
                      href: fileObj.url,
                      target: "_blank",
                      rel: "noopener noreferrer",
                      class: "vc-btn vc-btn-outline vc-btn-sm",
                      style: "text-decoration:none; min-height:30px; padding:3px 10px;",
                      title: "View uploaded file " + fileObj.filename,
                    },
                    [icon("visibility"), el("span", { text: "View" })]
                  )
                : null,
              el(
                "button",
                {
                  type: "button",
                  class: "vc-btn vc-btn-outline vc-btn-sm",
                  style: "min-height:30px; padding:3px 10px;",
                  disabled: Boolean(state.intakeUploading),
                  title: "Upload a new version to replace " + fileObj.filename,
                  onClick: function () { openDocFilePicker(slotKey || fileObj.slot_key || "", fileObj.id); },
                },
                [icon("sync"), el("span", { text: "Replace" })]
              ),
              el(
                "button",
                {
                  type: "button",
                  class: "vc-btn vc-btn-outline vc-btn-sm",
                  style: "min-height:30px; padding:3px 10px; color:var(--vc-error); border-color:rgba(195,55,30,0.35);",
                  disabled: Boolean(state.intakeUploading),
                  title: "Delete " + fileObj.filename + " from this admission packet",
                  onClick: function () { deleteUploadedDoc(fileObj.id, fileObj.filename); },
                },
                [icon("delete"), el("span", { text: "Delete" })]
              ),
            ]);
          }

          return el("div", { class: "vc-card-low vc-stack-sm", style: "gap:12px;" }, [
            filePicker,
            // Header Row
            el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:8px;" }, [
              el("div", { class: "vc-row", style: "gap:8px; flex-wrap:wrap;" }, [
                icon("folder_open", "text-primary"),
                el("span", { class: "font-title text-title-sm text-on-surface", text: "Uploaded Documents & Illinois State Packet Checklist" }),
                pill(
                  verifiedSlotsCount + " / " + uploadSlots.length + " Required Ready • " + mediaList.length + " File" + (mediaList.length === 1 ? "" : "s"),
                  verifiedSlotsCount >= uploadSlots.length ? "success" : "primary"
                ),
                state.intakeUploading ? pill("Extracting facts from document…", "warning", "hourglass_top") : null,
              ]),
              el(
                "button",
                {
                  type: "button",
                  class: "vc-btn vc-btn-outline vc-btn-sm",
                  disabled: Boolean(state.intakeUploading),
                  title: "Upload an additional supporting document (Advance Directive, Application PDF, Chest X-Ray, Lab Report, etc.)",
                  onClick: function () { openDocFilePicker("", ""); },
                },
                [icon("upload_file", "text-primary"), el("span", { text: "Upload Additional Document" })]
              ),
            ]),

            // Structured State-Required Document Slots Table
            el(
              "div",
              { class: "vc-stack-xs", style: "gap:8px;", id: "vc-uploaded-docs-checklist" },
              uploadSlots.map(function (slot) {
                const uf = slot.uploaded_file || null;
                const isDone = Boolean(slot.verified);
                const borderCol = isDone ? "rgba(21,128,61,0.30)" : "var(--vc-outline-variant)";
                const bgCol = isDone ? "rgba(240,253,244,0.75)" : "#ffffff";

                return el(
                  "div",
                  {
                    class: "vc-row-between",
                    style:
                      "background:" +
                      bgCol +
                      "; border:1px solid " +
                      borderCol +
                      "; border-radius:8px; padding:10px 12px; gap:10px; flex-wrap:wrap; align-items:flex-start;",
                  },
                  [
                    el("div", { class: "vc-stack-xs", style: "gap:3px; flex:1; min-width:260px;" }, [
                      el("div", { class: "vc-row", style: "gap:6px; flex-wrap:wrap;" }, [
                        icon(isDone ? "check_circle" : "upload_file", isDone ? "text-success" : "text-warning"),
                        el("strong", { class: "font-title text-title-sm text-on-surface", style: "font-size:13px;", text: slot.title }),
                        isDone
                          ? pill(slot.included_in_hp ? "Verified via H&P ✓" : "Uploaded ✓", "success")
                          : pill("Missing", "warning"),
                      ]),
                      slot.statute && cleanDisplayText(slot.statute)
                        ? el("span", { class: "font-body text-body-sm text-muted", style: "font-size:12px;", text: slot.statute })
                        : null,
                      uf
                        ? el("div", { class: "vc-row", style: "gap:8px; flex-wrap:wrap; margin-top:3px;" }, [
                            el("span", { class: "font-label text-label-sm text-primary", text: uf.filename }),
                            pill("v" + (uf.version || 1), "secondary"),
                            uf.size_kb ? el("span", { class: "font-mono text-mono-sm text-muted", style: "font-size:11px;", text: uf.size_kb + " KB" }) : null,
                            uf.uploaded_at ? el("span", { class: "font-mono text-mono-sm text-muted", style: "font-size:11px;", text: "Uploaded " + uf.uploaded_at }) : null,
                          ])
                        : slot.included_in_hp
                          ? el("span", {
                              class: "font-body text-body-sm text-success",
                              text: "TB/Mantoux & vaccine records extracted from your uploaded H&P clinical pack — or upload a standalone sheet if needed.",
                            })
                          : null,
                      uf && uf.meta
                        ? el("span", { class: "font-body text-body-sm text-muted", text: uf.meta })
                        : null,
                    ]),
                    uf
                      ? buildDocActions(uf, slot.slot_key)
                      : el(
                          "button",
                          {
                            type: "button",
                            class: "vc-btn vc-btn-sm " + (slot.included_in_hp ? "vc-btn-outline" : "vc-btn-primary"),
                            style: "min-height:32px; padding:4px 12px;",
                            disabled: Boolean(state.intakeUploading),
                            onClick: function () { openDocFilePicker(slot.slot_key, ""); },
                          },
                          [
                            icon("upload_file"),
                            el("span", { text: slot.included_in_hp ? "Upload Standalone" : "Upload File" }),
                          ]
                        ),
                  ]
                );
              })
            ),

            // Additional Uploaded Files (e.g., Illinois POLST, IL 497-0290, Chest X-Ray)
            extraMedia.length > 0
              ? el("div", { class: "vc-stack-xs", style: "gap:6px; padding-top:8px; border-top:1px solid var(--vc-outline-variant);" }, [
                  el("span", { class: "font-label text-label-sm text-primary", text: "ADDITIONAL SUPPORTING FILES UPLOADED (" + extraMedia.length + ")" }),
                  ...extraMedia.map(function (m) {
                    return el("div", { class: "vc-row-between", style: "background:#ffffff; border:1px solid var(--vc-outline-variant); border-radius:8px; padding:8px 12px; gap:8px; flex-wrap:wrap;" }, [
                      el("div", { class: "vc-stack-xs", style: "gap:2px; flex:1; min-width:240px;" }, [
                        el("div", { class: "vc-row", style: "gap:6px; flex-wrap:wrap;" }, [
                          icon(m.icon || "description", "text-primary"),
                          el("strong", { class: "font-title text-title-sm text-on-surface", style: "font-size:13px;", text: m.filename }),
                          pill("v" + (m.version || 1), "secondary"),
                          pill(m.status || "Verified", "success"),
                          m.size_kb ? el("span", { class: "font-mono text-mono-sm text-muted", style: "font-size:11px;", text: m.size_kb + " KB" }) : null,
                          m.uploaded_at ? el("span", { class: "font-mono text-mono-sm text-muted", style: "font-size:11px;", text: m.uploaded_at }) : null,
                        ]),
                        el("span", { class: "font-body text-body-sm text-muted", text: m.meta || "" }),
                      ]),
                      buildDocActions(m, m.slot_key || ""),
                    ]);
                  }),
                ])
              : null,

            // Per-Location State Requirements Preview Strip (1 click opens location-specific packet breakdown!)
            selectedHomes.length > 0
              ? el("div", { class: "vc-stack-xs", style: "gap:6px; padding-top:8px; border-top:1px solid var(--vc-outline-variant);" }, [
                  el("span", { class: "font-label text-label-sm text-primary", text: "STATE OF ILLINOIS PACKET REQUIREMENTS BY SELECTED LOCATION (CLICK TO INSPECT):" }),
                  el(
                    "div",
                    { class: "vc-row", style: "gap:8px; flex-wrap:wrap;" },
                    selectedHomes.map(function (hid) {
                      const pkt = perHomePackets[hid];
                      if (!pkt) return null;
                      const careTag = hid === "quincy" || hid === "anna" ? "Nursing & Independent Living" : "Skilled Nursing & Memory Care";
                      return el(
                        "button",
                        {
                          type: "button",
                          class: "vc-btn vc-btn-outline vc-btn-sm",
                          style: "min-height:34px; padding:4px 12px;",
                          title: "Inspect application checklist for " + pkt.home_name,
                          onClick: function () {
                            state.intakePacketPreviewHomeId = hid;
                            state.intakePacketOpen = true;
                            renderScreen();
                          },
                        },
                        [
                          icon(pkt.completeness_ready ? "verified" : "checklist", pkt.completeness_ready ? "text-success" : "text-primary"),
                          el("span", {
                            text:
                              pkt.home_short_name.replace(" Home", "") +
                              " (" +
                              careTag +
                              "): " +
                              pkt.verified_count +
                              "/" +
                              pkt.required_count +
                              " Ready",
                          }),
                        ]
                      );
                    })
                  ),
                ])
              : null,

            // Downloadable Sample Documents Bar (save to computer to test real upload & extraction)
            el("div", {
              class: "vc-row",
              style: "flex-wrap:wrap; gap:6px; padding-top:8px; border-top:1px solid var(--vc-outline-variant); align-items:center;",
            }, [
              el("span", { class: "font-label text-label-sm text-muted", text: "Download Sample PDFs to Upload:" }),
              ...[
                { label: "DD-214 (Navarro)", file: "DD-214_Honorable_Discharge.pdf" },
                { label: "DD-214 (Grant 70%)", file: "DD-214_Patricia_Grant_USAF_GulfWar.pdf" },
                { label: "H&P & 90-Day Notes", file: "Recent_HP_and_90Day_Progress_Notes.pdf" },
                { label: "POA & Living Will", file: "Healthcare_Financial_POA_LivingWill.pdf" },
                { label: "VA Rating & Medicare", file: "VA_Benefits_Rating_and_Medicare_Verification.pdf" },
                { label: "Admission Application PDF", file: "IDVA_2026_Admission_Application_IL497-0290.pdf" },
                { label: "Illinois POLST", file: "Illinois_POLST_Advance_Directive.pdf" },
              ].map(function (doc) {
                return el(
                  "a",
                  {
                    href: "/static/docs/" + doc.file,
                    download: doc.file,
                    class: "vc-pill neutral",
                    style: "text-decoration:none; cursor:pointer;",
                    title: "Download " + doc.file + " to your computer so you can upload & test extraction",
                  },
                  [icon("download", "text-primary"), el("span", { text: doc.label })]
                );
              }),
            ]),
          ]);
        })(),

        // Auto-dispatched multi-home confirmation strip
        submittedBanner,

        // Clean Completion Footer (appears once interview starts or documents are attached)
        el("footer", { class: "vc-card-footer", style: "justify-content:space-between;" }, [
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-outline",
            text: "Preview Application Packet",
            onClick: function () {
              state.intakePacketOpen = true;
              renderScreen();
            },
          }),
          el("div", { class: "vc-row" }, [
            el("button", {
              type: "button",
              id: "vc-submit-application-btn",
              class: "vc-btn " + (staging.submitted_multi_home ? "vc-btn-success" : "vc-btn-primary"),
              onClick: async function () {
                const resp = await apiPost("/api/valorcare/intake/submit-multi-home", {
                  selected_homes: selectedHomes,
                  applicant_type: applicantType,
                  care_level_code: careLevelCode,
                  language: state.intakeLanguage,
                });
                if (!resp.ok) {
                  showToast((resp.data && (resp.data.error || resp.data.detail)) || "Please select eligible Illinois Veterans' Homes.");
                  return;
                }
                if (resp.data.state) {
                  state.data = resp.data.state;
                  state.trackerApplicantKey = resp.data.applicant_key || "navarro";
                  showToast(
                    resp.data.submitted_count +
                      " admission " +
                      (resp.data.submitted_count === 1 ? "application" : "applications") +
                      " submitted to your selected Illinois Veterans' " +
                      (resp.data.submitted_count === 1 ? "Home." : "Homes.")
                  );
                  updateRailAndTopbar();
                  renderScreen();
                }
              },
            }, [
              icon("send"),
              el("span", {
                text: staging.submitted_multi_home
                  ? "Update & Resubmit Application (" + selectedHomes.length + (selectedHomes.length === 1 ? " Home)" : " Homes)")
                  : "Submit Application to " + selectedHomes.length + (selectedHomes.length === 1 ? " Home" : " Homes"),
              }),
            ]),
          ]),
        ]),
      ]
    );

    main.appendChild(stageCard);

    // On-Demand Official 2026 IDVA Application & Per-Location State Packet Requirements Modal
    if (state.intakePacketOpen) {
      const signoffs = form26.signoffs || {};
      const perHomePackets = staging.per_home_packets || {};
      const previewHomeId =
        state.intakePacketPreviewHomeId && perHomePackets[state.intakePacketPreviewHomeId]
          ? state.intakePacketPreviewHomeId
          : selectedHomes[0] || staging.home_id || "quincy";
      const activePkt = perHomePackets[previewHomeId] || null;
      const modalHome = getHomeById(previewHomeId);

      const modal = el(
        "div",
        {
          class: "vc-modal-backdrop",
          role: "dialog",
          "aria-modal": "true",
          "aria-label": "2026 IDVA Admission Application & State Packet Requirements",
          onClick: function (e) {
            if (e.target === modal) {
              state.intakePacketOpen = false;
              renderScreen();
            }
          },
        },
        [
          el("div", { class: "vc-modal-sheet" }, [
            el("div", { class: "vc-modal-head" }, [
              el("div", { class: "vc-stack-xs" }, [
                el("span", { class: "font-title text-title-lg", style: "color:#ffffff;", text: "2027 Illinois Veterans' Home Admission Packet" }),
                el("span", {
                  class: "font-mono text-mono-sm",
                  style: "color:rgba(255,255,255,0.88);",
                  text: "Admission & Health Application • " + (modalHome ? modalHome.full_name : "Illinois Veterans' Home"),
                }),
              ]),
              el(
                "button",
                {
                  type: "button",
                  class: "vc-drawer-close",
                  "aria-label": "Close packet preview",
                  onClick: function () { state.intakePacketOpen = false; renderScreen(); },
                },
                [icon("close")]
              ),
            ]),
            el("div", { class: "vc-modal-body" }, [
              // Location Switcher Tabs (inspect exact State of Illinois requirements for each selected home)
              selectedHomes.length > 1
                ? el(
                    "div",
                    { class: "vc-row", style: "gap:8px; flex-wrap:wrap; align-items:center;" },
                    [
                      el("span", { class: "font-label text-label-sm text-muted", text: "LOCATION PACKET:" }),
                      ...selectedHomes.map(function (hid) {
                        const hp = perHomePackets[hid];
                        if (!hp) return null;
                        const active = hid === previewHomeId;
                        return el(
                          "button",
                          {
                            type: "button",
                            class: "vc-btn vc-btn-sm " + (active ? "vc-btn-primary" : "vc-btn-outline"),
                            onClick: function () {
                              state.intakePacketPreviewHomeId = hid;
                              renderScreen();
                            },
                          },
                          [
                            el("span", {
                              text: hp.home_short_name + " (" + hp.verified_count + "/" + hp.required_count + ")",
                            }),
                          ]
                        );
                      }),
                    ]
                  )
                : null,

              // Per-Location Official State of Illinois Packet Requirements Card
              activePkt
                ? el("div", { class: "vc-card-low vc-stack-sm", style: "gap:10px; border-left:4px solid var(--vc-primary);" }, [
                    el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:8px;" }, [
                      el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
                        el("span", { class: "font-label text-label-sm text-primary", text: "HOME ADMISSIONS OFFICE & CARE ELIGIBILITY" }),
                        el("strong", { class: "font-title text-title-md text-on-surface", text: activePkt.home_name }),
                        el("span", {
                          class: "font-mono text-mono-sm text-muted",
                          text:
                            activePkt.adjutant_address +
                            " • Phone: " +
                            activePkt.adjutant_phone +
                            (activePkt.adjutant_fax ? " • Fax: " + activePkt.adjutant_fax : ""),
                        }),
                      ]),
                      pill(
                        activePkt.verified_count + " / " + activePkt.required_count + " State Requirements Ready",
                        activePkt.completeness_ready ? "success" : "warning"
                      ),
                    ]),
                    el("span", { class: "font-body text-body-sm text-on-surface", text: activePkt.statutory_standard }),

                    // Official State & Federal VA Forms
                    el("div", { class: "vc-stack-xs", style: "gap:4px;" }, [
                      el("span", { class: "font-label text-label-sm text-primary", text: "REQUIRED STATE & FEDERAL VA FORMS (" + (activePkt.state_and_va_forms || []).length + ")" }),
                      el(
                        "div",
                        { class: "vc-grid-2", style: "gap:6px;" },
                        (activePkt.state_and_va_forms || []).map(function (frm) {
                          return el("div", { style: "background:#ffffff; border:1px solid var(--vc-outline-variant); border-radius:6px; padding:7px 10px;" }, [
                            el("div", { class: "vc-row-between", style: "gap:6px;" }, [
                              el("strong", { class: "font-label text-label-sm text-primary", text: frm.code }),
                              el("span", { class: "font-mono text-mono-sm text-muted", style: "font-size:10px;", text: frm.status }),
                            ]),
                            el("div", { class: "font-body text-body-sm text-on-surface", text: frm.title }),
                            el("div", { class: "font-body text-body-sm text-muted", style: "font-size:11px;", text: frm.completed_by }),
                          ]);
                        })
                      ),
                    ]),

                    // Location-Specific Required Supporting Documents
                    el("div", { class: "vc-stack-xs", style: "gap:5px;" }, [
                      el("span", { class: "font-label text-label-sm text-primary", text: "REQUIRED SUPPORTING DOCUMENTS FOR " + activePkt.home_short_name.toUpperCase() + " (" + activePkt.care_level_label.toUpperCase() + ")" }),
                      ...(activePkt.required_documents || []).map(function (docReq) {
                        const uf = docReq.uploaded_file || null;
                        return el("div", {
                          class: "vc-row-between",
                          style: "background:#ffffff; border:1px solid var(--vc-outline-variant); border-radius:6px; padding:7px 10px; gap:8px; flex-wrap:wrap;",
                        }, [
                          el("div", { class: "vc-stack-xs", style: "gap:2px; flex:1; min-width:220px;" }, [
                            el("div", { class: "vc-row", style: "gap:6px; flex-wrap:wrap;" }, [
                              icon(docReq.verified ? "check_circle" : "pending", docReq.verified ? "text-success" : "text-warning"),
                              el("strong", { class: "font-label text-label-sm text-on-surface", text: docReq.title }),
                              pill(docReq.verified ? "Ready ✓" : "Needed", docReq.verified ? "success" : "warning"),
                            ]),
                            el("span", { class: "font-body text-body-sm text-muted", style: "font-size:11.5px;", text: docReq.validity }),
                          ]),
                          uf && uf.url
                            ? el("a", {
                                href: uf.url,
                                target: "_blank",
                                rel: "noopener noreferrer",
                                class: "vc-btn vc-btn-outline vc-btn-sm",
                                style: "text-decoration:none; min-height:28px; padding:2px 8px;",
                              }, [icon("picture_as_pdf"), el("span", { text: uf.filename + " (v" + (uf.version || 1) + ")" })])
                            : !docReq.verified
                              ? el("button", {
                                  type: "button",
                                  class: "vc-btn vc-btn-primary vc-btn-sm",
                                  style: "min-height:28px; padding:2px 10px;",
                                  onClick: function () {
                                    state.intakePacketOpen = false;
                                    openDocFilePicker(docReq.upload_slot || "", "");
                                  },
                                }, [icon("upload_file"), el("span", { text: "Upload" })])
                              : null,
                        ]);
                      }),
                    ]),

                    // Admission-Day Statutory Gates
                    el("div", { class: "vc-stack-xs", style: "gap:4px;" }, [
                      el("span", { class: "font-label text-label-sm text-primary", text: "MOVE-IN DAY CHECKLIST" }),
                      el(
                        "div",
                        { class: "vc-grid-2", style: "gap:6px;" },
                        (activePkt.admission_day_gates || []).map(function (gate) {
                          return el("div", { style: "background:rgba(255,255,255,0.72); border:1px solid var(--vc-outline-variant); border-radius:12px; padding:9px 12px;" }, [
                            el("strong", { class: "font-label text-label-sm text-on-surface", style: "display:block;", text: gate.title }),
                            el("span", { class: "font-body text-body-sm text-muted", style: "font-size:11.5px;", text: gate.timing }),
                          ]);
                        })
                      ),
                    ]),
                    el("span", { class: "font-mono text-mono-sm text-muted", text: activePkt.move_in_reminder }),
                  ])
                : null,

              el("div", { class: "vc-grid-2" }, [
                el("div", { class: "vc-extracted-row filled" }, [
                  el("span", { class: "font-label text-label-sm text-primary", text: "PART 1 (P.1) • APPLICANT & MILITARY ELIGIBILITY" }),
                  el("span", { class: "font-body text-body-md text-on-surface", text: staging.full_name + " • " + staging.dob }),
                  el("span", { class: "font-body text-body-md text-muted", text: staging.service_era + " • " + (form26.discharge_type || "Honorable") }),
                ]),
                el("div", { class: "vc-extracted-row filled" }, [
                  el("span", { class: "font-label text-label-sm text-primary", text: "PART 1 (P.2) • CARE LEVEL, RESIDENCY & FAMILY" }),
                  el("span", { class: "font-body text-body-md text-on-surface", text: (form26.care_level_applied || "Skilled Nursing Care") + " • " + staging.wing_bed }),
                  el("span", { class: "font-body text-body-md text-muted", text: (form26.il_residency_12mo || "IL Resident > 12 mo") + " • POA: " + staging.poa }),
                ]),
                el("div", { class: "vc-extracted-row filled" }, [
                  el("span", { class: "font-label text-label-sm text-primary", text: "PART 1 (P.3–4) • BENEFITS, MEDICARE & DIRECTIVES" }),
                  el("span", { class: "font-body text-body-md text-on-surface", text: (form26.medicare_ab || "Medicare Part A & B") + " • " + (form26.va_claim_rating || "VA Rating on File") }),
                  el("span", { class: "font-body text-body-md text-muted", text: form26.advance_directives || "Healthcare & Financial POA" }),
                ]),
                el("div", { class: "vc-extracted-row alert-filled" }, [
                  el("span", { class: "font-label text-label-sm text-error", text: "PART 2 (P.5) • DIAGNOSIS, MEDS & ALLERGIES" }),
                  el("span", { class: "font-body text-body-md text-on-surface", text: staging.diagnosis + " • Allergies: " + staging.allergies }),
                  el("span", { class: "font-body text-body-md text-muted", text: "Meds: " + (staging.reconciled_meds || []).join(", ") }),
                ]),
                el("div", { class: "vc-extracted-row filled" }, [
                  el("span", { class: "font-label text-label-sm text-primary", text: "IMMUNIZATIONS & BEHAVIORAL SCREENING" }),
                  el("span", { class: "font-body text-body-md text-on-surface", text: form26.vaccinations || "TB/Mantoux, Influenza & Pneumovax Current" }),
                  el("span", { class: "font-body text-body-md text-muted", text: form26.behavioral_screen || "No elopement or combative history" }),
                ]),
                el("div", { class: "vc-extracted-row filled" }, [
                  el("span", { class: "font-label text-label-sm text-primary", text: "PART 2 (P.7–8) • ADLs, DME & FALL HISTORY" }),
                  el("span", { class: "font-body text-body-md text-on-surface", text: (form26.dme_equipment || "Rolling Walker") + " • " + (form26.recent_falls || "Fall precaution active") }),
                  el("span", { class: "font-body text-body-md text-muted", text: form26.adls_summary || "Partial ADL assist; communicates clearly" }),
                ]),
              ]),
              el("div", { class: "vc-card-low vc-stack-xs" }, [
                el("span", { class: "font-label text-label-sm text-primary", text: "STATEWIDE & HOME-SPECIFIC RULE SUMMARY (" + (rulesEval.status || "ELIGIBLE") + ")" }),
                el("span", { class: "font-body text-body-md text-on-surface", text: (rulesEval.estimated_monthly_fee_note || "") + " • " + (rulesEval.leave_policy || "") }),
              ]),
              el("div", { class: "vc-card-low vc-stack-sm" }, [
                el("span", { class: "font-label text-label-md text-primary", text: "APPLICATION REVIEW & SIGN-OFFS" }),
                el("div", { class: "vc-grid-4", style: "gap:8px;" }, [
                  el("div", { class: "vc-mini-kpi" }, [
                    el("span", { class: "font-label text-label-sm text-muted", style: "display:block;", text: "Applicant / Rep" }),
                    el("span", { class: "font-mono text-mono-sm text-on-surface", text: signoffs.applicant_rep || "Pending" }),
                  ]),
                  el("div", { class: "vc-mini-kpi" }, [
                    el("span", { class: "font-label text-label-sm text-muted", style: "display:block;", text: "Adjutant (Eligibility)" }),
                    el("span", { class: "font-mono text-mono-sm text-on-surface", text: signoffs.adjutant || "Pending" }),
                  ]),
                  el("div", { class: "vc-mini-kpi" }, [
                    el("span", { class: "font-label text-label-sm text-muted", style: "display:block;", text: "Medical Officer" }),
                    el("span", { class: "font-mono text-mono-sm text-on-surface", text: signoffs.medical_officer || "Pending" }),
                  ]),
                  el("div", { class: "vc-mini-kpi" }, [
                    el("span", { class: "font-label text-label-sm text-muted", style: "display:block;", text: "Administrator" }),
                    el("span", { class: "font-mono text-mono-sm text-on-surface", text: signoffs.administrator || "Pending" }),
                  ]),
                ]),
              ]),
            ]),
            el("div", { class: "vc-modal-foot" }, [
              el("span", {
                class: "font-mono text-mono-sm text-muted",
                text: activePkt
                  ? activePkt.home_short_name + ": " + activePkt.verified_count + " / " + activePkt.required_count + " State Requirements Ready • " + mediaList.length + " Uploaded File(s)"
                  : "Uploaded Files: " + mediaList.length,
              }),
              el("div", { class: "vc-row" }, [
                el("button", {
                  type: "button",
                  class: "vc-btn vc-btn-outline vc-btn-sm",
                  text: "Print Packet",
                  onClick: function () { window.print(); },
                }),
                el("button", {
                  type: "button",
                  class: "vc-btn vc-btn-primary vc-btn-sm",
                  text: "Close",
                  onClick: function () { state.intakePacketOpen = false; renderScreen(); },
                }),
              ]),
            ]),
          ]),
        ]
      );
      main.appendChild(modal);
    }
  }

  // -------------------------------------------------------------------------
  // Admissions Workflow Helpers (Home Queue + Veteran Waitlist + Packet Modal)
  // -------------------------------------------------------------------------
  function stageBadgeTone(stageCode) {
    switch (stageCode) {
      case "PACKET_SUBMITTED":
        return "neutral";
      case "ADJUTANT_REVIEW":
        return "secondary";
      case "ARC_CLINICAL_REVIEW":
        return "warning";
      case "WAITLISTED":
        return "primary";
      case "BED_OFFERED":
        return "tertiary";
      case "ADMITTED":
        return "success";
      default:
        return "neutral";
    }
  }

  function nextStageActionFor(appRec) {
    switch (appRec.stage) {
      case "PACKET_SUBMITTED":
        return { action: "start_adjutant", label: "Pass Gate → Adjutant", tone: "vc-btn-primary" };
      case "ADJUTANT_REVIEW":
        return { action: "approve_adjutant", label: "Approve Adjutant → ARC", tone: "vc-btn-primary" };
      case "ARC_CLINICAL_REVIEW":
        return { action: "approve_arc_waitlist", label: "Approve ARC → Waitlist", tone: "vc-btn-primary" };
      case "WAITLISTED":
        return { action: "offer_bed", label: "Offer Open Bed", tone: "vc-btn-primary" };
      case "BED_OFFERED":
        return { action: "complete_admission", label: "Admit to Floor", tone: "vc-btn-success" };
      default:
        return null;
    }
  }

  async function runAdmissionAction(appId, action, toastMsg) {
    const resp = await apiPost("/api/valorcare/admissions/advance", {
      application_id: appId,
      action: action,
    });
    if (!resp.ok) {
      showToast((resp.data && resp.data.detail) || "Could not update application stage.");
      return;
    }
    if (resp.data && resp.data.state) {
      state.data = resp.data.state;
      const withdrawnCount = (resp.data.auto_withdrawn_ids || []).length;
      const extra = withdrawnCount > 0
        ? " (" + withdrawnCount + " sibling home " + (withdrawnCount === 1 ? "application" : "applications") + " automatically closed & waitlist slots freed.)"
        : "";
      showToast((toastMsg || "Application updated.") + extra);
      updateRailAndTopbar();
      renderScreen();
    }
  }

  function renderStageStepper(stageCode) {
    const steps = [
      { key: "PACKET_SUBMITTED", label: "1. Submitted" },
      { key: "ADJUTANT_REVIEW", label: "2. Adjutant" },
      { key: "ARC_CLINICAL_REVIEW", label: "3. ARC Review" },
      { key: "WAITLISTED", label: "4. Waitlisted" },
      { key: "BED_OFFERED", label: stageCode === "ADMITTED" ? "5. Admitted" : "5. Bed Offer" },
    ];
    const orderMap = {
      PACKET_SUBMITTED: 0,
      ADJUTANT_REVIEW: 1,
      ARC_CLINICAL_REVIEW: 2,
      WAITLISTED: 3,
      BED_OFFERED: 4,
      ADMITTED: 5,
    };
    const isClosed = stageCode === "WITHDRAWN_ADMITTED_ELSEWHERE" || stageCode === "WITHDRAWN_BY_APPLICANT";
    const curIdx = orderMap[stageCode] !== undefined ? orderMap[stageCode] : -1;

    return el(
      "div",
      { class: "vc-stepper", "aria-label": "Application stage progress" },
      steps.map(function (st, idx) {
        const isDone = !isClosed && (curIdx > idx || (stageCode === "ADMITTED" && idx === 4));
        const isCurrent = !isClosed && curIdx === idx && stageCode !== "ADMITTED";
        const cls = "vc-step-node" + (isDone ? " done" : isCurrent ? " current" : "");
        return el("div", { class: cls }, [
          icon(isDone ? "check_circle" : isCurrent ? "pending" : "radio_button_unchecked"),
          el("span", { text: st.label }),
        ]);
      })
    );
  }

  // ---- VIEW B: NURSING HOME ADMISSIONS QUEUE (Facility Adjutant / ARC / Admin View) ----
  function renderAdmissionsQueueView(main) {
    const homes = state.data.homes || [];
    const apps = state.data.admissions_applications || [];
    const wlSummary = state.data.home_waitlist_summary || {};

    const homeFiltered = apps.filter(function (a) {
      return state.admissionsHomeFilter === "all" || a.home_id === state.admissionsHomeFilter;
    });
    const stageFiltered = homeFiltered.filter(function (a) {
      if (state.admissionsStageFilter === "all") return true;
      if (state.admissionsStageFilter === "REVIEW") {
        return a.stage === "PACKET_SUBMITTED" || a.stage === "ADJUTANT_REVIEW" || a.stage === "ARC_CLINICAL_REVIEW";
      }
      return a.stage === state.admissionsStageFilter;
    });

    // Compute live KPIs for selected home (or all 5 homes)
    const homeIdsForKpi = state.admissionsHomeFilter === "all"
      ? homes.map(function (h) { return h.id; })
      : [state.admissionsHomeFilter];
    let kpiActiveApps = 0;
    let kpiInReview = 0;
    let kpiWaitlistTotal = 0;
    let kpiBedOffers = 0;
    homeIdsForKpi.forEach(function (hid) {
      const s = wlSummary[hid];
      if (!s) return;
      kpiActiveApps += Number(s.active_applications || 0);
      kpiInReview += Number(s.in_review_count || 0);
      kpiWaitlistTotal += Number(s.total_waitlisted || 0);
      kpiBedOffers += Number(s.bed_offered_count || 0);
    });

    const selectedSummary = state.admissionsHomeFilter !== "all" ? wlSummary[state.admissionsHomeFilter] : null;

    // 1. Facility Filter Strip
    main.appendChild(
      el("section", { class: "vc-card", "aria-label": "Filter Admissions Queue by Home" }, [
        el("div", { class: "vc-row-between" }, [
          el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
            el("h2", { class: "font-title text-title-md text-on-surface", style: "margin:0;", text: "Nursing Home Admissions & Adjutant Queue" }),
            el("span", {
              class: "font-body text-body-md text-muted",
              text: selectedSummary
                ? selectedSummary.adjutant_office + " • Veteran Occupancy: " + selectedSummary.veteran_occupancy_pct + "% (≥75% VA Floor Met)"
                : "View every incoming multi-home admission package, verify Adjutant & ARC stages, and manage priority waitlists across all 5 homes.",
            }),
          ]),
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-primary vc-btn-sm",
            onClick: function () { state.intakeView = "interview"; renderScreen(); },
          }, [icon("add"), el("span", { text: "New Application" })]),
        ]),
        el(
          "div",
          { class: "vc-row", role: "group", "aria-label": "Filter by Illinois Veterans Home" },
          [
            el("button", {
              type: "button",
              class: "vc-chip" + (state.admissionsHomeFilter === "all" ? " active" : ""),
              text: "All 5 Homes (" + apps.filter(function (a) { return a.stage !== "WITHDRAWN_ADMITTED_ELSEWHERE" && a.stage !== "WITHDRAWN_BY_APPLICANT"; }).length + ")",
              onClick: function () { state.admissionsHomeFilter = "all"; renderScreen(); },
            }),
          ].concat(
            homes.map(function (h) {
              const cnt = apps.filter(function (a) {
                return a.home_id === h.id && a.stage !== "WITHDRAWN_ADMITTED_ELSEWHERE" && a.stage !== "WITHDRAWN_BY_APPLICANT";
              }).length;
              return el("button", {
                type: "button",
                class: "vc-chip" + (state.admissionsHomeFilter === h.id ? " active" : ""),
                text: h.short_name.replace(" Home", "") + " (" + cnt + ")",
                onClick: function () { state.admissionsHomeFilter = h.id; renderScreen(); },
              });
            })
          )
        ),
      ])
    );

    // 2. Crisp 4-KPI Strip
    main.appendChild(
      el("section", { class: "vc-grid-4", "aria-label": "Admissions pipeline metrics" }, [
        el("div", { class: "vc-card", style: "gap:6px;" }, [
          el("span", { class: "font-label text-label-md text-muted", text: "Active Applications" }),
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: String(kpiActiveApps) }),
            pill("In Pipeline", "secondary"),
          ]),
        ]),
        el("div", { class: "vc-card", style: "gap:6px;" }, [
          el("span", { class: "font-label text-label-md text-muted", text: "Adjutant & ARC Review" }),
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: String(kpiInReview) }),
            pill("Action Needed", kpiInReview > 0 ? "warning" : "success"),
          ]),
        ]),
        el("div", { class: "vc-card", style: "gap:6px;" }, [
          el("span", { class: "font-label text-label-md text-muted", text: "Active Waitlist Count" }),
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: String(kpiWaitlistTotal) }),
            pill("Tiered Chronological", "primary"),
          ]),
        ]),
        el("div", { class: "vc-card", style: "gap:6px;" }, [
          el("span", { class: "font-label text-label-md text-muted", text: "Active Bed Offers" }),
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: String(kpiBedOffers) }),
            pill("Ready to Admit", kpiBedOffers > 0 ? "tertiary" : "neutral"),
          ]),
        ]),
      ])
    );

    // 3. Stage Filter & Clean Applications Table
    const stageFilters = [
      { id: "all", label: "All Stages" },
      { id: "REVIEW", label: "Adjutant & ARC Review" },
      { id: "WAITLISTED", label: "Waitlisted" },
      { id: "BED_OFFERED", label: "Bed Offered" },
      { id: "ADMITTED", label: "Admitted" },
    ];

    const tableRows = stageFiltered.map(function (appRec) {
      const nextAct = nextStageActionFor(appRec);
      const docsVerifiedCount = (appRec.attachments || []).filter(function (d) { return d.verified; }).length;
      const docsTotalCount = (appRec.attachments || []).length;

      return el("tr", {}, [
        el("td", {}, [
          el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
            el("span", { class: "font-title text-title-md text-on-surface", text: appRec.applicant_name }),
            el("span", { class: "font-body text-body-md text-muted", style: "font-size:12px;", text: appRec.service_era }),
            el("div", { class: "vc-row", style: "gap:4px; padding-top:2px;" }, [
              pill(appRec.applicant_label, appRec.applicant_type === "veteran" ? "secondary" : "tertiary"),
              pill("Docs " + docsVerifiedCount + "/" + docsTotalCount, docsVerifiedCount === docsTotalCount ? "success" : "warning"),
            ]),
          ]),
        ]),
        el("td", {}, [
          el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
            el("span", { class: "font-label text-label-md text-on-surface", text: appRec.home_short_name }),
            el("span", { class: "font-body text-body-md text-muted", style: "font-size:12px;", text: appRec.care_level_label }),
            el("span", { class: "font-mono text-mono-sm text-muted", style: "font-size:11px; white-space:nowrap;", text: appRec.packet_id }),
          ]),
        ]),
        el("td", {}, [
          el("div", { class: "vc-stack-xs", style: "gap:4px;" }, [
            pill(appRec.priority_short_label || "Tier " + appRec.priority_tier, appRec.priority_tier === 1 ? "primary" : "neutral"),
            appRec.stage === "WAITLISTED" && appRec.waitlist_position
              ? el("span", {
                  class: "font-mono text-mono-sm text-primary tabular-nums",
                  style: "font-weight:600;",
                  text: "Waitlist #" + appRec.waitlist_position + " of " + appRec.waitlist_total,
                })
              : el("span", {
                  class: "font-mono text-mono-sm text-muted",
                  style: "font-size:11px;",
                  text: appRec.waitlist_total ? "Pool: " + appRec.waitlist_total + " waiting" : "—",
                }),
          ]),
        ]),
        el("td", {}, [
          el("div", { class: "vc-stack-xs", style: "gap:4px;" }, [
            pill(appRec.stage_label || appRec.stage, stageBadgeTone(appRec.stage)),
            el("span", { class: "font-mono text-mono-sm text-muted", style: "font-size:11px;", text: "Updated " + appRec.updated_at }),
          ]),
        ]),
        el("td", { class: "align-right" }, [
          el("div", { class: "vc-row", style: "justify-content:flex-end; flex-wrap:nowrap;" }, [
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-outline vc-btn-sm",
              text: "View Package",
              onClick: function () {
                state.selectedApplicationPacketId = appRec.id;
                renderScreen();
              },
            }),
            nextAct
              ? el("button", {
                  type: "button",
                  class: "vc-btn vc-btn-sm " + nextAct.tone,
                  text: nextAct.label,
                  onClick: function () {
                    runAdmissionAction(
                      appRec.id,
                      nextAct.action,
                      appRec.applicant_name + " (" + appRec.home_short_name + "): " + nextAct.label
                    );
                  },
                })
              : appRec.stage === "ADMITTED"
              ? el("button", {
                  type: "button",
                  class: "vc-btn vc-btn-success vc-btn-sm",
                  text: "Open Resident Profile →",
                  onClick: function () { navigateTo("census", { residentId: appRec.applicant_key }); },
                })
              : null,
          ]),
        ]),
      ]);
    });

    main.appendChild(
      el("section", { class: "vc-card", style: "padding:0; overflow:hidden;" }, [
        el("div", { class: "vc-row-between", style: "padding:16px 20px; border-bottom:1px solid var(--vc-outline-variant);" }, [
          el("div", { class: "vc-row", role: "group", "aria-label": "Filter by application stage" },
            stageFilters.map(function (sf) {
              return el("button", {
                type: "button",
                class: "vc-chip" + (state.admissionsStageFilter === sf.id ? " active" : ""),
                style: "min-height:36px; padding:5px 12px;",
                text: sf.label,
                onClick: function () { state.admissionsStageFilter = sf.id; renderScreen(); },
              });
            })
          ),
          el("span", { class: "font-mono text-mono-sm text-muted", text: stageFiltered.length + " applications shown" }),
        ]),
        stageFiltered.length === 0
          ? el("div", { style: "padding:32px; text-align:center;" }, [
              el("span", { class: "font-body text-body-md text-muted", text: "No applications match the selected home and stage filter." }),
            ])
          : el("div", { class: "vc-table-wrap" }, [
              el("table", { class: "vc-table" }, [
                el("thead", {}, [
                  el("tr", {}, [
                    el("th", { text: "Applicant & Eligibility" }),
                    el("th", { text: "Target Home & Packet" }),
                    el("th", { text: "Priority & Waitlist" }),
                    el("th", { text: "Application Stage" }),
                    el("th", { class: "align-right", text: "Actions" }),
                  ]),
                ]),
                el("tbody", {}, tableRows),
              ]),
            ]),
      ])
    );
  }

  // ---- VIEW C: VETERAN & FAMILY APPLICATION STATUS & WAITLIST TRACKER ----
  function renderVeteranWaitlistTracker(main) {
    const apps = state.data.admissions_applications || [];

    // Build distinct applicant list preserving newest submissions first
    const applicantOrder = [];
    const applicantMap = {};
    apps.forEach(function (a) {
      if (!applicantMap[a.applicant_key]) {
        applicantMap[a.applicant_key] = {
          key: a.applicant_key,
          name: a.applicant_name,
          service_era: a.service_era,
          applicant_label: a.applicant_label,
          priority_label: a.priority_label,
          priority_statute: a.priority_statute,
          estimated_monthly_fee: a.estimated_monthly_fee,
          poa: a.poa,
          applications: [],
        };
        applicantOrder.push(a.applicant_key);
      }
      applicantMap[a.applicant_key].applications.push(a);
    });

    if (!applicantMap[state.trackerApplicantKey] && applicantOrder.length) {
      state.trackerApplicantKey = applicantOrder[0];
    }
    const activeApplicant = applicantMap[state.trackerApplicantKey];
    const prof = getActiveProfile();
    const isPublicOrFamily = prof.role_group === "public" || prof.role_group === "family";

    function buildPublicTrackingLookupCard() {
      const codeInput = el("input", {
        type: "text",
        class: "vc-input",
        id: "vc-public-lookup-code",
        placeholder: "Packet ID (e.g. PKT-QUINCY-2027-041)",
        value: state.publicLookupCode || "",
        "aria-label": "Application packet reference ID",
        style: "max-width:260px;",
        onInput: function (e) { state.publicLookupCode = e.target.value; },
      });
      const lastInput = el("input", {
        type: "text",
        class: "vc-input",
        id: "vc-public-lookup-last",
        placeholder: "Veteran Last Name (optional)",
        value: state.publicLookupLastName || "",
        "aria-label": "Veteran last name (optional verification)",
        style: "max-width:220px;",
        onInput: function (e) { state.publicLookupLastName = e.target.value; },
      });

      async function submitLookup() {
        const code = (state.publicLookupCode || "").trim();
        if (!code) {
          state.publicLookupMessage = "Enter a packet reference ID such as PKT-QUINCY-2027-041.";
          state.publicLookupTone = "warning";
          renderScreen();
          return;
        }
        const resp = await apiPost("/api/valorcare/intake/lookup", {
          tracking_code: code,
          last_name: (state.publicLookupLastName || "").trim(),
        });
        if (resp.ok && resp.data.state) {
          state.data = resp.data.state;
          if (resp.data.applicant_key) state.trackerApplicantKey = resp.data.applicant_key;
          state.publicLookupMessage = "Verified packet " + code.toUpperCase() + " — showing your linked Illinois Veterans' Home applications.";
          state.publicLookupTone = "success";
          showToast("Application packet verified.");
          renderScreen();
        } else {
          state.publicLookupMessage = (resp.data && resp.data.detail) || "No matching application found for that packet ID.";
          state.publicLookupTone = "warning";
          renderScreen();
        }
      }

      codeInput.addEventListener("keydown", function (e) { if (e.key === "Enter") submitLookup(); });
      lastInput.addEventListener("keydown", function (e) { if (e.key === "Enter") submitLookup(); });

      return el("section", { class: "vc-card vc-stack-sm", "aria-label": "Track an existing application by packet ID" }, [
        el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:8px;" }, [
          el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
            el("strong", { class: "font-title text-title-md text-on-surface", text: "Track an Existing Application by Packet Reference ID" }),
            el("span", {
              class: "font-body text-body-sm text-muted",
              text: "Returning family or veteran? Enter your packet ID to view only your private multi-home status & live waitlist rank (sample ID: PKT-QUINCY-2027-041).",
            }),
          ]),
          pill("Private Session Lookup", "secondary", "lock"),
        ]),
        el("div", { class: "vc-row", style: "flex-wrap:wrap; gap:8px;" }, [
          codeInput,
          lastInput,
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-primary vc-btn-sm",
            id: "vc-public-lookup-btn",
            onClick: submitLookup,
          }, [icon("search"), el("span", { text: "Find My Application" })]),
        ]),
        state.publicLookupMessage
          ? el("span", {
              class: "font-body text-body-sm " + (state.publicLookupTone === "success" ? "text-success" : "text-warning"),
              text: state.publicLookupMessage,
            })
          : null,
      ]);
    }

    if (isPublicOrFamily) {
      main.appendChild(buildPublicTrackingLookupCard());
    }

    if (!activeApplicant) {
      const isPublic = isPublicOrFamily;
      main.appendChild(
        el("section", { class: "vc-card vc-stack-sm" }, [
          el("strong", {
            class: "font-title text-title-md text-on-surface",
            text: isPublic ? "No Applications Loaded in This Browser Session Yet" : "No Submitted Applications Yet",
          }),
          el("span", {
            class: "font-body text-body-md text-muted",
            text: isPublic
              ? "To protect veteran privacy, only applications submitted in this session or unlocked above with your reference code are shown."
              : "Start a New Application Interview to apply to one or more Illinois Veterans' Homes.",
          }),
          el("div", { class: "vc-row" }, [
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-primary vc-btn-sm",
              text: "Start New Veteran Application",
              onClick: function () { state.intakeView = "interview"; renderScreen(); },
            }),
          ]),
        ])
      );
      return;
    }

    const myApps = activeApplicant.applications;
    const waitlistedCount = myApps.filter(function (a) { return a.stage === "WAITLISTED"; }).length;
    const bedOfferCount = myApps.filter(function (a) { return a.stage === "BED_OFFERED"; }).length;
    const admittedApp = myApps.find(function (a) { return a.stage === "ADMITTED"; });

    // 1. Clean Applicant Selector + Statutory Summary Card
    main.appendChild(
      el("section", { class: "vc-card", "aria-label": "Veteran Application and Waitlist Status" }, [
        el("div", { class: "vc-row-between" }, [
          el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
            el("h2", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "My Applications & Live Waitlist Tracker" }),
            el("span", { class: "font-body text-body-md text-muted", text: "Track every Illinois Veterans' Home you applied to, your priority tier, and live waitlist position in one place." }),
          ]),
          pill(myApps.length + (myApps.length === 1 ? " Home Applied" : " Homes Applied"), "primary"),
        ]),
        el(
          "div",
          { class: "vc-row", role: "group", "aria-label": "Select applicant to view status" },
          applicantOrder.map(function (akey) {
            const info = applicantMap[akey];
            return el("button", {
              type: "button",
              class: "vc-chip" + (state.trackerApplicantKey === akey ? " active" : ""),
              text: info.name + " (" + info.applications.length + (info.applications.length === 1 ? " home)" : " homes)"),
              onClick: function () { state.trackerApplicantKey = akey; renderScreen(); },
            });
          })
        ),
        el("div", { class: "vc-home-snapshot" }, [
          el("div", { class: "vc-stack-xs", style: "flex:1; min-width:260px;" }, [
            el("div", { class: "vc-row", style: "gap:8px;" }, [
              el("span", { class: "font-title text-title-md text-on-surface", text: activeApplicant.name }),
              pill(activeApplicant.priority_label || "Priority Active", "secondary"),
              admittedApp
                ? pill("Admitted at " + admittedApp.home_short_name, "success", "check_circle")
                : bedOfferCount > 0
                ? pill(bedOfferCount + " Bed Offer Ready", "tertiary", "notifications_active")
                : waitlistedCount > 0
                ? pill("Waitlisted at " + waitlistedCount + (waitlistedCount === 1 ? " Home" : " Homes"), "primary", "hourglass_top")
                : pill("Under Review", "warning"),
            ]),
            el("span", {
              class: "font-body text-body-md text-muted",
              text: activeApplicant.service_era + " • " + activeApplicant.estimated_monthly_fee,
            }),
          ]),
          el("span", {
            class: "font-mono text-mono-sm text-muted",
            text: "POA / Contact: " + activeApplicant.poa,
          }),
        ]),
      ])
    );

    // 2. Serene Per-Home Application & Waitlist Cards
    const cardsGrid = el(
      "section",
      { class: "vc-stack", "aria-label": "Applications by Illinois Veterans Home" },
      myApps.map(function (appRec) {
        const isWaitlisted = appRec.stage === "WAITLISTED";
        const isBedOffered = appRec.stage === "BED_OFFERED";
        const isAdmitted = appRec.stage === "ADMITTED";
        const isClosed = appRec.stage === "WITHDRAWN_ADMITTED_ELSEWHERE" || appRec.stage === "WITHDRAWN_BY_APPLICANT";

        return el("article", { class: "vc-card vc-card-lg", style: isClosed ? "opacity:0.78;" : "" }, [
          el("div", { class: "vc-row-between" }, [
            el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
              el("div", { class: "vc-row", style: "gap:8px;" }, [
                el("h3", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: appRec.home_name }),
                pill(appRec.care_level_label, "secondary"),
              ]),
              el("span", {
                class: "font-mono text-mono-sm text-muted",
                text: "Reference " + appRec.packet_id + " • Submitted " + appRec.submitted_at,
              }),
            ]),
            pill(appRec.stage_label || appRec.stage, stageBadgeTone(appRec.stage)),
          ]),

          // Visual 5-Step Progress Stepper
          renderStageStepper(appRec.stage),

          // Prominent Live Waitlist Counter Callout (when Waitlisted)
          isWaitlisted && appRec.waitlist_position
            ? el("div", { class: "vc-waitlist-callout", role: "status" }, [
                el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
                  el("span", { class: "font-label text-label-sm", text: "LIVE CHRONOLOGICAL WAITLIST POSITION (" + appRec.care_level_label.toUpperCase() + ")" }),
                  el("div", { class: "vc-waitlist-rank-box" }, [
                    el("span", { class: "vc-waitlist-rank-num", text: "#" + appRec.waitlist_position }),
                    el("span", {
                      class: "font-title text-title-md text-on-surface",
                      text: "of " + appRec.waitlist_total + " on the " + appRec.home_short_name + " Waitlist",
                    }),
                  ]),
                  el("span", {
                    class: "font-body text-body-md text-pretty",
                    text:
                      (appRec.waitlist_ahead === 0
                        ? "You are next in line for the next open bed! "
                        : appRec.waitlist_ahead + (appRec.waitlist_ahead === 1 ? " applicant ahead of you. " : " applicants ahead of you. ")) +
                      "Estimated wait: " +
                      (appRec.estimated_wait || "3–5 weeks") +
                      " • " +
                      appRec.priority_short_label +
                      " (strictly first-come, first-served within tier).",
                  }),
                ]),
                pill("ISP Background Cleared ✓", "success", "verified_user"),
              ])
            : null,

          // Prominent Bed Offer Callout (when Bed Offered)
          isBedOffered
            ? el("div", { class: "vc-bed-offer-callout", role: "status" }, [
                el("div", { class: "vc-stack-xs", style: "gap:2px; flex:1; min-width:240px;" }, [
                  el("span", { class: "font-label text-label-sm", text: "BED OFFER READY — 48-HOUR RESPONSE WINDOW" }),
                  el("span", { class: "font-title text-title-md text-on-surface", text: "A " + appRec.care_level_label + " bed is open at " + appRec.home_short_name }),
                  el("span", {
                    class: "font-body text-body-md",
                    text: "Clinical Refresh: " + appRec.clinical_refresh_status + " • Fee Worksheet: " + appRec.estimated_monthly_fee + ". Accepting automatically closes sibling waitlists.",
                  }),
                ]),
                el("div", { class: "vc-row", style: "flex-wrap:wrap; gap:8px;" }, [
                  el("button", {
                    type: "button",
                    class: "vc-btn vc-btn-success",
                    onClick: function () {
                      runAdmissionAction(
                        appRec.id,
                        "complete_admission",
                        appRec.applicant_name + " accepted bed offer & admitted to " + appRec.home_short_name
                      );
                    },
                  }, [icon("check_circle"), el("span", { text: "Accept Bed Offer & Move In" })]),
                  el("button", {
                    type: "button",
                    class: "vc-btn vc-btn-outline",
                    onClick: function () {
                      runAdmissionAction(
                        appRec.id,
                        "decline_offer",
                        "Declined bed offer at " + appRec.home_short_name + " — returned to waitlist while keeping sibling home applications active."
                      );
                    },
                  }, [icon("undo"), el("span", { text: "Decline Offer (Keep Other Homes)" })]),
                ]),
              ])
            : null,

          // Admitted Welcome Banner
          isAdmitted
            ? el("div", { class: "vc-rule-banner success" }, [
                el("div", { class: "vc-row-between" }, [
                  el("span", { class: "font-label text-label-md", text: "Welcome Home — Resident Contract Executed & Active Nursing Floor Chart Live at " + appRec.home_short_name }),
                  el("button", {
                    type: "button",
                    class: "vc-btn vc-btn-primary vc-btn-sm",
                    text: "Open Resident Profile →",
                    onClick: function () { navigateTo("census", { residentId: appRec.applicant_key }); },
                  }),
                ]),
              ])
            : null,

          // Current Stage Detail (when in Submitted / Adjutant / ARC Review / Closed)
          !isWaitlisted && !isBedOffered && !isAdmitted
            ? el("div", { class: "vc-card-low vc-row-between" }, [
                el("span", { class: "font-body text-body-md text-on-surface", text: appRec.stage_description || "" }),
                !isClosed && appRec.waitlist_total
                  ? el("span", {
                      class: "font-mono text-mono-sm text-muted",
                      text: "Current Home Waitlist: " + appRec.waitlist_total + " (" + (appRec.estimated_wait || "3–6 weeks") + ")",
                    })
                  : null,
              ])
            : null,

          // Clean Footer with Adjutant Contact & Packet Action
          el("div", { class: "vc-row-between", style: "padding-top:4px; border-top:1px solid var(--vc-outline-variant);" }, [
            el("span", { class: "font-mono text-mono-sm text-muted", text: appRec.adjutant_office }),
            el("div", { class: "vc-row" }, [
              el("button", {
                type: "button",
                class: "vc-btn vc-btn-outline vc-btn-sm",
                text: "View Submitted Packet",
                onClick: function () {
                  state.selectedApplicationPacketId = appRec.id;
                  renderScreen();
                },
              }),
              !isClosed && !isAdmitted
                ? el("button", {
                    type: "button",
                    class: "vc-btn vc-btn-outline vc-btn-sm",
                    text: "Withdraw Home",
                    onClick: function () {
                      runAdmissionAction(
                        appRec.id,
                        "withdraw",
                        "Application withdrawn from " + appRec.home_short_name
                      );
                    },
                  })
                : null,
            ]),
          ]),
        ]);
      })
    );
    main.appendChild(cardsGrid);
  }

  // ---- SHARED MODAL: HOME-SPECIFIC OFFICIAL ADMISSION PACKAGE (IL 497-0290 & 497-0462) ----
  function renderApplicationPacketModal(main, appRec) {
    const details = appRec.form_details || {};
    const signoffs = appRec.signoffs || {};
    const nextAct = nextStageActionFor(appRec);

    const modal = el(
      "div",
      {
        class: "vc-modal-backdrop",
        role: "dialog",
        "aria-modal": "true",
        "aria-label": "Official Admission Package " + appRec.packet_id,
        onClick: function (e) {
          if (e.target === modal) {
            state.selectedApplicationPacketId = null;
            renderScreen();
          }
        },
      },
      [
        el("div", { class: "vc-modal-sheet" }, [
          el("div", { class: "vc-modal-head" }, [
            el("div", { class: "vc-stack-xs" }, [
              el("span", { class: "font-title text-title-lg", style: "color:#ffffff;", text: appRec.home_name + " — Admission Package" }),
              el("span", {
                class: "font-mono text-mono-sm",
                style: "color:rgba(255,255,255,0.88);",
                text: "Reference " + appRec.packet_id + " • Admission & Health Application",
              }),
            ]),
            el(
              "button",
              {
                type: "button",
                class: "vc-drawer-close",
                "aria-label": "Close package viewer",
                onClick: function () { state.selectedApplicationPacketId = null; renderScreen(); },
              },
              [icon("close")]
            ),
          ]),
          el("div", { class: "vc-modal-body" }, [
            // Top Status & Waitlist Summary Strip
            el("div", { class: "vc-card-low vc-row-between" }, [
              el("div", { class: "vc-row", style: "gap:8px;" }, [
                pill(appRec.stage_label || appRec.stage, stageBadgeTone(appRec.stage)),
                pill(appRec.priority_short_label || "Tier " + appRec.priority_tier, "secondary"),
                appRec.stage === "WAITLISTED" && appRec.waitlist_position
                  ? pill("Waitlist #" + appRec.waitlist_position + " of " + appRec.waitlist_total, "primary", "hourglass_top")
                  : null,
              ]),
              el("span", { class: "font-mono text-mono-sm text-muted", text: appRec.adjutant_office }),
            ]),

            renderStageStepper(appRec.stage),

            // Form IL 497-0290 & IL 497-0462 Structured Fields
            el("div", { class: "vc-grid-2" }, [
              el("div", { class: "vc-extracted-row filled" }, [
                el("span", { class: "font-label text-label-sm text-primary", text: "APPLICANT & MILITARY SERVICE" }),
                el("span", { class: "font-body text-body-md text-on-surface", text: appRec.applicant_name + " • " + appRec.dob }),
                el("span", { class: "font-body text-body-md text-muted", text: appRec.service_era + " • " + (details.discharge_type || "Honorable") }),
              ]),
              el("div", { class: "vc-extracted-row filled" }, [
                el("span", { class: "font-label text-label-sm text-primary", text: "CARE LEVEL & RESIDENCY" }),
                el("span", { class: "font-body text-body-md text-on-surface", text: appRec.care_level_label }),
                el("span", { class: "font-body text-body-md text-muted", text: (details.il_residency_12mo || "IL Residency Verified") + " • POA: " + appRec.poa }),
              ]),
              el("div", { class: "vc-extracted-row filled" }, [
                el("span", { class: "font-label text-label-sm text-primary", text: "ESTIMATED MONTHLY FEE & VA BENEFITS" }),
                el("span", { class: "font-body text-body-md text-on-surface", text: appRec.estimated_monthly_fee }),
                el("span", { class: "font-body text-body-md text-muted", text: (details.medicare_ab || "Medicare A/B") + " • " + (details.advance_directives || "POA on File") }),
              ]),
              el("div", { class: "vc-extracted-row alert-filled" }, [
                el("span", { class: "font-label text-label-sm text-error", text: "HEALTH PROFILE, MEDICATIONS & ALLERGIES" }),
                el("span", { class: "font-body text-body-md text-on-surface", text: appRec.diagnosis + " • Allergies: " + appRec.allergies }),
                el("span", { class: "font-body text-body-md text-muted", text: "Meds: " + ((appRec.reconciled_meds || []).join(", ") || "Per H&P") }),
              ]),
              el("div", { class: "vc-extracted-row filled" }, [
                el("span", { class: "font-label text-label-sm text-primary", text: "IMMUNIZATIONS, DAILY LIVING & FALL SCREEN" }),
                el("span", { class: "font-body text-body-md text-on-surface", text: (details.vaccinations || "Current") + " • DME: " + (details.dme_equipment || "None") }),
                el("span", { class: "font-body text-body-md text-muted", text: (details.adls_summary || "") + " • " + (details.behavioral_screen || "") }),
              ]),
              el("div", { class: "vc-extracted-row filled" }, [
                el("span", { class: "font-label text-label-sm text-primary", text: "CLEARANCES & MEDICAL UPDATES" }),
                el("span", { class: "font-body text-body-md text-on-surface", text: "ISP Background: " + appRec.isp_background_status }),
                el("span", { class: "font-body text-body-md text-muted", text: "Clinical Docs: " + appRec.clinical_refresh_status }),
              ]),
            ]),

            // Per-Location Official State of Illinois Packet Checklist (Forms, Required Docs & Admission-Day Gates)
            (function () {
              const chk = appRec.state_packet_checklist || null;
              if (!chk) return null;
              return el("div", { class: "vc-card-low vc-stack-sm", style: "gap:10px; border-left:4px solid var(--vc-primary);" }, [
                el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:8px;" }, [
                  el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
                    el("span", { class: "font-label text-label-sm text-primary", text: "STATE OF ILLINOIS LOCATION PACKET CHECKLIST (" + chk.home_short_name.toUpperCase() + ")" }),
                    el("span", {
                      class: "font-mono text-mono-sm text-muted",
                      text:
                        chk.adjutant_address +
                        " • Phone: " +
                        chk.adjutant_phone +
                        (chk.adjutant_fax ? " • Fax: " + chk.adjutant_fax : ""),
                    }),
                  ]),
                  pill(
                    chk.verified_count + " / " + chk.required_count + " Required Docs Ready",
                    chk.completeness_ready ? "success" : "warning"
                  ),
                ]),
                el("span", { class: "font-body text-body-sm text-on-surface", text: chk.statutory_standard }),

                // Official State & Federal VA Forms
                el("div", { class: "vc-stack-xs", style: "gap:4px;" }, [
                  el("span", { class: "font-label text-label-sm text-primary", text: "REQUIRED STATE & VA FORMS (" + (chk.state_and_va_forms || []).length + ")" }),
                  el(
                    "div",
                    { class: "vc-grid-2", style: "gap:6px;" },
                    (chk.state_and_va_forms || []).map(function (frm) {
                      return el("div", { style: "background:#ffffff; border:1px solid var(--vc-outline-variant); border-radius:6px; padding:7px 10px;" }, [
                        el("div", { class: "vc-row-between", style: "gap:6px;" }, [
                          el("strong", { class: "font-label text-label-sm text-primary", text: frm.code }),
                          el("span", { class: "font-mono text-mono-sm text-muted", style: "font-size:10px;", text: frm.status }),
                        ]),
                        el("div", { class: "font-body text-body-sm text-on-surface", text: frm.title }),
                        el("div", { class: "font-body text-body-sm text-muted", style: "font-size:11px;", text: frm.completed_by }),
                      ]);
                    })
                  ),
                ]),

                // Required Supporting Documents with Direct Links to Uploaded Files
                el("div", { class: "vc-stack-xs", style: "gap:5px;" }, [
                  el("span", { class: "font-label text-label-sm text-primary", text: "REQUIRED SUPPORTING DOCUMENTS (" + chk.care_level_label.toUpperCase() + ")" }),
                  ...(chk.required_documents || []).map(function (docReq) {
                    const uf = docReq.uploaded_file || null;
                    return el("div", {
                      class: "vc-row-between",
                      style: "background:#ffffff; border:1px solid var(--vc-outline-variant); border-radius:6px; padding:7px 10px; gap:8px; flex-wrap:wrap;",
                    }, [
                      el("div", { class: "vc-stack-xs", style: "gap:2px; flex:1; min-width:220px;" }, [
                        el("div", { class: "vc-row", style: "gap:6px; flex-wrap:wrap;" }, [
                          icon(docReq.verified ? "check_circle" : "pending", docReq.verified ? "text-success" : "text-warning"),
                          el("strong", { class: "font-label text-label-sm text-on-surface", text: docReq.title }),
                          pill(docReq.verified ? "Verified ✓" : "Pending Upload", docReq.verified ? "success" : "warning"),
                        ]),
                        el("span", { class: "font-mono text-mono-sm text-muted", style: "font-size:11px;", text: docReq.statute + " • " + docReq.validity }),
                      ]),
                      uf && uf.url
                        ? el("a", {
                            href: uf.url,
                            target: "_blank",
                            rel: "noopener noreferrer",
                            class: "vc-btn vc-btn-outline vc-btn-sm",
                            style: "text-decoration:none; min-height:28px; padding:2px 8px;",
                          }, [icon("picture_as_pdf"), el("span", { text: uf.filename + (uf.version > 1 ? " (v" + uf.version + ")" : "") })])
                        : null,
                    ]);
                  }),
                ]),

                // Admission-Day Statutory Gates
                el("div", { class: "vc-stack-xs", style: "gap:4px;" }, [
                  el("span", { class: "font-label text-label-sm text-primary", text: "MOVE-IN DAY CHECKLIST" }),
                  el(
                    "div",
                    { class: "vc-grid-2", style: "gap:6px;" },
                    (chk.admission_day_gates || []).map(function (gate) {
                      return el("div", { style: "background:rgba(255,255,255,0.72); border:1px solid var(--vc-outline-variant); border-radius:12px; padding:9px 12px;" }, [
                        el("strong", { class: "font-label text-label-sm text-on-surface", style: "display:block;", text: gate.title }),
                        el("span", { class: "font-body text-body-sm text-muted", style: "font-size:11.5px;", text: gate.timing }),
                      ]);
                    })
                  ),
                ]),
                el("span", { class: "font-mono text-mono-sm text-muted", text: chk.move_in_reminder }),
              ]);
            })(),

            // Attached Packet Files (direct links to actual uploaded files or verified static PDFs)
            el("div", { class: "vc-card-low vc-stack-xs" }, [
              el("span", { class: "font-label text-label-sm text-primary", text: "ATTACHED PACKET FILES (" + (appRec.attachments || []).length + ") — CLICK ANY DOCUMENT TO OPEN" }),
              el(
                "div",
                { class: "vc-row", style: "gap:8px; flex-wrap:wrap;" },
                (appRec.attachments || []).map(function (att) {
                  let docUrl = att.url || "";
                  if (!docUrl) {
                    const knownDocs = new Set([
                      "DD-214_Honorable_Discharge.pdf",
                      "Recent_HP_and_90Day_Progress_Notes.pdf",
                      "Healthcare_Financial_POA_LivingWill.pdf",
                      "VA_Benefits_Rating_and_Medicare_Verification.pdf",
                      "IDVA_2026_Admission_Application_IL497-0290.pdf",
                      "Illinois_POLST_Advance_Directive.pdf",
                      "Sullivan_DD214_USN_Korea.pdf",
                      "Sullivan_HP_90Day_Notes.pdf",
                      "Sullivan_POA_Directives.pdf",
                    ]);
                    let targetFile = knownDocs.has(att.filename) ? att.filename : "";
                    if (!targetFile) {
                      const low = ((att.label || "") + " " + (att.filename || "")).toLowerCase();
                      if (low.includes("dd-214") || low.includes("dd214") || low.includes("discharge")) {
                        targetFile = "DD-214_Honorable_Discharge.pdf";
                      } else if (low.includes("poa") || low.includes("living will") || low.includes("directive")) {
                        targetFile = "Healthcare_Financial_POA_LivingWill.pdf";
                      } else if (low.includes("polst")) {
                        targetFile = "Illinois_POLST_Advance_Directive.pdf";
                      } else if (low.includes("va ") || low.includes("medicare") || low.includes("benefit")) {
                        targetFile = "VA_Benefits_Rating_and_Medicare_Verification.pdf";
                      } else {
                        targetFile = "Recent_HP_and_90Day_Progress_Notes.pdf";
                      }
                    }
                    docUrl = "/static/docs/" + targetFile;
                  }
                  return el(
                    "a",
                    {
                      href: docUrl,
                      target: "_blank",
                      rel: "noopener noreferrer",
                      class: "vc-pill " + (att.verified ? "success" : "warning"),
                      style: "text-decoration:none; cursor:pointer;",
                      title: "Open " + (att.filename || att.label) + " in a new tab",
                    },
                    [
                      icon(att.verified ? "picture_as_pdf" : "pending"),
                      el("span", { text: att.label + " (" + att.filename + (att.version > 1 ? " v" + att.version : "") + ")" }),
                    ]
                  );
                })
              ),
            ]),

            // 4 Official Sign-Offs
            el("div", { class: "vc-card-low vc-stack-sm" }, [
              el("span", { class: "font-label text-label-sm text-primary", text: "FACILITY REVIEW & SIGN-OFFS" }),
              el("div", { class: "vc-grid-4", style: "gap:8px;" }, [
                el("div", { class: "vc-mini-kpi" }, [
                  el("span", { class: "font-label text-label-sm text-muted", style: "display:block;", text: "Applicant / Rep" }),
                  el("span", { class: "font-mono text-mono-sm text-on-surface", text: signoffs.applicant_rep || "Pending" }),
                ]),
                el("div", { class: "vc-mini-kpi" }, [
                  el("span", { class: "font-label text-label-sm text-muted", style: "display:block;", text: "Adjutant" }),
                  el("span", { class: "font-mono text-mono-sm text-on-surface", text: signoffs.adjutant || "Pending" }),
                ]),
                el("div", { class: "vc-mini-kpi" }, [
                  el("span", { class: "font-label text-label-sm text-muted", style: "display:block;", text: "Medical Officer / ARC" }),
                  el("span", { class: "font-mono text-mono-sm text-on-surface", text: signoffs.medical_officer || "Pending" }),
                ]),
                el("div", { class: "vc-mini-kpi" }, [
                  el("span", { class: "font-label text-label-sm text-muted", style: "display:block;", text: "Administrator" }),
                  el("span", { class: "font-mono text-mono-sm text-on-surface", text: signoffs.administrator || "Pending" }),
                ]),
              ]),
            ]),

            // Chronological Application Audit Timeline
            el("div", { class: "vc-stack-xs" }, [
              el("span", { class: "font-label text-label-sm text-primary", text: "APPLICATION AUDIT TIMELINE" }),
              el(
                "div",
                { class: "vc-timeline-list" },
                (appRec.timeline || []).map(function (ev) {
                  return el("div", { class: "vc-timeline-item" }, [
                    el("span", { class: "font-mono text-mono-sm text-muted", text: ev.time }),
                    el("span", { class: "font-body text-body-md text-on-surface", text: ev.label }),
                  ]);
                })
              ),
            ]),
          ]),
          el("div", { class: "vc-modal-foot" }, [
            el("span", { class: "font-mono text-mono-sm text-muted", text: "Packet ID: " + appRec.packet_id + " • " + appRec.home_short_name }),
            el("div", { class: "vc-row" }, [
              el("button", {
                type: "button",
                class: "vc-btn vc-btn-outline vc-btn-sm",
                text: "Print Packet",
                onClick: function () { window.print(); },
              }),
              nextAct && state.intakeView === "queue"
                ? el("button", {
                    type: "button",
                    class: "vc-btn vc-btn-sm " + nextAct.tone,
                    text: nextAct.label,
                    onClick: function () {
                      runAdmissionAction(
                        appRec.id,
                        nextAct.action,
                        appRec.applicant_name + " (" + appRec.home_short_name + "): " + nextAct.label
                      );
                    },
                  })
                : null,
              el("button", {
                type: "button",
                class: "vc-btn vc-btn-primary vc-btn-sm",
                text: "Close",
                onClick: function () { state.selectedApplicationPacketId = null; renderScreen(); },
              }),
            ]),
          ]),
        ]),
      ]
    );
    main.appendChild(modal);
  }

  function renderTransferSafetyReview(main, overlay, assets) {
    const km = overlay.know_me_card || {};
    main.appendChild(
      el("section", { class: "vc-grid-3", "aria-label": "Hospital Transfer Safety Verification" }, [
        el("div", { class: "vc-card", style: "justify-content:space-between;" }, [
          el("div", { class: "vc-stack-sm" }, [
            el("div", { class: "vc-row-between" }, [
              el("span", { class: "font-title text-title-md text-on-surface", text: "1. Smudged Fax Dose Check" }),
              pill(overlay.intake_med_confirmed ? "Verified" : "Hold", overlay.intake_med_confirmed ? "success" : "warning"),
            ]),
            el("img", {
              src: assets.carvedilol_crop_url,
              alt: "Cropped hospital transfer fax showing Carvedilol 12.5 mg PO BID",
              class: "vc-scan-img",
            }),
            el("p", {
              class: "font-body text-body-md text-muted text-pretty",
              style: "margin:0;",
              text: overlay.intake_med_confirmed
                ? "Confirmed by Nursing: Carvedilol 12.5 mg PO BID verified against original fax scan."
                : "Unclear decimal flagged on Carvedilol ('12 5 mg'). Confirm 12.5 mg PO BID directly against scan.",
            }),
          ]),
          el("button", {
            type: "button",
            class: "vc-btn " + (overlay.intake_med_confirmed ? "vc-btn-success" : "vc-btn-primary"),
            disabled: !!overlay.intake_med_confirmed,
            text: overlay.intake_med_confirmed ? "Carvedilol 12.5 mg Confirmed ✓" : "Confirm Carvedilol 12.5 mg PO BID",
            onClick: async function () {
              const resp = await apiPost("/api/moment02/quick-action", { agent: "care", event_name: "confirm_carvedilol_dose" });
              if (resp.ok) {
                showToast("Carvedilol 12.5 mg confirmed — VA Survey Readiness updated.");
                await refreshState();
              }
            },
          }),
        ]),
        el("div", { class: "vc-card" }, [
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-title text-title-md text-on-surface", text: "2. Unaltered IDPH POLST" }),
            pill("Original Scan Only", "secondary"),
          ]),
          el("img", {
            src: assets.polst_scan_url,
            alt: "Unaltered original IDPH POLST scan",
            class: "vc-scan-img",
          }),
          el("p", {
            class: "font-body text-body-md text-muted text-pretty",
            style: "margin:0;",
            text: "Advance directives are never auto-transcribed; clinicians verify original handwritten checkboxes directly.",
          }),
        ]),
        el("div", { class: "vc-card", style: "justify-content:space-between;" }, [
          el("div", { class: "vc-stack-sm" }, [
            el("span", { class: "font-title text-title-md text-on-surface", text: "3. Ray's \"Know Me\" Dignity Card" }),
            el("div", { class: "vc-extracted-list" }, [
              el("div", { class: "vc-extracted-row filled" }, [
                el("span", { class: "font-label text-label-sm text-muted", text: "PREFERRED NAME & SERVICE" }),
                el("span", { class: "font-body text-body-md text-on-surface", text: (km.goes_by || "Ray") + " • " + (km.service_honor || "U.S. Army, Vietnam") }),
              ]),
              el("div", { class: "vc-extracted-row filled" }, [
                el("span", { class: "font-label text-label-sm text-muted", text: "HEARING & APPROACH" }),
                el("span", { class: "font-body text-body-md text-on-surface", text: (km.hearing_cue || "") + " • " + (km.comfort_cue || "") }),
              ]),
              el("div", { class: "vc-extracted-row filled" }, [
                el("span", { class: "font-label text-label-sm text-muted", text: "FAVORITES" }),
                el("span", { class: "font-body text-body-md text-on-surface", text: km.favorites || "" }),
              ]),
            ]),
          ]),
          el("div", { class: "vc-stack-xs" }, [
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-sm " + (overlay.know_me_reviewer_approved ? "vc-btn-success" : "vc-btn-secondary"),
              disabled: !!overlay.know_me_reviewer_approved,
              text: overlay.know_me_reviewer_approved ? "Bilingual Reviewer Approved ✓" : "Approve as Bilingual Reviewer",
              onClick: async function () {
                await apiPost("/api/moment02/quick-action", { agent: "care", event_name: "approve_know_me_reviewer" });
                showToast("Bilingual reviewer approval recorded.");
                await refreshState();
              },
            }),
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-sm " + (overlay.know_me_family_approved ? "vc-btn-success" : "vc-btn-outline"),
              disabled: !!overlay.know_me_family_approved,
              text: overlay.know_me_family_approved ? "Carmen (Family) Approved ✓" : "Approve with Family (Carmen)",
              onClick: async function () {
                await apiPost("/api/moment02/quick-action", { agent: "care", event_name: "approve_know_me_family" });
                showToast("Carmen Delgado family approval recorded.");
                await refreshState();
              },
            }),
          ]),
        ]),
      ])
    );
  }

  // =========================================================================
  // SCREEN 3: Executive Resident Directory Cards + 3-Tab Resident Profile Modal
  // (Folds Bedside Vitals, 28-Day Weight Watch & Bilingual Family Outreach cleanly inside)
  // =========================================================================
  function residentInitials(fullName) {
    const clean = String(fullName || "").replace(/"[^"]*"/g, "").trim();
    if (clean.includes(",")) {
      const parts = clean.split(",");
      const first = (parts[1] || "").trim().split(/\s+/)[0] || "";
      const last = (parts[0] || "").trim().split(/\s+/)[0] || "";
      return ((first[0] || "") + (last[0] || "")).toUpperCase() || "VR";
    }
    const words = clean.split(/\s+/);
    return (((words[0] || "")[0] || "") + ((words[1] || "")[0] || "")).toUpperCase() || "VR";
  }

  function residentDisplayName(fullName) {
    const s = String(fullName || "").trim();
    if (!s.includes(",")) return s;
    const parts = s.split(",");
    return (parts[1] || "").trim() + " " + (parts[0] || "").trim();
  }

  function branchAvatarTone(branch) {
    const b = String(branch || "").toLowerCase();
    if (b.includes("usmc") || b.includes("marine")) return "usmc";
    if (b.includes("navy")) return "navy";
    if (b.includes("air") || b.includes("usaf")) return "usaf";
    return "army";
  }

  function renderCensusScreen(main) {
    const homes = state.data.homes;
    const allResidents = state.data.residents;

    const byHome = allResidents.filter((r) => state.censusHomeFilter === "all" || r.home_id === state.censusHomeFilter);
    const filtered = byHome.filter(function (r) {
      if (state.censusTagFilter === "attention") {
        const needsAttn =
          r.status_tone === "error" ||
          r.status_tone === "warning" ||
          (r.rounding && r.rounding.in_queue && r.rounding.badge_tone !== "success") ||
          (r.sbar && r.sbar.has_emar_conflict && !r.sbar.reviewed);
        if (!needsAttn) return false;
      } else if (state.censusTagFilter !== "all" && !(r.tags || []).includes(state.censusTagFilter)) {
        return false;
      }
      if (state.censusSearch.trim()) {
        const q = state.censusSearch.trim().toLowerCase();
        return (r.name + " " + r.room + " " + r.branch + " " + r.wing + " " + r.primary_dx + " " + r.poa).toLowerCase().includes(q);
      }
      return true;
    });

    const attentionCount = byHome.filter(function (r) {
      return (
        r.status_tone === "error" ||
        r.status_tone === "warning" ||
        (r.rounding && r.rounding.in_queue && r.rounding.badge_tone !== "success") ||
        (r.sbar && r.sbar.has_emar_conflict && !r.sbar.reviewed)
      );
    }).length;

    const searchInput = el("input", {
      id: "census-search-input",
      name: "census_search",
      type: "search",
      class: "vc-input",
      value: state.censusSearch,
      placeholder: "Search by veteran, room, branch, or family…",
      "aria-label": "Search residents",
      onInput: function (e) { state.censusSearch = e.target.value; renderScreen(); },
    });

    const homeChips = [
      el("button", {
        type: "button",
        class: "vc-chip" + (state.censusHomeFilter === "all" ? " active" : ""),
        text: "All 5 Homes (" + allResidents.length + ")",
        onClick: function () { state.censusHomeFilter = "all"; renderScreen(); },
      }),
    ].concat(
      homes.map(function (h) {
        const cnt = allResidents.filter((r) => r.home_id === h.id).length;
        return el("button", {
          type: "button",
          class: "vc-chip" + (state.censusHomeFilter === h.id ? " active" : ""),
          text: h.short_name.replace(" Home", "") + " (" + cnt + ")",
          onClick: function () { state.censusHomeFilter = h.id; renderScreen(); },
        });
      })
    );

    // 1. Calm Single Filter & Search Bar (Zero dense stat clutter)
    main.appendChild(
      el("section", { class: "vc-card", "aria-label": "Resident directory filters" }, [
        el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:10px;" }, [
          el("div", { class: "vc-row", style: "gap:6px;" }, homeChips),
          el("div", { class: "vc-search-wrap" }, [icon("search"), searchInput]),
        ]),
        el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:8px;" }, [
          el("div", { class: "vc-row", style: "gap:6px;" }, [
            el("button", {
              type: "button",
              class: "vc-chip" + (state.censusTagFilter === "all" ? " active" : ""),
              text: "All Residents (" + byHome.length + ")",
              onClick: function () { state.censusTagFilter = "all"; renderScreen(); },
            }),
            el("button", {
              type: "button",
              class: "vc-chip" + (state.censusTagFilter === "attention" ? " active" : ""),
              text: "Needs Check-In / Watch (" + attentionCount + ")",
              onClick: function () { state.censusTagFilter = "attention"; renderScreen(); },
            }),
            el("button", {
              type: "button",
              class: "vc-chip" + (state.censusTagFilter === "fall" ? " active" : ""),
              text: "Fall Precautions",
              onClick: function () { state.censusTagFilter = "fall"; renderScreen(); },
            }),
          ]),
          el("span", { class: "font-body text-body-sm text-muted", text: "Click any resident card to open full profile, bedside vitals, medications & family updates." }),
        ]),
      ])
    );

    // 2. Clean 3-Column Visual Resident Directory Card Grid
    main.appendChild(
      el(
        "section",
        { class: "vc-resident-grid", "aria-label": "Resident directory cards" },
        filtered.length === 0
          ? [
              el("div", { class: "vc-card" }, [
                el("p", { class: "font-body text-body-md text-muted", style: "margin:0;", text: "No residents match your current filter." }),
              ]),
            ]
          : filtered.map(function (r) {
              const resHome = getHomeById(r.home_id);
              const isUrgent =
                (r.sbar && r.sbar.has_emar_conflict && !r.sbar.reviewed) ||
                (r.rounding && r.rounding.badge_tone === "error");
              const isWatch =
                !isUrgent &&
                (r.status_tone === "warning" || (r.rounding && r.rounding.in_queue && r.rounding.badge_tone === "warning"));
              const badgeLabel = isUrgent
                ? (r.sbar && r.sbar.has_emar_conflict ? "Safety Alert" : "Check-In Due")
                : isWatch
                ? (r.rounding && r.rounding.badge_text ? r.rounding.badge_text : "Watch")
                : r.status_label;
              const badgeTone = isUrgent ? "error" : isWatch ? "warning" : r.status_tone || "success";

              const openProfile = function (tabName) {
                state.selectedResidentId = r.id;
                state.censusDetailModalResidentId = r.id;
                state.residentModalTab = tabName || "overview";
                resetRoundingDraftFor(r);
                renderScreen();
              };

              return el(
                "article",
                {
                  class: "vc-resident-card" + (isUrgent ? " urgent" : isWatch ? " attention" : ""),
                  role: "button",
                  tabindex: "0",
                  onClick: function () { openProfile("overview"); },
                  onKeydown: activateOnKey(function () { openProfile("overview"); }),
                },
                [
                  el("div", { class: "vc-stack-sm", style: "gap:12px;" }, [
                    el("div", { class: "vc-resident-card-head" }, [
                      el("div", { class: "vc-resident-card-ident" }, [
                        el("span", { class: "vc-resident-avatar " + branchAvatarTone(r.branch), text: residentInitials(r.name) }),
                        el("div", { class: "vc-resident-card-titles" }, [
                          el("h3", { class: "font-title text-title-md text-on-surface vc-resident-name", text: residentDisplayName(r.name) }),
                          el("span", {
                            class: "font-body text-body-sm text-muted vc-resident-sub",
                            text: r.branch + " • Age " + r.age + " • " + r.code_status,
                          }),
                        ]),
                      ]),
                      el("div", { style: "flex-shrink:0;" }, [pill(badgeLabel, badgeTone)]),
                    ]),

                    el("div", { class: "vc-stack-xs", style: "gap:3px;" }, [
                      el("span", {
                        class: "font-body text-body-md text-on-surface",
                        style: "font-weight:600;",
                        text: (resHome ? resHome.short_name.replace(" Home", "") + " • " : "") + r.wing + " — Rm " + r.room,
                      }),
                      el("span", { class: "font-body text-body-sm text-muted", text: r.primary_dx }),
                    ]),

                    el("div", { class: "vc-resident-vitals-strip" }, [
                      el("div", { class: "vc-resident-vitals-cell" }, [
                        el("span", { class: "font-label text-label-sm text-muted", text: "BP" }),
                        el("span", { class: "font-mono text-body-md text-on-surface tabular-nums", style: "font-weight:600;", text: r.vitals.bp }),
                      ]),
                      el("div", { class: "vc-resident-vitals-cell" }, [
                        el("span", { class: "font-label text-label-sm text-muted", text: "HR" }),
                        el("span", { class: "font-mono text-body-md text-on-surface tabular-nums", style: "font-weight:600;", text: r.vitals.hr.replace(" bpm", "") }),
                      ]),
                      el("div", { class: "vc-resident-vitals-cell" }, [
                        el("span", { class: "font-label text-label-sm text-muted", text: "SpO2" }),
                        el("span", { class: "font-mono text-body-md text-on-surface tabular-nums", style: "font-weight:600;", text: r.vitals.spo2 }),
                      ]),
                    ]),

                    (function () {
                      const isNoAllergy = !r.allergy || r.allergy.toUpperCase() === "NKDA" || r.allergy.toUpperCase() === "NKA";
                      const pills = [
                        isNoAllergy ? pill("NKDA", "neutral") : pill("Allergy: " + r.allergy, "error", "warning"),
                      ];
                      const firstPrec = (r.precautions || []).find(function (p) {
                        const lbl = (p.label || "").trim();
                        if (!lbl || lbl.toUpperCase() === "NKDA" || lbl.toUpperCase() === "NKA") return false;
                        if (!isNoAllergy && lbl.toLowerCase().includes(r.allergy.toLowerCase())) return false;
                        return true;
                      });
                      if (firstPrec) pills.push(pill(firstPrec.label, firstPrec.tone, firstPrec.icon));
                      return el("div", { class: "vc-row", style: "gap:6px;" }, pills);
                    })(),
                  ]),

                  el("div", { class: "vc-resident-card-foot" }, [
                    el("span", {
                      class: "font-body text-body-sm text-muted vc-resident-family",
                      text: "Family: " + (function () {
                        const raw = (r.poa || "").trim();
                        if (!raw.includes("•")) return raw;
                        const left = raw.split("•")[0].trim();
                        return left.includes("(") && !left.includes(")") ? left + ")" : left;
                      })(),
                    }),
                    el("span", {
                      class: "font-label text-label-md text-primary",
                      style: "display:inline-flex; align-items:center; gap:3px; flex-shrink:0;",
                    }, [el("span", { text: "Open Profile" }), icon("arrow_forward")]),
                  ]),
                ]
              );
            })
      )
    );

    // 3. Unified 3-Tab Resident Profile Modal (Overview • Bedside Vitals & Check-In • Medications & Family)
    if (state.censusDetailModalResidentId) {
      const detailRes = getResidentById(state.censusDetailModalResidentId);
      if (detailRes) {
        if (!state.roundingVitalsDraft || state.roundingResidentId !== detailRes.id) {
          resetRoundingDraftFor(detailRes);
        }
        const dHome = getHomeById(detailRes.home_id);
        const meds = detailRes.medications || [];
        const activeTab = state.residentModalTab || "overview";
        const closeDetailModal = function () {
          stopLiveMic();
          state.roundingMicActive = false;
          state.censusDetailModalResidentId = null;
          renderScreen();
        };

        // Bedside Check-In voice & save helpers inside modal
        const vDraft = state.roundingVitalsDraft;
        async function extractAndApplyModalCheckIn(textOverride) {
          const txt = (textOverride !== undefined ? textOverride : state.roundingTranscript).trim() || detailRes.rounding.dictation_sample;
          const resp = await apiPost("/api/valorcare/rounding/dictate", {
            resident_id: detailRes.id,
            transcript_text: txt,
          });
          if (resp.ok) {
            const d = resp.data;
            state.roundingTranscript = d.transcript || txt;
            state.roundingVitalsDraft = {
              bp: d.bp || vDraft.bp,
              hr: d.hr || vDraft.hr,
              spo2: d.spo2 || vDraft.spo2,
              pain: d.pain || vDraft.pain,
            };
            const detected = (d.completed_care_chips || []).map((x) => x.toLowerCase());
            (state.roundingChipsDraft || []).forEach(function (c) {
              if (detected.includes(c.label.toLowerCase())) c.active = true;
            });
            state.roundingMicActive = false;
            showToast("Vitals and bedside checks auto-filled from voice.");
            renderScreen();
          }
        }

        function toggleModalCheckInMic() {
          unlockVoicePlayback();
          if (state.roundingMicActive) {
            const liveArea = document.getElementById("bedside-live-transcript");
            const typedNow = ((liveArea && liveArea.value) || state.roundingTranscript || "").trim();
            if (typedNow && typedNow !== "Transcribing voice…") {
              stopLiveMic();
              state.roundingMicActive = false;
              extractAndApplyModalCheckIn(typedNow);
              return;
            }
            if (!finishLiveMic()) {
              state.roundingMicActive = false;
              renderScreen();
            }
            return;
          }
          state.roundingMicActive = true;
          state.roundingTranscript = "";
          renderScreen();
          const started = startLiveMic(
            "en",
            function (liveText) {
              state.roundingTranscript = liveText;
              const area = document.getElementById("bedside-live-transcript");
              if (area) area.value = liveText;
            },
            function (finalText, errCode) {
              if (!state.roundingMicActive) return;
              state.roundingMicActive = false;
              const liveArea = document.getElementById("bedside-live-transcript");
              const best = (finalText || (liveArea && liveArea.value) || state.roundingTranscript || "").trim();
              if (best && best !== "Transcribing voice…") {
                extractAndApplyModalCheckIn(best);
              } else {
                if (errCode !== "not-allowed" && errCode !== "audio-capture") {
                  showToast("Didn't hear any speech — check your mic or enter vitals below.");
                }
                renderScreen();
              }
            },
            detailRes.rounding.dictation_sample,
            { continuous: true, autoStopSilenceMs: 1800, enableAudioBackup: true }
          );
          if (!started) {
            state.roundingMicActive = false;
            renderScreen();
          }
        }

        const modalTabs = [
          { id: "overview", icon: "badge", label: "Overview & Care Plan" },
          { id: "checkin", icon: "vital_signs", label: "Bedside Check-In & Vitals" },
          { id: "family", icon: "family_restroom", label: "Medications & Family" },
        ];

        let tabBody = [];
        if (activeTab === "overview") {
          tabBody = [
            el("div", { class: "vc-grid-4", style: "gap:10px;" }, [
              el("div", { class: "vc-mini-kpi" }, [
                el("span", { class: "font-label text-label-sm text-muted", text: "BLOOD PRESSURE" }),
                el("div", { class: "font-mono text-title-lg text-on-surface tabular-nums", text: detailRes.vitals.bp }),
                el("span", { class: "font-mono text-mono-sm text-muted", text: "At " + detailRes.vitals.recorded_at }),
              ]),
              el("div", { class: "vc-mini-kpi" }, [
                el("span", { class: "font-label text-label-sm text-muted", text: "HEART RATE" }),
                el("div", { class: "font-mono text-title-lg text-on-surface tabular-nums", text: detailRes.vitals.hr }),
                el("span", { class: "font-mono text-mono-sm text-muted", text: "Pre-Med: " + detailRes.vitals.pre_med_status }),
              ]),
              el("div", { class: "vc-mini-kpi" }, [
                el("span", { class: "font-label text-label-sm text-muted", text: "OXYGEN (SpO2)" }),
                el("div", { class: "font-mono text-title-lg text-on-surface tabular-nums", text: detailRes.vitals.spo2 }),
                el("span", { class: "font-mono text-mono-sm text-muted", text: "Temp " + detailRes.vitals.temp }),
              ]),
              el("div", { class: "vc-mini-kpi" }, [
                el("span", { class: "font-label text-label-sm text-muted", text: "PAIN LEVEL" }),
                el("div", { class: "font-mono text-title-lg text-on-surface tabular-nums", text: detailRes.vitals.pain }),
                el("span", { class: "font-mono text-mono-sm text-muted", text: detailRes.status_label }),
              ]),
            ]),
            el("div", { class: "vc-grid-2", style: "gap:14px;" }, [
              el("div", { class: "vc-card-low vc-stack-sm" }, [
                el("span", { class: "font-label text-label-md text-primary", text: "CARE TEAM & FAMILY REPRESENTATIVE" }),
                el("div", { class: "vc-kv-row" }, [el("span", { class: "text-muted font-body text-body-sm", text: "Primary Nurse" }), el("strong", { class: "font-body text-body-md text-on-surface", text: detailRes.primary_nurse })]),
                el("div", { class: "vc-kv-row" }, [el("span", { class: "text-muted font-body text-body-sm", text: "Family / POA" }), el("strong", { class: "font-body text-body-md text-on-surface", style: "text-align:right;", text: detailRes.poa })]),
                el("div", { class: "vc-kv-row" }, [el("span", { class: "text-muted font-body text-body-sm", text: "Primary Diagnosis" }), el("strong", { class: "font-body text-body-md text-on-surface", style: "text-align:right;", text: detailRes.primary_dx })]),
                el("div", { class: "vc-kv-row" }, [el("span", { class: "text-muted font-body text-body-sm", text: "Mobility & Diet" }), el("span", { class: "font-body text-body-sm text-on-surface", style: "text-align:right;", text: detailRes.mobility_diet })]),
              ]),
              el("div", { class: "vc-card-low vc-stack-sm" }, [
                el("span", { class: "font-label text-label-md text-primary", text: "ALLERGIES & SAFETY PRECAUTIONS" }),
                el("div", { class: "vc-row", style: "gap:6px;" }, [
                  pill("Allergy: " + detailRes.allergy, detailRes.allergy_tone || "neutral", detailRes.allergy_tone === "error" ? "warning" : "check_circle"),
                  ...(detailRes.precautions || []).map((p) => pill(p.label, p.tone, p.icon)),
                ]),
                el("span", { class: "font-body text-body-sm text-muted", text: "Swallow / Med Note: " + detailRes.swallow_note }),
                el("span", { class: "font-body text-body-sm text-on-surface", text: "Latest Check-In: " + detailRes.rounding.summary }),
              ]),
            ]),
            el("div", { class: "vc-card-low vc-stack-xs" }, [
              el("div", { class: "vc-row-between" }, [
                el("span", { class: "font-label text-label-md text-primary", text: "LATEST NURSING SHIFT SUMMARY (SBAR)" }),
                pill(detailRes.sbar.reviewed ? "Reviewed" : detailRes.sbar.unread_label, detailRes.sbar.reviewed ? "success" : "warning"),
              ]),
              el("p", { class: "font-body text-body-md text-on-surface", style: "margin:0;", text: "Situation: " + detailRes.sbar.s }),
              el("p", { class: "font-body text-body-sm text-muted", style: "margin:0;", text: "Background: " + detailRes.sbar.b }),
              el("p", {
                class: "font-body text-body-sm text-muted",
                style: "margin:0;",
                text: "Plan: " + (detailRes.sbar.r && detailRes.sbar.r.trim() ? detailRes.sbar.r : "Pending nursing shift handoff sign-off"),
              }),
            ]),
          ];
        } else if (activeTab === "checkin") {
          function modalVitalInput(labelText, key) {
            return el("label", { class: "vc-field" }, [
              el("span", { class: "vc-field-label", text: labelText }),
              el("input", {
                id: "modal-vital-" + key,
                name: "vital_" + key,
                type: "text",
                class: "vc-input mono",
                value: vDraft[key] || "",
                onInput: function (e) { vDraft[key] = e.target.value; },
              }),
            ]);
          }
          const bedsideArea = el("textarea", {
            id: "bedside-live-transcript",
            name: "bedside_live_transcript",
            class: "vc-textarea",
            rows: "2",
            placeholder: state.roundingMicActive
              ? "Listening… speak vitals & care actions (auto-fills when you pause)..."
              : "Spoken bedside vitals & observations appear here...",
            onInput: function (e) { state.roundingTranscript = e.target.value; },
          });
          bedsideArea.value = state.roundingTranscript;

          tabBody = [
            el("div", { class: "vc-voice-hero" + (state.roundingMicActive ? " listening" : "") }, [
              el("div", { class: "vc-row-between" }, [
                el("div", { class: "vc-row" }, [
                  waveform(),
                  el("span", {
                    class: "font-title text-title-md " + (state.roundingMicActive ? "text-error" : "text-primary"),
                    text: state.roundingMicActive ? "Listening — Speak Vitals & Care Checks…" : "Hands-Free Voice Bedside Check-In",
                  }),
                ]),
              ]),
              el("div", { class: "vc-row" }, [
                el(
                  "button",
                  {
                    type: "button",
                    class: "vc-btn " + (state.roundingMicActive ? "vc-btn-error" : "vc-btn-primary") + " vc-btn-sm",
                    onClick: toggleModalCheckInMic,
                  },
                  [icon("mic"), el("span", { text: state.roundingMicActive ? "Stop & Auto-Fill Vitals" : "Start Voice Check-In" })]
                ),
                el(
                  "button",
                  {
                    type: "button",
                    class: "vc-btn vc-btn-outline vc-btn-sm",
                    onClick: function () {
                      speakUtterance(detailRes.rounding.dictation_sample, "en");
                      extractAndApplyModalCheckIn(detailRes.rounding.dictation_sample);
                    },
                  },
                  [icon("volume_up", "text-primary"), el("span", { text: "Sample Voice Check-In" })]
                ),
              ]),
              state.roundingMicActive || state.roundingTranscript
                ? el("div", { class: "vc-stack-xs" }, [
                    bedsideArea,
                    !state.roundingMicActive && state.roundingTranscript.trim()
                      ? el("div", { class: "vc-row", style: "justify-content:flex-end;" }, [
                          el("button", {
                            type: "button",
                            class: "vc-btn vc-btn-primary vc-btn-sm",
                            text: "Auto-Fill Vitals from Note",
                            onClick: function () { extractAndApplyModalCheckIn(bedsideArea.value || state.roundingTranscript); },
                          }),
                        ])
                      : null,
                  ])
                : null,
            ]),
            el("div", { class: "vc-grid-4", style: "gap:10px;" }, [
              modalVitalInput("BP (mmHg)", "bp"),
              modalVitalInput("Heart Rate", "hr"),
              modalVitalInput("SpO2 (%)", "spo2"),
              modalVitalInput("Pain (0–10)", "pain"),
            ]),
            el("div", { class: "vc-stack-xs" }, [
              el("span", { class: "font-label text-label-md text-muted", text: "ONE-TAP SAFETY & COMFORT CHECKS" }),
              el(
                "div",
                { class: "vc-row", style: "gap:6px;" },
                (state.roundingChipsDraft || []).map(function (chip) {
                  return el("button", {
                    type: "button",
                    class: "vc-chip" + (chip.active ? " care-active" : ""),
                    text: chip.label + (chip.active ? " ✓" : ""),
                    onClick: function () { chip.active = !chip.active; renderScreen(); },
                  });
                })
              ),
            ]),
            el("div", { class: "vc-row-between", style: "padding-top:8px;" }, [
              el("span", { class: "font-body text-body-sm text-muted", text: "Next check-in auto-schedules for " + (detailRes.rounding.next_turn_time || "in 2 hours") }),
              el(
                "button",
                {
                  type: "button",
                  class: "vc-btn vc-btn-primary vc-btn-sm",
                  onClick: async function () {
                    const activeChips = (state.roundingChipsDraft || []).filter((c) => c.active).map((c) => c.label);
                    const resp = await apiPost("/api/valorcare/rounding/save", {
                      resident_id: detailRes.id,
                      bp: vDraft.bp,
                      hr: vDraft.hr,
                      spo2: vDraft.spo2,
                      pain: vDraft.pain,
                      active_chips: activeChips,
                      note: state.roundingTranscript,
                    });
                    if (resp.ok && resp.data.state) {
                      state.data = resp.data.state;
                      showToast("Bedside vitals & safety check saved.");
                      updateRailAndTopbar();
                      renderScreen();
                    }
                  },
                },
                [icon("check_circle"), el("span", { text: "Save Bedside Check-In" })]
              ),
            ]),
          ];
        } else {
          // Tab 3: Medications & Family Outreach (Includes Ray Delgado's 28-Day Weight Trend & Bilingual Wellness Call!)
          const familyNodes = [
            el("div", { class: "vc-card-low vc-stack-sm" }, [
              el("div", { class: "vc-row-between" }, [
                el("span", { class: "font-label text-label-md text-primary", text: "ACTIVE MEDICATIONS (eMAR)" }),
                pill(meds.length + " Orders", "secondary"),
              ]),
              meds.length === 0
                ? el("p", { class: "font-body text-body-sm text-muted", style: "margin:0;", text: "No pending morning medication orders on the current pass." })
                : el(
                    "div",
                    { class: "vc-stack-xs" },
                    meds.map(function (m) {
                      return el("div", { class: "vc-binder-row" }, [
                        el("div", { class: "vc-stack-xs", style: "gap:1px;" }, [
                          el("strong", { class: "font-title text-title-md text-on-surface", style: "font-size:13px;", text: m.name }),
                          el("span", { class: "font-mono text-mono-sm text-muted", text: m.schedule }),
                        ]),
                        pill(m.status_text || m.status, m.status === "given" ? "success" : m.status === "held" ? "error" : "warning"),
                      ]);
                    })
                  ),
            ]),
          ];

          if (detailRes.id === "delgado") {
            const overlay = state.data.overlay;
            const wtAlert = state.data.weight_alert;
            const chartBox = el("div", { class: "vc-chart-box" });
            mountSvg(chartBox, state.data.charts.weight_svg);
            familyNodes.push(
              el("div", { class: "vc-card-low vc-stack-sm" }, [
                el("div", { class: "vc-row-between" }, [
                  el("span", { class: "font-label text-label-md text-primary", text: "28-DAY WEIGHT WATCH & BILINGUAL FAMILY CALL (ES ⇄ EN)" }),
                  pill(wtAlert.pct_change + "% (" + wtAlert.delta_lb + " lb) • Weight Watch", "warning"),
                ]),
                chartBox,
                el("p", {
                  class: "font-body text-body-md text-on-surface",
                  style: "margin:0;",
                  text: overlay.family_call_logged
                    ? "Logged to Care Record: " + overlay.family_call_summary_en
                    : "Carmen Delgado (Spouse • Español) shared Ray loves warm chicken soup and morning black coffee and will visit tomorrow afternoon.",
                }),
                el("div", { class: "vc-row" }, [
                  el(
                    "button",
                    {
                      type: "button",
                      class: "vc-btn vc-btn-secondary vc-btn-sm",
                      onClick: function () {
                        speakUtterance("Hola Sra. Delgado, llamamos del Hogar de Veteranos en LaSalle para compartir que Ray está tranquilo y la dietista está preparando su sopa de pollo favorita.", "es");
                        showToast("Playing Spanish family outreach audio.");
                      },
                    },
                    [icon("record_voice_over"), el("span", { text: "Play Spanish Outreach" })]
                  ),
                  el("button", {
                    type: "button",
                    class: "vc-btn vc-btn-sm " + (overlay.family_call_logged ? "vc-btn-success" : "vc-btn-primary"),
                    disabled: !!overlay.family_call_logged,
                    text: overlay.family_call_logged ? "Family Call Logged ✓" : "Log Approved Family Call",
                    onClick: async function () {
                      const resp = await apiPost("/api/moment04/log-call", {});
                      if (resp.ok) {
                        showToast("Bilingual family call logged — VA Survey Readiness updated.");
                        await refreshState();
                      }
                    },
                  }),
                ]),
              ])
            );
          } else {
            familyNodes.push(
              el("div", { class: "vc-card-low vc-stack-sm" }, [
                el("span", { class: "font-label text-label-md text-primary", text: "FAMILY REPRESENTATIVE & VISITING PREFERENCES" }),
                el("div", { class: "vc-kv-row" }, [el("span", { class: "text-muted font-body text-body-sm", text: "Primary Family / POA" }), el("strong", { class: "font-body text-body-md text-on-surface", text: detailRes.poa })]),
                el("div", { class: "vc-kv-row" }, [el("span", { class: "text-muted font-body text-body-sm", text: "Visiting Hours" }), el("span", { class: "font-body text-body-sm text-on-surface", text: "Daily 08:00–20:00 CST" })]),
                el("div", { class: "vc-row" }, [
                  el("button", {
                    type: "button",
                    class: "vc-btn vc-btn-outline vc-btn-sm",
                    text: "Schedule Family Visit",
                    onClick: function () {
                      state.censusDetailModalResidentId = null;
                      navigateTo("schedule", { scheduleTab: "visits", scheduleHomeFilter: detailRes.home_id });
                    },
                  }),
                ]),
              ])
            );
          }
          tabBody = familyNodes;
        }

        main.appendChild(
          el(
            "div",
            {
              class: "vc-modal-backdrop",
              role: "dialog",
              "aria-modal": "true",
              "aria-label": "Resident profile details",
              onClick: function (ev) { if (ev.target === ev.currentTarget) closeDetailModal(); },
            },
            [
              el("div", { class: "vc-modal-sheet" }, [
                el("header", { class: "vc-modal-head" }, [
                  el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
                    el("span", {
                      class: "font-mono text-mono-sm",
                      style: "color:rgba(255,255,255,0.85);",
                      text: (dHome ? dHome.full_name + " • " : "") + detailRes.wing + " — Rm " + detailRes.room,
                    }),
                    el("h2", { class: "font-headline text-headline-md", style: "margin:0; color:#ffffff;", text: residentDisplayName(detailRes.name) }),
                    el("span", { class: "font-body text-body-sm", style: "color:rgba(255,255,255,0.88);", text: detailRes.service_era + " • DOB " + detailRes.dob + " (Age " + detailRes.age + ")" }),
                  ]),
                  el("div", { class: "vc-row" }, [
                    pill(detailRes.code_status, "tertiary"),
                    el(
                      "button",
                      { type: "button", class: "vc-btn vc-btn-secondary vc-btn-sm", onClick: closeDetailModal },
                      [icon("close"), el("span", { text: "Close" })]
                    ),
                  ]),
                ]),
                el("div", { class: "vc-modal-body" }, [
                  el(
                    "div",
                    { class: "vc-tab-bar", role: "tablist", "aria-label": "Resident profile sections" },
                    modalTabs.map(function (t) {
                      return el(
                        "button",
                        {
                          type: "button",
                          role: "tab",
                          class: "vc-tab-btn",
                          "aria-selected": String(activeTab === t.id),
                          onClick: function () {
                            stopLiveMic();
                            state.roundingMicActive = false;
                            state.residentModalTab = t.id;
                            renderScreen();
                          },
                        },
                        [icon(t.icon), el("span", { text: t.label })]
                      );
                    })
                  ),
                  ...tabBody,
                ]),
                el("footer", { class: "vc-modal-foot" }, [
                  el("div", { class: "vc-row" }, [
                    el("button", {
                      type: "button",
                      class: "vc-btn vc-btn-primary vc-btn-sm",
                      text: "Open Shift Handoff",
                      onClick: function () {
                        closeDetailModal();
                        navigateTo("handoff", { residentId: detailRes.id });
                      },
                    }),
                    el("button", {
                      type: "button",
                      class: "vc-btn vc-btn-secondary vc-btn-sm",
                      text: "Open Med Pass (eMAR)",
                      onClick: function () {
                        closeDetailModal();
                        navigateTo("emar", { residentId: detailRes.id });
                      },
                    }),
                  ]),
                  el("button", { type: "button", class: "vc-btn vc-btn-outline vc-btn-sm", text: "Close", onClick: closeDetailModal }),
                ]),
              ]),
            ]
          )
        );
      }
    }
  }

  // =========================================================================
  // SCREEN 4: Shift Handoff — Prominent Live Voice Dictation + Concise SBAR
  // =========================================================================
  function renderHandoffScreen(main) {
    const prof = getActiveProfile();
    const isScopedNurse = prof.role_group === "nurse" && prof.home_id && prof.home_id !== "all";
    const allResidents = state.data.residents;
    const residents =
      isScopedNurse && !state.handoffShowAllHomes
        ? allResidents.filter((r) => r.home_id === prof.home_id)
        : allResidents;
    const badges = state.data.badges;
    const highAcuityCount = residents.filter((r) => (r.tags || []).includes("acuity")).length;
    const reviewedCount = residents.filter((r) => r.sbar && r.sbar.reviewed).length;
    const medsDueScoped = residents.reduce(
      (sum, r) => sum + (r.medications || []).filter((m) => m.status === "due" || m.status === "prn_check").length,
      0
    );

    if (isScopedNurse) {
      main.appendChild(
        el("div", { class: "vc-scope-banner" }, [
          el("span", {
            class: "font-body text-body-sm text-on-surface",
            text: state.handoffShowAllHomes
              ? "Viewing all 5 Illinois Veterans' Homes (" + allResidents.length + " residents) for cross-facility coverage."
              : "Assigned Unit: " + prof.home_name + " — " + prof.unit_label + " (" + prof.shift_label + " • " + residents.length + " residents).",
          }),
          el("div", { class: "vc-row", style: "gap:8px;" }, [
            prof.handoff_partner_id
              ? el(
                  "button",
                  {
                    type: "button",
                    class: "vc-btn vc-btn-primary vc-btn-sm",
                    onClick: function () { switchLoginProfile(prof.handoff_partner_id); },
                  },
                  [icon("swap_horiz"), el("span", { text: prof.handoff_partner_label || "Switch Shift Partner" })]
                )
              : null,
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-outline vc-btn-sm",
              text: state.handoffShowAllHomes ? "Back to " + prof.home_short + " Only" : "Show All 5 Homes (" + allResidents.length + ")",
              onClick: function () { state.handoffShowAllHomes = !state.handoffShowAllHomes; renderScreen(); },
            }),
          ]),
        ])
      );
    }

    // Clean 3-Card Pulse Strip
    main.appendChild(
      el("section", { class: "vc-grid-3", "aria-label": "Unit shift metrics" }, [
        el("article", { class: "vc-card", style: "gap:8px;" }, [
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-label text-label-md text-muted", text: "High Acuity Watch" }),
            icon("warning", "text-error"),
          ]),
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: String(highAcuityCount) }),
            pill("2 New Overnight", "error"),
          ]),
        ]),
        el("article", { class: "vc-card", style: "gap:8px;" }, [
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-label text-label-md text-muted", text: "08:00 Med Pass Due" }),
            icon("medication", "text-warning"),
          ]),
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: medsDueScoped + " Due" }),
            pill("Window Open", "warning"),
          ]),
        ]),
        el("article", { class: "vc-card", style: "gap:8px;" }, [
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-label text-label-md text-muted", text: "Handoff Sign-Off" }),
            icon("assignment_turned_in", "text-success"),
          ]),
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-headline text-headline-md text-on-surface tabular-nums", text: reviewedCount + " / " + residents.length }),
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-primary vc-btn-sm",
              style: "min-height:40px; padding:6px 14px;",
              text: "Sign Handoff",
              onClick: async function () {
                const resp = await apiPost("/api/valorcare/handoff/sign-all", {});
                if (resp.ok && resp.data.state) {
                  state.data = resp.data.state;
                  showToast("Standard shift handoffs signed.");
                  updateRailAndTopbar();
                  renderScreen();
                }
              },
            }),
          ]),
        ]),
      ])
    );

    // Filter Bar
    const filtered = residents.filter(function (r) {
      if (state.handoffFilter !== "all" && !(r.tags || []).includes(state.handoffFilter)) return false;
      if (state.handoffSearch.trim()) {
        const q = state.handoffSearch.trim().toLowerCase();
        return (r.name + " " + r.room + " " + r.branch).toLowerCase().includes(q);
      }
      return true;
    });

    let selected = filtered.find((r) => r.id === state.selectedResidentId) || filtered[0] || residents[0];
    if (selected) state.selectedResidentId = selected.id;

    main.appendChild(
      el("div", { class: "vc-row-between" }, [
        el("div", { class: "vc-row", role: "group" }, [
          el("button", { type: "button", class: "vc-chip" + (state.handoffFilter === "all" ? " active" : ""), text: "All (" + residents.length + ")", onClick: function () { state.handoffFilter = "all"; renderScreen(); } }),
          el("button", { type: "button", class: "vc-chip" + (state.handoffFilter === "acuity" ? " active" : ""), text: "High Acuity (" + highAcuityCount + ")", onClick: function () { state.handoffFilter = "acuity"; renderScreen(); } }),
          el("button", { type: "button", class: "vc-chip" + (state.handoffFilter === "meds" ? " active" : ""), text: "Meds Due (" + badges.meds_due_count + ")", onClick: function () { state.handoffFilter = "meds"; renderScreen(); } }),
        ]),
        el("div", { class: "vc-search-wrap" }, [
          icon("search"),
          el("input", {
            id: "handoff-search-input",
            name: "handoff_search",
            type: "search",
            class: "vc-input",
            value: state.handoffSearch,
            placeholder: "Search resident or room...",
            "aria-label": "Search resident or room",
            onInput: function (e) { state.handoffSearch = e.target.value; renderScreen(); },
          }),
        ]),
      ])
    );

    // 7-Col Clean Table
    const tbody = el(
      "tbody",
      null,
      filtered.map(function (r) {
        const isSel = selected && r.id === selected.id;
        const primaryBadge = (r.acuity_badges || [])[0];
        return el(
          "tr",
          {
            class: "clickable" + (isSel ? " selected" : ""),
            "aria-selected": String(isSel),
            onClick: function () {
              stopLiveMic();
              state.handoffMicActive = false;
              state.selectedResidentId = r.id;
              state.handoffTranscript = "";
              state.handoffSignError = "";
              renderScreen();
            },
          },
          [
            el("td", null, [
              el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
                el("div", { class: "vc-row", style: "gap:6px;" }, [
                  el("span", { class: "font-mono text-mono-sm text-primary", text: r.room }),
                  el("span", { class: "font-title text-title-md text-on-surface", text: r.name }),
                ]),
                el("span", { class: "font-label text-label-sm text-muted", text: r.branch + " • " + r.age + "y • Allergy: " + r.allergy }),
              ]),
            ]),
            el("td", null, [
              primaryBadge ? pill(primaryBadge.label, primaryBadge.tone, primaryBadge.icon) : pill("Stable", "success"),
            ]),
            el("td", null, [
              el("div", { class: "vc-stack-xs font-mono text-mono-sm text-on-surface", style: "gap:2px; white-space:nowrap;" }, [
                el("span", { text: r.vitals.bp + " • HR " + r.vitals.hr.replace(" bpm", "") }),
                el("span", { class: r.vitals.spo2 === "92%" ? "text-error" : "text-muted", text: "SpO2 " + r.vitals.spo2 }),
              ]),
            ]),
          ]
        );
      })
    );

    const tableCol = el("div", { class: "vc-card vc-card-flush vc-span-7" }, [
      el("div", { class: "vc-table-wrap" }, [
        el("table", { class: "vc-table" }, [
          el("thead", null, [
            el("tr", null, [
              el("th", { text: "Room / Veteran" }),
              el("th", { text: "Priority" }),
              el("th", { text: "Latest Vitals" }),
            ]),
          ]),
          tbody,
        ]),
      ]),
    ]);

    // 5-Col Voice-First SBAR Inspector (HERO VOICE DICTATION RIGHT AT THE TOP!)
    const sbar = selected ? selected.sbar : null;
    const isConflictResident = selected && sbar && sbar.has_emar_conflict && !sbar.reviewed;

    async function applyHandoffDictation(textOverride) {
      const liveArea = document.getElementById("handoff-live-transcript");
      const rawCandidate =
        textOverride !== undefined
          ? textOverride
          : ((liveArea && liveArea.value) || state.handoffTranscript || "");
      const txt = String(rawCandidate || "").trim();
      if (!txt || txt === "Transcribing voice…") {
        showToast("No speech captured yet — speak into your mic, type a note, or tap Sample Voice.");
        state.handoffMicActive = false;
        renderScreen();
        return;
      }
      const resp = await apiPost("/api/valorcare/handoff/dictate", {
        resident_id: selected.id,
        transcript_text: txt,
      });
      if (resp.ok && resp.data.state) {
        state.data = resp.data.state;
        state.handoffTranscript = txt;
        state.handoffMicActive = false;
        showToast("Voice dictation applied to SBAR.");
        renderScreen();
      } else {
        showToast("Unable to apply dictation — please try again.");
      }
    }

    function toggleHandoffMic() {
      unlockVoicePlayback();
      if (state.handoffMicActive) {
        const liveArea = document.getElementById("handoff-live-transcript");
        const typedNow = ((liveArea && liveArea.value) || state.handoffTranscript || "").trim();
        if (typedNow && typedNow !== "Transcribing voice…") {
          stopLiveMic();
          state.handoffMicActive = false;
          applyHandoffDictation(typedNow);
          return;
        }
        // Gracefully stop & flush either Web Speech or MediaRecorder backup
        if (!finishLiveMic()) {
          state.handoffMicActive = false;
          renderScreen();
        }
        return;
      }
      state.handoffMicActive = true;
      state.handoffTranscript = "";
      renderScreen();
      const started = startLiveMic(
        "en",
        function (liveText) {
          state.handoffTranscript = liveText;
          const area = document.getElementById("handoff-live-transcript");
          if (area) area.value = liveText;
        },
        function (finalText, errCode) {
          if (!state.handoffMicActive) return;
          state.handoffMicActive = false;
          const liveArea = document.getElementById("handoff-live-transcript");
          const best = (finalText || (liveArea && liveArea.value) || state.handoffTranscript || "").trim();
          if (best && best !== "Transcribing voice…") {
            applyHandoffDictation(best);
          } else {
            if (errCode !== "not-allowed" && errCode !== "audio-capture") {
              showToast("Didn't hear any speech — check your mic or type a note and tap Apply Dictation.");
            }
            renderScreen();
          }
        },
        sbar.dictation_sample,
        { continuous: true, autoStopSilenceMs: 1800, enableAudioBackup: true }
      );
      if (!started) {
        state.handoffMicActive = false;
        renderScreen();
      }
    }

    const transcriptArea = el("textarea", {
      id: "handoff-live-transcript",
      name: "handoff_live_transcript",
      class: "vc-textarea",
      rows: "2",
      placeholder: state.handoffMicActive
        ? "Listening… speak naturally (auto-applies when you pause, or click Stop & Apply Dictation)..."
        : "Your spoken or typed bedside report appears here...",
      onInput: function (e) { state.handoffTranscript = e.target.value; },
    });
    transcriptArea.value = state.handoffTranscript;

    const inspectorKids = [
      el("div", { class: "vc-card-header" }, [
        el("div", { class: "vc-stack-xs" }, [
          el("span", { class: "font-mono text-mono-sm text-primary", text: "ROOM " + selected.room + " • " + selected.branch.toUpperCase() }),
          el("h2", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: selected.name }),
        ]),
        el("div", { class: "vc-row", style: "gap:8px;" }, [
          el(
            "button",
            {
              type: "button",
              class: "vc-btn vc-btn-outline vc-btn-sm",
              onClick: function () {
                navigateTo("rounding", {
                  residentId: selected.id,
                  residentModalTab: selected.id === "delgado" ? "family" : "checkin",
                });
              },
            },
            [icon("vital_signs"), el("span", { text: selected.id === "delgado" ? "Weight & Family" : "Vitals & Profile" })]
          ),
          pill(sbar.reviewed ? "Reviewed ✓" : (sbar.unread_label || "Unread"), sbar.reviewed ? "success" : "error"),
        ]),
      ]),

      // PROMINENT VOICE DICTATION HERO BAR AT TOP OF SBAR
      el("div", { class: "vc-voice-hero" + (state.handoffMicActive ? " listening" : "") }, [
        el("div", { class: "vc-row-between" }, [
          el("div", { class: "vc-row" }, [
            waveform(),
            el("span", {
              class: "font-title text-title-md " + (state.handoffMicActive ? "text-error" : "text-primary"),
              text: state.handoffMicActive ? "Listening to Nurse Dictation…" : "Voice Dictate SBAR Update",
            }),
          ]),
        ]),
        el("div", { class: "vc-row" }, [
          el(
            "button",
            {
              type: "button",
              class: "vc-btn " + (state.handoffMicActive ? "vc-btn-error" : "vc-btn-primary"),
              style: "flex:1;",
              onClick: toggleHandoffMic,
            },
            [icon("mic"), el("span", { text: state.handoffMicActive ? "Stop & Apply Dictation" : "Start Voice Dictation" })]
          ),
          el(
            "button",
            {
              type: "button",
              class: "vc-btn vc-btn-outline",
              onClick: function () {
                speakUtterance(sbar.dictation_sample, "en");
                applyHandoffDictation(sbar.dictation_sample);
              },
            },
            [icon("volume_up", "text-primary"), el("span", { text: "Sample Voice" })]
          ),
        ]),
        state.handoffMicActive || state.handoffTranscript
          ? el("div", { class: "vc-stack-xs" }, [
              transcriptArea,
              !state.handoffMicActive && state.handoffTranscript.trim()
                ? el("div", { class: "vc-row", style: "justify-content:flex-end;" }, [
                    el(
                      "button",
                      {
                        type: "button",
                        class: "vc-btn vc-btn-primary vc-btn-sm",
                        onClick: function () { applyHandoffDictation(); },
                      },
                      [icon("check"), el("span", { text: "Apply Dictation to SBAR" })]
                    ),
                  ])
                : null,
            ])
          : null,
      ]),

      isConflictResident
        ? el("div", { class: "vc-alert-banner error" }, [
            icon("warning"),
            el("div", { class: "vc-stack-xs" }, [
              el("span", { class: "font-label text-label-md", text: "24-Hour Safety Conflict Flagged" }),
              el("span", {
                class: "font-body text-body-md",
                text: "NEW Tamsulosin 0.4 mg (17:45) + -34 mmHg orthostatic BP drop (136/82 → 102/64 at 19:30). RN Assessment, Recommendation & Provider Notification required before signing.",
              }),
            ]),
          ])
        : null,

      // Clean SBAR Cards
      el("div", { class: "vc-stack-sm" }, [
        el("div", { class: "vc-extracted-row filled" }, [
          el("span", { class: "font-label text-label-sm text-primary", text: "S — SITUATION" }),
          el("span", { class: "font-body text-body-md text-on-surface text-pretty", text: sbar.s }),
        ]),
        el("div", { class: "vc-extracted-row filled" }, [
          el("span", { class: "font-label text-label-sm text-primary", text: "B — BACKGROUND" }),
          el("span", { class: "font-body text-body-md text-on-surface text-pretty", text: sbar.b }),
        ]),
        !isConflictResident
          ? el("div", { class: "vc-extracted-row" }, [
              el("span", { class: "font-label text-label-sm text-primary", text: "A — ASSESSMENT" }),
              el("span", { class: "font-body text-body-md text-on-surface text-pretty", text: sbar.a }),
            ])
          : null,
        !isConflictResident
          ? el("div", { class: "vc-extracted-row" }, [
              el("span", { class: "font-label text-label-sm text-primary", text: "R — RECOMMENDATION" }),
              el("span", { class: "font-body text-body-md text-on-surface text-pretty", text: sbar.r }),
            ])
          : null,
        sbar.provider_notified
          ? pill("Provider Notified: " + sbar.provider_notified + " (" + sbar.provider_notified_time + ")", "success", "verified")
          : null,
      ]),
    ];

    if (isConflictResident) {
      const assessIn = el("input", {
        type: "text",
        class: "vc-input",
        placeholder: "RN Assessment (required)...",
        value: state.handoffSignDraft.assessment,
        onInput: function (e) { state.handoffSignDraft.assessment = e.target.value; },
      });
      const recIn = el("input", {
        type: "text",
        class: "vc-input",
        placeholder: "RN Recommendation (required)...",
        value: state.handoffSignDraft.recommendation,
        onInput: function (e) { state.handoffSignDraft.recommendation = e.target.value; },
      });
      const provName = el("input", {
        type: "text",
        class: "vc-input",
        placeholder: "Provider (e.g., Dr. M. Patel)",
        value: state.handoffSignDraft.providerName,
        onInput: function (e) { state.handoffSignDraft.providerName = e.target.value; },
      });
      const provTime = el("input", {
        type: "text",
        class: "vc-input mono",
        placeholder: "Time (20:36 CST)",
        value: state.handoffSignDraft.providerTime,
        onInput: function (e) { state.handoffSignDraft.providerTime = e.target.value; },
      });

      inspectorKids.push(
        el("div", { class: "vc-stack-sm", style: "padding-top:8px; border-top:1px solid var(--vc-outline-variant);" }, [
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-label text-label-md text-primary", text: "RN Clinical Sign-Off" }),
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-outline vc-btn-sm",
              style: "min-height:30px; padding:3px 8px;",
              text: "Fill Example RN Entry",
              onClick: function () {
                state.handoffSignDraft = {
                  assessment: "High fall risk post-Tamsulosin + -34 mmHg orthostatic BP drop.",
                  recommendation: "Assisted ambulation, fall mat, hold next Tamsulosin pending MD review.",
                  providerName: "Dr. M. Patel",
                  providerTime: "20:36 CST",
                  conflictAck: true,
                };
                state.handoffSignError = "";
                renderScreen();
              },
            }),
          ]),
          assessIn,
          recIn,
          el("div", { class: "vc-grid-2", style: "gap:8px;" }, [provName, provTime]),
          el("label", { class: "vc-check-card" }, [
            el("input", {
              type: "checkbox",
              checked: !!state.handoffSignDraft.conflictAck,
              onChange: function (e) { state.handoffSignDraft.conflictAck = e.target.checked; },
            }),
            el("span", { class: "font-label text-label-sm text-on-surface", text: "Acknowledge 24h eMAR & orthostatic BP conflict" }),
          ]),
          state.handoffSignError ? el("div", { class: "vc-alert-banner error font-body text-body-md", text: state.handoffSignError }) : null,
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-primary",
            text: "Sign & File RN SBAR",
            onClick: async function () {
              const resp = await apiPost("/api/valorcare/handoff/review", {
                resident_id: selected.id,
                rn_assessment: state.handoffSignDraft.assessment,
                rn_recommendation: state.handoffSignDraft.recommendation,
                provider_notified_name: state.handoffSignDraft.providerName,
                provider_notified_time: state.handoffSignDraft.providerTime,
                conflict_acknowledged: state.handoffSignDraft.conflictAck,
                transcript_text: state.handoffTranscript || sbar.dictation_sample,
              });
              if (!resp.ok) {
                state.handoffSignError = (resp.data.errors || ["Complete all required RN sign-off fields."]).join(" ");
                renderScreen();
                return;
              }
              state.data = resp.data.state;
              state.handoffSignError = "";
              showToast("RN SBAR signed — VA Survey Readiness updated.");
              updateRailAndTopbar();
              renderScreen();
            },
          }),
        ])
      );
    } else {
      inspectorKids.push(
        el("button", {
          type: "button",
          class: "vc-btn " + (sbar.reviewed ? "vc-btn-success" : "vc-btn-primary"),
          disabled: !!sbar.reviewed,
          text: sbar.reviewed ? "SBAR Reviewed ✓" : "Mark SBAR Reviewed",
          onClick: async function () {
            const resp = await apiPost("/api/valorcare/handoff/review", { resident_id: selected.id });
            if (resp.ok && resp.data.state) {
              state.data = resp.data.state;
              showToast("Marked " + selected.name + "'s SBAR as reviewed.");
              updateRailAndTopbar();
              renderScreen();
            }
          },
        })
      );
    }

    main.appendChild(
      el("section", { class: "vc-grid-12" }, [
        tableCol,
        el("aside", { class: "vc-card vc-span-5", "aria-label": "Selected resident SBAR handoff" }, inspectorKids),
      ])
    );
  }

  // =========================================================================
  // SCREEN 5: Medication Pass (eMAR)
  // =========================================================================
  function renderEmarScreen(main) {
    const prof = getActiveProfile();
    const isScopedNurse = prof.role_group === "nurse" && prof.home_id && prof.home_id !== "all";
    const fullQueue = residentsWithMeds();
    const scopedQueue = isScopedNurse ? fullQueue.filter((r) => r.home_id === prof.home_id) : fullQueue;
    const queue = isScopedNurse && !state.emarShowAllHomes && scopedQueue.length > 0 ? scopedQueue : fullQueue;
    let activeRes = queue.find((r) => r.id === state.emarResidentId) || queue[0];
    if (activeRes) state.emarResidentId = activeRes.id;

    const dueResCount = queue.filter(function (r) {
      return (r.medications || []).some((m) => m.status === "due" || m.status === "prn_check" || m.status === "hold_review" || m.status === "conflict");
    }).length;
    main.appendChild(
      el("div", { class: "vc-scope-banner" }, [
        el("span", {
          class: "font-body text-body-sm text-on-surface",
          text:
            "PointClickCare Side-by-Side Safety Overlay · Orders & Charting Sync to PCC — " +
            prof.home_name +
            " (" +
            dueResCount +
            (dueResCount === 1 ? " resident" : " residents") +
            " with scheduled 08:00 orders due).",
        }),
        pill("PCC Sync Active", "primary", "sync"),
      ])
    );

    main.appendChild(
      el("section", { class: "vc-card vc-row-between", "aria-label": "Medication pass queue" }, [
        el(
          "div",
          { class: "vc-row" },
          queue.map(function (r) {
            const dueCnt = (r.medications || []).filter((m) => m.status === "due" || m.status === "prn_check").length;
            const shortName = r.name.split(",")[0] + ", " + (r.preferred_name ? r.preferred_name[0] + "." : "");
            return el("button", {
              type: "button",
              class: "vc-chip" + (activeRes && r.id === activeRes.id ? " active" : ""),
              text: r.room + " " + shortName + " (" + dueCnt + ")",
              onClick: function () {
                state.emarResidentId = r.id;
                state.wristbandVerified = false;
                renderScreen();
              },
            });
          })
        ),
        el(
          "button",
          {
            type: "button",
            class: "vc-btn " + (state.wristbandVerified ? "vc-btn-success" : "vc-btn-outline"),
            onClick: function () {
              state.wristbandVerified = true;
              showToast("5-Rights barcode wristband verified for " + (activeRes ? activeRes.name : "resident") + ".");
              renderScreen();
            },
          },
          [
            icon(state.wristbandVerified ? "verified" : "qr_code_scanner", state.wristbandVerified ? "" : "text-primary"),
            el("span", { text: state.wristbandVerified ? "Wristband Verified ✓" : "Scan Wristband" }),
          ]
        ),
      ])
    );

    if (!activeRes) return;

    main.appendChild(
      el("section", { class: "vc-card vc-row-between", "aria-label": "Resident identity and allergies" }, [
        el("div", { class: "vc-stack-xs" }, [
          el("div", { class: "vc-row" }, [
            el("span", { class: "font-mono text-mono-md text-primary", text: "ROOM " + activeRes.room }),
            el("h2", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: activeRes.name }),
            pill(activeRes.branch + " • " + activeRes.age + "y", "secondary"),
            pill("Allergy: " + activeRes.allergy, activeRes.allergy_tone || "error", activeRes.allergy_tone === "error" ? "warning" : "check_circle"),
          ]),
          el("p", {
            class: "font-body text-body-md text-muted",
            style: "margin:0;",
            text: "DOB " + activeRes.dob + " • " + activeRes.code_status + " • Swallow: " + activeRes.swallow_note,
          }),
        ]),
        el("div", { class: "vc-premed-box " + (activeRes.vitals.pre_med_tone || "success") }, [
          icon("vital_signs"),
          el("div", { class: "vc-stack-xs", style: "gap:1px;" }, [
            el("span", { class: "font-label text-label-sm", text: "PRE-MED VITALS (" + activeRes.vitals.recorded_at + ")" }),
            el("span", {
              class: "font-mono text-mono-md",
              text: "BP " + activeRes.vitals.bp + " • HR " + activeRes.vitals.hr + " • " + activeRes.vitals.pre_med_status,
            }),
          ]),
        ]),
      ])
    );

    async function triggerEmar(medId, action) {
      const resp = await apiPost("/api/valorcare/emar/action", {
        resident_id: activeRes.id,
        med_id: medId,
        action: action,
      });
      if (resp.ok && resp.data.state) {
        state.data = resp.data.state;
        showToast(
          action === "administer"
            ? "Medication administered and signed in eMAR."
            : action === "hold"
            ? "Medication held and logged in eMAR."
            : "PRN pain reassessment closed (1/10)."
        );
        updateRailAndTopbar();
        renderScreen();
      }
    }

    main.appendChild(
      el(
        "section",
        { class: "vc-grid-2", "aria-label": "Medications due at 08:00" },
        (activeRes.medications || []).map(function (med) {
          const isPrn = med.kind === "prn";
          const isGiven = med.status === "given" || med.status === "closed";
          const isHeld = med.status === "held";
          const badgeTone = isGiven ? "success" : isHeld ? "error" : isPrn ? "secondary" : "warning";
          const badgeIcon = isGiven ? "check_circle" : isHeld ? "pause_circle" : isPrn ? "" : "schedule";

          return el(
            "article",
            {
              class: "vc-card",
              style: "justify-content:space-between;" + (isPrn ? " background:var(--vc-surface-low);" : ""),
            },
            [
              el("div", { class: "vc-stack-sm" }, [
                el("header", { class: "vc-row-between", style: "align-items:flex-start;" }, [
                  el("div", { class: "vc-stack-xs" }, [
                    el("h3", { class: "font-title text-title-lg text-on-surface", style: "margin:0;", text: med.name }),
                    el("p", { class: "font-mono text-mono-sm text-muted", style: "margin:0;", text: med.schedule }),
                  ]),
                  pill(med.status_text, badgeTone, badgeIcon),
                ]),
                med.hold_banner
                  ? el("div", { class: "vc-alert-banner warning" }, [
                      icon("info"),
                      el("span", { class: "font-label text-label-md", text: med.hold_banner }),
                    ])
                  : null,
                med.note
                  ? el("p", { class: "font-body text-body-md text-on-surface text-pretty", style: "margin:0;", text: med.note })
                  : null,
              ]),
              el("footer", { class: "vc-card-footer" }, isPrn
                ? [
                    el("button", {
                      type: "button",
                      class: "vc-btn " + (isGiven ? "vc-btn-success" : "vc-btn-outline"),
                      disabled: isGiven,
                      text: isGiven ? "Pain Logged (1/10) ✓" : "Record Pain 1/10 (Effective)",
                      onClick: function () { triggerEmar(med.id, "prn_close"); },
                    }),
                  ]
                : (Boolean(med.hold_banner) || med.status === "hold_review" || med.status === "conflict")
                  ? [
                      el("button", {
                        type: "button",
                        class: "vc-btn " + (isHeld ? "vc-btn-error" : "vc-btn-primary"),
                        disabled: isGiven || isHeld,
                        text: isHeld ? "Held & Escalated ✓" : "Hold med / Escalate to MD",
                        onClick: function () { triggerEmar(med.id, "hold"); },
                      }),
                      el("button", {
                        type: "button",
                        class: "vc-btn " + (isGiven ? "vc-btn-success" : "vc-btn-outline"),
                        disabled: isGiven || isHeld,
                        text: isGiven ? "Administered ✓" : "Administer med (Override)",
                        onClick: function () {
                          if (window.confirm("A clinical hold/safety flag is active on " + med.name + ". Confirm MD override to administer?")) {
                            triggerEmar(med.id, "administer");
                          }
                        },
                      }),
                    ]
                  : [
                      el("button", {
                        type: "button",
                        class: "vc-btn " + (isGiven ? "vc-btn-success" : "vc-btn-primary"),
                        disabled: isGiven || isHeld,
                        text: isGiven ? "Administered ✓" : "Administer med",
                        onClick: function () { triggerEmar(med.id, "administer"); },
                      }),
                      el("button", {
                        type: "button",
                        class: "vc-btn " + (isHeld ? "vc-btn-error" : "vc-btn-outline"),
                        disabled: isGiven || isHeld,
                        text: isHeld ? "Held ✓" : "Hold med",
                        onClick: function () { triggerEmar(med.id, "hold"); },
                      }),
                    ]
              ),
            ]
          );
        })
      )
    );
  }

  // =========================================================================
  // SCREEN 6: Care Rounding — Voice-First Bedside Charting + Clean Sub-Tabs
  // =========================================================================
  function renderRoundingScreen(main) {
    const queue = roundingQueueResidents();
    let activeRes = getResidentById(state.roundingResidentId) || queue[0];
    if (!activeRes) return;
    if (!state.roundingVitalsDraft || state.roundingResidentId !== activeRes.id) {
      resetRoundingDraftFor(activeRes);
    }

    // Clear Plain-English Care Rounding Explainer Banner so executives & staff immediately understand the workflow
    main.appendChild(
      el("section", { class: "vc-explainer-banner", "aria-label": "What is Care Rounding" }, [
        el("div", { class: "vc-stack-xs", style: "flex:1; min-width:280px; gap:4px;" }, [
          el("div", { class: "vc-row", style: "gap:6px;" }, [
            icon("info", "text-primary"),
            el("strong", { class: "font-title text-title-md text-on-surface", text: "What is Care Rounding? — Scheduled 2-Hour Bedside Safety Check-Ins" }),
          ]),
          el("p", {
            class: "font-body text-body-sm text-on-surface",
            style: "margin:0;",
            text: "Every 2 hours, nurses and CNAs check on higher-need veterans to reposition residents (preventing pressure injuries), capture vitals, confirm pain & hydration, and keep families updated.",
          }),
        ]),
        el("div", { class: "vc-step-pills" }, [
          el("span", { class: "vc-step-pill", text: "1. Pick Veteran Due" }),
          el("span", { class: "vc-step-pill", text: "2. Speak or Tap Safety Checks" }),
          el("span", { class: "vc-step-pill", text: "3. Save & Auto-Schedule Next Visit" }),
        ]),
      ])
    );

    const leftQueue = el("section", { class: "vc-stack vc-span-4", "aria-label": "Bedside check-in priority queue" }, [
      el("div", { class: "vc-row-between" }, [
        el("h2", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "Due for Check-In" }),
        el("span", { class: "font-mono text-mono-sm text-muted", text: "Most Urgent First" }),
      ]),
      el(
        "div",
        { class: "vc-stack-sm" },
        queue.map(function (r) {
          const isSel = r.id === activeRes.id;
          const bIcon = r.rounding.badge_tone === "error" ? "schedule" : r.rounding.badge_tone === "warning" ? "vital_signs" : "check_circle";
          const friendlyBadge =
            r.rounding.badge_text === "Turn Overdue"
              ? "2-Hr Turn Overdue"
              : r.rounding.badge_text;
          return el(
            "button",
            {
              type: "button",
              class: "vc-queue-card" + (isSel ? " selected" : ""),
              onClick: function () {
                stopLiveMic();
                resetRoundingDraftFor(r);
                renderScreen();
              },
            },
            [
              el("div", { class: "vc-row-between", style: "width:100%;" }, [
                el("span", { class: "font-mono text-mono-sm text-primary", text: "Rm " + r.room + " • " + r.branch }),
                pill(friendlyBadge, r.rounding.badge_tone, bIcon),
              ]),
              el("span", { class: "font-title text-title-lg text-on-surface", text: r.name }),
              el("span", { class: "font-body text-body-sm text-muted", text: "Why due: " + r.rounding.summary }),
            ]
          );
        })
      ),
    ]);

    const vDraft = state.roundingVitalsDraft;

    async function extractAndApplyRounding(textOverride) {
      const txt = (textOverride !== undefined ? textOverride : state.roundingTranscript).trim() || activeRes.rounding.dictation_sample;
      const resp = await apiPost("/api/valorcare/rounding/dictate", {
        resident_id: activeRes.id,
        transcript_text: txt,
      });
      if (resp.ok) {
        const d = resp.data;
        state.roundingTranscript = d.transcript || txt;
        state.roundingVitalsDraft = {
          bp: d.bp || vDraft.bp,
          hr: d.hr || vDraft.hr,
          spo2: d.spo2 || vDraft.spo2,
          pain: d.pain || vDraft.pain,
        };
        const detected = (d.completed_care_chips || []).map((x) => x.toLowerCase());
        (state.roundingChipsDraft || []).forEach(function (c) {
          if (detected.includes(c.label.toLowerCase())) c.active = true;
        });
        state.roundingMicActive = false;
        showToast("Vitals and bedside care chips auto-filled from voice.");
        renderScreen();
      }
    }

    function toggleBedsideMic() {
      unlockVoicePlayback();
      if (state.roundingMicActive) {
        const liveArea = document.getElementById("bedside-live-transcript");
        const typedNow = ((liveArea && liveArea.value) || state.roundingTranscript || "").trim();
        if (typedNow && typedNow !== "Transcribing voice…") {
          stopLiveMic();
          state.roundingMicActive = false;
          extractAndApplyRounding(typedNow);
          return;
        }
        if (!finishLiveMic()) {
          state.roundingMicActive = false;
          renderScreen();
        }
        return;
      }
      state.roundingMicActive = true;
      state.roundingTranscript = "";
      renderScreen();
      const started = startLiveMic(
        "en",
        function (liveText) {
          state.roundingTranscript = liveText;
          const area = document.getElementById("bedside-live-transcript");
          if (area) area.value = liveText;
        },
        function (finalText, errCode) {
          if (!state.roundingMicActive) return;
          state.roundingMicActive = false;
          const liveArea = document.getElementById("bedside-live-transcript");
          const best = (finalText || (liveArea && liveArea.value) || state.roundingTranscript || "").trim();
          if (best && best !== "Transcribing voice…") {
            extractAndApplyRounding(best);
          } else {
            if (errCode !== "not-allowed" && errCode !== "audio-capture") {
              showToast("Didn't hear any speech — check your mic or type bedside notes and apply.");
            }
            renderScreen();
          }
        },
        activeRes.rounding.dictation_sample,
        { continuous: true, autoStopSilenceMs: 1800, enableAudioBackup: true }
      );
      if (!started) {
        state.roundingMicActive = false;
        renderScreen();
      }
    }

    const headerSubTabs =
      activeRes.id === "delgado"
        ? el("div", { class: "vc-seg-tabs", role: "tablist" }, [
            el("button", {
              type: "button",
              role: "tab",
              class: "vc-seg-tab",
              "aria-selected": String(state.roundingSubTab === "bedside"),
              text: "Bedside Rounding",
              onClick: function () { state.roundingSubTab = "bedside"; renderScreen(); },
            }),
            el("button", {
              type: "button",
              role: "tab",
              class: "vc-seg-tab",
              "aria-selected": String(state.roundingSubTab === "weight"),
              text: "28-Day Weight & Family Call",
              onClick: function () { state.roundingSubTab = "weight"; renderScreen(); },
            }),
          ])
        : pill(activeRes.rounding.assist_badge || "Standard Assist", "secondary");

    const rightHeader = el("div", { class: "vc-card-header" }, [
      el("div", { class: "vc-stack-xs" }, [
        el("span", { class: "font-mono text-mono-sm text-primary", text: "ROOM " + activeRes.room + " • " + activeRes.branch.toUpperCase() + " • " + activeRes.age + "Y" }),
        el("h2", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: activeRes.name }),
      ]),
      headerSubTabs,
    ]);

    let rightBody = [];
    if (activeRes.id === "delgado" && state.roundingSubTab === "weight") {
      const overlay = state.data.overlay;
      const wtAlert = state.data.weight_alert;
      const chartBox = el("div", { class: "vc-chart-box" });
      mountSvg(chartBox, state.data.charts.weight_svg);
      rightBody = [
        el("div", { class: "vc-row-between" }, [
          el("span", { class: "font-title text-title-md text-on-surface", text: "Confirmed 28-Day Weight Trend" }),
          pill(wtAlert.pct_change + "% (" + wtAlert.delta_lb + " lb) • Weight Watch", "warning"),
        ]),
        chartBox,
        el("div", { class: "vc-card-low vc-stack-sm" }, [
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-label text-label-md text-primary", text: "Warm Bilingual Wellness Call — Carmen Delgado (ES ⇄ EN)" }),
            pill("Preset Voices • Zero Voiceprints", "secondary"),
          ]),
          el("p", {
            class: "font-body text-body-md text-on-surface text-pretty",
            style: "margin:0;",
            text: overlay.family_call_logged
              ? "Logged to Care Record: " + overlay.family_call_summary_en
              : "Carmen shared Ray loves warm chicken soup and morning black coffee and will visit tomorrow afternoon. Qualified medical interpreters remain required for clinical consent.",
          }),
          el("div", { class: "vc-row" }, [
            el(
              "button",
              {
                type: "button",
                class: "vc-btn vc-btn-secondary vc-btn-sm",
                onClick: function () {
                  speakUtterance("Hola Sra. Delgado, llamamos del Hogar de Veteranos en LaSalle para compartir que Ray está tranquilo y la dietista está preparando su sopa de pollo favorita.", "es");
                  showToast("Playing Spanish family outreach audio.");
                },
              },
              [icon("record_voice_over"), el("span", { text: "Play Spanish Outreach" })]
            ),
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-sm " + (overlay.family_call_logged ? "vc-btn-success" : "vc-btn-primary"),
              disabled: !!overlay.family_call_logged,
              text: overlay.family_call_logged ? "Family Call Logged ✓" : "Log Approved Family Call",
              onClick: async function () {
                const resp = await apiPost("/api/moment04/log-call", {});
                if (resp.ok) {
                  showToast("Bilingual family call logged — VA Survey Readiness updated.");
                  await refreshState();
                }
              },
            }),
          ]),
        ]),
      ];
    } else {
      function vitalField(labelText, key) {
        return el("label", { class: "vc-field" }, [
          el("span", { class: "vc-field-label", text: labelText }),
          el("input", {
            type: "text",
            class: "vc-input mono",
            value: vDraft[key] || "",
            onInput: function (e) { vDraft[key] = e.target.value; },
          }),
        ]);
      }

      const bedsideArea = el("textarea", {
        id: "bedside-live-transcript",
        name: "bedside_live_transcript",
        class: "vc-textarea",
        rows: "2",
        placeholder: state.roundingMicActive
          ? "Listening… speak vitals & care actions (auto-fills when you pause)..."
          : "Spoken bedside vitals & observations appear here...",
        onInput: function (e) { state.roundingTranscript = e.target.value; },
      });
      bedsideArea.value = state.roundingTranscript;

      rightBody = [
        // PROMINENT VOICE DICTATION HERO BAR AT TOP
        el("div", { class: "vc-voice-hero" + (state.roundingMicActive ? " listening" : "") }, [
          el("div", { class: "vc-row-between" }, [
            el("div", { class: "vc-row" }, [
              waveform(),
              el("span", {
                class: "font-title text-title-md " + (state.roundingMicActive ? "text-error" : "text-primary"),
                text: state.roundingMicActive ? "Listening — Speak Vitals & Care Actions…" : "Hands-Free Bedside Voice Dictation",
              }),
            ]),
          ]),
          el("div", { class: "vc-row" }, [
            el(
              "button",
              {
                type: "button",
                class: "vc-btn " + (state.roundingMicActive ? "vc-btn-error" : "vc-btn-primary"),
                onClick: toggleBedsideMic,
              },
              [icon("mic"), el("span", { text: state.roundingMicActive ? "Stop & Auto-Fill Vitals" : "Start Bedside Voice Dictation" })]
            ),
            el(
              "button",
              {
                type: "button",
                class: "vc-btn vc-btn-outline",
                onClick: function () {
                  speakUtterance(activeRes.rounding.dictation_sample, "en");
                  extractAndApplyRounding(activeRes.rounding.dictation_sample);
                },
              },
              [icon("volume_up", "text-primary"), el("span", { text: "Sample Bedside Voice" })]
            ),
          ]),
          state.roundingMicActive || state.roundingTranscript
            ? el("div", { class: "vc-stack-xs" }, [
                bedsideArea,
                !state.roundingMicActive && state.roundingTranscript.trim()
                  ? el("div", { class: "vc-row", style: "justify-content:flex-end;" }, [
                      el(
                        "button",
                        {
                          type: "button",
                          class: "vc-btn vc-btn-primary vc-btn-sm",
                          onClick: function () { extractAndApplyRounding(bedsideArea.value || state.roundingTranscript); },
                        },
                        [icon("check"), el("span", { text: "Auto-Fill Vitals from Note" })]
                      ),
                    ])
                  : null,
              ])
            : null,
        ]),

        el("div", { class: "vc-grid-4", style: "gap:12px;" }, [
          vitalField("BP (mmHg)", "bp"),
          vitalField("Heart Rate", "hr"),
          vitalField("SpO2 (%)", "spo2"),
          vitalField("Pain (0–10)", "pain"),
        ]),

        el("div", { class: "vc-stack-sm" }, [
          el("span", { class: "font-title text-title-md text-on-surface", text: "One-Tap Bedside Care" }),
          el(
            "div",
            { class: "vc-row" },
            (state.roundingChipsDraft || []).map(function (chip) {
              return el("button", {
                type: "button",
                class: "vc-chip" + (chip.active ? " care-active" : ""),
                text: chip.label + (chip.active ? " ✓" : ""),
                onClick: function () { chip.active = !chip.active; renderScreen(); },
              });
            })
          ),
        ]),

        el("footer", { class: "vc-card-footer", style: "justify-content:space-between;" }, [
          el("span", { class: "font-body text-body-md text-muted" }, [
            "Next Q2H turn auto-schedules for ",
            el("strong", { class: "font-mono text-on-surface", text: activeRes.rounding.next_turn_time || "09:45" }),
          ]),
          el(
            "button",
            {
              type: "button",
              class: "vc-btn vc-btn-primary",
              onClick: async function () {
                const activeChipLabels = (state.roundingChipsDraft || []).filter((c) => c.active).map((c) => c.label);
                const resp = await apiPost("/api/valorcare/rounding/save", {
                  resident_id: activeRes.id,
                  bp: vDraft.bp,
                  hr: vDraft.hr,
                  spo2: vDraft.spo2,
                  pain: vDraft.pain,
                  active_chips: activeChipLabels,
                  note: state.roundingTranscript,
                });
                if (resp.ok && resp.data.state) {
                  state.data = resp.data.state;
                  showToast("Rounding saved for " + activeRes.name + " — Queue & Census updated.");
                  updateRailAndTopbar();
                  renderScreen();
                }
              },
            },
            [icon("check_circle"), el("span", { text: "Save Rounding Entry" })]
          ),
        ]),
      ];
    }

    main.appendChild(
      el("div", { class: "vc-grid-12" }, [
        leftQueue,
        el("section", { class: "vc-card vc-card-lg vc-span-8", "aria-label": "Bedside vitals and rounding entry" }, [rightHeader, ...rightBody]),
      ])
    );
  }

  // =========================================================================
  // SCREEN 7: IDVA Statewide Executive Dashboard (Clean 3-Tab Boardroom View)
  // =========================================================================
  function renderExecutiveHomeDrilldownModal(container) {
    const h = getHomeById(state.execDrilldownHomeId);
    if (!h) return;
    const allShifts = ((state.data.facility_schedule || {}).staff_shifts || []).filter(function (s) {
      return s.home_id === h.id;
    });
    const openShifts = allShifts.filter(function (s) {
      return s.status === "open_calloff" || s.status === "open_float";
    });
    const homeApps = (state.data.admissions_applications || []).filter(function (a) {
      return a.home_id === h.id && a.stage !== "WITHDRAWN_ADMITTED_ELSEWHERE" && a.stage !== "WITHDRAWN_BY_APPLICANT";
    });
    const homeResidents = (state.data.residents || []).filter(function (r) {
      return r.home_id === h.id;
    });
    const occPct = ((h.occupied / h.capacity) * 100).toFixed(1);
    const cushion = h.beds_above_90_floor != null ? h.beds_above_90_floor : (h.occupied - Math.ceil(h.capacity * 0.9));
    const cushionTone = cushion >= 3 ? "success" : cushion >= 1 ? "warning" : "error";
    const dailyPerDiem = Number(h.est_daily_va_per_diem_usd || (h.occupied * 141)).toLocaleString("en-US");

    const closeModal = function () {
      state.execDrilldownHomeId = null;
      renderScreen();
    };

    const backdrop = el("div", {
      class: "vc-modal-backdrop",
      role: "dialog",
      "aria-modal": "true",
      "aria-label": h.full_name + " executive drill-down",
      onClick: function (e) { if (e.target === backdrop) closeModal(); },
    }, [
      el("div", { class: "vc-modal-card", style: "max-width:740px;" }, [
        el("div", { class: "vc-row-between", style: "padding-bottom:10px; border-bottom:1px solid var(--vc-outline-variant);" }, [
          el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
            el("span", { class: "font-label text-label-sm text-primary", text: "SINGLE-FACILITY EXECUTIVE DRILL-DOWN" }),
            el("h2", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: h.full_name }),
            el("span", { class: "font-mono text-mono-sm text-muted", text: (h.address || "") + (h.admin ? " • Admin: " + h.admin : "") }),
          ]),
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-outline vc-btn-sm",
            "aria-label": "Close facility drill-down",
            onClick: closeModal,
          }, [icon("close"), el("span", { text: "Close" })]),
        ]),

        el("div", { class: "vc-grid-4", style: "gap:10px;" }, [
          el("div", { class: "vc-card-low vc-stack-xs", style: "gap:2px;" }, [
            el("span", { class: "font-label text-label-sm text-muted", text: "Occupancy" }),
            el("strong", { class: "font-title text-title-md text-on-surface tabular-nums", text: h.occupied + " / " + h.capacity + " (" + occPct + "%)" }),
            el("span", { class: "font-mono text-mono-sm text-muted", text: (h.beds_open || (h.capacity - h.occupied)) + " open beds" }),
          ]),
          el("div", { class: "vc-card-low vc-stack-xs", style: "gap:2px;" }, [
            el("span", { class: "font-label text-label-sm text-muted", text: "90% VA Floor Cushion" }),
            pill((cushion >= 0 ? "+" : "") + cushion + (Math.abs(cushion) === 1 ? " bed" : " beds"), cushionTone),
            el("span", { class: "font-mono text-mono-sm text-muted", text: "Floor: " + (h.floor_90_beds || Math.ceil(h.capacity * 0.9)) + " beds" }),
          ]),
          el("div", { class: "vc-card-low vc-stack-xs", style: "gap:2px;" }, [
            el("span", { class: "font-label text-label-sm text-muted", text: "Est. Daily VA Per-Diem" }),
            el("strong", { class: "font-title text-title-md text-on-surface tabular-nums", text: "$" + dailyPerDiem }),
            el("span", { class: "font-mono text-mono-sm text-muted", text: "eMAR " + h.emar_pct + "% on-time" }),
          ]),
          el("div", { class: "vc-card-low vc-stack-xs", style: "gap:2px;" }, [
            el("span", { class: "font-label text-label-sm text-muted", text: "RN / CNA Staffing" }),
            el("strong", { class: "font-title text-title-md " + (h.staffing_pct < 95 ? "text-warning" : "text-success"), text: h.staffing_pct + "%" }),
            el("span", { class: "font-mono text-mono-sm text-muted", text: openShifts.length + " open shift" + (openShifts.length === 1 ? "" : "s") }),
          ]),
        ]),

        el("div", { class: "vc-grid-2", style: "gap:12px;" }, [
          el("div", { class: "vc-card-low vc-stack-xs" }, [
            el("div", { class: "vc-row-between" }, [
              el("span", { class: "font-label text-label-md text-primary", text: "Staffing & Survey Status" }),
              pill(h.survey_status, h.survey_tone),
            ]),
            openShifts.length > 0
              ? el("div", { class: "vc-stack-xs", style: "gap:4px;" }, openShifts.map(function (sh) {
                  return el("span", {
                    class: "font-body text-body-sm text-on-surface",
                    text: "• " + (sh.date_label || sh.day_key) + " " + sh.shift_period + " (" + sh.role + ") — " + sh.wing,
                  });
                }))
              : el("span", { class: "font-body text-body-sm text-muted", text: "All scheduled RN, LPN, and CNA shifts covered across units." }),
          ]),
          el("div", { class: "vc-card-low vc-stack-xs" }, [
            el("div", { class: "vc-row-between" }, [
              el("span", { class: "font-label text-label-md text-primary", text: "Admissions & Waitlist Pipeline" }),
              pill(homeApps.length + " Active", "secondary"),
            ]),
            el("span", {
              class: "font-body text-body-sm text-on-surface",
              text: "Waitlisted: " + (h.waitlisted_count != null ? h.waitlisted_count : 0) + " • Active Residents Loaded: " + homeResidents.length + " • Care Levels: " + (h.care_level_labels || ["Skilled Nursing"]).join(", "),
            }),
          ]),
        ]),

        el("div", { class: "vc-row", style: "flex-wrap:wrap; gap:8px; padding-top:8px; border-top:1px solid var(--vc-outline-variant);" }, [
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-primary vc-btn-sm",
            onClick: function () {
              state.execDrilldownHomeId = null;
              state.scheduleSelectedHomeId = h.id;
              state.scheduleTab = "shifts";
              navigateTo("schedule");
            },
          }, [icon("calendar_month"), el("span", { text: "Open " + h.short_name + " Schedule" })]),
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-outline vc-btn-sm",
            onClick: function () {
              state.execDrilldownHomeId = null;
              state.admissionsHomeFilter = h.id;
              navigateTo("intake", { intakeView: "queue" });
            },
          }, [icon("assignment_ind"), el("span", { text: "Open Admissions Queue" })]),
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-outline vc-btn-sm",
            onClick: function () {
              state.execDrilldownHomeId = null;
              state.censusHomeFilter = h.id;
              navigateTo("census");
            },
          }, [icon("groups"), el("span", { text: "View " + h.short_name + " Residents" })]),
        ]),
      ]),
    ]);
    container.appendChild(backdrop);
  }

  function buildExecutiveOccupancyBarSvg(homes) {
    const rowH = 44;
    const padTop = 26;
    const padBottom = 26;
    const leftW = 148;
    const rightW = 78;
    const chartW = 340;
    const totalW = leftW + chartW + rightW;
    const totalH = padTop + homes.length * rowH + padBottom;
    const floorX = leftW + Math.round(chartW * 0.9);

    let rowsSvg = "";
    homes.forEach(function (h, idx) {
      const y = padTop + idx * rowH;
      const pct = h.capacity ? Math.min(100, (h.occupied / h.capacity) * 100) : 0;
      const barW = Math.max(8, Math.round((pct / 100) * chartW));
      const cushion = h.beds_above_90_floor != null ? h.beds_above_90_floor : (h.occupied - Math.ceil(h.capacity * 0.9));
      const gradId = cushion >= 3 ? "execGradGreen" : cushion >= 1 ? "execGradAmber" : "execGradRed";
      const label = escapeSvgText((h.short_name || h.full_name || "Home").slice(0, 18));
      const valText = pct.toFixed(1) + "% (" + h.occupied + "/" + h.capacity + ")";
      rowsSvg +=
        '<g class="vc-exec-bar-row" data-home-id="' + escapeSvgText(h.id) + '" style="cursor:pointer;">' +
        '<text x="' + (leftW - 10) + '" y="' + (y + 22) + '" text-anchor="end" font-family="-apple-system,BlinkMacSystemFont,sans-serif" font-size="12.5" font-weight="700" fill="#0f172a">' + label + "</text>" +
        '<rect x="' + leftW + '" y="' + (y + 7) + '" width="' + chartW + '" height="22" rx="11" fill="#e2e8f0" opacity="0.65"/>' +
        '<rect x="' + leftW + '" y="' + (y + 7) + '" width="' + barW + '" height="22" rx="11" fill="url(#' + gradId + ')"/>' +
        '<text x="' + (leftW + chartW + 8) + '" y="' + (y + 22) + '" font-family="ui-monospace,monospace" font-size="11.5" font-weight="700" fill="#1e293b">' + escapeSvgText(valText) + "</text>" +
        "</g>";
    });

    return (
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + totalW + " " + totalH + '" style="width:100%; height:auto; display:block;">' +
      "<defs>" +
      '<linearGradient id="execGradGreen" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#059669"/><stop offset="100%" stop-color="#14b8a6"/></linearGradient>' +
      '<linearGradient id="execGradAmber" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#d97706"/><stop offset="100%" stop-color="#f59e0b"/></linearGradient>' +
      '<linearGradient id="execGradRed" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#dc2626"/><stop offset="100%" stop-color="#f43f5e"/></linearGradient>' +
      "</defs>" +
      rowsSvg +
      '<line x1="' + floorX + '" y1="' + (padTop - 8) + '" x2="' + floorX + '" y2="' + (totalH - padBottom + 4) + '" stroke="#dc2626" stroke-width="2" stroke-dasharray="5,4"/>' +
      '<rect x="' + (floorX - 54) + '" y="2" width="108" height="18" rx="9" fill="#fee2e2"/>' +
      '<text x="' + floorX + '" y="14.5" text-anchor="middle" font-family="-apple-system,BlinkMacSystemFont,sans-serif" font-size="10.5" font-weight="800" fill="#b91c1c">90% VA Floor</text>' +
      "</svg>"
    );
  }

  function buildExecutiveCareMixDonutSvg(homes) {
    let skilled = 0;
    let memory = 0;
    let indep = 0;
    homes.forEach(function (h) {
      const cap = Number(h.capacity || 100);
      const lvls = (h.care_level_labels || h.care_levels || ["Skilled Nursing"]).map(function (c) { return String(c).toLowerCase(); });
      const hasMem = lvls.some(function (c) { return c.includes("memory"); });
      const hasInd = lvls.some(function (c) { return c.includes("independent") || c.includes("domiciliary"); });
      if (hasMem && hasInd) {
        skilled += Math.round(cap * 0.55);
        memory += Math.round(cap * 0.25);
        indep += Math.max(0, cap - Math.round(cap * 0.55) - Math.round(cap * 0.25));
      } else if (hasMem) {
        skilled += Math.round(cap * 0.68);
        memory += Math.max(0, cap - Math.round(cap * 0.68));
      } else if (hasInd) {
        indep += cap;
      } else {
        skilled += cap;
      }
    });
    const total = Math.max(1, skilled + memory + indep);
    const segments = [
      { label: "Skilled Nursing", val: skilled, color: "#2563eb" },
      { label: "Memory Care", val: memory, color: "#7c3aed" },
      { label: "Independent / Domiciliary", val: indep, color: "#0d9488" },
    ].filter(function (s) { return s.val > 0; });

    const r = 56;
    const circ = 2 * Math.PI * r;
    let offset = 0;
    let arcs = "";
    segments.forEach(function (seg) {
      const frac = seg.val / total;
      const dash = frac * circ;
      arcs +=
        '<circle cx="80" cy="80" r="' + r + '" fill="none" stroke="' + seg.color + '" stroke-width="20" ' +
        'stroke-dasharray="' + dash.toFixed(2) + " " + (circ - dash).toFixed(2) + '" ' +
        'stroke-dashoffset="' + (-offset).toFixed(2) + '" transform="rotate(-90 80 80)"/>';
      offset += dash;
    });

    let legend = "";
    segments.forEach(function (seg, i) {
      const ly = 36 + i * 38;
      const pct = ((seg.val / total) * 100).toFixed(0);
      legend +=
        '<rect x="176" y="' + ly + '" width="12" height="12" rx="4" fill="' + seg.color + '"/>' +
        '<text x="196" y="' + (ly + 10) + '" font-family="-apple-system,BlinkMacSystemFont,sans-serif" font-size="12.5" font-weight="700" fill="#0f172a">' + escapeSvgText(seg.label) + "</text>" +
        '<text x="196" y="' + (ly + 26) + '" font-family="ui-monospace,monospace" font-size="11.5" fill="#475569">' + seg.val + " beds (" + pct + "%)</text>";
    });

    return (
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 385 162" style="width:100%; height:auto; display:block;">' +
      '<circle cx="80" cy="80" r="' + r + '" fill="none" stroke="#e2e8f0" stroke-width="20"/>' +
      arcs +
      '<text x="80" y="76" text-anchor="middle" font-family="-apple-system,BlinkMacSystemFont,sans-serif" font-size="20" font-weight="800" fill="#0f172a">' + total + "</text>" +
      '<text x="80" y="94" text-anchor="middle" font-family="-apple-system,BlinkMacSystemFont,sans-serif" font-size="10.5" font-weight="600" fill="#64748b">TOTAL BEDS</text>' +
      legend +
      "</svg>"
    );
  }

  function buildBqInlineBarChartSvg(chartSpec, rows) {
    if (!chartSpec || !rows || !rows.length) return "";
    const lk = chartSpec.label_key;
    const vk = chartSpec.value_key;
    const unit = chartSpec.unit || "";
    const slice = rows.slice(0, 7);
    const maxVal = Math.max(1, ...slice.map(function (r) { return Math.abs(Number(r[vk] || 0)); }));
    const barColors = ["#2563eb", "#7c3aed", "#059669", "#d97706", "#0891b2", "#db2777", "#4f46e5"];
    const rowH = 34;
    const leftW = 136;
    const chartW = 280;
    const rightW = 96;
    const totalW = leftW + chartW + rightW;
    const totalH = 12 + slice.length * rowH + 8;

    let bars = "";
    slice.forEach(function (r, i) {
      const y = 10 + i * rowH;
      const val = Number(r[vk] || 0);
      const w = Math.max(6, Math.round((Math.abs(val) / maxVal) * chartW));
      const lbl = escapeSvgText(String(r[lk] || "Item").slice(0, 18));
      const fmtVal =
        unit === "$"
          ? "$" + val.toLocaleString("en-US")
          : val.toLocaleString("en-US") + unit;
      bars +=
        '<text x="' + (leftW - 8) + '" y="' + (y + 18) + '" text-anchor="end" font-family="-apple-system,BlinkMacSystemFont,sans-serif" font-size="12" font-weight="600" fill="#1e293b">' + lbl + "</text>" +
        '<rect x="' + leftW + '" y="' + (y + 6) + '" width="' + chartW + '" height="16" rx="8" fill="#e2e8f0" opacity="0.6"/>' +
        '<rect x="' + leftW + '" y="' + (y + 6) + '" width="' + w + '" height="16" rx="8" fill="' + barColors[i % barColors.length] + '"/>' +
        '<text x="' + (leftW + chartW + 8) + '" y="' + (y + 18) + '" font-family="ui-monospace,monospace" font-size="11.5" font-weight="700" fill="#0f172a">' + escapeSvgText(fmtVal) + "</text>";
    });

    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + totalW + " " + totalH + '" style="width:100%; height:auto; display:block;">' + bars + "</svg>";
  }

  async function askBigQueryDataAgent(questionText) {
    const q = String(questionText || state.bqAgentInput || "").trim();
    if (!q) {
      showToast("Enter a question to analyze your statewide data.");
      return;
    }
    state.bqAgentInput = q;
    state.bqAgentLoading = true;
    renderScreen();
    try {
      const resp = await apiPost("/api/valorcare/executive/bq-agent", { question: q });
      if (!resp.ok || !resp.data || !resp.data.ok) {
        showToast((resp.data && (resp.data.detail || resp.data.error)) || "Unable to analyze that question right now.");
        return;
      }
      state.bqAgentResult = resp.data;
      state.bqShowSql = false;
      state.bqAgentHistory = [
        { question: q, answer: resp.data.answer, row_count: resp.data.row_count },
        ...(state.bqAgentHistory || []).slice(0, 4),
      ];
    } catch (err) {
      showToast("Unable to analyze that question right now.");
    } finally {
      state.bqAgentLoading = false;
      renderScreen();
    }
  }

  function renderBigQueryDataAgentPanel(container, sc) {
    const suggestions = [
      "Which homes are closest to the 90% VA per-diem floor?",
      "Estimate daily and monthly VA per-diem revenue by home",
      "Compare RN/CNA staffing coverage and open shifts across all homes",
      "Show waitlisted applicants by home and care level",
      "Summarize active VA 70%+ billing protection alerts",
    ];
    const res = state.bqAgentResult;

    const panel = el("section", { class: "vc-bq-panel", "aria-label": "Ask Your Data" }, [
      el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:8px;" }, [
        el("div", { class: "vc-row", style: "gap:10px; align-items:center;" }, [
          el(
            "span",
            {
              style:
                "width:36px; height:36px; border-radius:12px; background:linear-gradient(135deg, #1d4ed8, #6d28d9); color:#ffffff; display:inline-flex; align-items:center; justify-content:center; flex-shrink:0;",
            },
            [icon("auto_awesome")]
          ),
          el("div", { class: "vc-stack-xs", style: "gap:1px;" }, [
            el("h2", {
              class: "font-headline text-headline-md text-on-surface",
              style: "margin:0;",
              text: "Ask Your Data",
            }),
            el("span", {
              class: "font-body text-body-sm text-muted",
              text: "Ask questions about " + sc.state_name + " occupancy, VA per-diem revenue, staffing, or waitlists in plain English.",
            }),
          ]),
        ]),
        res
          ? el("button", {
              type: "button",
              class: "vc-btn vc-btn-outline vc-btn-sm",
              text: "Clear Result",
              onClick: function () {
                state.bqAgentResult = null;
                state.bqAgentInput = "";
                renderScreen();
              },
            })
          : null,
      ]),

      // Natural language command bar
      el("div", { class: "vc-row", style: "gap:8px; flex-wrap:nowrap;" }, [
        el("input", {
          type: "text",
          id: "vc-bq-agent-input",
          class: "vc-input",
          style: "flex:1; background:#ffffff; border-color:rgba(37,99,235,0.28); min-height:44px; font-size:14.5px;",
          placeholder: "Ask a question (e.g. 'Estimate monthly VA per-diem revenue by home' or 'Which homes are closest to the 90% floor?')...",
          value: state.bqAgentInput || "",
          onInput: function (e) { state.bqAgentInput = e.target.value; },
          onKeydown: function (e) {
            if (e.key === "Enter" && !state.bqAgentLoading) askBigQueryDataAgent();
          },
        }),
        el(
          "button",
          {
            type: "button",
            id: "vc-bq-agent-submit",
            class: "vc-btn vc-btn-primary",
            style: "background:linear-gradient(135deg, #1d4ed8, #6d28d9); min-height:44px; padding:0 20px;",
            disabled: state.bqAgentLoading,
            onClick: function () { askBigQueryDataAgent(); },
          },
          [
            icon(state.bqAgentLoading ? "hourglass_top" : "search"),
            el("span", { text: state.bqAgentLoading ? "Analyzing…" : "Ask" }),
          ]
        ),
      ]),

      // One-click suggested questions
      el(
        "div",
        { class: "vc-row", style: "gap:6px; flex-wrap:wrap;" },
        suggestions.map(function (q) {
          return el("button", {
            type: "button",
            class: "vc-bq-chip",
            disabled: state.bqAgentLoading,
            text: q,
            onClick: function () { askBigQueryDataAgent(q); },
          });
        })
      ),
    ]);

    if (res) {
      const chartBox = res.chart && res.rows && res.rows.length
        ? el("div", { class: "vc-card-low", style: "padding:12px 14px;" }, [
            el("span", { class: "font-label text-label-sm text-primary", text: res.chart.title || "Visual Breakdown" }),
            (function () {
              const box = el("div", { style: "margin-top:6px;" });
              mountSvg(box, buildBqInlineBarChartSvg(res.chart, res.rows));
              return box;
            })(),
          ])
        : null;

      const cols = res.columns || [];
      const rows = res.rows || [];

      panel.appendChild(
        el("div", { class: "vc-bq-answer-box" }, [
          el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:8px;" }, [
            el("div", { class: "vc-row", style: "gap:8px;" }, [
              icon("insights", "text-primary"),
              el("strong", { class: "font-title text-title-md text-on-surface", text: "Executive Insight" }),
            ]),
            pill(res.row_count + (res.row_count === 1 ? " record" : " records"), "secondary"),
          ]),
          el("p", {
            class: "font-body text-body-md text-on-surface text-pretty",
            style: "margin:0; font-weight:500; font-size:15px;",
            text: res.answer,
          }),
          chartBox,
          cols.length && rows.length
            ? el("div", { class: "vc-table-wrap", style: "max-height:240px; overflow-y:auto;" }, [
                el("table", { class: "vc-table" }, [
                  el("thead", null, [
                    el(
                      "tr",
                      null,
                      cols.map(function (c) {
                        return el("th", { text: c.replace(/_/g, " ").toUpperCase() });
                      })
                    ),
                  ]),
                  el(
                    "tbody",
                    null,
                    rows.slice(0, 10).map(function (r) {
                      return el(
                        "tr",
                        null,
                        cols.map(function (c) {
                          const v = r[c];
                          const isMoney = c.includes("usd");
                          const txt =
                            v == null
                              ? "—"
                              : isMoney && !isNaN(Number(v))
                              ? "$" + Number(v).toLocaleString("en-US")
                              : String(v);
                          return el("td", { class: "font-mono text-mono-sm tabular-nums", text: txt });
                        })
                      );
                    })
                  ),
                ]),
              ])
            : null,
        ])
      );
    }

    container.appendChild(panel);
  }

  function renderExecutiveScreen(main) {
    const sc = getStateConfig();
    const sw = state.data.statewide_summary;
    const homes = state.data.homes || [];
    const feed = state.data.operational_feed || [];
    const rbac = state.data.rbac;
    const alert = state.data.benefit_alert || {};
    const binder = state.data.survey_binder || { located_count: 0, total_items: 0, items: [] };
    const pol = state.data.policy_comparison;
    const billPaused = alert.billing_status === "PAUSED_NOTICE_QUEUED";
    const dailyPerDiem = Number(sw.est_daily_va_per_diem_usd || (sw.occupied * 141));
    const monthlyPerDiemStr = "$" + (dailyPerDiem * 30).toLocaleString("en-US");
    const floorWatchCount = homes.filter(function (h) {
      const c = h.beds_above_90_floor != null ? h.beds_above_90_floor : (h.occupied - Math.ceil(h.capacity * 0.9));
      return c <= 1;
    }).length;

    // 1. Vibrant State-Themed Executive Command Hero Banner
    main.appendChild(
      el("section", { class: "vc-exec-hero", "aria-label": "Executive summary banner" }, [
        el("div", { class: "vc-stack-xs", style: "gap:4px;" }, [
          el("span", {
            class: "font-mono text-mono-sm",
            style: "color:rgba(255,255,255,0.85); letter-spacing:0.06em;",
            text: (sc.agency_abbr || sc.state_code).toUpperCase() + " EXECUTIVE COMMAND • " + homes.length + " VETERANS' HOMES",
          }),
          el("h2", {
            class: "font-headline text-headline-lg",
            style: "margin:0; color:#ffffff;",
            text: sc.state_name + " Statewide Executive Dashboard",
          }),
          el("span", {
            class: "font-body text-body-sm",
            style: "color:rgba(255,255,255,0.88);",
            text: "Est. Federal VA Per-Diem Run-Rate: " + monthlyPerDiemStr + "/month • " + sw.occupied + " Veterans Served Statewide",
          }),
        ]),
        el("div", { class: "vc-row", style: "gap:8px; flex-wrap:wrap;" }, [
          el("a", {
            href: "/api/valorcare/executive/export?format=csv",
            download: sc.state_code.toLowerCase() + "_statewide_briefing.csv",
            class: "vc-btn vc-btn-sm",
            style: "text-decoration:none; background:rgba(255,255,255,0.16); color:#ffffff; border:1px solid rgba(255,255,255,0.35);",
          }, [icon("download"), el("span", { text: "Export CSV" })]),
          el("a", {
            href: "/api/valorcare/executive/export?format=html",
            target: "_blank",
            rel: "noopener noreferrer",
            class: "vc-btn vc-btn-sm",
            style: "text-decoration:none; background:#ffffff; color:#0f172a; font-weight:700;",
          }, [icon("print"), el("span", { text: "Print / PDF Brief" })]),
        ]),
      ])
    );

    // 2. Top-of-Page Executive "Ask Your Data" Command Bar (natural-language Q&A before diving into reports)
    renderBigQueryDataAgentPanel(main, sc);

    // 3. Four Impactful, Color-Coded Executive KPI Cards (fewer metrics, higher visual impact)
    main.appendChild(
      el("section", { class: "vc-grid-4", "aria-label": "Impactful statewide KPIs" }, [
        el("article", { class: "vc-exec-kpi tone-blue" }, [
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-label text-label-md", style: "color:#1e3a8a;", text: "Statewide Occupancy" }),
            el("span", { class: "vc-exec-kpi-icon" }, [icon("bed")]),
          ]),
          el("div", { class: "vc-row-between", style: "align-items:baseline;" }, [
            el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: sw.occupancy_pct + "%" }),
            pill(sw.occupied + " / " + sw.capacity + " beds", "secondary"),
          ]),
          el("div", { class: "vc-exec-meter" }, [
            el("div", { class: "vc-exec-meter-fill", style: "width:" + Math.min(100, Number(sw.occupancy_pct || 0)) + "%; background:linear-gradient(90deg, #1d4ed8, #0ea5e9);" }),
          ]),
          el("span", { class: "font-mono text-mono-sm", style: "color:#1e40af;", text: "VA Per-Diem: $" + dailyPerDiem.toLocaleString("en-US") + "/day" }),
        ]),

        el("article", { class: "vc-exec-kpi tone-emerald" }, [
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-label text-label-md", style: "color:#065f46;", text: "RN / CNA Coverage" }),
            el("span", { class: "vc-exec-kpi-icon" }, [icon("medical_services")]),
          ]),
          el("div", { class: "vc-row-between", style: "align-items:baseline;" }, [
            el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: sw.staffing_pct + "%" }),
            pill(floorWatchCount > 0 ? floorWatchCount + " Floor Watch" : "Floor Protected", floorWatchCount > 0 ? "warning" : "success"),
          ]),
          el("div", { class: "vc-exec-meter" }, [
            el("div", { class: "vc-exec-meter-fill", style: "width:" + Math.min(100, Number(sw.staffing_pct || 0)) + "%; background:linear-gradient(90deg, #059669, #14b8a6);" }),
          ]),
          el("span", {
            class: "font-mono text-mono-sm",
            style: "color:#047857;",
            text: sw.float_agency_savings_usd
              ? "Float Savings: $" + Number(sw.float_agency_savings_usd).toLocaleString("en-US")
              : "90% VA Floor Active",
          }),
        ]),

        el("article", { class: "vc-exec-kpi tone-violet" }, [
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-label text-label-md", style: "color:#5b21b6;", text: "Clinical eMAR Safety" }),
            el("span", { class: "vc-exec-kpi-icon" }, [icon("verified_user")]),
          ]),
          el("div", { class: "vc-row-between", style: "align-items:baseline;" }, [
            el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: sw.emar_pct + "%" }),
            pill(sw.emar_mom_delta || "+0.6% MoM", "success"),
          ]),
          el("div", { class: "vc-exec-meter" }, [
            el("div", { class: "vc-exec-meter-fill", style: "width:" + Math.min(100, Number(sw.emar_pct || 0)) + "%; background:linear-gradient(90deg, #6d28d9, #a855f7);" }),
          ]),
          el("span", { class: "font-mono text-mono-sm", style: "color:#6d28d9;", text: "Fall Rate: " + (sw.fall_rate_per_1k != null ? sw.fall_rate_per_1k : "1.8") + " / 1k bed-days" }),
        ]),

        el("article", { class: "vc-exec-kpi tone-amber" }, [
          el("div", { class: "vc-row-between" }, [
            el("span", { class: "font-label text-label-md", style: "color:#92400e;", text: "Family Trust & Survey" }),
            el("span", { class: "vc-exec-kpi-icon" }, [icon("workspace_premium")]),
          ]),
          el("div", { class: "vc-row-between", style: "align-items:baseline;" }, [
            el("span", { class: "font-headline text-headline-lg text-on-surface tabular-nums", text: sw.family_satisfaction }),
            pill("VA 5-Star", "tertiary"),
          ]),
          el("div", { class: "vc-exec-meter" }, [
            el("div", {
              class: "vc-exec-meter-fill",
              style:
                "width:" +
                (binder.total_items ? Math.round((binder.located_count / binder.total_items) * 100) : 92) +
                "%; background:linear-gradient(90deg, #d97706, #f59e0b);",
            }),
          ]),
          el("span", { class: "font-mono text-mono-sm", style: "color:#b45309;", text: "Survey Binder: " + binder.located_count + " / " + binder.total_items + " Ready" }),
        ]),
      ])
    );

    // 3. Streamlined 3-Tab Executive Switcher
    main.appendChild(
      el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:10px;" }, [
        el("div", { class: "vc-seg-tabs", role: "tablist" }, [
          el("button", {
            type: "button",
            role: "tab",
            class: "vc-seg-tab",
            "aria-selected": String(state.execTab === "overview" || state.execTab === "analytics"),
            text: "Executive Overview",
            onClick: function () { state.execTab = "overview"; renderScreen(); },
          }),
          el("button", {
            type: "button",
            role: "tab",
            class: "vc-seg-tab",
            "aria-selected": String(state.execTab === "compliance"),
            text: "Governance, Billing & Survey (" + binder.located_count + "/" + binder.total_items + ")",
            onClick: function () { state.execTab = "compliance"; renderScreen(); },
          }),
          el("button", {
            type: "button",
            role: "tab",
            class: "vc-seg-tab",
            "aria-selected": String(state.execTab === "priorities"),
            text: "Executive Recommendations (" + (((getAuthSession() || {}).recommendations || []).length || 3) + ")",
            onClick: function () { state.execTab = "priorities"; renderScreen(); },
          }),
        ]),
      ])
    );

    if (state.execTab === "priorities") {
      renderHumanInTheLoopRecommendations(
        main,
        getAuthSession(),
        getActiveProfile(),
        "Statewide Executive Recommendations",
        "AI-generated occupancy, float staffing & compliance recommendations awaiting leadership decision."
      );
      return;
    }

    if (state.execTab === "overview" || state.execTab === "analytics") {
      // A. Prominent Colorful Graphical Dashboards (Side-by-side interactive SVG charts)
      const occChartWrap = el("div", { class: "vc-exec-chart-card" }, [
        el("div", { class: "vc-row-between" }, [
          el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
            el("h3", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "Facility Occupancy vs. 90% Federal Per-Diem Floor" }),
            el("span", { class: "font-body text-body-sm text-muted", text: "Click any facility bar to inspect single-home fiscal, staffing & waitlist details." }),
          ]),
          pill(homes.length + " Homes", "secondary"),
        ]),
        (function () {
          const box = el("div");
          mountSvg(box, buildExecutiveOccupancyBarSvg(homes));
          box.addEventListener("click", function (ev) {
            const grp = ev.target && ev.target.closest ? ev.target.closest(".vc-exec-bar-row") : null;
            if (grp) {
              const hid = grp.getAttribute("data-home-id");
              if (hid) {
                state.execDrilldownHomeId = hid;
                renderScreen();
              }
            }
          });
          return box;
        })(),
      ]);

      const careMixWrap = el("div", { class: "vc-exec-chart-card" }, [
        el("div", { class: "vc-row-between" }, [
          el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
            el("h3", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "Statewide Care-Level Capacity Mix" }),
            el("span", { class: "font-body text-body-sm text-muted", text: "Distribution across Skilled Nursing, Memory Care & Independent Living." }),
          ]),
          pill(sw.capacity + " Total Beds", "tertiary"),
        ]),
        (function () {
          const box = el("div");
          mountSvg(box, buildExecutiveCareMixDonutSvg(homes));
          return box;
        })(),
      ]);

      main.appendChild(el("section", { class: "vc-grid-2", "aria-label": "Graphical executive dashboards" }, [occChartWrap, careMixWrap]));

      // B. Compact Facility Comparison + Live Operational Feed (flows directly below graphical dashboards)
      const filteredHomes = homes.filter((h) => state.execHomeFilter === "all" || h.status === "watch");
      main.appendChild(
        el("section", { class: "vc-grid-12" }, [
          el("div", { class: "vc-stack-sm vc-span-8" }, [
            el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:8px;" }, [
              el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
                el("h2", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: sc.homes_plural + " Comparison" }),
                el("span", { class: "font-body text-body-sm text-muted", text: "Click any facility row to open a single-home fiscal, staffing & admissions drill-down." }),
              ]),
              el("div", { class: "vc-row" }, [
                el("button", { type: "button", class: "vc-chip" + (state.execHomeFilter === "all" ? " active" : ""), text: "All " + homes.length + " Homes", onClick: function () { state.execHomeFilter = "all"; renderScreen(); } }),
                el("button", { type: "button", class: "vc-chip" + (state.execHomeFilter === "watch" ? " active" : ""), text: "Attention Needed", onClick: function () { state.execHomeFilter = "watch"; renderScreen(); } }),
              ]),
            ]),
            el("div", { class: "vc-card vc-card-flush" }, [
              el("div", { class: "vc-table-wrap" }, [
                el("table", { class: "vc-table" }, [
                  el("thead", null, [
                    el("tr", null, [
                      el("th", { text: "Facility" }),
                      el("th", { text: "Occupancy" }),
                      el("th", { text: "90% VA Floor" }),
                      el("th", { text: "Staffing" }),
                      el("th", { text: "eMAR" }),
                      el("th", { text: "Survey Status" }),
                    ]),
                  ]),
                  el(
                    "tbody",
                    null,
                    filteredHomes.map(function (h) {
                      const occPct = ((h.occupied / h.capacity) * 100).toFixed(1);
                      const cushion = h.beds_above_90_floor != null ? h.beds_above_90_floor : (h.occupied - Math.ceil(h.capacity * 0.9));
                      const cushionTone = cushion >= 3 ? "success" : cushion >= 1 ? "warning" : "error";
                      const cushionLabel = (cushion >= 0 ? "+" : "") + cushion + (cushion <= 1 ? " Watch" : " beds");
                      const openDrilldown = function () {
                        state.execDrilldownHomeId = h.id;
                        renderScreen();
                      };
                      return el("tr", {
                        class: "clickable",
                        role: "button",
                        tabindex: "0",
                        "aria-label": "Inspect " + h.full_name + " single-facility metrics",
                        onClick: openDrilldown,
                        onKeydown: activateOnKey(openDrilldown),
                      }, [
                        el("td", null, [
                          el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
                            el("span", { class: "font-title text-title-md text-on-surface", text: h.full_name }),
                            el("span", {
                              class: "font-mono text-mono-sm text-muted",
                              text: (h.care_level_labels || h.care_levels || ["Skilled Nursing"]).join(" • ") + (h.accepts_spouses ? " • Spouses Welcome" : ""),
                            }),
                          ]),
                        ]),
                        el("td", { class: "font-mono text-mono-sm text-on-surface tabular-nums", text: h.occupied + " / " + h.capacity + " (" + occPct + "%)" }),
                        el("td", null, [pill(cushionLabel, cushionTone)]),
                        el("td", { class: "font-mono text-mono-sm tabular-nums " + (h.staffing_pct < 95 ? "text-warning" : "text-success"), text: h.staffing_pct + "%" }),
                        el("td", { class: "font-mono text-mono-sm text-on-surface tabular-nums", text: h.emar_pct + "%" }),
                        el("td", null, [pill(h.survey_status || "Survey Ready", h.survey_tone || "success")]),
                      ]);
                    })
                  ),
                ]),
              ]),
            ]),
          ]),
          el("aside", { class: "vc-card vc-span-4", "aria-label": "Statewide operational alerts" }, [
            el("div", { class: "vc-card-header" }, [
              el("h2", { class: "font-headline text-headline-md text-on-surface", style: "margin:0;", text: "Live Operational Feed" }),
            ]),
            el(
              "div",
              { class: "vc-stack-sm" },
              feed.slice(0, 4).map((item) =>
                el("div", { class: "vc-feed-card " + (item.tone || "secondary") }, [
                  el("span", { class: "font-label text-label-sm", text: item.home_tag }),
                  el("p", { class: "font-body text-body-md text-pretty", style: "margin:0;", text: item.message }),
                ])
              )
            ),
          ]),
        ])
      );
      return;
    }

    // Tab 3: Governance, Billing Protection, P.A. 100-0632 Compliance & Survey Readiness
    const paNotice = state.data.infectious_disease_notice || null;
    const paDoneAll = paNotice && paNotice.total_steps && paNotice.completed_count >= paNotice.total_steps;
    main.appendChild(
      el("section", { class: "vc-card" }, [
        el("div", { class: "vc-card-header" }, [
          el("div", { class: "vc-stack-xs" }, [
            el("h2", { class: "font-title text-title-lg text-on-surface", style: "margin:0;", text: "VA 70%+ Family Billing Protection & Role Access" }),
            el("p", { class: "font-body text-body-md text-muted", style: "margin:0;", text: rbac.banner_text }),
          ]),
          el("div", { class: "vc-row" }, [
            ...[
              { id: "DIRECTOR", label: "Director" },
              { id: "DON", label: "DON (Clinical)" },
              { id: "BUSINESS_OFFICE", label: "Business Office" },
            ].map((r) =>
              el("button", {
                type: "button",
                class: "vc-chip" + (state.execRole === r.id ? " active" : ""),
                text: r.label,
                onClick: async function () { state.execRole = r.id; await refreshState(r.id); },
              })
            ),
          ]),
        ]),
        el("div", { class: "vc-grid-2" }, [
          el("div", { class: "vc-card-low vc-stack-sm", style: "justify-content:space-between;" }, [
            el("div", { class: "vc-stack-xs" }, [
              el("div", { class: "vc-row-between" }, [
                el("span", { class: "font-label text-label-md text-primary", text: "LaSalle VA 70%+ Rating Alert — " + alert.resident_display_name }),
                pill(billPaused ? "Bill Paused ✓" : "Action Needed", billPaused ? "success" : "warning"),
              ]),
              el("p", {
                class: "font-body text-body-md text-on-surface text-pretty",
                style: "margin:0;",
                text: "Rating updated " + alert.prior_va_rating_pct + "% → " + alert.new_va_rating_pct + "%+ ($" + Number(alert.monthly_family_charge_usd).toLocaleString("en-US", { minimumFractionDigits: 2 }) + "/mo family charge).",
              }),
            ]),
            el("button", {
              type: "button",
              class: "vc-btn " + (billPaused ? "vc-btn-success" : rbac.can_pause_family_bill ? "vc-btn-primary" : "vc-btn-outline"),
              disabled: billPaused,
              text: billPaused
                ? "Carmen's Bill Paused · Spanish Notice Queued ✓"
                : rbac.can_pause_family_bill
                ? "Pause Family Bill & Queue Spanish Notice"
                : "Switch to Business Office to Pause Bill",
              onClick: async function () {
                if (!rbac.can_pause_family_bill) {
                  state.execRole = "BUSINESS_OFFICE";
                  showToast("Switched to Business Office role.");
                  await refreshState("BUSINESS_OFFICE");
                  return;
                }
                const resp = await apiPost("/api/valorcare/executive/pause-bill", { role: state.execRole });
                if (resp.ok && resp.data.state) {
                  state.data = resp.data.state;
                  showToast("Paused Carmen Delgado's family bill & queued Spanish notice.");
                  renderScreen();
                } else {
                  showToast((resp.data && resp.data.detail) || "Unable to pause family bill.");
                }
              },
            }),
          ]),
          el("div", { class: "vc-card-low vc-stack-xs" }, [
            el("span", { class: "font-label text-label-md text-primary", text: "Cross-Home Clinical Policy Alignment" }),
            el("p", { class: "font-body text-body-md text-on-surface text-pretty", style: "margin:0;" }, [
              el("strong", { text: "LaSalle (" + pol.lasalle_sop.document_id + "): " }),
              "Consults Know Me dignity card & logs 2 non-pharmacological steps + 24h family outreach before PRN meds.",
            ]),
            el("p", { class: "font-body text-body-md text-muted text-pretty", style: "margin:0;" }, [
              el("strong", { text: "Manteno (" + pol.manteno_sop.document_id + "): " }),
              "Uses verbal redirection & vitals check; family outreach logged at next care conference.",
            ]),
          ]),
        ]),
        paNotice
          ? el("div", { class: "vc-alert-banner " + (paDoneAll ? "success" : "warning"), style: "flex-direction:column; gap:10px; padding:14px 16px;" }, [
              el("div", { class: "vc-row-between", style: "width:100%; flex-wrap:wrap; gap:8px;" }, [
                el("div", { class: "vc-row", style: "gap:8px;" }, [
                  icon(paDoneAll ? "verified" : "campaign"),
                  el("span", { class: "font-title text-title-md", text: paNotice.headline }),
                ]),
                pill(
                  paNotice.sla_remaining_label || ((paNotice.completed_count || 0) + "/" + (paNotice.total_steps || 4) + " Steps Attested"),
                  paDoneAll ? "success" : "warning",
                  paDoneAll ? "check_circle" : "timer"
                ),
              ]),
              el(
                "div",
                { class: "vc-grid-2", style: "width:100%; gap:10px;" },
                (paNotice.required_actions || []).map(function (act) {
                  const done = Boolean(act.completed);
                  return el("div", { class: "vc-binder-row", style: "background:rgba(255,255,255,0.72);" }, [
                    el("div", { class: "vc-stack-xs", style: "gap:2px; flex:1;" }, [
                      el("span", { class: "font-body text-body-sm text-on-surface", style: "font-weight:600;", text: act.step + ". " + act.label }),
                      done
                        ? el("span", {
                            class: "font-mono text-mono-sm text-success",
                            text: "Attested by " + (act.attested_by || "Leadership") + (act.attested_at ? " • " + act.attested_at : ""),
                          })
                        : el("span", { class: "font-mono text-mono-sm text-muted", text: "Awaiting leadership sign-off" }),
                    ]),
                    done
                      ? pill("Completed ✓", "success", "check_circle")
                      : el("button", {
                          type: "button",
                          class: "vc-btn vc-btn-primary vc-btn-sm",
                          onClick: async function () {
                            const resp = await apiPost("/api/valorcare/compliance/pa-notice/step", { step: act.step });
                            if (resp.ok && resp.data.state) {
                              state.data = resp.data.state;
                              showToast("Confirmed 24-Hour Health Notice step " + act.step + ".");
                              renderScreen();
                            } else {
                              showToast((resp.data && resp.data.detail) || "Unable to attest step.");
                            }
                          },
                        }, [icon("task_alt"), el("span", { text: "Attest Step" })]),
                  ]);
                })
              ),
            ])
          : null,
      ])
    );

    const binderComplete = binder.located_count >= binder.total_items;
    main.appendChild(
      el("section", { class: "vc-card" }, [
        el("div", { class: "vc-card-header" }, [
          el("div", { class: "vc-stack-xs" }, [
            el("h2", { class: "font-title text-title-lg text-on-surface", style: "margin:0;", text: "Federal VA Survey Readiness — " + binder.resident_name }),
            el("p", { class: "font-body text-body-md text-muted", style: "margin:0;", text: binder.cfr_note }),
          ]),
          pill(
            binder.located_count + " / " + binder.total_items + (binderComplete ? " Survey Ready ✓" : " Located (" + (binder.total_items - binder.located_count) + " Pending)"),
            binderComplete ? "success" : "warning"
          ),
        ]),
        el(
          "div",
          { class: "vc-grid-2", style: "gap:8px;" },
          (binder.items || []).map(function (it) {
            const loc = it.status === "LOCATED";
            return el("div", { class: "vc-binder-row" }, [
              el("div", { class: "vc-stack-xs", style: "gap:1px; flex:1;" }, [
                el("span", { class: "font-title text-title-md text-on-surface", style: "font-size:13px;", text: it.title }),
                el("span", { class: "font-mono text-mono-sm text-muted", text: it.source }),
              ]),
              loc
                ? pill("Located", "success", "check_circle")
                : el("button", {
                    type: "button",
                    class: "vc-btn vc-btn-primary vc-btn-sm",
                    onClick: async function () {
                      const resp = await apiPost("/api/valorcare/compliance/binder/attest", { item_id: it.id });
                      if (resp.ok && resp.data.state) {
                        state.data = resp.data.state;
                        showToast("Verified & signed off " + it.title + ".");
                        renderScreen();
                      } else {
                        showToast((resp.data && resp.data.detail) || "Unable to attest binder item.");
                      }
                    },
                  }, [icon("verified"), el("span", { text: "Attest & Sign Off" })]),
            ]);
          })
        ),
      ])
    );
  }

  // =========================================================================
  // SCREEN 8: Unified Facility Schedule (Shifts, Therapy/Activities, Visits/Tours)
  // =========================================================================
  function renderScheduleScreen(main) {
    const prof = getActiveProfile();
    const isGuestOrFamily = prof.role_group === "public" || prof.role_group === "family";
    if (isGuestOrFamily && state.scheduleTab === "shifts") {
      state.scheduleTab = "visits";
    }
    const sched = state.data.facility_schedule || {};
    const summary = state.data.schedule_summary || {};
    const homes = state.data.homes || [];
    const shifts = sched.staff_shifts || [];
    const floats = sched.available_floats || [];
    const activities = sched.resident_schedule || [];
    const visits = sched.visits_and_tours || [];

    // 1. Calm Summary Bar (Guests/Families only see public Activities & Visits/Tours — zero staff shift metrics)
    if (!isGuestOrFamily) {
      main.appendChild(
        el("section", { class: "vc-grid-4", "aria-label": "Schedule overview metrics" }, [
          el("div", { class: "vc-card", style: "gap:6px;" }, [
            el("span", { class: "font-label text-label-md text-muted", text: "Staff Shift Coverage" }),
            el("div", { class: "vc-row-between" }, [
              el("span", {
                class: "font-headline text-headline-lg text-on-surface tabular-nums",
                text: (summary.filled_shifts || 0) + " / " + (summary.total_shifts || 0),
              }),
              pill(
                (summary.open_shifts || 0) > 0 ? summary.open_shifts + " Open" : "100% Covered",
                (summary.open_shifts || 0) > 0 ? "warning" : "success"
              ),
            ]),
          ]),
          el("div", { class: "vc-card", style: "gap:6px;" }, [
            el("span", { class: "font-label text-label-md text-muted", text: "Regional Float Pool" }),
            el("div", { class: "vc-row-between" }, [
              el("span", {
                class: "font-headline text-headline-lg text-on-surface tabular-nums",
                text: String(summary.available_floats_count || 0) + " Ready",
              }),
              pill("Straight Time", "secondary"),
            ]),
          ]),
          el("div", { class: "vc-card", style: "gap:6px;" }, [
            el("span", { class: "font-label text-label-md text-muted", text: "Therapy & Activities" }),
            el("div", { class: "vc-row-between" }, [
              el("span", {
                class: "font-headline text-headline-lg text-on-surface tabular-nums",
                text: String(summary.total_activities || 0) + " Today",
              }),
              pill((summary.completed_activities || 0) + " Done", "success"),
            ]),
          ]),
          el("div", { class: "vc-card", style: "gap:6px;" }, [
            el("span", { class: "font-label text-label-md text-muted", text: "Visits & Admission Tours" }),
            el("div", { class: "vc-row-between" }, [
              el("span", {
                class: "font-headline text-headline-lg text-on-surface tabular-nums",
                text: String(summary.total_visits || 0) + " Booked",
              }),
              pill((summary.checked_in_visits || 0) + " Checked In", "tertiary"),
            ]),
          ]),
        ])
      );
    }

    // 2. Clean Tab Navigation Bar + Date Pill
    const tabs = isGuestOrFamily
      ? [
          {
            id: "visits",
            icon: "diversity_3",
            label: "Family Visits & Admission Tours (" + visits.length + ")",
          },
          {
            id: "activities",
            icon: "self_improvement",
            label: "Daily Resident Activities (" + activities.length + ")",
          },
        ]
      : [
          {
            id: "shifts",
            icon: "badge",
            label:
              "Staff Shift Roster" +
              ((summary.open_shifts || 0) > 0 ? " (" + summary.open_shifts + " Open)" : ""),
          },
          {
            id: "activities",
            icon: "self_improvement",
            label: "Resident Therapy & Activities (" + activities.length + ")",
          },
          {
            id: "visits",
            icon: "diversity_3",
            label: "Family Visits & Admission Tours (" + visits.length + ")",
          },
        ];

    main.appendChild(
      el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:10px;" }, [
        el(
          "div",
          { class: "vc-tab-bar", role: "tablist", "aria-label": "Schedule views", style: "flex:1; min-width:300px;" },
          tabs.map(function (t) {
            return el(
              "button",
              {
                type: "button",
                role: "tab",
                class: "vc-tab-btn",
                "aria-selected": state.scheduleTab === t.id ? "true" : "false",
                onClick: function () {
                  state.scheduleTab = t.id;
                  state.scheduleAddFormOpen = false;
                  state.scheduleBackfillShiftId = null;
                  renderScreen();
                },
              },
              [icon(t.icon), el("span", { text: t.label })]
            );
          })
        ),
        pill(summary.schedule_date || "Wednesday, Jan 13, 2027", "neutral", "today"),
      ])
    );

    // Shared 5-Home Filter Row
    const homeChips = [
      el("button", {
        type: "button",
        class: "vc-chip" + (state.scheduleHomeFilter === "all" ? " active" : ""),
        text: "All 5 Homes",
        onClick: function () {
          state.scheduleHomeFilter = "all";
          renderScreen();
        },
      }),
    ].concat(
      homes.map(function (h) {
        return el("button", {
          type: "button",
          class: "vc-chip" + (state.scheduleHomeFilter === h.id ? " active" : ""),
          text: h.short_name.replace(" Home", ""),
          onClick: function () {
            state.scheduleHomeFilter = h.id;
            renderScreen();
          },
        });
      })
    );

    if (state.scheduleTab === "shifts") {
      renderScheduleShiftsTab(main, shifts, floats, homes, sched);
    } else if (state.scheduleTab === "activities") {
      renderScheduleActivitiesTab(main, activities, homes, homeChips);
    } else {
      renderScheduleVisitsTab(main, visits, homes, homeChips);
    }
  }

  function renderScheduleShiftsTab(main, shifts, floats, homes, sched) {
    const weekDays = (sched && sched.week_days) || [
      { key: "mon", short: "Mon", day_num: "11", label: "Mon, Jan 11", is_today: false },
      { key: "tue", short: "Tue", day_num: "12", label: "Tue, Jan 12", is_today: false },
      { key: "wed", short: "Wed", day_num: "13", label: "Wed, Jan 13", is_today: true },
      { key: "thu", short: "Thu", day_num: "14", label: "Thu, Jan 14", is_today: false },
      { key: "fri", short: "Fri", day_num: "15", label: "Fri, Jan 15", is_today: false },
      { key: "sat", short: "Sat", day_num: "16", label: "Sat, Jan 16", is_today: false },
      { key: "sun", short: "Sun", day_num: "17", label: "Sun, Jan 17", is_today: false },
    ];
    const periods = [
      { key: "Day", label: "Day Shift", hours: "07:00–15:00" },
      { key: "Evening", label: "Evening Shift", hours: "15:00–23:00" },
      { key: "Night", label: "Night Shift", hours: "23:00–07:00" },
    ];

    const selectedHomeId = state.scheduleSelectedHomeId || "quincy";
    const selectedHome = getHomeById(selectedHomeId) || homes[0];
    const homeShifts = shifts.filter(function (s) { return s.home_id === selectedHomeId; });

    async function handleMoveShift(shiftId, targetDayKey, targetPeriod) {
      const moving = shifts.find(function (s) { return s.id === shiftId; });
      if (!moving) return;
      if ((moving.day_key || "wed") === targetDayKey && moving.shift_period === targetPeriod) return;
      const resp = await apiPost("/api/valorcare/schedule/shifts/move", {
        shift_id: shiftId,
        day_key: targetDayKey,
        shift_period: targetPeriod,
      });
      if (resp.ok && resp.data.state) {
        state.data = resp.data.state;
        state.scheduleSelectedShiftId = null;
        updateRailAndTopbar();
        renderScreen();
        if (resp.data.warning) {
          showToast(resp.data.warning);
        } else {
          const dayObj = weekDays.find(function (d) { return d.key === targetDayKey; });
          showToast("Moved " + moving.staff_name + " → " + (dayObj ? dayObj.label : targetDayKey) + " • " + targetPeriod + " Shift.");
        }
      } else {
        showToast((resp.data && resp.data.detail) || "Shift move blocked by scheduling safety guard.");
      }
    }

    async function handleDropFloatOnOpen(floatId, shiftId) {
      const fl = floats.find(function (f) { return f.id === floatId; });
      if (!fl) return;
      const resp = await apiPost("/api/valorcare/schedule/shifts/assign", {
        shift_id: shiftId,
        float_id: fl.id,
        staff_name: fl.name,
      });
      if (resp.ok && resp.data.state) {
        state.data = resp.data.state;
        state.scheduleBackfillShiftId = null;
        updateRailAndTopbar();
        renderScreen();
        showToast(fl.name + " assigned to open shift.");
      }
    }

    function buildNurseCard(sh, compact) {
      const isOpen = sh.status === "open_calloff" || sh.status === "open_float";
      const isCallOff = sh.status === "open_calloff";
      const isSelected = state.scheduleSelectedShiftId === sh.id || state.scheduleBackfillShiftId === sh.id;
      const roleCls = "role-" + String(sh.role || "rn").toLowerCase();
      const roleChipCls = String(sh.role || "rn").toLowerCase();
      const cardCls =
        "vc-nurse-card " +
        roleCls +
        (isCallOff ? " open-calloff" : isOpen ? " open-slot" : "") +
        (isSelected ? " selected-card" : "");

      const toggleNurseCard = function () {
        state.scheduleAddFormOpen = false;
        if (isOpen) {
          state.scheduleBackfillShiftId = state.scheduleBackfillShiftId === sh.id ? null : sh.id;
          state.scheduleSelectedShiftId = null;
        } else {
          state.scheduleSelectedShiftId = state.scheduleSelectedShiftId === sh.id ? null : sh.id;
          state.scheduleBackfillShiftId = null;
        }
        renderScreen();
      };

      const card = el(
        "div",
        {
          class: cardCls,
          role: "button",
          tabindex: "0",
          draggable: !isOpen ? "true" : "false",
          title: isOpen
            ? "Click to assign a float clinician to this open shift"
            : "Drag onto any day/shift to move, or click to edit",
          onClick: toggleNurseCard,
          onKeydown: activateOnKey(toggleNurseCard),
        },
        [
          el("div", { class: "vc-nurse-card-top" }, [
            el("strong", {
              class: "font-title " + (isOpen ? "text-error" : "text-on-surface"),
              style: "font-size:12.5px; line-height:1.25;",
              text: isOpen ? (isCallOff ? "Call-Off (" + sh.role + ")" : "Open " + sh.role + " Slot") : sh.staff_name,
            }),
            el("span", { class: "vc-role-chip " + roleChipCls, text: sh.role }),
          ]),
          el("span", {
            class: "font-body text-muted",
            style: "font-size:11.5px; line-height:1.25;",
            text: sh.wing.replace(" (Skilled)", "").replace(" (Private)", "").replace(" (Precaution)", ""),
          }),
          !compact
            ? el("span", { class: "font-body text-body-sm text-on-surface", style: "margin-top:2px;", text: sh.assignment })
            : null,
          isOpen
            ? el("span", {
                class: "font-label text-primary",
                style: "font-size:11px; margin-top:2px;",
                text: "+ Click to Fill Shift",
              })
            : (!compact
                ? el("div", { class: "vc-row-between", style: "margin-top:4px;" }, [
                    pill(sh.status === "on_duty" ? "On Duty" : sh.status === "covered_float" ? "Float Covered" : "Scheduled", sh.status === "on_duty" || sh.status === "covered_float" ? "success" : "secondary"),
                    el("span", { class: "font-mono text-mono-sm text-muted", text: "Drag or Click to Move" }),
                  ])
                : null),
        ]
      );

      if (!isOpen) {
        card.addEventListener("dragstart", function (ev) {
          ev.dataTransfer.setData("text/plain", "shift:" + sh.id);
          ev.dataTransfer.effectAllowed = "move";
        });
      } else {
        card.addEventListener("dragover", function (ev) {
          ev.preventDefault();
        });
        card.addEventListener("drop", function (ev) {
          ev.preventDefault();
          const payload = ev.dataTransfer.getData("text/plain") || "";
          if (payload.startsWith("float:")) {
            ev.stopPropagation();
            handleDropFloatOnOpen(payload.slice(6), sh.id);
          }
        });
      }
      return card;
    }

    function wireDropZone(node, targetDayKey, targetPeriod) {
      node.addEventListener("dragover", function (ev) {
        ev.preventDefault();
        node.classList.add("drag-over");
      });
      node.addEventListener("dragleave", function () {
        node.classList.remove("drag-over");
      });
      node.addEventListener("drop", function (ev) {
        ev.preventDefault();
        node.classList.remove("drag-over");
        const payload = ev.dataTransfer.getData("text/plain") || "";
        if (payload.startsWith("shift:")) {
          handleMoveShift(payload.slice(6), targetDayKey, targetPeriod);
        } else if (payload.startsWith("float:")) {
          const openTarget = homeShifts.find(function (s) {
            return (s.day_key || "wed") === targetDayKey &&
              s.shift_period === targetPeriod &&
              (s.status === "open_calloff" || s.status === "open_float");
          });
          if (openTarget) {
            handleDropFloatOnOpen(payload.slice(6), openTarget.id);
          } else {
            const fl = floats.find(function (f) { return f.id === payload.slice(6); });
            if (fl) {
              apiPost("/api/valorcare/schedule/shifts/add", {
                home_id: selectedHomeId,
                day_key: targetDayKey,
                shift_period: targetPeriod,
                role: fl.role,
                staff_name: fl.name,
                wing: selectedHome ? selectedHome.default_wing : "Main Wing",
                assignment: "Float Coverage Assigned",
              }).then(function (resp) {
                if (resp.ok && resp.data.state) {
                  state.data = resp.data.state;
                  updateRailAndTopbar();
                  renderScreen();
                  showToast("Scheduled " + fl.name + " on " + targetPeriod + " Shift.");
                }
              });
            }
          }
        }
      });
    }

    // 1. Calm Calendar Toolbar: One Home at a Time + Week/Day Toggle + Add Shift
    const homePickerChips = homes.map(function (h) {
      const openCnt = shifts.filter(function (s) {
        return s.home_id === h.id && (s.status === "open_calloff" || s.status === "open_float");
      }).length;
      const lbl = h.short_name.replace(" Home", "") + (openCnt > 0 ? " (" + openCnt + " Open)" : "");
      return el("button", {
        type: "button",
        class: "vc-chip" + (selectedHomeId === h.id ? " active" : ""),
        text: lbl,
        onClick: function () {
          state.scheduleSelectedHomeId = h.id;
          state.scheduleSelectedShiftId = null;
          state.scheduleBackfillShiftId = null;
          renderScreen();
        },
      });
    });

    main.appendChild(
      el("section", { class: "vc-card" }, [
        el("div", { class: "vc-sched-toolbar" }, [
          el("div", { class: "vc-row", style: "gap:6px;" }, homePickerChips),
          el("div", { class: "vc-row", style: "gap:8px;" }, [
            el("div", { class: "vc-seg-tabs", role: "group", "aria-label": "Calendar view mode" }, [
              el("button", {
                type: "button",
                class: "vc-seg-tab",
                "aria-selected": String(state.scheduleCalendarView === "week"),
                text: "Week View",
                onClick: function () { state.scheduleCalendarView = "week"; renderScreen(); },
              }),
              el("button", {
                type: "button",
                class: "vc-seg-tab",
                "aria-selected": String(state.scheduleCalendarView === "day"),
                text: "Day View",
                onClick: function () { state.scheduleCalendarView = "day"; renderScreen(); },
              }),
            ]),
            el(
              "button",
              {
                type: "button",
                class: "vc-btn vc-btn-primary vc-btn-sm",
                onClick: function () {
                  state.scheduleAddFormOpen = !state.scheduleAddFormOpen;
                  state.scheduleBackfillShiftId = null;
                  state.scheduleSelectedShiftId = null;
                  renderScreen();
                },
              },
              [icon(state.scheduleAddFormOpen ? "close" : "add"), el("span", { text: state.scheduleAddFormOpen ? "Close" : "Add Shift" })]
            ),
          ]),
        ]),
        el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:8px;" }, [
          el("span", {
            class: "font-body text-body-sm text-muted",
            text: (selectedHome ? selectedHome.full_name : "Quincy Veterans' Home") + " • " + (sched.week_label || "Week of Jan 11 – Jan 17, 2027") + " — Drag any nurse card to another day or shift, or click a card to move or fill.",
          }),
          el("div", { class: "vc-row", style: "gap:6px;" }, [
            el("span", { class: "vc-role-chip rn", text: "RN" }),
            el("span", { class: "vc-role-chip lpn", text: "LPN" }),
            el("span", { class: "vc-role-chip cna", text: "CNA" }),
          ]),
        ]),
      ])
    );

    // 2. Inline Add Shift Card (when open)
    if (state.scheduleAddFormOpen) {
      const daySel = el(
        "select",
        { id: "vc-add-shift-day", name: "shift_day", class: "vc-select", "aria-label": "Calendar day" },
        weekDays.map(function (d) {
          return el("option", { value: d.key, selected: d.key === state.scheduleSelectedDay, text: d.label });
        })
      );
      const periodSel = el("select", { id: "vc-add-shift-period", name: "shift_period", class: "vc-select", "aria-label": "Shift period" }, [
        el("option", { value: "Day", text: "Day (07:00–15:00)" }),
        el("option", { value: "Evening", text: "Evening (15:00–23:00)" }),
        el("option", { value: "Night", text: "Night (23:00–07:00)" }),
      ]);
      const roleSel = el("select", { id: "vc-add-shift-role", name: "shift_role", class: "vc-select", "aria-label": "Clinical role" }, [
        el("option", { value: "RN", text: "RN — Registered Nurse" }),
        el("option", { value: "LPN", text: "LPN — Licensed Practical Nurse" }),
        el("option", { value: "CNA", text: "CNA — Certified Nursing Assistant" }),
      ]);
      const wingInp = el("input", { id: "vc-add-shift-wing", name: "shift_wing", type: "text", class: "vc-input", value: selectedHome ? selectedHome.default_wing : "", placeholder: "Wing (e.g., Oak Ridge Wing)" });
      const staffInp = el("input", { id: "vc-add-shift-staff", name: "shift_staff", type: "text", class: "vc-input", placeholder: "Nurse / CNA name (blank = Open Slot)" });
      const assignInp = el("input", { id: "vc-add-shift-assign", name: "shift_assignment", type: "text", class: "vc-input", placeholder: "Assignment (e.g., Skilled Floor Coverage)" });

      main.appendChild(
        el("section", { class: "vc-card" }, [
          el("h3", { class: "font-title text-title-md text-on-surface", style: "margin:0;", text: "Add Shift Card — " + (selectedHome ? selectedHome.short_name : "") }),
          el("div", { class: "vc-sched-form-grid" }, [
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "DAY" }), daySel]),
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "SHIFT" }), periodSel]),
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "ROLE" }), roleSel]),
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "WING" }), wingInp]),
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "CLINICIAN (OPTIONAL)" }), staffInp]),
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "ASSIGNMENT" }), assignInp]),
          ]),
          el("div", { class: "vc-row", style: "justify-content:flex-end;" }, [
            el("button", { type: "button", class: "vc-btn vc-btn-outline vc-btn-sm", text: "Cancel", onClick: function () { state.scheduleAddFormOpen = false; renderScreen(); } }),
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-primary vc-btn-sm",
              text: "Add to Calendar",
              onClick: async function () {
                const resp = await apiPost("/api/valorcare/schedule/shifts/add", {
                  home_id: selectedHomeId,
                  day_key: daySel.value,
                  shift_period: periodSel.value,
                  role: roleSel.value,
                  wing: wingInp.value.trim(),
                  staff_name: staffInp.value.trim(),
                  assignment: assignInp.value.trim(),
                });
                if (resp.ok && resp.data.state) {
                  state.data = resp.data.state;
                  state.scheduleAddFormOpen = false;
                  updateRailAndTopbar();
                  renderScreen();
                  showToast("Shift card added to calendar.");
                }
              },
            }),
          ]),
        ])
      );
    }

    // 3. Click-to-Move / Edit Inspector when a filled Nurse Card is clicked
    if (state.scheduleSelectedShiftId) {
      const picked = shifts.find(function (s) { return s.id === state.scheduleSelectedShiftId; });
      if (picked) {
        const mvDay = el(
          "select",
          { id: "vc-move-day", name: "move_day", class: "vc-select", "aria-label": "Move to day" },
          weekDays.map(function (d) {
            return el("option", { value: d.key, selected: d.key === (picked.day_key || "wed"), text: d.label });
          })
        );
        const mvPeriod = el(
          "select",
          { id: "vc-move-period", name: "move_period", class: "vc-select", "aria-label": "Move to shift" },
          periods.map(function (p) {
            return el("option", { value: p.key, selected: p.key === picked.shift_period, text: p.label + " (" + p.hours + ")" });
          })
        );
        const mvHome = el(
          "select",
          { id: "vc-move-home", name: "move_home", class: "vc-select", "aria-label": "Move to facility" },
          homes.map(function (h) {
            return el("option", { value: h.id, selected: h.id === picked.home_id, text: h.short_name });
          })
        );
        const mvStaff = el("input", { id: "vc-move-staff", name: "move_staff", type: "text", class: "vc-input", value: picked.staff_name });

        main.appendChild(
          el("section", { class: "vc-move-inspector", "aria-label": "Move or edit nurse shift" }, [
            el("div", { class: "vc-row-between" }, [
              el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
                el("span", { class: "font-label text-label-sm text-primary", text: "MOVE OR REASSIGN NURSE CARD" }),
                el("strong", { class: "font-title text-title-md text-on-surface", text: picked.staff_name + " (" + picked.role + ") • " + picked.wing }),
              ]),
              el("button", { type: "button", class: "vc-btn vc-btn-outline vc-btn-sm", text: "Close", onClick: function () { state.scheduleSelectedShiftId = null; renderScreen(); } }),
            ]),
            el("div", { class: "vc-sched-form-grid" }, [
              el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "MOVE TO DAY" }), mvDay]),
              el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "MOVE TO SHIFT" }), mvPeriod]),
              el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "FACILITY" }), mvHome]),
              el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "CLINICIAN NAME" }), mvStaff]),
            ]),
            el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:8px;" }, [
              el("button", {
                type: "button",
                class: "vc-btn vc-btn-outline vc-btn-sm",
                text: "Log Call-Off (Mark Open)",
                onClick: async function () {
                  const resp = await apiPost("/api/valorcare/schedule/shifts/status", {
                    shift_id: picked.id,
                    status: "open_calloff",
                    note: "Call-off logged — float backfill requested",
                  });
                  if (resp.ok && resp.data.state) {
                    state.data = resp.data.state;
                    state.scheduleSelectedShiftId = null;
                    updateRailAndTopbar();
                    renderScreen();
                    showToast("Shift marked Open — Call-Off.");
                  }
                },
              }),
              el("button", {
                type: "button",
                class: "vc-btn vc-btn-primary vc-btn-sm",
                text: "Save Move / Reassignment",
                onClick: async function () {
                  const resp = await apiPost("/api/valorcare/schedule/shifts/move", {
                    shift_id: picked.id,
                    day_key: mvDay.value,
                    shift_period: mvPeriod.value,
                    home_id: mvHome.value,
                    staff_name: mvStaff.value.trim(),
                  });
                  if (resp.ok && resp.data.state) {
                    state.data = resp.data.state;
                    state.scheduleSelectedHomeId = mvHome.value;
                    state.scheduleSelectedShiftId = null;
                    updateRailAndTopbar();
                    renderScreen();
                    showToast("Updated shift on calendar.");
                  }
                },
              }),
            ]),
          ])
        );
      }
    }

    // 4. Open Shift Float Backfill Drawer when an Open Slot card is clicked
    if (state.scheduleBackfillShiftId) {
      const targetShift = shifts.find(function (s) { return s.id === state.scheduleBackfillShiftId; });
      if (targetShift) {
        const readyFloats = floats
          .filter(function (f) { return !f.assigned_shift_id; })
          .sort(function (a, b) {
            return (a.role === targetShift.role ? 0 : 1) - (b.role === targetShift.role ? 0 : 1);
          });
        const customNameInp = el("input", {
          id: "vc-backfill-custom-name",
          name: "custom_relief_clinician",
          type: "text",
          class: "vc-input",
          placeholder: "Or enter relief clinician name (e.g., S. Rivera, CNA)",
          style: "flex:1; min-width:220px;",
        });

        main.appendChild(
          el("section", { class: "vc-backfill-panel", "aria-label": "Assign float coverage" }, [
            el("div", { class: "vc-row-between" }, [
              el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
                el("span", { class: "font-label text-label-sm text-primary", text: "FILL OPEN SHIFT SLOT" }),
                el("h3", {
                  class: "font-title text-title-md text-on-surface",
                  style: "margin:0;",
                  text: (targetShift.date_label || "Wed, Jan 13") + " • " + targetShift.shift_period + " Shift • " + targetShift.wing + " (" + targetShift.role + ")",
                }),
              ]),
              el("button", { type: "button", class: "vc-btn vc-btn-outline vc-btn-sm", text: "Close", onClick: function () { state.scheduleBackfillShiftId = null; renderScreen(); } }),
            ]),
            readyFloats.length > 0
              ? el(
                  "div",
                  { class: "vc-float-grid" },
                  readyFloats.map(function (fl) {
                    const roleMatch = fl.role === targetShift.role;
                    return el("div", { class: "vc-float-card" }, [
                      el("div", { class: "vc-stack-xs", style: "gap:3px;" }, [
                        el("div", { class: "vc-row-between" }, [
                          el("strong", { class: "font-title text-title-md text-on-surface", text: fl.name }),
                          pill(fl.role + (roleMatch ? " • Best Match" : ""), roleMatch ? "success" : "neutral"),
                        ]),
                        el("span", { class: "font-body text-body-sm text-muted", text: fl.home_base }),
                        el("span", { class: "font-body text-body-sm text-primary", text: fl.availability }),
                      ]),
                      el(
                        "button",
                        {
                          type: "button",
                          class: "vc-btn " + (roleMatch ? "vc-btn-primary" : "vc-btn-outline") + " vc-btn-sm",
                          onClick: function () { handleDropFloatOnOpen(fl.id, targetShift.id); },
                        },
                        [icon("how_to_reg"), el("span", { text: "Assign " + fl.name })]
                      ),
                    ]);
                  })
                )
              : el("p", { class: "font-body text-body-md text-muted", style: "margin:0;", text: "All pre-staged regional floats are currently assigned. Enter a relief clinician below." }),
            el("div", { class: "vc-row" }, [
              customNameInp,
              el("button", {
                type: "button",
                class: "vc-btn vc-btn-primary vc-btn-sm",
                text: "Confirm Custom Assignment",
                onClick: async function () {
                  const nm = customNameInp.value.trim();
                  if (!nm) { showToast("Enter a clinician name to confirm."); return; }
                  const resp = await apiPost("/api/valorcare/schedule/shifts/assign", { shift_id: targetShift.id, staff_name: nm });
                  if (resp.ok && resp.data.state) {
                    state.data = resp.data.state;
                    state.scheduleBackfillShiftId = null;
                    updateRailAndTopbar();
                    renderScreen();
                    showToast(nm + " assigned to open shift.");
                  }
                },
              }),
            ]),
          ])
        );
      }
    }

    // 5. CALENDAR VIEW — WEEK GRID OR DAY BOARD WITH DRAGGABLE NURSE CARDS
    if (state.scheduleCalendarView === "week") {
      const gridCells = [el("div", { class: "vc-cal-corner", text: "Shift" })];

      weekDays.forEach(function (d) {
        const dayOpen = homeShifts.filter(function (s) {
          return (s.day_key || "wed") === d.key && (s.status === "open_calloff" || s.status === "open_float");
        }).length;
        gridCells.push(
          el(
            "button",
            {
              type: "button",
              class: "vc-cal-day-head" + (d.is_today ? " today" : ""),
              title: "Click to switch to Day View for " + d.label,
              onClick: function () {
                state.scheduleSelectedDay = d.key;
                state.scheduleCalendarView = "day";
                renderScreen();
              },
            },
            [
              el("div", { class: "vc-row-between", style: "width:100%;" }, [
                el("span", { class: "font-label text-label-sm " + (d.is_today ? "text-primary" : "text-muted"), text: d.short.toUpperCase() }),
                d.is_today ? pill("Today", "primary") : (dayOpen > 0 ? pill(dayOpen + " Open", "warning") : null),
              ]),
              el("strong", { class: "font-title text-title-md text-on-surface tabular-nums", text: "Jan " + d.day_num }),
            ]
          )
        );
      });

      periods.forEach(function (per) {
        gridCells.push(
          el("div", { class: "vc-cal-row-head" }, [
            el("strong", { class: "font-title text-title-sm text-on-surface", text: per.label }),
            el("span", { class: "font-mono text-mono-sm text-muted tabular-nums", text: per.hours }),
          ])
        );
        weekDays.forEach(function (d) {
          const cellShifts = homeShifts.filter(function (s) {
            return (s.day_key || "wed") === d.key && s.shift_period === per.key;
          });
          const cell = el(
            "div",
            { class: "vc-cal-cell" + (d.is_today ? " today-col" : "") },
            cellShifts.length > 0
              ? cellShifts.map(function (sh) { return buildNurseCard(sh, true); })
              : [el("span", { class: "font-body text-muted", style: "font-size:11px; opacity:0.55; margin:auto;", text: "Drop card here" })]
          );
          wireDropZone(cell, d.key, per.key);
          gridCells.push(cell);
        });
      });

      main.appendChild(
        el("section", { class: "vc-cal-wrap", "aria-label": "Weekly nurse shift calendar" }, [
          el("div", { class: "vc-cal-week" }, gridCells),
        ])
      );
    } else {
      // DAY VIEW — Clean 7-Day Selector Bar + 3 Spacious Shift Columns (Day / Evening / Night)
      const activeDayObj = weekDays.find(function (d) { return d.key === state.scheduleSelectedDay; }) || weekDays[2];
      main.appendChild(
        el("div", { class: "vc-row-between", style: "flex-wrap:wrap; gap:8px;" }, [
          el(
            "div",
            { class: "vc-row", style: "gap:6px;" },
            weekDays.map(function (d) {
              return el("button", {
                type: "button",
                class: "vc-chip" + (d.key === activeDayObj.key ? " active" : ""),
                text: d.short + " " + d.day_num + (d.is_today ? " • Today" : ""),
                onClick: function () { state.scheduleSelectedDay = d.key; renderScreen(); },
              });
            })
          ),
          el("span", { class: "font-title text-title-md text-on-surface", text: activeDayObj.label + " • " + (selectedHome ? selectedHome.short_name : "") }),
        ])
      );

      main.appendChild(
        el(
          "section",
          { class: "vc-day-board", "aria-label": "Daily nurse shift board" },
          periods.map(function (per) {
            const colShifts = homeShifts.filter(function (s) {
              return (s.day_key || "wed") === activeDayObj.key && s.shift_period === per.key;
            });
            const col = el("div", { class: "vc-day-col" }, [
              el("div", { class: "vc-row-between" }, [
                el("div", { class: "vc-stack-xs", style: "gap:1px;" }, [
                  el("strong", { class: "font-title text-title-md text-on-surface", text: per.label }),
                  el("span", { class: "font-mono text-mono-sm text-muted tabular-nums", text: per.hours }),
                ]),
                pill(colShifts.length + (colShifts.length === 1 ? " Staff" : " Staff"), "neutral"),
              ]),
              ...(colShifts.length > 0
                ? colShifts.map(function (sh) { return buildNurseCard(sh, false); })
                : [el("p", { class: "font-body text-body-sm text-muted", style: "margin:auto; text-align:center;", text: "Drag a nurse card here to assign to " + per.label })]),
            ]);
            wireDropZone(col, activeDayObj.key, per.key);
            return col;
          })
        )
      );
    }

    // 6. Compact Draggable Regional Float Pool Bar (Drag any float straight onto the calendar!)
    const availFloats = floats.filter(function (f) { return !f.assigned_shift_id; });
    main.appendChild(
      el("section", { class: "vc-card" }, [
        el("div", { class: "vc-row-between" }, [
          el("div", { class: "vc-stack-xs", style: "gap:2px;" }, [
            el("h3", { class: "font-title text-title-md text-on-surface", style: "margin:0;", text: "Available Regional Float Pool — Drag onto Calendar to Assign" }),
            el("p", { class: "font-body text-body-sm text-muted", style: "margin:0;", text: "Drag any float nurse or CNA card directly onto an open shift slot or calendar cell." }),
          ]),
          pill(availFloats.length + " Ready", "secondary"),
        ]),
        el(
          "div",
          { class: "vc-float-grid" },
          floats.map(function (fl) {
            const assigned = Boolean(fl.assigned_shift_id);
            const flCard = el(
              "div",
              {
                class: "vc-float-card" + (assigned ? " assigned" : ""),
                draggable: !assigned ? "true" : "false",
                style: !assigned ? "cursor:grab;" : "",
              },
              [
                el("div", { class: "vc-row-between" }, [
                  el("strong", { class: "font-title text-title-md text-on-surface", text: fl.name }),
                  pill(assigned ? "Assigned" : fl.role, assigned ? "success" : "secondary"),
                ]),
                el("span", { class: "font-body text-body-sm text-muted", text: fl.home_base }),
                el("span", { class: "font-body text-body-sm text-primary", text: assigned ? "Deployed to shift" : fl.availability }),
              ]
            );
            if (!assigned) {
              flCard.addEventListener("dragstart", function (ev) {
                ev.dataTransfer.setData("text/plain", "float:" + fl.id);
                ev.dataTransfer.effectAllowed = "copyMove";
              });
            }
            return flCard;
          })
        ),
      ])
    );
  }

  function renderScheduleActivitiesTab(main, activities, homes, homeChips) {
    const filtered = activities.filter(function (a) {
      if (state.scheduleHomeFilter !== "all" && a.home_id !== state.scheduleHomeFilter) return false;
      if (state.scheduleActivityCat !== "all" && a.category !== state.scheduleActivityCat) return false;
      return true;
    });

    const catDefs = [
      { id: "all", label: "All Categories" },
      { id: "therapy", label: "Therapy & Rehab" },
      { id: "va_appointment", label: "VA Appointments" },
      { id: "activity", label: "Activities" },
      { id: "dining", label: "Dining & Nutrition" },
    ];

    const statusMeta = {
      scheduled: { label: "Scheduled", tone: "secondary", icon: "schedule" },
      in_progress: { label: "In Progress", tone: "tertiary", icon: "play_circle" },
      completed: { label: "Completed", tone: "success", icon: "check_circle" },
      rescheduled: { label: "Rescheduled", tone: "warning", icon: "update" },
    };

    main.appendChild(
      el("section", { class: "vc-card" }, [
        el("div", { class: "vc-sched-toolbar" }, [
          el("div", { class: "vc-row", style: "gap:6px;" }, homeChips),
          el(
            "button",
            {
              type: "button",
              class: "vc-btn vc-btn-primary vc-btn-sm",
              onClick: function () {
                state.scheduleAddFormOpen = !state.scheduleAddFormOpen;
                renderScreen();
              },
            },
            [icon(state.scheduleAddFormOpen ? "close" : "add"), el("span", { text: state.scheduleAddFormOpen ? "Close" : "Schedule Session" })]
          ),
        ]),
        el(
          "div",
          { class: "vc-row", style: "gap:6px;" },
          catDefs.map(function (c) {
            return el("button", {
              type: "button",
              class: "vc-chip" + (state.scheduleActivityCat === c.id ? " active" : ""),
              text: c.label,
              onClick: function () {
                state.scheduleActivityCat = c.id;
                renderScreen();
              },
            });
          })
        ),
      ])
    );

    if (state.scheduleAddFormOpen) {
      const homeSel = el(
        "select",
        { class: "vc-select", "aria-label": "Facility home" },
        homes.map(function (h) {
          return el("option", { value: h.id, selected: state.scheduleHomeFilter === h.id, text: h.short_name });
        })
      );
      const catSel = el("select", { class: "vc-select", "aria-label": "Session category" }, [
        el("option", { value: "therapy", text: "Therapy & Rehab (PT/OT/RT)" }),
        el("option", { value: "va_appointment", text: "VA Appointment / Shuttle" }),
        el("option", { value: "activity", text: "Community & Recreation Activity" }),
        el("option", { value: "dining", text: "Dining & Nutrition" }),
      ]);
      const timeInp = el("input", { type: "text", class: "vc-input font-mono", value: "14:00", placeholder: "Start (HH:MM)" });
      const titleInp = el("input", { type: "text", class: "vc-input", placeholder: "Title (e.g., Balance PT Session)" });
      const resInp = el("input", { type: "text", class: "vc-input", placeholder: "Resident or Wing (e.g., Miller, Arthur)" });
      const locInp = el("input", { type: "text", class: "vc-input", placeholder: "Location (e.g., Rehab Gym)" });
      const noteInp = el("input", { type: "text", class: "vc-input", placeholder: "Clinical safety / mobility note" });

      main.appendChild(
        el("section", { class: "vc-card" }, [
          el("h3", { class: "font-title text-title-md text-on-surface", style: "margin:0;", text: "Schedule Resident Therapy, Appointment, or Activity" }),
          el("div", { class: "vc-sched-form-grid" }, [
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "HOME" }), homeSel]),
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "CATEGORY" }), catSel]),
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "TIME (CST)" }), timeInp]),
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "SESSION TITLE" }), titleInp]),
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "RESIDENT OR GROUP" }), resInp]),
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "LOCATION" }), locInp]),
          ]),
          el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "CLINICAL / SAFETY NOTE" }), noteInp]),
          el("div", { class: "vc-row", style: "justify-content:flex-end;" }, [
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-outline vc-btn-sm",
              text: "Cancel",
              onClick: function () {
                state.scheduleAddFormOpen = false;
                renderScreen();
              },
            }),
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-primary vc-btn-sm",
              text: "Add to Daily Schedule",
              onClick: async function () {
                if (!titleInp.value.trim()) {
                  showToast("Please enter a session title.");
                  return;
                }
                const resp = await apiPost("/api/valorcare/schedule/activities/add", {
                  home_id: homeSel.value,
                  category: catSel.value,
                  time: timeInp.value.trim() || "14:00",
                  end_time: "",
                  title: titleInp.value.trim(),
                  resident_name: resInp.value.trim(),
                  location: locInp.value.trim(),
                  clinical_note: noteInp.value.trim(),
                });
                if (resp.ok && resp.data.state) {
                  state.data = resp.data.state;
                  state.scheduleAddFormOpen = false;
                  updateRailAndTopbar();
                  renderScreen();
                  showToast("Session added to daily schedule.");
                }
              },
            }),
          ]),
        ])
      );
    }

    main.appendChild(
      el(
        "section",
        { class: "vc-sched-timeline", "aria-label": "Daily resident schedule" },
        filtered.length === 0
          ? [
              el("div", { class: "vc-card" }, [
                el("p", { class: "font-body text-body-md text-muted", style: "margin:0;", text: "No resident sessions match the selected filters." }),
              ]),
            ]
          : filtered.map(function (act) {
              const st = statusMeta[act.status] || statusMeta.scheduled;
              return el("article", { class: "vc-sched-card " + act.category + (act.status === "completed" ? " completed" : "") }, [
                el("div", { class: "vc-sched-time-col" }, [
                  el("span", {
                    class: "font-mono text-title-md text-on-surface tabular-nums",
                    text: act.end_time ? act.time + "–" + act.end_time : act.time + " CST",
                  }),
                  pill(act.home_short_name.replace(" Home", ""), "neutral"),
                ]),
                el("div", { class: "vc-sched-main-col" }, [
                  el("div", { class: "vc-row", style: "gap:8px;" }, [
                    el("h3", { class: "font-title text-title-md text-on-surface", style: "margin:0;", text: act.title }),
                    pill(act.category_label, act.category === "va_appointment" ? "error" : act.category === "therapy" ? "secondary" : "success"),
                  ]),
                  el("span", {
                    class: "font-body text-body-md text-on-surface",
                    text: act.resident_name + " • " + act.location + " • Lead: " + act.lead,
                  }),
                  act.clinical_note
                    ? el("span", { class: "font-body text-body-sm text-muted", text: "Clinical Note: " + act.clinical_note })
                    : null,
                ]),
                el("div", { class: "vc-sched-actions-col" }, [
                  pill(st.label, st.tone, st.icon),
                  act.status === "scheduled"
                    ? el("button", {
                        type: "button",
                        class: "vc-btn vc-btn-outline vc-btn-sm",
                        text: "Start",
                        onClick: async function () {
                          const resp = await apiPost("/api/valorcare/schedule/activities/status", {
                            activity_id: act.id,
                            status: "in_progress",
                          });
                          if (resp.ok && resp.data.state) {
                            state.data = resp.data.state;
                            renderScreen();
                          }
                        },
                      })
                    : null,
                  act.status !== "completed"
                    ? el("button", {
                        type: "button",
                        class: "vc-btn vc-btn-primary vc-btn-sm",
                        text: "Mark Done",
                        onClick: async function () {
                          const resp = await apiPost("/api/valorcare/schedule/activities/status", {
                            activity_id: act.id,
                            status: "completed",
                          });
                          if (resp.ok && resp.data.state) {
                            state.data = resp.data.state;
                            renderScreen();
                            showToast("Marked complete: " + act.title);
                          }
                        },
                      })
                    : null,
                ]),
              ]);
            })
      )
    );
  }

  function renderScheduleVisitsTab(main, visits, homes, homeChips) {
    const filtered = visits.filter(function (v) {
      if (state.scheduleHomeFilter !== "all" && v.home_id !== state.scheduleHomeFilter) return false;
      if (state.scheduleVisitType === "family" && v.visit_type !== "family_visit") return false;
      if (state.scheduleVisitType === "tours" && v.visit_type !== "admission_tour") return false;
      if (state.scheduleVisitType === "movein" && v.visit_type !== "move_in" && v.visit_type !== "arc_review") return false;
      return true;
    });

    const typeDefs = [
      { id: "all", label: "All Visits & Tours" },
      { id: "family", label: "Family Visits" },
      { id: "tours", label: "Adjutant Tours" },
      { id: "movein", label: "Move-Ins & ARC Reviews" },
    ];

    const statusMeta = {
      checked_in: { label: "Checked In", tone: "success", icon: "how_to_reg" },
      confirmed: { label: "Confirmed", tone: "secondary", icon: "event_available" },
      pending: { label: "Pending Confirmation", tone: "warning", icon: "pending_actions" },
      completed: { label: "Completed", tone: "neutral", icon: "check_circle" },
    };

    main.appendChild(
      el("section", { class: "vc-card" }, [
        el("div", { class: "vc-sched-toolbar" }, [
          el("div", { class: "vc-row", style: "gap:6px;" }, homeChips),
          el(
            "button",
            {
              type: "button",
              class: "vc-btn vc-btn-primary vc-btn-sm",
              onClick: function () {
                state.scheduleAddFormOpen = !state.scheduleAddFormOpen;
                renderScreen();
              },
            },
            [icon(state.scheduleAddFormOpen ? "close" : "add"), el("span", { text: state.scheduleAddFormOpen ? "Close" : "Book Visit / Tour" })]
          ),
        ]),
        el(
          "div",
          { class: "vc-row", style: "gap:6px;" },
          typeDefs.map(function (t) {
            return el("button", {
              type: "button",
              class: "vc-chip" + (state.scheduleVisitType === t.id ? " active" : ""),
              text: t.label,
              onClick: function () {
                state.scheduleVisitType = t.id;
                renderScreen();
              },
            });
          })
        ),
      ])
    );

    if (state.scheduleAddFormOpen) {
      const homeSel = el(
        "select",
        { class: "vc-select", "aria-label": "Facility home" },
        homes.map(function (h) {
          return el("option", { value: h.id, selected: state.scheduleHomeFilter === h.id, text: h.short_name });
        })
      );
      const typeSel = el("select", { class: "vc-select", "aria-label": "Visit type" }, [
        el("option", { value: "family_visit", text: "Family Visit" }),
        el("option", { value: "admission_tour", text: "Adjutant Campus Tour" }),
        el("option", { value: "move_in", text: "Move-In & Orientation" }),
        el("option", { value: "arc_review", text: "ARC Clinical Review" }),
      ]);
      const langSel = el("select", { class: "vc-select", "aria-label": "Preferred language" }, [
        el("option", { value: "en", text: "English" }),
        el("option", { value: "es", text: "Español (Interpreter Coordinated)" }),
        el("option", { value: "pl", text: "Polski (Interpreter Coordinated)" }),
        el("option", { value: "tl", text: "Tagalog (Interpreter Coordinated)" }),
      ]);
      const dateInp = el("input", { type: "text", class: "vc-input", value: "Today • 15:30 CST", placeholder: "Date & Time" });
      const residentInp = el("input", { type: "text", class: "vc-input", placeholder: "Veteran Resident or Applicant" });
      const visitorInp = el("input", { type: "text", class: "vc-input", placeholder: "Visitor / Family Name(s)" });
      const noteInp = el("input", { type: "text", class: "vc-input", placeholder: "Notes (e.g., Wheelchair tour, move-in checklist)" });

      main.appendChild(
        el("section", { class: "vc-card" }, [
          el("h3", { class: "font-title text-title-md text-on-surface", style: "margin:0;", text: "Book Family Visit or Admission Tour" }),
          el("div", { class: "vc-sched-form-grid" }, [
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "ILLINOIS VETERANS' HOME" }), homeSel]),
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "VISIT / TOUR TYPE" }), typeSel]),
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "DATE & TIME" }), dateInp]),
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "VETERAN / APPLICANT" }), residentInp]),
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "VISITOR NAME(S)" }), visitorInp]),
            el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "PREFERRED LANGUAGE" }), langSel]),
          ]),
          el("label", { class: "vc-stack-xs" }, [el("span", { class: "font-label text-label-sm text-muted", text: "VISIT NOTES" }), noteInp]),
          el("div", { class: "vc-row", style: "justify-content:flex-end;" }, [
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-outline vc-btn-sm",
              text: "Cancel",
              onClick: function () {
                state.scheduleAddFormOpen = false;
                renderScreen();
              },
            }),
            el("button", {
              type: "button",
              class: "vc-btn vc-btn-primary vc-btn-sm",
              text: "Confirm Booking",
              onClick: async function () {
                if (!visitorInp.value.trim() || !residentInp.value.trim()) {
                  showToast("Enter both visitor and veteran/applicant names.");
                  return;
                }
                const resp = await apiPost("/api/valorcare/schedule/visits/add", {
                  home_id: homeSel.value,
                  visit_type: typeSel.value,
                  date_label: dateInp.value.trim() || "Today • 15:30 CST",
                  resident_or_applicant: residentInp.value.trim(),
                  visitor_name: visitorInp.value.trim(),
                  language: langSel.value,
                  notes: noteInp.value.trim(),
                });
                if (resp.ok && resp.data.state) {
                  state.data = resp.data.state;
                  state.scheduleAddFormOpen = false;
                  updateRailAndTopbar();
                  renderScreen();
                  showToast("Visit / tour booked and added to facility schedule.");
                }
              },
            }),
          ]),
        ])
      );
    }

    main.appendChild(
      el(
        "section",
        { class: "vc-sched-timeline", "aria-label": "Scheduled family visits and admission tours" },
        filtered.length === 0
          ? [
              el("div", { class: "vc-card" }, [
                el("p", { class: "font-body text-body-md text-muted", style: "margin:0;", text: "No visits or tours match the selected filters." }),
              ]),
            ]
          : filtered.map(function (v) {
              const st = statusMeta[v.status] || statusMeta.confirmed;
              return el("article", { class: "vc-sched-card " + v.visit_type + (v.status === "completed" ? " completed" : "") }, [
                el("div", { class: "vc-sched-time-col", style: "min-width:146px;" }, [
                  el("span", { class: "font-mono text-mono-sm text-on-surface tabular-nums", style: "font-weight:600;", text: v.date_label }),
                  pill(v.home_short_name.replace(" Home", ""), "neutral"),
                ]),
                el("div", { class: "vc-sched-main-col" }, [
                  el("div", { class: "vc-row", style: "gap:6px;" }, [
                    el("h3", { class: "font-title text-title-md text-on-surface", style: "margin:0;", text: v.resident_or_applicant }),
                    pill(v.type_label, v.visit_type === "move_in" ? "success" : v.visit_type === "arc_review" ? "warning" : "secondary"),
                    v.language && v.language !== "en" ? pill(v.language_label + " Support", "tertiary", "translate") : null,
                  ]),
                  el("span", {
                    class: "font-body text-body-md text-on-surface",
                    text: "Visitor: " + v.visitor_name + " (" + (v.visitor_count || 1) + ") • Host: " + v.host,
                  }),
                  v.notes ? el("span", { class: "font-body text-body-sm text-muted", text: v.notes }) : null,
                ]),
                el("div", { class: "vc-sched-actions-col" }, [
                  pill(st.label, st.tone, st.icon),
                  v.application_id
                    ? el(
                        "button",
                        {
                          type: "button",
                          class: "vc-btn vc-btn-outline vc-btn-sm",
                          onClick: function () {
                            navigateTo("intake", {
                              intakeView: "queue",
                              admissionsHomeFilter: v.home_id,
                              selectedApplicationPacketId: v.application_id,
                            });
                          },
                        },
                        [icon("folder_open"), el("span", { text: "Packet" })]
                      )
                    : null,
                  v.status === "pending"
                    ? el("button", {
                        type: "button",
                        class: "vc-btn vc-btn-outline vc-btn-sm",
                        text: "Confirm",
                        onClick: async function () {
                          const resp = await apiPost("/api/valorcare/schedule/visits/status", {
                            visit_id: v.id,
                            status: "confirmed",
                          });
                          if (resp.ok && resp.data.state) {
                            state.data = resp.data.state;
                            renderScreen();
                            showToast("Confirmed: " + v.visitor_name);
                          }
                        },
                      })
                    : null,
                  v.status === "confirmed" || v.status === "pending"
                    ? el("button", {
                        type: "button",
                        class: "vc-btn vc-btn-primary vc-btn-sm",
                        text: "Check In",
                        onClick: async function () {
                          const resp = await apiPost("/api/valorcare/schedule/visits/status", {
                            visit_id: v.id,
                            status: "checked_in",
                          });
                          if (resp.ok && resp.data.state) {
                            state.data = resp.data.state;
                            renderScreen();
                            showToast(v.visitor_name + " checked in at " + v.home_short_name + ".");
                          }
                        },
                      })
                    : null,
                  v.status === "checked_in"
                    ? el("button", {
                        type: "button",
                        class: "vc-btn vc-btn-outline vc-btn-sm",
                        text: "Complete",
                        onClick: async function () {
                          const resp = await apiPost("/api/valorcare/schedule/visits/status", {
                            visit_id: v.id,
                            status: "completed",
                          });
                          if (resp.ok && resp.data.state) {
                            state.data = resp.data.state;
                            renderScreen();
                            showToast("Visit completed.");
                          }
                        },
                      })
                    : null,
                ]),
              ]);
            })
      )
    );
  }

  // =========================================================================
  // Floating ValorCare Multi-Modal AI Assistant Drawer (Real Mic Enabled)
  // =========================================================================
  function openValorCareDrawer(role) {
    const drawer = document.getElementById("valorcare-chat-drawer");
    const fab = document.getElementById("valorcare-fab");
    if (!drawer) return;
    drawer.hidden = false;
    if (fab) fab.hidden = true;
    const personaSel = document.getElementById("vc-persona");
    if (personaSel && role) {
      personaSel.value = role;
      updateDrawerPersona(role);
    }
  }

  function updateDrawerPersona(role) {
    const tagEl = document.getElementById("vc-mode-tag");
    const replyEl = document.getElementById("vc-reply");

    const map = {
      staff: [
        state.screen === "executive" ? "Leadership Assistant • 5-Home Ops" : "Staff Assistant • Care & Policy",
        "Ask me about shift coverage, admissions, Illinois Veterans' Homes policies, or care workflows — by chat or live voice.",
      ],
      family: [
        "Illinois Veterans' Homes Guide",
        "Hi! Ask me anything about Illinois Veterans' Homes — eligibility, comparing all 5 homes, monthly fees & VA 70%+ exemptions, required documents, visiting hours, or how to apply.",
      ],
      veteran: [
        "Veteran Guide • Chat & Voice",
        "Hi! Ask me anything about Illinois Veterans' Homes, care options, monthly fees, or how to apply — by chat or 2-way live voice.",
      ],
    };
    const [tag, msg] = map[role] || map.family;
    if (tagEl) tagEl.textContent = tag;
    if (replyEl) replyEl.textContent = msg;
    updateDrawerTranslationPreview(document.getElementById("vc-lang").value);
  }

  function updateDrawerTranslationPreview(lang) {
    const trEl = document.getElementById("vc-translated");
    if (!trEl) return;
    if (lang === "en") {
      trEl.hidden = true;
      trEl.textContent = "";
      return;
    }
    const tr = {
      es: "Traducción (ES): Pregúnteme sobre elegibilidad, los 5 Hogares de Veteranos de Illinois, costos mensuales, documentos necesarios u horario de visitas.",
      pl: "Tłumaczenie (PL): Zapytaj mnie o kwalifikacje, 5 Domów Weteranów w Illinois, opłaty miesięczne, wymagane dokumenty lub godziny odwiedzin.",
      tl: "Salin (TL): Magtanong tungkol sa pagiging kwalipikado, ang 5 Illinois Veterans' Homes, buwanang bayarin, mga kinakailangang dokumento, o oras ng pagbisita.",
    };
    trEl.hidden = false;
    trEl.textContent = tr[lang] || "";
  }

  let drawerSending = false;
  let drawerPausedForTurn = false;
  let drawerReconnectTimer = null;

  function setDrawerLiveStatus(text, tone) {
    const statusEl = document.getElementById("vc-live-status");
    if (!statusEl) return;
    if (!text) {
      statusEl.hidden = true;
      statusEl.textContent = "";
      return;
    }
    statusEl.hidden = false;
    statusEl.className = "vc-pill " + (tone || "success");
    statusEl.textContent = text;
  }

  function setDrawerMicButtonState(active) {
    const micBtn = document.getElementById("vc-mic-btn");
    const micIcon = document.getElementById("vc-mic-icon");
    const micLbl = document.getElementById("vc-mic-label");
    const inp = document.getElementById("vc-input");
    if (micBtn) {
      micBtn.classList.toggle("vc-btn-error", Boolean(active));
      micBtn.classList.toggle("vc-btn-primary", !active);
    }
    if (micIcon) micIcon.textContent = active ? "call_end" : "mic";
    if (micLbl) micLbl.textContent = active ? "End Voice Call" : "Live Voice";
    if (inp && !active) inp.placeholder = "Ask a question...";
  }

  function endDrawerTwoWayCall() {
    state.vcSessionActive = false;
    state.vcMicActive = false;
    drawerPausedForTurn = false;
    if (drawerReconnectTimer) {
      clearTimeout(drawerReconnectTimer);
      drawerReconnectTimer = null;
    }
    stopLiveMic();
    stopSpeaking();
    setDrawerLiveStatus("", "neutral");
    setDrawerMicButtonState(false);
  }

  function listenDrawerNextTurn() {
    const drawer = document.getElementById("valorcare-chat-drawer");
    const langSel = document.getElementById("vc-lang");
    const inp = document.getElementById("vc-input");
    if (!state.vcSessionActive || !drawer || drawer.hidden || drawerPausedForTurn) return;
    if (drawerReconnectTimer) {
      clearTimeout(drawerReconnectTimer);
      drawerReconnectTimer = null;
    }
    state.vcMicActive = true;
    setDrawerMicButtonState(true);
    setDrawerLiveStatus("Live call open — listening… speak naturally", "success");
    if (inp) {
      inp.value = "";
      inp.placeholder = "Listening… speak naturally (call stays open)";
    }
    const sampleQ =
      state.screen === "executive"
        ? "Which Illinois Veterans Home needs float staffing today?"
        : "What are the hold parameters for Metoprolol 25 mg?";

    const started = startLiveMic(
      langSel ? langSel.value : "en",
      function (liveText) {
        if (!state.vcSessionActive || drawer.hidden) return;
        if (inp) inp.value = liveText;
        if (liveText && liveText !== "Transcribing voice…") {
          setDrawerLiveStatus('Heard: "' + liveText.slice(0, 60) + '"', "secondary");
        }
      },
      function (finalText, errCode) {
        state.vcMicActive = false;
        if (!state.vcSessionActive || drawer.hidden || drawerPausedForTurn) return;
        if (errCode === "not-allowed" || errCode === "audio-capture") {
          endDrawerTwoWayCall();
          return;
        }
        const best = (finalText || (inp && inp.value) || "").trim();
        if (best && best !== "Transcribing voice…") {
          drawerPausedForTurn = true;
          sendDrawerChat({ questionOverride: best, speakReply: true, continueLoop: true });
          return;
        }
        // Browser silence timeout — automatically keep two-way voice call open!
        drawerReconnectTimer = setTimeout(function () {
          if (state.vcSessionActive && !drawer.hidden && !drawerPausedForTurn) {
            listenDrawerNextTurn();
          }
        }, 250);
      },
      sampleQ,
      { continuous: true, keepOpen: true, autoStopSilenceMs: 1800, enableAudioBackup: true }
    );
    if (!started) {
      endDrawerTwoWayCall();
    }
  }

  async function startDrawerTwoWayCall() {
    const drawer = document.getElementById("valorcare-chat-drawer");
    const personaSel = document.getElementById("vc-persona");
    const langSel = document.getElementById("vc-lang");
    const replyEl = document.getElementById("vc-reply");
    if (!drawer || drawer.hidden) return;

    unlockVoicePlayback();
    stopLiveMic();
    stopSpeaking();
    state.vcSessionActive = true;
    state.vcMicActive = false;
    state.vcHistory = [];
    drawerPausedForTurn = true;
    setDrawerMicButtonState(true);
    setDrawerLiveStatus("Speaking…", "tertiary");

    const persona = personaSel ? personaSel.value : "staff";
    const lang = langSel ? langSel.value : "en";
    const greetings = {
      staff: "Hi! I'm Ask ValorCare. What can I help you with today?",
      family: "Hi! I'm Ask ValorCare for Illinois Veterans' Homes. What would you like to ask about today?",
      veteran: "Hi there! I'm Ask ValorCare. What can I help you with today?",
    };
    const greeting = greetings[persona] || greetings.staff;
    if (replyEl) replyEl.textContent = greeting;
    state.vcHistory.push({ role: "assistant", text: greeting });

    await speakUtteranceAsync(greeting, lang === "en" ? "en" : lang, { requireDrawerOpen: true });
    if (!state.vcSessionActive || drawer.hidden) return;
    drawerPausedForTurn = false;
    listenDrawerNextTurn();
  }

  function appendDrawerBubble(role, text) {
    const thread = document.getElementById("vc-chat-thread");
    if (!thread) return null;
    const bubble = el("p", {
      class: "vc-chat-bubble " + (role === "user" ? "user" : "assistant") + " font-body text-body-md text-pretty",
      style: "margin:0;",
      text: text,
    });
    thread.appendChild(bubble);
    thread.scrollTop = thread.scrollHeight;
    return bubble;
  }

  async function sendDrawerChat(opts) {
    const drawer = document.getElementById("valorcare-chat-drawer");
    if (drawer && drawer.hidden) return;
    if (drawerSending) return;
    const inp = document.getElementById("vc-input");
    const personaSel = document.getElementById("vc-persona");
    const langSel = document.getElementById("vc-lang");
    const replyEl = document.getElementById("vc-reply");
    const trEl = document.getElementById("vc-translated");
    const attachTag = document.getElementById("vc-attach-tag");

    const overrideQ = opts && typeof opts.questionOverride === "string" ? opts.questionOverride.trim() : "";
    const question =
      overrideQ ||
      (inp && inp.value.trim()) ||
      (state.vcHasAttachment ? "Review attached clinical document" : "");
    if (!question || question === "Transcribing voice…") {
      if (opts && opts.continueLoop && state.vcSessionActive && drawer && !drawer.hidden) {
        drawerPausedForTurn = false;
        listenDrawerNextTurn();
      }
      return;
    }

    drawerSending = true;
    const lang = langSel ? langSel.value : "en";
    const isVoiceTurn = Boolean(state.vcSessionActive || (opts && opts.speakReply));
    if (isVoiceTurn) setDrawerLiveStatus("Thinking…", "secondary");
    if (inp && !overrideQ) inp.value = "";
    appendDrawerBubble("user", question);
    const pendingBubble = appendDrawerBubble("assistant", "Thinking…");
    try {
      const resp = await apiPost("/api/valorcare/assistant/chat", {
        question: question,
        persona: personaSel ? personaSel.value : "family",
        language: lang,
        active_home_id: state.activeHomeId,
        has_attachment: state.vcHasAttachment,
        history: (state.vcHistory || []).slice(-8),
        voice_mode: isVoiceTurn,
      });

      if (drawer && drawer.hidden) return;
      if (resp.ok && resp.data && resp.data.reply_en) {
        const cleanReply = cleanDisplayText(resp.data.reply_en);
        state.vcHistory.push({ role: "user", text: question });
        state.vcHistory.push({ role: "assistant", text: cleanReply });
        if (state.vcHistory.length > 16) state.vcHistory = state.vcHistory.slice(-16);

        if (pendingBubble) pendingBubble.textContent = cleanReply;
        if (replyEl) replyEl.dataset.lastReply = cleanReply;
        const thread = document.getElementById("vc-chat-thread");
        if (thread) thread.scrollTop = thread.scrollHeight;

        if (trEl) {
          if (resp.data.translated_reply) {
            trEl.hidden = false;
            trEl.textContent = cleanDisplayText(resp.data.translated_reply);
          } else {
            trEl.hidden = true;
            trEl.textContent = "";
          }
        }
        if (inp) {
          inp.placeholder = state.vcSessionActive ? "Listening… speak naturally (call stays open)" : "Ask a question...";
        }
        state.vcHasAttachment = false;
        if (attachTag) attachTag.hidden = true;
        if (isVoiceTurn) {
          const spokenOut =
            lang !== "en" && resp.data.translated_reply
              ? cleanDisplayText(resp.data.translated_reply)
              : cleanReply;
          setDrawerLiveStatus("Speaking…", "tertiary");
          await speakUtteranceAsync(spokenOut, lang, { requireDrawerOpen: true });
        }
      } else {
        const errMsg = (resp.data && (resp.data.detail || resp.data.error)) || "Sorry, I couldn't reach the assistant right now. Please try again.";
        if (pendingBubble) pendingBubble.textContent = cleanDisplayText(errMsg);
      }
    } catch (err) {
      if (pendingBubble) pendingBubble.textContent = "Sorry, something went wrong connecting to Ask ValorCare. Please try again.";
    } finally {
      drawerSending = false;
      if (((opts && opts.continueLoop) || state.vcSessionActive) && state.vcSessionActive && drawer && !drawer.hidden) {
        drawerPausedForTurn = false;
        listenDrawerNextTurn();
      }
    }
  }

  function wireStaticControls() {
    document.querySelectorAll(".vc-nav-item").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const target = btn.getAttribute("data-screen");
        if (target) navigateTo(target);
      });
    });

    const stateConfigBtn = document.getElementById("vc-state-config-btn");
    if (stateConfigBtn) {
      stateConfigBtn.addEventListener("click", function () {
        const prof = getActiveProfile();
        if (prof && prof.role_group === "super_admin") {
          if (state.screen !== "state_config") {
            navigateTo("state_config");
          }
          setTimeout(function () {
            const sel = document.getElementById("vc-sa-state-select");
            if (sel) {
              sel.scrollIntoView({ behavior: "smooth", block: "center" });
              sel.focus();
            }
          }, 50);
        }
      });
    }

    const openProfileSwitcher = function () {
      state.profileSwitcherOpen = true;
      renderScreen();
    };
    const topProfileBtn = document.getElementById("vc-topbar-profile-btn");
    if (topProfileBtn) topProfileBtn.addEventListener("click", openProfileSwitcher);
    const railSwitchBtn = document.getElementById("vc-rail-switch-user");
    if (railSwitchBtn) railSwitchBtn.addEventListener("click", openProfileSwitcher);

    const brandHomeBtn = document.getElementById("soi-brand-home-link");
    if (brandHomeBtn) {
      brandHomeBtn.addEventListener("click", function () {
        const prof = getActiveProfile();
        navigateTo((prof && prof.default_screen) || "home");
      });
    }

    const resetBtn = document.getElementById("vc-reset-session");
    if (resetBtn) {
      resetBtn.addEventListener("click", async function () {
        stopLiveMic();
        stopSpeaking();
        endDrawerTwoWayCall();
        state.vcHistory = [];
        await apiPost("/api/demo/reset", {});
        state.intakeView = "interview";
        state.intakeSessionActive = false;
        state.intakeSpeaking = false;
        state.intakeListening = false;
        state.intakeAutoPlaying = false;
        state.intakePacketOpen = false;
        state.intakePacketPreviewHomeId = "";
        state.intakeReplaceMediaId = "";
        state.intakeRulesOpen = false;
        state.intakeLiveTranscript = "";
        state.roundingVitalsDraft = null;
        state.handoffTranscript = "";
        state.handoffSignError = "";
        state.handoffSignDraft = { assessment: "", recommendation: "", providerName: "", providerTime: "", conflictAck: false };
        state.wristbandVerified = false;
        state.scheduleTab = "shifts";
        state.scheduleHomeFilter = "all";
        state.scheduleCalendarView = "week";
        state.scheduleSelectedDay = "wed";
        state.scheduleSelectedHomeId = "quincy";
        state.scheduleSelectedShiftId = null;
        state.censusDetailModalResidentId = null;
        state.residentModalTab = "overview";
        state.censusHomeFilter = "all";
        state.censusTagFilter = "all";
        state.censusSearch = "";
        state.scheduleShiftPeriod = "all";
        state.scheduleOpenOnly = false;
        state.scheduleActivityCat = "all";
        state.scheduleVisitType = "all";
        state.scheduleBackfillShiftId = null;
        state.scheduleAddFormOpen = false;
        state.profileSwitcherOpen = false;
        state.execDrilldownHomeId = null;
        state.publicLookupCode = "";
        state.publicLookupLastName = "";
        state.publicLookupMessage = "";
        state.publicLookupTone = "neutral";
        state.recEditId = null;
        state.recEditNote = "";
        showToast("Shift session reset.");
        await refreshState("DIRECTOR");
      });
    }

    const fab = document.getElementById("valorcare-fab");
    const drawer = document.getElementById("valorcare-chat-drawer");
    const closeBtn = document.getElementById("vc-drawer-close");
    const micBtn = document.getElementById("vc-mic-btn");
    const inp = document.getElementById("vc-input");

    const closeDrawerCleanly = function () {
      endDrawerTwoWayCall();
      if (drawer) drawer.hidden = true;
      if (fab) fab.hidden = false;
    };

    if (fab && drawer) {
      fab.addEventListener("click", function () {
        if (drawer.hidden) {
          drawer.hidden = false;
          fab.hidden = true;
        } else {
          closeDrawerCleanly();
        }
      });
    }
    if (closeBtn && drawer) closeBtn.addEventListener("click", closeDrawerCleanly);

    document.querySelectorAll("[data-header-lang]").forEach(function (lbtn) {
      lbtn.addEventListener("click", function () {
        const nextLang = lbtn.getAttribute("data-header-lang") || "en";
        state.intakeLanguage = nextLang;
        state.familyLang = nextLang;
        document.querySelectorAll("[data-header-lang]").forEach(function (b) {
          b.classList.toggle("active", b.getAttribute("data-header-lang") === nextLang);
        });
        const langSelEl = document.getElementById("vc-lang");
        if (langSelEl) {
          langSelEl.value = nextLang;
          updateDrawerTranslationPreview(nextLang);
        }
        renderScreen();
      });
    });

    const personaSel = document.getElementById("vc-persona");
    if (personaSel) personaSel.addEventListener("change", function (e) { updateDrawerPersona(e.target.value); });
    const langSel = document.getElementById("vc-lang");
    if (langSel) langSel.addEventListener("change", function (e) { updateDrawerTranslationPreview(e.target.value); });

    const listenBtn = document.getElementById("vc-listen-btn");
    if (listenBtn) {
      listenBtn.addEventListener("click", function () {
        const lang = langSel ? langSel.value : "en";
        const trEl = document.getElementById("vc-translated");
        const replyEl = document.getElementById("vc-reply");
        const lastReply = (replyEl && replyEl.dataset && replyEl.dataset.lastReply) || (replyEl ? replyEl.textContent : "");
        const spoken = lang !== "en" && trEl && trEl.textContent ? trEl.textContent : lastReply;
        speakUtterance(spoken, lang, { requireDrawerOpen: true });
        listenBtn.textContent = "Playing...";
        setTimeout(function () { listenBtn.textContent = "Listen"; }, 3000);
      });
    }

    document.querySelectorAll(".vc-quick-chip").forEach(function (chip) {
      chip.addEventListener("click", function () {
        const q = chip.getAttribute("data-q");
        if (q) sendDrawerChat({ questionOverride: q });
      });
    });

    if (micBtn) {
      micBtn.addEventListener("click", function () {
        if (state.vcSessionActive) {
          endDrawerTwoWayCall();
          showToast("Live voice call ended.");
          return;
        }
        startDrawerTwoWayCall();
      });
    }

    const attachBtn = document.getElementById("vc-attach-btn");
    const attachFile = document.getElementById("vc-attach-file");
    const attachTag = document.getElementById("vc-attach-tag");
    if (attachBtn && attachTag) {
      attachBtn.addEventListener("click", function () {
        state.vcHasAttachment = true;
        attachTag.hidden = false;
        if (attachFile) attachFile.click();
      });
    }

    const sendBtn = document.getElementById("vc-send-btn");
    if (sendBtn) sendBtn.addEventListener("click", function () { sendDrawerChat(); });
    if (inp) {
      inp.addEventListener("keydown", function (e) { if (e.key === "Enter") sendDrawerChat(); });
    }

    // Global WCAG 2.1 AA Escape dismissal for any open dialog or assistant drawer
    document.addEventListener("keydown", function (e) {
      if (e.key !== "Escape") return;
      if (state.stateConfigOpen && !state.stateConfigLoading) {
        state.stateConfigOpen = false;
        renderScreen();
      } else if (state.profileSwitcherOpen) {
        state.profileSwitcherOpen = false;
        renderScreen();
      } else if (state.execDrilldownHomeId) {
        state.execDrilldownHomeId = null;
        renderScreen();
      } else if (state.censusDetailModalResidentId) {
        state.censusDetailModalResidentId = null;
        renderScreen();
      } else if (state.selectedApplicationPacketId) {
        state.selectedApplicationPacketId = null;
        renderScreen();
      } else if (state.intakePacketOpen) {
        state.intakePacketOpen = false;
        renderScreen();
      } else if (state.intakeRulesOpen) {
        state.intakeRulesOpen = false;
        renderScreen();
      } else if (drawer && !drawer.hidden) {
        closeDrawerCleanly();
      }
    });
  }

  // -------------------------------------------------------------------------
  // Federal VA Lighthouse Sandbox Verification View (Tier 1 & Tier 2 OAuth)
  // -------------------------------------------------------------------------
  function loadVaSandboxStatus() {
    fetch("/auth/va/status", { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        state.vaStatus = data;
        if (state.screen === "intake" && state.intakeView === "va_sandbox") {
          renderScreen();
        }
      })
      .catch(function (err) {
        showToast("VA Sandbox status check failed: " + err.message);
      });
  }

  function invokeVaEndpoint(url, opts, targetStateKey) {
    state.vaLoading = true;
    renderScreen();
    fetch(url, Object.assign({ credentials: "same-origin" }, opts || {}))
      .then(function (r) {
        return r.json().then(function (body) {
          return { status: r.status, body: body };
        });
      })
      .then(function (res) {
        state.vaLoading = false;
        state.vaLastResponse = res;
        if (targetStateKey) state[targetStateKey] = res;
        if (res.body && res.body.guid) state.vaIntakeGuid = res.body.guid;
        renderScreen();
      })
      .catch(function (err) {
        state.vaLoading = false;
        state.vaLastResponse = { status: 0, body: { ok: false, error: err.message } };
        renderScreen();
      });
  }

  function renderVaSandboxView(main) {
    if (!state.vaStatus) {
      loadVaSandboxStatus();
    }
    const st = state.vaStatus || {};
    const ready = st.credentials_readiness || {};
    const oauth = st.oauth_sessions || {};
    const callbacks = st.callbacks || {};
    const forms = st.sandbox_access_forms || {};

    const readyRow = el("div", { class: "vc-row", style: "flex-wrap:wrap; gap:8px;" }, [
      pill("Environment: " + (st.sandbox_base_url || "https://sandbox-api.va.gov"), "primary", "cloud"),
      pill("Mode: " + (st.mode || "LIVE"), st.mode === "LIVE" ? "success" : "warning", "bolt"),
      pill("Tier 1 Confirm: " + (ready.tier1_confirmation ? "Ready" : "Needs Key"), ready.tier1_confirmation ? "success" : "neutral"),
      pill("Tier 1 Ref Data: " + (ready.tier1_reference_data ? "Ready" : "Needs Key"), ready.tier1_reference_data ? "success" : "neutral"),
      pill("Tier 1 Intake: " + (ready.tier1_benefits_intake ? "Ready" : "Needs Key"), ready.tier1_benefits_intake ? "success" : "neutral"),
      pill("Server-to-Server CCG: " + (ready.tier2_verification_ccg ? "Ready" : "Needs JWK/Client"), ready.tier2_verification_ccg ? "success" : "neutral"),
      pill("Tier 2 Verify ACG: " + (ready.tier2_verification_oauth ? "Ready" : "Optional"), ready.tier2_verification_oauth ? "success" : "neutral"),
      pill("Tier 2 Claims ACG: " + (ready.tier2_claims_oauth ? "Ready" : "Optional"), ready.tier2_claims_oauth ? "success" : "neutral"),
    ]);

    const callbackBox = el("div", { class: "vc-stack-xs", style: "font-size:12px; opacity:0.9;" }, [
      el("div", { text: "OAuth Callback URLs to register on developer.va.gov /sandbox-access forms:" }),
      el("div", { class: "font-mono", text: "Verification v2: " + (callbacks.verification || "/auth/va/verification/callback") }),
      el("div", { class: "font-mono", text: "Claims v1: " + (callbacks.claims || "/auth/va/claims/callback") }),
    ]);

    const formLinks = el("div", { class: "vc-row", style: "flex-wrap:wrap; gap:10px; font-size:12px;" }, [
      el("span", { text: "VA Sandbox Access Forms:" }),
      el("a", { href: forms.veteran_confirmation || "https://developer.va.gov/explore/api/veteran-confirmation/sandbox-access", target: "_blank", rel: "noopener noreferrer", text: "Confirmation v1" }),
      el("a", { href: forms.benefits_reference_data || "https://developer.va.gov/explore/api/benefits-reference-data/sandbox-access", target: "_blank", rel: "noopener noreferrer", text: "Reference Data v1" }),
      el("a", { href: forms.benefits_intake || "https://developer.va.gov/explore/api/benefits-intake/sandbox-access", target: "_blank", rel: "noopener noreferrer", text: "Benefits Intake v1" }),
      el("a", { href: forms.service_history_eligibility || "https://developer.va.gov/explore/api/veteran-service-history-and-eligibility/sandbox-access", target: "_blank", rel: "noopener noreferrer", text: "Service History & Eligibility v2" }),
      el("a", { href: forms.benefits_claims || "https://developer.va.gov/explore/api/benefits-claims/sandbox-access", target: "_blank", rel: "noopener noreferrer", text: "Benefits Claims v1" }),
    ]);

    main.appendChild(
      el("section", { class: "vc-card vc-stack-sm" }, [
        el("div", { class: "vc-row-between" }, [
          el("h2", { class: "font-title text-title-md", text: "Federal VA Lighthouse Sandbox — Real-Time Connectivity (Synthetic Data Only)" }),
          el("button", { type: "button", class: "vc-btn vc-btn-outline vc-btn-sm", text: "Refresh Status", onClick: loadVaSandboxStatus }),
        ]),
        readyRow,
        callbackBox,
        formLinks,
      ])
    );

    // Tier 1: Veteran Confirmation v1 Form
    function makeField(labelText, key) {
      const inp = el("input", {
        type: "text",
        class: "vc-input",
        value: state.vaForm[key] || "",
        onInput: function (e) { state.vaForm[key] = e.target.value; },
      });
      return el("label", { class: "vc-stack-xs", style: "flex:1; min-width:150px;" }, [
        el("span", { class: "font-label text-label-sm", text: labelText }),
        inp,
      ]);
    }

    main.appendChild(
      el("section", { class: "vc-card vc-stack-sm" }, [
        el("div", { class: "vc-row-between" }, [
          el("h3", { class: "font-title text-title-sm", text: "Tier 1 — Title 38 Veteran Confirmation (API Key)" }),
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-outline vc-btn-sm",
            text: "Load Synthetic User (Alfredo Armstrong)",
            onClick: function () {
              state.vaForm = {
                firstName: "Alfredo",
                lastName: "Armstrong",
                birthDate: "1993-06-08",
                streetAddressLine1: "17020 Tortoise St",
                city: "Round Rock",
                state: "TX",
                zipCode: "78664",
                country: "USA",
              };
              renderScreen();
            },
          }),
        ]),
        el("div", { class: "vc-row", style: "flex-wrap:wrap; gap:10px;" }, [
          makeField("First Name", "firstName"),
          makeField("Last Name", "lastName"),
          makeField("Birth Date (YYYY-MM-DD)", "birthDate"),
          makeField("Street Address", "streetAddressLine1"),
          makeField("City", "city"),
          makeField("State (2-letter)", "state"),
          makeField("ZIP Code", "zipCode"),
        ]),
        el("div", { class: "vc-row" }, [
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-primary",
            disabled: state.vaLoading,
            text: state.vaLoading ? "Calling VA Sandbox..." : "Verify Title 38 Status via VA Sandbox",
            onClick: function () {
              invokeVaEndpoint("/api/va/tier1/veteran-confirmation", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(state.vaForm),
              });
            },
          }),
        ]),
      ])
    );

    // Tier 1: Reference Data & Benefits Intake
    const datasetSel = el(
      "select",
      {
        class: "vc-select",
        onChange: function (e) { state.vaRefDataset = e.target.value; },
      },
      [
        "service-branches",
        "disabilities",
        "contention-types",
        "treatment-centers",
        "intake-sites",
        "states",
        "countries",
        "military-pay-types",
        "special-circumstances",
      ].map(function (ds) {
        const opt = el("option", { value: ds, text: ds });
        if (ds === state.vaRefDataset) opt.selected = true;
        return opt;
      })
    );

    const bypassCb = el("input", {
      type: "checkbox",
      checked: state.vaRefBypassCache,
      onChange: function (e) { state.vaRefBypassCache = e.target.checked; },
    });

    const guidInput = el("input", {
      type: "text",
      class: "vc-input",
      placeholder: "Submission GUID",
      value: state.vaIntakeGuid,
      onInput: function (e) { state.vaIntakeGuid = e.target.value; },
    });

    main.appendChild(
      el("section", { class: "vc-card vc-stack-sm" }, [
        el("h3", { class: "font-title text-title-sm", text: "Tier 1 — Benefits Reference Data & Benefits Intake (API Key)" }),
        el("div", { class: "vc-row", style: "flex-wrap:wrap; gap:10px; align-items:center;" }, [
          datasetSel,
          el("label", { class: "vc-row", style: "gap:6px; font-size:13px;" }, [bypassCb, el("span", { text: "Bypass Cache (Force Live Call)" })]),
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-secondary",
            disabled: state.vaLoading,
            text: "Fetch Reference Data",
            onClick: function () {
              const q = "?page=1&page_size=20&bypass_cache=" + String(state.vaRefBypassCache);
              invokeVaEndpoint("/api/va/tier1/reference-data/" + encodeURIComponent(state.vaRefDataset) + q);
            },
          }),
        ]),
        el("div", { class: "vc-row", style: "flex-wrap:wrap; gap:10px; align-items:center;" }, [
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-outline",
            disabled: state.vaLoading,
            text: "Upload Synthetic Claim PDF to VA Intake",
            onClick: function () {
              const fd = new FormData();
              fd.append("veteranFirstName", state.vaForm.firstName || "Alfredo");
              fd.append("veteranLastName", state.vaForm.lastName || "Armstrong");
              fd.append("fileNumber", "796123456");
              fd.append("zipCode", state.vaForm.zipCode || "78664");
              invokeVaEndpoint("/api/va/tier1/intake/upload", { method: "POST", body: fd });
            },
          }),
          guidInput,
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-outline",
            disabled: state.vaLoading || !state.vaIntakeGuid,
            text: "Poll Intake GUID Status",
            onClick: function () {
              invokeVaEndpoint("/api/va/tier1/intake/" + encodeURIComponent(state.vaIntakeGuid));
            },
          }),
        ]),
      ])
    );

    // Server-to-Server CCG (Zero ID.me / Zero Callback URL)
    main.appendChild(
      el("section", { class: "vc-card vc-stack-sm" }, [
        el("h3", { class: "font-title text-title-sm", text: "Server-to-Server CCG — Service History, Combined Rating & 38 CFR § 51.41 Fee Exemption (Zero ID.me)" }),
        el("div", { class: "text-body-sm", style: "opacity:0.85;", text: "Uses RS256 signed JWT client_assertion against VA Sandbox directly from the backend — no browser login and no inbound callback URL." }),
        el("div", { class: "vc-row", style: "flex-wrap:wrap; gap:10px;" }, [
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-primary",
            disabled: state.vaLoading,
            text: state.vaLoading ? "Querying VA CCG..." : "Fetch Server-to-Server Veteran Profile & 70%+ Fee Status (CCG)",
            onClick: function () {
              invokeVaEndpoint(
                "/api/va/ccg/veteran-profile",
                {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({
                    first_name: state.vaForm.firstName || "Alfredo",
                    last_name: state.vaForm.lastName || "Armstrong",
                    birth_date: state.vaForm.birthDate || "1993-06-08",
                    street_address_line1: state.vaForm.streetAddressLine1 || "17020 Tortoise St",
                    city: state.vaForm.city || "Round Rock",
                    state: state.vaForm.state || "TX",
                    zipcode: state.vaForm.zipCode || "78664",
                    country: state.vaForm.country || "USA",
                  }),
                },
                "vaProfileResponse"
              );
            },
          }),
        ]),
      ])
    );

    // Tier 2: OAuth 2.0 ACG + PKCE S256 (Optional Veteran-Consented Flow)
    const verConn = Boolean(oauth.verification && oauth.verification.connected);
    const claimsConn = Boolean(oauth.claims && oauth.claims.connected);

    main.appendChild(
      el("section", { class: "vc-card vc-stack-sm" }, [
        el("h3", { class: "font-title text-title-sm", text: "Tier 2 — Service History, 70%+ Fee Exemption & Claims (OAuth 2.0 ACG + PKCE)" }),
        el("div", { class: "vc-row", style: "flex-wrap:wrap; gap:10px;" }, [
          el("a", {
            href: "/auth/va/verification/login",
            class: "vc-btn vc-btn-primary",
            text: verConn ? "Reconnect Verification OAuth" : "Sign in with VA Sandbox (Verification)",
          }),
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-secondary",
            disabled: state.vaLoading,
            text: "Fetch Veteran Profile & 38 CFR § 51.41 Fee Status",
            onClick: function () {
              invokeVaEndpoint("/api/va/tier2/veteran-profile", {}, "vaProfileResponse");
            },
          }),
          el("a", {
            href: "/auth/va/claims/login",
            class: "vc-btn vc-btn-outline",
            text: claimsConn ? "Reconnect Claims OAuth" : "Sign in with VA Sandbox (Claims)",
          }),
          el("button", {
            type: "button",
            class: "vc-btn vc-btn-outline",
            disabled: state.vaLoading,
            text: "Fetch Live VA Claims",
            onClick: function () {
              invokeVaEndpoint("/api/va/tier2/claims", {}, "vaClaimsResponse");
            },
          }),
        ]),
      ])
    );

    // Live Telemetry & Empirical Payload Drawer
    if (state.vaLastResponse) {
      const resp = state.vaLastResponse;
      const body = resp.body || {};
      const tele = body.telemetry || (body.step1_create_upload && body.step1_create_upload.telemetry) || null;
      const feeEx = body.idva_fee_exemption || null;

      const teleChildren = [
        el("h3", { class: "font-title text-title-sm", text: "Live VA Sandbox Connectivity Telemetry (Empirical Response)" }),
      ];
      if (tele) {
        teleChildren.push(
          el("div", { class: "vc-row", style: "flex-wrap:wrap; gap:8px;" }, [
            pill("HTTP " + tele.http_status, tele.http_status >= 200 && tele.http_status < 300 ? "success" : "warning"),
            pill(tele.latency_ms + " ms", "primary"),
            pill("Cache Hit: " + String(Boolean(tele.cache_hit)), "neutral"),
            pill("Rate Remaining: " + (tele.rate_limit_remaining || "n/a"), "neutral"),
          ])
        );
        teleChildren.push(el("div", { class: "font-mono text-mono-sm", text: tele.method + " " + tele.target_url }));
      }
      if (feeEx && feeEx.summary) {
        teleChildren.push(
          pill(feeEx.summary, feeEx.exempt_from_monthly_maintenance_fee ? "success" : "primary", "payments")
        );
      }
      teleChildren.push(
        el("pre", {
          class: "font-mono",
          style: "max-height:320px; overflow:auto; padding:12px; border-radius:10px; background:rgba(15,23,42,0.06); font-size:12px; white-space:pre-wrap;",
          text: JSON.stringify(body, null, 2),
        })
      );
      main.appendChild(el("section", { class: "vc-card vc-stack-sm" }, teleChildren));
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    wireStaticControls();
    const urlParams = new URLSearchParams(window.location.search);
    if (urlParams.get("screen") === "intake" || urlParams.get("va_connected")) {
      state.screen = "intake";
      if (urlParams.get("va_connected")) {
        state.intakeView = "va_sandbox";
        showToast("Connected to Federal VA Sandbox (" + urlParams.get("va_connected") + ").");
      }
    }
    refreshState("DIRECTOR").catch(function (err) {
      showToast("Unable to load portal data: " + err.message);
    });
  });
})();
