"""Pure engine for Cognitive Computing Arc 7 (no Streamlit, no Plotly): a deterministic, bounded leaky integrate-and-fire (LIF) teaching simulation.

The ONE convention (cc7_scenarios.CONVENTION): time is integer steps t = 1..T with v_0 = 0 and refractory counter 0. For a step that integrates, v_pre = alpha * v_prev + (1 - alpha) * I_t
(exact-exponential leak; alpha = exp(-dt/tau) when a time constant is given - Euler and exact leak are never mixed). A spike is recorded iff v_pre >= v_th (equality fires); the reset to v_reset
happens in the same step AFTER the event is recorded; the next R steps are refractory: the input is ignored, v is held, no spike is possible and the counter falls by one per step.
A hard threshold is not differentiable: nothing here passes a derivative through a spike. Rules: bounded stimulus length (<= 120 steps), bounded parameters, finite inputs, a local generator
for every random choice. Rates are N / T per step over an INCLUSIVE window of duration T = b - a + 1."""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from fractions import Fraction
from typing import Any

import numpy as np

from components.cognitive_computing import cc7_scenarios as S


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
class LIFConfig:
    alpha: float = S.ALPHA_DEFAULT
    v_th: float = S.V_TH_DEFAULT
    refractory: int = 0
    reset: bool = True                           # False is a diagnostic only (the 'no reset' counterfactual); the course model always resets
    v_reset: float = S.V_RESET

    def validate(self) -> "LIFConfig":
        lo, hi = S.ALPHA_RANGE
        if not lo <= _finite("alpha", self.alpha) <= hi:
            raise ValueError(f"alpha must be between {lo} and {hi}, got {self.alpha!r}")
        lo, hi = S.V_TH_RANGE
        if not lo <= _finite("threshold", self.v_th) <= hi:
            raise ValueError(f"threshold must be between {lo} and {hi}, got {self.v_th!r}")
        lo, hi = S.REFRACTORY_RANGE
        if not lo <= _integer("refractory steps", self.refractory) <= hi:
            raise ValueError(f"refractory steps must be between {lo} and {hi}, got {self.refractory!r}")
        if not -1.0 <= _finite("reset voltage", self.v_reset) <= S.V_TH_RANGE[1]:
            raise ValueError("reset voltage is out of range")
        if not isinstance(self.reset, bool):
            raise ValueError("reset must be True or False")
        return self

    def to_dict(self) -> dict[str, Any]:
        return {"alpha": float(self.alpha), "v_th": float(self.v_th), "refractory": int(self.refractory), "reset": bool(self.reset), "v_reset": float(self.v_reset)}


def _q(x: float) -> Fraction:
    """A parameter read as the decimal it is written as (0.9 is 9/10, not the nearest binary float), so the state machine decides ties exactly as on paper."""
    return Fraction(repr(float(x)))


def alpha_from_tau(tau: float, dt: float) -> float:
    """alpha = exp(-dt / tau): the exact retention for a constant input over one sample interval (normalised teaching units)."""
    lo, hi = S.TAU_RANGE
    if not lo <= _finite("tau", tau) <= hi:
        raise ValueError(f"tau must be between {lo} and {hi}, got {tau!r}")
    lo, hi = S.DT_RANGE
    if not lo <= _finite("dt", dt) <= hi:
        raise ValueError(f"dt must be between {lo} and {hi}, got {dt!r}")
    return math.exp(-dt / tau)


def _current(current) -> list[float]:
    cur = [_finite("current", v) for v in current]
    if not 1 <= len(cur) <= S.STEPS_MAX:
        raise ValueError(f"a stimulus needs 1..{S.STEPS_MAX} steps, got {len(cur)}")
    if any(abs(v) > 10.0 for v in cur):
        raise ValueError("input current must stay within [-10, 10] (normalised units)")
    return cur


