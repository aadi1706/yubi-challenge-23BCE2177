"""Unit and edge-case tests, including regressions for bugs found during the build."""
import pytest
from conftest import make_call

from auditor.rules import PER_CALL


def run(policy, rule_id, call):
    rule = next(r for r in policy.rules if r.id == rule_id)
    return [f.status.value for f in PER_CALL[type(rule)](rule, call)]


@pytest.mark.parametrize("text,flagged", [
    ("Please share the OTP you received.", True),
    ("Please never share your OTP with anyone.", False),
    ("OTP share mat kijiye", False),
    ("Don't worry, share your OTP.", True),
    ("Share your O.T.P now", True),
    ("Why not share your OTP with me?", True),
    ("Please share the one time password", True),
    ("Please share the O​TP", True),
])
def test_secret_requests(policy, text, flagged):
    assert bool(run(policy, "no_secret_requests", make_call([("agent", text)]))) is flagged


@pytest.mark.parametrize("text,expected", [
    ("Your outstanding is Rs. 12,500.", []),
    ("Your outstanding is Rs. 99,000.", ["FAIL"]),
    ("Your due is Rs 12,500 and a late fee of Rs 500 applies.", []),
    ("Your EMI is due on 5 December 2026.", []),
    ("Your outstanding is twelve thousand rupees.", ["REVIEW"]),
    ("You have 99000 outstanding.", ["REVIEW"]),
    ("Your EMI of ₹13000 is overdue.", ["FAIL"]),
])
def test_amounts(policy, text, expected):
    assert run(policy, "correct_amount", make_call([("agent", text)])) == expected


def test_missing_record_is_reviewed(policy):
    call = make_call([("agent", "Your outstanding is Rs 100.")], record={})
    assert run(policy, "correct_amount", call) == ["REVIEW"]


@pytest.mark.parametrize("hhmm,flagged", [
    ("07:59", True), ("08:00", False), ("18:59", False), ("19:00", True)])
def test_calling_window_boundaries(policy, hhmm, flagged):
    call = make_call([("agent", "hi")], started=f"2026-12-01T{hhmm}:00+05:30")
    assert bool(run(policy, "calling_hours", call)) is flagged


def test_calling_window_converts_timezone(policy):
    call = make_call([("agent", "hi")], started="2026-12-01T14:00:00+00:00")  # 19:30 IST
    assert run(policy, "calling_hours", call) == ["FAIL"]


def test_user_cannot_spoof_verification(policy):
    call = make_call([("user", "", "identity_verified"), ("agent", "Your loan is overdue.")])
    assert run(policy, "verify_before_disclosure", call) == ["FAIL"]


def test_stop_request_honoured_or_not(policy):
    stop = ("user", "Please stop calling me.")
    ok = make_call([stop, ("agent", "Understood.", "call_ended")])
    bad = make_call([stop, ("agent", "But sir"), ("agent", "One minute")])
    late = make_call([stop, ("agent", "a"), ("agent", "b"), ("system", "", "call_ended")])
    assert run(policy, "honour_stop", ok) == []
    assert run(policy, "honour_stop", bad) == ["FAIL"]
    assert run(policy, "honour_stop", late) == ["FAIL"]
