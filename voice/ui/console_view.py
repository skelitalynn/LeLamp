from __future__ import annotations

from voice.schema import DeviceCommand


class ConsoleView:
    def show_connected(self, session_id: str | None = None) -> None:
        suffix = f" session_id={session_id}" if session_id else ""
        print(f"[INFO] websocket connected{suffix}", flush=True)

    def show_listening(self) -> None:
        print("[INFO] listening microphone...", flush=True)

    def show_speech_started(self, item_id: str) -> None:
        print(f"[EVENT] speech_started item_id={item_id}", flush=True)

    def show_delta(self, text: str) -> None:
        print(f"[DELTA] {text}", flush=True)

    def show_completed(self, transcript: str) -> None:
        print(f"[COMPLETED] {transcript}", flush=True)

    def show_parsed_command(self, command: DeviceCommand) -> None:
        print(f"[PARSED] {command.protocol_json()}", flush=True)

    def show_error(self, message: str) -> None:
        print(f"[ERROR] {message}", flush=True)
