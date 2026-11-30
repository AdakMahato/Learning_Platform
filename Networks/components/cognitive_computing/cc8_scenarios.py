"""Single source of truth for every Arc 8 teaching constant: the LMU-style conventions (stated once), the mandatory worked example, the deterministic signal families and their tuning /
evaluation split, the stress variants (a declared missing interval, seeded noise), the bounds of the main path and of the separately bounded instability diagnostic, and the operation-count proxy.
Time is in seconds, state and signal values in the same arbitrary signal units; nothing here is a biological, clinical or hardware claim."""

from __future__ import annotations

import math

UNIVERSAL_NOTE = ("Educational bounded NumPy variant of an LMU-style memory: time in seconds, signal and state in arbitrary signal units, explicit Euler integration. It does not reproduce the full "
                  "Legendre Memory Unit training or any published performance, and it never recovers arbitrary history exactly.")
FIDELITY = ("A fixed low-order state-space memory (matrices from a documented formula, explicit Euler update, shifted-Legendre read-out). Reconstruction is an approximate projection of the recent "
            "window; an exact ring buffer is the only exact baseline. Instability diagnostics are separately bounded, flagged, and never committed.")

# --- the one documented convention (one place; the learner is shown it) ----------------------------------------------------------------------------------------
CONVENTION = {
    "time": "samples at t_k = k*dt for k = 1..N (N = duration/dt <= 1000); the state before the first sample is m_0 = 0",
    "update": "m_k = m_(k-1) + rho*(A m_(k-1) + B u_k) with rho = dt/theta (explicit Euler; the CURRENT sample u_k drives step k)",
    "matrices": "A_ij = (2i+1)*(-1) if i < j, else (2i+1)*(-1)^(i-j+1); B_i = (2i+1)*(-1)^i; i, j = 0..d-1 (zero-based)",
    "basis": "shifted Legendre P_i(r) = (-1)^i * sum_j C(i,j) C(i+j,j) (-r)^j on r = tau/theta in [0, 1]: P0 = 1, P1 = 2r - 1, P2 = 6r^2 - 6r + 1",
    "reconstruction": "u_hat(t - tau) = sum_i P_i(tau/theta) m_i(t) for lags 0 <= tau <= theta (a window of theta seconds INCLUDING both ends)",
    "matched": "different dt are compared at the same PHYSICAL times and lags (a 0.05 s grid), never at the same sample index",
    "missing": "a missing sample is not a zero observation: 'zero' injects 0 and scores against the zero-filled record, 'hold' repeats the last observation, 'mask' injects nothing and scores only observed samples",
    "error": "MAE = mean |u_hat - u|, RMSE = sqrt(mean (u_hat - u)^2), over evaluation times t = theta, theta + 0.05, ... <= duration and lags 0, 0.05, ... theta",
    "cost": "operations proxy = steps * (d*d + d) multiply-adds for the state update (not wall-clock time)",
}
D_MAX, STEPS_MAX = 6, 1000
RHO_MAX = 0.05                                               # the conservative main-path cap on dt/theta
GRID = 0.05                                                  # evaluation grid in physical time (every supported dt divides it)
DURATION = 5.0
THETA_CHOICES = (0.5, 0.75, 1.0, 1.5, 2.0, 3.0)
DT_CHOICES = (0.005, 0.01, 0.0125, 0.025, 0.05)
THETA_RANGE, DT_RANGE = (0.1, 5.0), (0.002, 2.5)

# --- the single policy block for the instability diagnostic (design: a separately bounded mode, never an accepted artifact) -------------------------------------
DIAG_RHO_MAX = 0.5                                           # diagnostic-only cap on dt/theta
DIAG_STEPS_MAX = 200
DIAG_BOUND = 1.0e3                                           # a run is halted and flagged as diverged once max |m| exceeds this

# --- the mandatory worked example (design section 4): d = 1, theta = 1, dt = 0.05, constant input 1 ------------------------------------------------------------
WORKED = {"d": 1, "theta": 1.0, "dt": 0.05, "u": 1.0, "rho": 0.05, "m": (0.05, 0.0975, 0.142625)}

# --- deterministic signal families: continuous_signature_v1 (t in seconds) ---------------------------------------------------------------------------------------
DATASET_ID, GAP_ID, NOISE_ID = "continuous_signature_v1", "gap_stress_v1", "noise_stress_v1"
SIGNAL_TEXT = {"trend_wave": "a slow trend with a gentle wave", "pulse": "a slow wave with one sharp 0.3 s pulse", "two_tone": "two smooth oscillations",
               "mixed": "a ramp, an oscillation, a pulse and a decay", "fast_wave": "a faster oscillation", "pulse_train": "a train of short pulses"}
TUNING_IDS = ("trend_wave", "pulse", "two_tone")             # configuration choices may use these
EVAL_IDS = ("mixed", "fast_wave", "pulse_train")             # held-out evaluation signals (never used to choose a configuration)
SIGNAL_IDS = TUNING_IDS + EVAL_IDS
PULSE_WINDOW = (2.0, 2.3)
GAP = (2.5, 3.0)                                             # gap_stress_v1: samples with GAP[0] <= t < GAP[1] are missing
NOISE_SEED, NOISE_MAX = 11, 0.3
POLICIES = ("hold", "zero", "mask")


def signal(sig_id: str, t: float) -> float:
    """The clean signal at physical time t (the truth every reconstruction is scored against)."""
    tau = 2.0 * math.pi
    if sig_id == "trend_wave":
        return 0.1 * t + 0.5 * math.sin(tau * 0.4 * t)
    if sig_id == "pulse":
        return 0.3 * math.sin(tau * 0.25 * t) + (1.0 if PULSE_WINDOW[0] <= t < PULSE_WINDOW[1] else 0.0)
    if sig_id == "two_tone":
        return math.sin(tau * 0.5 * t) + 0.5 * math.sin(tau * 1.0 * t)
    if sig_id == "mixed":
        if t < 2.0:
            return 0.4 * t
        if t < 4.0:
            return 0.8 + 0.3 * math.sin(tau * 1.5 * t)
        if t < 4.25:
            return 1.2
        return 0.4 * math.sin(tau * 0.7 * t)
    if sig_id == "fast_wave":
        return 0.6 * math.sin(tau * 1.5 * t)
    if sig_id == "pulse_train":
        return 1.0 if (t % 1.5) < 0.2 else 0.0
    raise ValueError(f"unknown signal {sig_id!r}; expected one of {SIGNAL_IDS}")


# --- fixed fixtures the missions reuse -------------------------------------------------------------------------------------------------------------------------
FIX = {"theta": 1.0, "dt": 0.05, "d2_m": (0.5, 0.2), "d2_u": 0.8, "seq": (1.0, 0.5, -0.5, 0.2, 0.8)}
OVERSIZED = {"d": 6, "theta": 1.0, "dt": 0.2}                # the diagnostic fixture: rho = 0.2 diverges for d = 6 (Euler stable only below about 0.094)
NOW = 3.0                                                    # the 'now' used by the window stages
