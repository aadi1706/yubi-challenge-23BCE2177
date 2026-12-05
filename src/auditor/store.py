"""SQLite store. call_id is the primary key, so retries cannot duplicate verdicts.

Frequency limits depend on other calls, so they are derived at read time. This
makes results independent of arrival order, including late-arriving calls.
"""
import hashlib
import sqlite3
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

from .models import Call, Finding, Status, Verdict, overall
from .policy import Frequency, Policy


CONFLICT = "input.conflicting_duplicate"


class Store:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS calls (call_id TEXT PRIMARY KEY, "
            "customer_id TEXT, started_at REAL, digest TEXT, verdict TEXT)"
        )

    def save(self, verdict: Verdict, call: Call | None = None) -> None:
        digest = hashlib.sha256(call.model_dump_json().encode()).hexdigest() if call else ""
        row = self.db.execute("SELECT digest, verdict FROM calls WHERE call_id = ?",
                              (verdict.call_id,)).fetchone()
        if row is None:
            self.db.execute(
                "INSERT INTO calls VALUES (?, ?, ?, ?, ?)",
                (verdict.call_id, call.customer_id if call else None,
                 call.started_at.timestamp() if call else None,
                 digest, verdict.model_dump_json()))
        elif row[0] != digest:
            # Same id, different content: keep the first and escalate it.
            old = Verdict.model_validate_json(row[1])
            if not any(f.rule_id == CONFLICT for f in old.findings):
                old.findings.append(Finding(
                    rule_id=CONFLICT, status=Status.REVIEW, turn=None,
                    message="Same call_id received with different content"))
                old.status = overall(old.findings)
                self.db.execute("UPDATE calls SET verdict = ? WHERE call_id = ?",
                                (old.model_dump_json(), old.call_id))

    def commit(self) -> None:
        self.db.commit()

    def results(self, policy: Policy) -> list[Verdict]:
        rows = self.db.execute(
            "SELECT call_id, customer_id, started_at, verdict FROM calls "
            "ORDER BY started_at, call_id").fetchall()
        verdicts = {r[0]: Verdict.model_validate_json(r[3]) for r in rows}
        for rule in (r for r in policy.rules if isinstance(r, Frequency)):
            seen: dict[tuple, int] = defaultdict(int)
            zone = ZoneInfo(rule.timezone)
            for call_id, customer, started, _ in rows:
                if customer is None:
                    continue
                key = (customer, datetime.fromtimestamp(started, zone).date())
                seen[key] += 1
                if seen[key] > rule.max_calls_per_day:
                    verdict = verdicts[call_id]
                    verdict.findings.append(Finding(
                        rule_id=rule.id, status=Status.FAIL, turn=None,
                        message=rule.description))
                    verdict.status = overall(verdict.findings)
        return [verdicts[k] for k in sorted(verdicts)]

