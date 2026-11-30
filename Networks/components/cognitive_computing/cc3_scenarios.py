"""Single source of truth for every Arc 3 teaching constant: symbols, encodings, the two fixed (hand-set, UNTRAINED) model configurations, canonical
sequences, the recurrence probe, and the incident snippets. No computation lives here beyond building tuples."""

from __future__ import annotations

UNIVERSAL_NOTE = ("Fictional Aster data and a deliberately small, hand-parameterised teaching model. The weights are fixed by hand - nothing here was trained - "
                  "the output is an illustrative model score (not a calibrated probability), and the hidden state is a compressed number, not a readable meaning.")

SYMBOLS = {"RISE": 1, "FLAT": 0, "FALL": -1}
LABEL = {1: "RISE", 0: "FLAT", -1: "FALL"}
SYMBOL_CHOICES = (1, 0, -1)

SCALAR_ID = "srn_scalar_v1"
SCALAR = {"id": SCALAR_ID, "kind": "scalar", "wx": 0.8, "wh": 0.5, "bh": -0.1, "wy": 1.2, "by": 0.05}

VECTOR_ID = "srn_vec2_v1"
VECTOR = {"id": VECTOR_ID, "kind": "vector",
          "Wx": [[0.9], [-0.6]], "Wh": [[0.5, -0.3], [0.4, 0.6]], "bh": [[0.0], [0.1]], "Wy": [[1.0, -0.8]], "by": [[0.0]]}
MODEL_IDS = (SCALAR_ID, VECTOR_ID)

CANON_SEQ = (1, 0, 1)
CONTEXT_PRIOR = (0.6, -0.6)                       # the controlled same-current-input contrast (x_t = 0)

# M1 incident snippets (synthetic), both ending in FLAT
TIMES = ("06:00", "06:10", "06:20")
RISING_HISTORY = (1, 1, 0)
COOLING_HISTORY = (-1, -1, 0)

# M4: same symbols, different order
PAIRS = {"flat_between": ((1, 0, -1), (-1, 0, 1)), "fall_last": ((0, 1, -1), (-1, 1, 0)), "rise_middle": ((1, 1, -1), (-1, 1, 1))}
PAIR_LABELS = {"flat_between": "RISE, FLAT, FALL  vs  FALL, FLAT, RISE", "fall_last": "FLAT, RISE, FALL  vs  FALL, RISE, FLAT", "rise_middle": "RISE, RISE, FALL  vs  FALL, RISE, RISE"}
DEFAULT_PAIR = "flat_between"
TRANSFER_PAIR = ((1, 1, -1), (1, -1, 1))

# M5: recurrence-only probe  h_t = tanh(w_h * h_(t-1)), x = 0, b = 0
PROBE_STEPS = 8
PROBE_H0, PROBE_H0_NEAR = 0.8, 0.9
PROBE_WH_CHOICES = (0.0, 0.5, 0.9, 1.2)
PROBE_WH_RANGE = (0.0, 1.5)

# M6: sequence boundary
BOUNDARY_A = (1, 1, 0)
BOUNDARY_B = (0, 0, 0)
POLICIES = ("reset", "carry")

# M7: vector demo
VECTOR_SEQ = (1, 0, -1, 0)
VECTOR_CONTEXTS = {"after_rise": (1, 1, 0), "after_fall": (-1, -1, 0)}

# M8: unfamiliar case (scalar model; the same FLAT arrives after two different histories)
CAP_P = (-1, 1, 0)
CAP_Q = (1, -1, 0)
CAP_MODEL = SCALAR_ID

MAX_STEPS = 12
