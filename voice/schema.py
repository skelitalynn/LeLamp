from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


Target = Literal["lamp", "arm"]
Action = Literal[
    # lamp
    "turn_left",
    "turn_right",
    "tilt_up",
    "tilt_down",
    "center",
    "stop",
    # arm
    "grab",
    "release",
    "lift",
    "lower",
    "rotate",
    "extend",
    "retract",
    "home",
]


class CommandParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    angle: int | None = Field(default=None, ge=1, le=180)
    distance: int | None = Field(default=None, ge=1, le=500)
    speed: int | None = Field(default=None, ge=1, le=100)

    def compact(self) -> dict[str, int]:
        return self.model_dump(exclude_none=True)


class DeviceCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target: Target
    action: Action
    params: CommandParams

    def protocol_dict(self) -> dict[str, object]:
        return {
            "target": self.target,
            "action": self.action,
            "params": self.params.compact(),
        }

    def protocol_json(self) -> str:
        return json.dumps(self.protocol_dict(), ensure_ascii=False)


COMMAND_JSON_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "target": {"type": "string", "enum": ["lamp", "arm"]},
        "action": {
            "type": "string",
            "enum": [
                "turn_left",
                "turn_right",
                "tilt_up",
                "tilt_down",
                "center",
                "stop",
                "grab",
                "release",
                "lift",
                "lower",
                "rotate",
                "extend",
                "retract",
                "home",
            ],
        },
        "params": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "angle": {
                    "type": ["integer", "null"],
                    "minimum": 1,
                    "maximum": 180,
                },
                "distance": {
                    "type": ["integer", "null"],
                    "minimum": 1,
                    "maximum": 500,
                },
                "speed": {
                    "type": ["integer", "null"],
                    "minimum": 1,
                    "maximum": 100,
                },
            },
            "required": ["angle", "distance", "speed"],
        },
    },
    "required": ["target", "action", "params"],
}


def default_stop_command() -> DeviceCommand:
    return DeviceCommand(target="lamp", action="stop", params=CommandParams())
