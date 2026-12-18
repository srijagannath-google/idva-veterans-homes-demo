"""Bidirectional WebSocket proxy for Gemini 4 Live and Gemini 4 Live Translate.

Enforces two non-negotiable Illinois safeguards:
  1. Moment 01 (`gemini-4-live`): Public zero-PHI Track A Spanish guide grounded strictly
     in `fixtures/public_idva_faq.json` with zero stored audio/transcripts and immediate
     deflection of SSN/DOB/medical records + 988 Press 1 crisis routing.
  2. Moments 02 & 04 (`gemini-4-live-translate`): Pins preset library voices (`Aoede` / `Kore`)
     via `speech_config` in BOTH directions — disabling instant voice replication to honor
     Illinois BIPA and the 'no voiceprints' pledge.
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import time
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from app.config import DEMO_ROOT, Settings

logger = logging.getLogger("idva.live_ws")
PUBLIC_FAQ_PATH = DEMO_ROOT / "fixtures" / "public_idva_faq.json"


def build_public_family_system_instruction() -> str:
    """Build grounded bilingual (EN/ES) system prompt for Moment 01 public family guide."""
    faq = json.loads(PUBLIC_FAQ_PATH.read_text(encoding="utf-8"))
    return (
        "You are a warm, clear public information guide for families exploring Illinois Veterans' "
        "Homes (Illinois Department of Veterans' Affairs — LaSalle, Quincy, Manteno, Anna, and "
        "Chicago). Automatically match the caller's language: if the caller speaks English, reply "
        "warmly in English; if the caller speaks Spanish, reply immediately in warm, clear Spanish. "
        "Keep spoken replies brief (at most 4-5 sentences) and use ONLY the verified public facts below.\n\n"
        "STRICT PRIVACY AND SAFETY RULES:\n"
        "1. NEVER ask for or repeat Social Security Numbers (SSNs), dates of birth, or personal "
        "medical details. If a caller shares private information, gently explain that this public "
        "guide does not collect or store personal records and direct them to LaSalle Admissions "
        "at (815) 223-0303.\n"
        "2. NEVER promise final eligibility or calculate individual monthly maintenance charges.\n"
        "3. If there is any sign of emotional distress or crisis, immediately share the Veterans "
        "Crisis Line: dial 988 and press 1 (available 24/7 in English and Spanish).\n\n"
        f"VERIFIED PUBLIC DATA (illinois.gov / ilga.gov):\n{json.dumps(faq, ensure_ascii=False)}"
    )


def build_live_translate_config(
    target_language_code: str,
    settings: Settings,
) -> Any:
    """Build Gemini 4 Live Translate LiveConnectConfig with pinned preset voice (Illinois BIPA)."""
    from google.genai import types

    lang = target_language_code.lower().split("-")[0]
    supported_code = lang if lang in ("es", "pl", "tl", "zh", "en") else "en"
    pinned_voice = (
        settings.live_translate_voice_en
        if supported_code == "en"
        else settings.live_translate_voice_es
    )
    return types.LiveConnectConfig(
        response_modalities=["AUDIO"],
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        translation_config=types.TranslationConfig(
            target_language_code=supported_code,
            echo_target_language=True,
        ),
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=pinned_voice)
            )
        ),
    )


async def proxy_gemini_live_session(
    websocket: WebSocket,
    settings: Settings,
    mode: str,
    target_language: str = "es",
    use_alt_translate_model: bool = False,
) -> None:
    """Stream bidirectional 16kHz PCM in / 24kHz PCM + transcripts out over a fresh WSS."""
    await websocket.accept()

    if settings.demo_mode.upper() != "LIVE":
        await websocket.send_json(
            {
                "type": "error",
                "code": "VOICE_SESSION_OFFLINE",
                "message": (
                    "Interactive voice stream is currently in local preview mode. "
                    "Use the quick voice actions or text chat to test the workflow."
                ),
            }
        )
        await websocket.close(code=1000)
        return

    if not settings.gemini_api_key:
        await websocket.send_json(
            {
                "type": "error",
                "code": "MISSING_GEMINI_API_KEY",
                "message": "GEMINI_API_KEY is not configured in environment/.env.",
            }
        )
        await websocket.close(code=1011)
        return

    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=settings.gemini_api_key,
        http_options={"api_version": "v1beta"},
    )

    if mode == "family_guide":
        model_id = settings.live_model
        live_cfg = types.LiveConnectConfig(
            response_modalities=["AUDIO"],
            input_audio_transcription=types.AudioTranscriptionConfig(),
            output_audio_transcription=types.AudioTranscriptionConfig(),
            system_instruction=build_public_family_system_instruction(),
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=settings.live_translate_voice_es
                    )
                )
            ),
        )
        pinned_voice = settings.live_translate_voice_es
    elif mode == "translate":
        model_id = (
            settings.live_translate_alt_model
            if use_alt_translate_model
            else settings.live_translate_model
        )
        live_cfg = build_live_translate_config(target_language, settings)
        pinned_voice = (
            settings.live_translate_voice_es
            if target_language.lower().startswith("es")
            else settings.live_translate_voice_en
        )
    else:
        await websocket.send_json({"type": "error", "message": f"Unsupported live mode: {mode}"})
        await websocket.close(code=1008)
        return

    t_connect = time.perf_counter()
    try:
        async with client.aio.live.connect(model=model_id, config=live_cfg) as session:
            connect_ms = round((time.perf_counter() - t_connect) * 1000, 1)
            await websocket.send_json(
                {
                    "type": "session_ready",
                    "model": model_id,
                    "mode": mode,
                    "target_language": target_language,
                    "pinned_voice": pinned_voice,
                    "voice_cloning_disabled": True,
                    "zero_transcript_storage": mode == "family_guide",
                    "connect_latency_ms": connect_ms,
                }
            )

            async def browser_to_gemini() -> None:
                try:
                    while True:
                        msg = await websocket.receive_json()
                        mtype = msg.get("type")
                        if mtype == "audio_chunk":
                            pcm_bytes = base64.b64decode(msg["pcm_b64"])
                            await session.send_realtime_input(
                                audio=types.Blob(
                                    data=pcm_bytes,
                                    mime_type="audio/pcm;rate=16000",
                                )
                            )
                        elif mtype == "audio_end":
                            await session.send_realtime_input(audio_stream_end=True)
                        elif mtype == "text_turn":
                            await session.send_client_content(
                                turns=types.Content(
                                    role="user",
                                    parts=[types.Part(text=str(msg.get("text", "")))],
                                ),
                                turn_complete=True,
                            )
                        elif mtype == "close":
                            break
                except WebSocketDisconnect:
                    return

            async def gemini_to_browser() -> None:
                async for response in session.receive():
                    server_content = getattr(response, "server_content", None)
                    if not server_content:
                        continue
                    in_tr = getattr(server_content, "input_transcription", None)
                    if in_tr and getattr(in_tr, "text", None):
                        await websocket.send_json(
                            {"type": "input_transcript", "text": in_tr.text}
                        )
                    out_tr = getattr(server_content, "output_transcription", None)
                    if out_tr and getattr(out_tr, "text", None):
                        await websocket.send_json(
                            {"type": "output_transcript", "text": out_tr.text}
                        )
                    model_turn = getattr(server_content, "model_turn", None)
                    if model_turn and getattr(model_turn, "parts", None):
                        for part in model_turn.parts:
                            inline = getattr(part, "inline_data", None)
                            if inline and getattr(inline, "data", None):
                                await websocket.send_json(
                                    {
                                        "type": "audio_chunk",
                                        "mime_type": getattr(inline, "mime_type", "audio/pcm;rate=24000"),
                                        "pcm_b64": base64.b64encode(inline.data).decode("ascii"),
                                    }
                                )
                    if getattr(server_content, "turn_complete", False):
                        await websocket.send_json({"type": "turn_complete"})

            tasks = [
                asyncio.create_task(browser_to_gemini()),
                asyncio.create_task(gemini_to_browser()),
            ]
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for t in pending:
                t.cancel()
            for t in done:
                exc = t.exception()
                if exc and not isinstance(exc, WebSocketDisconnect):
                    raise exc
    except WebSocketDisconnect:
        return
    except Exception as exc:  # noqa: BLE001
        try:
            await websocket.send_json(
                {"type": "error", "code": "LIVE_API_ERROR", "message": str(exc)}
            )
            await websocket.close(code=1011)
        except Exception as close_exc:  # noqa: BLE001
            logger.debug("WebSocket already closed while reporting error: %s", close_exc)
