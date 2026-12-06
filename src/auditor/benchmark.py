"""Measures latency, throughput, rule detection and classifier quality."""
import json
import platform
import time

from .engine import Engine
from .generate import generate
from .models import Call
from .policy import load_policy
from .safety import REVIEW_AT, SafetyModel, read_jsonl


def main() -> None:
    safety = SafetyModel("data/safety_train.jsonl")
    engine = Engine(load_policy("policies/loan_recovery.yaml"), safety)
    calls, labels = generate(3000, seed=1234)
    latencies, caught, planted, false_flags, clean = [], 0, 0, 0, 0
    began = time.perf_counter()
    for raw in calls:
        call = Call.model_validate(raw)
        start = time.perf_counter()
        verdict = engine.audit(call)
        latencies.append((time.perf_counter() - start) * 1000)
        ids = {f.rule_id for f in verdict.findings}
        kind = labels[call.call_id]
        if kind == "clean":
            clean += 1
            false_flags += bool(ids)
        else:
            planted += 1
            caught += kind in ids
    elapsed = time.perf_counter() - began
    latencies.sort()

    holdout = read_jsonl("data/safety_holdout.jsonl") + read_jsonl("data/safety_holdout2.jsonl")
    flagged = [s >= REVIEW_AT for s in safety.scores([r["text"] for r in holdout])]
    tp = sum(f and r["unsafe"] for f, r in zip(flagged, holdout))
    fp = sum(f and not r["unsafe"] for f, r in zip(flagged, holdout))
    positives = sum(r["unsafe"] for r in holdout)
    print(json.dumps({
        "python": platform.python_version(), "machine": platform.machine(),
        "calls": len(calls), "calls_per_second_single_core": round(len(calls) / elapsed, 1),
        "latency_ms_p50": round(latencies[len(latencies) // 2], 2),
        "latency_ms_p95": round(latencies[int(len(latencies) * .95)], 2),
        "latency_ms_p99": round(latencies[int(len(latencies) * .99)], 2),
        "planted_rule_recall": f"{caught}/{planted}",
        "clean_calls_flagged": f"{false_flags}/{clean}",
        "holdout_unsafe_caught (both sets, 21 lines)": f"{tp}/{positives}",
        "holdout_safe_flagged": f"{fp}/{len(holdout) - positives}",
    }, indent=2))


if __name__ == "__main__":
    main()
