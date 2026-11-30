"""Independent oracle for Arc 4. It imports only `math` and `fractions` and never the production model, scenarios, gates or UI: every expected value is
either a hand-derived literal or an explicit pure-Python formula (rationals for the baseline, Gaussian elimination for least squares, a separate
re-implementation of the coordinate search). Tests compare the engine against this module, never against itself."""

from __future__ import annotations

import math
from fractions import Fraction

# --- hand-derived literals (see the Arc 4 design: sections 3 and 4) -------------------------------------------------------------------------------------------------
BETA0 = Fraction(4, 11)                                  # mean of the 11 training targets: 4 positives / 11
BETA1 = Fraction(-2, 22)                                 # sum(x t) / sum(x^2) = -0.4 / 4.4 = -1/11
BETA0_F, BETA1_F = 4 / 11, -1 / 11                       # 0.363636..., -0.090909...
SUM_XT, SUM_XX = Fraction(-2, 5), Fraction(22, 5)        # -0.4 and 4.4
FOUR_ROW_SCORE = 2.0
BASELINE_TRAIN_MSE = Fraction(276, 1210)                 # hand sum of squared residuals over the 11 training rows divided by 11 (= 27.6 / 121)
BASELINE_VAL_MSE = Fraction(2953, 12100)                 # the same for the 10 validation rows (= 29.53 / 121)
TRAIN_POSITIVE_X = (-0.8, -0.6, 0.4, 0.6)                # the four positive training rows of the canonical dataset
RESIDUAL_AT_MINUS_0_8 = 1 - (4 / 11 + 0.8 / 11)          # worked residual: t=1, score = 4/11 - (-0.8)/11 = 0.436363...  ->  e = 0.563636...


# --- data ------------------------------------------------------------------------------------------------------------------------------------------------------------
def ref_bands(kind: str):
    return {"canonical": ((-8, -5), (4, 7)), "shifted": ((-7, -4), (5, 8))}[kind]


def ref_dataset(kind: str = "canonical", flip_row: int | None = None):
    tenths = list(range(-10, 11))
    t = [1 if any(lo <= k <= hi for lo, hi in ref_bands("canonical" if kind != "shifted" else "shifted")) else 0 for k in tenths]
    if flip_row is not None:
        t[flip_row] = 1 - t[flip_row]
    x = [k / 10 for k in tenths]
    train = list(range(0, 21, 2))
    val = list(range(1, 21, 2))
    return x, t, train, val


# --- tanh / covariance ----------------------------------------------------------------------------------------------------------------------------------------------
def ref_tanh(z: float) -> float:
    a, b = math.exp(z), math.exp(-z)                    # (e^z - e^-z) / (e^z + e^-z): a different route from math.tanh
    return (a - b) / (a + b)


def ref_activation(U_row, w, b):
    return ref_tanh(sum(wi * ui for wi, ui in zip(w, U_row)) + b)


def ref_cov(v, e):
    n = len(v)
    vb, eb = sum(v) / n, sum(e) / n
    return abs(sum((a - vb) * (c - eb) for a, c in zip(v, e)))


# --- least squares (normal equations, Gaussian elimination with partial pivoting) -----------------------------------------------------------------------------------------
def ref_lstsq(phi, t):
    m, n = len(phi), len(phi[0])
    A = [[sum(phi[r][i] * phi[r][j] for r in range(m)) for j in range(n)] + [sum(phi[r][i] * t[r] for r in range(m))] for i in range(n)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(A[r][c]))
        if abs(A[piv][c]) < 1e-12:
            raise ValueError("singular normal equations")
        A[c], A[piv] = A[piv], A[c]
        for r in range(n):
            if r != c:
                f = A[r][c] / A[c][c]
                A[r] = [a - f * b for a, b in zip(A[r], A[c])]
    return [A[i][n] / A[i][i] for i in range(n)]


def ref_signals(hidden, x):
    """[x, h1, ..., hk] for one raw input value, each unit reading x and every earlier unit."""
    U = [x]
    for u in hidden:
        U.append(ref_activation(U, u["w"], u["b"]))
    return U


def ref_evaluate(hidden, kind="canonical", flip_row=None):
    """Independent model evaluation from the hidden-unit parameters alone: refit the output on the training rows, then compute both split MSEs."""
    x, t, train, val = ref_dataset(kind, flip_row)
    phi = lambda i: [1.0] + ref_signals(hidden, x[i])                                      # noqa: E731
    beta = ref_lstsq([phi(i) for i in train], [t[i] for i in train])
    pred = lambda i: sum(b * f for b, f in zip(beta, phi(i)))                              # noqa: E731
    mse = lambda idx: sum((t[i] - pred(i)) ** 2 for i in idx) / len(idx)                    # noqa: E731
    return {"beta": beta, "train_mse": mse(train), "val_mse": mse(val), "scores": [pred(i) for i in range(len(x))]}


def ref_candidate_score(hidden, beta_model_eval, w, b, kind="canonical", flip_row=None):
    """Covariance score of a candidate (w, b) against the CURRENT training residuals of the model with these hidden units."""
    x, t, train, _val = ref_dataset(kind, flip_row)
    scores = beta_model_eval["scores"]
    e = [t[i] - scores[i] for i in train]
    v = [ref_activation(ref_signals(hidden, x[i]), w, b) for i in train]
    return ref_cov(v, e)


# --- an independent re-implementation of the bounded coordinate search --------------------------------------------------------------------------------------------------
def ref_search(hidden, start, bound=4.0, step0=0.5, min_step=0.01, max_evals=3000, kind="canonical", flip_row=None):
    """Same documented rule as the engine, written separately: per parameter try +step (strict improvement), else -step; a no-improvement pass halves the step."""
    base = ref_evaluate(hidden, kind, flip_row)
    x, t, train, _ = ref_dataset(kind, flip_row)
    e = [t[i] - base["scores"][i] for i in train]
    Us = [ref_signals(hidden, x[i]) for i in train]

    def obj(p):
        v = [ref_tanh(sum(wi * ui for wi, ui in zip(p[:-1], U)) + p[-1]) for U in Us]
        return 0.0 if max(v) - min(v) < 1e-6 else ref_cov(v, e)

    clip = lambda z: max(-bound, min(bound, z))                                           # noqa: E731
    p = [clip(s) for s in start]
    best, evals, step = obj(p), 1, step0
    while step >= min_step:
        improved = False
        for i in range(len(p)):
            for d in (step, -step):
                if evals >= max_evals:
                    return p, best
                q = list(p)
                q[i] = clip(q[i] + d)
                if q[i] == p[i]:
                    continue
                s = obj(q)
                evals += 1
                if s > best:
                    p, best, improved = q, s, True
                    break
        if not improved:
            step /= 2.0
    return p, best
