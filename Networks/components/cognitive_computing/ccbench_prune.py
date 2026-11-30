"""Lab bench, pruning (syllabus Model Optimization, item "pruning"): remove weights, or whole hidden units, from the Arc 5 trained network and read the cost in validation error.

Pure engine (no Streamlit). The teacher is the Arc 5 teaching network - one input, 8 tanh hidden units, a linear read-out - trained by `cc5_model.train` on the Arc 5 bench
(width 8, rate 0.1, 400 epochs, seed 2) and taken at its best-validation epoch. The prunable weights are the 8 input weights W and the 8 output weights V (16 in all); biases are
never pruned (stated to the learner).

Held-out probe: 8 inputs at the odd eighths x = -7/8 ... 7/8. They are NOT rows of the Arc 5 bench; their targets come from the same documented rule `cc5_scenarios.target`. The probe is
revealed only after the learner has chosen a pruning level from the validation rows, so the choice cannot use it.

Conventions (all stated in the lab): weights are ranked by absolute value, equal values are removed in flat order W0..W7, V0..V7; a hidden unit is ranked by |W|+|V|, equal values by index;
the error is the mean squared error against the target; "acceptable" means validation MSE <= 1.5 x the unpruned validation MSE."""

from __future__ import annotations

import functools
import math
from typing import Any

import numpy as np

from components.cognitive_computing import cc5_model as M5
from components.cognitive_computing import cc5_scenarios as S5

TEACHER_CFG = {"width": 8, "lr": 0.1, "epochs": 400, "seed": 2}
N_WEIGHTS = 16
STEP = 2                                              # the magnitude slider removes weights two at a time (12.5 % of 16)
PROBE_X = tuple((2 * i - 7) / 8 for i in range(8))    # -7/8, -5/8, ..., 7/8
TOLERANCE_FACTOR = 1.5                                # "stays within 1.5 times the unpruned validation error"
LAYER_W = ((0.8, -0.05, 0.4), (0.02, -0.6, 0.1))      # the hand-check layer
LAYER_X = (1.0, 2.0, -1.0)
UNIVERSAL_NOTE = ("Teaching network from Arc 5 (8 hidden units, synthetic signal bench). Pruning is shown on this one tiny network; a toy experiment shows the mechanism, "
                  "not how much a real model can be pruned.")


@functools.lru_cache(maxsize=1)
def _teacher_run() -> tuple[dict, dict]:
    data = S5.build_dataset()
    run = M5.train(data, TEACHER_CFG)
    return data, run


def teacher() -> dict[str, Any]:
    data, run = _teacher_run()
    p = M5.model_at(run, run["best_epoch"])
    return {"W": list(p["W"]), "bh": list(p["bh"]), "V": list(p["V"]), "c": float(p["c"])}


def flat_order(params: dict) -> list[tuple[str, int, float]]:
    """Weights from least to most prunable: (layer, index, |w|), ties broken in flat order (all W before V, then by index)."""
    items = [("W", i, abs(float(params["W"][i]))) for i in range(len(params["W"]))] + [("V", i, abs(float(params["V"][i]))) for i in range(len(params["V"]))]
    return sorted(items, key=lambda t: (t[2], 0 if t[0] == "W" else 1, t[1]))


def prune_weights(params: dict, k: int) -> dict:
    """Set the k weights of smallest magnitude (W and V) to zero."""
    if not isinstance(k, int) or isinstance(k, bool) or not 0 <= k <= len(params["W"]) + len(params["V"]):
        raise ValueError(f"k must be an integer between 0 and {len(params['W']) + len(params['V'])}, got {k!r}")
    q = {"W": list(params["W"]), "bh": list(params["bh"]), "V": list(params["V"]), "c": params["c"]}
    for layer, i, _ in flat_order(params)[:k]:
        q[layer][i] = 0.0
    return q


def unit_scores(params: dict) -> list[float]:
    return [abs(float(w)) + abs(float(v)) for w, v in zip(params["W"], params["V"])]


def prune_units(params: dict, m: int) -> dict:
    """Remove the m hidden units of smallest |W|+|V| (their input weight, bias and output weight)."""
    n = len(params["W"])
    if not isinstance(m, int) or isinstance(m, bool) or not 0 <= m <= n:
        raise ValueError(f"m must be an integer between 0 and {n}, got {m!r}")
    sc = unit_scores(params)
    q = {"W": list(params["W"]), "bh": list(params["bh"]), "V": list(params["V"]), "c": params["c"]}
    for j in sorted(range(n), key=lambda j: (sc[j], j))[:m]:
        q["W"][j] = q["bh"][j] = q["V"][j] = 0.0
    return q


def retained_weights(params: dict) -> int:
    return sum(1 for w in list(params["W"]) + list(params["V"]) if w != 0.0)


def mse(params: dict, xs, ts) -> float:
    pred = np.asarray(M5.predict(params, list(xs)), float)
    return float(np.mean((pred - np.asarray(ts, float)) ** 2))


def validation_mse(params: dict) -> float:
    data, _ = _teacher_run()
    xs, ts = M5.split_xy(data, "val")
    return mse(params, xs, ts)


def probe_mse(params: dict) -> float:
    return mse(params, PROBE_X, [S5.target(x) for x in PROBE_X])


def curve(mode: str = "weights") -> list[dict]:
    """Validation error at every slider position: 'weights' (k = 0, 2, ..., 16 removed) or 'units' (m = 0..8 removed)."""
    base = teacher()
    out = []
    if mode == "weights":
        for k in range(0, N_WEIGHTS + 1, STEP):
            q = prune_weights(base, k)
            out.append({"removed": k, "percent": 100.0 * k / N_WEIGHTS, "retained": retained_weights(q), "val_mse": validation_mse(q)})
    elif mode == "units":
        for m in range(0, len(base["W"]) + 1):
            q = prune_units(base, m)
            out.append({"removed": m, "percent": 100.0 * m / len(base["W"]), "retained": retained_weights(q), "val_mse": validation_mse(q)})
    else:
        raise ValueError(f"unknown mode {mode!r}")
    return out


def safe_percent(mode: str = "weights") -> float:
    """The largest pruning level on the grid whose validation error is within TOLERANCE_FACTOR x the unpruned validation error."""
    rows = curve(mode)
    limit = TOLERANCE_FACTOR * rows[0]["val_mse"]
    return max(r["percent"] for r in rows if r["val_mse"] <= limit)


# --- the hand-check layer (2 x 3) -----------------------------------------------------------------------------------------------------------------------------
def layer_output(W, x) -> list[float]:
    return [sum(w * v for w, v in zip(row, x)) for row in W]


def prune_matrix(W, k: int) -> list[list[float]]:
    flat = sorted(((abs(w), i, j) for i, row in enumerate(W) for j, w in enumerate(row)), key=lambda t: (t[0], t[1], t[2]))
    if not isinstance(k, int) or isinstance(k, bool) or not 0 <= k <= len(flat):
        raise ValueError(f"k must be an integer between 0 and {len(flat)}, got {k!r}")
    out = [list(row) for row in W]
    for _a, i, j in flat[:k]:
        out[i][j] = 0.0
    return out


def drop_row(W, i: int) -> list[list[float]]:
    return [[0.0] * len(r) if n == i else list(r) for n, r in enumerate(W)]


def weakest_row(W) -> int:
    norms = [sum(abs(w) for w in row) for row in W]
    return min(range(len(norms)), key=lambda n: (norms[n], n))
