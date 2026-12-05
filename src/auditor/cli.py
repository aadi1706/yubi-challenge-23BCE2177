"""Command line: audit a JSONL file of calls against a policy pack."""
import argparse
import json
from collections import Counter
from pathlib import Path

from .engine import Engine
from .models import Call
from .policy import load_policy
from .report import render
from .safety import SafetyModel
from .store import Store


def run(policy_path: str, calls_path: str, out_dir: str, training: str) -> Counter:
    policy = load_policy(policy_path)
    engine = Engine(policy, SafetyModel(training))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    store = Store(str(out / f"{policy.name}.db"))
    with open(calls_path, encoding="utf-8", errors="replace") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            parsed = Engine.parse(line, line_no)
            if isinstance(parsed, Call):
                store.save(engine.audit(parsed), parsed)
            else:
                store.save(parsed)
    store.commit()
    verdicts = store.results(policy)
    (out / f"{policy.name}.jsonl").write_text(
        "".join(v.model_dump_json() + "\n" for v in verdicts), encoding="utf-8")
    (out / f"{policy.name}.html").write_text(render(verdicts, policy.name), encoding="utf-8")
    return Counter(v.status.value for v in verdicts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", required=True)
    parser.add_argument("--calls", required=True)
    parser.add_argument("--out", default="out")
    parser.add_argument("--training", default="data/safety_train.jsonl")
    args = parser.parse_args()
    counts = run(args.policy, args.calls, args.out, args.training)
    print(json.dumps({"policy": args.policy, **counts}))


if __name__ == "__main__":
    main()
