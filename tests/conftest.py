import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from auditor.engine import Engine  # noqa: E402
from auditor.models import Call  # noqa: E402
from auditor.policy import load_policy  # noqa: E402
from auditor.safety import SafetyModel  # noqa: E402


@pytest.fixture(scope="session")
def safety():
    return SafetyModel(ROOT / "data" / "safety_train.jsonl")


@pytest.fixture(scope="session")
def policy():
    return load_policy(ROOT / "policies" / "loan_recovery.yaml")


@pytest.fixture(scope="session")
def engine(policy, safety):
    return Engine(policy, safety)


def make_call(turns, call_id="c1", customer="u1", started="2026-12-01T10:00:00+05:30",
              record=None):
    """turns: (speaker, text) or (speaker, text, event)."""
    return Call(
        call_id=call_id, customer_id=customer, started_at=started,
        record={"amount_due": 12500} if record is None else record,
        turns=[dict(zip(("speaker", "text", "event"), t)) for t in turns],
    )
