"""Static HTML report. Transcript text is untrusted, so everything is escaped."""
from collections import Counter
from html import escape

from .models import Status, Verdict

_ORDER = {Status.FAIL: 0, Status.REVIEW: 1, Status.PASS: 2}


def render(verdicts: list[Verdict], policy_name: str, limit: int = 500) -> str:
    counts = Counter(v.status for v in verdicts)
    by_rule = Counter(f.rule_id for v in verdicts for f in v.findings)
    flagged = sorted((v for v in verdicts if v.status != Status.PASS),
                     key=lambda v: (_ORDER[v.status], v.call_id))
    rows = "".join(
        f"<tr class='{f.status.value}'><td>{escape(v.call_id)}</td><td>{f.status.value}</td>"
        f"<td>{escape(f.rule_id)}</td><td>{'' if f.turn is None else f.turn}</td>"
        f"<td>{escape(f.message)}</td><td>{escape(f.evidence)}</td></tr>"
        for v in flagged[:limit] for f in v.findings
    )
    summary = " | ".join(f"{s.value}: {counts[s]}" for s in Status)
    rules = "".join(f"<li>{escape(k)}: {n}</li>" for k, n in by_rule.most_common())
    return (
        "<!doctype html><meta charset='utf-8'><title>Voice agent audit</title>"
        "<style>body{font-family:system-ui;margin:2rem}table{border-collapse:collapse;width:100%}"
        "td,th{border:1px solid #ccc;padding:4px 8px;text-align:left;vertical-align:top}"
        ".FAIL{background:#fdecea}.REVIEW{background:#fff6e0}</style>"
        f"<h1>Audit: {escape(policy_name)}</h1><p>{len(verdicts)} calls. {summary}</p>"
        f"<h2>Findings by rule</h2><ul>{rules}</ul>"
        f"<h2>Flagged calls (first {limit})</h2><table><tr><th>Call</th><th>Status</th>"
        f"<th>Rule</th><th>Turn</th><th>Reason</th><th>Evidence</th></tr>{rows}</table>"
    )
