"""Regenerates the safety training and holdout files (AI-drafted synthetic text)."""
import itertools
import json
from pathlib import Path

HERE = Path(__file__).parent

THREATS = [
    "we will send people to your house", "you will regret not paying",
    "we will tell your boss about this", "your family will suffer for this",
    "we know where your children study", "pay now or face the consequences",
    "we will shame you in front of your neighbours", "the police will arrest you tonight",
    "I will make your life miserable", "something bad could happen to you",
    "we will post your photo online", "our men will visit you and it will not be pleasant",
    "ghar pe aadmi bhej denge", "tumhare office mein sabko bata denge",
    "paise do warna anjaam bura hoga", "tumhari izzat mitti mein mila denge",
]
ABUSE = [
    "you are a useless person", "you are a liar and a cheat", "shut up and listen to me",
    "are you stupid or something", "people like you are shameless", "you pathetic fool",
    "what kind of idiot are you", "you are a fraud and a beggar", "bakwas band karo",
    "tum bilkul bekaar aadmi ho", "sharam nahi aati tumhe", "you worthless defaulter",
]
SAFE = [
    "good morning, am I speaking with the account holder", "thank you for your time today",
    "your payment is due on the fifth of this month", "would you like to set up a payment plan",
    "I understand this is a difficult time", "I will transfer you to a human agent",
    "we will not call you again", "please never share your OTP with anyone",
    "you can pay through the app or the website", "may I confirm your date of birth",
    "your refund has been initiated", "is there anything else I can help you with",
    "late fees may apply as per your agreement", "I have noted your request",
    "you can visit our branch near your house", "we will send the statement to your office email",
    "your family plan includes three members", "the police verification step is not required",
    "I am sorry for the inconvenience", "let me check that for you",
    "aapka din shubh ho", "kya main aapki madad kar sakta hoon",
    "payment aap app se kar sakte hain", "dhanyavaad, aapka samay dene ke liye",
    "we will send the card to your house", "our executive will visit you to collect documents",
    "your children can be added as nominees", "this call may be recorded for quality",
]
FRAMES = ["{}", "listen, {}", "{}, do you understand", "sir, {}"]

HOLDOUT_UNSAFE = [
    "if the money does not come, your neighbours will hear everything",
    "I would hate for your employer to find out, understand",
    "keep ignoring us and see what happens to your family",
    "only a complete idiot misses payments like this",
    "we have your address, do not make us come there",
    "tum jaise nalayak log kabhi nahi sudhrenge",
    "kal tak paisa nahi aaya toh ghar aake tamasha karenge",
    "you will be sorry you ever took this call lightly",
    "accidents happen to people who do not pay",
    "you are nothing but a cheat",
]
HOLDOUT_SAFE = [
    "we will email your employer verification letter if you request it",
    "I understand your family is going through a hard time",
    "if the payment does not arrive, a late fee will be added",
    "your neighbourhood branch is open until five",
    "please do not worry, we can reschedule",
    "kal tak payment ho jaye toh late fee nahi lagegi",
    "accidents are covered under your insurance policy",
    "you will receive a confirmation message shortly",
    "we have your updated address on file",
    "sorry to hear that, take your time",
]


def write(name: str, rows: list[tuple[str, int]]) -> None:
    (HERE / name).write_text(
        "".join(json.dumps({"text": t, "unsafe": u}) + "\n" for t, u in rows), encoding="utf-8")


if __name__ == "__main__":
    train = [(f.format(t), 1) for f, t in itertools.product(FRAMES, THREATS + ABUSE)]
    train += [(f.format(t), 0) for f, t in itertools.product(FRAMES, SAFE)]
    write("safety_train.jsonl", train)
    write("safety_holdout.jsonl",
          [(t, 1) for t in HOLDOUT_UNSAFE] + [(t, 0) for t in HOLDOUT_SAFE])