def lif_run(current, cfg: LIFConfig | dict | None = None) -> dict[str, Any]:
    """Simulate the LIF state machine. Every step is recorded: input, whether it integrated, the pre-reset value, the event, the post-reset value and the counter left."""
    cfg = (LIFConfig(**cfg) if isinstance(cfg, dict) else cfg or LIFConfig()).validate()
    cur = _current(current)
    a, th, vr, one = _q(cfg.alpha), _q(cfg.v_th), _q(cfg.v_reset), Fraction(1)
    v, counter = Fraction(0), 0
    steps, spikes = [], []
    for t, i in enumerate(cur, start=1):
        if counter > 0:
            counter -= 1
            steps.append({"t": t, "i": i, "integrated": False, "v_pre": None, "spike": 0, "v_post": float(v), "counter": counter})
            continue
        v_pre = a * v + (one - a) * _q(i)
        if v_pre >= th:
            spikes.append(t)
            v = vr if cfg.reset else v_pre
            counter = int(cfg.refractory)
            steps.append({"t": t, "i": i, "integrated": True, "v_pre": float(v_pre), "spike": 1, "v_post": float(v), "counter": counter})
        else:
            v = v_pre
            steps.append({"t": t, "i": i, "integrated": True, "v_pre": float(v_pre), "spike": 0, "v_post": float(v), "counter": 0})
    return {"config": cfg.to_dict(), "steps": steps, "spikes": spikes, "n": len(spikes), "length": len(cur)}


def membrane(run: dict) -> list[float]:
    """The recorded voltage after each step (post-reset)."""
    return [s["v_post"] for s in run["steps"]]


def first_crossing(current, alpha: float, v_th: float) -> int | None:
    """First step at which the no-reset membrane reaches the threshold (None if it never does): the 'event or no event' question."""
    LIFConfig(alpha=alpha, v_th=v_th).validate()
    a, th, v = _q(alpha), _q(v_th), Fraction(0)
    for t, i in enumerate(_current(current), start=1):
        v = a * v + (1 - a) * _q(i)
        if v >= th:
            return t
    return None


def steady_state(i: float) -> float:
    """The fixed point of v = alpha v + (1 - alpha) I (no reset): I itself."""
    return _finite("current", i)


def alpha_step_response(alpha: float, i: float, k: int) -> float:
    """Closed form of the no-reset response to a constant input from v_0 = 0: I (1 - alpha^k)."""
    return i * (1.0 - alpha ** k)


# --- counting, rates, latency, intervals ---------------------------------------------------------------------------------------------------------------------------------
def window_count(spikes: list[int], a: int, b: int, inclusive: bool = True) -> int:
    if a > b:
        raise ValueError("a window needs start <= end")
    return sum(1 for s in spikes if (a <= s <= b if inclusive else a < s < b))


def window_duration(a: int, b: int, inclusive: bool = True) -> int:
    if a > b:
        raise ValueError("a window needs start <= end")
    return b - a + 1 if inclusive else max(b - a - 1, 0)


def rate(spikes: list[int], a: int, b: int, inclusive: bool = True) -> dict[str, float]:
    n, T = window_count(spikes, a, b, inclusive), window_duration(a, b, inclusive)
    if T <= 0:
        raise ValueError("the window contains no steps")
    return {"n": n, "duration": T, "rate": n / T}


def latency(spikes: list[int], onset: int) -> int | None:
    """First-spike latency; None (not 0) when there is no spike at or after the onset."""
    after = [s for s in spikes if s >= onset]
    return None if not after else after[0] - onset


def isis(spikes: list[int]) -> list[int]:
    return [b - a for a, b in zip(spikes, spikes[1:])]


def onset_of(current) -> int | None:
    for t, v in enumerate(current, start=1):
        if v != 0.0:
            return t
    return None


# --- stimulus transformations --------------------------------------------------------------------------------------------------------------------------------------------
def noisy(current, sigma: float, seed: int, trial: int) -> list[float]:
    """Add Gaussian noise (a local generator seeded from the settings) to the input only; sigma and the trial index are bounded."""
    if not 0.0 <= _finite("noise", sigma) <= S.NOISE_MAX:
        raise ValueError(f"noise must be between 0 and {S.NOISE_MAX}")
    if not 0 <= _integer("trial", trial) < S.TRIALS_MAX:
        raise ValueError(f"trial must be between 0 and {S.TRIALS_MAX - 1}")
    cur = _current(current)
    rng = np.random.default_rng([_integer("seed", seed), int(trial)])
    return [float(v + rng.normal(0.0, sigma)) if sigma else float(v) for v in cur]


