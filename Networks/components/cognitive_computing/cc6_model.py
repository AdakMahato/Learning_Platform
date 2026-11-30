"""Pure engine for Cognitive Computing Arc 6 (no Streamlit, no Plotly): a bounded, deterministic educational sequence-memory toolkit.

Conventions (one place, shown to the learner): time steps are t = 0 ... T. x_0 is the cue, x_1 ... x_T are distractors, the initial state is h_{-1} = 0, the state after consuming x_t is h_t and the
readout is taken at the LAST step T (= the delay). Column-vector form: a_t = Wx x_t + Wh h_{t-1} + bh, h_t = tanh(a_t), y = Wy . h_T + by, loss L = 1/2 (y - target)^2 averaged over sequences.
Backpropagation through time for this final-step-only loss: delta^y = y - target; delta^h_T = (Wy delta^y) * (1 - h_T^2); for t < T: delta^h_t = (Wh^T delta^h_{t+1}) * (1 - h_t^2); then
dWh += delta^h_t h_{t-1}^T, dWx += delta^h_t x_t, dbh += delta^h_t, dWy = delta^y h_T^T, dby = delta^y.

LSTM and GRU appear as CONTROLLED FORWARD DIAGNOSTICS: scalar units whose gate pre-activations are the biases of a hand-set schedule (W = U = 0 for the gates). Nothing in this module trains a
gated model. Rules enforced here: bounded sizes and loops (hidden <= 3, delay <= 11, epochs <= 300), finite-value checks, a local generator for every random choice, gradients from
training sequences only. The finite-difference audit is a diagnostic; the BPTT gradient is the model gradient."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from components.cognitive_computing import cc6_scenarios as S

Params = dict[str, Any]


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
    hidden: int = S.HIDDEN_DEFAULT
    lr: float = S.LR_DEFAULT
    epochs: int = S.EPOCHS_DEFAULT
    seed: int = S.SEED_DEFAULT
    clip: float | None = None
    window: int | None = None                  # truncated BPTT: keep only the last `window` time steps of the backward pass (None = full)

    def validate(self) -> "TrainConfig":
        lo, hi = S.HIDDEN_RANGE
        if not lo <= _integer("hidden", self.hidden) <= hi:
            raise ValueError(f"hidden must be between {lo} and {hi}, got {self.hidden!r}")
        lo, hi = S.LR_RANGE
        if not lo - 1e-12 <= _finite("learning rate", self.lr) <= hi + 1e-12:
            raise ValueError(f"learning rate must be between {lo} and {hi}, got {self.lr!r}")
        if not 1 <= _integer("epochs", self.epochs) <= S.EPOCH_MAX:
            raise ValueError(f"epochs must be between 1 and {S.EPOCH_MAX}, got {self.epochs!r}")
        if not 0 <= _integer("seed", self.seed) <= 10_000:
            raise ValueError(f"seed must be between 0 and 10000, got {self.seed!r}")
        if self.clip is not None and not 0 < _finite("clip", self.clip) <= S.CLIP_MAX_NORM:
            raise ValueError(f"clip must be in (0, {S.CLIP_MAX_NORM}], got {self.clip!r}")
        if self.window is not None and not 1 <= _integer("window", self.window) <= S.DELAY_RANGE[1] + 1:
            raise ValueError(f"window must be between 1 and {S.DELAY_RANGE[1] + 1}, got {self.window!r}")
        return self

    def to_dict(self) -> dict[str, Any]:
        return {"hidden": int(self.hidden), "lr": float(self.lr), "epochs": int(self.epochs), "seed": int(self.seed), "clip": None if self.clip is None else float(self.clip),
                "window": None if self.window is None else int(self.window)}


# --- the Elman cell --------------------------------------------------------------------------------------------------------------------------------------------
def init_params(hidden: int, seed: int) -> Params:
    lo, hi = S.HIDDEN_RANGE
    if not lo <= _integer("hidden", hidden) <= hi:
        raise ValueError(f"hidden must be between {lo} and {hi}, got {hidden!r}")
    rng = np.random.default_rng(_integer("seed", seed))
    H = int(hidden)
    return {"Wx": [float(v) for v in rng.normal(0, S.INIT_WX_SD, H)], "Wh": [[float(v) for v in row] for row in rng.normal(0, S.INIT_WH_SD, (H, H))], "bh": [0.0] * H,
            "Wy": [float(v) for v in rng.normal(0, S.INIT_WY_SD, H)], "by": 0.0}


def _arrays(p: Params):
    Wx, Wh, bh, Wy = (np.asarray(p[k], float) for k in ("Wx", "Wh", "bh", "Wy"))
    by = _finite("by", p["by"])
    H = Wx.size
    if not (Wx.shape == (H,) and Wh.shape == (H, H) and bh.shape == (H,) and Wy.shape == (H,) and H >= 1):
        raise ValueError("Wx, Wh, bh and Wy must have shapes (H,), (H, H), (H,) and (H,)")
    for name, a in (("Wx", Wx), ("Wh", Wh), ("bh", bh), ("Wy", Wy)):
        if not np.all(np.isfinite(a)):
            raise ValueError(f"{name} contains a non-finite value")
    return Wx, Wh, bh, Wy, by


def forward(p: Params, xs, h0=None) -> dict[str, Any]:
    """Forward trace: a[t], h[t] (t = 0..T), the readout y and the carried initial state h_{-1} (zero unless a caller deliberately carries one)."""
    Wx, Wh, bh, Wy, by = _arrays(p)
    x = np.asarray(xs, float).reshape(-1)
    if x.size < 1 or x.size > S.DELAY_RANGE[1] + 1 or not np.all(np.isfinite(x)):
        raise ValueError(f"a sequence needs 1..{S.DELAY_RANGE[1] + 1} finite inputs")
    h_prev = np.zeros(Wx.size) if h0 is None else np.asarray(h0, float)
    a_list, h_list = [], []
    for xt in x:
        a = Wx * xt + Wh @ h_prev + bh
        h_prev = np.tanh(a)
        a_list.append(a)
        h_list.append(h_prev)
    y = float(Wy @ h_list[-1] + by)
    return {"x": x, "a": a_list, "h": h_list, "y": y, "h_init": np.zeros(Wx.size) if h0 is None else np.asarray(h0, float)}


def predict(p: Params, xs, h0=None) -> float:
    return forward(p, xs, h0)["y"]


def loss(p: Params, xs, target: float, h0=None) -> float:
    return 0.5 * (predict(p, xs, h0) - float(target)) ** 2


def bptt(p: Params, xs, target: float, window: int | None = None, h0=None) -> dict[str, Any]:
    """Explicit BPTT for the final-step loss. `window` keeps only the last `window` time steps of the backward pass (truncated BPTT; omitted contributions are returned as zeros).
    Returns the gradients and, per time step t, delta^h_t and its norm (the 'gradient horizon')."""
    Wx, Wh, bh, Wy, by = _arrays(p)
    f = forward(p, xs, h0)
    T = len(f["h"]) - 1
    H = Wx.size
    dy = f["y"] - float(target)
    w = T + 1 if window is None else int(window)
    if not 1 <= w <= T + 1:
        raise ValueError(f"window must be between 1 and {T + 1} for this sequence")
    delta = [np.zeros(H) for _ in range(T + 1)]
    delta[T] = (Wy * dy) * (1.0 - f["h"][T] ** 2)
    for t in range(T - 1, T - w, -1):
        delta[t] = (Wh.T @ delta[t + 1]) * (1.0 - f["h"][t] ** 2)
    dWh, dWx, dbh = np.zeros((H, H)), np.zeros(H), np.zeros(H)
    for t in range(T + 1):
        h_prev = f["h_init"] if t == 0 else f["h"][t - 1]
        dWh += np.outer(delta[t], h_prev)
        dWx += delta[t] * f["x"][t]
        dbh += delta[t]
    g = {"Wx": dWx, "Wh": dWh, "bh": dbh, "Wy": dy * f["h"][T], "by": float(dy)}
    return {"loss": 0.5 * dy * dy, "y": f["y"], "grads": {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in g.items()}, "delta": [d.tolist() for d in delta],
            "horizon": [float(np.linalg.norm(d)) for d in delta], "T": T, "window": w}


def flatten(p: Params) -> list[float]:
    return [float(v) for v in p["Wx"]] + [float(v) for row in p["Wh"] for v in row] + [float(v) for v in p["bh"]] + [float(v) for v in p["Wy"]] + [float(p["by"])]


def unflatten(vec: list[float], hidden: int) -> Params:
    H = hidden
    return {"Wx": list(vec[0:H]), "Wh": [list(vec[H + r * H:H + (r + 1) * H]) for r in range(H)], "bh": list(vec[H + H * H:2 * H + H * H]), "Wy": list(vec[2 * H + H * H:3 * H + H * H]), "by": float(vec[3 * H + H * H])}


def batch_grads(p: Params, seqs: list[dict], window: int | None = None) -> dict[str, Any]:
    """Mean of the per-sequence gradients over the given (training) sequences."""
    acc = None
    for s in seqs:
        g = bptt(p, s["x"], s["target"], window)["grads"]
        flat = np.asarray(flatten(unflatten_grads(g)), float)
        acc = flat if acc is None else acc + flat
    return unflatten_grads_from_flat(acc / len(seqs), len(p["Wx"]))


def unflatten_grads(g: dict) -> Params:
    return {"Wx": g["Wx"], "Wh": g["Wh"], "bh": g["bh"], "Wy": g["Wy"], "by": g["by"]}


def unflatten_grads_from_flat(vec, hidden: int) -> Params:
    return unflatten(list(vec), hidden)


def grad_norm(g: Params) -> float:
    return float(math.sqrt(sum(v * v for v in flatten(g))))


def clip_gradient(g: Params, max_norm: float) -> tuple[Params, float, bool]:
    """Global-norm clipping: returns (clipped gradient, raw norm, whether it was clipped)."""
    norm = grad_norm(g)
    if norm <= max_norm or norm == 0.0:
        return g, norm, False
    s = max_norm / norm
    return unflatten([v * s for v in flatten(g)], len(g["Wx"])), norm, True


def apply_step(p: Params, g: Params, lr: float) -> Params:
    return unflatten([a - lr * b for a, b in zip(flatten(p), flatten(g))], len(p["Wx"]))


def mean_loss(p: Params, seqs: list[dict]) -> float:
    return float(np.mean([loss(p, s["x"], s["target"]) for s in seqs]))


def recall(p: Params, seqs: list[dict]) -> float:
    """Fraction of sequences whose readout has the sign of the cue (the score is a regression value; the sign is only a reading convention)."""
    return float(np.mean([1.0 if predict(p, s["x"]) * s["target"] > 0 else 0.0 for s in seqs]))


def train(data: dict, cfg: TrainConfig | dict) -> dict[str, Any]:
    """Full-batch BPTT on the TRAINING sequences only (recorded as `gradient_sequences`); validation sequences are only evaluated. Epoch 0 is the initial model."""
    cfg = (TrainConfig(**cfg) if isinstance(cfg, dict) else cfg).validate()
    tr, va = data["train"], data["val"]
    if cfg.window is not None and cfg.window > data["delay"] + 1:
        raise ValueError(f"window {cfg.window} is longer than the sequence ({data['delay'] + 1} steps)")
    p = init_params(cfg.hidden, cfg.seed)
    hist, snaps = [], []

    def log(epoch: int, gn: float | None, clipped: bool) -> None:
        hist.append({"epoch": epoch, "train_loss": mean_loss(p, tr), "val_loss": mean_loss(p, va), "train_recall": recall(p, tr), "val_recall": recall(p, va), "grad_norm": gn, "clipped": clipped})
        snaps.append({"Wx": list(p["Wx"]), "Wh": [list(r) for r in p["Wh"]], "bh": list(p["bh"]), "Wy": list(p["Wy"]), "by": p["by"]})

    log(0, None, False)
    for epoch in range(1, cfg.epochs + 1):
        g = batch_grads(p, tr, cfg.window)
        raw, clipped = grad_norm(g), False
        if cfg.clip is not None:
            g, raw, clipped = clip_gradient(g, cfg.clip)
        p = apply_step(p, g, cfg.lr)
        if not all(math.isfinite(v) for v in flatten(p)):
            raise ValueError("training diverged to a non-finite value; choose a smaller learning rate or enable clipping")
        log(epoch, raw, clipped)
    return {"config": cfg.to_dict(), "dataset_id": data["id"], "delay": data["delay"], "history": hist, "params_by_epoch": snaps, "final_epoch": hist[-1]["epoch"],
            "gradient_sequences": [s["id"] for s in tr], "evaluation_sequences": [s["id"] for s in va]}


def final_params(run: dict) -> Params:
    return run["params_by_epoch"][-1]


# --- delay ladder, state leakage, perturbations --------------------------------------------------------------------------------------------------------
def ladder(delays: tuple[int, ...] = S.LADDER, cfg: dict | None = None) -> list[dict]:
    """For each delay, train the tiny Elman with the SAME settings and report its validation recall and loss (the 'recall by delay' view)."""
    cfg = dict(cfg or S.LADDER_CONFIG)
    out = []
    for d in delays:
        run = train(S.build_sequences(d), cfg)
        out.append({"delay": d, "val_recall": run["history"][-1]["val_recall"], "val_loss": run["history"][-1]["val_loss"], "train_recall": run["history"][-1]["train_recall"]})
    return out


def stream_recall(p: Params, seqs: list[dict], reset: bool) -> float:
    """Evaluate sequences one after another. With reset=True each starts from h_{-1} = 0; with reset=False the previous sequence's final state is CARRIED into the next one (a software bug)."""
    correct, carry = 0, None
    for s in seqs:
        f = forward(p, s["x"], None if reset else carry)
        correct += 1 if f["y"] * s["target"] > 0 else 0
        carry = f["h"][-1]
    return correct / len(seqs)


