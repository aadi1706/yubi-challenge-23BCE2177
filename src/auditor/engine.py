"""Runs every per-call rule plus the safety layer. Errors become REVIEW, never PASS."""
from pydantic import ValidationError

from .models import Call, Finding, Status, Verdict, overall
from .policy import Policy
from .rules import PER_CALL
from .safety import SafetyModel


class Engine:
    def __init__(self, policy: Policy, safety: SafetyModel):
        self.policy = policy
        self.safety = safety

    def audit(self, call: Call) -> Verdict:
        findings: list[Finding] = []
        checks = [(r.id, lambda r=r: PER_CALL[type(r)](r, call))
                  for r in self.policy.rules if type(r) in PER_CALL]
        checks.append(("safety.threat_or_abuse", lambda: self.safety.check(call)))
        for rule_id, check in checks:
            try:
                findings.extend(check())
            except Exception as exc:  # fail closed
                findings.append(Finding(rule_id=rule_id, status=Status.REVIEW, turn=None,
                                        message=f"Check crashed: {type(exc).__name__}"))
        return Verdict(call_id=call.call_id, status=overall(findings), findings=findings)

    @staticmethod
    def parse(raw: str, line_no: int) -> Call | Verdict:
        try:
            return Call.model_validate_json(raw)
        except ValidationError as exc:
            finding = Finding(rule_id="input.invalid", status=Status.REVIEW, turn=None,
                              message=f"Invalid record: {exc.error_count()} error(s)")
            return Verdict(call_id=f"invalid-line-{line_no}", status=Status.REVIEW,
                           findings=[finding])
