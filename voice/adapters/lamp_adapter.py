from __future__ import annotations

from voice.adapters.base import DeviceAdapter
from voice.schema import DeviceCommand


class LampAdapter(DeviceAdapter):
    def execute(self, command: DeviceCommand) -> None:
        params = command.params.compact()
        if params:
            rendered = ", ".join(f"{key}={value}" for key, value in params.items())
            print(f"[ADAPTER] lamp -> {command.action}({rendered})", flush=True)
            return
        print(f"[ADAPTER] lamp -> {command.action}()", flush=True)