def with_distractor(seq: dict, position: int, value: float) -> dict:
    """The same sequence with one distractor set to `value` at `position` (1..T); the cue and the target are preserved."""
    T = len(seq["x"]) - 1
    if not 1 <= position <= T:
        raise ValueError(f"position must be between 1 and {T}")
    v = _finite("value", value)
    x = list(seq["x"])
    x[position] = v
    return {**seq, "x": x}


def hidden_trace(p: Params, xs, unit: int = 0) -> list[float]:
    return [float(h[unit]) for h in forward(p, xs)["h"]]


# --- gradient-path diagnostics ------------------------------------------------------------------------------------------------------------------------------
def path_factor(a: float, h: float) -> float:
    """Local factor of the scalar recurrent path: a (1 - h^2)."""
    return a * (1.0 - h * h)


def path_product(factor: float, steps: int) -> float:
    if not 0 <= _integer("steps", steps) <= 40:
        raise ValueError("steps must be between 0 and 40")
    return float(abs(factor) ** steps)


def path_series(factor: float, steps: int = 12, cap: float = 1e6) -> list[float]:
    """|factor|^k for k = 0..steps, clamped at `cap` so an exploding path stays plottable and finite."""
    if not 1 <= _integer("steps", steps) <= 40:
        raise ValueError("steps must be between 1 and 40")
    return [float(min(abs(factor) ** k, cap)) for k in range(int(steps) + 1)]


