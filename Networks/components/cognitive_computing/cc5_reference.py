"""Independent oracle for Arc 5. It imports only `math` and `fractions` and never the production engine, scenarios, gates or UI: every expected value is either a hand-derived literal
or an explicit scalar-loop formula written separately from the vectorised engine (one sample at a time, one parameter at a time, chain rule spelled out). Tests compare the engine
against this module, never against itself. The finite-difference routine here is a secondary diagnostic; the chain-rule gradients are the reference."""

from __future__ import annotations

import math
from fractions import Fraction as Fr

# --- hand-derived literals: the mandatory worked example (x=2, t=1, w=0.2, b=0.1, eta=0.1, half-squared error, N=1) ----------------------------------------------
WORKED_YHAT, WORKED_E, WORKED_LOSS = Fr(1, 2), Fr(-1, 2), Fr(1, 8)
WORKED_DW, WORKED_DB = Fr(-1), Fr(-1, 2)
WORKED_W2, WORKED_B2 = Fr(3, 10), Fr(3, 20)
WORKED_YHAT2, WORKED_LOSS2 = Fr(3, 4), Fr(1, 32)
WORKED_ETA_08 = {"w": Fr(1), "b": Fr(1, 2), "yhat": Fr(5, 2), "e": Fr(3, 2), "loss": Fr(9, 8)}          # eta = 0.8: w' = 0.2 + 0.8, b' = 0.1 + 0.4


def ref_worked(x=Fr(2), t=Fr(1), w=Fr(1, 5), b=Fr(1, 10), eta=Fr(1, 10)) -> dict:
    """The worked example in exact rationals."""
    yhat = w * x + b
    e = yhat - t
    dw, db = e * x, e
    w2, b2 = w - eta * dw, b - eta * db
    yhat2 = w2 * x + b2
    e2 = yhat2 - t
    return {"yhat": yhat, "e": e, "loss": e * e / 2, "dw": dw, "db": db, "w2": w2, "b2": b2, "yhat2": yhat2, "e2": e2, "loss2": e2 * e2 / 2}


def ref_contraction(eta: float, x: float = 2.0) -> float:
    """The single-sample linear model's error is multiplied by 1 - eta (x^2 + 1) each step."""
    return 1.0 - eta * (x * x + 1.0)


def ref_error_after(k: int, eta: float, x: float = 2.0, e0: float = -0.5) -> float:
    return e0 * ref_contraction(eta, x) ** k


# --- the data (rebuilt independently) ----------------------------------------------------------------------------------------------------------------------------
def ref_target(x: float) -> float:
    return 0.5 + 0.25 * math.sin(math.pi * x) + 0.08 * math.cos(2.0 * math.pi * x)


def ref_rows() -> list[tuple[float, float]]:
    xs = [-1.0 + 0.25 * i for i in range(9)]
    return [(x, ref_target(x)) for x in xs]


REF_TRAIN, REF_VAL = [0, 2, 4, 6, 8], [1, 3, 5, 7]


# --- scalar-loop network: yhat = sum_j V_j tanh(W_j x + b_j) + c -------------------------------------------------------------------------------------------------------
def ref_forward(W, bh, V, c, x):
    z = [W[j] * x + bh[j] for j in range(len(W))]
    h = [math.tanh(zj) for zj in z]
    y = c
    for j in range(len(W)):
        y += V[j] * h[j]
    return z, h, y


def ref_loss(W, bh, V, c, xs, ts, l2=0.0):
    total = 0.0
    for x, t in zip(xs, ts):
        y = ref_forward(W, bh, V, c, x)[2]
        total += (y - t) ** 2
    pen = sum(w * w for w in W) + sum(v * v for v in V)
    return total / (2 * len(xs)) + 0.5 * l2 * pen