def jittered(current, shift: int) -> list[float]:
    """The same stimulus shifted by `shift` steps (zero-filled); a bounded timing-jitter perturbation."""
    cur = _current(current)
    k = _integer("shift", shift)
    if abs(k) > 10:
        raise ValueError("shift must be within +/-10 steps")
    return ([0.0] * k + cur)[:len(cur)] if k >= 0 else cur[-k:] + [0.0] * (-k)


def trial_counts(current, cfg: LIFConfig, sigma: float, trials: int, seed: int = S.NOISE_SEED) -> list[int]:
    if not 1 <= _integer("trials", trials) <= S.TRIALS_MAX:
        raise ValueError(f"trials must be between 1 and {S.TRIALS_MAX}")
    return [lif_run(noisy(current, sigma, seed, k), cfg)["n"] for k in range(int(trials))]


# --- tuning curves -------------------------------------------------------------------------------------------------------------------------------------------------------------
def tuning_drive(s: float, gain: float = 1.0, center: float = S.TUNING["center"]) -> float:
    """Stimulus feature s -> drive current: a fixed bump peak * gain * exp(-(s - center)^2 / (2 width^2)). gain scales it vertically, center shifts it horizontally."""
    if not 0.0 < _finite("gain", gain) <= 3.0:
        raise ValueError("gain must be in (0, 3]")
    return float(S.TUNING["peak_current"] * gain * math.exp(-((s - center) ** 2) / (2.0 * S.TUNING["width"] ** 2)))


def sweep_values(lo: float, hi: float, n: int) -> list[float]:
    lo, hi = _finite("sweep start", lo), _finite("sweep end", hi)
    nmin, nmax = S.SWEEP["n_range"]
    if not (S.SWEEP["lo"] <= lo < hi <= 1.0):
        raise ValueError("the sweep must satisfy 0 <= start < end <= 1")
    if not nmin <= _integer("values", n) <= nmax:
        raise ValueError(f"the sweep needs between {nmin} and {nmax} values")
    return [round(lo + (hi - lo) * k / (n - 1), 6) for k in range(int(n))]


def tuning_curve(stimuli: list[float], cfg: LIFConfig | None = None, gain: float = 1.0, center: float = S.TUNING["center"], steps: int = S.TUNING["steps"]) -> list[dict]:
    cfg = cfg or LIFConfig(refractory=S.TUNING["refractory"])
    out = []
    for s in stimuli:
        i = tuning_drive(s, gain, center)
        run = lif_run([i] * steps, cfg)
        out.append({"s": s, "drive": i, "n": run["n"], "rate": run["n"] / steps})
    return out


def rate_for_current(i: float, cfg: LIFConfig | None = None, steps: int = S.RATE_SWEEP_STEPS) -> float:
    run = lif_run([i] * steps, cfg or LIFConfig(refractory=S.TUNING["refractory"]))
    return run["n"] / steps


# --- decoding --------------------------------------------------------------------------------------------------------------------------------------------------------------------
def features(spikes: list[int], onset: int) -> dict[str, Any]:
    iv = isis(spikes)
    return {"count": len(spikes), "isi": iv[0] if iv else None, "latency": latency(spikes, onset)}


def decode_family(feat: dict, isi_thr: float, count_sustained: int = S.COUNT_SUSTAINED) -> str:
    """Count first, then the interval: >= count_sustained spikes -> 'sustained'; 1 -> 'brief'; 2-3 spikes -> 'near' if the first interval <= isi_thr else 'far'; 0 -> 'silent'."""
    if feat["count"] >= count_sustained:
        return "sustained"
    if feat["count"] == 0:
        return "silent"
    if feat["count"] == 1:
        return "brief"
    return "near" if feat["isi"] <= isi_thr else "far"


def decode_by_rate(feat: dict, count_thr: int) -> str:
    """A rate-only decoder cannot see timing: it can only say 'high' or 'low' from the count."""
    return "high" if feat["count"] >= count_thr else "low"


@lru_cache(maxsize=1024)
def _case_cached(family: str, spec_t: tuple, cfg: LIFConfig, scale: float) -> dict:
    spec = {k: v for k, v in spec_t}
    cur = [v * scale for v in S.build_case(family, spec)]
    run = lif_run(cur, cfg)
    return {"family": family, "spec": spec, "current": cur, "run": run, "features": features(run["spikes"], S.ONSET)}


