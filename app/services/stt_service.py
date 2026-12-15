"""Dedicated clinical Speech-to-Text V2 service (`medical_dictation`, en-US, `us` region).

Moment 03 bedside nurse dictation strictly uses Cloud Speech-to-Text V2 `medical_dictation`
on `us-speech.googleapis.com` (never a general transcription model) with data logging off.
"""

from __future__ import annotations

import time
from typing import Any

from app.config import Settings
from app.models import TelemetryRecord


class STTService:
    """Cloud Speech-to-Text V2 wrapper pinned to dedicated `medical_dictation` (`en-US`)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: Any = None

    def _client_v2(self) -> Any:
        if self._client is None:
            from google.cloud import speech_v2

            self._client = speech_v2.SpeechClient(
                client_options={
                    "api_endpoint": f"{self.settings.stt_location}-speech.googleapis.com"
                }
            )
        return self._client

    def transcribe_medical_dictation(
        self,
        audio_bytes: bytes,
        is_raw_pcm_16khz: bool = False,
    ) -> dict[str, Any]:
        """Transcribe bedside clinical dictation with Cloud STT V2 `medical_dictation`."""
        if self.settings.demo_mode.upper() != "LIVE":
            raise RuntimeError("STTService.transcribe_medical_dictation requires DEMO_MODE=LIVE.")
        if self.settings.stt_medical_model != "medical_dictation":
            raise ValueError(
                f"Clinical dictation requires STT_MEDICAL_MODEL='medical_dictation', got '{self.settings.stt_medical_model}'."
            )

        from google.cloud.speech_v2.types import cloud_speech

        t0 = time.perf_counter()
        if is_raw_pcm_16khz:
            decoding_cfg: dict[str, Any] = {
                "explicit_decoding_config": cloud_speech.ExplicitDecodingConfig(
                    encoding=cloud_speech.ExplicitDecodingConfig.AudioEncoding.LINEAR16,
                    sample_rate_hertz=16000,
                    audio_channel_count=1,
                )
            }
        else:
            decoding_cfg = {"auto_decoding_config": cloud_speech.AutoDetectDecodingConfig()}

        config = cloud_speech.RecognitionConfig(
            **decoding_cfg,
            language_codes=["en-US"],
            model=self.settings.stt_medical_model,
            features=cloud_speech.RecognitionFeatures(
                enable_automatic_punctuation=True,
                enable_spoken_punctuation=True,
                enable_word_confidence=True,
            ),
        )
        recognizer = (
            f"projects/{self.settings.gcp_project_id}"
            f"/locations/{self.settings.stt_location}/recognizers/_"
        )
        response = self._client_v2().recognize(
            request=cloud_speech.RecognizeRequest(
                recognizer=recognizer,
                config=config,
                content=audio_bytes,
            )
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)

        transcripts: list[str] = []
        confidences: list[float] = []
        for res in response.results:
            if res.alternatives:
                alt = res.alternatives[0]
                transcripts.append(alt.transcript.strip())
                if alt.confidence:
                    confidences.append(float(alt.confidence))

        transcript_text = " ".join(t for t in transcripts if t)
        avg_conf = round(sum(confidences) / len(confidences), 3) if confidences else 0.0

        return {
            "transcript": transcript_text,
            "confidence": avg_conf,
            "model": self.settings.stt_medical_model,
            "language_code": "en-US",
            "data_logging_enabled": False,
            "telemetry": TelemetryRecord(
                service="Cloud Speech-to-Text V2",
                model_or_api=f"{self.settings.stt_medical_model} (en-US)",
                endpoint_region=f"{self.settings.stt_location}-speech.googleapis.com",
                mode="LIVE",
                latency_ms=latency_ms,
                status="OK",
                detail=f"Clinical dictation model ({len(transcript_text)} chars, avg_conf={avg_conf}, data_logging=OFF)",
            ).model_dump(),
        }
