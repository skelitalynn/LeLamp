from __future__ import annotations

from pydantic import ValidationError

from voice.schema import CommandParams, DeviceCommand


class CommandValidationError(ValueError):
    """Raised when a parsed command cannot be normalized safely."""


class CommandValidator:
    def normalize(self, command: DeviceCommand) -> DeviceCommand:
        params = command.params.compact()

        if command.target == "lamp":
            return self._normalize_lamp(command.action, params)
        if command.target == "arm":
            return self._normalize_arm(command.action, params)
        raise CommandValidationError(f"Unsupported target: {command.target}")

    def _normalize_lamp(self, action: str, params: dict[str, int]) -> DeviceCommand:
        if action not in {
            "turn_left",
            "turn_right",
            "tilt_up",
            "tilt_down",
            "center",
            "stop",
        }:
            raise CommandValidationError(f"Action '{action}' is not valid for lamp.")

        if action in {"center", "stop"}:
            return DeviceCommand(target="lamp", action=action, params=CommandParams())

        angle = params.get("angle")
        if angle is None:
            raise CommandValidationError(f"Lamp action '{action}' requires angle.")

        return DeviceCommand(
            target="lamp",
            action=action,
            params=CommandParams(angle=angle),
        )

    def _normalize_arm(self, action: str, params: dict[str, int]) -> DeviceCommand:
        if action not in {
            "grab", "release", "lift", "lower",
            "rotate", "extend", "retract", "home", "stop",
        }:
            raise CommandValidationError(f"Action '{action}' is not valid for arm.")

        # 无参数动作
        if action in {"grab", "release", "stop", "home"}:
            return DeviceCommand(target="arm", action=action, params=CommandParams())

        # 需要角度
        if action in {"rotate", "lift", "lower"}:
            angle = params.get("angle")
            if angle is None:
                raise CommandValidationError(f"Arm action '{action}' requires angle.")
            return DeviceCommand(
                target="arm", action=action,
                params=CommandParams(angle=angle, speed=params.get("speed")),
            )

        # 需要距离
        if action in {"extend", "retract"}:
            distance = params.get("distance")
            if distance is None:
                raise CommandValidationError(f"Arm action '{action}' requires distance.")
            return DeviceCommand(
                target="arm", action=action,
                params=CommandParams(distance=distance, speed=params.get("speed")),
            )

        raise CommandValidationError(f"Unhandled arm action: {action}")

    def parse_and_normalize(self, payload: dict[str, object]) -> DeviceCommand:
        try:
            command = DeviceCommand.model_validate(payload)
        except ValidationError as exc:
            raise CommandValidationError(str(exc)) from exc
        return self.normalize(command)