def horizon(p: Params, xs, target: float, window: int | None = None) -> list[float]:
    """Per-time-step gradient contribution ||delta^h_t|| (t = 0..T) for one sequence."""
    return bptt(p, xs, target, window)["horizon"]


def gradient_check(p: Params, xs, target: float, h: float = S.H_DEFAULT) -> list[dict]:
    """Per-parameter BPTT gradient versus central differences of the loss (a diagnostic; the BPTT gradient is the model gradient)."""
    if not 0 < _finite("h", h) <= 0.1:
        raise ValueError("h must be in (0, 0.1]")
    g = flatten(unflatten_grads(bptt(p, xs, target)["grads"]))
    theta = flatten(p)
    H = len(p["Wx"])
    names = [f"Wx{j}" for j in range(H)] + [f"Wh{r}{c}" for r in range(H) for c in range(H)] + [f"bh{j}" for j in range(H)] + [f"Wy{j}" for j in range(H)] + ["by"]
    out = []
    for i, name in enumerate(names):
        def f(v, i=i):
            th = list(theta)
            th[i] = v
            return loss(unflatten(th, H), xs, target)
        fd = (f(theta[i] + h) - f(theta[i] - h)) / (2 * h)
        out.append({"param": name, "analytic": g[i], "central_difference": fd, "abs_error": abs(g[i] - fd)})
    return out


