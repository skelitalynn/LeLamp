from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parent
LOGS_DIR = ROOT_DIR / "logs"


@dataclass(slots=True)
class Settings:
    # --- Local ASR (Sherpa-ONNX SenseVoiceSmall) ---
    local_asr_model_dir: str
    local_asr_model: str
    local_asr_tokens: str
    # --- Audio ---
    language: str
    audio_rate: int
    audio_channels: int
    audio_chunk_ms: int
    microphone_sample_rate: int | None
    microphone_device: str | None
    # --- Misc ---
    log_level: str

    def validate(self) -> None:
        if self.audio_channels != 1:
            raise ValueError("AUDIO_CHANNELS must be 1.")
        if self.audio_chunk_ms <= 0:
            raise ValueError("AUDIO_CHUNK_MS must be greater than 0.")


def load_settings() -> Settings:
    load_dotenv()

    settings = Settings(
        local_asr_model_dir=os.getenv("LOCAL_ASR_MODEL_DIR", str(ROOT_DIR / "models")).strip(),
        local_asr_model=os.getenv("LOCAL_ASR_MODEL", "model.onnx").strip(),
        local_asr_tokens=os.getenv("LOCAL_ASR_TOKENS", "tokens.txt").strip(),
        language=os.getenv("LANGUAGE", "zh").strip(),
        audio_rate=int(os.getenv("AUDIO_RATE", "16000")),
        audio_channels=int(os.getenv("AUDIO_CHANNELS", "1")),
        audio_chunk_ms=int(os.getenv("AUDIO_CHUNK_MS", "100")),
        microphone_sample_rate=_optional_int(os.getenv("MICROPHONE_SAMPLE_RATE")),
        microphone_device=os.getenv("MICROPHONE_DEVICE") or None,
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )
    settings.validate()
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    return settings


def _optional_int(value: str | None) -> int | None:
    if value is None or not value.strip():
        return None
    return int(value)
