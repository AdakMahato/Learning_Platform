"""INDEPENDENT oracle for Cognitive Computing Arc 1. Imports nothing from any production cc1_* / aster_* module (only the standard
library): expected values are hand-derived literals from the design's arithmetic, plus a deliberately different, tiny reference
implementation (an explicit two-hidden-unit expression, not a generic layer loop) used for sweeps. Test/support code only."""

from __future__ import annotations

import math

# --- hand-derived literals (design section 4.6; arithmetic re-done by hand) ---------------------------------------------------------
# id: (x1, x2, z1, a1, z2, score, label)
HAND_TRACES = {
    "FFN-P1": ((0.8, 0.6), (0.6, 0.4), (0.6, 0.4), 0.52, 0.6271477663, 1),
    "FFN-P2": ((0.2, 0.1), (-0.5, 0.3), (0.0, 0.3), -0.25, 0.4378234991, 0),
    "FFN-P3": ((0.9, 0.8), (0.9, 0.3), (0.9, 0.3), 0.83, 0.6963549298, 1),
    "FFN-P4": ((0.9, 0.1), (0.2, 1.0), (0.2, 1.0), 0.34, 0.5841905229, 1),
    "FFN-P5": ((0.0, 0.0), (-0.8, 0.2), (0.0, 0.2), -0.3, 0.4255574832, 0),
    "FFN-P6": ((1.0, 1.0), (1.2, 0.2), (1.2, 0.2), 1.14, 0.7576796390, 1),
}

# unfamiliar inputs used by the gates (hand-derived)
HAND_EXTRA = {
    (0.6, 0.9): {"z1": (0.7, -0.1), "a1": (0.7, 0.0), "z2": 0.44, "label": 1 if 0.44 >= 0 else 0},
    (0.35, 0.9): {"z1": (0.45, -0.35), "a1": (0.45, 0.0), "z2": 0.14, "label": 1},
    (0.15, 0.7): {"z1": (0.05, -0.35), "a1": (0.05, 0.0), "z2": -0.34, "label": 0},
}

ACTIVATION_REFERENCE = {   # z: (identity, relu, sigmoid, tanh)
    -1.0: (-1.0, 0.0, 0.2689414214, -0.7615941560),
    0.0: (0.0, 0.0, 0.5, 0.0),
    1.0: (1.0, 1.0, 0.7310585786, 0.7615941560),
}
SIGMOID_HALF = 0.6224593312                      # sigmoid(0.5)

XOR_HAND_ROWS = {   # input: (h1, h2, z_out, score, class)
    (0, 0): (0, 0, -0.5, 0.3775406688, 0),
    (0, 1): (1, 0, 0.5, 0.6224593312, 1),
    (1, 0): (1, 0, 0.5, 0.6224593312, 1),
    (1, 1): (2, 1, -0.5, 0.3775406688, 0),
}


# --- a different, explicit reference implementation ------------------------------------------------------------------------------------

