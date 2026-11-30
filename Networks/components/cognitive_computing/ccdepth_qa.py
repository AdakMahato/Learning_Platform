"""Depth stage CC16-M6-D1: estimating the confidence of a question-answering candidate with a transparent local model.

Each candidate answer comes with five numbers a Deep-QA style pipeline might produce (retrieval score, answer-type match, supporting passages, context overlap, answer length). A logistic model turns
a weighted sum of the chosen numbers into a probability that the candidate is right: confidence = 1 / (1 + exp(-z)), z = w0 + w1 x1 + .... The weights are *estimated* from labelled development
candidates by Newton's method on the penalised log-likelihood. Candidates are synthetic and are drawn from a known hidden rule (so the estimate can be compared with the truth in the tests), which is
disclosed here and is not how real candidates arise. This is a local teaching model of 'estimation'. It is **not** the IBM Watson service and makes no claim to reproduce any internal Watson estimator."""

from __future__ import annotations

import math

import numpy as np

FEATURES = ("retrieval", "type_match", "support", "overlap", "length")
LABEL = {"retrieval": "retrieval score (0 to 1)", "type_match": "answer type matches the question (0 or 1)", "support": "supporting passages (0 to 4, scaled to 0-1)",
         "overlap": "overlap of the answer's context with the question (0 to 1)", "length": "answer length (0 to 1; irrelevant by construction)"}
TRUE_W = {"b": -3.0, "retrieval": 2.5, "type_match": 1.8, "support": 2.4, "overlap": 1.5, "length": 0.0}      # hidden rule used to draw the labels (support enters as 0.6 per passage)
SPLITS = {"fit": (400, 1111), "validation": (200, 2222), "test": (200, 3333)}
REFERENCE = {"features": ("retrieval", "type_match", "support", "overlap", "length"), "l2": 1.0}
SUBSETS = {"s1": ("retrieval",), "s2": ("retrieval", "type_match"), "s3": ("retrieval", "type_match", "support", "overlap"), "s4": ("retrieval", "type_match", "support", "overlap", "length")}
SUBSET_TEXT = {"s1": "retrieval score only", "s2": "retrieval score and type match", "s3": "retrieval, type match, support and overlap", "s4": "all five numbers, including answer length"}
L2_CHOICES = (0.0, 0.1, 1.0, 10.0)
TAU_EXAMPLE = 0.8


def _lcg(seed: int):
    x = seed
    while True:
        x = (1103515245 * x + 12345) % 2147483648
        yield x / 2147483648


def candidates(split: str) -> list[dict]:
    n, seed = SPLITS[split]
    g = _lcg(seed)
    rows = []
    for _ in range(n):
        u = [next(g) for _ in range(6)]
        x = {"retrieval": round(u[0], 4), "type_match": 1.0 if u[1] < 0.55 else 0.0, "support": round(int(u[2] * 5) / 4, 4), "overlap": round(u[3], 4), "length": round(u[4], 4)}
        z = TRUE_W["b"] + TRUE_W["retrieval"] * x["retrieval"] + TRUE_W["type_match"] * x["type_match"] + TRUE_W["support"] * x["support"] + TRUE_W["overlap"] * x["overlap"] + TRUE_W["length"] * x["length"]
        rows.append({**x, "correct": 1 if u[5] < 1 / (1 + math.exp(-z)) else 0})
    return rows


def _matrix(rows: list[dict], feats: tuple[str, ...]) -> tuple[np.ndarray, np.ndarray]:
    X = np.array([[1.0] + [r[f] for f in feats] for r in rows])
    y = np.array([r["correct"] for r in rows], dtype=float)
    return X, y


def fit(feats: tuple[str, ...], l2: float, rows: list[dict] | None = None, iterations: int = 25) -> dict:
    """Newton's method for the L2-penalised logistic log-likelihood (the intercept is not penalised)."""
    rows = rows if rows is not None else candidates("fit")
    X, y = _matrix(rows, feats)
    w = np.zeros(X.shape[1])
    pen = np.eye(X.shape[1]) * l2
    pen[0, 0] = 0.0
    for _ in range(iterations):
        p = 1 / (1 + np.exp(-X @ w))
        grad = X.T @ (y - p) - pen @ w
        hess = (X * (p * (1 - p))[:, None]).T @ X + pen + 1e-12 * np.eye(X.shape[1])
        step = np.linalg.solve(hess, grad)
        w = w + step
        if np.max(np.abs(step)) < 1e-12:
            break
    return {"features": tuple(feats), "l2": l2, "b": float(w[0]), "weights": {f: float(v) for f, v in zip(feats, w[1:])}}


def score(model: dict, x: dict) -> float:
    return model["b"] + sum(model["weights"][f] * x[f] for f in model["features"])


def confidence(model: dict, x: dict) -> float:
    return 1 / (1 + math.exp(-score(model, x)))


def brier(confs: list[float], rows: list[dict]) -> float:
    return sum((c - r["correct"]) ** 2 for c, r in zip(confs, rows)) / len(rows)


def calibration(confs: list[float], rows: list[dict], bins: int = 5) -> list[dict]:
    out = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, c in enumerate(confs) if (lo <= c < hi) or (b == bins - 1 and c == 1.0)]
        out.append({"bin": f"{lo:.1f}-{hi:.1f}", "n": len(idx), "mean_confidence": (sum(confs[i] for i in idx) / len(idx)) if idx else None,
                    "observed_correct": (sum(rows[i]["correct"] for i in idx) / len(idx)) if idx else None})
    return out


def abstention(confs: list[float], rows: list[dict], tau: float) -> dict:
    ans = [i for i, c in enumerate(confs) if c >= tau]
    prec = sum(rows[i]["correct"] for i in ans) / len(ans) if ans else None
    return {"tau": tau, "answered": len(ans), "coverage": len(ans) / len(rows), "precision": prec, "correct_answered": sum(rows[i]["correct"] for i in ans)}


def evaluate(model: dict, split: str, tau: float = TAU_EXAMPLE) -> dict:
    rows = candidates(split)
    confs = [confidence(model, r) for r in rows]
    return {"brier": brier(confs, rows), "calibration": calibration(confs, rows), "abstain": abstention(confs, rows, tau), "base_rate": sum(r["correct"] for r in rows) / len(rows), "n": len(rows)}


def raw_baseline(split: str) -> dict:
    """The retrieval score used directly as if it were a probability."""
    rows = candidates(split)
    confs = [r["retrieval"] for r in rows]
    return {"brier": brier(confs, rows), "calibration": calibration(confs, rows)}


def reference_model() -> dict:
    return fit(REFERENCE["features"], REFERENCE["l2"])


# the worked example candidate: the first fit candidate with every feature strictly inside its range
def example_candidate() -> dict:
    return next(r for r in candidates("fit") if 0.2 < r["retrieval"] < 0.9 and r["type_match"] == 1.0 and 0 < r["support"] < 1 and 0.2 < r["overlap"] < 0.9)


@np.errstate(all="ignore")
def subset_table() -> dict[str, dict]:
    out = {}
    for k, feats in SUBSETS.items():
        m = fit(feats, REFERENCE["l2"])
        out[k] = {"model": m, "val_brier": evaluate(m, "validation")["brier"], "fit_brier": evaluate(m, "fit")["brier"]}
    return out
