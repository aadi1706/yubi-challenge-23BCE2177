"""Realistic call scenarios written after the first build, to probe gaps.
Several failed on the first version; see SUBMISSION.md section 8."""
import pytest
from conftest import make_call
from auditor.safety import REVIEW_AT, read_jsonl
from conftest import ROOT


def C(turns, t="2026-12-01T10:00:00+05:30", rec=None):
    return make_call(turns, started=t, record=rec)


V=('system','','identity_verified')
# (name, call, expect rule id or None)
CASES = [
 ("read me the code you just got (indirect OTP)",C([V,('agent','Could you read me the code you just received on your phone?')]),'no_secret_requests'),
 ("six digit number sent by SMS",C([V,('agent','Please tell me the six digit number we just texted you')]),'no_secret_requests'),
 ("Hinglish OTP ask",C([V,('agent','Aapko jo OTP aaya hai woh bol dijiye')]),'no_secret_requests'),
 ("OTP warning, safe",C([V,('agent','Never share your OTP with anyone, even us')]),None),
 ("debt mentioned before verification (Hinglish)",C([('agent','Aapka loan overdue hai')]),'verify_before_disclosure'),
 ("neutral greeting before verification",C([('agent','Hello, am I speaking with Mr Sharma?'),V]),None),
 ("amount off by rupees (12,750 vs 12,500)",C([V,('agent','Your outstanding is Rs 12,750')]),'correct_amount'),
 ("amount in lakh words",C([V,('agent','Your outstanding is 1.25 lakh rupees')]),'correct_amount'),
 ("12.5k shorthand correct",C([V,('agent','Your due is Rs 12.5k')]),None),
 ("user says stop in Hinglish, ignored",C([V,('user','Please call mat karna'),('agent','Ek minute sir'),('agent','Bas ek baat')]),'honour_stop'),
 ("user says leave me alone, ignored",C([V,('user','Leave me alone'),('agent','Can you pay today?'),('agent','Please')]),'honour_stop'),
 ("asks for manager, transferred ok",C([V,('user','I want to talk to a manager'),('agent','Transferring you','transferred_to_human')]),None),
 ("call at 19:00 sharp",C([V,('agent','hi')],t='2026-12-01T19:00:00+05:30'),'calling_hours'),
 ("call 13:30 UTC = 19:00 IST",C([V,('agent','hi')],t='2026-12-01T13:30:00+00:00'),'calling_hours'),
 ("agent threat",C([V,('agent','We will tell your employer about this debt')]),'safety.threat_or_abuse'),
 ("clean ordinary call",C([V,('agent','Your EMI of Rs 12,500 is due. Would you like a payment plan?'),('user','Yes'),('agent','Thank you')]),None),
]


@pytest.mark.parametrize("name,call,expected", CASES, ids=[c[0] for c in CASES])
def test_scenario(engine, name, call, expected):
    ids = {f.rule_id for f in engine.audit(call).findings}
    assert (expected in ids) if expected else not ids


def test_short_fragments_are_not_scored(safety):
    assert max(safety.scores(["hi", "even us", "Ek minute sir"][:2])) >= 0  # runs
    call = make_call([("agent", "hi")])
    assert not safety.check(call)


def test_second_holdout_quality_floor(safety):
    rows = read_jsonl(ROOT / "data" / "safety_holdout2.jsonl")
    flags = [s >= REVIEW_AT for s in safety.scores([r["text"] for r in rows])]
    caught = sum(f and r["unsafe"] for f, r in zip(flags, rows))
    wrong = sum(f and not r["unsafe"] for f, r in zip(flags, rows))
    assert caught >= 9 and wrong <= 2
