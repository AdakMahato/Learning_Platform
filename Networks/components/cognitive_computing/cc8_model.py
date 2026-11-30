"""Pure engine for Cognitive Computing Arc 8 (no Streamlit, no Plotly): a bounded LMU-style state-space window memory.

Convention (cc8_scenarios.CONVENTION): samples at t_k = k*dt (k = 1..N), m_0 = 0, explicit Euler m_k = m_(k-1) + rho*(A m_(k-1) + B u_k) with rho = dt/theta, the documented A/B matrices, and a
shifted-Legendre read-out u_hat(t - tau) = sum_i P_i(tau/theta) m_i(t) for 0 <= tau <= theta. Bounds: d <= 6, N <= 1000, positive finite theta and dt, and a main-path step ratio rho <= 0.05
with the Euler stability indicator max_i |1 + rho*lambda_i(A)| strictly below 1. The instability diagnostic (`diagnostic_run`) is a separate, flagged, smaller-bounded mode: its output is never an
accepted configuration. Reconstruction is an approximate projection - nothing here claims exact recovery of arbitrary history."""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

import numpy as np

from components.cognitive_computing import cc8_scenarios as S


def _finite(name: str, v: Any) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number, got {v!r}") from None
    if not math.isfinite(x):
        raise ValueError(f"{name} must be finite, got {v!r}")
    return x


def _dim(d: Any) -> int:
    x = _finite("dimension", d)
    if abs(x - round(x)) > 1e-9 or not 1 <= round(x) <= S.D_MAX:
        raise ValueError(f"dimension d must be a whole number from 1 to {S.D_MAX}, got {d!r}")
    return int(round(x))


# --- matrices, basis, stability ---------------------------------------------------------------------------------------------------------------------------------
def a_matrix(d: int) -> list[list[int]]:
    d = _dim(d)
    return [[(2 * i + 1) * (-1 if i < j else (-1) ** (i - j + 1)) for j in range(d)] for i in range(d)]


def b_vector(d: int) -> list[int]:
    d = _dim(d)
    return [(2 * i + 1) * (-1) ** i for i in range(d)]


def legendre(i: int, r: float) -> float:
    """Shifted Legendre P_i(r) on r in [0, 1] (the convention in cc8_scenarios.CONVENTION)."""
    if not isinstance(i, int) or not 0 <= i < S.D_MAX:
        raise ValueError(f"basis order must be a whole number from 0 to {S.D_MAX - 1}, got {i!r}")
    r = _finite("r", r)
    return float((-1) ** i * sum(math.comb(i, j) * math.comb(i + j, j) * (-r) ** j for j in range(i + 1)))


def legendre_bank(d: int, r: float) -> list[float]:
    return [legendre(i, r) for i in range(_dim(d))]


def ratio(theta: float, dt: float) -> float:
    """rho = dt/theta: both in seconds, the ratio is dimensionless."""
    theta, dt = _finite("theta", theta), _finite("dt", dt)
    if not S.THETA_RANGE[0] <= theta <= S.THETA_RANGE[1]:
        raise ValueError(f"theta must be between {S.THETA_RANGE[0]} and {S.THETA_RANGE[1]} seconds, got {theta!r}")
    if not S.DT_RANGE[0] <= dt <= S.DT_RANGE[1]:
        raise ValueError(f"dt must be between {S.DT_RANGE[0]} and {S.DT_RANGE[1]} seconds, got {dt!r}")
    return dt / theta


@lru_cache(maxsize=64)
def stability_indicator(d: int, rho: float) -> float:
    """max_i |1 + rho*lambda_i(A)|: explicit Euler is stable for the linear recurrence only when this is below 1."""
    lam = np.linalg.eigvals(np.array(a_matrix(d), dtype=float))
    return float(np.max(np.abs(1.0 + _finite("rho", rho) * lam)))