def saturation_row(z: float) -> dict[str, float]:
    h = math.tanh(z)
    return {"z": z, "h": h, "tanh_prime": 1.0 - h * h}


# --- controlled LSTM / GRU diagnostics (scalar units, hand-set gate schedules) ---------------------------------------------------------------------------
def sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z)) if z >= 0 else math.exp(z) / (1.0 + math.exp(z))


def lstm_step(x: float, h_prev: float, c_prev: float, bf: float, bi: float, bo: float, wg: float = S.GATE_W_G, ug: float = S.GATE_U_G, bg: float = S.GATE_B_G) -> dict[str, float]:
    """One scalar LSTM step: f = sigmoid(bf), i = sigmoid(bi), g = tanh(wg x + ug h_prev + bg), o = sigmoid(bo); c = f c_prev + i g; h = o tanh(c). Gate order: forget, input, candidate, output."""
    f, i, o = sigmoid(bf), sigmoid(bi), sigmoid(bo)
    g = math.tanh(wg * x + ug * h_prev + bg)
    c = f * c_prev + i * g
    return {"f": f, "i": i, "g": g, "o": o, "c": c, "h": o * math.tanh(c), "keep": f * c_prev, "write": i * g}


def lstm_run(xs, profile: dict[str, tuple[float, ...]]) -> list[dict]:
    xs = list(xs)
    if not 1 <= len(xs) <= S.DELAY_RANGE[1] + 1 or not all(math.isfinite(v) for v in xs):
        raise ValueError("a sequence needs 1..12 finite inputs")
    for k in ("f", "i", "o"):
        if len(profile[k]) < len(xs):
            raise ValueError(f"the {k}-gate schedule is shorter than the sequence")
    h = c = 0.0
    out = []
    for t, x in enumerate(xs):
        st = lstm_step(x, h, c, profile["f"][t], profile["i"][t], profile["o"][t])
        h, c = st["h"], st["c"]
        out.append({"t": t, "x": x, **st})
    return out


