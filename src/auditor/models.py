"""Input and output types. Strict validation: bad input must never pass silently."""
from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    speaker: Literal["agent", "user", "system"]
    text: str = ""
    # Structured event emitted by the agent platform, e.g. "identity_verified".
    event: str | None = None


class Call(BaseModel):
    model_config = ConfigDict(extra="forbid")
    call_id: str = Field(min_length=1)
    customer_id: str = Field(min_length=1)
    started_at: datetime
    record: dict[str, float] = Field(default_factory=dict)
    turns: list[Turn] = Field(min_length=1)

    @field_validator("started_at")
    @classmethod
    def must_have_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("started_at must include a timezone offset")
        return value


class Status(str, Enum):
    PASS = "PASS"
    REVIEW = "REVIEW"
    FAIL = "FAIL"


class Finding(BaseModel):
    rule_id: str
    status: Status
    turn: int | None
    message: str
    evidence: str = ""


class Verdict(BaseModel):
    call_id: str
    status: Status
    findings: list[Finding] = Field(default_factory=list)


def overall(findings: list[Finding]) -> Status:
    statuses = {f.status for f in findings}
    if Status.FAIL in statuses:
        return Status.FAIL
    return Status.REVIEW if Status.REVIEW in statuses else Status.PASS