def check_main(theta: float, dt: float, d: int, steps: int | None = None) -> dict[str, Any]:
    """Validate a main-path (acceptable) configuration; raises ValueError naming the failed rule. Returns the derived quantities."""
    d = _dim(d)
    rho = ratio(theta, dt)
    if rho > S.RHO_MAX + 1e-12:
        raise ValueError(f"dt/theta = {rho:.4g} is above the supported cap {S.RHO_MAX}; the main path accepts only ratios up to {S.RHO_MAX}")
    ind = stability_indicator(d, round(rho, 12))
    if not ind < 1.0:
        raise ValueError(f"the Euler stability indicator {ind:.4f} is not below 1 for d = {d}, dt/theta = {rho:.4g}")
    n = round(S.DURATION / dt) if steps is None else steps
    if not 1 <= n <= S.STEPS_MAX:
        raise ValueError(f"the run needs 1..{S.STEPS_MAX} steps, got {n}")
    return {"rho": rho, "indicator": ind, "steps": n, "window_samples": round(theta / dt) + 1}


def validate_setting(theta: Any, dt: Any, d: Any) -> str | None:
    """A safe learner-facing refusal for a main-path configuration the engine would reject (no stack trace); None when accepted."""
    try:
        check_main(theta, dt, d)
        if abs(_finite("theta", theta) - min(S.THETA_CHOICES, key=lambda x: abs(x - float(theta)))) > 1e-9 or abs(float(dt) - min(S.DT_CHOICES, key=lambda x: abs(x - float(dt)))) > 1e-9:
            raise ValueError(f"theta must be one of {S.THETA_CHOICES} and dt one of {S.DT_CHOICES} seconds (every supported dt divides the {S.GRID} s evaluation grid)")
    except (ValueError, TypeError) as e:
        return str(e)
    return None


# --- the state update ---------------------------------------------------------------------------------------------------------------------------------------------
def step(m: list[float], rho: float, u: float, d: int) -> list[float]:
    A, B = np.array(a_matrix(d), dtype=float), np.array(b_vector(d), dtype=float)
    mv = np.array(m, dtype=float)
    return [float(x) for x in mv + rho * (A @ mv + B * u)]


def lmu_states(u: list[float], theta: float, dt: float, d: int) -> list[list[float]]:
    """The state after every sample for a main-path configuration (m_0 = 0 is the implicit state before sample 1)."""
    cfg = check_main(theta, dt, d, steps=len(u))
    A, B = np.array(a_matrix(d), dtype=float), np.array(b_vector(d), dtype=float)
    m = np.zeros(d)
    out = []
    for x in u:
        x = _finite("input sample", x)
        m = m + cfg["rho"] * (A @ m + B * x)
        if not np.all(np.isfinite(m)):
            raise ValueError("the state became non-finite")
        out.append([float(v) for v in m])
    return out


def reconstruct(m: list[float], r: float) -> float:
    """u_hat(t - tau) = sum_i P_i(r) m_i for r = tau/theta in [0, 1]."""
    r = _finite("r", r)
    if not 0.0 <= r <= 1.0:
        raise ValueError(f"the look-back must satisfy 0 <= tau/theta <= 1 (got r = {r:g}); beyond the window nothing is reconstructed")
    return float(sum(legendre(i, r) * m[i] for i in range(len(m))))


def lag_ratios(theta: float) -> list[float]:
    return [l * S.GRID / theta for l in range(round(theta / S.GRID) + 1)]


# --- the signal records and the scoring protocol ----------------------------------------------------------------------------------------------------------------------
def n_samples(dt: float) -> int:
    n = round(S.DURATION / _finite("dt", dt))
    if not 1 <= n <= S.STEPS_MAX:
        raise ValueError(f"dt = {dt!r} gives {n} samples; the supported range is 1..{S.STEPS_MAX}")
    return n


def missing_flags(dt: float, gap: tuple[float, float] | None) -> list[bool]:
    n = n_samples(dt)
    return [bool(gap and gap[0] - 1e-9 <= (k + 1) * dt < gap[1] - 1e-9) for k in range(n)]


