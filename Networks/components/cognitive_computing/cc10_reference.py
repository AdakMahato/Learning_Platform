"""Independent oracle for Arc 10 (does NOT import cc10_model): similarity in floating point with an explicit per-feature formula, analogy search by filtering the full Cartesian product for
injective assignments, half-up rounding by floor(x + 0.5), contradictions/duplicates by direct pair loops. Tests compare it with the exact-fraction engine within 1e-9."""

from __future__ import annotations

import math
from itertools import product

RANGE = {"v": 10.0, "t": 40.0, "l": 1.0}
W = {"v": 3, "t": 2, "l": 1, "type": 2, "age": 1}
CASES = {
    "C1": (6.0, 22, 0.80, "centrifugal", 2), "C2": (5.5, 20, 0.75, "centrifugal", 1), "C3": (6.5, 12, 0.40, "piston", 2), "C4": (2.0, 8, 0.30, "centrifugal", 0),
    "C5": (6.2, 21, 0.78, "gear", 2), "C6": (4.0, 30, 0.85, "centrifugal", 3), "C7": (5.8, 19, 0.70, "centrifugal", 2), "C8": (9.0, 35, 0.95, "piston", 3), "C9": (5.5, 20, 0.76, "centrifugal", 1),
}
Q = (5.9, 21, 0.77, "centrifugal", 2)
Q2 = (7.2, 26, 0.88, "piston", 3)


def sim(a, b, w=W):
    num = den = 0.0
    for i, name in enumerate(("v", "t", "l", "type", "age")):
        if name in RANGE:
            s = 1 - abs(a[i] - b[i]) / RANGE[name]
        elif name == "type":
            s = 1.0 if a[i] == b[i] else 0.0
        else:
            s = 1 - abs(a[i] - b[i]) / 3
        num += w[name] * s
        den += w[name]
    return num / den


def ranking(q, w=W):
    return sorted(((sim(q, c, w), cid) for cid, c in CASES.items()), key=lambda x: (-round(x[0], 12), x[1]))


def half_up(x):
    return math.floor(x + 0.5)


def relations_preserved(mapping, src_rel, tgt_rel):
    return sum(1 for r, a, b in src_rel if (r, mapping[a], mapping[b]) in set(tgt_rel))


def brute_histogram(src_obj, tgt_obj, src_rel, tgt_rel):
    hist = {}
    for combo in product(tgt_obj, repeat=len(src_obj)):
        if len(set(combo)) != len(src_obj):
            continue
        sc = relations_preserved(dict(zip(src_obj, combo)), src_rel, tgt_rel)
        hist[sc] = hist.get(sc, 0) + 1
    return dict(sorted(hist.items()))
