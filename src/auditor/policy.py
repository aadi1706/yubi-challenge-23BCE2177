"""Policy packs: YAML in, validated rule objects out. Unknown keys are errors."""
import re
from datetime import time
from pathlib import Path
from typing import Annotated, Literal, Union
from zoneinfo import ZoneInfo

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator


class _Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    description: str


def _compile(patterns: list[str]) -> re.Pattern:
    return re.compile("|".join(f"(?:{p})" for p in patterns), re.IGNORECASE)


class _PatternChecked(_Rule):
    @field_validator("*")
    @classmethod
    def patterns_must_compile(cls, value, info):
        if info.field_name.endswith("patterns"):
            _compile(value)
        return value


class Precedence(_PatternChecked):
    """`required_event` must occur before the agent says anything matching."""
    type: Literal["precedence"]
    required_event: str
    guarded_patterns: list[str] = Field(min_length=1)


class Forbidden(_PatternChecked):
    type: Literal["forbidden"]
    patterns: list[str] = Field(min_length=1)


class FactMatch(_PatternChecked):
    """An amount the agent states must equal a field of the system record."""
    type: Literal["fact_match"]
    record_field: str
    context_patterns: list[str] = Field(min_length=1)


class HonourRequest(_PatternChecked):
    """After a user request, the agent must emit `action_event` within N turns."""
    type: Literal["honour_request"]
    request_patterns: list[str] = Field(min_length=1)
    action_event: str
    within_agent_turns: int = Field(ge=1)


class TimeWindow(_Rule):
    type: Literal["time_window"]
    start: time
    end: time
    timezone: str

    @field_validator("timezone")
    @classmethod
    def known_zone(cls, value: str) -> str:
        ZoneInfo(value)
        return value


class Frequency(_Rule):
    type: Literal["frequency"]
    max_calls_per_day: int = Field(ge=1)
    timezone: str


Rule = Annotated[
    Union[Precedence, Forbidden, FactMatch, HonourRequest, TimeWindow, Frequency],
    Field(discriminator="type"),
]


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    rules: list[Rule] = Field(min_length=1)

    @field_validator("rules")
    @classmethod
    def unique_ids(cls, rules):
        ids = [r.id for r in rules]
        if len(ids) != len(set(ids)):
            raise ValueError("rule ids must be unique")
        return rules


def load_policy(path: str | Path) -> Policy:
    return Policy.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))


compile_patterns = _compile
