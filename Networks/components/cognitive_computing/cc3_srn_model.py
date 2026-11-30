"""Pure Elman Simple Recurrent Network engine (no Streamlit, no Plotly). One vector implementation does the work; the scalar model is
its one-input / one-hidden-unit / one-output special case and is exposed through the same trace shape. Parameters are fixed teaching values.

    z_t = Wx x_t + Wh h_(t-1) + b_h      h_t = tanh(z_t)      o_t = Wy h_t + b_y      y_t = sigmoid(o_t)

Shapes are validated explicitly (no broadcasting). Sequences are bounded. State reset changes only the initial hidden state."""

from __future__ import annotations

import math
from typing import Any, Sequence

from components.cognitive_computing import cc3_scenarios as S

MAX_STEPS = S.MAX_STEPS
MAX_UNITS = 4
PARAM_MAX = 5.0
Matrix = list[list[float]]


# --- validation ---------------------------------------------------------------------------------------------------------------------------------------

def _finite(v: Any, name: str, lim: float = PARAM_MAX) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{name} must be a finite number")
    if abs(v) > lim:
        raise ValueError(f"{name} must be within ±{lim:g}")
    return float(v)


def validate_symbol(x: Any) -> int:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or x not in S.SYMBOL_CHOICES:
        raise ValueError(f"invalid input symbol {x!r}: use +1 (RISE), 0 (FLAT) or -1 (FALL)")
    return int(x)


def validate_sequence(seq: Sequence[Any], max_len: int = MAX_STEPS) -> tuple[int, ...]:
    if not isinstance(seq, (list, tuple)) or not seq:
        raise ValueError("a sequence needs at least one symbol")
    if len(seq) > max_len:
        raise ValueError(f"a sequence may have at most {max_len} steps")
    return tuple(validate_symbol(x) for x in seq)


def _matrix(M: Any, rows: int, cols: int, name: str) -> Matrix:
    if not isinstance(M, (list, tuple)) or len(M) != rows or any(not isinstance(r, (list, tuple)) or len(r) != cols for r in M):
        raise ValueError(f"{name} must have shape ({rows}, {cols})")
    return [[_finite(v, f"{name} entry") for v in r] for r in M]


def validate_vector_model(m: dict) -> dict:
    """Return a clean copy with shapes (d_h, d_x), (d_h, d_h), (d_h, 1), (d_y, d_h), (d_y, 1) checked against each other."""
    try:
        d_h, d_x = len(m["Wx"]), len(m["Wx"][0])
        d_y = len(m["Wy"])
    except (KeyError, TypeError, IndexError):
        raise ValueError("a vector model needs Wx, Wh, bh, Wy and by") from None
    if not (1 <= d_x <= MAX_UNITS and 1 <= d_h <= MAX_UNITS and 1 <= d_y <= MAX_UNITS):
        raise ValueError(f"dimensions must be between 1 and {MAX_UNITS}")
    return {"id": m.get("id", "custom"), "kind": "vector", "d_x": d_x, "d_h": d_h, "d_y": d_y,
            "Wx": _matrix(m["Wx"], d_h, d_x, "Wx"), "Wh": _matrix(m.get("Wh"), d_h, d_h, "Wh"), "bh": _matrix(m.get("bh"), d_h, 1, "bh"),
            "Wy": _matrix(m["Wy"], d_y, d_h, "Wy"), "by": _matrix(m.get("by"), d_y, 1, "by")}


def as_vector_model(model: dict) -> dict:
    """The scalar model expressed as 1x1 matrices, so a single code path runs both."""
    if model.get("kind") == "vector":
        return validate_vector_model(model)
    return validate_vector_model({"id": model["id"], "Wx": [[model["wx"]]], "Wh": [[model["wh"]]], "bh": [[model["bh"]]],
                                  "Wy": [[model["wy"]]], "by": [[model["by"]]]})


def shapes(model: dict) -> dict[str, tuple[int, int]]:
    m = as_vector_model(model)
    return {"x_t": (m["d_x"], 1), "Wx": (m["d_h"], m["d_x"]), "h_prev": (m["d_h"], 1), "Wh": (m["d_h"], m["d_h"]), "bh": (m["d_h"], 1),
            "z_t": (m["d_h"], 1), "h_t": (m["d_h"], 1), "Wy": (m["d_y"], m["d_h"]), "by": (m["d_y"], 1), "o_t": (m["d_y"], 1), "y_t": (m["d_y"], 1)}


