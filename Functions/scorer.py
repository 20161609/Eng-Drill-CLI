from sacrebleu.metrics import CHRF
import re

def normalize(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^\w\s]", "", s)   # punctuation 제거
    s = re.sub(r"\s+", " ", s)
    return s.strip()

def soften(score: float) -> float:
    if score >= 90:
        return score
    if score >= 70:
        return score + 5
    if score >= 50:
        return score + 10
    return score + 15

class Scorer:
    def __init__(self):
        self.chrf = CHRF(
            char_order=4,
            word_order=1,
            beta=2,
            lowercase=True
        )

    def score(self, ref, hyp):
        ref_n = normalize(ref)
        hyp_n = normalize(hyp)

        raw = self.chrf.sentence_score(hyp_n, [ref_n]).score
        score = soften(raw)

        return float(min(100.0, score))
