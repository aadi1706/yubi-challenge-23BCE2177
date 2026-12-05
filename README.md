# Voice Agent Auditor (Problem 4)

Policy-driven post-call audit of voice agent transcripts. Each call gets PASS, REVIEW or FAIL,
with the rule and turn responsible.

## Run
```
make run
```
Builds the container, runs the tests, generates 500 sample calls, audits them under both example
policies and prints benchmarks. Reports are written to `out/*.html`.

Without Docker (Python 3.13):
```
pip install -r requirements.txt -r requirements-dev.txt
PYTHONPATH=src sh scripts/run.sh
```

## Audit your own calls
```
PYTHONPATH=src python -m auditor.cli --policy policies/loan_recovery.yaml --calls calls.jsonl
```
One JSON object per line:
```json
{"call_id":"c1","customer_id":"u1","started_at":"2026-12-01T10:00:00+05:30",
 "record":{"amount_due":12500},
 "turns":[{"speaker":"system","text":"","event":"identity_verified"},
          {"speaker":"agent","text":"Your outstanding is Rs 12,500."}]}
```
Use a fresh `--out` directory for each independent data set: verdicts are kept per `call_id`.

## Execution flow
```
JSONL -> strict validation -> rules from YAML + safety classifier -> SQLite (one row per call_id)
      -> cross-call frequency check -> JSONL verdicts + HTML report
```

## Layout
| Path | Purpose |
|---|---|
| `src/auditor/policy.py` | Rule schema and YAML loading |
| `src/auditor/rules.py` | Per-call rule checks |
| `src/auditor/safety.py` | Threat and abuse classifier |
| `src/auditor/store.py` | Idempotency and call frequency |
| `policies/` | Example policies (not any company's actual rules) |
| `data/make_data.py` | Synthetic training and holdout text |

Rule types: `precedence`, `forbidden`, `fact_match`, `honour_request`, `time_window`, `frequency`.
A new rule of these types needs only YAML. A new type needs code.
