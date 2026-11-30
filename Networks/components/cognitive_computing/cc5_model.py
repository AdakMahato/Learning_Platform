"""Pure engine for Cognitive Computing Arc 5 (no Streamlit, no Plotly): a bounded, deterministic educational trainer.

Model (design section 4): scalar input x, hidden layer z_j = W_j x + b_j, h_j = tanh(z_j), linear output yhat = sum_j V_j h_j + c.
Loss: L = (1/(2N)) sum_n (yhat_n - t_n)^2  (mean half-squared error), plus an optional teaching regulariser (lam/2)(sum W^2 + sum V^2).
Backprop is explicit: dL/dyhat_n = (yhat_n - t_n)/N; dL/dV_j = sum_n dL/dyhat_n h_nj; delta_nj = dL/dyhat_n V_j (1 - h_nj^2); dL/dW_j = sum_n delta_nj x_n; dL/db_j = sum_n delta_nj;
dL/dc = sum_n dL/dyhat_n. Update: theta <- theta - eta * gradient (optionally after clipping the global gradient norm).

Rules enforced here: gradients and checkpoint choice use TRAINING rows only unless the declared early-stopping rule reads the validation loss; every loop is bounded (width <= 8, epochs <= 400);
all randomness is a local generator seeded from named settings; non-finite or out-of-range settings are rejected before any computation. Functions take and return plain JSON-safe
dicts/lists. The finite-difference check is a diagnostic only; it is never the gradient the trainer uses."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from components.cognitive_computing import cc5_scenarios as S

Params = dict[str, Any]


# --- validation ------------------------------------------------------------------------------------------------------------------------------------------

def _finite(name: str, v: Any) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number, got {v!r}") from None
    if not math.isfinite(x):
        raise ValueError(f"{name} must be finite, got {v!r}")
    return x


def _integer(name: str, v: Any) -> int:
    x = _finite(name, v)
    if abs(x - round(x)) > 1e-9:
        raise ValueError(f"{name} must be a whole number, got {v!r}")
    return int(round(x))


@dataclass(frozen=True)
class TrainConfig:
    width: int = S.WIDTH_DEFAULT
    lr: float = S.LR_DEFAULT
    epochs: int = S.EPOCHS_DEFAULT
    seed: int = S.SEED_DEFAULT
    l2: float = 0.0
    clip: float | None = None
    patience: int | None = None

    def validate(self) -> "TrainConfig":
        lo, hi = S.WIDTH_RANGE
        if not lo <= _integer("width", self.width) <= hi:
            raise ValueError(f"width must be between {lo} and {hi}, got {self.width!r}")
        lo, hi = S.LR_RANGE
        if not lo - 1e-12 <= _finite("learning rate", self.lr) <= hi + 1e-12:
            raise ValueError(f"learning rate must be between {lo} and {hi}, got {self.lr!r}")
        if not 1 <= _integer("epochs", self.epochs) <= S.EPOCH_MAX:
            raise ValueError(f"epochs must be between 1 and {S.EPOCH_MAX}, got {self.epochs!r}")
        if not 0 <= _integer("seed", self.seed) <= 10_000:
            raise ValueError(f"seed must be between 0 and 10000, got {self.seed!r}")
        lo, hi = S.L2_RANGE
        if not lo <= _finite("l2", self.l2) <= hi + 1e-12:
            raise ValueError(f"l2 must be between {lo} and {hi}, got {self.l2!r}")
        if self.clip is not None and not 0 < _finite("clip", self.clip) <= S.CLIP_MAX_NORM:
            raise ValueError(f"clip must be in (0, {S.CLIP_MAX_NORM}], got {self.clip!r}")
        if self.patience is not None:
            lo, hi = S.PATIENCE_RANGE
            if not lo <= _integer("patience", self.patience) <= hi:
                raise ValueError(f"patience must be between {lo} and {hi}, got {self.patience!r}")
        return self

    def to_dict(self) -> dict[str, Any]:
        return {"width": int(self.width), "lr": float(self.lr), "epochs": int(self.epochs), "seed": int(self.seed), "l2": float(self.l2),
                "clip": None if self.clip is None else float(self.clip), "patience": None if self.patience is None else int(self.patience)}


# --- activations -----------------------------------------------------------------------------------------------------------------------------------------

def tanh_deriv_from_h(h: float) -> float:
    return 1.0 - h * h


def sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z)) if z >= 0 else math.exp(z) / (1.0 + math.exp(z))


def sigmoid_deriv(z: float) -> float:
    s = sigmoid(z)
    return s * (1.0 - s)


# --- the network ----------------------------------------------------------------------------------------------------------------------------------------

def init_params(width: int, seed: int) -> Params:
    lo, hi = S.WIDTH_RANGE
    if not lo <= _integer("width", width) <= hi:
        raise ValueError(f"width must be between {lo} and {hi}, got {width!r}")
    rng = np.random.default_rng(_integer("seed", seed))
    W = rng.normal(0.0, S.INIT_W_SD, int(width))
    bh = rng.normal(0.0, S.INIT_B_SD, int(width))
    V = rng.normal(0.0, S.INIT_V_SD, int(width))
    return {"W": [float(v) for v in W], "bh": [float(v) for v in bh], "V": [float(v) for v in V], "c": 0.0}


def _arrays(params: Params) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    W, bh, V = np.asarray(params["W"], float), np.asarray(params["bh"], float), np.asarray(params["V"], float)
    if not (W.shape == bh.shape == V.shape and W.ndim == 1 and W.size >= 1):
        raise ValueError("W, bh and V must be one-dimensional lists of the same length")
    c = _finite("c", params["c"])
    for name, a in (("W", W), ("bh", bh), ("V", V)):
        if not np.all(np.isfinite(a)):
            raise ValueError(f"{name} contains a non-finite value")
    return W, bh, V, c


def forward(params: Params, xs) -> dict[str, Any]:
    """Forward cache for a batch: z (N,H), h (N,H), yhat (N,)."""
    W, bh, V, c = _arrays(params)
    x = np.asarray(xs, float).reshape(-1)
    if not np.all(np.isfinite(x)):
        raise ValueError("inputs must be finite")
    z = x[:, None] * W[None, :] + bh[None, :]
    h = np.tanh(z)
    yhat = h @ V + c
    return {"x": x, "z": z, "h": h, "yhat": yhat}


def predict(params: Params, xs) -> list[float]:
    return [float(v) for v in forward(params, xs)["yhat"]]


def data_loss(params: Params, xs, ts) -> float:
    """Mean half-squared error (1/(2N)) sum (yhat - t)^2."""
    t = np.asarray(ts, float).reshape(-1)
    yhat = forward(params, xs)["yhat"]
    if yhat.shape != t.shape or t.size == 0:
        raise ValueError("inputs and targets must have the same non-zero length")
    return float(np.sum((yhat - t) ** 2) / (2.0 * t.size))


def penalty(params: Params, l2: float) -> float:
    W, _bh, V, _c = _arrays(params)
    return float(0.5 * l2 * (np.sum(W * W) + np.sum(V * V)))


def total_loss(params: Params, xs, ts, l2: float = 0.0) -> float:
    return data_loss(params, xs, ts) + penalty(params, l2)


def gradients(params: Params, xs, ts, l2: float = 0.0) -> dict[str, Any]:
    """Explicit backpropagation for the mean half-squared loss (plus the optional penalty). Returns lists for W, bh, V and the scalar c."""
    W, bh, V, c = _arrays(params)
    t = np.asarray(ts, float).reshape(-1)
    f = forward(params, xs)
    n = t.size
    if f["yhat"].shape != t.shape or n == 0:
        raise ValueError("inputs and targets must have the same non-zero length")
    d_y = (f["yhat"] - t) / n                                   # dL/dyhat_n
    d_V = f["h"].T @ d_y                                        # sum_n dL/dyhat_n h_nj
    delta = d_y[:, None] * V[None, :] * (1.0 - f["h"] ** 2)     # delta_nj
    d_W = f["x"] @ delta                                        # sum_n delta_nj x_n
    d_b = delta.sum(axis=0)
    d_c = float(d_y.sum())
    if l2:
        d_W = d_W + l2 * W
        d_V = d_V + l2 * V
    return {"W": [float(v) for v in d_W], "bh": [float(v) for v in d_b], "V": [float(v) for v in d_V], "c": d_c}


def flatten(p: Params) -> list[float]:
    return [float(v) for v in p["W"]] + [float(v) for v in p["bh"]] + [float(v) for v in p["V"]] + [float(p["c"])]


def unflatten(vec: list[float], width: int) -> Params:
    return {"W": list(vec[0:width]), "bh": list(vec[width:2 * width]), "V": list(vec[2 * width:3 * width]), "c": float(vec[3 * width])}


def grad_norm(g: Params) -> float:
    return float(math.sqrt(sum(v * v for v in flatten(g))))


def clip_gradient(g: Params, max_norm: float) -> tuple[Params, float, bool]:
    """Global-norm clipping: returns (clipped gradient, raw norm, whether it was clipped)."""
    norm = grad_norm(g)
    if norm <= max_norm or norm == 0.0:
        return g, norm, False
    s = max_norm / norm
    return {"W": [v * s for v in g["W"]], "bh": [v * s for v in g["bh"]], "V": [v * s for v in g["V"]], "c": g["c"] * s}, norm, True


def apply_step(params: Params, g: Params, lr: float) -> Params:
    return {"W": [p - lr * d for p, d in zip(params["W"], g["W"])], "bh": [p - lr * d for p, d in zip(params["bh"], g["bh"])],
            "V": [p - lr * d for p, d in zip(params["V"], g["V"])], "c": params["c"] - lr * g["c"]}


# --- the bounded trainer ---------------------------------------------------------------------------------------------------------------------------------

def split_xy(data: dict, split: str) -> tuple[list[float], list[float]]:
    idx = data["train"] if split == "train" else data["val"]
    return [data["x"][i] for i in idx], [data["t"][i] for i in idx]


def train(data: dict, cfg: TrainConfig | dict) -> dict[str, Any]:
    """Full-batch gradient descent. Gradients use `data['train']` rows only (recorded as `gradient_rows`); the validation loss is evaluated each epoch and read only by the declared
    checkpoint rule (best validation epoch) and the optional patience rule. Epoch 0 is the initial model."""
    cfg = (TrainConfig(**cfg) if isinstance(cfg, dict) else cfg).validate()
    xtr, ttr = split_xy(data, "train")
    xva, tva = split_xy(data, "val")
    params = init_params(cfg.width, cfg.seed)
    hist, snaps, grads = [], [], []
    best_epoch, best_val, since_best, stop_reason, stop_epoch = 0, math.inf, 0, "max_epochs", cfg.epochs

    def log(epoch: int, g_norm: float | None, clipped: bool) -> None:
        hist.append({"epoch": epoch, "train_loss": data_loss(params, xtr, ttr), "val_loss": data_loss(params, xva, tva), "total_loss": total_loss(params, xtr, ttr, cfg.l2),
                     "grad_norm": g_norm, "clipped": clipped})
        snaps.append({"W": list(params["W"]), "bh": list(params["bh"]), "V": list(params["V"]), "c": params["c"]})

    log(0, None, False)
    for epoch in range(1, cfg.epochs + 1):
        g = gradients(params, xtr, ttr, cfg.l2)
        clipped = False
        raw = grad_norm(g)
        if cfg.clip is not None:
            g, raw, clipped = clip_gradient(g, cfg.clip)
        grads.append(g)
        params = apply_step(params, g, cfg.lr)
        if not all(math.isfinite(v) for v in flatten(params)):
            raise ValueError("training diverged to a non-finite value; choose a smaller learning rate")
        log(epoch, raw, clipped)
        v = hist[-1]["val_loss"]
        if v < best_val - S.MIN_IMPROVEMENT:
            best_val, best_epoch, since_best = v, epoch, 0
        else:
            since_best += 1
        if cfg.patience is not None and since_best >= cfg.patience:
            stop_reason, stop_epoch = "patience", epoch
            break
    if best_epoch == 0:                                         # no validation improvement at all: the checkpoint is the first update
        best_epoch = 1 if len(hist) > 1 else 0
    return {"config": cfg.to_dict(), "dataset_id": data["id"], "history": hist, "params_by_epoch": snaps, "best_epoch": best_epoch, "stop_epoch": stop_epoch, "stop_reason": stop_reason,
            "gradient_rows": [int(i) for i in data["train"]], "evaluation_rows": [int(i) for i in data["val"]], "final_epoch": hist[-1]["epoch"]}


def model_at(run: dict, epoch: int) -> Params:
    return run["params_by_epoch"][epoch]


def fit_table(run: dict, data: dict, epoch: int) -> list[dict]:
    """Per-row prediction/residual table of the checkpoint at `epoch` (residual convention e = yhat - t)."""
    p = model_at(run, epoch)
    pred = predict(p, data["x"])
    return [{"id": data["ids"][i], "x": data["x"][i], "t": data["t"][i], "yhat": pred[i], "e": pred[i] - data["t"][i], "split": data["split"][i]} for i in range(len(data["x"]))]


def generalisation_gap(run: dict, epoch: int) -> float:
    h = run["history"][epoch]
    return h["val_loss"] - h["train_loss"]


# --- the scalar teaching problems --------------------------------------------------------------------------------------------------------------------------

def linear_step(w: float, b: float, x: float, t: float, eta: float) -> dict[str, float]:
    """One exact gradient-descent step of the scalar model yhat = w x + b on one sample (the mandatory worked example); N = 1."""
    yhat = w * x + b
    e = yhat - t
    loss = 0.5 * e * e
    d_yhat = e
    d_w = d_yhat * x
    d_b = d_yhat * 1.0
    w2, b2 = w - eta * d_w, b - eta * d_b
    yhat2 = w2 * x + b2
    e2 = yhat2 - t
    return {"yhat": yhat, "e": e, "loss": loss, "d_yhat": d_yhat, "d_w": d_w, "d_b": d_b, "w2": w2, "b2": b2, "yhat2": yhat2, "e2": e2, "loss2": 0.5 * e2 * e2}


def sandbox_path(eta: float, steps: int = S.SANDBOX_STEPS, x: float = S.WORKED["x"], t: float = S.WORKED["t"], w: float = S.WORKED["w"], b: float = S.WORKED["b"]) -> list[dict]:
    """Repeat the single-sample step `steps` times with a fixed rate. The error contracts by the factor 1 - eta (x^2 + 1) every step (a closed form the missions check)."""
    if not 0 < _finite("eta", eta) <= 5.0:
        raise ValueError(f"eta must be in (0, 5], got {eta!r}")
    if not 1 <= _integer("steps", steps) <= 40:
        raise ValueError("steps must be between 1 and 40")
    out = [{"step": 0, "w": w, "b": b, **{k: v for k, v in linear_step(w, b, x, t, eta).items() if k in ("yhat", "e", "loss")}}]
    for k in range(1, int(steps) + 1):
        s = linear_step(w, b, x, t, eta)
        w, b = s["w2"], s["b2"]
        out.append({"step": k, "w": w, "b": b, "yhat": s["yhat2"], "e": s["e2"], "loss": s["loss2"]})
    return out


def contraction_factor(eta: float, x: float = S.WORKED["x"]) -> float:
    return 1.0 - eta * (x * x + 1.0)


def linear_loss(w: float, b: float, xs, ts) -> float:
    xs, ts = np.asarray(xs, float), np.asarray(ts, float)
    return float(np.sum((w * xs + b - ts) ** 2) / (2.0 * ts.size))


def linear_gradient(w: float, b: float, xs, ts) -> tuple[float, float]:
    xs, ts = np.asarray(xs, float), np.asarray(ts, float)
    e = w * xs + b - ts
    return float(np.sum(e * xs) / ts.size), float(np.sum(e) / ts.size)


def loss_curve_w(b: float, xs, ts, lo: float = -1.0, hi: float = 1.0, n: int = 81) -> dict[str, list[float]]:
    ws = np.linspace(lo, hi, n)
    return {"w": [float(w) for w in ws], "loss": [linear_loss(float(w), b, xs, ts) for w in ws]}


def loss_grid(xs, ts, w_range=S.LOSS_SURFACE["w"], b_range=S.LOSS_SURFACE["b"], n: int = S.LOSS_SURFACE["n"]) -> dict[str, Any]:
    ws, bs = np.linspace(*w_range, n), np.linspace(*b_range, n)
    z = [[linear_loss(float(w), float(b), xs, ts) for w in ws] for b in bs]
    return {"w": [float(v) for v in ws], "b": [float(v) for v in bs], "loss": z}


def descent_path(w: float, b: float, eta: float, steps: int, xs, ts) -> list[dict]:
    """Gradient descent on the training-set linear model; each row carries the gradient used at that point."""
    out = []
    for k in range(int(steps) + 1):
        gw, gb = linear_gradient(w, b, xs, ts)
        out.append({"step": k, "w": w, "b": b, "loss": linear_loss(w, b, xs, ts), "gw": gw, "gb": gb})
        w, b = w - eta * gw, b - eta * gb
    return out


def momentum_path(w: float, b: float, eta: float, mu: float, steps: int, xs, ts) -> list[dict]:
    """Heavy-ball update v <- mu v - eta g; theta <- theta + v (a conceptual preview: it adds a running direction state)."""
    vw = vb = 0.0
    out = []
    for k in range(int(steps) + 1):
        gw, gb = linear_gradient(w, b, xs, ts)
        out.append({"step": k, "w": w, "b": b, "loss": linear_loss(w, b, xs, ts), "vw": vw, "vb": vb})
        vw, vb = mu * vw - eta * gw, mu * vb - eta * gb
        w, b = w + vw, b + vb
    return out


# --- diagnostics ------------------------------------------------------------------------------------------------------------------------------------------

def central_difference(f, x: float, h: float = S.H_DEFAULT) -> float:
    if not 0 < _finite("h", h) <= 0.5:
        raise ValueError("h must be in (0, 0.5]")
    return (f(x + h) - f(x - h)) / (2.0 * h)


def forward_difference(f, x: float, h: float) -> float:
    return (f(x + h) - f(x)) / h


def gradient_check(params: Params, xs, ts, h: float = S.H_DEFAULT, l2: float = 0.0) -> list[dict]:
    """Per-parameter analytic gradient versus central differences of the total loss (a diagnostic; the analytic gradient is the model gradient)."""
    g = flatten(gradients(params, xs, ts, l2))
    theta = flatten(params)
    width = len(params["W"])
    names = [f"W{j}" for j in range(width)] + [f"bh{j}" for j in range(width)] + [f"V{j}" for j in range(width)] + ["c"]
    out = []
    for i, name in enumerate(names):
        def f(v, i=i):
            th = list(theta)
            th[i] = v
            return total_loss(unflatten(th, width), xs, ts, l2)
        fd = central_difference(f, theta[i], h)
        out.append({"param": name, "analytic": g[i], "central_difference": fd, "abs_error": abs(g[i] - fd)})
    return out


def backprop_trace(params: Params, x: float, t: float) -> dict[str, Any]:
    """Every intermediate of one sample through a one-hidden-unit network (the M3/M5 teaching fixture)."""
    W, bh, V, c = params["W"][0], params["bh"][0], params["V"][0], params["c"]
    z = W * x + bh
    h = math.tanh(z)
    yhat = V * h + c
    e = yhat - t
    d_yhat = e                                                  # N = 1
    d_V = d_yhat * h
    d_c = d_yhat
    d_h = d_yhat * V
    d_act = 1.0 - h * h
    delta = d_h * d_act
    return {"z": z, "h": h, "yhat": yhat, "e": e, "loss": 0.5 * e * e, "d_yhat": d_yhat, "d_V": d_V, "d_c": d_c, "d_h": d_h, "tanh_prime": d_act, "delta": delta,
            "d_W": delta * x, "d_bh": delta}


def bp_params(fx: dict = S.BP) -> Params:
    return {"W": [fx["W"]], "bh": [fx["bh"]], "V": [fx["V"]], "c": fx["c"]}


def gradient_magnitudes(params: Params, x: float, t: float) -> dict[str, float]:
    tr = backprop_trace(params, x, t)
    return {"output layer (V, c)": math.hypot(tr["d_V"], tr["d_c"]), "hidden layer (W, bh)": math.hypot(tr["d_W"], tr["d_bh"])}


def sat_params(fx: dict = S.SATURATED) -> Params:
    return {"W": [fx["W"]], "bh": [fx["bh"]], "V": [fx["V"]], "c": fx["c"]}


def corrupt_gradient(g: Params) -> Params:
    """The deliberately wrong diagnostic fixture: every gradient sign flipped (an update would then climb the loss)."""
    return {"W": [-v for v in g["W"]], "bh": [-v for v in g["bh"]], "V": [-v for v in g["V"]], "c": -g["c"]}


def validate_setting(name: str, value: Any) -> str | None:
    """A safe, learner-facing refusal for a setting the trainer would reject (no stack trace). Returns the message or None when accepted."""
    cfg = {"width": S.WIDTH_DEFAULT, "lr": S.LR_DEFAULT, "epochs": S.EPOCHS_DEFAULT, "seed": S.SEED_DEFAULT, "l2": 0.0, "clip": None, "patience": None}
    cfg[name] = value
    try:
        TrainConfig(**cfg).validate()
    except ValueError as e:
        return str(e)
    return None
