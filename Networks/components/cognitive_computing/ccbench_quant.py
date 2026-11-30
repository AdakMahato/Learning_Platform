"""Lab bench, quantization (syllabus Model Optimization, item "quantization"): store the weights of the trained Arc 5 network with fewer bits and read what that does to the weights, the storage and
the predictions. Pure engine (no Streamlit).

The network is the one `ccbench_prune` uses: Arc 5, one input, 8 tanh hidden units, a linear read-out, trained by `cc5_model.train` and taken at its best-validation epoch. The quantized
parameters are the 8 input weights W and the 8 output weights V; each of the two tensors gets its own scale. Biases stay in 32-bit floating point (stated to the learner).

Conventions, all stated in the lab:
  * signed symmetric integer grid: q in [-(2^(b-1) - 1), 2^(b-1) - 1] (the most negative code -2^(b-1) is not used), so b = 2 has the codes -1, 0, 1;
  * range r = (range setting) x max|w| of the tensor, scale s = r / q_max; the range setting is 100 % (no clipping), 75 % or 50 %;
  * q = clip(round(w / s), -q_max, q_max) and w_hat = s x q; a weight beyond the range saturates at +-q_max;
  * rounding of an exact tie (w / s exactly halfway between two integers): "away from zero" (default) or "to even"; the division is done in exact rational arithmetic, so a tie is
    decided as on paper and never by a floating-point accident;
  * a tensor whose weights are all zero gets s = 1 and every q = 0.
Storage counts the quantized weights (n x b bits) and one 32-bit scale per tensor; the parameter count stays 16 whatever b is."""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Any

import numpy as np

from components.cognitive_computing import ccbench_prune as E
from components.cognitive_computing import cc5_model as M5

BITS = (8, 6, 4, 3, 2)
RANGE_SETTINGS = (1.0, 0.75, 0.5)
ROUNDING = ("away", "even")
FLOAT_BITS = 32
SCALE_BITS = 32
TOLERANCE_FACTOR = 1.5                                   # "stays within 1.5 times the full-precision validation error"
UNIVERSAL_NOTE = ("Teaching network from Arc 5 (8 hidden units, synthetic signal bench). Quantization is shown on this one tiny network with a plain per-tensor scheme; a toy experiment shows the "
                  "mechanism, not how many bits a real model needs.")


def q_max(bits: int) -> int:
    if not isinstance(bits, int) or isinstance(bits, bool) or not 2 <= bits <= 16:
        raise ValueError(f"bits must be an integer from 2 to 16, got {bits!r}")
    return 2 ** (bits - 1) - 1


def _round_exact(r: Fraction, mode: str) -> int:
    """Round an exact rational to an integer; ties go away from zero ('away') or to the even neighbour ('even')."""
    if mode not in ROUNDING:
        raise ValueError(f"rounding must be one of {ROUNDING}, got {mode!r}")
    sign = -1 if r < 0 else 1
    a = abs(r)
    lower = math.floor(a)
    frac = a - lower
    if frac > Fraction(1, 2):
        n = lower + 1
    elif frac < Fraction(1, 2):
        n = lower
    elif mode == "away":
        n = lower + 1
    else:
        n = lower if lower % 2 == 0 else lower + 1
    return sign * n


def quantize_tensor(weights, bits: int, range_setting: float = 1.0, mode: str = "away") -> dict[str, Any]:
    """Quantize one tensor. Returns scale, integer codes, reconstructed values, per-weight error and which weights saturated."""
    qm = q_max(bits)
    if range_setting not in RANGE_SETTINGS and not (0 < range_setting <= 1):
        raise ValueError(f"range setting must be in (0, 1], got {range_setting!r}")
    ws = [float(w) for w in weights]
    if not all(math.isfinite(w) for w in ws):
        raise ValueError("weights must be finite")
    biggest = max((abs(w) for w in ws), default=0.0)
    if biggest == 0.0:
        return {"scale": 1.0, "q": [0] * len(ws), "w_hat": [0.0] * len(ws), "error": [0.0] * len(ws), "clipped": [False] * len(ws), "all_zero": True, "bits": bits}
    scale = Fraction(biggest) * Fraction(range_setting).limit_denominator(1000) / qm
    q, clipped = [], []
    for w in ws:
        n = _round_exact(Fraction(w) / scale, mode)
        c = abs(n) > qm
        q.append(max(-qm, min(qm, n)))
        clipped.append(c)
    w_hat = [float(scale * n) for n in q]
    return {"scale": float(scale), "q": q, "w_hat": w_hat, "error": [h - w for h, w in zip(w_hat, ws)], "clipped": clipped, "all_zero": False, "bits": bits}


