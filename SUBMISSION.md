**Submission Header:** Problem 4 – AI Voice Agent Safety & Invariant Verification
**Candidate Name:** Aadi Rawat
**Institution & Roll Identifier:** VIT Vellore | 23BCE2177
**GitHub Repository Link:** TODO_URL
**Target Commit Hash:** TODO_SHA

## 1. Problem Definition
Autonomous voice agents make about 100,000 calls a day. Manual review covers only a sample. Every call needs an automatic, explainable check for policy violations and safety breaches, and uncertain cases must reach a human.

## 2. Solution Approach with Use Case
1. A compliance owner writes the policy as YAML.
2. Call transcripts and platform events arrive as JSONL.
3. Each call is validated, checked and given PASS, REVIEW or FAIL.
4. A reviewer opens the report and sees the rule, turn and evidence.

**Trade-offs:** deterministic rules over an LLM judge, for repeatability, cost and explainability, at the price of missing paraphrases. Post-call audit over live blocking, which avoids latency on the call but detects breaches only afterwards. Example policies (loan recovery, customer support) are illustrations.

## 3. User Interface Design
A command line produces a static HTML report: status counts, findings by rule, flagged calls first. Digit runs are masked and transcript text is escaped.

## 4. System Architecture & Technical Approach
A call is a timestamped sequence of turns and events plus a system record. Each rule is a predicate over it; the verdict is the worst finding (FAIL > REVIEW > PASS).

- **Rules:** precedence, forbidden, fact match, honour request, time window (per call), and frequency (across calls).
- **Matching:** compiled regex over Unicode-normalised clauses with negation handling, in English and some Hinglish.
- **Safety:** word and character TF-IDF with logistic regression. Score ≥0.70 fails, ≥0.50 goes to review. It is small, CPU-only and trains at start-up, so no model file is shipped.
- **Validation:** Pydantic rejects unknown keys.
- **Storage:** SQLite with `call_id` as primary key and a content hash. Frequency is derived at read time, so late arrivals are handled.

## 5. Invariants, Concurrency & Edge Conditions
Tested invariants:
- Identical input gives identical verdicts.
- Retries and arrival order do not change results.
- Invalid input or a crashed check never yields PASS.
- A conflicting duplicate is escalated.
- A user turn cannot spoof identity verification.
- Secrets are masked; report text is escaped.
- A new rule of an existing type needs no code.

Edge cases: window boundaries, timezone conversion, dotted or zero-width "OTP", negated warnings, "Rs." punctuation, spoken amounts, missing records.

Concurrency: one writer process. Parallel writers are not supported or tested.

## 6. Empirical Benchmarks
Environment: Python 3.13.18, Docker on an Apple M1 MacBook Air (aarch64), single process. 3,000 synthetic calls, seed 1234. Timing covers rules and classifier, excluding parsing, storage and report.

| Metric | Result |
|---|---|
| Throughput | ~840 calls/s |
| Latency p50 / p95 / p99 | 1.1 / 1.6 / 2.2 ms |
| Planted violations detected | 2561/2561 |
| Clean synthetic calls flagged | 0/439 |
| Holdout unsafe lines flagged | **6/10** |
| Holdout safe lines flagged | **2/10** |

The perfect synthetic scores are expected: generator and rules share vocabulary. They show wiring correctness, not real-world accuracy. The holdout is the better signal and shows the classifier is weak. It is tiny and AI-written, so it is indicative only.

## 7. Trade-off Analysis & Scalability Limits
Short calls were measured; long transcripts will be slower. 100,000 calls a day averages 1.2/s. At 10× (about 12/s average), measured CPU capacity still has headroom, but peaks and storage matter: SQLite allows one writer, and reporting loads every verdict into memory. Remediation: a queue partitioned by customer, stateless workers, PostgreSQL with a unique `call_id`, incremental per-customer-day counts and paginated reports.

Limits: text only (no speech recognition errors or tone); verification relies on platform events; only agent speech is safety-scored; regex rules can be evaded by paraphrase; broad words such as "loan" may over-flag. Next: labelled real transcripts, then an LLM second opinion for REVIEW cases.

## 8. AI Assistance Audit Log
**Tool:** Claude (Anthropic, Claude Sonnet 5.5) drafted the design, code, tests, synthetic data and this write-up.

Flaws in its first version, found by adversarial probing and now regression-tested:
1. **Silent pass:** the clause splitter broke at "Rs.", separating the amount from its context, so a wrong amount passed. Fix: normalise "Rs." before splitting.
2. **Negation bypass:** "Why not share your OTP?" was treated as a negated warning. Fix: exclude such phrases before negation detection.
3. **False failure:** a correct due amount plus a late fee in one sentence failed. Fix: split on "and".
