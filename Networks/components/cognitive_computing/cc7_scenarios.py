"""Single source of truth for every Arc 7 teaching constant: the LIF conventions (stated once), the mandatory worked example, the stimulus generators and the pulse-signature cases, the tuning
sweep, the trainer-free bounds and the fixtures the missions reuse. Time is measured in integer STEPS of a normalised teaching clock; voltage and current are normalised; nothing here is a
biological time constant, a hardware model or an energy model."""

from __future__ import annotations

import math
from typing import Any

UNIVERSAL_NOTE = ("Normalised teaching units: voltage, current and time (integer steps) are dimensionless. This is a deterministic leaky integrate-and-fire (LIF) teaching simulation - not a biological "
                  "neuron, not a neuromorphic hardware or energy model, and nothing here supports a medical or biological claim.")
FIDELITY = ("Deterministic educational LIF simulation with exactly one documented convention (below). A hard threshold is non-differentiable, so ordinary backpropagation derivatives do not pass through "
            "a spike; surrogate-gradient learning is a labelled optional topic and is NOT used anywhere in this arc.")

# --- the one documented convention (one place; the learner is shown it) ---------------------------------------------------------------------------------------------
CONVENTION = {
    "time": "steps t = 1, 2, ..., T (the state before the first step is v_0 = 0, refractory counter 0)",
    "update": "v_t = alpha * v_(t-1) + (1 - alpha) * I_t (exact-exponential leak: alpha = exp(-dt / tau) when a time constant is given)",
    "event": "spike s_t = 1 iff the pre-reset value v_t >= v_th (equality COUNTS as a spike; every comparison is exact: values are read as the decimals they are written as, so 0.1 x 4 = 0.4 is a tie, as on paper)",
    "reset": "after recording the event, v is reset to v_reset = 0 in the same step",
    "refractory": "after a spike the next R steps are refractory: the input is IGNORED, v is HELD at its reset value, no spike is possible, and the counter falls by 1 per step",
    "rate": "rate = N / T per step over an INCLUSIVE window [a, b] of duration T = b - a + 1 steps",
    "latency": "first-spike latency = t_first - t_onset (t_onset = the first step with non-zero input); undefined (None) when there is no spike",
    "isi": "ISI_k = t_(k+1) - t_k between consecutive spike steps",
}
REFRACTORY_POLICY = "hold_at_reset_no_integration"          # the single switch for the refractory convention (see cc7_model.lif_run)
ALPHA_DEFAULT, V_TH_DEFAULT, V_RESET = 0.9, 0.6, 0.0
ALPHA_RANGE, V_TH_RANGE = (0.05, 0.99), (0.05, 5.0)
REFRACTORY_RANGE = (0, 8)
STEPS_MAX = 120                                              # hard bound on a simulated stimulus (the designs use 40-100 steps)
TAU_RANGE, DT_RANGE = (1.0, 100.0), (0.25, 10.0)

# --- the mandatory worked example (design section 4): leak and threshold ----------------------------------------------------------------------------------------------
WORKED = {"alpha": 0.9, "v_th": 0.6, "I": 1.0, "steps": 9}   # v1 = 0.1, v2 = 0.19, v3 = 0.271, v8 ~ 0.5695, v9 ~ 0.6126 >= 0.6 -> spike at step 9, reset to 0
EQUALITY = {"alpha": 0.5, "v_th": 0.5, "I": 1.0}             # v1 = 0.5 exactly: the >= rule fires at step 1

# --- stimulus families: pulse_signature_v1 -----------------------------------------------------------------------------------------------------------------------------------
DATASET_ID = "pulse_signature_v1"
LENGTH = 80                                                  # steps per stimulus (the design allows 40-100)
ONSET = 5                                                    # stimulus onset (first non-zero input) for every family
PULSE_AMP, PULSE_LEN = 4.0, 2                                # a brief strong pulse: two steps of 4.0 drive v past the threshold at its second step
FAMILIES = ("brief", "near", "far", "sustained")
FAMILY_TEXT = {"brief": "one brief pulse", "near": "two pulses close together", "far": "two pulses far apart", "sustained": "a sustained current"}
SUSTAINED_I = 0.9


def pulse_current(onsets: tuple[int, ...], amp: float = PULSE_AMP, length: int = PULSE_LEN, steps: int = LENGTH) -> list[float]:
    cur = [0.0] * steps
    for o in onsets:
        for k in range(length):
            if 1 <= o + k <= steps:
                cur[o + k - 1] = amp
    return cur


def constant_current(value: float, steps: int = LENGTH, onset: int = 1) -> list[float]:
    return [0.0 if t < onset else float(value) for t in range(1, steps + 1)]


# calibration and held-out cases (fixed; the held-out cases may never be used to set a decoder parameter)
CASES = {
    "calibration": [("brief", {"onsets": (ONSET,)}), ("brief", {"onsets": (ONSET + 3,)}), ("near", {"onsets": (ONSET, ONSET + 6)}), ("near", {"onsets": (ONSET, ONSET + 7)}),
                    ("far", {"onsets": (ONSET, ONSET + 20)}), ("far", {"onsets": (ONSET, ONSET + 22)}), ("sustained", {"value": 0.9}), ("sustained", {"value": 1.0})],
    "heldout": [("brief", {"onsets": (ONSET + 1,)}), ("brief", {"onsets": (ONSET + 5,)}), ("near", {"onsets": (ONSET, ONSET + 8)}), ("near", {"onsets": (ONSET + 2, ONSET + 8)}),
                ("far", {"onsets": (ONSET, ONSET + 21)}), ("far", {"onsets": (ONSET + 1, ONSET + 24)}), ("sustained", {"value": 0.95}), ("sustained", {"value": 1.1})]}


def build_case(family: str, spec: dict[str, Any], steps: int = LENGTH) -> list[float]:
    if family == "sustained":
        return constant_current(spec["value"], steps, ONSET)
    return pulse_current(tuple(spec["onsets"]), steps=steps)


# --- tuning sweep (stimulus feature s mapped to a drive current by a fixed bump) -------------------------------------------------------------------------------------
TUNING = {"center": 0.4, "width": 0.18, "peak_current": 2.0, "steps": 100, "refractory": 3}
SWEEP = {"lo": 0.0, "hi": 0.8, "n_range": (3, 12), "n_default": 9}
TRIALS_MAX, NOISE_MAX, NOISE_SEED = 12, 0.4, 7
RATE_SWEEP_STEPS = 100

# --- training-free decoder defaults ----------------------------------------------------------------------------------------------------------------------------------
COUNT_SUSTAINED = 4                                          # a train with at least this many spikes is read as 'sustained'
ISI_RANGE = (1, 60)
STRESS = {"amp_scale": 0.6}
DEBRIEF_NOTE = "teaching units"
