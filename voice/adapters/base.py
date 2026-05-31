from __future__ import annotations

from abc import ABC, abstractmethod

from voice.schema import DeviceCommand


class DeviceAdapter(ABC):
    @abstractmethod
    def execute(self, command: DeviceCommand) -> None:
        """Execute or print the device plan for the given command."""
