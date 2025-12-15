from pathlib import Path
import random

class Corpus:
    def __init__(self, root):
        self.root = Path(root)

    def categories(self, lang):
        p = self.root / lang
        if not p.exists():
            return []
        return [f.stem for f in p.glob("*.txt")]

    def load(self, src, tgt, category):
        src_p = self.root / src / f"{category}.txt"
        tgt_p = self.root / tgt / f"{category}.txt"
        if not src_p.exists():
            raise FileNotFoundError(f"Missing file: {src_p}")
        if not tgt_p.exists():
            raise FileNotFoundError(f"Missing file: {tgt_p}")
        src_lines = src_p.read_text(encoding="utf-8").splitlines()
        tgt_lines = tgt_p.read_text(encoding="utf-8").splitlines()
        n = min(len(src_lines), len(tgt_lines))
        return list(zip(src_lines[:n], tgt_lines[:n]))

    def random_samples(self, src, tgt, category, n):
        pairs = self.load(src, tgt, category)
        if not pairs:
            return []
        k = min(n, len(pairs))
        return random.sample(pairs, k=k)
