"""Lab bench, knowledge extraction from a model (syllabus Model Optimization): pull a small, readable rule set out of a trained decision model and measure how closely the rules reproduce it.
Pure engine (no Streamlit). This is extraction of knowledge *from a model*; it is not the text information extraction of Arc 14.

Teacher: a **hand-set teaching fixture, not a trained model** - a tiny network with two inputs (v = vibration level, t = temperature level, both 0-1), three tanh units and a linear read-out, whose
fixed weights are written below. The teacher raises an alarm when its output is >= 0. The true rule behind the synthetic cases is a straight line, `0.6 v + 0.4 t >= 0.55` -> alarm; the teacher
approximates it imperfectly on purpose, so the teacher's accuracy, the rules' accuracy and the rules' fidelity to the teacher are three different numbers.

Extraction: the learner sets a rule budget (the most rules allowed) and a threshold resolution (rules may split only at multiples of it). The extractor finds, by exhaustive dynamic programming over the
extraction points, the rule set within that budget that disagrees with the teacher on the fewest extraction points. A rule set is a partition of the unit square into boxes (a binary tree of
axis-aligned splits); each box says alarm / no alarm by majority of the teacher's answers inside it (a tie says no alarm). Ties between equally good rule sets: fewer rules first, then a split on v
before t, then the smaller threshold, then the smaller left-hand budget.

Data: extraction points are the 10 x 10 grid v, t in {0.05, 0.15, ..., 0.95} (100 points); the held-out points are the 9 x 9 grid v, t in {0.1, ..., 0.9} (81 points, none shared with the extraction
points). Rules never see the held-out points or the true rule."""

from __future__ import annotations

import functools
import math
from typing import Any

W1 = ((3.0, 2.0), (5.0, -1.0), (-1.0, 4.0))
B1 = (-2.6, -1.5, -1.2)
V2 = (1.4, 0.5, 0.5)
C2 = -0.7
TRUE_RULE = (0.6, 0.4, 0.55)                                      # alarm iff 0.6 v + 0.4 t >= 0.55
EXTRACTION = tuple((round(0.05 + 0.1 * i, 10), round(0.05 + 0.1 * j, 10)) for i in range(10) for j in range(10))
HELD_OUT = tuple((round(0.1 * i, 10), round(0.1 * j, 10)) for i in range(1, 10) for j in range(1, 10))
BUDGETS = (1, 2, 3, 4, 5, 6)
RESOLUTIONS = (0.5, 0.25, 0.1)
UNIVERSAL_NOTE = ("Teaching fixture: the teacher is a small hand-set network (fixed weights, not trained) and the cases are synthetic. The numbers show how extraction trades size against "
                  "fidelity; they say nothing about how well a real model can be summarised.")


def teacher_score(v: float, t: float) -> float:
    h = [math.tanh(a * v + b * t + c) for (a, b), c in zip(W1, B1)]
    return sum(w * x for w, x in zip(V2, h)) + C2


def teacher_label(p: tuple[float, float]) -> int:
    return 1 if teacher_score(*p) >= 0 else 0


def true_label(p: tuple[float, float]) -> int:
    a, b, c = TRUE_RULE
    return 1 if a * p[0] + b * p[1] >= c else 0


@functools.lru_cache(maxsize=None)
def teacher_labels(which: str) -> tuple[int, ...]:
    pts = _points(which)
    return tuple(teacher_label(p) for p in pts)


@functools.lru_cache(maxsize=None)
def true_labels(which: str) -> tuple[int, ...]:
    return tuple(true_label(p) for p in _points(which))


def _points(which: str):
    if which == "extraction":
        return EXTRACTION
    if which == "held_out":
        return HELD_OUT
    raise ValueError(f"unknown point set {which!r}")


def thresholds(resolution: float) -> tuple[float, ...]:
    if resolution not in RESOLUTIONS:
        raise ValueError(f"resolution must be one of {RESOLUTIONS}, got {resolution!r}")
    n = int(round(1 / resolution))
    return tuple(round(resolution * i, 10) for i in range(1, n))


@functools.lru_cache(maxsize=None)
def _extract(budget: int, resolution: float):
    if not isinstance(budget, int) or isinstance(budget, bool) or not 1 <= budget <= max(BUDGETS):
        raise ValueError(f"budget must be an integer from 1 to {max(BUDGETS)}, got {budget!r}")
    cs = thresholds(resolution)
    pts, labs = EXTRACTION, teacher_labels("extraction")

    @functools.lru_cache(maxsize=None)
    def go(vlo, vhi, tlo, thi, k):
        idx = [i for i, (v, t) in enumerate(pts) if vlo <= v < vhi and tlo <= t < thi]
        n = len(idx)
        pos = sum(labs[i] for i in idx)
        lab = 1 if pos * 2 > n else 0
        err = n - pos if lab == 1 else pos
        best = (err, 1, ("leaf", lab, n, err, (vlo, vhi, tlo, thi)))
        if k >= 2 and err > 0:
            for axis in ("v", "t"):
                lo, hi = (vlo, vhi) if axis == "v" else (tlo, thi)
                for c in cs:
                    if not lo < c < hi:
                        continue
                    for k1 in range(1, k):
                        if axis == "v":
                            a, b = go(vlo, c, tlo, thi, k1), go(c, vhi, tlo, thi, k - k1)
                        else:
                            a, b = go(vlo, vhi, tlo, c, k1), go(vlo, vhi, c, thi, k - k1)
                        cand = (a[0] + b[0], a[1] + b[1], ("split", axis, c, a[2], b[2]))
                        if cand[:2] < best[:2]:
                            best = cand
        return best

    return go(0.0, 1.0, 0.0, 1.0, budget)


