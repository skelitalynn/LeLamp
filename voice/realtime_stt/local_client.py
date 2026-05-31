from __future__ import annotations

import asyncio
import logging
import uuid
from pathlib import Path

import numpy as np

from voice.config import Settings
from voice.realtime_stt.handlers import (
    AsyncHandler,
    RealtimeEventHandlers,
)
from voice.realtime_stt.events import (
    SpeechStartedEvent,
    TranscriptCompletedEvent,
)
from voice.realtime_stt.state import RealtimeTranscriptionState


class LocalTranscriptionClient:
    """Local ASR using Sherpa-ONNX SenseVoiceSmall + energy-based VAD.

    No cloud dependency. Designed for Raspberry Pi 5 offline deployment.

    Pipeline:
      microphone PCM float32 → VAD (RMS energy) →
      accumulate speech segment → SenseVoiceSmall ASR (threaded) →
      emit transcript_completed event.
    """

    # ── VAD tuning ──
    _SPEECH_RMS_THRESHOLD = 0.008       # RMS > this → speech
    _MIN_SPEECH_FRAMES = 4               # require at least N frames before treating as speech (~400ms)
    _SILENCE_FRAMES_AFTER_SPEECH = 10    # N consecutive silence frames → end of utterance (~1s)
    _MAX_SPEECH_FRAMES = 400             # cap utterance length (~40 s at 100ms/chunk)

    def __init__(
        self,
        settings: Settings,
        state: RealtimeTranscriptionState,
        handlers: RealtimeEventHandlers,
        logger: logging.Logger | None = None,
    ) -> None:
        self.settings = settings
        self.state = state
        self.handlers = handlers
        self.logger = logger or logging.getLogger(__name__)

        self._recognizer: object = None
        self._closing = False

        # per-utterance state
        self._speaking = False
        self._audio_chunks: list[np.ndarray] = []
        self._speech_frame_count = 0
        self._silence_frame_count = 0
        self._item_id: str | None = None

    # ── Initialization ───────────────────────────────────────────────

    def _init_recognizer(self) -> None:
        import sherpa_onnx

        model_dir = Path(self.settings.local_asr_model_dir)

        model_file = model_dir / self.settings.local_asr_model
        tokens_file = model_dir / self.settings.local_asr_tokens

        if not model_file.exists():
            raise FileNotFoundError(
                f"SenseVoice model not found: {model_file}. "
                f"Download from https://github.com/k2-fsa/sherpa-onnx/releases"
            )
        if not tokens_file.exists():
            raise FileNotFoundError(f"Tokens file not found: {tokens_file}")

        config = sherpa_onnx.OfflineRecognizerConfig(
            model=sherpa_onnx.OfflineModelConfig(
                sense_voice=sherpa_onnx.OfflineSenseVoiceModelConfig(
                    model=str(model_file),
                    tokens=str(tokens_file),
                ),
            ),
        )
        self._recognizer = sherpa_onnx.OfflineRecognizer(config)
        self.logger.info("sherpa-onnx SenseVoice recognizer initialized")

    # ── public API ───────────────────────────────────────────────────

    async def connect(self) -> None:
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._init_recognizer)
        self._closing = False
        self.state.set_connected()
        self.logger.info("local ASR client ready")
        await self._invoke(self.handlers.on_connected, None)

    async def send_audio_chunk(self, chunk: bytes) -> None:
        if self._closing or self._recognizer is None:
            return

        samples = np.frombuffer(chunk, dtype=np.int16).astype(np.float32) / 32768.0

        rms = float(np.sqrt(np.mean(samples ** 2)))
        is_speech = rms > self._SPEECH_RMS_THRESHOLD

        if is_speech:
            self._speech_frame_count += 1
            self._silence_frame_count = 0

            if not self._speaking and self._speech_frame_count >= self._MIN_SPEECH_FRAMES:
                self._speaking = True
                self._item_id = str(uuid.uuid4())
                self._audio_chunks = []
                await self._invoke(
                    self.handlers.on_speech_started,
                    SpeechStartedEvent(item_id=self._item_id, audio_start_ms=None),
                )
                self.logger.debug("speech_started item_id=%s", self._item_id)

            if self._speaking:
                self._audio_chunks.append(samples)

        else:
            self._speech_frame_count = 0
            if self._speaking:
                self._audio_chunks.append(samples)
                self._silence_frame_count += 1

                if (
                    self._silence_frame_count >= self._SILENCE_FRAMES_AFTER_SPEECH
                    or len(self._audio_chunks) >= self._MAX_SPEECH_FRAMES
                ):
                    await self._finalize_utterance()

    async def close(self) -> None:
        self._closing = True
        self._recognizer = None
        self.state.set_disconnected()

    # ── internal ─────────────────────────────────────────────────────

    async def _finalize_utterance(self) -> None:
        if not self._audio_chunks:
            self._speaking = False
            return

        audio = np.concatenate(self._audio_chunks)
        item_id = self._item_id

        self._speaking = False
        self._audio_chunks = []
        self._speech_frame_count = 0
        self._silence_frame_count = 0

        try:
            text = await asyncio.to_thread(self._run_asr, audio)
        except Exception:
            self.logger.exception("local ASR failed for item_id=%s", item_id)
            return

        text = text.strip()
        if not text:
            self.logger.debug("empty ASR result for item_id=%s", item_id)
            return

        self.state.last_completed_text = text
        self.logger.info("transcript_completed: %s", text)
        await self._invoke(
            self.handlers.on_transcript_completed,
            TranscriptCompletedEvent(
                item_id=item_id or "",
                transcript=text,
                content_index=None,
            ),
        )

    def _run_asr(self, audio: np.ndarray) -> str:
        import sherpa_onnx

        stream = self._recognizer.create_stream()
        stream.accept_waveform(self.settings.audio_rate, audio)
        self._recognizer.decode_stream(stream)
        return stream.result.text

    async def _invoke(self, handler: AsyncHandler | None, *args: object) -> None:
        if handler is None:
            return
        result = handler(*args)
        if asyncio.iscoroutine(result):
            await result
