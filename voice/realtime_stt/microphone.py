from __future__ import annotations

import logging
from typing import Callable

import numpy as np
import sounddevice as sd
from scipy.signal import resample_poly

from voice.config import Settings


class MicrophoneError(RuntimeError):
    """Raised when microphone capture cannot start."""


class MicrophoneStreamer:
    def __init__(self, settings: Settings, logger: logging.Logger | None = None) -> None:
        self.settings = settings
        self.logger = logger or logging.getLogger(__name__)
        self._stream: sd.InputStream | None = None
        self._input_rate: int | None = None

    def start(self, on_chunk: Callable[[bytes], None]) -> None:
        if self._stream is not None:
            return

        try:
            device_info = sd.query_devices(self.settings.microphone_device, "input")
            max_input_channels = int(device_info["max_input_channels"])
            if max_input_channels < 1:
                raise MicrophoneError("No input channels are available on the selected device.")

            self._input_rate = self.settings.microphone_sample_rate or int(
                round(float(device_info["default_samplerate"]))
            )
            blocksize = max(1, int(self._input_rate * self.settings.audio_chunk_ms / 1000))

            def callback(
                indata: np.ndarray,
                frames: int,
                time_info: object,
                status: sd.CallbackFlags,
            ) -> None:
                del frames, time_info
                if status:
                    self.logger.warning("microphone status: %s", status)

                mono = indata
                if mono.ndim == 2:
                    mono = mono.mean(axis=1)

                if self._input_rate != self.settings.audio_rate:
                    mono = resample_poly(mono, self.settings.audio_rate, self._input_rate)

                pcm = np.clip(mono, -1.0, 1.0)
                pcm16 = (pcm * 32767.0).astype(np.int16)
                chunk = pcm16.tobytes()
                if chunk:
                    on_chunk(chunk)

            self._stream = sd.InputStream(
                samplerate=self._input_rate,
                channels=1,
                device=self.settings.microphone_device,
                dtype="float32",
                blocksize=blocksize,
                callback=callback,
            )
            self._stream.start()
        except Exception as exc:  # pragma: no cover - depends on local audio device
            self._stream = None
            raise MicrophoneError(f"Unable to open microphone: {exc}") from exc

    def stop(self) -> None:
        if self._stream is None:
            return
        try:
            self._stream.stop()
            self._stream.close()
        finally:
            self._stream = None
