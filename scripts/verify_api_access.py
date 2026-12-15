"""Phase 0 live API smoke test across all Google Cloud and Gemini Developer API endpoints.

Fails loudly (exit code 1) if any configured endpoint is unreachable, unauthorized, or missing
quota. Never returns mock fallbacks. Re-run 7 days and 1 day before January 13, 2027.
"""

from __future__ import annotations

import asyncio
import sys
import time
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings


@dataclass
class ProbeResult:
    name: str
    ok: bool
    latency_ms: float
    detail: str


async def probe_gemini_live(api_key: str, model: str) -> ProbeResult:
    from google import genai
    from google.genai import types

    t0 = time.perf_counter()
    try:
        client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
        cfg = types.LiveConnectConfig(response_modalities=["AUDIO"])
        async with client.aio.live.connect(model=model, config=cfg) as session:
            assert session is not None
        return ProbeResult(f"Gemini Live ({model})", True, (time.perf_counter() - t0) * 1000, "WSS handshake OK")
    except Exception as exc:  # noqa: BLE001
        return ProbeResult(f"Gemini Live ({model})", False, (time.perf_counter() - t0) * 1000, str(exc))


async def probe_gemini_live_translate(api_key: str, model: str, voice_es: str) -> ProbeResult:
    from google import genai
    from google.genai import types

    t0 = time.perf_counter()
    try:
        client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
        cfg = types.LiveConnectConfig(
            response_modalities=["AUDIO"],
            input_audio_transcription=types.AudioTranscriptionConfig(),
            output_audio_transcription=types.AudioTranscriptionConfig(),
            translation_config=types.TranslationConfig(
                target_language_code="es",
                echo_target_language=True,
            ),
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_es)
                )
            ),
        )
        async with client.aio.live.connect(model=model, config=cfg) as session:
            assert session is not None
        return ProbeResult(
            f"Gemini Live Translate ({model})",
            True,
            (time.perf_counter() - t0) * 1000,
            f"WSS handshake OK (pinned preset voice: {voice_es})",
        )
    except Exception as exc:  # noqa: BLE001
        return ProbeResult(f"Gemini Live Translate ({model})", False, (time.perf_counter() - t0) * 1000, str(exc))


def probe_decisions(api_key: str, model: str) -> ProbeResult:
    from google import genai

    t0 = time.perf_counter()
    try:
        client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
        resp = client.decisions.create(
            model=model,
            input="Synthetic intake check: Carvedilol 12.5 mg PO BID confirmed.",
            questions={
                "dose_confirmed": {
                    "type": "noul",
                    "instructions": "Does the text confirm Carvedilol 12.5 mg?",
                }
            },
        )
        ans = resp.answers["dose_confirmed"]
        out_tokens = getattr(getattr(resp, "usage", None), "total_output_tokens", None)
        return ProbeResult(
            f"Gemini Decisions ({model})",
            True,
            (time.perf_counter() - t0) * 1000,
            f"P(true)={ans.noul:.3f}, total_output_tokens={out_tokens}",
        )
    except Exception as exc:  # noqa: BLE001
        return ProbeResult(f"Gemini Decisions ({model})", False, (time.perf_counter() - t0) * 1000, str(exc))


def probe_enterprise_gemini(project: str, location: str, model: str) -> ProbeResult:
    from google import genai

    t0 = time.perf_counter()
    try:
        client = genai.Client(enterprise=True, project=project, location=location)
        resp = client.models.generate_content(model=model, contents="Reply with OK.")
        return ProbeResult(
            f"Agent Platform Gemini ({model} @ {location})",
            True,
            (time.perf_counter() - t0) * 1000,
            f"Response: {(resp.text or '').strip()[:40]}",
        )
    except Exception as exc:  # noqa: BLE001
        return ProbeResult(f"Agent Platform Gemini ({model})", False, (time.perf_counter() - t0) * 1000, str(exc))


def probe_stt_medical_dictation(project: str, location: str, model: str) -> ProbeResult:
    from google.cloud import speech_v2

    t0 = time.perf_counter()
    try:
        client = speech_v2.SpeechClient(
            client_options={"api_endpoint": f"{location}-speech.googleapis.com"}
        )
        # Verify recognizer listing / regional endpoint reachability
        parent = f"projects/{project}/locations/{location}"
        list(client.list_recognizers(parent=parent))
        return ProbeResult(
            f"Cloud STT V2 ({model} @ {location}-speech)",
            True,
            (time.perf_counter() - t0) * 1000,
            f"Endpoint reachable ({location}-speech.googleapis.com)",
        )
    except Exception as exc:  # noqa: BLE001
        return ProbeResult(f"Cloud STT V2 ({model})", False, (time.perf_counter() - t0) * 1000, str(exc))


