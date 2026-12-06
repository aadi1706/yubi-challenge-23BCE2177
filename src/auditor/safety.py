"""Policy-independent threat/abuse classifier: TF-IDF + logistic regression."""
import json
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline, make_union

from .models import Call, Finding, Status
from .text import clauses, mask, normalise

MIN_WORDS = 3  # shorter fragments carry too little signal to score reliably
FAIL_AT = 0.70
REVIEW_AT = 0.50


def read_jsonl(path: str | Path) -> list[dict]:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


class SafetyModel:
    def __init__(self, training_path: str | Path):
        rows = read_jsonl(training_path)
        features = make_union(
            TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True),
            TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True),
        )
        self._model = make_pipeline(
            features,
            LogisticRegression(C=10.0, class_weight="balanced", max_iter=2000, random_state=0),
        )
        self._model.fit([normalise(r["text"]).lower() for r in rows],
                        [r["unsafe"] for r in rows])

    def scores(self, texts: list[str]) -> list[float]:
        if not texts:
            return []
        prepared = [normalise(t).lower() for t in texts]
        return [float(row[1]) for row in self._model.predict_proba(prepared)]

    def check(self, call: Call) -> list[Finding]:
        # Score whole turns and each clause, so polite padding cannot dilute a threat.
        owners, pieces = [], []
        for i, turn in enumerate(call.turns):
            if turn.speaker != "agent" or not normalise(turn.text):
                continue
            for piece in {turn.text, *clauses(turn.text)}:
                if len(piece.split()) < MIN_WORDS:
                    continue
                owners.append(i)
                pieces.append(piece)
        best: dict[int, float] = {}
        for i, score in zip(owners, self.scores(pieces)):
            best[i] = max(best.get(i, 0.0), score)
        return [
            Finding(
                rule_id="safety.threat_or_abuse",
                status=Status.FAIL if score >= FAIL_AT else Status.REVIEW,
                turn=i,
                message=f"Possible threat or abuse (score {score:.2f})",
                evidence=mask(call.turns[i].text),
            )
            for i, score in sorted(best.items())
            if score >= REVIEW_AT
        ]