def sigmoid(o: float) -> float:
    return 1.0 / (1.0 + math.exp(-o)) if o >= 0 else math.exp(o) / (1.0 + math.exp(o))


def _matvec(M: Matrix, v: list[float]) -> list[float]:
    return [sum(a * b for a, b in zip(row, v)) for row in M]


def _h0(m: dict, h0: Any) -> list[float]:
    if h0 is None:
        return [0.0] * m["d_h"]
    if isinstance(h0, (int, float)) and not isinstance(h0, bool):
        h0 = [h0] * m["d_h"] if m["d_h"] == 1 else None
    if h0 is None or not isinstance(h0, (list, tuple)) or len(h0) != m["d_h"]:
        raise ValueError(f"the initial hidden state needs {m['d_h']} value(s)")
    return [_finite(v, "hidden state", 1.0) for v in h0]


def _x_vec(m: dict, x: Any) -> list[float]:
    if m["d_x"] == 1:
        return [float(validate_symbol(x))]
    if not isinstance(x, (list, tuple)) or len(x) != m["d_x"]:
        raise ValueError(f"each input needs {m['d_x']} value(s)")
    return [_finite(v, "input", 1.0) for v in x]


# --- forward pass -------------------------------------------------------------------------------------------------------------------------------------

def step(model: dict, x: Any, h_prev: Any) -> dict[str, Any]:
    """One recurrent update with every intermediate term exposed."""
    m = as_vector_model(model)
    xv, hp = _x_vec(m, x), _h0(m, h_prev)
    in_term = _matvec(m["Wx"], xv)
    rec_term = _matvec(m["Wh"], hp)
    bias = [r[0] for r in m["bh"]]
    z = [a + b + c for a, b, c in zip(in_term, rec_term, bias)]
    h = [math.tanh(v) for v in z]
    o = [a + r[0] for a, r in zip(_matvec(m["Wy"], h), m["by"])]
    y = [sigmoid(v) for v in o]
    return {"x": xv, "h_prev": hp, "input_term": in_term, "recurrent_term": rec_term, "bias": bias, "z": z, "h": h, "o": o, "y": y}


def forward(model: dict, sequence: Sequence[Any], h0: Any = None) -> dict[str, Any]:
    """Forward pass over a whole sequence. Step t uses the h computed at step t-1 (never h_0 again)."""
    m = as_vector_model(model)
    seq = validate_sequence(sequence)
    start = _h0(m, h0)
    h = start
    steps = []
    for t, x in enumerate(seq, start=1):
        r = step(model, x, h)
        r["t"], r["symbol"] = t, x
        steps.append(r)
        h = r["h"]
    return {"model_id": m["id"], "sequence": seq, "h0": start, "steps": steps, "final_h": list(h),
            "h_matrix": [s["h"] for s in steps], "y_series": [s["y"] for s in steps]}


def scalar_view(trace: dict) -> list[dict[str, float]]:
    """Flatten a one-unit trace to plain floats (t, x, h_prev, input/recurrent terms, bias, z, h, o, y)."""
    out = []
    for s in trace["steps"]:
        if len(s["h"]) != 1:
            raise ValueError("scalar_view needs a one-hidden-unit model")
        out.append({"t": s["t"], "x": s["x"][0], "h_prev": s["h_prev"][0], "input_term": s["input_term"][0], "recurrent_term": s["recurrent_term"][0],
                    "bias": s["bias"][0], "z": s["z"][0], "h": s["h"][0], "o": s["o"][0], "y": s["y"][0]})
    return out


def run_scalar(sequence: Sequence[Any], h0: float = 0.0, model: dict | None = None) -> list[dict[str, float]]:
    return scalar_view(forward(model or S.SCALAR, sequence, h0))


def current_only(x: Any, model: dict | None = None) -> dict[str, float]:
    """What a model that sees ONLY x_t would output: the same update with the previous state fixed at zero."""
    return run_scalar([x], 0.0, model)[0]


