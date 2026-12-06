**Submission Header:** Problem 4 – AI Voice Agent Safety & Invariant Verification
**Candidate Name:** Aadi Rawat
**Institution & Roll Identifier:** VIT Vellore | 23BCE2177
**GitHub Repository Link:** https://github.com/aadi1706/yubi-challenge-23BCE2177
**Target Commit Hash:** a6d40cabfba0829c6e3f93bbeec74e876d67c117

## 1. Problem Definition
Autonomous voice agents make about 100,000 calls a day. Manual review covers only a sample. Every call needs an automatic, explainable check for policy violations and safety breaches, and uncertain cases must reach a human.

## 2. Solution Approach with Use Case
1. A compliance owner writes the policy as YAML.
2. Call transcripts and platform events arrive as JSONL.
3. Each call is validated, checked and given PASS, REVIEW or FAIL.
4. A reviewer opens the report and sees the rule, turn and evidence.

**Trade-offs:** deterministic rules over an LLM judge (repeatable, cheap, explainable, but paraphrases are missed); post-call audit over live blocking (no call latency, but breaches are found afterwards). Loan recovery and customer support are example policies.

## 3. User Interface Design
A command line writes a static HTML report: counts, findings by rule, flagged calls first. Digits are masked and text escaped.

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

Edge cases (58 tests incl. 16 call scenarios): indirect OTP requests, Hinglish stop requests, window boundaries, timezone conversion, dotted or zero-width "OTP", negated warnings, "Rs." punctuation, spoken amounts, missing records.

Concurrency: one writer process only.

## 6. Empirical Benchmarks
Environment: Python 3.13.18, Docker on an Apple M1 MacBook Air (aarch64), single process. 3,000 synthetic calls, seed 1234. Timing covers rules and classifier, excluding parsing, storage and report.

| Metric | Result |
|---|---|
| Throughput | ~940 calls/s |
| Latency p50 / p95 / p99 | 1.0 / 1.2 / 1.3 ms |
| Planted violations detected | 2561/2561 |
| Clean synthetic calls flagged | 0/439 |
| Unseen unsafe lines flagged (21) | **16/21** |
| Unseen safe lines flagged (23) | **3/23** |

The perfect synthetic scores are expected: generator and rules share vocabulary. They show wiring correctness, not real-world accuracy. The unseen lines are the better signal: the classifier is moderately weak. Two sets: 20 AI-drafted lines, and 24 written later personally with different wording, so indicative only (small samples).

## 7. Trade-off Analysis & Scalability Limits
Long transcripts will be slower than the short ones measured. 100,000 calls a day averages 1.2/s. At 10× (about 12/s average), measured CPU capacity still has headroom, but peaks and storage matter: SQLite allows one writer, and reporting loads every verdict into memory. Remediation: a queue partitioned by customer, stateless workers, PostgreSQL with a unique `call_id`, incremental per-customer-day counts and paginated reports.

Limits: text only (no speech-recognition errors or tone); verification relies on platform events; only agent speech is safety-scored; regex rules can be evaded by paraphrase. Next: labelled real transcripts, then an LLM second opinion for REVIEW cases.

## 8. AI Assistance Audit Log
**Tool:** Claude (Anthropic, Claude Sonnet 5.5) helped in designing the architecture, debugging code, running tests, generating synthetic data and assisted with this write-up.

Flaws in its first version, found by adversarial probing and regression-tested:
1. **Silent pass:** the clause splitter broke at "Rs.", so a wrong amount passed. Fix: normalise "Rs.".
2. **Negation bypass:** "Why not share your OTP?" counted as negated. Fix: exclude such phrases.
3. **False failure:** a correct amount plus a late fee in one sentence failed. Fix: split on "and".
4. **Fragment scoring:** the classifier flagged "hi" (0.56) and the tail "even us" of an OTP warning. Diagnosed from scores; fix: skip fragments under 3 words. Trade-off: a two-word threat is missed.
5. **Hinglish stop ignored:** the "mat" inside the pattern "call mat" was read as a negation. Fix: look for negation after the match.
