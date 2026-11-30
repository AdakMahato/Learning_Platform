"""Independent oracle for Arc 16 (does NOT import cc16_model): TF-IDF cosines through scikit-learn-free dictionaries with `math`, set-cover by bitmask over all 1 024 subsets, schedule
enumeration by nested loops, and the Wilson interval from the closed form. scikit-learn's TfidfVectorizer (a DECLARED dependency) is used by the tests as a secondary cross-check."""

from __future__ import annotations

import math
import re

STOP = set("the a an of on in at is was for by to when what who which did does do and or during every been were are as with from that it its how".split())


def toks(s):
    return [w for w in re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", s.lower()) if w not in STOP]


def tfidf_cosines(query, docs):
    ids = list(docs)
    d = {i: toks(docs[i]) for i in ids}
    n = len(ids)
    df = {}
    for t in d.values():
        for w in set(t):
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log((1 + n) / (1 + c)) + 1 for w, c in df.items()}

    def unit(ts):
        raw = {}
        for w in ts:
            if w in idf:
                raw[w] = raw.get(w, 0) + idf[w]
        nr = math.sqrt(sum(x * x for x in raw.values()))
        return {w: x / nr for w, x in raw.items()} if nr else {}

    q = unit(toks(query))
    return {i: sum(x * unit(d[i]).get(w, 0.0) for w, x in q.items()) for i in ids}, idf


COMPONENT_COST = {"stream": 5, "fuse": 2, "image": 30, "audio": 25, "cbr": 8, "csp": 12, "rules": 6, "qa": 4, "lstm": 40, "snn": 20}
PROVIDES = {"stream": {"detect"}, "fuse": {"probability"}, "image": {"read_panel"}, "audio": {"hear_alarm"}, "cbr": {"similar_case"}, "csp": {"schedule"}, "rules": {"explain_rule"},
            "qa": {"answer", "abstain"}, "lstm": {"predict_ahead"}, "snn": {"detect"}}
DEMAND = {"detect", "probability", "read_panel", "similar_case", "schedule", "explain_rule", "answer", "abstain"}


def cheapest_cover_bitmask(budget):
    names = sorted(COMPONENT_COST)
    best = None
    for mask in range(1 << len(names)):
        chosen = [n for i, n in enumerate(names) if mask >> i & 1]
        cost = sum(COMPONENT_COST[n] for n in chosen)
        if cost > budget or not DEMAND <= set().union(*[PROVIDES[n] for n in chosen]) if chosen else True:
            continue
        key = (cost, len(chosen), tuple(chosen))
        if best is None or key < best:
            best = key
    return best


def schedules(days=("Mon", "Tue", "Wed")):
    out = []
    for a in days:
        for b in days:
            if a != b and a != "Mon":
                out.append((a, b))
    return out


def wilson(k, n, z=1.96):
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centre - half, centre + half