def _sig(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def ref_activation(name: str, z: float) -> float:
    if name == "identity":
        return z
    if name == "relu":
        return max(0.0, z)
    if name == "sigmoid":
        return _sig(z)
    if name == "tanh":
        return (math.exp(z) - math.exp(-z)) / (math.exp(z) + math.exp(-z))
    raise KeyError(name)


def ref_forward(W1, b1, W2, b2, x1, x2, hidden="relu", output="sigmoid"):
    """Explicit 2-2-1 expression written out term by term (no loops over layers)."""
    z11 = W1[0][0] * x1 + W1[0][1] * x2 + b1[0]
    z12 = W1[1][0] * x1 + W1[1][1] * x2 + b1[1]
    a11, a12 = ref_activation(hidden, z11), ref_activation(hidden, z12)
    z2 = W2[0][0] * a11 + W2[0][1] * a12 + b2[0]
    s = ref_activation(output, z2)
    return {"z1": (z11, z12), "a1": (a11, a12), "z2": z2, "score": s, "label": 1 if s >= 0.5 else 0}


CANON = dict(W1=[[1, 1], [1, -1]], b1=[-0.8, 0.2], W2=[[1.2, 0.5]], b2=[-0.4])


def ref_canonical(x1: float, x2: float) -> dict:
    return ref_forward(CANON["W1"], CANON["b1"], CANON["W2"], CANON["b2"], x1, x2)


def ref_neuron(x1, x2, w1, w2, b, act="relu"):
    z = w1 * x1 + w2 * x2 + b
    return {"c": (w1 * x1, w2 * x2), "z": z, "a": ref_activation(act, z)}


def ref_boundary_intercept(w1: float, w2: float, b: float):
    """Intercept of x2 on the zero locus w1 x1 + w2 x2 + b = 0, or None when w2 == 0."""
    return None if w2 == 0 else -b / w2


def ref_xor_net(x1: int, x2: int) -> dict:
    h1, h2 = max(0, x1 + x2), max(0, x1 + x2 - 1)
    z = h1 - 2 * h2 - 0.5
    return {"h": (h1, h2), "z": z, "score": _sig(z), "label": 1 if _sig(z) >= 0.5 else 0}


def ref_linear_xor_best() -> int:
    """Independent exhaustive search over a bounded grid of single linear threshold units: best rows correct (always <= 3)."""
    pts = [((0, 0), 0), ((0, 1), 1), ((1, 0), 1), ((1, 1), 0)]
    vals = [i * 0.25 for i in range(-12, 13)]
    best = 0
    for w1 in vals:
        for w2 in vals:
            for b in vals:
                ok = sum(1 for (a, c), t in pts if (1 if w1 * a + w2 * c + b >= 0 else 0) == t)
                best = max(best, ok)
    return best


def ref_xor_contradiction(w1: float, w2: float, b: float) -> bool:
    """True iff the first three XOR conditions hold while the fourth (w1+w2+b<0) fails - the algebraic contradiction. For any
    parameters, conditions 1-3 imply w1+w2+b >= -b > 0, so this is True exactly when 1-3 hold (and the 4th then cannot)."""
    first_three = b < 0 and w1 + b >= 0 and w2 + b >= 0
    return first_three and not (w1 + w2 + b < 0)


# --- hand-derived gate answer sheets (what a correct learner enters); keyed by gate id. Used to drive the learner-flow tests. ---------------
# These literals are written from the lesson arithmetic, NOT read from production gate definitions.
GATE_SHEETS: dict[str, dict] = {
    "m1_hand": {"c1": 1.2, "c2": -0.3, "sum": 0.9, "z": 0.5, "a": 0.5},
    "m1_check": {"c2": -0.8, "z": 0.2, "a": 0.2, "bias_role": "after_sum"},
    "m2_calc": {"z_m04": 0.5, "a_m04": 0.5, "z_m10": -0.1, "a_m10": 0.0, "z_p00": 0.9, "a_p00": 0.9},
    "m2_shift": {"move": "up_same_slope", "region": "grows"},
    "m2_diag": {"z_before": 0.5, "z_after": -0.1, "changed": ["z", "intercept"]},
    "m3_compare": {"identity": "negative", "relu": "zero", "sigmoid": "positive", "tanh": "negative"},
    "m3_roles": {"nonneg_hidden": "relu", "bounded_score": "sigmoid", "centred_signed": "tanh", "regression_output": "identity", "depends_on": "role"},
    "m3_score": {"supported": ["bounded_number", "needs_threshold"]},
    "m3_reason": {"sig1": 0.7311, "tanh_m1": -0.7616, "relu_m25": 0.0, "sigmoid_limit": "approaches_not_reaches"},
    "m4_scale": {"s3": 0.5, "s15": 0.25},
    "m4_order": {"input": "1", "affine1": "2", "relu": "3", "affine2": "4", "sigmoid": "5"},
    "m4_shapes": {"n_in": 2, "n_hidden": 2, "n_out": 1, "w1_rows": 2, "w1_cols": 2, "b1_rows": 2, "w2_rows": 1, "w2_cols": 2,
                  "direction": "input_to_output", "first_bad": "affine1"},
    "m5_h1": {"c1": 0.8, "c2": 0.6, "z": 0.6},
    "m5_h2": {"c1": 0.8, "c2": -0.6, "z": 0.4},
    "m5_relu": {"a1": 0.6, "a2": 0.4, "relu_neg": 0.0},
    "m5_logit": {"p1": 0.72, "p2": 0.2, "z2": 0.52},
    "m5_sigmoid": {"exp": 0.5945, "den": 1.5945, "s": 0.6271},
    "m5_read": {"label": "class1_pattern_score", "unsupported": ["prob_63", "learned", "hazard"]},
    "m5_p2": {"z1_1": -0.5, "z1_2": 0.3, "a1_1": 0.0, "a1_2": 0.3, "z2": -0.25, "s": 0.4378},
    "m5_indep": {"z1_1": 0.7, "z1_2": -0.1, "a1_2": 0.0, "z2": 0.44, "s": 0.6082, "label": "1"},
    "m6_surprise": {"z_new": -0.38, "delta": 0.0, "reason": "relu_zero"},
    # experiment W1[1,1] -> 1.6 at P1 and P4: hidden unit 1 is active at both (z1_1 = 1.08 and 1.28 vs 0.6 and 0.2), so both scores change
    "m6_record": {"observation": "changed_all", "first_layer": "hidden"},
    "m7_counter": {"wrong_point": "11", "positives_lost": ["01", "10"]},
    "m7_proof": {"c1": "b_neg", "c2": "w1_ge", "c3": "w2_ge", "c4": "sum_lt", "implied": "neg_b", "neg_b_sign": "positive", "verdict": "contradiction"},
    "m7_exec": {"z11": -0.5, "z01": 0.5, "s01": 0.6225, "s11": 0.3775, "label11": "0"},
    "m7_transfer": {"why": "no_single_line", "h1": 1.0, "z": 0.5, "label": "1"},
    "m8_arch": {"n_in": 2, "n_hidden": 2, "n_out": 1, "hidden_act": "relu", "output_act": "sigmoid", "source": "explicit_demo_parameters"},
    "m8_predict": {"sign_z12": "negative"},
    "m8_numeric": {"z1_1": 0.05, "z1_2": -0.35, "a1_1": 0.05, "a1_2": 0.0, "z2": -0.34, "s": 0.4158},
    "m8_perturb": {"z1_1": 0.55, "z2": 0.26, "first_layer": "hidden", "unit2_changes": "no"},
    "m8_claims": {"hand_set": "supported", "trained_aster": "unsupported", "prob_63": "unsupported", "label_demo": "supported",
                  "proves_unsafe": "unsupported", "xor_trained": "unsupported", "why_not_prob": "needs_calibration"},
    "m8_limits": {"limits": ["hand_set", "synthetic_features"], "next": "heldout_eval"},
    "m8_save": {"ack": ["card_saved"]},
    "m8_dossier": {"confirm": ["hand_set", "not_probability", "xor_representation"]},
}
