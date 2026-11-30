"""Theory of Computation - Arc 8 model layer ("Prove It Can't Be Done":
the Pumping Lemma, its quantifier structure, and proof validation).

Never hardcodes per-example proof logic (spec S52): every function here
operates on a language PREDICATE plus an alphabet, never on a string
like "0^n1^n" special-cased inline. Arc 8's own controlled languages are
data (Arc8Language instances below), never algorithm branches.

Reuses, never re-derives:
    - toc_finite_memory_model.zero_n_one_n (Arc 7's own 0^n1^n) as the
      primary Arc 8 running example.
    - toc_dfa_model.DFA/accepts and toc_finite_memory_model's regular
      reference languages for the "regular language challenge" (spec
      8.4.5) and for closure/decision examples (Arc 8's own closure and
      decision model files import real DFAs from here and from Arc 3/7).

CENTRAL DISCIPLINE (spec S21): a non-regularity proof requires EVERY
valid decomposition of the witness to be pumpable out of the language for
SOME i - never just one convenient decomposition. `check_non_regularity_proof`
is the one function that actually enforces this; no UI component may
short-circuit it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Sequence

from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import toc_finite_memory_model as fm
from components.theory_of_computation import toc_model as m

Predicate = Callable[[str], bool]


# ============================================================================
# Decomposition model
# ============================================================================


@dataclass(frozen=True)
class PumpingDecomposition:
    x: str
    y: str
    z: str

    @property
    def w(self) -> str:
        return self.x + self.y + self.z

    def pump(self, i: int) -> str:
        if i < 0:
            raise ValueError("pumping amount i must be >= 0")
        return self.x + (self.y * i) + self.z

    def label(self) -> str:
        return f"x={self.x!r}, y={self.y!r}, z={self.z!r}"


@dataclass(frozen=True)
class DecompositionValidation:
    decomposition: PumpingDecomposition
    p: int
    w_expected: str
    valid: bool
    reasons: tuple[str, ...]  # every constraint checked, satisfied or not


def validate_decomposition(w: str, p: int, decomposition: PumpingDecomposition) -> DecompositionValidation:
    """Checks the three Pumping Lemma decomposition constraints against a
    SPECIFIC (x,y,z): w=xyz, |xy|<=p, |y|>0. Every reason is recorded,
    not just the first failure, so the UI can show the learner exactly
    which constraints held and which did not."""
    x, y, z = decomposition.x, decomposition.y, decomposition.z
    reasons: list[str] = []
    valid = True
    if decomposition.w != w:
        reasons.append(f"x+y+z = {decomposition.w!r} does not reconstruct w = {w!r}.")
        valid = False
    else:
        reasons.append(f"x+y+z = {w!r} correctly reconstructs w.")
    xy_len = len(x) + len(y)
    if xy_len > p:
        reasons.append(f"|xy| = {xy_len} exceeds the pumping length p = {p} (the lemma requires |xy| <= p).")
        valid = False
    else:
        reasons.append(f"|xy| = {xy_len} <= p = {p}.")
    if len(y) == 0:
        reasons.append("|y| = 0, but the lemma requires |y| > 0.")
        valid = False
    else:
        reasons.append(f"|y| = {len(y)} > 0.")
    return DecompositionValidation(decomposition, p, w, valid, tuple(reasons))


def all_valid_decompositions(w: str, p: int) -> list[PumpingDecomposition]:
    """Every (x,y,z) split of w satisfying |xy|<=p and |y|>0 - the FULL
    set a non-regularity proof must handle, never just one convenient
    choice (spec S21). Deterministic order: increasing |x|, then
    increasing |y| - never set/dict iteration order."""
    out: list[PumpingDecomposition] = []
    max_xy = min(p, len(w))
    for len_x in range(0, max_xy + 1):
        for len_y in range(1, max_xy - len_x + 1):
            x = w[:len_x]
            y = w[len_x:len_x + len_y]
            z = w[len_x + len_y:]
            out.append(PumpingDecomposition(x, y, z))
    return out


# ============================================================================
# Witness validation (spec S23: |w| >= p and w in L must hold before any
# decomposition reasoning is even meaningful)
# ============================================================================


@dataclass(frozen=True)
class WitnessCheck:
    w: str
    p: int
    in_language: bool
    long_enough: bool

    @property
    def usable(self) -> bool:
        return self.in_language and self.long_enough


def check_witness(w: str, p: int, predicate: Predicate) -> WitnessCheck:
    return WitnessCheck(w=w, p=p, in_language=predicate(w), long_enough=len(w) >= p)


# ============================================================================
# Pumping experiments
# ============================================================================


@dataclass(frozen=True)
class PumpingExperiment:
    decomposition: PumpingDecomposition
    i: int
    pumped_word: str
    in_language: bool


def run_pumping_experiment(decomposition: PumpingDecomposition, i: int, predicate: Predicate) -> PumpingExperiment:
    pumped = decomposition.pump(i)
    return PumpingExperiment(decomposition, i, pumped, predicate(pumped))


@dataclass(frozen=True)
class DecompositionContradiction:
    decomposition: PumpingDecomposition
    breaking_i: int | None  # None if no tested i broke it
    pumped_word: str | None
    searched_i: tuple[int, ...]


def find_breaking_i(decomposition: PumpingDecomposition, predicate: Predicate, max_i: int = 4) -> DecompositionContradiction:
    """Search i in a fixed, deterministic order (0, 2, 3, ..., max_i - i=1
    always reproduces w, so it is never useful for a contradiction) for
    one that pumps `decomposition` OUT of the language."""
    searched: list[int] = []
    for i in [0, *range(2, max_i + 1)]:
        searched.append(i)
        pumped = decomposition.pump(i)
        if not predicate(pumped):
            return DecompositionContradiction(decomposition, i, pumped, tuple(searched))
    return DecompositionContradiction(decomposition, None, None, tuple(searched))


@dataclass(frozen=True)
class NonRegularityProofCheck:
    w: str
    p: int
    total_decompositions: int
    all_broken: bool
    per_decomposition: tuple[DecompositionContradiction, ...]
    unbroken: tuple[PumpingDecomposition, ...]


def check_non_regularity_proof(w: str, p: int, predicate: Predicate, max_i: int = 4) -> NonRegularityProofCheck:
    """THE central proof-checking engine (spec S21/S51): a valid
    non-regularity proof via the Pumping Lemma requires that EVERY valid
    decomposition of w can be pumped to leave the language for SOME i.
    This never lets one broken decomposition stand in for all of them,
    and never lets an unbroken decomposition go unnoticed."""
    decomps = all_valid_decompositions(w, p)
    results = tuple(find_breaking_i(d, predicate, max_i) for d in decomps)
    unbroken = tuple(r.decomposition for r in results if r.breaking_i is None)
    return NonRegularityProofCheck(w, p, len(decomps), len(unbroken) == 0, results, unbroken)


# ============================================================================
# Quantifier model (spec S8/S22)
# ============================================================================


@dataclass(frozen=True)
class QuantifierStep:
    id: str
    symbol: str
    kind: str  # "existential" | "universal" | "constraint" | "assumption" | "conclusion"
    description: str
    owner: str  # who effectively controls this choice


# The Pumping Lemma's OWN quantifier structure, in its one correct order.
PUMPING_LEMMA_QUANTIFIERS: tuple[QuantifierStep, ...] = (
    QuantifierStep("exists_p", "∃ p ≥ 1", "existential",
                   "There exists a pumping length p (guaranteed to exist for every regular language).", "theorem"),
    QuantifierStep("forall_w", "∀ w ∈ L with |w| ≥ p", "universal",
                   "For every string w in L whose length is at least p.", "theorem"),
    QuantifierStep("exists_xyz", "∃ x, y, z with w = xyz", "existential",
                   "There exist x, y, z decomposing w.", "theorem"),
    QuantifierStep("constraint_xy", "|xy| ≤ p", "constraint",
                   "The combined length of x and y is at most p.", "theorem"),
    QuantifierStep("constraint_y", "|y| > 0", "constraint",
                   "y is non-empty.", "theorem"),
    QuantifierStep("forall_i", "∀ i ≥ 0, xy^i z ∈ L", "universal",
                   "For every i ≥ 0, the pumped string stays in L.", "theorem"),
)


def check_quantifier_order(candidate_ids: Sequence[str]) -> bool:
    return tuple(candidate_ids) == tuple(q.id for q in PUMPING_LEMMA_QUANTIFIERS)


def diagnose_quantifier_order(candidate_ids: Sequence[str]) -> list[str]:
    correct = tuple(q.id for q in PUMPING_LEMMA_QUANTIFIERS)
    errors = []
    for i, expected in enumerate(correct):
        actual = candidate_ids[i] if i < len(candidate_ids) else None
        if actual != expected:
            errors.append(f"Position {i + 1}: expected '{expected}', got {actual!r}.")
    if len(candidate_ids) != len(correct):
        errors.append(f"Expected {len(correct)} steps, got {len(candidate_ids)}.")
    return errors


# The adversarial NON-REGULARITY PROOF GAME (spec S8) - who controls each
# choice when USING the lemma to disprove regularity. Note the role
# reversal from the theorem's own statement: here the DISPROVER chooses w
# and i, while p and the decomposition are effectively supplied/adversarial.
NON_REGULARITY_GAME_STEPS: tuple[QuantifierStep, ...] = (
    QuantifierStep("assume_regular", "Assume L is regular", "assumption",
                   "Start by assuming, for contradiction, that L is regular.", "disprover"),
    QuantifierStep("arbitrary_p", "p is arbitrary (given, not chosen)", "universal",
                   "The lemma guarantees SOME p exists - the disprover does not get to pick it.", "given"),
    QuantifierStep("choose_w", "Choose w strategically", "existential",
                   "The disprover chooses a specific w ∈ L with |w| ≥ p to expose the weakness.", "disprover"),
    QuantifierStep("any_decomposition", "Handle ANY valid decomposition", "universal",
                   "The disprover must handle EVERY x,y,z satisfying |xy|≤p, |y|>0 - never just one.", "adversary"),
    QuantifierStep("choose_i", "Choose i", "existential",
                   "The disprover picks i to force the pumped string out of L.", "disprover"),
    QuantifierStep("contradiction", "Contradiction", "conclusion",
                   "xy^i z ∉ L contradicts the lemma's guarantee, so L is not regular.", "disprover"),
)


def check_game_order(candidate_ids: Sequence[str]) -> bool:
    return tuple(candidate_ids) == tuple(q.id for q in NON_REGULARITY_GAME_STEPS)


# ============================================================================
# Proof Builder block model (spec S9/S45)
# ============================================================================

PROOF_BLOCK_ROLES: tuple[str, ...] = (
    "ASSUMPTION",
    "WITNESS",
    "CONSTRAINT",
    "UNIVERSAL_DECOMPOSITION",
    "PUMPING_CHOICE",
    "NON_MEMBERSHIP",
    "CONTRADICTION",
    "CONCLUSION",
)

PROOF_BLOCK_DESCRIPTIONS: dict[str, str] = {
    "ASSUMPTION": "Assume, for contradiction, that L is regular.",
    "WITNESS": "Choose a witness w ∈ L with |w| ≥ p.",
    "CONSTRAINT": "Any decomposition w = xyz must satisfy |xy| ≤ p and |y| > 0.",
    "UNIVERSAL_DECOMPOSITION": "The decomposition is not chosen by us - it must hold for an ARBITRARY valid x,y,z.",
    "PUMPING_CHOICE": "Choose a pumping amount i.",
    "NON_MEMBERSHIP": "Show that xy^i z violates a specific condition required by L.",
    "CONTRADICTION": "This contradicts the Pumping Lemma's guarantee that xy^i z ∈ L for every i.",
    "CONCLUSION": "Therefore, L is not regular.",
}


def validate_proof_order(blocks: Sequence[str]) -> bool:
    return tuple(blocks) == PROOF_BLOCK_ROLES


def diagnose_proof_order(blocks: Sequence[str]) -> list[str]:
    errors = []
    for i, expected in enumerate(PROOF_BLOCK_ROLES):
        actual = blocks[i] if i < len(blocks) else None
        if actual != expected:
            errors.append(f"Position {i + 1}: expected {expected}, got {actual!r}.")
    if len(blocks) != len(PROOF_BLOCK_ROLES):
        errors.append(f"Expected {len(PROOF_BLOCK_ROLES)} blocks, got {len(blocks)}.")
    return errors


# ============================================================================
# Arc 8 language registry - every non-regular/regular example used across
# the arc, each with a real predicate and (for non-regular ones) a
# structured rejection-reason explainer so the learner must identify WHAT
# violated the language, never just click "different" (spec 8.3.8).
# ============================================================================


@dataclass(frozen=True)
class Arc8Language:
    id: str
    description: str
    alphabet: tuple[str, ...]
    predicate: Predicate
    is_regular: bool
    explain_membership: Callable[[str], str] | None = None  # human-readable reason for CURRENT membership status
    dfa: dm.DFA | None = None  # only for genuinely regular languages


def zero_n_one_n_two_n(w: str) -> bool:
    """L = { 0^n 1^n 2^n : n >= 0 } - a fresh (not reused earlier in Arc 8)
    non-regular language for the independent guided proof (spec 8.3.11)."""
    n = len(w)
    if n % 3 != 0:
        return False
    third = n // 3
    return w[:third] == "0" * third and w[third:2 * third] == "1" * third and w[2 * third:] == "2" * third


def _explain_zero_n_one_n(w: str) -> str:
    n0, n1 = w.count("0"), w.count("1")
    if fm.zero_n_one_n(w):
        return f"'{w}' has {n0} zeros and {n1} ones, and every 0 precedes every 1 - it belongs."
    if any(w[i] == "1" and "0" in w[i:] for i in range(len(w))):
        return f"'{w}' has a 0 appearing after a 1 - the required 0^n1^n shape is broken."
    return f"'{w}' has {n0} zeros and {n1} ones - these counts are not equal, so it cannot be 0^n1^n."


def _explain_zero_n_one_n_two_n(w: str) -> str:
    n0, n1, n2 = w.count("0"), w.count("1"), w.count("2")
    if zero_n_one_n_two_n(w):
        return f"'{w}' has {n0} zeros, {n1} ones, {n2} twos in the required order - it belongs."
    if not (n0 == n1 == n2):
        return f"'{w}' has {n0} zeros, {n1} ones, {n2} twos - these three counts are not all equal."
    return f"'{w}' has equal counts ({n0} each) but not in the required 0^n1^n2^n block order."


# Case A capstone language (spec 8.7.1): fresh again, not reused from 8.3.
def double_ones(w: str) -> bool:
    """L = { 0^n 1^(2n) : n >= 0 } - the number of 1s is exactly double
    the number of 0s, and every 0 must precede every 1."""
    n0 = w.count("0")
    if w != "0" * n0 + "1" * (2 * n0):
        return False
    return True


def _explain_double_ones(w: str) -> str:
    n0, n1 = w.count("0"), w.count("1")
    if double_ones(w):
        return f"'{w}' has {n0} zeros and {n1} ones ({n1} = 2×{n0}) in the required order - it belongs."
    return f"'{w}' has {n0} zeros and {n1} ones - {n1} is not exactly double {n0}, or the symbols are out of order."


ARC8_LANGUAGES: dict[str, Arc8Language] = {
    "zero_n_one_n": Arc8Language(
        "zero_n_one_n", "strings of the form 0^n 1^n (n zeros followed by exactly n ones)", ("0", "1"),
        fm.zero_n_one_n, False, _explain_zero_n_one_n,
    ),
    "zero_n_one_n_two_n": Arc8Language(
        "zero_n_one_n_two_n", "strings of the form 0^n 1^n 2^n", ("0", "1", "2"),
        zero_n_one_n_two_n, False, _explain_zero_n_one_n_two_n,
    ),
    "double_ones": Arc8Language(
        "double_ones", "strings of the form 0^n 1^(2n) - twice as many 1s as 0s, in order", ("0", "1"),
        double_ones, False, _explain_double_ones,
    ),
    "ends_in_b": Arc8Language(
        "ends_in_b", dm.LANGUAGE_DESCRIPTIONS["ends_in_b"], ("a", "b"),
        dm.INDEPENDENT_PREDICATES["ends_in_b"], True, None, dm.ALL_REFERENCE_DFAS["ends_in_b"],
    ),
    "combined_even0_end1": Arc8Language(
        "combined_even0_end1", dm.LANGUAGE_DESCRIPTIONS["combined_even0_end1"], ("0", "1"),
        dm.INDEPENDENT_PREDICATES["combined_even0_end1"], True, None, dm.ALL_REFERENCE_DFAS["combined_even0_end1"],
    ),
    "case_a": Arc8Language(
        "case_a", dm.LANGUAGE_DESCRIPTIONS["case_a"], ("0", "1"),
        dm.INDEPENDENT_PREDICATES["case_a"], True, None, dm.ALL_REFERENCE_DFAS["case_a"],
    ),
}


# ============================================================================
# Case File integration - LanguageCase objects for the new Arc 8 languages.
# Candidate-hard languages have no matching Rule type, so - the established
# documented placeholder pattern from nfa_capstone.py / arc6_capstone.py /
# arc7's own CASE_* objects - `hidden_rule` is a PLACEHOLDER never
# evaluated for membership; real membership always goes through this
# module's own predicates.
# ============================================================================

CASE_ZERO_N_ONE_N_TWO_N = m.LanguageCase(
    id="case_0n1n2n", case_number="#015", title="Three Matching Blocks",
    alphabet=["0", "1", "2"],
    hidden_rule=m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "0^n-1^n-2^n-blocks (placeholder, see module docstring)"}),
    specimens=["", "012", "001122", "0", "01", "011", "001222", "010212"],
)

CASE_DOUBLE_ONES = m.LanguageCase(
    id="case_double1s", case_number="#016", title="Twice as Many",
    alphabet=["0", "1"],
    hidden_rule=m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "0^n-1^2n (placeholder, see module docstring)"}),
    specimens=["", "0", "011", "0011", "001111", "01", "010101", "00111"],
)

ALL_ARC8_CASES: dict[str, m.LanguageCase] = {
    "case_0n1n2n": CASE_ZERO_N_ONE_N_TWO_N,
    "case_double1s": CASE_DOUBLE_ONES,
}
