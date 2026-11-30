"""Independent oracle for Arc 3. Imports ONLY `math` (AST-tested): no production model, gate, scenario or UI code. It holds hand-derived literals
for the canonical results, small explicit re-implementations written differently from the engine (unrolled scalar arithmetic, an unrolled 2x2
vector update with no matrix helper), and the hand-written correct answer sheet for every gate."""

from __future__ import annotations

import math

# --- hand-derived literals (scalar model: wx 0.8, wh 0.5, bh -0.1, wy 1.2, by 0.05, h0 = 0) ----------------------------------------------------------------
CANON = [  # (x, h_prev, z, h, o, y) for [1, 0, 1]
    (1, 0.0, 0.700000, 0.604368, 0.775241, 0.684654),
    (0, 0.604368, 0.202184, 0.199473, 0.289368, 0.571841),
    (1, 0.199473, 0.799737, 0.663889, 0.846667, 0.699868),
]
CANON_FULL = {"h1": 0.6043677771, "o1": 0.7752413325, "y1": 0.6846536071, "z2": 0.2021838886, "h2": 0.1994732234, "o2": 0.2893678680, "y2": 0.5718413695}
CONTEXT = {"plus": {"z": 0.2, "h": 0.1973753202, "y": 0.5712248806}, "minus": {"z": -0.4, "h": -0.3799489623, "y": 0.3998863302}}
STEP2_TERMS = {"input": 0.0, "recurrent": 0.302184, "bias": -0.1}
VEC_H = [(0.716298, -0.462117), (0.459584, 0.108816)]            # srn_vec2_v1, [1, 0, -1, 0]: steps 1 and 2 by hand
PROBE_05 = [0.8, 0.3799489623, 0.187722]                         # tanh(0.5*0.8) then tanh(0.5*h1)
BOUNDARY_HANDOFF = 0.274066                                       # final h of A = [1, 1, 0]


# --- explicit scalar re-implementation --------------------------------------------------------------------------------------------------------------------
def ref_sigmoid(o: float) -> float:
    return 1.0 / (1.0 + math.exp(-o))


def ref_scalar(seq, h0=0.0):
    out, h = [], h0
    for x in seq:
        a = 0.8 * x
        b = 0.5 * h
        z = a + b - 0.1
        hn = math.tanh(z)
        o = 1.2 * hn + 0.05
        out.append({"x": x, "h_prev": h, "a": a, "b": b, "z": z, "h": hn, "o": o, "y": ref_sigmoid(o)})
        h = hn
    return out


def ref_vec2(seq, h0=(0.0, 0.0)):
    """Unrolled 2x2 update: z1 = 0.9x + 0.5h1 - 0.3h2 + 0, z2 = -0.6x + 0.4h1 + 0.6h2 + 0.1; o = 1.0h1 - 0.8h2."""
    out, (p, q) = [], h0
    for x in seq:
        z1 = 0.9 * x + 0.5 * p + (-0.3) * q + 0.0
        z2 = -0.6 * x + 0.4 * p + 0.6 * q + 0.1
        p, q = math.tanh(z1), math.tanh(z2)
        o = 1.0 * p + (-0.8) * q + 0.0
        out.append({"h": (p, q), "o": o, "y": ref_sigmoid(o)})
    return out


def ref_probe(w, h0, n):
    h, out = h0, [h0]
    for _ in range(n):
        h = math.tanh(w * h)
        out.append(h)
    return out


def ref_first_diff(a, b):
    for i, (p, q) in enumerate(zip(a, b), start=1):
        if abs(p["h"] - q["h"]) > 1e-12:
            return i
    return None


# --- the hand-written answer sheet for every gate -----------------------------------------------------------------------------------------------------------
_P9 = ref_probe(0.9, 0.8, 8)
_P5 = ref_probe(0.5, 0.8, 8)
_D = {w: [abs(a - b) for a, b in zip(ref_probe(w, 0.8, 8), ref_probe(w, 0.9, 8))] for w in (0.5, 0.9, 1.2)}
_FT = ref_scalar((1, 0, -1)), ref_scalar((-1, 0, 1))                  # default pair flat_between
_TA, _TB = ref_scalar((1, 1, -1)), ref_scalar((1, -1, 1))
_BA = ref_scalar((1, 1, 0))
_BR = ref_scalar((0, 0, 0), 0.0)
_BC = ref_scalar((0, 0, 0), _BA[-1]["h"])
_PQ = ref_scalar((-1, 1, 0)), ref_scalar((1, -1, 0))
_CAP_RESET = ref_scalar((1, -1, 0), 0.0)
_CAP_CARRY = ref_scalar((1, -1, 0), _PQ[0][-1]["h"])
_VR, _VF = ref_vec2((1, 1, 0)), ref_vec2((-1, -1, 0))
_VD = [abs(a - b) for a, b in zip(_VR[2]["h"], _VF[2]["h"])]
_V1 = ref_vec2((1, 0, -1, 0))
_C = ref_scalar((1, 0, 1))