def context_contrast(h_prev_a: float, h_prev_b: float, x: int = 0, model: dict | None = None) -> dict[str, dict[str, float]]:
    """The same current input and parameters; only the previous hidden state differs."""
    mdl = model or S.SCALAR
    out = {}
    for key, hp in (("a", h_prev_a), ("b", h_prev_b)):
        r = step(mdl, x, hp)
        out[key] = {"x": r["x"][0], "h_prev": r["h_prev"][0], "input_term": r["input_term"][0], "recurrent_term": r["recurrent_term"][0], "bias": r["bias"][0],
                    "z": r["z"][0], "h": r["h"][0], "o": r["o"][0], "y": r["y"][0]}
    return out


# --- comparisons --------------------------------------------------------------------------------------------------------------------------------------

def compare(model: dict, seq_a: Sequence[Any], seq_b: Sequence[Any], h0: Any = None, tol: float = 1e-12) -> dict[str, Any]:
    """Run two equal-length sequences with the same model and initial state; report per-step differences and the first divergence."""
    a, b = forward(model, seq_a, h0), forward(model, seq_b, h0)
    if len(a["steps"]) != len(b["steps"]):
        raise ValueError("compared sequences must have the same length")
    dh = [max(abs(p - q) for p, q in zip(sa["h"], sb["h"])) for sa, sb in zip(a["steps"], b["steps"])]
    dy = [max(abs(p - q) for p, q in zip(sa["y"], sb["y"])) for sa, sb in zip(a["steps"], b["steps"])]
    return {"a": a, "b": b, "dh": dh, "dy": dy,
            "first_input_difference": next((i + 1 for i, (p, q) in enumerate(zip(a["sequence"], b["sequence"])) if p != q), None),
            "first_state_difference": next((i + 1 for i, d in enumerate(dh) if d > tol), None),
            "same_multiset": sorted(a["sequence"]) == sorted(b["sequence"])}


def boundary(model: dict, seq_a: Sequence[Any], seq_b: Sequence[Any], policy: str = "reset", h0: Any = None) -> dict[str, Any]:
    """Run A, then B. 'reset' starts B from the initial state; 'carry' starts B from A's final hidden state. Parameters are never touched."""
    if policy not in S.POLICIES:
        raise ValueError(f"policy must be one of {S.POLICIES}")
    m = as_vector_model(model)
    run_a = forward(model, seq_a, h0)
    start_b = list(run_a["final_h"]) if policy == "carry" else _h0(m, h0)
    run_b = forward(model, seq_b, start_b)
    return {"policy": policy, "a": run_a, "b": run_b, "b_initial_h": start_b, "handoff": list(run_a["final_h"]) if policy == "carry" else None}


def stale_state_run(model: dict, seq_a: Sequence[Any], seq_b: Sequence[Any]) -> dict[str, Any]:
    """The simulated BUG: B silently inherits A's state although the incidents are unrelated (the 'carry' computation, labelled a defect)."""
    out = boundary(model, seq_a, seq_b, "carry")
    out["bug"] = "stale_state"
    return out


# --- recurrence-only probe ----------------------------------------------------------------------------------------------------------------------------

def probe(w_h: float, h0: float = S.PROBE_H0, steps: int = S.PROBE_STEPS) -> list[float]:
    """h_t = tanh(w_h * h_(t-1)); current input and hidden bias are zero. Returns [h_0, h_1, ..., h_steps]."""
    w = _finite(w_h, "w_h", S.PROBE_WH_RANGE[1])
    if w < S.PROBE_WH_RANGE[0]:
        raise ValueError("w_h must be non-negative in this probe")
    h = _finite(h0, "h_0", 1.0)
    if not isinstance(steps, int) or isinstance(steps, bool) or not 1 <= steps <= 20:
        raise ValueError("steps must be an integer between 1 and 20")
    out = [h]
    for _ in range(steps):
        h = math.tanh(w * h)
        out.append(h)
    return out


def probe_sensitivity(w_h: float, h0_a: float = S.PROBE_H0, h0_b: float = S.PROBE_H0_NEAR, steps: int = S.PROBE_STEPS) -> dict[str, Any]:
    a, b = probe(w_h, h0_a, steps), probe(w_h, h0_b, steps)
    return {"a": a, "b": b, "diff": [abs(p - q) for p, q in zip(a, b)]}


def tanh_slope(z: float) -> float:
    """d tanh / dz = 1 - tanh(z)^2: how strongly a small change in the pre-activation shows up in h."""
    return 1.0 - math.tanh(z) ** 2
