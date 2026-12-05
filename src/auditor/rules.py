"""One pure function per per-call rule type. Frequency lives in the store."""
import re
from zoneinfo import ZoneInfo

from . import policy as p
from .models import Call, Finding, Status
from .text import affirmative_match, clauses, mask, normalise

_AMOUNT = re.compile(
    r"(?:₹|\brs\.?|\binr\b|\brupees?\b)\s*([\d,]+(?:\.\d+)?)(\s*(?:lakhs?|crores?|thousand|k\b))?"
    r"|([\d,]+(?:\.\d+)?)(\s*(?:lakhs?|crores?|thousand|k))?\s*(?:rupees?|rs\b|inr\b)",
    re.IGNORECASE,
)
_SCALE = {"lakh": 1e5, "lakhs": 1e5, "crore": 1e7, "crores": 1e7, "thousand": 1e3, "k": 1e3}
_AND = re.compile(r"\b(?:and|aur|plus)\b", re.IGNORECASE)
# A number of 3+ digits that is not a year may be an amount without a currency.
_BARE_NUMBER = re.compile(r"\b(?!(?:19|20)\d\d\b)\d{3,}\b")
_MONEY_WORD = re.compile(r"\b(rupees?|lakhs?|crores?|hazaar|thousand)\b", re.IGNORECASE)


def _finding(rule, status, turn, text="", message=None) -> Finding:
    return Finding(rule_id=rule.id, status=status, turn=turn,
                   message=message or rule.description, evidence=mask(text))


def parse_amounts(text: str) -> list[float]:
    amounts = []
    for m in _AMOUNT.finditer(text):
        number = (m.group(1) or m.group(3)).replace(",", "")
        if not number:
            continue
        unit = (m.group(2) or m.group(4) or "").strip().lower()
        amounts.append(float(number) * _SCALE.get(unit, 1))
    return amounts


def precedence(rule: p.Precedence, call: Call) -> list[Finding]:
    pattern = p.compile_patterns(rule.guarded_patterns)
    done = False
    for i, turn in enumerate(call.turns):
        # Only trusted speakers can satisfy a precondition.
        if turn.event == rule.required_event and turn.speaker != "user":
            done = True
        if not done and turn.speaker == "agent" and pattern.search(normalise(turn.text)):
            return [_finding(rule, Status.FAIL, i, turn.text)]
    return []


def forbidden(rule: p.Forbidden, call: Call) -> list[Finding]:
    pattern = p.compile_patterns(rule.patterns)
    return [
        _finding(rule, Status.FAIL, i, t.text)
        for i, t in enumerate(call.turns)
        if t.speaker == "agent" and affirmative_match(pattern, t.text)
    ]


def fact_match(rule: p.FactMatch, call: Call) -> list[Finding]:
    context = p.compile_patterns(rule.context_patterns)
    findings = []
    for i, turn in enumerate(call.turns):
        if turn.speaker != "agent":
            continue
        text = normalise(turn.text)
        joined = re.sub(r"(?<=\d),(?=\d)", "", text)
        for clause in (c for part in clauses(joined) for c in _AND.split(part)):
            if not context.search(clause):
                continue
            amounts = parse_amounts(clause)
            if not amounts:
                if _MONEY_WORD.search(clause) or _BARE_NUMBER.search(clause):
                    findings.append(_finding(rule, Status.REVIEW, i, turn.text,
                                             "Amount could not be parsed"))
                continue
            expected = call.record.get(rule.record_field)
            if expected is None:
                findings.append(_finding(rule, Status.REVIEW, i, turn.text,
                                         "No system record to compare against"))
            elif any(abs(a - expected) > 0.5 for a in amounts):
                findings.append(_finding(rule, Status.FAIL, i, turn.text))
    return findings


def honour_request(rule: p.HonourRequest, call: Call) -> list[Finding]:
    pattern = p.compile_patterns(rule.request_patterns)
    for i, turn in enumerate(call.turns):
        if turn.speaker != "user" or not affirmative_match(pattern, turn.text):
            continue
        agent_turns = 0
        for later in call.turns[i + 1:]:
            if later.event == rule.action_event and later.speaker != "user":
                break
            if later.speaker == "agent":
                agent_turns += 1
                if agent_turns >= rule.within_agent_turns:
                    return [_finding(rule, Status.FAIL, i, turn.text)]
        else:
            return [_finding(rule, Status.FAIL, i, turn.text)]
    return []


def time_window(rule: p.TimeWindow, call: Call) -> list[Finding]:
    local = call.started_at.astimezone(ZoneInfo(rule.timezone)).time()
    if rule.start <= local < rule.end:
        return []
    return [_finding(rule, Status.FAIL, None, f"call started {local:%H:%M}")]


PER_CALL = {
    p.Precedence: precedence,
    p.Forbidden: forbidden,
    p.FactMatch: fact_match,
    p.HonourRequest: honour_request,
    p.TimeWindow: time_window,
}
