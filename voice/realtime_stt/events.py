from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class SpeechStartedEvent:
    item_id: str
    audio_start_ms: int | None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class TranscriptDeltaEvent:
    item_id: str
    delta: str
    current_text: str
    content_index: int | None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class TranscriptCompletedEvent:
    item_id: str
    transcript: str
    content_index: int | None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class TranscriptFailedEvent:
    item_id: str
    error_message: str
    content_index: int | None
    raw: dict[str, Any] = field(default_factory=dict)
