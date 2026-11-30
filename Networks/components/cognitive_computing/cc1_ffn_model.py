"""Cognitive Computing Arc 1 - pure mathematical engine for the feedforward-network lessons (no Streamlit, no NumPy broadcasting).

Convention (column vectors, used everywhere in the course): input x has shape (n_in, 1); W[l] has shape (units_l, units_{l-1});
b[l], z[l], a[l] have shape (units_l, 1);  z[l] = W[l] a[l-1] + b[l];  a[l] = phi_l(z[l]);  a[0] = x.
Internally vectors are plain tuples of floats; matrices are tuples of row tuples, so a wrong shape is an explicit ShapeError
and is never silently transposed or broadcast.

The canonical teaching network is HAND-SPECIFIED (not trained, not calibrated). Its output is an illustrative pattern score.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Sequence

ACTIVATIONS = ("identity", "relu", "sigmoid", "tanh")
THRESHOLD = 0.5                                     # demo label: class 1 if score >= THRESHOLD
FEATURES = ("rise_cue", "corroboration_cue")
PARAMETER_SOURCE = "explicit_demo_parameters"
MODEL_ID = "cc1_canonical_2_2_1"
WEIGHT_RANGE = (-2.0, 2.0)                          # bounded learner edits
BIAS_RANGE = (-2.0, 2.0)
GRID_N = 41                                         # decision-surface grid is GRID_N x GRID_N over [0,1]^2


class ShapeError(ValueError):
    """Raised for incompatible matrix/vector dimensions - the engine never transposes or broadcasts to hide them."""


# --- activations -----------------------------------------------------------------------------------------------------------------

def _require_finite(*values: float) -> None:
    for v in values:
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
            raise ValueError(f"non-finite or non-numeric value: {v!r}")


def sigmoid(z: float) -> float:
    """1/(1+exp(-z)), evaluated in the numerically stable form for either sign of z."""
    _require_finite(z)
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def activate(name: str, z: float) -> float:
    _require_finite(z)
    if name == "identity":
        return float(z)
    if name == "relu":
        return z if z > 0 else 0.0
    if name == "sigmoid":
        return sigmoid(z)
    if name == "tanh":
        return math.tanh(z)
    raise ValueError(f"unknown activation {name!r}; expected one of {ACTIVATIONS}")


def activation_curve(name: str, lo: float = -4.0, hi: float = 4.0, n: int = 161) -> tuple[tuple[float, ...], tuple[float, ...]]:
    xs = tuple(lo + (hi - lo) * i / (n - 1) for i in range(n))
    return xs, tuple(activate(name, x) for x in xs)


def activation_table(z: float) -> dict[str, float]:
    return {name: activate(name, z) for name in ACTIVATIONS}


def sigmoid_breakdown(z: float) -> dict[str, float]:
    """Calculator-style steps for sigmoid(z): exp(-z), the denominator 1+exp(-z), and the reciprocal."""
    e = math.exp(-z)
    den = 1.0 + e
    return {"z": z, "exp_neg_z": e, "denominator": den, "sigmoid": 1.0 / den}


def class_label(score: float, threshold: float = THRESHOLD) -> int:
    """Demo class convention: 1 if score >= threshold (inclusive), else 0."""
    return 1 if score >= threshold else 0


# --- single neuron ---------------------------------------------------------------------------------------------------------------

def neuron(x: Sequence[float], w: Sequence[float], b: float, activation: str = "relu") -> dict:
    """z = sum(w_i x_i) + b ; a = phi(z). Returns every intermediate value so figures and tables share one source."""
    if len(x) != len(w):
        raise ShapeError(f"{len(x)} inputs but {len(w)} weights")
    _require_finite(b, *x, *w)
    contributions = tuple(wi * xi for wi, xi in zip(w, x))
    weighted_sum = sum(contributions)
    z = weighted_sum + b
    return {"x": tuple(x), "w": tuple(w), "b": b, "contributions": contributions, "weighted_sum": weighted_sum,
            "z": z, "activation": activation, "a": activate(activation, z)}


M1_PARAMS = {"w": (1.5, -0.5), "b": -0.4, "activation": "relu"}
M1_INPUT = (0.8, 0.6)


def m1_neuron(x: Sequence[float] = M1_INPUT, b: float = M1_PARAMS["b"], activation: str = "relu") -> dict:
    return neuron(x, M1_PARAMS["w"], b, activation)


# --- linear decision boundary (single unit, class 1 when z >= 0) --------------------------------------------------------------------

def boundary(w1: float, w2: float, b: float) -> dict:
    """Describe the zero locus w1*x1 + w2*x2 + b = 0 without ever dividing by zero.
    kind: 'sloped' (x2 = slope*x1 + intercept), 'vertical' (x1 = const), 'horizontal' is a sloped line with slope 0,
    or 'none' when w1 = w2 = 0 (z is the constant b, so every point has one class)."""
    _require_finite(w1, w2, b)
    if w2 != 0:
        return {"kind": "sloped", "slope": -w1 / w2, "intercept": -b / w2, "x1": None}
    if w1 != 0:
        return {"kind": "vertical", "slope": None, "intercept": None, "x1": -b / w1}
    return {"kind": "none", "slope": None, "intercept": None, "x1": None, "constant_class": class_label(b, 0.0)}


def boundary_segment(w1: float, w2: float, b: float, lo: float = 0.0, hi: float = 1.0) -> tuple[tuple[float, float], ...]:
    """Points of the zero locus clipped to the square [lo,hi]^2 (empty if the line misses it)."""
    d = boundary(w1, w2, b)
    pts: list[tuple[float, float]] = []
    eps = 1e-12
    if d["kind"] == "none":
        return ()
    if d["kind"] == "vertical":
        return ((d["x1"], lo), (d["x1"], hi)) if lo - eps <= d["x1"] <= hi + eps else ()
    for x1 in (lo, hi):
        x2 = d["slope"] * x1 + d["intercept"]
        if lo - eps <= x2 <= hi + eps:
            pts.append((x1, x2))
    for x2 in (lo, hi):
        if d["slope"] != 0:
            x1 = (x2 - d["intercept"]) / d["slope"]
            if lo - eps <= x1 <= hi + eps:
                pts.append((x1, x2))
    uniq: list[tuple[float, float]] = []
    for p in pts:
        if not any(abs(p[0] - q[0]) < 1e-9 and abs(p[1] - q[1]) < 1e-9 for q in uniq):
            uniq.append(p)
    return tuple(uniq[:2])


def linear_class(x1: float, x2: float, w1: float, w2: float, b: float) -> int:
    return 1 if w1 * x1 + w2 * x2 + b >= 0 else 0


# --- layered network -------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Layer:
    W: tuple[tuple[float, ...], ...]               # shape (units, previous units)
    b: tuple[float, ...]                           # length units  (shape (units, 1))
    activation: str


@dataclass(frozen=True)
class Network:
    n_inputs: int
    layers: tuple[Layer, ...]
    feature_names: tuple[str, ...] = FEATURES

    @property
    def widths(self) -> tuple[int, ...]:
        return (self.n_inputs,) + tuple(len(layer.b) for layer in self.layers)


def matrix_shape(m: Sequence[Sequence[float]]) -> tuple[int, int]:
    rows = len(m)
    if rows == 0:
        raise ShapeError("empty matrix")
    cols = len(m[0])
    if cols == 0 or any(len(r) != cols for r in m):
        raise ShapeError("ragged or empty matrix rows")
    return rows, cols


def matmul_shape(a: tuple[int, int], b: tuple[int, int]) -> tuple[int, int]:
    """Shape of A @ B for A(r1,c1) and B(r2,c2); raises ShapeError with the reason if c1 != r2. Never transposes."""
    if a[1] != b[0]:
        raise ShapeError(f"cannot multiply {a[0]}x{a[1]} by {b[0]}x{b[1]}: inner dimensions {a[1]} and {b[0]} differ")
    return a[0], b[1]


def validate_network(net: Network) -> None:
    """Shape, finiteness and activation checks. Raises ShapeError / ValueError; never repairs anything."""
    if net.n_inputs < 1 or not net.layers:
        raise ShapeError("a network needs at least one input and one layer")
    prev = net.n_inputs
    for i, layer in enumerate(net.layers, start=1):
        rows, cols = matrix_shape(layer.W)
        if cols != prev:
            raise ShapeError(f"layer {i}: W has {cols} columns but the previous layer has {prev} units (expected (units, {prev}))")
        if len(layer.b) != rows:
            raise ShapeError(f"layer {i}: bias has length {len(layer.b)} but the layer has {rows} units")
        if layer.activation not in ACTIVATIONS:
            raise ValueError(f"layer {i}: unknown activation {layer.activation!r}")
        _require_finite(*layer.b, *(v for row in layer.W for v in row))
        prev = rows
    if len(net.feature_names) != net.n_inputs:
        raise ShapeError("feature_names length must equal n_inputs")


def make_network(W1, b1, W2, b2, hidden="relu", output="sigmoid") -> Network:
    net = Network(2, (Layer(tuple(tuple(float(v) for v in r) for r in W1), tuple(float(v) for v in b1), hidden),
                      Layer(tuple(tuple(float(v) for v in r) for r in W2), tuple(float(v) for v in b2), output)))
    validate_network(net)
    return net


def canonical_network() -> Network:
    """The immutable 2-2-1 teaching network (hand-specified parameters; not trained)."""
    return make_network([[1, 1], [1, -1]], [-0.8, 0.2], [[1.2, 0.5]], [-0.4])


CANONICAL = canonical_network()

CANONICAL_POINTS: dict[str, tuple[float, float]] = {
    "FFN-P1": (0.8, 0.6), "FFN-P2": (0.2, 0.1), "FFN-P3": (0.9, 0.8),
    "FFN-P4": (0.9, 0.1), "FFN-P5": (0.0, 0.0), "FFN-P6": (1.0, 1.0)}
POINT_PURPOSE = {"FFN-P1": "main forward pass", "FFN-P2": "lower-score comparison", "FFN-P3": "high / high",
                 "FFN-P4": "different hidden representation", "FFN-P5": "origin", "FFN-P6": "upper corner"}


def forward(net: Network, x: Sequence[float]) -> dict:
    """Layer-by-layer forward pass. Returns the full trace: per layer z, a, contributions and shapes, then output z, score, label."""
    validate_network(net)
    if len(x) != net.n_inputs:
        raise ShapeError(f"input has {len(x)} entries but the network expects ({net.n_inputs}, 1)")
    _require_finite(*x)
    a_prev = tuple(float(v) for v in x)
    layers = []
    for layer in net.layers:
        contrib = tuple(tuple(w * a for w, a in zip(row, a_prev)) for row in layer.W)
        z = tuple(sum(c) + bi for c, bi in zip(contrib, layer.b))
        a = tuple(activate(layer.activation, zi) for zi in z)
        layers.append({"W_shape": matrix_shape(layer.W), "b_shape": (len(layer.b), 1), "a_prev": a_prev, "contributions": contrib,
                       "z": z, "a": a, "activation": layer.activation, "shape_z": (len(z), 1)})
        a_prev = a
    out = layers[-1]
    score = out["a"][0] if len(out["a"]) == 1 else None
    return {"input": tuple(float(v) for v in x), "layers": layers, "output_z": out["z"][0] if len(out["z"]) == 1 else None,
            "output": out["a"], "score": score, "label": class_label(score) if score is not None else None}


def forward_canonical(point: str | Sequence[float]) -> dict:
    x = CANONICAL_POINTS[point] if isinstance(point, str) else point
    return forward(CANONICAL, x)


# --- parameter edits (immutable; the canonical baseline is never mutated) -----------------------------------------------------------------

def parameter_ids(net: Network = CANONICAL) -> tuple[str, ...]:
    ids = []
    for li, layer in enumerate(net.layers, start=1):
        for r, row in enumerate(layer.W, start=1):
            for c in range(1, len(row) + 1):
                ids.append(f"W{li}[{r},{c}]")
        for r in range(1, len(layer.b) + 1):
            ids.append(f"b{li}[{r}]")
    return tuple(ids)


def _parse_param(pid: str) -> tuple[str, int, int, int | None]:
    import re
    m = re.fullmatch(r"([Wb])(\d)\[(\d+)(?:,(\d+))?\]", pid)
    if not m:
        raise ValueError(f"bad parameter id {pid!r}")
    kind, layer, r, c = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
    if (kind == "W") != (c is not None):
        raise ValueError(f"bad parameter id {pid!r}")
    return kind, layer, r, int(c) if c else None


def get_parameter(net: Network, pid: str) -> float:
    kind, li, r, c = _parse_param(pid)
    layer = net.layers[li - 1]
    return layer.W[r - 1][c - 1] if kind == "W" else layer.b[r - 1]


def set_parameter(net: Network, pid: str, value: float) -> Network:
    """Return a NEW network with one parameter replaced (bounded to the teaching range)."""
    _require_finite(value)
    lo, hi = WEIGHT_RANGE if pid.startswith("W") else BIAS_RANGE
    if not lo <= value <= hi:
        raise ValueError(f"{pid} must be within [{lo}, {hi}]")
    kind, li, r, c = _parse_param(pid)
    layers = list(net.layers)
    layer = layers[li - 1]
    if kind == "W":
        W = [list(row) for row in layer.W]
        W[r - 1][c - 1] = float(value)
        layers[li - 1] = replace(layer, W=tuple(tuple(row) for row in W))
    else:
        b = list(layer.b)
        b[r - 1] = float(value)
        layers[li - 1] = replace(layer, b=tuple(b))
    new = replace(net, layers=tuple(layers))
    validate_network(new)
    return new


def set_activation(net: Network, layer_index: int, name: str) -> Network:
    if name not in ACTIVATIONS:
        raise ValueError(f"unknown activation {name!r}")
    layers = list(net.layers)
    layers[layer_index - 1] = replace(layers[layer_index - 1], activation=name)
    return replace(net, layers=tuple(layers))


def network_from_card(model: dict) -> Network:
    """Rebuild a validated Network from a stored model-card 'model' dict (raises on malformed data)."""
    w = model["weights"]
    return make_network(w["W1"], w["b1"], w["W2"], w["b2"], model.get("hidden_activation", "relu"), model.get("output_activation", "sigmoid"))


def network_to_card(net: Network) -> dict:
    return {"model_id": MODEL_ID, "feature_names": list(net.feature_names), "parameter_source": PARAMETER_SOURCE,
            "architecture": list(net.widths), "hidden_activation": net.layers[0].activation,
            "output_activation": net.layers[1].activation, "decision_threshold": THRESHOLD,
            "weights": {"W1": [list(r) for r in net.layers[0].W], "b1": list(net.layers[0].b),
                        "W2": [list(r) for r in net.layers[1].W], "b2": list(net.layers[1].b)}}


def is_canonical(net: Network) -> bool:
    return net == CANONICAL


# --- decision surface ---------------------------------------------------------------------------------------------------------------

def grid_axis(n: int = GRID_N) -> tuple[float, ...]:
    if not 2 <= n <= 101:
        raise ValueError("grid size must be between 2 and 101")
    return tuple(i / (n - 1) for i in range(n))


def score_surface(net: Network, n: int = GRID_N) -> tuple[tuple[tuple[float, ...], ...], tuple[float, ...]]:
    """Scores over the bounded unit square: rows indexed by x2, columns by x1 (so Z[j][i] = score(x1=axis[i], x2=axis[j]))."""
    axis = grid_axis(n)
    z = tuple(tuple(forward(net, (x1, x2))["score"] for x1 in axis) for x2 in axis)
    return z, axis


# --- feature scaling micro-example --------------------------------------------------------------------------------------------------

def min_max_scale(x: float, lo: float, hi: float) -> float:
    _require_finite(x, lo, hi)
    if hi <= lo:
        raise ValueError("hi must exceed lo")
    return (x - lo) / (hi - lo)


# --- XOR -------------------------------------------------------------------------------------------------------------------------

XOR_TABLE: tuple[tuple[tuple[int, int], int], ...] = (((0, 0), 0), ((0, 1), 1), ((1, 0), 1), ((1, 1), 0))


def xor_network() -> Network:
    """h1 = ReLU(x1+x2), h2 = ReLU(x1+x2-1), z_out = h1 - 2 h2 - 0.5, s = sigmoid(z_out). Hand-specified; not trained."""
    return make_network([[1, 1], [1, 1]], [0.0, -1.0], [[1.0, -2.0]], [-0.5])


def xor_rows() -> list[dict]:
    net = xor_network()
    rows = []
    for x, target in XOR_TABLE:
        t = forward(net, x)
        rows.append({"input": x, "target": target, "h": t["layers"][0]["a"], "z_out": t["output_z"], "score": t["score"],
                     "label": t["label"], "correct": t["label"] == target})
    return rows


def linear_xor_errors(w1: float, w2: float, b: float) -> dict:
    """Predictions and errors of one linear threshold unit (class 1 iff z >= 0) on the four XOR rows."""
    preds, wrong = [], []
    for x, target in XOR_TABLE:
        p = linear_class(x[0], x[1], w1, w2, b)
        preds.append((x, target, p))
        if p != target:
            wrong.append(x)
    tp = sum(1 for _, t, p in preds if t == 1 and p == 1)
    fp = sum(1 for _, t, p in preds if t == 0 and p == 1)
    fn = sum(1 for _, t, p in preds if t == 1 and p == 0)
    tn = sum(1 for _, t, p in preds if t == 0 and p == 0)
    return {"predictions": preds, "errors": len(wrong), "wrong": wrong, "correct": 4 - len(wrong),
            "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn}}


def xor_linear_conditions(w1: float, w2: float, b: float) -> list[dict]:
    """The four inequalities a perfect XOR separator would need, evaluated for given parameters (True = satisfied)."""
    return [{"point": (0, 0), "needs": "b < 0", "ok": b < 0},
            {"point": (1, 0), "needs": "w1 + b >= 0", "ok": w1 + b >= 0},
            {"point": (0, 1), "needs": "w2 + b >= 0", "ok": w2 + b >= 0},
            {"point": (1, 1), "needs": "w1 + w2 + b < 0", "ok": w1 + w2 + b < 0}]


def best_linear_xor_accuracy(step: float = 0.25, bound: float = 3.0) -> int:
    """Brute-force evidence (NOT a proof): the best number of correct rows over a bounded grid of (w1, w2, b). Always <= 3.
    The proof is the algebraic contradiction in xor_linear_conditions."""
    n = int(round(2 * bound / step))
    vals = [-bound + i * step for i in range(n + 1)]
    best = 0
    for w1 in vals:
        for w2 in vals:
            for b in vals:
                best = max(best, linear_xor_errors(w1, w2, b)["correct"])
    return best


def xor_fix_attempt(w1: float = 1.0, w2: float = 1.0, b: float = -0.5) -> dict:
    """Start from a unit that gets (1,1) wrong; lower b just enough to push (1,1) to class 0 and report which positives are lost."""
    start = linear_xor_errors(w1, w2, b)
    b2 = b - (w1 + w2 + b) - 1e-6                    # smallest practical shift putting (1,1) strictly below zero
    after = linear_xor_errors(w1, w2, b2)
    lost = [x for x, t, p in after["predictions"] if t == 1 and p == 0]
    return {"start_wrong": start["wrong"], "new_b": b2, "after_wrong": after["wrong"], "positives_lost": lost}


def hidden_space_points() -> list[dict]:
    """XOR inputs mapped into the hidden representation (h1, h2): linearly separable by the output unit."""
    return [{"input": r["input"], "h": r["h"], "target": r["target"]} for r in xor_rows()]
