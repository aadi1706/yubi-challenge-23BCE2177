#!/bin/sh
# Tests, sample data, audit under both policies, benchmark.
set -e
python -m pytest -q -p no:cacheprovider
python -m auditor.generate
python -m auditor.cli --policy policies/loan_recovery.yaml --calls out/sample_calls.jsonl
python -m auditor.cli --policy policies/customer_support.yaml --calls out/sample_calls.jsonl
python -m auditor.benchmark
