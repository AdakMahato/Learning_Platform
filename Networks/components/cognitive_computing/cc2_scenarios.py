"""Cognitive Computing Arc 2 - canonical scenario data (one source for engines' inputs, figures, gates, tests and text).

Everything here is synthetic teaching data: abstract binary symbols in a fictional archive, not real Aster sensor logic. Stored patterns,
corruption masks, update schedules and the toy Boltzmann parameters are defined once and imported everywhere that needs them.
Units are 1-indexed in schedules and corruption masks, matching the lesson text.
"""

from __future__ import annotations

from components.cognitive_computing import cc2_boltzmann_model as bm
from components.cognitive_computing import cc2_hopfield_model as hm

# --- the four-unit canonical Hopfield example (hand-checkable) --------------------------------------------------------------------------------------
XI4 = (1, 1, -1, -1)                       # stored pattern
CUE4 = (1, -1, -1, -1)                     # corrupted at unit 2 (Hamming distance 1)
SCHEDULE4 = (2, 1, 3, 4)                   # the canonical asynchronous order
SCHEDULES4 = {"2134": (2, 1, 3, 4), "1234": (1, 2, 3, 4), "4321": (4, 3, 2, 1), "3412": (3, 4, 1, 2)}
CUE4_SECOND = (-1, 1, -1, -1)              # M3-S8 transfer cue (corrupted at unit 1)
CUE4_ENERGY = (-1, -1, -1, -1)             # M4-S9 gate cue (two units wrong; energy 0.5)
HAMMING_TOY_TARGET, HAMMING_TOY_CUE = XI4, CUE4

# --- two-pattern four-unit network (M4-S8: stable is not the same as intended) -------------------------------------------------------------------------
XI4_B = (1, -1, 1, -1)
TWO_PATTERN4 = (XI4, XI4_B)

# --- edge-case networks ---------------------------------------------------------------------------------------------------------------------------------------
TIE_W = ((0.0, 1.0, -1.0), (1.0, 0.0, 0.0), (-1.0, 0.0, 0.0))     # unit 1: h1 = s2 - s3
TIE_STATE, TIE_UNIT = (-1, 1, 1), 1                                  # h1 = 0 exactly
SYNC_W = ((0.0, 1.0), (1.0, 0.0))
SYNC_STATE = (1, -1)

# --- 5x5 glyph (binary {0,1} as displayed) and its corrupted cue ------------------------------------------------------------------------------------------
GLYPH_ROWS = ("10001", "11011", "10101", "10001", "10001")
GLYPH_TARGET = tuple(int(c) for r in GLYPH_ROWS for c in r)         # row-major, 25 cells
GLYPH_FLIPS = ((1, 3), (2, 2), (4, 5), (5, 1))                       # (row, col) 1-indexed: named noise mask "archive_noise_a"
GLYPH_SIDE = 5
GLYPH_UNAVAILABLE = (3, 4)                                           # M1-S3 illustration only: a cell whose reading is unavailable


def glyph_cue_binary() -> tuple:
    cue = list(GLYPH_TARGET)
    for r, c in GLYPH_FLIPS:
        k = (r - 1) * GLYPH_SIDE + (c - 1)
        cue[k] = 1 - cue[k]
    return tuple(cue)


GLYPH_TARGET_BIPOLAR = hm.to_bipolar(GLYPH_TARGET)
GLYPH_CUE_BIPOLAR = hm.to_bipolar(glyph_cue_binary())

# --- eight-unit memories for failure analysis and the capstone ------------------------------------------------------------------------------------------
ALPHA = (1, 1, 1, -1, 1, 1, 1, -1)
BETA = (1, 1, -1, -1, 1, -1, -1, 1)
GAMMA = (1, -1, 1, 1, 1, -1, -1, -1)
PATTERNS8 = {"alpha": ALPHA, "beta": BETA, "gamma": GAMMA}
MEMORY_SETS = {"alpha": ("alpha",), "alpha_beta": ("alpha", "beta"), "alpha_beta_gamma": ("alpha", "beta", "gamma")}
MEMORY_SET_LABELS = {"alpha": "alpha only", "alpha_beta": "alpha + beta", "alpha_beta_gamma": "alpha + beta + gamma"}
SCHEDULES8 = {"forward": (1, 2, 3, 4, 5, 6, 7, 8), "reverse": (8, 7, 6, 5, 4, 3, 2, 1), "interleaved": (4, 6, 2, 8, 1, 3, 5, 7)}
FAILURE_CUE = {"target": "gamma", "flip_units": (5, 6)}              # M5: settles at a state that is no stored pattern or inverse
CAPSTONE_CUE = {"target": "beta", "flip_units": (4, 5)}              # M8: the endpoint depends on the memory set and the update order
CAPSTONE_SETS = ("alpha_beta", "alpha_beta_gamma")
CAPSTONE_SCHEDULES = ("forward", "reverse", "interleaved")


def memory_patterns(set_id: str) -> tuple:
    if set_id not in MEMORY_SETS:
        raise ValueError(f"unknown memory set {set_id!r}")
    return tuple(PATTERNS8[p] for p in MEMORY_SETS[set_id])


def memory_weights(set_id: str) -> tuple:
    return hm.hebbian_weights(memory_patterns(set_id))


def corrupt(pattern: tuple, units: tuple) -> tuple:
    out = list(pattern)
    for u in units:
        out[u - 1] = -out[u - 1]
    return tuple(out)


def cue_for(spec: dict) -> tuple:
    return corrupt(PATTERNS8[spec["target"]], tuple(spec["flip_units"]))


# --- the Boltzmann teaching model ------------------------------------------------------------------------------------------------------------------------------
BM_W, BM_B, BM_UNITS = bm.CANON_W, bm.CANON_B, bm.UNITS
BM_TEMPS = (0.5, 1.0, 2.0)
BM_T_RANGE = (0.4, 3.0)
BM_SEED, BM_SAMPLES = bm.CANON_SEED, bm.CANON_SAMPLES
BM_SAMPLE_CHOICES = (100, 500, 1000, 2000)
COOLING_TEMPS = (3.0, 2.0, 1.0, 0.5)
SMALL_TABLE = (("A", -1.0), ("B", 0.0), ("C", 0.5), ("D", -0.5))   # M6-S8: a supplied four-state table (T = 1)
UNIVERSAL_NOTE = ("Teaching data: the stored symbols and the Boltzmann parameters are synthetic and hand-set for the lesson. "
                  "Nothing here is trained, calibrated, or a real Aster safety rule, and a network does not remember the way a person does.")
