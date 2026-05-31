from __future__ import annotations

import asyncio
import logging
import re

from voice.parser.validator import CommandValidator
from voice.schema import CommandParams, DeviceCommand, default_stop_command


# ── keyword → (target, action) 规则表 ──────────────────────────────

class Rule:
    __slots__ = ("target", "action", "pattern", "param_extractor")

    def __init__(
        self,
        target: str,
        action: str,
        pattern: str | None = None,
        param_extractor: str | None = None,
    ) -> None:
        self.target = target
        self.action = action
        self.pattern = re.compile(pattern) if pattern else None
        self.param_extractor = param_extractor  # "angle" | "distance" | None

    def matches(self, text: str) -> bool:
        if self.pattern is None:
            return False
        return bool(self.pattern.search(text))


# 台灯动作 → 关键词正则
_LAMP_RULES: list[Rule] = [
    Rule("lamp", "turn_right", r"向右边|向右转|右转|往右转|往右|右边转"),
    Rule("lamp", "turn_left",  r"向左边|向左转|左转|往左转|往左|左边转"),
    Rule("lamp", "tilt_up",    r"抬[起头]|向上[抬仰]|往上[抬仰]|仰[起头]"),
    Rule("lamp", "tilt_down",  r"低[头下]|向下[低俯]|往下[低俯]|俯"),
    Rule("lamp", "center",     r"回中|归位|复位|居中|回正"),
    Rule("lamp", "stop",       r"停[止下]|关[闭掉]"),
]

# 机械臂动作 → 关键词正则
_ARM_RULES: list[Rule] = [
    Rule("arm", "grab",    r"抓[取住]?|夹[取紧]|拿"),
    Rule("arm", "release", r"放[下开]|松[开手]|释放"),
    Rule("arm", "lift",    r"抬[起升]|升[起高]|上[升移]"),
    Rule("arm", "lower",   r"放[低下]|降[低下]|下[降移]"),
    Rule("arm", "rotate",  r"旋转|转[动]动"),
    Rule("arm", "extend",  r"伸[出展]|前[伸进]"),
    Rule("arm", "retract", r"收[回缩]|缩[回]"),
    Rule("arm", "stop",    r"停[止下]"),
    Rule("arm", "home",    r"回[零位]|归[零位]|复位|归位"),
]

# 目标设备关键词
_TARGET_LAMP = re.compile(r"台灯|灯[具泡]?|照[明亮]")
_TARGET_ARM  = re.compile(r"机械臂|手臂|机械手|臂")

# 数字提取（阿拉伯数字 + 中文数字）
_DIGIT_RE = re.compile(r"(\d+)\s*(度|厘米|cm|公分|米|m)", re.IGNORECASE)
_CHINESE_NUM_RE = re.compile(
    r"(一|二|三|四|五|六|七|八|九|十[一二三四五六七八九]?"
    r"|[一二三四五六七八九]十[一二三四五六七八九]?"
    r"|一百[一二三四五六七八九]?十?[一二三四五六七八九]?)"
    r"\s*(度|厘米|公分|米)",
)
# "一点" "一下" → 角度计算用
_VAGUE_RE = re.compile(r"一[点下]")

_CN_DIGIT: dict[str, int] = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9,
}


def _parse_chinese_number(s: str) -> int:
    """把中文数字字符串转成 int，如 '二十'→20, '一百'→100, '十五'→15."""
    if not s:
        return 0
    if "百" in s:
        parts = s.split("百", 1)
        hundreds = _CN_DIGIT.get(parts[0], 1) if parts[0] else 1
        rest = _parse_chinese_number(parts[1]) if len(parts) > 1 and parts[1] else 0
        return hundreds * 100 + rest
    if "十" in s:
        parts = s.split("十", 1)
        tens = _CN_DIGIT.get(parts[0], 1) if parts[0] else 1
        ones = _CN_DIGIT.get(parts[1], 0) if len(parts) > 1 and parts[1] else 0
        return tens * 10 + ones
    return _CN_DIGIT.get(s, 0)

# Fallback: 如果台灯关键字没匹配到，但有 tilt/抬头等语义 → 默认 lamp
_LAMP_ACTIONS_FOR_DEFAULT = {"tilt_up", "tilt_down", "center"}
# 如果机械臂关键词没匹配到，但有 抓取/抬起/旋转等 → 默认 arm
_ARM_ACTIONS_FOR_DEFAULT = {"grab", "release", "lift", "lower", "rotate", "extend", "retract", "home"}


class RuleBasedParser:
    def __init__(
        self,
        validator: CommandValidator,
        logger: logging.Logger | None = None,
    ) -> None:
        self.validator = validator
        self.logger = logger or logging.getLogger(__name__)

    async def parse(self, transcript: str) -> DeviceCommand:
        return await asyncio.to_thread(self._parse_sync, transcript)

    def _parse_sync(self, transcript: str) -> DeviceCommand:
        try:
            return self._try_parse(transcript)
        except Exception as exc:
            self.logger.warning("rule parse failure for '%s': %s", transcript, exc)
            return default_stop_command()

    def _try_parse(self, text: str) -> DeviceCommand:
        target = _detect_target(text)
        rules = _LAMP_RULES if target == "lamp" else _ARM_RULES

        # 找最优先匹配的 action
        matched = _best_match(text, rules)
        if matched is None:
            return default_stop_command()

        action = matched.action

        # 提取参数
        angle = _extract_angle(text)
        distance = _extract_distance(text)

        # "一点" 补偿
        if angle is None and action in {"turn_left", "turn_right", "tilt_up", "tilt_down"}:
            if _VAGUE_RE.search(text):
                angle = 10
        if action in {"center", "stop"}:
            angle = None
            distance = None

        raw = DeviceCommand(
            target=matched.target,
            action=action,
            params=CommandParams(angle=angle, distance=distance),
        )
        return self.validator.normalize(raw)


def _detect_target(text: str) -> str:
    if _TARGET_ARM.search(text):
        return "arm"
    if _TARGET_LAMP.search(text):
        return "lamp"
    # 无设备关键词时的语义推断 — 优先 lamp
    if _best_match(text, _LAMP_RULES):
        return "lamp"
    if _best_match(text, _ARM_RULES):
        return "arm"
    return "lamp"


def _best_match(text: str, rules: list[Rule]) -> Rule | None:
    for rule in rules:
        if rule.matches(text):
            return rule
    return None


def _extract_angle(text: str) -> int | None:
    for m in _DIGIT_RE.finditer(text):
        if m.group(2) in ("度",):
            return int(m.group(1))
    for m in _CHINESE_NUM_RE.finditer(text):
        if m.group(2) in ("度",):
            val = _parse_chinese_number(m.group(1))
            if val:
                return val
    return None


def _extract_distance(text: str) -> int | None:
    for m in _DIGIT_RE.finditer(text):
        unit = m.group(2)
        if unit in ("厘米", "cm", "公分"):
            return int(m.group(1))
        if unit in ("米", "m"):
            return int(m.group(1)) * 100
    for m in _CHINESE_NUM_RE.finditer(text):
        unit = m.group(2)
        val = _parse_chinese_number(m.group(1))
        if not val:
            continue
        if unit in ("厘米", "公分"):
            return val
        if unit == "米":
            return val * 100
    return None


# 保持模块兼容：app.py 引用 CommandParser
CommandParser = RuleBasedParser