def _check(budget: Any, resolution: Any) -> None:
    """Validate outside the cache: functools.lru_cache treats True and 1 (and 0.5 and 1/2) as the same key, so a cached call would skip the checks."""
    if not isinstance(budget, int) or isinstance(budget, bool) or not 1 <= budget <= max(BUDGETS):
        raise ValueError(f"budget must be an integer from 1 to {max(BUDGETS)}, got {budget!r}")
    if isinstance(resolution, bool) or resolution not in RESOLUTIONS:
        raise ValueError(f"resolution must be one of {RESOLUTIONS}, got {resolution!r}")


def extract(budget: int, resolution: float) -> dict[str, Any]:
    _check(budget, resolution)
    err, leaves, tree = _extract(budget, resolution)
    return {"budget": budget, "resolution": resolution, "tree": tree, "rules": rules(tree), "extraction_errors": err, "n_rules": leaves}


def predict(tree, p: tuple[float, float]) -> int:
    while tree[0] == "split":
        _, axis, c, left, right = tree
        tree = left if (p[0] if axis == "v" else p[1]) < c else right
    return tree[1]


def rules(tree) -> list[dict]:
    """The leaves as readable rules, in the order of the tree (left before right)."""
    out: list[dict] = []

    def walk(node):
        if node[0] == "split":
            walk(node[3])
            walk(node[4])
        else:
            _, lab, n, err, (vlo, vhi, tlo, thi) = node
            out.append({"alarm": bool(lab), "v": (vlo, vhi), "t": (tlo, thi), "text": rule_text(lab, vlo, vhi, tlo, thi), "extraction_points": n, "teacher_disagreements": err})

    walk(tree)
    return out


def _bound(name: str, lo: float, hi: float) -> str:
    parts = []
    if lo > 0.0:
        parts.append(f"{name} >= {lo:g}")
    if hi < 1.0:
        parts.append(f"{name} < {hi:g}")
    return " and ".join(parts)


def rule_text(lab: int, vlo: float, vhi: float, tlo: float, thi: float) -> str:
    cond = " and ".join(x for x in (_bound("v", vlo, vhi), _bound("t", tlo, thi)) if x) or "always"
    return f"IF {cond} THEN {'alarm' if lab else 'no alarm'}"


def evaluate(ex: dict, which: str = "held_out") -> dict[str, Any]:
    pts = _points(which)
    teach, truth = teacher_labels(which), true_labels(which)
    pred = tuple(predict(ex["tree"], p) for p in pts)
    n = len(pts)
    fid = sum(a == b for a, b in zip(pred, teach))
    acc = sum(a == b for a, b in zip(pred, truth))
    tacc = sum(a == b for a, b in zip(teach, truth))
    dis = [(p, a, b) for p, a, b in zip(pts, pred, teach) if a != b]
    return {"n": n, "fidelity_count": fid, "fidelity": fid / n, "rule_accuracy_count": acc, "rule_accuracy": acc / n, "teacher_accuracy_count": tacc, "teacher_accuracy": tacc / n,
            "disagreements": dis, "pred": pred}


def curve(resolution: float) -> list[dict]:
    rows = []
    for k in BUDGETS:
        ex = extract(k, resolution)
        ev = evaluate(ex)
        rows.append({"budget": k, "rules_used": ex["n_rules"], "extraction_errors": ex["extraction_errors"], **{k2: ev[k2] for k2 in ("fidelity", "rule_accuracy", "teacher_accuracy", "fidelity_count")}})
    return rows


def smallest_budget_for_fidelity(resolution: float, target: float = 0.9) -> int | None:
    for r in curve(resolution):
        if r["fidelity"] >= target:
            return r["budget"]
    return None


def trace(p: tuple[float, float], budget: int, resolution: float) -> dict[str, Any]:
    """The worked trace for one held-out case: the teacher's answer, the rule that fires, whether they agree and how each answer compares with the true rule."""
    ex = extract(budget, resolution)
    for r in ex["rules"]:
        if r["v"][0] <= p[0] < r["v"][1] and r["t"][0] <= p[1] < r["t"][1]:
            fired = r
            break
    else:
        raise ValueError("no rule covers the case")
    return {"point": p, "teacher_score": teacher_score(*p), "teacher": teacher_label(p), "rule": fired, "rule_says": int(fired["alarm"]), "truth": true_label(p),
            "agrees": int(fired["alarm"]) == teacher_label(p)}
