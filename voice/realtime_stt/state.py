from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class TranscriptItemState:
    item_id: str
    delta_text: str = ""
    completed_text: str | None = None
    failed: bool = False


class RealtimeTranscriptionState:
    def __init__(self) -> None:
        self.session_id: str | None = None
        self.connection_state = "disconnected"
        self.current_items: dict[str, TranscriptItemState] = {}
        self.last_completed_text: str | None = None

    def set_connected(self, session_id: str | None = None) -> None:
        self.connection_state = "connected"
        if session_id:
            self.session_id = session_id

    def set_disconnected(self) -> None:
        self.connection_state = "disconnected"

    def ensure_item(self, item_id: str) -> TranscriptItemState:
        state = self.current_items.get(item_id)
        if state is None:
            state = TranscriptItemState(item_id=item_id)
            self.current_items[item_id] = state
        return state

    def append_delta(self, item_id: str, delta: str) -> TranscriptItemState:
        item = self.ensure_item(item_id)
        item.delta_text += delta
        return item

    def mark_completed(self, item_id: str, transcript: str) -> TranscriptItemState:
        item = self.ensure_item(item_id)
        item.completed_text = transcript
        item.delta_text = transcript or item.delta_text
        item.failed = False
        self.last_completed_text = transcript
        return item

    def mark_failed(self, item_id: str) -> TranscriptItemState:
        item = self.ensure_item(item_id)
        item.failed = True
        return item
