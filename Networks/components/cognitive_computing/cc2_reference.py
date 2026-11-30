"""Independent oracle for Cognitive Computing Arc 2. It imports ONLY `math`: no production model, gate, scenario, UI, Streamlit or Plotly
code, so it cannot silently share a bug with them. It holds (1) hand-derived literals for the canonical examples, (2) small explicit
re-implementations written differently from the production engines (plain loops and expanded polynomials), and (3) the hand-written
correct answer for every Arc 2 gate (GATE_SHEETS), used by the tests and the learner-flow driver.

Hand derivations (see the design document, sections 4, 5 and 8):
  W[i][j] = xi_i xi_j / 4 for i != j, W[i][i] = 0, xi = (+1,+1,-1,-1).
  Energy of a four-unit state s: E = -(q*q - 4) / 8 where q = xi . s (q in {4,2,0,-2,-4}); so E = -1.5, 0, +0.5 for q = +-4, +-2, 0.
  Boltzmann: E(v1,v2,h) = -0.6 v1 v2 - 1.0 v1 h + 0.4 v2 h + 0.2 v1 - 0.1 v2 - 0.3 h, P = exp(-E/T)/Z.
"""

import math

XI = (1, 1, -1, -1)
CUE = (1, -1, -1, -1)
W4 = ((0, 0.25, -0.25, -0.25), (0.25, 0, -0.25, -0.25), (-0.25, -0.25, 0, 0.25), (-0.25, -0.25, 0.25, 0))
LOCAL_FIELDS_CUE = (0.25, 0.75, -0.25, -0.25)           # h1..h4 for the canonical cue
ENERGY_XI, ENERGY_CUE = -1.5, 0.0
HAND_ASYNC_TRACE = ((2, 0.75, +1, (1, 1, -1, -1)),       # canonical order [2,1,3,4]: (unit, field, new value, state after)
                    (1, 0.75, +1, (1, 1, -1, -1)),       # at xi every unit's three contributions agree: h_i = 3 * 0.25 * xi_i
                    (3, -0.75, -1, (1, 1, -1, -1)),
                    (4, -0.75, -1, (1, 1, -1, -1)))
ENERGY_CHAIN = (0.0, -1.5, -1.5, -1.5, -1.5)             # energy before step 1, then after each step of the canonical trace

TWO_UNIT_SYNC = ((1, -1), (-1, 1), (1, -1), (-1, 1))     # w12 = 1: synchronous states repeat with period 2; E = +1 at every state
TWO_UNIT_ENERGY = 1.0

# Boltzmann hand tables (state order v1 v2 h: 000 001 010 011 100 101 110 111)
BM_LABELS = ("000", "001", "010", "011", "100", "101", "110", "111")
BM_ENERGY = {"000": 0.0, "001": -0.3, "010": -0.1, "011": 0.0, "100": 0.2, "101": -1.1, "110": -0.5, "111": -1.4}
BM_Z = {0.5: 33.901783703577, 1.0: 13.981847740221, 2.0: 10.148973899166}
BM_P = {
    0.5: (0.029496973043, 0.053746989136, 0.036027684232, 0.029496973043, 0.019772412328, 0.266210579902, 0.080181085816, 0.485067302502),
    1.0: (0.071521305237, 0.096543663803, 0.07904326657, 0.071521305237, 0.058556692097, 0.21486187518, 0.117918697252, 0.290033194624),
    2.0: (0.098532128463, 0.114478000857, 0.103583978718, 0.098532128463, 0.089155556712, 0.170781109015, 0.126517757307, 0.198419340465),
}
BM_COND_V1 = {0.5: 0.942675824101, 1.0: 0.802183888559, 2.0: 0.668187772168}      # P(v1=1 | v2=1, h=1), field 1.4
BM_VISIBLE_MARGINAL_T1 = {"00": 0.168064969040, "01": 0.150564571800, "10": 0.273418567278, "11": 0.407951891876}


# --- small explicit re-implementations (deliberately written differently from the production code) ------------------------------------------------------

def ref_weights(patterns):
    n = len(patterns[0])
    return [[(0 if i == j else sum(p[i] * p[j] for p in patterns) / n) for j in range(n)] for i in range(n)]


def ref_field(W, s, i):                      # i is 0-based here
    total = 0.0
    for j in range(len(s)):
        if j == i:
            continue
        total += W[i][j] * s[j]
    return total


def ref_next(h, cur):
    return 1 if h > 0 else (-1 if h < 0 else cur)