GATE_SHEETS = {
    "m1_predict": {"prediction": "differ"},
    "m1_why": {"same_output": "equal", "missing": "history"},
    "m1_context": {"context_is": "summary", "needs": ["order", "carry"]},
    "m1_loop": {"edge": "rec", "carries": "state"},
    "m1_transfer": {"order_matters": ["sentence", "steps"], "why": "later"},
    "m1_reflect": {"q1": "x", "q2": "hprev", "q3": "h", "q4": "y"},
    "m2_ff": {"flow": "forward", "depends": "no"},
    "m2_build": {"edges": ["xh", "hh", "hy"]},
    "m2_handoff": {"which": "prev", "raw": "no"},
    "m2_terms": {"t1": "wx", "t2": "wh", "t3": "bh", "t4": "tanh"},
    "m2_dims": {"wx": "2x1", "wh": "2x2", "wy": "1x2", "ht": "2x1", "why": "same"},
    "m2_lanes": {"p1": "z", "p2": "h", "p3": "o", "p4": "y"},
    "m2_weight_state": {"wx": "fixed", "wh": "fixed", "ht": "changes", "yt": "changes"},
    "m2_mech": {"carried": "summary", "weights": "fixed"},
    "m3_ack": {"model": "scalar", "trained": "hand", "fall": -1, "flat": 0},
    "m3_terms": {"a": "in", "b": "rec", "c": "bias", "zero": "rec"},
    "m3_step1_z": {"z1": CANON[0][2]},
    "m3_step1_h": {"h1": CANON[0][3], "when": "after"},
    "m3_step2_rec": {"which": "h1", "rec2": STEP2_TERMS["recurrent"]},
    "m3_step2_h": {"z2": CANON[1][2], "h2": CANON[1][3]},
    "m3_out": {"o2": CANON[1][4], "y2": CANON[1][5], "score": "score"},
    "m3_trace": {"h1": CANON[0][3], "h2": CANON[1][3], "h3": CANON[2][3], "y1": CANON[0][5], "y2": CANON[1][5], "y3": CANON[2][5]},
    "m4_predict": {"first": "1"},
    "m4_compare": {"first": ref_first_diff(*_FT), "dy_last": abs(_FT[0][2]["y"] - _FT[1][2]["y"]), "changed": "order"},
    "m4_cause": {"cause": "prev", "rec_gap": abs(_FT[0][1]["b"] - _FT[1][1]["b"])},
    "m4_transfer": {"first": ref_first_diff(_TA, _TB), "h2a": _TA[1]["h"], "h2b": _TB[1]["h"], "why": "rec"},
    "m5_decay": {"h1": _P5[1], "h2": _P5[2], "trend": "shrinks"},
    "m5_step": {"h1": _P9[1], "h2": _P9[2], "dep": "prev"},
    "m5_sens": {"d1": _D[1.2][1], "most": "0.9"},
    "m5_claim": {"d12": _D[1.2][8], "flaw": "counter"},
    "m5_limit": {"caveats": ["fade", "saturate", "hand"]},
    "m6_boundary": {"s1": "indep", "s2": "linked", "s3": "indep"},
    "m6_reset": {"h0": 0, "y1": _BR[0]["y"], "params": "state"},
    "m6_compare": {"gap": abs(_BC[0]["y"] - _BR[0]["y"]), "when": "early"},
    "m6_policy": {"p1": "reset", "p2": "carry", "p3": "reset", "p4": "reset"},
    "m6_leak": {"cause": "stale", "first_gap": abs(_BC[0]["y"] - _BR[0]["y"])},
    "m6_repair": {"fix": "reset", "y1": _BR[0]["y"], "carry_ok": "stream"},
    "m7_dims": {"dx": 1, "dh": 2, "dy": 1, "hshape": "2x1"},
    "m7_step": {"h1_1": VEC_H[0][0], "h1_2": VEC_H[0][1], "h2_1": VEC_H[1][0]},
    "m7_contrast": {"d1": _VD[0], "larger": "u1" if _VD[0] > _VD[1] else "u2"},
    "m7_limits": {"meaning": "no", "recolor": "no"},
    "m7_claims": {"supported": "a", "unsupported": "b"},
    "m8_ack": {"task": "trace", "scope": "hand"},
    "m8_define": {"model": "srn_scalar_v1", "h0": "zero", "steps": 3, "wh": 0.5},
    "m8_predict": {"prediction": "p"},
    "m8_trace": {"p_h2": _PQ[0][1]["h"], "p_h3": _PQ[0][2]["h"], "q_h2": _PQ[1][1]["h"], "q_h3": _PQ[1][2]["h"]},
    "m8_boundary": {"gap": abs(_CAP_CARRY[0]["y"] - _CAP_RESET[0]["y"]), "policy": "reset"},
    "m8_limit": {"limit": "init", "evidence": "carry_gap", "caveat": "score"},
    "m8_next": {"design": "one", "variable": "wh"},
    "m8_commit": {"review": ["config", "trace", "boundary", "limits"], "stored": "recompute"},
}
SHEET_PAIR = "flat_between"
