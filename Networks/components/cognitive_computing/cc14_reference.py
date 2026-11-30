"""Independent oracle for Arc 14 (does NOT import cc14_model): pure-Python TF-IDF with `math` and dictionaries (no NumPy), a power-iteration PageRank, regex extraction restated, and a
brute-force story simulator over all variable combinations. scikit-learn and networkx (both declared in requirements.txt) are used by the tests only as secondary cross-checks."""

from __future__ import annotations

import math
import re
from collections import Counter

STOP = {"the", "a", "an", "of", "at", "by", "to", "and", "is", "was", "in", "near", "with", "which", "but", "now", "as", "are", "were", "be", "however", "first", "again", "read", "ran"}


def toks(s):
    return [w for w in re.findall(r"[a-z]+", s.lower()) if w not in STOP]


def tfidf_rows(sentences):
    docs = [toks(s) for s in sentences]
    n = len(docs)
    vocab = sorted({w for d in docs for w in d})
    df = {w: sum(1 for d in docs if w in d) for w in vocab}
    idf = {w: math.log((1 + n) / (1 + df[w])) + 1 for w in vocab}
    rows = []
    for d in docs:
        c = Counter(d)
        v = {w: c[w] * idf[w] for w in c}
        norm = math.sqrt(sum(x * x for x in v.values()))
        rows.append({w: x / norm for w, x in v.items()} if norm else {})
    return vocab, idf, rows


def dot(a, b):
    return sum(x * b.get(w, 0.0) for w, x in a.items())


def centroid_scores(rows, vocab):
    c = {w: sum(r.get(w, 0.0) for r in rows) / len(rows) for w in vocab}
    cn = math.sqrt(sum(x * x for x in c.values()))
    return [dot(r, c) / cn if cn else 0.0 for r in rows]


def pagerank(rows, d=0.85, iters=500):
    n = len(rows)
    w = [[dot(rows[i], rows[j]) if i != j and dot(rows[i], rows[j]) > 1e-12 else 0.0 for j in range(n)] for i in range(n)]
    out = [sum(r) for r in w]
    r = [1.0 / n] * n
    for _ in range(iters):
        dang = sum(r[j] for j in range(n) if out[j] == 0)
        new = [(1 - d) / n + d * dang / n + d * sum(r[j] * w[j][i] / out[j] for j in range(n) if out[j] > 0) for i in range(n)]
        r = new
    s = sum(r)
    return [x / s for x in r]


def story_end(leak, contained, repeat, mood, thr=-2):
    """Exhaustive reference for the ST-1 transition table (written from the table, not from the engine)."""
    if not leak:
        return ["N1", "N2", "N7"]
    path = ["N1", "N2", "N3", "N4"] if not contained else ["N1", "N2", "N4"]
    if not repeat:
        return path + ["N6"]
    return path + ["N5", "N8" if mood <= thr else "N6"]
