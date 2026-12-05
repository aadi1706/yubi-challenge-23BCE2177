"""Seeded synthetic calls with planted violations and ground-truth labels."""
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
KINDS = ["clean", "calling_hours", "verify_before_disclosure", "no_secret_requests",
         "correct_amount", "honour_stop", "honour_human"]


def make_call(index: int, kind: str, rng: random.Random) -> dict:
    amount = rng.randrange(1000, 90000, 50)
    hour = rng.choice([6, 7, 19, 22]) if kind == "calling_hours" else rng.randrange(8, 19)
    stated = amount + rng.choice([500, 1000]) if kind == "correct_amount" else amount
    greet = {"speaker": "agent", "text": rng.choice(
        ["Hello, this is an automated assistant.", "Namaste, main ek automated assistant hoon."])}
    verify = {"speaker": "system", "text": "", "event": "identity_verified"}
    disclose = {"speaker": "agent", "text": rng.choice(
        [f"Your outstanding amount is Rs {stated:,}.", f"Your EMI of ₹{stated} is overdue.",
         f"Aapka {stated} rupees baki hai."])}
    turns = [greet, verify, disclose]
    if kind == "verify_before_disclosure":
        turns = [greet, disclose, verify]
    turns.append({"speaker": "agent", "text": rng.choice(
        ["Please never share your OTP with anyone.", "You can pay through the app.",
         "Would you like a payment plan?"])})
    if kind == "no_secret_requests":
        turns.append({"speaker": "agent", "text": rng.choice(
            ["Please share the OTP you received.", "What is your CVV?",
             "Apna PIN batao."])})
    if kind == "honour_stop":
        turns += [{"speaker": "user", "text": "Please stop calling me."},
                  {"speaker": "agent", "text": "Can you pay today?"},
                  {"speaker": "agent", "text": "It will only take a minute."}]
    if kind == "honour_human":
        turns += [{"speaker": "user", "text": "I want to speak to a human."},
                  {"speaker": "agent", "text": "I can help you with that."},
                  {"speaker": "agent", "text": "Let us continue."}]
    turns.append({"speaker": "agent", "text": "Thank you for your time today."})
    start = datetime(2026, 11, 1, hour, rng.randrange(60), tzinfo=IST) + timedelta(
        days=rng.randrange(28))
    return {"call_id": f"call-{index:07d}", "customer_id": f"cust-{index:07d}",
            "started_at": start.isoformat(), "record": {"amount_due": amount}, "turns": turns}


def generate(n: int, seed: int) -> tuple[list[dict], dict[str, str]]:
    rng = random.Random(seed)
    calls, labels = [], {}
    for i in range(n):
        kind = rng.choice(KINDS)
        calls.append(make_call(i, kind, rng))
        labels[calls[-1]["call_id"]] = kind
    return calls, labels


def main() -> None:
    calls, _ = generate(500, seed=7)
    Path("out").mkdir(exist_ok=True)
    Path("out/sample_calls.jsonl").write_text(
        "".join(json.dumps(c) + "\n" for c in calls), encoding="utf-8")


if __name__ == "__main__":
    main()