def quantize_model(params: dict, bits: int, range_setting: float = 1.0, mode: str = "away") -> dict[str, Any]:
    """Quantize W and V of a network; returns the new parameters plus both tensors' details."""
    qw = quantize_tensor(params["W"], bits, range_setting, mode)
    qv = quantize_tensor(params["V"], bits, range_setting, mode)
    new = {"W": qw["w_hat"], "bh": list(params["bh"]), "V": qv["w_hat"], "c": params["c"]}
    return {"params": new, "W": qw, "V": qv, "bits": bits, "range_setting": range_setting, "mode": mode}


def storage_bits(bits: int, n_weights: int = E.N_WEIGHTS, tensors: int = 2) -> dict[str, int]:
    weights = n_weights * bits
    scales = tensors * SCALE_BITS
    return {"weights": weights, "scales": scales, "total": weights + scales, "float32_weights": n_weights * FLOAT_BITS, "parameters": n_weights}


def _mse(params: dict, xs, ts) -> float:
    return float(np.mean((np.asarray(M5.predict(params, list(xs)), float) - np.asarray(ts, float)) ** 2))


def train_mse(params: dict) -> float:
    data, _ = E._teacher_run()
    xs, ts = M5.split_xy(data, "train")
    return _mse(params, xs, ts)


def metrics(params: dict, original: dict | None = None) -> dict[str, float]:
    """Training error (not held-out), validation error (held-out from training) and, if the full-precision weights are given, the weight error."""
    out = {"train_mse": train_mse(params), "val_mse": E.validation_mse(params), "probe_mse": E.probe_mse(params)}
    if original is not None:
        a = list(original["W"]) + list(original["V"])
        b = list(params["W"]) + list(params["V"])
        errs = [y - x for x, y in zip(a, b)]
        out["max_abs_error"] = max(abs(e) for e in errs)
        out["rmse"] = math.sqrt(sum(e * e for e in errs) / len(errs))
    return out


def curve(range_setting: float = 1.0, mode: str = "away") -> list[dict]:
    base = E.teacher()
    full = metrics(base, base)
    rows = [{"bits": FLOAT_BITS, "label": "32-bit float", **full, "ratio": 1.0, "storage_total": FLOAT_BITS * E.N_WEIGHTS}]
    for b in BITS:
        qm = quantize_model(base, b, range_setting, mode)
        m = metrics(qm["params"], base)
        rows.append({"bits": b, "label": f"{b}-bit", **m, "ratio": m["val_mse"] / full["val_mse"], "storage_total": storage_bits(b)["total"]})
    return rows


def min_bits(range_setting: float = 1.0, mode: str = "away") -> int:
    """The fewest bits whose validation error is at most TOLERANCE_FACTOR x the full-precision validation error, requiring every wider setting in the grid to pass as well."""
    rows = [r for r in curve(range_setting, mode) if r["bits"] != FLOAT_BITS]
    best = None
    for r in rows:                                         # BITS runs from wide to narrow
        if r["ratio"] <= TOLERANCE_FACTOR:
            best = r["bits"]
        else:
            break
    if best is None:
        raise ValueError("no bit width in the grid meets the tolerance")
    return best


# --- the hand-check layer (2 x 3, the same matrix as the pruning lab) -----------------------------------------------------------------------------------------
def layer_flat():
    return [w for row in E.LAYER_W for w in row]


def layer_quantized(bits: int, range_setting: float = 1.0, mode: str = "away") -> dict[str, Any]:
    qt = quantize_tensor(layer_flat(), bits, range_setting, mode)
    wh = [qt["w_hat"][0:3], qt["w_hat"][3:6]]
    return {**qt, "w_hat_matrix": wh, "y": E.layer_output(E.LAYER_W, E.LAYER_X), "y_hat": E.layer_output(wh, E.LAYER_X)}


def calc_rows(bits: int, range_setting: float = 1.0, mode: str = "away") -> list[dict]:
    """The step-by-step table for the hand-check layer: weight, w/s, integer code, reconstructed value, error."""
    qt = layer_quantized(bits, range_setting, mode)
    s = qt["scale"]
    rows = []
    for i, w in enumerate(layer_flat()):
        rows.append({"weight": f"w{i // 3 + 1}{i % 3 + 1}", "value w": w, "w / s": w / s, "code q": qt["q"][i], "w_hat = s x q": qt["w_hat"][i], "error w_hat - w": qt["error"][i], "saturated": qt["clipped"][i]})
    return rows
