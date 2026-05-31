from __future__ import annotations

import asyncio
import logging

from voice.adapters.arm_adapter import ArmAdapter
from voice.adapters.lamp_adapter import LampAdapter
from voice.config import LOGS_DIR, Settings, load_settings
from voice.parser.command_parser import RuleBasedParser
from voice.parser.validator import CommandValidator
from voice.realtime_stt.handlers import RealtimeEventHandlers
from voice.realtime_stt.local_client import LocalTranscriptionClient
from voice.realtime_stt.events import (
    SpeechStartedEvent,
    TranscriptCompletedEvent,
)
from voice.realtime_stt.microphone import MicrophoneError, MicrophoneStreamer
from voice.realtime_stt.state import RealtimeTranscriptionState
from voice.ui.console_view import ConsoleView


LOGGER = logging.getLogger(__name__)


class RealtimeVoiceCommandDemoApp:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.view = ConsoleView()
        self.state = RealtimeTranscriptionState()
        self.validator = CommandValidator()
        self.parser = RuleBasedParser(validator=self.validator)
        self.microphone = MicrophoneStreamer(settings=settings)
        self.audio_queue: asyncio.Queue[bytes] = asyncio.Queue(maxsize=100)
        self.stop_event = asyncio.Event()
        self._shutdown_started = False
        self._send_task: asyncio.Task[None] | None = None
        self._parse_tasks: set[asyncio.Task[None]] = set()

        handlers = RealtimeEventHandlers(
            on_connected=self._on_connected,
            on_disconnected=self._on_disconnected,
            on_speech_started=self._on_speech_started,
            on_transcript_completed=self._on_transcript_completed,
        )

        self.client = LocalTranscriptionClient(
            settings=settings,
            state=self.state,
            handlers=handlers,
        )
        self.adapters = {
            "lamp": LampAdapter(),
            "arm": ArmAdapter(),
        }

    async def run(self) -> None:
        await self.client.connect()

        try:
            loop = asyncio.get_running_loop()
            self.microphone.start(
                lambda chunk: loop.call_soon_threadsafe(self._enqueue_audio, chunk)
            )
        except MicrophoneError as exc:
            self.view.show_error(str(exc))
            await self.client.close()
            raise

        self.view.show_listening()
        self._send_task = asyncio.create_task(self._audio_sender_loop())

        try:
            await self.stop_event.wait()
        except asyncio.CancelledError:
            raise
        finally:
            await self.shutdown()

    async def shutdown(self) -> None:
        if self._shutdown_started:
            return
        self._shutdown_started = True

        self.microphone.stop()

        send_task = self._send_task
        self._send_task = None
        if send_task is not None:
            send_task.cancel()
            await asyncio.gather(send_task, return_exceptions=True)

        if self._parse_tasks:
            await asyncio.gather(*self._parse_tasks, return_exceptions=True)

        await self.client.close()

    def _enqueue_audio(self, chunk: bytes) -> None:
        try:
            self.audio_queue.put_nowait(chunk)
        except asyncio.QueueFull:
            LOGGER.warning("audio queue is full; dropping chunk")

    async def _audio_sender_loop(self) -> None:
        try:
            while True:
                chunk = await self.audio_queue.get()
                try:
                    await self.client.send_audio_chunk(chunk)
                finally:
                    self.audio_queue.task_done()
        except asyncio.CancelledError:
            raise

    async def _on_connected(self, session_id: str | None) -> None:
        self.view.show_connected()

    async def _on_disconnected(self, reason: str) -> None:
        self.view.show_error(reason)
        self.stop_event.set()

    async def _on_speech_started(self, event: SpeechStartedEvent) -> None:
        self.view.show_speech_started(event.item_id)

    async def _on_transcript_completed(self, event: TranscriptCompletedEvent) -> None:
        self.view.show_completed(event.transcript)
        task = asyncio.create_task(self._parse_and_dispatch(event.transcript))
        self._parse_tasks.add(task)
        task.add_done_callback(self._parse_tasks.discard)

    async def _parse_and_dispatch(self, transcript: str) -> None:
        command = await self.parser.parse(transcript)
        self.view.show_parsed_command(command)
        adapter = self.adapters[command.target]
        adapter.execute(command)


def configure_logging(level: str) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    handlers.append(
        logging.FileHandler(LOGS_DIR / "app.log", encoding="utf-8")
    )
    logging.basicConfig(
        level=getattr(logging, level, logging.INFO),
        format="[%(levelname)s] %(name)s: %(message)s",
        handlers=handlers,
    )


def main() -> None:
    settings = load_settings()
    configure_logging(settings.log_level)
    app = RealtimeVoiceCommandDemoApp(settings)
    asyncio.run(app.run())


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[INFO] stopped by user", flush=True)
    except Exception as exc:
        print(f"[ERROR] {exc}", flush=True)
