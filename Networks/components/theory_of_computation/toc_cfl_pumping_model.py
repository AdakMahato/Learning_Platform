"""Theory of Computation - Arc 13 model layer, part 1 ("When a Stack
Isn't Enough": the Context-Free Pumping Lemma).

Structural sibling of `toc_pumping_model.py` (Arc 8's REGULAR pumping
lemma engine) - deliberately mirrors its discipline (never hardcode a
per-example proof, operate on a language PREDICATE plus an alphabet,
never special-case a string like "0^n1^n2^n" inline) - but every piece is
genuinely different where the mathematics is different:

    - Arc 8 decomposes w = xyz (3 pieces, 2 constraints: |xy|<=p, |y|>0).
    - Arc 13 decomposes z = uvwxy (5 pieces, 2 constraints: |vwx|<=p,
      |vx|>=1) and pumps u v^i w x^i y - TWO independently-pumpable
      regions (v and x), never one.

CENTRAL DISCIPLINE (master prompt S5/S15, non-negotiable): a non-CFL
proof requires EVERY valid decomposition of the witness to be pumpable
out of the language for SOME i - never just one convenient decomposition.
`check_non_cfl_proof` is the one function that actually enforces this
(exhaustive over `all_valid_decompositions`, exactly like Arc 8's own
`check_non_regularity_proof`); no UI component may short-circuit it. The
structural-class grouping (`classify_decomposition`,
`structural_classes_for_witness`) exists ONLY to give the interactive
proof board a small number of learner-facing cases to discharge - it is
a presentation layer over the exhaustive check, never a substitute for it.

HONEST BOUNDS (master prompt S30): nothing here ever reports a bounded
search's failure to find a pumping contradiction as proof the language
IS context-free, and never reports "found one contradiction" for one
decomposition as proof the language is NOT context-free without the
full `check_non_cfl_proof` sweep.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Sequence

Predicate = Callable[[str], bool]


# ============================================================================
# Decomposition model: z = u v w x y
# ============================================================================


@dataclass(frozen=True)
class CFLDecomposition:
    u: str
    v: str
    w: str
    x: str
    y: str

    @property
    def vwx(self) -> str:
        return self.v + self.w + self.x

    @property
    def z(self) -> str:
        return self.u + self.v + self.w + self.x + self.y

    def pump(self, i: int) -> str:
        if i < 0:
            raise ValueError("pumping amount i must be >= 0")
        return self.u + (self.v * i) + self.w + (self.x * i) + self.y

    def label(self) -> str:
        return f"u={self.u!r}, v={self.v!r}, w={self.w!r}, x={self.x!r}, y={self.y!r}"

    def vwx_span(self) -> tuple[int, int]:
        """The [start, end) index range of the vwx WINDOW within z - the
        single geometric fact the whole non-CFL proof leans on (master
        prompt S13/S15): this window can never be longer than p."""
        start = len(self.u)
        return start, start + len(self.vwx)

    def v_span(self) -> tuple[int, int]:
        start = len(self.u)
        return start, start + len(self.v)

    def x_span(self) -> tuple[int, int]:
        start = len(self.u) + len(self.v) + len(self.w)
        return start, start + len(self.x)


@dataclass(frozen=True)
class DecompositionValidation:
    decomposition: CFLDecomposition
    p: int
    z_expected: str
    valid: bool
    reasons: tuple[str, ...]  # every constraint checked, satisfied or not


def validate_cfl_decomposition(z: str, p: int, decomposition: CFLDecomposition) -> DecompositionValidation:
    """Checks the CFL Pumping Lemma's decomposition constraints against a
    SPECIFIC (u,v,w,x,y): z=uvwxy, |vwx|<=p, |vx|>=1. Every reason is
    recorded, not just the first failure (mirrors
    toc_pumping_model.validate_decomposition exactly)."""
    reasons: list[str] = []
    valid = True
    if decomposition.z != z:
        reasons.append(f"u+v+w+x+y = {decomposition.z!r} does not reconstruct z = {z!r}.")
        valid = False
    else:
        reasons.append(f"u+v+w+x+y = {z!r} correctly reconstructs z.")
    vwx_len = len(decomposition.vwx)
    if vwx_len > p:
        reasons.append(f"|vwx| = {vwx_len} exceeds the pumping length p = {p} (the lemma requires |vwx| <= p).")
        valid = False
    else:
        reasons.append(f"|vwx| = {vwx_len} <= p = {p}.")
    vx_len = len(decomposition.v) + len(decomposition.x)
    if vx_len == 0:
        reasons.append("|vx| = 0, but the lemma requires |vx| > 0 (v and x cannot both be empty).")
        valid = False
    else:
        reasons.append(f"|vx| = {vx_len} > 0.")
    return DecompositionValidation(decomposition, p, z, valid, tuple(reasons))


def all_valid_decompositions(z: str, p: int) -> list[CFLDecomposition]:
    """Every (u,v,w,x,y) split of z satisfying |vwx|<=p and |vx|>=1 - the
    FULL set a non-CFL proof must handle, never just one convenient
    choice. Deterministic order: increasing |u|, then increasing |vwx|
    window length, then every way to split that window into v/w/x -
    never set/dict iteration order (mirrors
    toc_pumping_model.all_valid_decompositions' own discipline, extended
    to a 5-piece split)."""
    out: list[CFLDecomposition] = []
    n = len(z)
    max_window = min(p, n)
    for len_u in range(0, n + 1):
        for window_len in range(0, max_window + 1):
            if len_u + window_len > n:
                break
            window = z[len_u:len_u + window_len]
            u = z[:len_u]
            y = z[len_u + window_len:]
            for len_v in range(0, window_len + 1):
                for len_w in range(0, window_len - len_v + 1):
                    len_x = window_len - len_v - len_w
                    if len_v + len_x == 0:
                        continue  # |vx| >= 1 required
                    v = window[:len_v]
                    w = window[len_v:len_v + len_w]
                    x = window[len_v + len_w:]
                    out.append(CFLDecomposition(u, v, w, x, y))
    return out


# ============================================================================
# Witness validation (|z| >= p and z in L must hold before any
# decomposition reasoning is even meaningful)
# ============================================================================


@dataclass(frozen=True)
class WitnessCheck:
    z: str
    p: int
    in_language: bool
    long_enough: bool

    @property
    def usable(self) -> bool:
        return self.in_language and self.long_enough


def check_witness(z: str, p: int, predicate: Predicate) -> WitnessCheck:
    return WitnessCheck(z=z, p=p, in_language=predicate(z), long_enough=len(z) >= p)


# ============================================================================
# Pumping experiments
# ============================================================================


@dataclass(frozen=True)
class PumpingExperiment:
    decomposition: CFLDecomposition
    i: int
    pumped_word: str
    in_language: bool


def run_pumping_experiment(decomposition: CFLDecomposition, i: int, predicate: Predicate) -> PumpingExperiment:
    pumped = decomposition.pump(i)
    return PumpingExperiment(decomposition, i, pumped, predicate(pumped))


@dataclass(frozen=True)
class DecompositionContradiction:
    decomposition: CFLDecomposition
    breaking_i: int | None  # None if no tested i broke it
    pumped_word: str | None
    searched_i: tuple[int, ...]


def find_breaking_i(decomposition: CFLDecomposition, predicate: Predicate, max_i: int = 4) -> DecompositionContradiction:
    """Search i in a fixed, deterministic order (0, 2, 3, ..., - i=1
    always reproduces z, so it is never useful for a contradiction) for
    one that pumps `decomposition` OUT of the language."""
    searched: list[int] = []
    for i in [0, *range(2, max_i + 1)]:
        searched.append(i)
        pumped = decomposition.pump(i)
        if not predicate(pumped):
            return DecompositionContradiction(decomposition, i, pumped, tuple(searched))
    return DecompositionContradiction(decomposition, None, None, tuple(searched))


@dataclass(frozen=True)
class NonCFLProofCheck:
    z: str
    p: int
    total_decompositions: int
    all_broken: bool
    per_decomposition: tuple[DecompositionContradiction, ...]
    unbroken: tuple[CFLDecomposition, ...]


def check_non_cfl_proof(z: str, p: int, predicate: Predicate, max_i: int = 4) -> NonCFLProofCheck:
    """THE central proof-checking engine (master prompt S5/S15/S71,
    non-negotiable): a valid non-CFL proof via the Pumping Lemma requires
    that EVERY valid decomposition of z can be pumped to leave the
    language for SOME i. This never lets one broken decomposition stand
    in for all of them, and never lets an unbroken decomposition go
    unnoticed. Mirrors toc_pumping_model.check_non_regularity_proof
    exactly, over the larger 5-piece decomposition space."""
    decomps = all_valid_decompositions(z, p)
    results = tuple(find_breaking_i(d, predicate, max_i) for d in decomps)
    unbroken = tuple(r.decomposition for r in results if r.breaking_i is None)
    return NonCFLProofCheck(z, p, len(decomps), len(unbroken) == 0, results, unbroken)


# ============================================================================
# Structural case classification (master prompt S13-S15): a PRESENTATION
# layer over the exhaustive check above, grouping decompositions by which
# named region(s) of a BLOCK-STRUCTURED witness their vwx window touches.
# Never a substitute for check_non_cfl_proof - every class's membership is
# still verified exhaustively.
# ============================================================================


@dataclass(frozen=True)
class WitnessRegion:
    """One named contiguous block of a structured witness, e.g. ("0", 0, p)
    for the leading 0-block of z = 0^p 1^p 2^p. Regions must be given by
    the caller for a SPECIFIC witness - never inferred from spelling, so
    this stays general-purpose rather than hardcoded to any one language."""
    label: str
    start: int
    end: int  # exclusive

    def contains(self, index: int) -> bool:
        return self.start <= index < self.end


def _regions_touched(span: tuple[int, int], regions: Sequence[WitnessRegion]) -> tuple[str, ...]:
    """Every region whose range overlaps the given [start,end) span, in
    the caller's declared region order - never region set/iteration
    order. An empty span (start==end, i.e. an empty v or x individually)
    touches whichever region contains that boundary point, using the
    region ending there if the point is exactly on a boundary, so an
    empty piece sitting AT a boundary is still classified consistently."""
    start, end = span
    if start == end:
        # an empty piece "touches" the region immediately to its left if
        # one exists at this exact boundary, else the region it falls in.
        for r in regions:
            if r.contains(start) or r.end == start:
                return (r.label,)
        return ()
    touched = []
    for r in regions:
        if r.start < end and start < r.end:
            touched.append(r.label)
    return tuple(touched)


@dataclass(frozen=True)
class StructuralClass:
    name: str  # e.g. "within '0'-block", "crosses '0'|'1' boundary"
    regions_touched: tuple[str, ...]


def classify_decomposition(decomp: CFLDecomposition, regions: Sequence[WitnessRegion]) -> StructuralClass:
    """Classifies a decomposition by which region(s) its vwx WINDOW
    overlaps - derived from actual positions, never a hardcoded label
    (master prompt S14/S28: 'should be determined by the actual
    decomposition semantics, not hardcoded hand-waving'). Because
    |vwx| <= p and (for the canonical witnesses this arc uses) every
    region has length >= p, the window can never touch more than two
    CONSECUTIVE regions - this function does not assume that; it simply
    reports whatever it finds, so the fact is verifiable, not assumed."""
    touched = _regions_touched(decomp.vwx_span(), regions)
    if len(touched) == 0:
        name = "outside every declared region"
    elif len(touched) == 1:
        name = f"within the {touched[0]!r} region"
    else:
        name = f"crosses the {touched[0]!r}|{touched[1]!r} boundary" if len(touched) == 2 else \
            "spans " + "|".join(touched)
    return StructuralClass(name, touched)


def structural_classes_for_witness(
    z: str, p: int, regions: Sequence[WitnessRegion],
) -> dict[str, list[CFLDecomposition]]:
    """Partitions every valid decomposition of z into named structural
    classes (deterministic order: classes appear in the order their
    first member is generated by all_valid_decompositions). This is what
    the Decomposition Attack board iterates to build its "N/M cases
    discharged" tracker - never a substitute for the exhaustive proof
    check, which operates on all_valid_decompositions directly."""
    classes: dict[str, list[CFLDecomposition]] = {}
    for d in all_valid_decompositions(z, p):
        cls = classify_decomposition(d, regions)
        classes.setdefault(cls.name, []).append(d)
    return classes


def class_fully_discharged(decomps: Sequence[CFLDecomposition], predicate: Predicate, max_i: int = 4) -> bool:
    """Whether EVERY decomposition belonging to one structural class can
    be pumped out of the language for some i - the per-case obligation a
    learner must satisfy before the proof board marks that case
    complete."""
    return all(find_breaking_i(d, predicate, max_i).breaking_i is not None for d in decomps)


# ============================================================================
# Quantifier model (master prompt S31)
# ============================================================================


@dataclass(frozen=True)
class QuantifierStep:
    id: str
    symbol: str
    kind: str  # "existential" | "universal" | "constraint" | "assumption" | "conclusion"
    description: str
    owner: str


CFL_PUMPING_LEMMA_QUANTIFIERS: tuple[QuantifierStep, ...] = (
    QuantifierStep("exists_p", "∃ p ≥ 1", "existential",
                   "There exists a pumping length p (guaranteed to exist for every context-free language).", "theorem"),
    QuantifierStep("forall_z", "∀ z ∈ L with |z| ≥ p", "universal",
                   "For every string z in L whose length is at least p.", "theorem"),
    QuantifierStep("exists_uvwxy", "∃ u, v, w, x, y with z = uvwxy", "existential",
                   "There exist u, v, w, x, y decomposing z.", "theorem"),
    QuantifierStep("constraint_vwx", "|vwx| ≤ p", "constraint",
                   "The combined length of v, w, and x is at most p.", "theorem"),
    QuantifierStep("constraint_vx", "|vx| > 0", "constraint",
                   "v and x are not both empty.", "theorem"),
    QuantifierStep("forall_i", "∀ i ≥ 0, uv^i w x^i y ∈ L", "universal",
                   "For every i ≥ 0, the pumped string stays in L.", "theorem"),
)


def check_quantifier_order(candidate_ids: Sequence[str]) -> bool:
    return tuple(candidate_ids) == tuple(q.id for q in CFL_PUMPING_LEMMA_QUANTIFIERS)


def diagnose_quantifier_order(candidate_ids: Sequence[str]) -> list[str]:
    correct = tuple(q.id for q in CFL_PUMPING_LEMMA_QUANTIFIERS)
    errors = []
    for i, expected in enumerate(correct):
        actual = candidate_ids[i] if i < len(candidate_ids) else None
        if actual != expected:
            errors.append(f"Position {i + 1}: expected '{expected}', got {actual!r}.")
    if len(candidate_ids) != len(correct):
        errors.append(f"Expected {len(correct)} steps, got {len(candidate_ids)}.")
    return errors


# The adversarial NON-CFL PROOF GAME - who controls each choice when USING
# the lemma to disprove context-freeness (mirrors
# toc_pumping_model.NON_REGULARITY_GAME_STEPS, with the universal
# decomposition step explicitly emphasized since it is the step every bad
# proof in this arc tries to skip - master prompt S16).
NON_CFL_GAME_STEPS: tuple[QuantifierStep, ...] = (
    QuantifierStep("assume_cfl", "Assume L is context-free", "assumption",
                   "Start by assuming, for contradiction, that L is context-free.", "disprover"),
    QuantifierStep("arbitrary_p", "p is arbitrary (given, not chosen)", "universal",
                   "The lemma guarantees SOME p exists - the disprover does not get to pick it.", "given"),
    QuantifierStep("choose_z", "Choose z strategically", "existential",
                   "The disprover chooses a specific z ∈ L with |z| ≥ p to expose the weakness.", "disprover"),
    QuantifierStep("any_decomposition", "Handle ANY valid decomposition", "universal",
                   "The disprover must handle EVERY u,v,w,x,y satisfying |vwx|≤p, |vx|>0 - never just one.", "adversary"),
    QuantifierStep("choose_i", "Choose i", "existential",
                   "The disprover picks i (per decomposition, if needed) to force the pumped string out of L.", "disprover"),
    QuantifierStep("contradiction", "Contradiction", "conclusion",
                   "uv^i w x^i y ∉ L contradicts the lemma's guarantee, so L is not context-free.", "disprover"),
)


def check_game_order(candidate_ids: Sequence[str]) -> bool:
    return tuple(candidate_ids) == tuple(q.id for q in NON_CFL_GAME_STEPS)


# ============================================================================
# Proof Builder block model (master prompt S20)
# ============================================================================

PROOF_BLOCK_ROLES: tuple[str, ...] = (
    "ASSUMPTION",
    "PUMPING_LENGTH",
    "WITNESS",
    "WITNESS_VALIDITY",
    "DECOMPOSITION",
    "CONDITIONS",
    "CASE_ANALYSIS",
    "PUMPING_VALUE",
    "PUMPED_STRING",
    "MEMBERSHIP_FAILURE",
    "CONTRADICTION",
    "CONCLUSION",
)

PROOF_BLOCK_DESCRIPTIONS: dict[str, str] = {
    "ASSUMPTION": "Assume, for contradiction, that L is context-free.",
    "PUMPING_LENGTH": "Let p be the pumping length the lemma guarantees.",
    "WITNESS": "Choose a witness z ∈ L with |z| ≥ p.",
    "WITNESS_VALIDITY": "Confirm z ∈ L and |z| ≥ p.",
    "DECOMPOSITION": "Let z = uvwxy be an ARBITRARY decomposition satisfying the lemma's conditions.",
    "CONDITIONS": "|vwx| ≤ p and |vx| > 0.",
    "CASE_ANALYSIS": "Analyze every structurally distinct decomposition case.",
    "PUMPING_VALUE": "Choose a pumping value i (per case, if needed).",
    "PUMPED_STRING": "Form the pumped string uv^i w x^i y.",
    "MEMBERSHIP_FAILURE": "Show the pumped string violates a specific condition required by L.",
    "CONTRADICTION": "This contradicts the Pumping Lemma's guarantee that uv^i w x^i y ∈ L for every i.",
    "CONCLUSION": "Therefore, L is not context-free.",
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
# Honest status vocabulary (master prompt S30/S49) - never collapse these.
# ============================================================================

STATUS_CONSTRUCTED = "CONSTRUCTED"
STATUS_EXPERIMENTALLY_SUPPORTED = "EXPERIMENTALLY SUPPORTED"
STATUS_COUNTEREXAMPLE_FOUND = "COUNTEREXAMPLE FOUND"
STATUS_PROOF_OBLIGATION_COMPLETE = "PROOF OBLIGATION COMPLETE"
STATUS_PROVED = "PROVED"
STATUS_BOUNDED_SEARCH = "BOUNDED SEARCH"
STATUS_TRUNCATED = "TRUNCATED"
STATUS_UNRESOLVED = "UNRESOLVED"