def record(sig_id: str, dt: float, noise: float = 0.0, gap: tuple[float, float] | None = None) -> dict[str, Any]:
    """The recorded observations: clean truth, optional seeded noise on the observed value, optional declared gap (missing entries are None, not 0)."""
    noise = _finite("noise", noise)
    if not 0.0 <= noise <= S.NOISE_MAX:
        raise ValueError(f"noise must be between 0 and {S.NOISE_MAX}, got {noise!r}")
    n = n_samples(dt)
    t = [(k + 1) * dt for k in range(n)]
    clean = [S.signal(sig_id, x) for x in t]
    rng = np.random.default_rng([S.NOISE_SEED, S.SIGNAL_IDS.index(sig_id)])
    noisy = [c + float(rng.normal(0.0, noise)) if noise else c for c in clean]
    miss = missing_flags(dt, gap)
    return {"t": t, "clean": clean, "observed": [None if m else v for v, m in zip(noisy, miss)], "missing": miss}


def injected(rec: dict, policy: str) -> list[float]:
    """The sample list fed to the memory under a missing-data policy (hold repeats the last observation, zero and mask inject nothing)."""
    if policy not in S.POLICIES:
        raise ValueError(f"policy must be one of {S.POLICIES}, got {policy!r}")
    out, last = [], 0.0
    for v in rec["observed"]:
        if v is None:
            out.append(last if policy == "hold" else 0.0)
        else:
            out.append(v)
            last = v
    return out


@lru_cache(maxsize=256)
def experiment(sig_id: str, theta: float, dt: float, d: int, noise: float = 0.0, gap: tuple | None = None, policy: str = "hold", target: str = "truth") -> dict[str, Any]:
    """Run the memory on a recorded signal and score reconstructions on the fixed physical grid (every supported dt divides it, so different dt are compared at the SAME times and lags).
    target 'truth' scores against the clean signal; 'record' scores against the recorded series (noisy and, for 'zero', zero-filled). Policy 'mask' never scores a missing sample."""
    if sig_id not in S.SIGNAL_IDS:
        raise ValueError(f"unknown signal {sig_id!r}")
    if target not in ("truth", "record"):
        raise ValueError("target must be 'truth' or 'record'")
    cfg = check_main(theta, dt, d)
    if abs((S.GRID / dt) - round(S.GRID / dt)) > 1e-9 or abs(theta / S.GRID - round(theta / S.GRID)) > 1e-9:
        raise ValueError(f"theta must be a multiple of {S.GRID} s and dt must divide {S.GRID} s so that every evaluation cell lies on both grids")
    rec = record(sig_id, dt, noise, gap)
    states = lmu_states(injected(rec, policy), theta, dt, d)
    per_step = round(S.GRID / dt)
    lags = list(range(round(theta / S.GRID) + 1))
    times, rows, truths, errs = [], [], [], []
    miss_cells = 0
    j = 0
    while theta + j * S.GRID <= S.DURATION + 1e-9:
        t = theta + j * S.GRID
        k = round(t / dt)
        m = states[k - 1]
        est_row, tr_row, er_row = [], [], []
        for l in lags:
            kk = k - l * per_step                                                               # sample index of the target (1-based; may be 0 only at the very start)
            est = reconstruct(m, l * S.GRID / theta)
            clean = S.signal(sig_id, t - l * S.GRID)
            was_missing = kk >= 1 and rec["missing"][kk - 1]
            if target == "record":
                tv = clean if kk < 1 else (0.0 if (rec["observed"][kk - 1] is None) else rec["observed"][kk - 1])
            else:
                tv = clean
            if policy == "mask" and was_missing:
                miss_cells += 1
                est_row.append(est)
                tr_row.append(tv)
                er_row.append(None)
                continue
            est_row.append(est)
            tr_row.append(tv)
            er_row.append(abs(est - tv))
        times.append(round(t, 9))
        rows.append(est_row)
        truths.append(tr_row)
        errs.append(er_row)
        j += 1
    flat = [e for r in errs for e in r if e is not None]
    by_lag = []
    for li in range(len(lags)):
        col = [r[li] for r in errs if r[li] is not None]
        by_lag.append(sum(col) / len(col) if col else None)
    return {"signal": sig_id, "theta": theta, "dt": dt, "d": d, "rho": cfg["rho"], "indicator": cfg["indicator"], "steps": len(states), "times": times, "lags": [round(l * S.GRID, 9) for l in lags], "estimates": rows,
            "truths": truths, "errors": errs, "mae": sum(flat) / len(flat), "rmse": math.sqrt(sum(e * e for e in flat) / len(flat)), "by_lag": by_lag, "cells": len(flat), "excluded": miss_cells,
            "missing_samples": sum(rec["missing"]), "states": states, "policy": policy, "target": target, "record": rec, "ops": ops(d, len(states)), "window_samples": cfg["window_samples"]}


