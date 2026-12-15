/* Illinois Veterans' Homes Realistic 6-Moment Live Story Controller (Zero innerHTML, Zero Mocking). */

window.IDVAApp = (() => {
  let appState = null;
  let activeMoment = "m1";
  let execRole = "DIRECTOR";
  let execHome = "all";
  let liveWs = null;

  async function safeJson(resp) {
    try {
      return await resp.json();
    } catch (_e) {
      return {};
    }
  }

  function makeEl(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text !== undefined && text !== null) el.textContent = String(text);
    return el;
  }

  function makeSvgImg(svgText, altText) {
    const img = document.createElement("img");
    img.alt = altText;
    img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svgText)}`;
    return img;
  }

  function appendChatBubble(feedId, role, speakerLabel, text) {
    const feed = document.getElementById(feedId);
    if (!feed) return null;
    const bubble = makeEl("div", `bubble ${role === "user" ? "bubble-user" : "bubble-agent"}`);
    bubble.appendChild(makeEl("div", "bubble-label", speakerLabel));
    const body = makeEl("div", "", text);
    bubble.appendChild(body);
    feed.appendChild(bubble);
    feed.scrollTop = feed.scrollHeight;
    return body;
  }

  function closeLiveWs() {
    window.IDVAAudio.stopCapture();
    if (liveWs) {
      try {
        liveWs.send(JSON.stringify({ type: "close" }));
        liveWs.close();
      } catch (_e) {
        // Already closed
      }
      liveWs = null;
    }
  }

  function goToMoment(momentId) {
    closeLiveWs();
    activeMoment = momentId;
    document.querySelectorAll(".step-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.moment === momentId);
    });
    document.querySelectorAll(".moment-view").forEach((s) => {
      s.classList.toggle("active", s.id === momentId);
    });
    window.scrollTo({ top: 0, behavior: "smooth" });

    if (momentId === "m2") syncMoment2FromState();
    if (momentId === "m4") loadMoment4Weight();
    if (momentId === "m5") loadMoment5Binder(false);
    if (momentId === "m6") loadMoment6Executive();
  }

  async function refreshState() {
    const resp = await fetch("/api/state");
    if (!resp.ok) return;
    appState = await resp.json();
    window.IDVAHud.render(appState);
    syncMoment2FromState();
  }

  // =========================================================================
  // MOMENT 01: Official Illinois Veterans' Homes Public Portal (EN-first + ES)
  // =========================================================================
  async function initMoment1() {
    let faqPayload = null;
    let portalLang = "en";
    let assistantLang = "en";

    const PORTAL_COPY = {
      en: {
        heroPill: "Illinois Veterans' Homes · Public Family Guide",
        heroTitle: "Caring for Illinois Veterans and Their Families",
        heroSub:
          "Explore skilled nursing, memory care, and domiciliary services across our five Illinois Veterans' Homes in LaSalle, Quincy, Manteno, Anna, and Chicago.",
        contactName: "Illinois Veterans' Home at LaSalle",
        contactPhone: "Admissions Desk: (815) 223-0303",
        homesHeading: "Our Five Illinois Veterans' Homes",
        homesBadge: "Published illinois.gov Directory",
        faqHeading: "Documents to Gather & Ability to Pay (95 IAC Part 108)",
        faqBadge: "Public Admissions Guide",
        vaTitle: "Need help with admissions?",
        vaPill: "24/7 Public Guide",
        vaSub: "Voice Admissions Assistant · English & Español · 9:00 PM",
        statusReady: "Ready · Ask a question in English or Spanish about LaSalle admissions and documents.",
        playCarmen: "▶ Ask as Carmen (Speaks Spanish)",
        micBtn: "🎙️ Hold to Speak Live",
        welcomeLabel: "Illinois Veterans' Homes Public Guide",
        welcomeText:
          "Good evening. I am the Illinois Veterans' Homes public admissions guide. Ask about eligibility, our five homes, or documents to bring—in English or Spanish. No personal or medical records are stored.",
        sourcePrefix: "Source: ",
      },
      es: {
        heroPill: "Hogares de Veteranos de Illinois · Guía Pública Familiar",
        heroTitle: "Cuidando a los Veteranos de Illinois y a sus Familias",
        heroSub:
          "Explore enfermería especializada, cuidado de la memoria y alojamiento domiciliario en nuestros cinco Hogares de Veteranos de Illinois en LaSalle, Quincy, Manteno, Anna y Chicago.",
        contactName: "Hogar de Veteranos de Illinois en LaSalle",
        contactPhone: "Admisiones: (815) 223-0303",
        homesHeading: "Nuestros Cinco Hogares de Veteranos de Illinois",
        homesBadge: "Directorio Oficial illinois.gov",
        faqHeading: "Documentos Necesarios y Capacidad de Pago (95 IAC Parte 108)",
        faqBadge: "Guía Pública de Admisiones",
        vaTitle: "¿Necesita ayuda con admisiones?",
        vaPill: "Guía Pública · Español",
        vaSub: "Asistente de Voz para Familias · Español e Inglés · 9:00 PM",
        statusReady: "Listo · Haga una pregunta en español o inglés sobre admisiones y documentos en LaSalle.",
        playCarmen: "▶ Escuchar la pregunta de Carmen (Español)",
        micBtn: "🎙️ Mantener para hablar",
        welcomeLabel: "Guía Pública de Hogares de Veteranos de Illinois",
        welcomeText:
          "Buenas noches. Soy la guía pública informativa de los Hogares de Veteranos de Illinois. Pregunte sobre elegibilidad, nuestros cinco hogares o documentos necesarios—en español o inglés. No se guardan datos personales ni médicos.",
        sourcePrefix: "Fuente: ",
      },
    };

    function setAssistantLanguage(lang, autoSwitched = false) {
      assistantLang = lang;
      const copy = PORTAL_COPY[lang];
      const titleEl = document.getElementById("m1-va-title");
      const pillEl = document.getElementById("m1-va-lang-pill");
      const subEl = document.getElementById("m1-va-sub");
      if (titleEl) titleEl.textContent = copy.vaTitle;
      if (pillEl) {
        pillEl.className = `pill ${autoSwitched ? "pill-green" : "pill-blue"}`;
        pillEl.textContent = autoSwitched ? "Switched to Español" : copy.vaPill;
      }
      if (subEl) subEl.textContent = copy.vaSub;
    }

    function renderPortalLanguage(lang) {
      portalLang = lang;
      const copy = PORTAL_COPY[lang];
      document.getElementById("m1-lang-en")?.classList.toggle("active", lang === "en");
      document.getElementById("m1-lang-es")?.classList.toggle("active", lang === "es");

      document.getElementById("m1-hero-pill").textContent = copy.heroPill;
      document.getElementById("m1-hero-title").textContent = copy.heroTitle;
      document.getElementById("m1-hero-sub").textContent = copy.heroSub;
      document.getElementById("m1-contact-name").textContent = copy.contactName;
      document.getElementById("m1-contact-phone").textContent = copy.contactPhone;
      document.getElementById("m1-homes-heading").textContent = copy.homesHeading;
      document.getElementById("m1-homes-badge").textContent = copy.homesBadge;
      document.getElementById("m1-faq-heading").textContent = copy.faqHeading;
      document.getElementById("m1-faq-badge").textContent = copy.faqBadge;
      document.getElementById("m1-play-carmen-btn").textContent = copy.playCarmen;
      document.getElementById("m1-mic-btn").textContent = copy.micBtn;
      document.getElementById("m1-status").textContent = copy.statusReady;
      const welLabel = document.getElementById("m1-welcome-label");
      const welText = document.getElementById("m1-welcome-text");
      if (welLabel) welLabel.textContent = copy.welcomeLabel;
      if (welText) welText.textContent = copy.welcomeText;

      setAssistantLanguage(lang, false);

      const entries = faqPayload?.entries || [];
      const homesEntry = entries.find((e) => e.id === "five_homes_directory");
      const homesGrid = document.getElementById("m1-homes-grid");
      if (homesGrid && homesEntry?.homes) {
        const frag = document.createDocumentFragment();
        homesEntry.homes.forEach((h) => {
          const card = makeEl("div", "home-mini-card");
          card.appendChild(makeEl("strong", "", lang === "es" && h.name_es ? h.name_es : h.name));
          card.appendChild(makeEl("div", "muted", lang === "es" && h.focus_es ? h.focus_es : h.focus));
          frag.appendChild(card);
        });
        homesGrid.replaceChildren(frag);
      }

      const faqMount = document.getElementById("m1-faq-cards");
      if (faqMount) {
        const frag = document.createDocumentFragment();
        entries
          .filter((e) => e.id !== "five_homes_directory")
          .forEach((entry) => {
            const box = makeEl("div", "emar-item");
            box.appendChild(makeEl("strong", "", lang === "es" && entry.topic_es ? entry.topic_es : entry.topic));
            const summary = lang === "es" && entry.summary_es ? entry.summary_es : entry.summary_en;
            if (summary) {
              box.appendChild(makeEl("div", "muted", summary));
            }
            const checklist = lang === "es" && entry.checklist_es ? entry.checklist_es : entry.checklist_en;
            if (checklist) {
              const ul = document.createElement("ul");
              ul.style.margin = "8px 0 4px 18px";
              ul.style.fontSize = "13.5px";
              checklist.forEach((item) => ul.appendChild(makeEl("li", "", item)));
              box.appendChild(ul);
            }
            if (entry.source_url) {
              const link = document.createElement("a");
              link.href = entry.source_url;
              link.target = "_blank";
              link.rel = "noopener noreferrer";
              link.style.fontSize = "12px";
              link.style.color = "#1a73e8";
              link.textContent = `${copy.sourcePrefix}${entry.source_url}`;
              box.appendChild(link);
            }
            frag.appendChild(box);
          });
        faqMount.replaceChildren(frag);
      }
    }

    document.getElementById("m1-lang-en")?.addEventListener("click", () => renderPortalLanguage("en"));
    document.getElementById("m1-lang-es")?.addEventListener("click", () => renderPortalLanguage("es"));

    const resp = await fetch("/api/moment01/faq");
    if (resp.ok) {
      const data = await resp.json();
      faqPayload = data.faq || null;
      renderPortalLanguage("en");
    }

    function looksSpanish(text) {
      return /[áéíóúñ¿¡]|\b(hola|buenas|esposo|veterano|documentos|cómo|necesitamos|gracias|ayuda|hogar)\b/i.test(
        text || ""
      );
    }

    function openFamilyGuideWs(onReady) {
      closeLiveWs();
      const proto = location.protocol === "https:" ? "wss" : "ws";
      const statusEl = document.getElementById("m1-status");
      const pulse = document.getElementById("m1-pulse");
      const endBtn = document.getElementById("m1-end-btn");
      let activeAgentBody = null;
      let activeUserBody = null;

      liveWs = new WebSocket(`${proto}://${location.host}/ws/live/family`);
      statusEl.textContent = "Connecting to public admissions voice guide...";

      liveWs.onmessage = (ev) => {
        const msg = JSON.parse(ev.data);
        if (msg.type === "session_ready") {
          pulse.className = "pulse-dot live";
          statusEl.textContent = "Connected · Speak in English or Spanish (no personal records stored)";
          endBtn.style.display = "inline-flex";
          if (onReady) onReady(liveWs);
        } else if (msg.type === "input_transcript") {
          if (looksSpanish(msg.text) && assistantLang !== "es") {
            setAssistantLanguage("es", portalLang === "en");
          }
          if (!activeUserBody) {
            const callerLbl = assistantLang === "es" ? "Carmen Delgado (Español)" : "Family Caller";
            activeUserBody = appendChatBubble("m1-chat-feed", "user", callerLbl, msg.text);
          } else {
            activeUserBody.textContent += msg.text;
          }
        } else if (msg.type === "output_transcript") {
          pulse.className = "pulse-dot speaking";
          if (looksSpanish(msg.text) && assistantLang !== "es") {
            setAssistantLanguage("es", portalLang === "en");
          }
          activeUserBody = null;
          if (!activeAgentBody) {
            const guideLbl =
              assistantLang === "es"
                ? "Guía Pública IDVA (Español)"
                : "Illinois Veterans' Homes Public Guide";
            activeAgentBody = appendChatBubble("m1-chat-feed", "agent", guideLbl, msg.text);
          } else {
            activeAgentBody.textContent += msg.text;
          }
        } else if (msg.type === "audio_chunk" && msg.pcm_b64) {
          pulse.className = "pulse-dot speaking";
          window.IDVAAudio.playPcm24kBase64(msg.pcm_b64);
        } else if (msg.type === "turn_complete") {
          pulse.className = "pulse-dot live";
          activeAgentBody = null;
          activeUserBody = null;
          statusEl.textContent =
            assistantLang === "es"
              ? "Respuesta completada · Puede hacer otra pregunta o pasar a Admisiones."
              : "Guide finished speaking · Ask another question or continue to Morning Admissions.";
        } else if (msg.type === "error") {
          pulse.className = "pulse-dot";
          statusEl.textContent = `Notice: ${msg.message}`;
          appendChatBubble("m1-chat-feed", "agent", "System Notice", msg.message);
        }
      };

      liveWs.onclose = () => {
        pulse.className = "pulse-dot";
        endBtn.style.display = "none";
      };
    }

    document.getElementById("m1-play-carmen-btn")?.addEventListener("click", () => {
      const statusEl = document.getElementById("m1-status");
      openFamilyGuideWs(async (ws) => {
        setAssistantLanguage("es", portalLang === "en");
        statusEl.textContent = "Carmen is asking in Spanish — switching assistant seamlessly to Español...";
        appendChatBubble(
          "m1-chat-feed",
          "user",
          "Carmen Delgado (Streator, IL · 9:00 PM · Español)",
          "Buenas noches. Mi esposo Ray es veterano de Vietnam y necesita cuidado de memoria en el hogar de veteranos de LaSalle. ¿Cómo aplicamos para LaSalle y qué documentos necesitamos reunir mañana?"
        );
        try {
          await window.IDVAAudio.playAndStreamWavToWs("/api/assets/fixtures/carmen_9pm_question_es.wav", ws);
          statusEl.textContent = "Replying aloud in Spanish...";
        } catch (err) {
          statusEl.textContent = `Audio stream notice: ${err.message}`;
        }
      });
    });

    const micBtn = document.getElementById("m1-mic-btn");
    let m1PttHeld = false;
    const onM1Press = () => {
      m1PttHeld = true;
      if (!liveWs || liveWs.readyState !== WebSocket.OPEN) {
        openFamilyGuideWs(async (ws) => {
          if (!m1PttHeld) return; // Released before session_ready
          try {
            await window.IDVAAudio.startPttCapture((b64) => {
              if (ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({ type: "audio_chunk", pcm_b64: b64 }));
              }
            });
            if (!m1PttHeld) {
              window.IDVAAudio.stopCapture();
              return;
            }
            window.IDVAAudio.setPttActive(true);
            document.getElementById("m1-status").textContent = "Listening live (English or Spanish)... release button when done.";
          } catch (err) {
            document.getElementById("m1-status").textContent = `Microphone error: ${err.message}`;
          }
        });
      } else {
        window.IDVAAudio.setPttActive(true);
        document.getElementById("m1-status").textContent = "Listening live (English or Spanish)... release button when done.";
      }
    };
    const onM1Release = () => {
      if (!m1PttHeld) return;
      m1PttHeld = false;
      window.IDVAAudio.setPttActive(false);
      if (liveWs && liveWs.readyState === WebSocket.OPEN) {
        liveWs.send(JSON.stringify({ type: "audio_end" }));
        document.getElementById("m1-status").textContent = "Preparing voice reply...";
      }
    };
    micBtn?.addEventListener("pointerdown", onM1Press);
    micBtn?.addEventListener("pointerup", onM1Release);
    micBtn?.addEventListener("pointerleave", onM1Release);
    micBtn?.addEventListener("pointercancel", onM1Release);

    document.getElementById("m1-end-btn")?.addEventListener("click", () => {
      closeLiveWs();
      document.getElementById("m1-status").textContent = "Call ended · Zero audio or personal records stored.";
    });
  }

  // =========================================================================
  // MOMENT 02: Morning Admissions Workbench + Know Me Card
  // =========================================================================
  function switchFaxPage(pageKey) {
    document.querySelectorAll(".doc-tab").forEach((t) => {
      t.classList.toggle("active", t.dataset.faxpage === pageKey);
    });
    ["p1", "p2", "p3"].forEach((k) => {
      const el = document.getElementById(`fax-view-${k}`);
      if (el) el.style.display = k === pageKey ? "block" : "none";
    });
  }

  function syncMoment2FromState() {
    if (!appState?.overlay) return;
    const ov = appState.overlay;
    const medPill = document.getElementById("m2-med-status-pill");
    const confirmBtn = document.getElementById("m2-confirm-med-btn");
    if (medPill && confirmBtn) {
      if (ov.intake_med_confirmed) {
        medPill.className = "pill pill-green";
        medPill.textContent = "Verified by Sarah M., RN";
        confirmBtn.disabled = true;
        confirmBtn.textContent = "✓ Carvedilol 12.5 mg PO BID Confirmed";
      } else {
        medPill.className = "pill pill-amber";
        medPill.textContent = "Verify Against Original Scan";
        confirmBtn.disabled = false;
        confirmBtn.textContent = "✓ Confirm Carvedilol 12.5 mg PO BID Against Scan";
      }
    }

    const revBtn = document.getElementById("m2-approve-rev-btn");
    const famBtn = document.getElementById("m2-approve-fam-btn");
    const kmStatus = document.getElementById("m2-knowme-status");
    if (revBtn) {
      revBtn.disabled = Boolean(ov.know_me_reviewer_approved);
      revBtn.textContent = ov.know_me_reviewer_approved
        ? "✓ Bilingual Reviewer Approved"
        : "Approve as Bilingual Reviewer";
    }
    if (famBtn) {
      famBtn.disabled = Boolean(ov.know_me_family_approved);
      famBtn.textContent = ov.know_me_family_approved
        ? "✓ Carmen (Family) Approved"
        : "Record Carmen (Family) Approval";
    }
    if (kmStatus) {
      kmStatus.textContent =
        ov.know_me_reviewer_approved && ov.know_me_family_approved
          ? "Posted to Ray Delgado's Room 214 bedside care banner (both human approvals verified)."
          : "Both bilingual reviewer and family (Carmen) approvals are required before posting.";
    }
  }

  async function runMoment2LiveScan() {
    const detailEl = document.getElementById("m2-flag-detail");
    const decEl = document.getElementById("m2-decisions-line");
    detailEl.textContent = "Scanning Pages 1–2, masking SSN on Page 1, and checking medication doses beside the original fax...";
    decEl.textContent = "";

    try {
      const resp = await fetch("/api/a2ui/care?view=intake");
      const data = await safeJson(resp);
      if (!resp.ok) {
        detailEl.textContent = `Intake scan error (${resp.status}): ${data.detail || resp.statusText}`;
        return;
      }

      if (data.assets) {
        if (data.assets.crop_url) document.getElementById("m2-crop-img").src = data.assets.crop_url;
        const p1Img = document.getElementById("m2-p1-img");
        const p1Ph = document.getElementById("m2-p1-placeholder");
        if (data.assets.page_1_redacted_url) {
          p1Img.src = data.assets.page_1_redacted_url;
          p1Img.style.display = "inline-block";
          if (p1Ph) p1Ph.style.display = "none";
        } else {
          p1Img.style.display = "none";
          if (p1Ph) {
            p1Ph.style.display = "block";
            p1Ph.textContent = "Redacted Page 1 image not yet available (unredacted SSN is never displayed under a redacted label).";
          }
        }
        if (data.assets.page_2_url) document.getElementById("m2-p2-img").src = data.assets.page_2_url;
        if (data.assets.polst_url) document.getElementById("m2-p3-img").src = data.assets.polst_url;
      }

      if (data.carvedilol_flag) {
        const f = data.carvedilol_flag;
        detailEl.textContent =
          `HOLD FOR RN/PHARMACIST VERIFICATION: Smudged dosage read "${f.extracted_dose_text}". ` +
          `${(f.reasons || []).join(" · ")}`;
      } else {
        detailEl.textContent = "Inspect the cropped Page 2 fax scan above and verify the dose directly.";
      }

      if (data.decisions?.scores) {
        decEl.textContent =
          "Admissions Safety Review: Smudged Carvedilol dose flagged for mandatory clinician confirmation · Page 3 POLST kept scan-only.";
      }
      await refreshState();
    } catch (err) {
      detailEl.textContent = `Intake scan failed: ${err.message}`;
    }
  }

  async function sendMoment2QuickAction(eventName) {
    const statusEl = document.getElementById("m2-knowme-status");
    try {
      const resp = await fetch("/api/moment02/quick-action", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ agent: "care", event_name: eventName, context: {} }),
      });
      const data = await safeJson(resp);
      if (!resp.ok) {
        if (statusEl) statusEl.textContent = `Action failed (${resp.status}): ${data.detail || resp.statusText}`;
        return;
      }
      await refreshState();
    } catch (err) {
      if (statusEl) statusEl.textContent = `Action error: ${err.message}`;
    }
  }

  function initMoment2() {
    document.querySelectorAll(".doc-tab").forEach((t) => {
      t.addEventListener("click", () => switchFaxPage(t.dataset.faxpage));
    });
    document.getElementById("m2-open-polst-btn")?.addEventListener("click", () => switchFaxPage("p3"));
    document.getElementById("m2-scan-btn")?.addEventListener("click", runMoment2LiveScan);
    document.getElementById("m2-run-live-btn")?.addEventListener("click", runMoment2LiveScan);
    document.getElementById("m2-confirm-med-btn")?.addEventListener("click", () => sendMoment2QuickAction("confirm_carvedilol_dose"));
    document.getElementById("m2-approve-rev-btn")?.addEventListener("click", () => sendMoment2QuickAction("approve_know_me_reviewer"));
    document.getElementById("m2-approve-fam-btn")?.addEventListener("click", () => sendMoment2QuickAction("approve_know_me_family"));

    const playStory = () => {
      const box = document.getElementById("m2-translate-box");
      box.style.display = "block";
      box.textContent = "Connecting live Spanish → English translation (standard voice, no voice cloning)...";
      closeLiveWs();
      const proto = location.protocol === "https:" ? "wss" : "ws";
      liveWs = new WebSocket(`${proto}://${location.host}/ws/translate?target_lang=en`);
      let translated = "";
      liveWs.onmessage = async (ev) => {
        const msg = JSON.parse(ev.data);
        if (msg.type === "session_ready") {
          box.textContent = "Playing Carmen's Spanish story and translating live into English...";
          try {
            await window.IDVAAudio.playAndStreamWavToWs("/api/assets/fixtures/carmen_know_me_story_es.wav", liveWs);
          } catch (err) {
            box.textContent = `Audio notice: ${err.message}`;
          }
        } else if (msg.type === "output_transcript") {
          translated += msg.text;
          box.textContent = `English Translation: "${translated.trim()}"`;
        } else if (msg.type === "audio_chunk" && msg.pcm_b64) {
          window.IDVAAudio.playPcm24kBase64(msg.pcm_b64);
        } else if (msg.type === "error") {
          box.textContent = `Notice: ${msg.message}`;
        }
      };
    };
    document.getElementById("m2-play-knowme-btn")?.addEventListener("click", playStory);
    document.getElementById("m2-play-story-btn")?.addEventListener("click", playStory);
  }

  // =========================================================================
  // MOMENT 03: Bedside Voice Charting (Cloud STT V2 medical_dictation + Gate)
  // =========================================================================
  async function draftSbarFromTranscript(transcriptText) {
    const statusEl = document.getElementById("m3-status");
    const trCard = document.getElementById("m3-transcript-card");
    const conflictBanner = document.getElementById("m3-conflict-banner");

    trCard.style.display = "block";
    trCard.textContent = `Bedside Clinical Transcript: "${transcriptText}"`;
    statusEl.textContent = "Cross-checking dictation against Ray's 24-hour eMAR & orthostatic vitals...";

    try {
      const resp = await fetch("/api/moment03/draft-sbar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ transcript_text: transcriptText }),
      });
      const data = await safeJson(resp);
      if (!resp.ok) {
        statusEl.textContent = `Draft error (${resp.status}): ${data.detail || resp.statusText}`;
        return;
      }

      document.getElementById("m3-sb-box").value =
        `SITUATION:\n${data.draft.situation}\n\nBACKGROUND:\n${data.draft.background}`;

      if (data.conflict.conflict_detected) {
        conflictBanner.style.display = "block";
        conflictBanner.textContent = `⚠️ CLINICAL SAFETY CONFLICT CAUGHT: ${data.conflict.conflict_banner}`;
      } else {
        conflictBanner.style.display = "none";
      }
      statusEl.textContent = "SBAR Situation & Background ready. Enter RN Assessment, Recommendation, and Provider Notification to sign.";
      await refreshState();
    } catch (err) {
      statusEl.textContent = `Draft request failed: ${err.message}`;
    }
  }

  function initMoment3() {
    let lastTranscript = "";

    document.getElementById("m3-play-rn-btn")?.addEventListener("click", async () => {
      const statusEl = document.getElementById("m3-status");
      statusEl.textContent = "Playing Sarah's evening bedside check and transcribing clinical dictation...";
      try {
        // Play realistic audio aloud for the room AND post real clip to live Cloud STT V2
        const audioPlay = window.IDVAAudio.playWavUrl("/api/assets/fixtures/rn_bedside_dictation_18s.wav");
        const sttFetch = fetch("/api/moment03/transcribe?use_sample_clip=true", { method: "POST" });
        const [, resp] = await Promise.all([audioPlay, sttFetch]);
        const data = await resp.json();
        if (!resp.ok) {
          statusEl.textContent = `Voice dictation notice (${resp.status}): ${data.message || data.detail}`;
          return;
        }
        lastTranscript = data.transcript || "";
        await draftSbarFromTranscript(lastTranscript);
      } catch (err) {
        statusEl.textContent = `Voice dictation notice: ${err.message}`;
      }
    });

    document.getElementById("m3-mic-rn-btn")?.addEventListener("click", async () => {
      const statusEl = document.getElementById("m3-status");
      statusEl.textContent = "Listening to bedside dictation (6 seconds)...";
      try {
        const blob = await window.IDVAAudio.recordOneShotPcm16(6000);
        const form = new FormData();
        form.append("audio", blob, "bedside_16khz.pcm");
        statusEl.textContent = "Transcribing clinical dictation...";
        const resp = await fetch("/api/moment03/transcribe", { method: "POST", body: form });
        const data = await resp.json();
        if (!resp.ok) {
          statusEl.textContent = `Voice dictation notice (${resp.status}): ${data.message || data.detail}`;
          return;
        }
        lastTranscript = data.transcript || "";
        await draftSbarFromTranscript(lastTranscript);
      } catch (err) {
        statusEl.textContent = `Microphone error: ${err.message}`;
      }
    });

    document.getElementById("m3-prefill-rn-btn")?.addEventListener("click", () => {
      document.getElementById("m3-assessment").value =
        "High acute fall risk secondary to first-dose Tamsulosin 0.4 mg (17:45) and 19:30 orthostatic BP drop (-34 mmHg) with unsteady gait walking to restroom.";
      document.getElementById("m3-recommendation").value =
        "Assisted toileting & bed-exit alarm activated; repeat orthostatic vitals q2h; notified on-call MD to review next Tamsulosin dose.";
      document.getElementById("m3-provider-name").value = "Dr. M. Patel (On-Call MD)";
      document.getElementById("m3-provider-time").value = "20:36 CST";
      document.getElementById("m3-ack-chk").checked = true;
    });

    document.getElementById("m3-sign-btn")?.addEventListener("click", async () => {
      const errBox = document.getElementById("m3-sign-error");
      const okBox = document.getElementById("m3-sign-ok");
      errBox.style.display = "none";
      okBox.style.display = "none";

      const resp = await fetch("/api/moment03/sign-sbar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          rn_assessment: document.getElementById("m3-assessment").value,
          rn_recommendation: document.getElementById("m3-recommendation").value,
          provider_notified_name: document.getElementById("m3-provider-name").value,
          provider_notified_time: document.getElementById("m3-provider-time").value,
          conflict_acknowledged: document.getElementById("m3-ack-chk").checked,
          draft_text: document.getElementById("m3-sb-box").value,
          transcript_text: lastTranscript || document.getElementById("m3-sb-box").value,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        const errs = data.detail?.errors || [data.detail || "Sign-off blocked by clinical safety gate."];
        errBox.style.display = "block";
        errBox.textContent = `SIGN-OFF BLOCKED BY SAFETY GATE:\n• ${errs.join("\n• ")}`;
        return;
      }
      okBox.style.display = "block";
      okBox.textContent = `✓ Evening SBAR signed & filed to Ray's chart. Federal VA Survey Binder updated: ${data.survey_binder.status_headline}`;
      await refreshState();
    });
  }

  // =========================================================================
  // MOMENT 04: Day 28 Weight Watch & Bilingual Softphone (gemini-4-live-translate)
  // =========================================================================
  async function loadMoment4Weight() {
    const chartMount = document.getElementById("m4-chart-frame");
    try {
      const resp = await fetch("/api/a2ui/care?view=weight");
      const data = await safeJson(resp);
      if (!resp.ok) {
        if (chartMount) chartMount.textContent = `Weight trend error (${resp.status}): ${data.detail || resp.statusText}`;
        return;
      }
      if (chartMount && data.weight_svg) {
        chartMount.replaceChildren(makeSvgImg(data.weight_svg, "Ray Delgado 28-Day Weight Trend"));
      }
      const actionsEl = document.getElementById("m4-actions-list");
      if (actionsEl && data.weight_alert?.recommended_actions) {
        const ul = document.createElement("ul");
        ul.style.margin = "4px 0 0 18px";
        ul.style.fontSize = "13.5px";
        data.weight_alert.recommended_actions.forEach((a) => ul.appendChild(makeEl("li", "", a)));
        actionsEl.replaceChildren(ul);
      }
    } catch (err) {
      if (chartMount) chartMount.textContent = `Weight trend load failed: ${err.message}`;
    }
  }

  function initMoment4() {
    function openTranslateLeg(targetLang, onReady) {
      closeLiveWs();
      const proto = location.protocol === "https:" ? "wss" : "ws";
      const statusEl = document.getElementById("m4-status");
      const badge = document.getElementById("m4-call-badge");
      const pulse = document.getElementById("m4-pulse");
      const endBtn = document.getElementById("m4-end-call-btn");
      let activeOutBody = null;

      liveWs = new WebSocket(`${proto}://${location.host}/ws/translate?target_lang=${encodeURIComponent(targetLang)}`);
      statusEl.textContent = "Connecting live bilingual call bridge...";

      liveWs.onmessage = (ev) => {
        const msg = JSON.parse(ev.data);
        if (msg.type === "session_ready") {
          pulse.className = "pulse-dot live";
          badge.textContent = "Call Connected · Live Translation";
          statusEl.textContent = "Connected · Live EN ↔ ES translation active (standard voices, no voice cloning)";
          endBtn.style.display = "inline-flex";
          if (onReady) onReady(liveWs, msg.pinned_voice);
        } else if (msg.type === "output_transcript") {
          pulse.className = "pulse-dot speaking";
          const lbl = targetLang === "es" ? "To Carmen (Español)" : "To Nurse Sarah (English)";
          if (!activeOutBody) {
            activeOutBody = appendChatBubble("m4-chat-feed", "agent", lbl, msg.text);
          } else {
            activeOutBody.textContent += msg.text;
          }
        } else if (msg.type === "audio_chunk" && msg.pcm_b64) {
          pulse.className = "pulse-dot speaking";
          window.IDVAAudio.playPcm24kBase64(msg.pcm_b64);
        } else if (msg.type === "turn_complete") {
          pulse.className = "pulse-dot live";
          activeOutBody = null;
          statusEl.textContent = "Translation complete · Ready for next turn or file family call note.";
        } else if (msg.type === "error") {
          pulse.className = "pulse-dot";
          statusEl.textContent = `Notice: ${msg.message}`;
          appendChatBubble("m4-chat-feed", "agent", "System Notice", msg.message);
        }
      };

      liveWs.onclose = () => {
        pulse.className = "pulse-dot";
        badge.textContent = "Ready to Call";
        endBtn.style.display = "none";
      };
    }

    document.getElementById("m4-play-nurse-btn")?.addEventListener("click", () => {
      openTranslateLeg("es", async (ws) => {
        appendChatBubble(
          "m4-chat-feed",
          "user",
          "Nurse Sarah (English)",
          "Hello Carmen, this is Sarah calling from the LaSalle Veterans' Home. Ray is comfortable and resting nicely this evening, and our aide noticed his weight drifted down about five percent this month. We confirmed the weight and looped in our dietitian, and wanted to check on his favorite meals from home."
        );
        try {
          await window.IDVAAudio.playAndStreamWavToWs("/api/assets/fixtures/nurse_call_carmen_en.wav", ws);
        } catch (err) {
          document.getElementById("m4-status").textContent = `Audio notice: ${err.message}`;
        }
      });
    });

    document.getElementById("m4-play-carmen-btn")?.addEventListener("click", () => {
      openTranslateLeg("en", async (ws) => {
        appendChatBubble(
          "m4-chat-feed",
          "user",
          "Carmen Delgado (Español)",
          "Muchas gracias por llamarme, Sarah. Eso me tranquiliza mucho. A Ray siempre le abre el apetito la sopa de pollo calientita y su café negro por la mañana. Mañana paso a visitarlo después del mediodía."
        );
        try {
          await window.IDVAAudio.playAndStreamWavToWs("/api/assets/fixtures/carmen_call_reply_es.wav", ws);
        } catch (err) {
          document.getElementById("m4-status").textContent = `Audio notice: ${err.message}`;
        }
      });
    });

    function bindLiveMic(btnId, targetLang) {
      const btn = document.getElementById(btnId);
      let held = false;
      const onDown = () => {
        held = true;
        openTranslateLeg(targetLang, async (ws) => {
          if (!held) return;
          try {
            await window.IDVAAudio.startPttCapture((b64) => {
              if (ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({ type: "audio_chunk", pcm_b64: b64 }));
              }
            });
            if (!held) {
              window.IDVAAudio.stopCapture();
              return;
            }
            window.IDVAAudio.setPttActive(true);
            document.getElementById("m4-status").textContent = `Listening live (target ${targetLang.toUpperCase()})... release when finished.`;
          } catch (err) {
            document.getElementById("m4-status").textContent = `Mic error: ${err.message}`;
          }
        });
      };
      const onUp = () => {
        if (!held) return;
        held = false;
        window.IDVAAudio.setPttActive(false);
        if (liveWs && liveWs.readyState === WebSocket.OPEN) {
          liveWs.send(JSON.stringify({ type: "audio_end" }));
        }
      };
      btn?.addEventListener("pointerdown", onDown);
      btn?.addEventListener("pointerup", onUp);
      btn?.addEventListener("pointerleave", onUp);
      btn?.addEventListener("pointercancel", onUp);
    }
    bindLiveMic("m4-mic-es-btn", "es");
    bindLiveMic("m4-mic-en-btn", "en");

    document.getElementById("m4-end-call-btn")?.addEventListener("click", () => {
      closeLiveWs();
      document.getElementById("m4-status").textContent = "Call ended cleanly.";
    });

    document.getElementById("m4-log-call-btn")?.addEventListener("click", async () => {
      const ok = document.getElementById("m4-log-ok");
      try {
        const resp = await fetch("/api/moment04/log-call", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({}),
        });
        const data = await safeJson(resp);
        if (!resp.ok) {
          ok.className = "alert-banner danger";
          ok.style.display = "block";
          ok.textContent = `Call note save failed (${resp.status}): ${data.detail || resp.statusText}`;
          return;
        }
        ok.className = "alert-banner success";
        ok.style.display = "block";
        ok.textContent = `✓ Bilingual wellness call note filed. Federal VA Survey Binder updated: ${data.survey_binder.status_headline}`;
        await refreshState();
      } catch (err) {
        ok.className = "alert-banner danger";
        ok.style.display = "block";
        ok.textContent = `Call note save error: ${err.message}`;
      }
    });
  }

  // =========================================================================
  // MOMENT 05: VA Federal Survey Readiness Binder (DON Office)
  // =========================================================================
  async function loadMoment5Binder(compareSops = false) {
    const decNote = document.getElementById("m5-decisions-note");
    try {
      const resp = await fetch(`/api/a2ui/care?view=binder&compare_sops=${compareSops ? "true" : "false"}`);
      const data = await safeJson(resp);
      if (!resp.ok) {
        if (decNote) decNote.textContent = `Survey binder error (${resp.status}): ${data.detail || resp.statusText}`;
        return;
      }
      const b = data.binder;
      if (!b) return;

      const pill = document.getElementById("m5-count-pill");
      const fill = document.getElementById("m5-progress-fill");
      pill.textContent = b.status_headline;
      fill.style.width = `${Math.round((b.located_count / b.total_items) * 100)}%`;

    if (data.decisions?.scores) {
      decNote.textContent =
        "Survey Readiness Check: Pending clinician and IDT sign-offs clearly separated from located chart evidence — human verification required.";
    } else {
      decNote.textContent = "11-item federal VA survey ledger active — clinician review required.";
    }

    const locFrag = document.createDocumentFragment();
    const pendFrag = document.createDocumentFragment();

    (b.items || []).forEach((it) => {
      const row = makeEl("div", `binder-row ${it.status === "LOCATED" && it.is_live_session_item ? "live-win" : ""}`);
      const left = makeEl("div");
      left.appendChild(makeEl("strong", "", `${it.cfr} — ${it.title}`));
      left.appendChild(makeEl("div", "muted", it.source));
      const badge = makeEl(
        "span",
        `pill ${it.status === "LOCATED" ? "pill-green" : "pill-amber"}`,
        it.status === "LOCATED" ? (it.is_live_session_item ? "✓ LOCATED TODAY" : "✓ LOCATED") : "PENDING"
      );
      row.append(left, badge);
      if (it.status === "LOCATED") locFrag.appendChild(row);
      else pendFrag.appendChild(row);
    });

    document.getElementById("m5-located-list").replaceChildren(locFrag);
    document.getElementById("m5-pending-list").replaceChildren(pendFrag);

    const polCard = document.getElementById("m5-policy-card");
    const polBody = document.getElementById("m5-policy-body");
    if (data.policy_comparison) {
      polCard.style.display = "block";
      const pc = data.policy_comparison;
      const frag = document.createDocumentFragment();
      frag.appendChild(makeEl("p", "", `LaSalle (${pc.lasalle_sop.document_id}): ${pc.lasalle_sop.excerpt}`));
      frag.appendChild(makeEl("p", "", `Manteno (${pc.manteno_sop.document_id}): ${pc.manteno_sop.excerpt}`));
      frag.appendChild(
        makeEl(
          "strong",
          "",
          "Key Operational Delta: LaSalle integrates the resident's 'Know Me' dignity card, orthostatic/pain rule-out, and 24-hour family outreach before any PRN behavioral medication."
        )
      );
      polBody.replaceChildren(frag);
    } else {
      polCard.style.display = "none";
    }
    await refreshState();
    } catch (err) {
      if (decNote) decNote.textContent = `Survey binder load failed: ${err.message}`;
    }
  }

  function initMoment5() {
    document.getElementById("m5-refresh-btn")?.addEventListener("click", () => loadMoment5Binder(false));
    document.getElementById("m5-compare-btn")?.addEventListener("click", () => loadMoment5Binder(true));
  }

  // =========================================================================
  // MOMENT 06: Five-Home Executive Command (Role Simulator + § 51.41)
  // =========================================================================
  async function loadMoment6Executive(actionEvent = null) {
    const rbacEl = document.getElementById("m6-rbac-banner");
    try {
      let resp;
      if (actionEvent) {
        resp = await fetch("/api/a2ui/action", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            agent: "executive",
            event_name: actionEvent.name,
            context: actionEvent.context || {},
            role: execRole,
            home_filter: execHome,
          }),
        });
      } else {
        resp = await fetch(
          `/api/a2ui/executive?role=${encodeURIComponent(execRole)}&home_filter=${encodeURIComponent(execHome)}`
        );
      }
      const data = await safeJson(resp);
      if (!resp.ok) {
        if (rbacEl) rbacEl.textContent = `Executive view error (${resp.status}): ${data.detail || resp.statusText}`;
        return;
      }
    execRole = data.role || execRole;
    execHome = data.home_filter || execHome;

    document.querySelectorAll(".role-seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.role === execRole);
    });
    const sel = document.getElementById("m6-home-select");
    if (sel) sel.value = execHome;

    document.getElementById("m6-rbac-banner").textContent = data.rbac?.banner_text || "";

    const homes = data.homes || [];
    const occ = homes.reduce((s, h) => s + h.current_occupied, 0);
    const cap = homes.reduce((s, h) => s + h.recognized_capacity, 0);
    const pct = cap ? ((occ / cap) * 100).toFixed(1) : "0.0";
    const openShifts = homes.reduce((s, h) => s + h.open_shifts_14d, 0);
    const vaForms = homes.reduce((s, h) => s + h.va_forms_pending_day10, 0);
    const alerts5141 = homes.reduce((s, h) => s + h.pending_5141_count, 0);

    document.getElementById("m6-kpi-census").textContent = `${occ} / ${cap} (${pct}%)`;
    document.getElementById("m6-kpi-forms").textContent = `${vaForms} pending`;
    document.getElementById("m6-kpi-shifts").textContent = `${openShifts} shifts`;
    document.getElementById("m6-kpi-5141").textContent = alerts5141 === 0 ? "0 pending ✓" : `${alerts5141} urgent`;

    if (data.occupancy_svg) {
      document.getElementById("m6-occ-chart").replaceChildren(
        makeSvgImg(data.occupancy_svg, "Five-Home Occupancy vs 90% Federal Per-Diem Floor")
      );
    }
    if (data.staffing_svg) {
      document.getElementById("m6-staff-chart").replaceChildren(
        makeSvgImg(data.staffing_svg, "14-Day Nursing & Aide Shift Coverage")
      );
    }

    const alert = data.benefit_alert || {};
    const paused = alert.billing_status === "PAUSED_NOTICE_QUEUED";
    const billPill = document.getElementById("m6-bill-pill");
    const billSum = document.getElementById("m6-bill-summary");
    const pauseBtn = document.getElementById("m6-pause-bill-btn");
    const rbacFoot = document.getElementById("m6-rbac-footer");

    billPill.className = `pill ${paused ? "pill-green" : "pill-amber"}`;
    billPill.textContent = paused ? "✓ Bill Paused · Spanish Notice Queued" : "Urgent · VA 70%+ Award";
    billSum.textContent =
      `${alert.resident_display_name || "Ray Delgado"} VA rating updated ${alert.prior_va_rating_pct || 30}% → ${alert.new_va_rating_pct || 70}%+ ` +
      `(effective ${alert.award_effective_date || "2027-01-01"}). Monthly family charge: $${Number(alert.monthly_family_charge_usd || 1480).toLocaleString("en-US", { minimumFractionDigits: 2 })}/mo. ` +
      (paused
        ? "Family maintenance charge paused under 38 CFR § 51.41; Spanish explanation letter queued for Business Office sign-off."
        : "Under 38 CFR § 51.41, pause Carmen Delgado's maintenance charge immediately and reconcile federal per diem.");

    const canPause = Boolean(data.rbac?.can_pause_family_bill);
    pauseBtn.disabled = paused;
    pauseBtn.className = `btn ${paused ? "" : canPause ? "btn-green" : "btn-primary"}`;
    pauseBtn.textContent = paused
      ? "✓ Carmen's Bill Paused · Spanish Notice Queued"
      : canPause
        ? "✓ Pause Carmen's Bill & Queue Spanish Notice for Review"
        : "🔒 Switch to Business Office Role to Pause Family Bill";

    rbacFoot.textContent =
      `Role Wall (${execRole}) — Allowed: ${(data.rbac?.allowed_views || []).join(", ")} | ` +
      `Blocked: ${(data.rbac?.blocked_views || []).join(", ")}`;
    await refreshState();
    } catch (err) {
      if (rbacEl) rbacEl.textContent = `Executive dashboard load failed: ${err.message}`;
    }
  }

  function initMoment6() {
    document.querySelectorAll(".role-seg-btn").forEach((b) => {
      b.addEventListener("click", () => {
        execRole = b.dataset.role;
        loadMoment6Executive({ name: "switch_role", context: { role: execRole } });
      });
    });
    document.getElementById("m6-home-select")?.addEventListener("change", (ev) => {
      execHome = ev.target.value;
      loadMoment6Executive({ name: "filter_home", context: { home: execHome } });
    });
    document.querySelectorAll("[data-exec-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [home, role] = btn.dataset.execPreset.split(":");
        execHome = home;
        execRole = role;
        loadMoment6Executive();
      });
    });
    document.getElementById("m6-pause-bill-btn")?.addEventListener("click", () => {
      if (execRole !== "BUSINESS_OFFICE") {
        execRole = "BUSINESS_OFFICE";
        loadMoment6Executive({ name: "switch_role", context: { role: "BUSINESS_OFFICE" } });
      } else {
        loadMoment6Executive({ name: "pause_carmen_bill", context: { role: "BUSINESS_OFFICE" } });
      }
    });
    document.getElementById("m6-restart-btn")?.addEventListener("click", async () => {
      await resetDemo();
      goToMoment("m1");
    });
  }

  // =========================================================================
  // PRESENTER DRAWER ACTIONS, RESET & KEYBOARD SHORTCUTS
  // =========================================================================
  async function resetDemo() {
    closeLiveWs();
    await fetch("/api/demo/reset", { method: "POST" });
    document.getElementById("m3-sign-ok").style.display = "none";
    document.getElementById("m3-sign-error").style.display = "none";
    document.getElementById("m3-conflict-banner").style.display = "none";
    document.getElementById("m3-transcript-card").style.display = "none";
    document.getElementById("m3-sb-box").value = "";
    document.getElementById("m3-assessment").value = "";
    document.getElementById("m3-recommendation").value = "";
    document.getElementById("m3-provider-name").value = "";
    document.getElementById("m3-provider-time").value = "";
    document.getElementById("m3-ack-chk").checked = false;
    document.getElementById("m4-log-ok").style.display = "none";
    await refreshState();
    if (activeMoment === "m5") loadMoment5Binder(false);
    if (activeMoment === "m6") loadMoment6Executive();
  }

  async function toggleMode() {
    if (!appState) return;
    const nextMode = appState.mode === "LIVE" ? "REPLAY" : "LIVE";
    await fetch("/api/demo/mode", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode: nextMode }),
    });
    await refreshState();
  }

  async function runGuardrailCheck() {
    const out = document.getElementById("pd-qa-output");
    const prompt = document.getElementById("pd-qa-prompt").value;
    out.textContent = "Running live Cloud DLP + Model Armor check...";
    try {
      const resp = await fetch("/api/guardrails/test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt }),
      });
      const data = await safeJson(resp);
      out.textContent = resp.ok
        ? JSON.stringify(data, null, 2)
        : `Guardrail check error (${resp.status}): ${data.detail || resp.statusText}`;
      await refreshState();
    } catch (err) {
      out.textContent = `Guardrail check failed: ${err.message}`;
    }
  }

  function init() {
    document.querySelectorAll(".step-btn").forEach((b) => {
      b.addEventListener("click", () => goToMoment(b.dataset.moment));
    });
    document.querySelectorAll("[data-goto]").forEach((b) => {
      b.addEventListener("click", () => goToMoment(b.dataset.goto));
    });
    document.getElementById("pd-mode-btn")?.addEventListener("click", toggleMode);
    document.getElementById("pd-reset-btn")?.addEventListener("click", resetDemo);
    document.getElementById("pd-qa-run-btn")?.addEventListener("click", runGuardrailCheck);

    document.addEventListener("keydown", (ev) => {
      const tag = (ev.target?.tagName || "").toLowerCase();
      if (tag === "input" || tag === "textarea" || tag === "select") return;
      if (ev.key >= "1" && ev.key <= "6") goToMoment(`m${ev.key}`);
      else if (ev.shiftKey && ev.key.toUpperCase() === "P") window.IDVAHud.toggle();
      else if (ev.shiftKey && ev.key.toUpperCase() === "T") window.IDVAHud.toggle();
      else if (ev.shiftKey && ev.key.toUpperCase() === "R") resetDemo();
    });

    window.IDVAHud.init();
    initMoment1();
    initMoment2();
    initMoment3();
    initMoment4();
    initMoment5();
    initMoment6();
    refreshState();
  }

  document.addEventListener("DOMContentLoaded", init);
  return { refreshState, goToMoment };
})();