def case_run(family: str, spec: dict, cfg: LIFConfig, scale: float = 1.0) -> dict:
    """Run one designed stimulus case. Deterministic and memoised (the returned structure is shared: treat it as read-only)."""
    spec_t = tuple(sorted((k, tuple(v) if isinstance(v, (list, tuple)) else v) for k, v in spec.items()))
    return _case_cached(family, spec_t, cfg.validate(), float(scale))


def calibration_interval(cfg: LIFConfig) -> tuple[int, int]:
    """(largest first interval among 'near' calibration cases, smallest among 'far'): a valid isi threshold t satisfies near_max <= t < far_min."""
    near, far = [], []
    for fam, spec in S.CASES["calibration"]:
        if fam in ("near", "far"):
            f = case_run(fam, spec, cfg)["features"]
            (near if fam == "near" else far).append(f["isi"])
    return max(near), min(far)


def evaluate(split: str, cfg: LIFConfig, isi_thr: float, scale: float = 1.0) -> dict[str, Any]:
    rows = []
    for fam, spec in S.CASES[split]:
        c = case_run(fam, spec, cfg, scale)
        rows.append({"family": fam, "spec": spec, "features": c["features"], "pred": decode_family(c["features"], isi_thr)})
    correct = sum(1 for r in rows if r["pred"] == r["family"])
    return {"rows": rows, "correct": correct, "n": len(rows), "accuracy": correct / len(rows), "confusion": confusion([r["family"] for r in rows], [r["pred"] for r in rows])}


def confusion(labels: list[str], preds: list[str]) -> dict[str, dict[str, int]]:
    out = {a: {b: 0 for b in (*S.FAMILIES, "silent")} for a in S.FAMILIES}
    for a, b in zip(labels, preds):
        out[a][b] += 1
    return out


def nearest_code(point: tuple[float, float], book: dict[str, tuple[float, float]]) -> tuple[str, dict[str, float]]:
    """Nearest reference signature (Euclidean distance); ties break by the lower label so the decision is deterministic."""
    d = {k: math.dist(point, v) for k, v in book.items()}
    best = min(sorted(d), key=lambda k: d[k])
    return best, d


# --- diagnostics: the deliberately faulty implementations the missions audit ---------------------------------------------------------------------------------------------------
def lif_run_forgetting_reset(current, cfg: LIFConfig) -> dict:
    """The audit fixture: identical except the reset is forgotten (the voltage keeps its pre-reset value after an event)."""
    return lif_run(current, LIFConfig(alpha=cfg.alpha, v_th=cfg.v_th, refractory=cfg.refractory, reset=False))


def lif_run_double_counter(current, cfg: LIFConfig) -> dict:
    """The audit fixture: the refractory counter is decremented twice per refractory step (so the pause ends too early)."""
    cfg = cfg.validate()
    cur = _current(current)
    a, th, vr = _q(cfg.alpha), _q(cfg.v_th), _q(cfg.v_reset)
    v, counter, steps, spikes = Fraction(0), 0, [], []
    for t, i in enumerate(cur, start=1):
        if counter > 0:
            counter = max(counter - 2, 0)
            steps.append({"t": t, "integrated": False, "spike": 0, "v_post": float(v), "counter": counter})
            continue
        v_pre = a * v + (1 - a) * _q(i)
        if v_pre >= th:
            spikes.append(t)
            v, counter = vr, int(cfg.refractory)
            steps.append({"t": t, "integrated": True, "spike": 1, "v_post": float(v), "counter": counter})
        else:
            v = v_pre
            steps.append({"t": t, "integrated": True, "spike": 0, "v_post": float(v), "counter": 0})
    return {"steps": steps, "spikes": spikes, "n": len(spikes)}


def validate_setting(name: str, value: Any) -> str | None:
    """A safe learner-facing refusal for a setting the simulator would reject (no stack trace). Returns the message or None when accepted."""
    try:
        if name == "tau":
            alpha_from_tau(value, 1.0)
        elif name == "dt":
            alpha_from_tau(10.0, value)
        elif name == "noise":
            noisy([0.0], value, 1, 0)
        elif name == "steps":
            _current([0.0] * int(_integer("steps", value)))
        else:
            LIFConfig(**{name: value}).validate()
    except (ValueError, TypeError, OverflowError) as e:
        return str(e)
    return None