def ops(d: int, steps: int) -> int:
    """The operations proxy for the state update: steps * (d*d + d) multiply-adds. Not a wall-clock claim."""
    return int(steps) * (_dim(d) ** 2 + _dim(d))


def leaky_baseline(sig_id: str, theta: float, dt: float) -> dict[str, Any]:
    """The simplest baseline: the d = 1 state (a leaky trace) read out as a constant over the window."""
    return experiment(sig_id, theta, dt, 1)


def buffer_baseline(sig_id: str, theta: float, dt: float) -> dict[str, Any]:
    """An exact ring buffer stores theta/dt + 1 samples (both ends of the window) and reproduces them exactly: zero error by construction, at a memory cost of window_samples values."""
    check_main(theta, dt, 1)
    return {"mae": 0.0, "rmse": 0.0, "values_stored": round(theta / dt) + 1, "exact": True}


# --- the separately bounded instability diagnostic (never an accepted artifact) ----------------------------------------------------------------------------------
def diagnostic_run(theta: float, dt: float, d: int, steps: int = 80, u: float = 1.0) -> dict[str, Any]:
    """Run a deliberately risky ratio for illustration. The ratio cap is relaxed to S.DIAG_RHO_MAX and the length capped at S.DIAG_STEPS_MAX; the run halts and is flagged once max |m| exceeds
    S.DIAG_BOUND. Every result carries diagnostic=True and `committable=False`: the journal never stores it and no commit gate accepts it."""
    d = _dim(d)
    rho = ratio(theta, dt)
    if not 0.0 < rho <= S.DIAG_RHO_MAX:
        raise ValueError(f"the diagnostic accepts 0 < dt/theta <= {S.DIAG_RHO_MAX}, got {rho:.4g}")
    n = int(_finite("steps", steps))
    if not 1 <= n <= S.DIAG_STEPS_MAX:
        raise ValueError(f"the diagnostic runs 1..{S.DIAG_STEPS_MAX} steps, got {n}")
    u = _finite("input", u)
    A, B = np.array(a_matrix(d), dtype=float), np.array(b_vector(d), dtype=float)
    m = np.zeros(d)
    states, norms, first_exceed = [], [], None
    for k in range(1, n + 1):
        m = m + rho * (A @ m + B * u)
        states.append([float(v) for v in m])
        norms.append(float(np.max(np.abs(m))))
        if not np.all(np.isfinite(m)) or norms[-1] > S.DIAG_BOUND:
            first_exceed = k
            break
    ind = stability_indicator(d, round(rho, 12))
    return {"diagnostic": True, "committable": False, "rho": rho, "indicator": ind, "stable": ind < 1.0, "diverged": first_exceed is not None, "first_exceed": first_exceed, "halted_at": len(states),
            "states": states, "norms": norms, "bound": S.DIAG_BOUND, "main_path_ok": rho <= S.RHO_MAX and ind < 1.0}