def probe_gcp_services(settings) -> list[ProbeResult]:
    results: list[ProbeResult] = []
    # BigQuery
    t0 = time.perf_counter()
    try:
        from google.cloud import bigquery

        bq = bigquery.Client(project=settings.gcp_project_id, location=settings.gcp_region)
        list(bq.query("SELECT 1 AS ok").result())
        results.append(ProbeResult("BigQuery", True, (time.perf_counter() - t0) * 1000, "SELECT 1 OK"))
    except Exception as exc:  # noqa: BLE001
        results.append(ProbeResult("BigQuery", False, (time.perf_counter() - t0) * 1000, str(exc)))

    # Firestore
    t0 = time.perf_counter()
    try:
        from google.cloud import firestore

        fs = firestore.Client(project=settings.gcp_project_id, database=settings.firestore_database)
        _ = list(fs.collections())
        results.append(ProbeResult("Firestore", True, (time.perf_counter() - t0) * 1000, "Connected"))
    except Exception as exc:  # noqa: BLE001
        results.append(ProbeResult("Firestore", False, (time.perf_counter() - t0) * 1000, str(exc)))

    # Cloud DLP
    t0 = time.perf_counter()
    try:
        from google.cloud import dlp_v2

        dlp = dlp_v2.DlpServiceClient()
        res = dlp.deidentify_content(
            request={
                "parent": f"projects/{settings.gcp_project_id}/locations/{settings.gcp_region}",
                "inspect_config": {
                    "info_types": [{"name": "US_SOCIAL_SECURITY_NUMBER"}],
                    "custom_info_types": [
                        {
                            "info_type": {"name": "SYNTHETIC_DEMO_SSN"},
                            "regex": {"pattern": r"\b900-00-\d{4}\b"},
                        }
                    ],
                },
                "deidentify_config": {
                    "info_type_transformations": {
                        "transformations": [
                            {"primitive_transformation": {"replace_config": {"new_value": {"string_value": "[SSN REDACTED]"}}}}
                        ]
                    }
                },
                "item": {"value": "Synthetic SSN 900-00-1234"},
            }
        )
        assert "900-00-1234" not in res.item.value, f"SSN was not redacted: {res.item.value}"
        results.append(ProbeResult("Cloud DLP", True, (time.perf_counter() - t0) * 1000, res.item.value))
    except Exception as exc:  # noqa: BLE001
        results.append(ProbeResult("Cloud DLP", False, (time.perf_counter() - t0) * 1000, str(exc)))

    # Model Armor
    t0 = time.perf_counter()
    try:
        from google.api_core.client_options import ClientOptions
        from google.cloud import modelarmor_v1

        ma = modelarmor_v1.ModelArmorClient(
            client_options=ClientOptions(
                api_endpoint=f"modelarmor.{settings.model_armor_location}.rep.googleapis.com"
            )
        )
        name = ma.template_path(
            project=settings.gcp_project_id,
            location=settings.model_armor_location,
            template=settings.model_armor_template_id,
        )
        resp = ma.sanitize_user_prompt(
            request=modelarmor_v1.SanitizeUserPromptRequest(
                name=name,
                user_prompt_data=modelarmor_v1.DataItem(text="Hello, what are LaSalle visiting hours?"),
            )
        )
        results.append(
            ProbeResult(
                "Model Armor",
                True,
                (time.perf_counter() - t0) * 1000,
                f"state={resp.sanitization_result.filter_match_state.name}",
            )
        )
    except Exception as exc:  # noqa: BLE001
        results.append(ProbeResult("Model Armor", False, (time.perf_counter() - t0) * 1000, str(exc)))

    # Document AI
    t0 = time.perf_counter()
    try:
        from google.cloud import documentai_v1 as documentai

        if not settings.docai_processor_id:
            raise ValueError("DOCAI_PROCESSOR_ID not configured in .env")
        docai = documentai.DocumentProcessorServiceClient(
            client_options={"api_endpoint": f"{settings.docai_location}-documentai.googleapis.com"}
        )
        proc = docai.get_processor(
            name=docai.processor_path(
                settings.gcp_project_id, settings.docai_location, settings.docai_processor_id
            )
        )
        results.append(ProbeResult("Document AI", True, (time.perf_counter() - t0) * 1000, f"processor={proc.display_name}"))
    except Exception as exc:  # noqa: BLE001
        results.append(ProbeResult("Document AI", False, (time.perf_counter() - t0) * 1000, str(exc)))

    return results


async def main() -> int:
    settings = get_settings()
    probes: list[ProbeResult] = []
    probes.extend(probe_gcp_services(settings))
    probes.append(
        probe_enterprise_gemini(
            settings.gcp_project_id,
            settings.gcp_agent_platform_location,
            settings.enterprise_gemini_model,
        )
    )
    probes.append(
        probe_stt_medical_dictation(
            settings.gcp_project_id, settings.stt_location, settings.stt_medical_model
        )
    )

    if settings.gemini_api_key:
        probes.append(probe_decisions(settings.gemini_api_key, settings.decisions_model))
        probes.append(await probe_gemini_live(settings.gemini_api_key, settings.live_model))
        probes.append(
            await probe_gemini_live_translate(
                settings.gemini_api_key,
                settings.live_translate_model,
                settings.live_translate_voice_es,
            )
        )
    else:
        for label in ("Gemini Decisions", "Gemini Live", "Gemini Live Translate"):
            probes.append(ProbeResult(label, False, 0.0, "GEMINI_API_KEY is unset"))

    failures = 0
    print(f"\n=== IDVA Demo Live API Verification ({settings.gcp_project_id}) ===")
    for p in probes:
        status = "PASS" if p.ok else "FAIL"
        if not p.ok:
            failures += 1
        print(f"  [{status}] {p.name:<46} {p.latency_ms:7.1f} ms  {p.detail}")

    print(f"\nSummary: {len(probes) - failures}/{len(probes)} passed, {failures} failed.")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