def ref_energy(W, s):
    e = 0.0
    for i in range(len(s)):
        for j in range(i + 1, len(s)):
            e -= W[i][j] * s[i] * s[j]
    return e + 0.0


def ref_async(W, s, order):                  # order is 1-based unit numbers
    s = list(s)
    out = []
    for u in order:
        i = u - 1
        h = ref_field(W, s, i)
        s[i] = ref_next(h, s[i])
        out.append((u, h, s[i], tuple(s)))
    return out


def ref_four_energy(s):
    q = XI[0] * s[0] + XI[1] * s[1] + XI[2] * s[2] + XI[3] * s[3]
    return -(q * q - 4) / 8.0 + 0.0


def ref_bm_energy(v1, v2, h):
    return -0.6 * v1 * v2 - 1.0 * v1 * h + 0.4 * v2 * h + 0.2 * v1 - 0.1 * v2 - 0.3 * h


def ref_bm_dist(T):
    labs = ["%d%d%d" % (a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)]
    q = [math.exp(-ref_bm_energy(int(l[0]), int(l[1]), int(l[2])) / T) for l in labs]
    Z = sum(q)
    return Z, [x / Z for x in q]


def ref_sigmoid(z):
    return 1.0 / (1.0 + math.exp(-z))


# --- hand-written correct answers for every gate (config-dependent gates are written for alpha+beta, forward order, T = 1.0) ------------------------------
GATE_SHEETS = {
    "m1_cue": {"input": "cue"},
    "m1_hamming": {"where": ["2"], "dh": 1, "frac": 0.25},
    "m1_predict": {"prediction": "recovered"},
    "m2_where": {"copies": "pairs"},
    "m2_encode": {"s1": 1, "s2": 1, "s3": -1, "s4": -1, "expects": "bipolar"},
    "m2_hebb": {"w12": 0.25, "w13": -0.25, "w34": 0.25, "raw_diag": 1, "w11": 0},
    "m2_matrix": {"w24": -0.25, "w43": 0.25, "invariants": ["sym", "zero_diag"]},
    "m3_predict": {"new": "plus"},
    "m3_tie": {"h": 0, "new": -1, "why": "retain"},
    "m3_trace": {"h1": 0.75, "s1": 1, "final": "b", "dh": 0},
    "m4_predict": {"prediction": "falls"},
    "m4_target": {"n_pos": 6, "sum": 1.5, "E": -1.5},
    "m4_corrupt": {"pos": 0.75, "neg": -0.75, "E": 0},
    "m4_calc": {"h": 0.25, "new": 1, "E0": 0.5, "E1": 0, "assume": ["sym", "zero_diag", "async"]},
    "m5_blame": {"blame": "assumptions"},
    "m5_spurious": {"which": "spur", "h1": -0.125, "moves": "none"},
    "m5_inverse": {"E": -1.5, "stable": "yes", "why": "symmetry"},
    "m5_sync": {"s1": -1, "s2": 1, "s1_again": 1, "E": 1, "monotone": "no"},
    "m5_diagnose": {"cause": "spurious", "evidence": "stable_unmatched", "change": "fewer"},
    "m6_predict": {"same": "may"},
    "m6_energy": {"E101": -1.1, "t_v2h": 0.4, "E011": 0},
    "m6_norm": {"q": 4.0552, "Z": 13.9818, "P": 0.2900, "sumP": 1},
    "m6_table": {"qA": 2.7183, "Z": 5.9735, "PA": 0.4551, "PC": 0.1015},
    "m7_predict": {"shape": "down"},
    "m7_cond": {"h": 1.4, "p1": 0.8022, "p05": 0.9427, "p2": 0.6682, "diff": "different"},
    "m7_interpret": {"temp": "flatter", "p111": 0.1984, "sample": "need_not"},
    "m8_predict": {"prediction": "elsewhere"},
    "m8_run": {"d0": 2, "d1": 4, "kind": "inverse"},
    "m8_compare": {"p111": 0.2900, "sample": "draw", "deterministic": "hopfield"},
    "m8_limit": {"limit": "inverse", "evidence": "endpoint_inverse"},
    "m8_dossier": {"review": ["hopfield", "energy", "boltzmann", "limits"]},
    "m8_defend": {"stable": "assumptions", "sample": "draw", "method": ["hopfield", "dist", "limits"]},
}
SHEET_CONFIG = {"memory_set": "alpha_beta", "update_schedule": "forward", "temperature": 1.0, "seed": 42, "sample_count": 500}
