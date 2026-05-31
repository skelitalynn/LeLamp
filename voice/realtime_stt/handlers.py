"""Shared handler types for realtime STT clients."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass


AsyncHandler = Callable[..., Awaitable[None] | None]


@dataclass(slots=True)
class RealtimeEventHandlers:
    on_connected: AsyncHandler | None = None
    on_disconnected: AsyncHandler | None = None
    on_speech_started: AsyncHandler | None = None
    on_transcript_delta: AsyncHandler | None = None
    on_transcript_completed: AsyncHandler | None = None
    on_transcript_failed: AsyncHandler | None = None
