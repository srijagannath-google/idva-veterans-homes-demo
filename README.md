# Illinois Veterans' Homes — "Art of the Possible" Live Stage Demo

**100% Synthetic Data Only (Ray & Carmen Delgado, Streator, IL) · Zero Real PHI/PII**

This repository powers the 15-minute live stage story for the **Illinois Department of Veterans' Affairs (IDVA) Leadership Offsite (LaSalle, Illinois)**. It connects **Gemini Enterprise** (two custom A2A + A2UI v0.9 agents) with a **Cloudstyle 2.0 Voice Studio** hosting live voice, dedicated clinical speech-to-text, bilingual translation, and guardrail proofs.

---

## Architecture Overview

| Service | Entrypoint | Auth Boundary | Responsibilities |
| :--- | :--- | :--- | :--- |
| **`idva-a2a`** | `app.main_a2a:app` | Cloud Run IAM only (`roles/run.invoker` to `gcp-sa-discoveryengine`, **no IAP**) | Serves `/a2a/executive` (Moment 06 BI Dashboard + Role Simulator + `38 CFR § 51.41` bill pause) & `/a2a/care` (Moment 02 Intake/Know Me, Moment 04 Weight Watch, Moment 05 11-item VA Survey Binder) via A2UI v0.9 (`Canvas`, `VegaChart` / 2× PNG signed URLs). |
| **`idva-studio`** | `app.main_studio:app` | Cloud Run behind IAP (or local macOS/Linux `localhost:8095` preview) | Chronological 6-moment role-native UI: Moment 01 English-first Illinois Veterans' Homes Public Portal (`English \| Español` toggle + live `gemini-4-live` auto-switching into Spanish), Moment 02 Gemini Enterprise Admissions Workbench, Moment 03 EHR-style Bedside Nursing Tablet (Cloud STT V2 `medical_dictation`), Moment 04 Day 28 Weight Watch & EN ↔ ES Call (`gemini-4-live-translate` with pinned preset voices `Aoede`/`Kore`), Moment 05 DON 11-item VA Survey Binder, Moment 06 Five-Home Executive Command, plus hidden off-stage Presenter & CIO Drawer (`Shift+P` — `LIVE/REPLAY`, Model Armor + DLP Shield, live telemetry) and 1-Click Reset (`Shift+R`). |

### Clinical & Illinois Privacy Safeguards Enforced in Code

- **Page 3 POLST Isolation:** `pypdfium2` splits Pages 1–2 before OCR; Page 3 (`polst_original_scan.png`) is strictly unaltered image-only and is never sent to Document AI or Gemini.
- **Sequential Intake Pipeline:** `pypdfium2` (Pages 1–2) → Document AI OCR → Cloud DLP text + pixel redaction (`900-00-1234`) → `gemini-decision-1` advisory check (with deterministic OCR `< 0.85` / Carvedilol `> 50 mg` guard).
- **Dedicated Clinical Dictation:** Moment 03 exclusively calls Cloud Speech-to-Text V2 `medical_dictation` (`en-US`, `us-speech.googleapis.com`, data logging disabled) with deterministic 24-hour eMAR (`17:45` Tamsulosin) + orthostatic BP (`19:30` `136/82 → 102/64`) conflict detection, span-coverage omission guard, and hard RN sign-off gates.
- **Illinois BIPA / Zero Voiceprints:** Every `gemini-4-live-translate` session explicitly sets `speech_config` to pinned preset library voices (`Aoede` for ES, `Kore` for EN), disabling voice cloning in both directions.
- **Zero Silent Mocking:** Explicit `DEMO_MODE=LIVE` vs. `DEMO_MODE=REPLAY` toggle only; offline replay uses SHA-256 verified golden captures from `scripts/capture_live_golden.py` + local SQLite state (zero local Docker required).

---

## Quick Start — Local Offline Mode (macOS / Linux, Zero Docker)

```bash
git clone https://github.com/srijagannath-google/idva-veterans-homes-demo.git
cd idva-veterans-homes-demo

# 1. Generate synthetic 3-page fax PDF & isolated Page 3 POLST scan
uv run python fixtures/generate_fixtures.py

# 2. Seed local SQLite state anchored to DEMO_STORY_NOW (2027-01-13T20:30:00-06:00)
DEMO_MODE=REPLAY uv run python scripts/seed_data.py --offline-only

# 3. Run automated verification suite (rules, A2UI v0.9, API contracts, zero-mock audit)
uv run ruff check app fixtures scripts tests
uv run pytest -m "not live" -v

# 4. Launch local Voice Studio (http://localhost:8095)
DEMO_MODE=REPLAY uv run uvicorn app.main_studio:app --host 127.0.0.1 --port 8095
```

Use keys `1`–`6` to jump between Moments 1–6, `Shift+P` (or the top-right `⚙` icon) to open the off-stage Presenter & CIO Drawer (`LIVE/REPLAY`, Model Armor + DLP Shield, live model telemetry), and `Shift+R` for 1-click Reset.

---

## Live Cloud Activation Runbook (3 Steps Once Authenticated)

### Step 1: Authenticate `gcloud` & Create `.env`

```bash
gcloud auth login <YOUR_GCLOUD_ACCOUNT>
gcloud auth application-default login

cp .env.example .env
# Edit .env to set GEMINI_API_KEY=<your key> (and DOCAI_PROCESSOR_ID after Step 2)
```

### Step 2: Provision Isolated GCP Sandbox, Seed Data & Verify Live APIs

```bash
export BILLING_ACCOUNT_ID="<YOUR_BILLING_ACCOUNT_ID>"
export GEMINI_API_KEY="<YOUR_GEMINI_API_KEY>"

./infra/setup_gcp_sandbox.sh
# Copy printed DOCAI_PROCESSOR_ID into .env

uv run python fixtures/generate_fixtures.py --tts
DEMO_MODE=LIVE uv run python scripts/seed_data.py
DEMO_MODE=LIVE uv run python scripts/verify_api_access.py
```

### Step 3: Deploy Split Cloud Run Services, Register Gemini Enterprise Agents & Capture Offline Golden Replay

```bash
./infra/deploy_cloud_run.sh
./infra/register_ge_agents.sh

# Record authentic live outputs with SHA-256 manifest for offline Wi-Fi resilience
DEMO_MODE=LIVE uv run python scripts/capture_live_golden.py

# Run live integration test suite (Document AI smudge, DLP re-OCR zero-SSN, STT V2 medical_dictation)
DEMO_MODE=LIVE uv run pytest -m live -v
```