def ref_gradients(W, bh, V, c, xs, ts, l2=0.0):
    """Chain rule one sample and one parameter at a time (no arrays)."""
    n, H = len(xs), len(W)
    gW, gb, gV, gc = [0.0] * H, [0.0] * H, [0.0] * H, 0.0
    for x, t in zip(xs, ts):
        z, h, y = ref_forward(W, bh, V, c, x)
        dy = (y - t) / n                                   # dL/dyhat for this sample
        gc += dy                                           # dyhat/dc = 1
        for j in range(H):
            gV[j] += dy * h[j]                             # dyhat/dV_j = h_j
            dh = dy * V[j]                                 # dyhat/dh_j = V_j
            dz = dh * (1.0 - h[j] * h[j])                  # dh/dz = 1 - tanh^2
            gW[j] += dz * x                                # dz/dW_j = x
            gb[j] += dz                                    # dz/db_j = 1
    for j in range(H):
        gW[j] += l2 * W[j]
        gV[j] += l2 * V[j]
    return gW, gb, gV, gc


def ref_central_difference(f, x, h=1e-5):
    return (f(x + h) - f(x - h)) / (2.0 * h)


def ref_train(W, bh, V, c, xs, ts, lr, epochs, l2=0.0, clip=None):
    """Plain-loop full-batch gradient descent; returns the parameters after each epoch (index 0 = initial)."""
    W, bh, V = list(W), list(bh), list(V)
    out = [(list(W), list(bh), list(V), c)]
    for _ in range(epochs):
        gW, gb, gV, gc = ref_gradients(W, bh, V, c, xs, ts, l2)
        if clip is not None:
            norm = math.sqrt(sum(g * g for g in gW + gb + gV) + gc * gc)
            if norm > clip:
                s = clip / norm
                gW, gb, gV, gc = [g * s for g in gW], [g * s for g in gb], [g * s for g in gV], gc * s
        W = [W[j] - lr * gW[j] for j in range(len(W))]
        bh = [bh[j] - lr * gb[j] for j in range(len(W))]
        V = [V[j] - lr * gV[j] for j in range(len(W))]
        c = c - lr * gc
        out.append((list(W), list(bh), list(V), c))
    return out


# --- the one-hidden-unit backprop fixture: x=1.5, t=0.1, W=0.5, bh=0.1, V=0.8, c=0.2 -----------------------------------------------------------------------------
def ref_backprop_fixture(x=1.5, t=0.1, W=0.5, bh=0.1, V=0.8, c=0.2) -> dict:
    z = W * x + bh                                          # 0.85
    h = math.tanh(z)
    y = V * h + c
    e = y - t
    d_V, d_c = e * h, e
    d_h = e * V
    prime = 1.0 - h * h
    delta = d_h * prime
    return {"z": z, "h": h, "yhat": y, "e": e, "loss": 0.5 * e * e, "d_V": d_V, "d_c": d_c, "d_h": d_h, "tanh_prime": prime, "delta": delta, "d_W": delta * x, "d_bh": delta}


# --- linear-model helpers (the loss landscape) --------------------------------------------------------------------------------------------------------------------
def ref_linear_loss(w, b, xs, ts):
    return sum((w * x + b - t) ** 2 for x, t in zip(xs, ts)) / (2 * len(xs))


def ref_linear_gradient(w, b, xs, ts):
    n = len(xs)
    gw = sum((w * x + b - t) * x for x, t in zip(xs, ts)) / n
    gb = sum((w * x + b - t) for x, t in zip(xs, ts)) / n
    return gw, gb


def ref_clip(vec, max_norm):
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= max_norm:
        return list(vec), norm
    return [v * max_norm / norm for v in vec], norm


def ref_momentum(w, b, eta, mu, steps, xs, ts):
    vw = vb = 0.0
    out = [(w, b)]
    for _ in range(steps):
        gw, gb = ref_linear_gradient(w, b, xs, ts)
        vw, vb = mu * vw - eta * gw, mu * vb - eta * gb
        w, b = w + vw, b + vb
        out.append((w, b))
    return out


def ref_shared_node(u=1.5, p=2.0, q=-0.5) -> dict:
    """s = u p + u q: a value feeding two paths receives the SUM of the path contributions, ds/du = p + q."""
    return {"s": u * p + u * q, "ds_du": p + q, "paths": (p, q)}