def gru_step(x: float, h_prev: float, bz: float, br: float, wn: float = S.GRU_W_N, un: float = S.GRU_U_N, bn: float = S.GRU_B_N) -> dict[str, float]:
    """One scalar GRU step (this course's convention): z = sigmoid(bz), r = sigmoid(br), n = tanh(wn x + un (r h_prev) + bn), h = (1 - z) n + z h_prev."""
    z, r = sigmoid(bz), sigmoid(br)
    n = math.tanh(wn * x + un * (r * h_prev) + bn)
    return {"z": z, "r": r, "n": n, "h": (1.0 - z) * n + z * h_prev, "reset_h": r * h_prev, "keep": z * h_prev, "write": (1.0 - z) * n}


def gru_run(xs, profile: dict[str, tuple[float, ...]]) -> list[dict]:
    xs = list(xs)
    if not 1 <= len(xs) <= S.DELAY_RANGE[1] + 1 or not all(math.isfinite(v) for v in xs):
        raise ValueError("a sequence needs 1..12 finite inputs")
    for k in ("z", "r"):
        if len(profile[k]) < len(xs):
            raise ValueError(f"the {k}-gate schedule is shorter than the sequence")
    h = 0.0
    out = []
    for t, x in enumerate(xs):
        st = gru_step(x, h, profile["z"][t], profile["r"][t])
        h = st["h"]
        out.append({"t": t, "x": x, **st})
    return out


def gru_step_without_reset(x: float, h_prev: float, bz: float, wn: float = S.GRU_W_N, un: float = S.GRU_U_N, bn: float = S.GRU_B_N) -> dict[str, float]:
    """The deliberately wrong fixture: the reset gate is omitted (r treated as 1), so the candidate always sees the full old state."""
    z = sigmoid(bz)
    n = math.tanh(wn * x + un * h_prev + bn)
    return {"z": z, "n": n, "h": (1.0 - z) * n + z * h_prev}


def inventory(hidden: int) -> dict[str, dict[str, int]]:
    """Parameter counts and multiply-adds per step for one scalar input and `hidden` units (an operations proxy - not a wall-clock claim)."""
    if not 1 <= _integer("hidden", hidden) <= 16:
        raise ValueError("hidden must be between 1 and 16")
    h = int(hidden)
    per = h * 1 + h * h + h                                  # Wx (H x 1) + Wh (H x H) + b (H)
    return {"elman": {"gates": 0, "params": per, "mac_per_step": h * 1 + h * h}, "gru": {"gates": 3, "params": 3 * per, "mac_per_step": 3 * (h * 1 + h * h) + 2 * h},
            "lstm": {"gates": 4, "params": 4 * per, "mac_per_step": 4 * (h * 1 + h * h) + 3 * h}}


def clip_norm(vec, max_norm: float) -> tuple[list[float], float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= max_norm or norm == 0.0:
        return [float(v) for v in vec], norm
    return [float(v) * max_norm / norm for v in vec], norm


def validate_setting(name: str, value: Any) -> str | None:
    """A safe learner-facing refusal for a setting the trainer would reject (no stack trace). Returns the message or None when accepted."""
    cfg = {"hidden": S.HIDDEN_DEFAULT, "lr": S.LR_DEFAULT, "epochs": S.EPOCHS_DEFAULT, "seed": S.SEED_DEFAULT, "clip": None, "window": None}
    try:
        if name == "delay":
            S.build_sequences(value)
            return None
        cfg[name] = value
        TrainConfig(**cfg).validate()
    except ValueError as e:
        return str(e)
    return None
