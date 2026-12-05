"""Text helpers shared by the rules and the safety layer."""
import re
import unicodedata

_CLAUSE_BREAK = re.compile(r"[.!?;,](?:\s|$)|\bbut\b|\blekin\b", re.IGNORECASE)
_NEGATION = re.compile(
    r"\b(never|not|don'?t|do not|won'?t|will not|no need to|cannot|can'?t|mat|nahi|nahin)\b",
    re.IGNORECASE,
)
# Hindi negation often follows the verb: "OTP share mat kijiye".
_TRAILING_NEGATION = re.compile(r"\b(mat|nahi|nahin)\b", re.IGNORECASE)
_DIGITS = re.compile(r"\d{3,}")
_DOTTED = re.compile(r"\b(?:[A-Za-z]\.){2,}[A-Za-z]?\b")
_RS_DOT = re.compile(r"\brs\.", re.IGNORECASE)
# Phrases that contain a negation word but do not negate the request.
_FALSE_NEGATION = re.compile(r"\bwhy not\b|\bif you (?:don't|do not) mind\b", re.IGNORECASE)


def normalise(text: str) -> str:
    """Fold unicode look-alikes, drop zero-width characters, collapse spaces."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    text = text.replace("’", "'")
    text = _DOTTED.sub(lambda m: m.group().replace(".", ""), text)  # O.T.P -> OTP
    text = _RS_DOT.sub("Rs", text)  # "Rs." must not end a clause
    return re.sub(r"\s+", " ", text).strip()


def clauses(text: str) -> list[str]:
    return [c.strip() for c in _CLAUSE_BREAK.split(text) if c and c.strip()]


def affirmative_match(pattern: re.Pattern, text: str) -> bool:
    """True if the pattern occurs in a clause that does not negate it."""
    for clause in clauses(_FALSE_NEGATION.sub(" ", normalise(text))):
        match = pattern.search(clause)
        if not match:
            continue
        if _NEGATION.search(clause[: match.start()]):
            continue
        if _TRAILING_NEGATION.search(clause[match.start():]):
            continue
        return True
    return False


def mask(text: str) -> str:
    """Hide long digit runs (OTPs, account numbers) before storing evidence."""
    return _DIGITS.sub(lambda m: "*" * len(m.group()), text)
