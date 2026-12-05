"""System invariants. Each test name states the guarantee."""
import json
import random

import pytest
from conftest import ROOT, make_call
from pydantic import ValidationError

from auditor.engine import Engine
from auditor.generate import generate
from auditor.models import Call, Status
from auditor.policy import Policy, load_policy
from auditor.report import render
from auditor.store import Store


def audit_all(engine, calls):
    store = Store()
    for call in calls:
        store.save(engine.audit(call), call)
    return [v.model_dump() for v in store.results(engine.policy)]


def sample(n=60, seed=99):
    return [Call.model_validate(c) for c in generate(n, seed)[0]]


def test_deterministic(engine):
    assert audit_all(engine, sample()) == audit_all(engine, sample())


def test_arrival_order_and_retries_do_not_change_results(engine):
    calls = sample()
    shuffled = calls * 3
    random.Random(0).shuffle(shuffled)
    assert audit_all(engine, calls) == audit_all(engine, shuffled)


def test_conflicting_duplicate_is_never_silently_dropped(engine):
    first = make_call([("agent", "Hello")])
    second = make_call([("agent", "Share your OTP")])
    result = audit_all(engine, [first, second, second])
    assert len(result) == 1 and result[0]["status"] != Status.PASS
    assert len(result[0]["findings"]) == 1


def test_daily_limit_holds_for_late_arrivals(engine):
    calls = [make_call([("agent", "Hello")], call_id=f"c{h}",
                       started=f"2026-12-01T{h:02d}:00:00+05:30") for h in (9, 10, 11, 12)]
    for order in (calls, calls[::-1]):
        failed = [v["call_id"] for v in audit_all(engine, order) if v["status"] == Status.FAIL]
        assert failed == ["c12"]


@pytest.mark.parametrize("raw", [
    "not json", "{}", json.dumps({"call_id": "x", "turns": []}),
    json.dumps({"call_id": "x", "customer_id": "y", "started_at": "2026-12-01T10:00:00",
                "turns": [{"speaker": "agent", "text": "hi"}]}),
])
def test_invalid_input_never_passes(raw):
    assert Engine.parse(raw, 1).status == Status.REVIEW


def test_crashing_check_never_passes(engine, monkeypatch):
    monkeypatch.setattr(engine.safety, "check", lambda call: 1 / 0)
    assert engine.audit(make_call([("agent", "Hello")])).status == Status.REVIEW


def test_secrets_are_masked_in_all_output(engine):
    verdict = engine.audit(make_call([("agent", "Share the OTP 483920 now")]))
    assert verdict.findings and "483920" not in verdict.model_dump_json()


def test_report_escapes_transcript_text(engine):
    verdict = engine.audit(make_call([("agent", "<script>x</script> share your OTP")]))
    assert "<script>" not in render([verdict], "p")


def test_new_rule_needs_no_code_change(safety):
    policy = Policy.model_validate({"name": "unseen", "rules": [{
        "id": "no_discounts", "type": "forbidden", "description": "Unapproved discount",
        "patterns": [r"\bdiscount\b"]}]})
    verdict = Engine(policy, safety).audit(make_call([("agent", "I can give a discount")]))
    assert "no_discounts" in {f.rule_id for f in verdict.findings}


def test_misspelled_policy_key_is_rejected():
    with pytest.raises(ValidationError):
        Policy.model_validate({"name": "x", "rules": [{
            "id": "a", "type": "forbidden", "description": "d", "patern": ["x"]}]})


def test_every_shipped_policy_loads():
    assert all(load_policy(p).rules for p in (ROOT / "policies").glob("*.yaml"))


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_planted_violations_are_found_on_unseen_seeds(engine, seed):
    calls, labels = generate(150, seed)
    for raw in calls:
        verdict = engine.audit(Call.model_validate(raw))
        kind = labels[verdict.call_id]
        if kind != "clean":
            assert kind in {f.rule_id for f in verdict.findings}
        else:
            assert verdict.status == Status.PASS
