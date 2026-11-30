"""Theory of Computation - Arc 15 model layer, part 3 (the diagonal
argument establishing HALT is undecidable - Mission 15.4, the flagship
mathematical mission).

This module represents the hypothetical decider H and the diagonal
machine D as SYMBOLIC PROOF OBJECTS (spec S16: "do not fake the
contradiction... it should be possible to evaluate H's predicted status
and D's actual behavior under each assumption... the contradiction must
emerge from the relationship"). Nothing here is a hard-coded "this is
impossible" string - `construction_rule` is the literal mechanical rule
the constructed machine D follows, and the contradiction is DERIVED by
applying that rule to whichever prediction the learner assumes H makes.

THE CONSTRUCTION (spec S15.4.2):
    D(<M>):
      1. compute H(<M,M>)
      2. if H says M halts on M:      D loops forever
      3. if H says M does not halt:   D halts

Feeding D its own description <D> and assuming a value for H(<D,D>) lets
`construction_rule` mechanically derive what D actually does - and that
derived behavior is always the opposite of whatever H predicted, for
either possible prediction. That is the whole proof: no decider H can
correctly predict D's behavior on D, so no such H can exist.
"""

from __future__ import annotations

from dataclasses import dataclass

HALTS = "HALTS"
DOES_NOT_HALT = "DOES NOT HALT"

# The literal construction rule for D, spelled out as data (spec S16) -
# never inlined as a one-off "if halts then not-halts" without a named,
# inspectable source.
_D_CONSTRUCTION_RULE = {
    HALTS: DOES_NOT_HALT,   # "if H says M halts on M: D loops forever"
    DOES_NOT_HALT: HALTS,   # "if H says M does not halt: D halts"
}


def construction_rule(h_prediction_for_m_on_m: str) -> str:
    """What D(<M>) actually does, given the assumed value of H(<M,M>) -
    this is D's own construction, not a proof step."""
    if h_prediction_for_m_on_m not in _D_CONSTRUCTION_RULE:
        raise ValueError(f"H's prediction must be {HALTS!r} or {DOES_NOT_HALT!r}, got {h_prediction_for_m_on_m!r}")
    return _D_CONSTRUCTION_RULE[h_prediction_for_m_on_m]


@dataclass(frozen=True)
class DiagonalCaseResult:
    h_prediction: str          # what H(<D,D>) is assumed to say
    d_actual_behavior: str     # what D(D) actually does, from construction_rule
    contradicts_h: bool        # does d_actual_behavior differ from h_prediction?
    explanation: str


def evaluate_self_input_case(h_prediction_for_d_on_d: str) -> DiagonalCaseResult:
    """Feed D its own description: evaluate D(<D>) under one assumption
    about H(<D,D>). Applies the SAME construction_rule used for any
    machine M - D is not special-cased, it is simply given itself as
    input, which is what makes the self-reference real."""
    actual = construction_rule(h_prediction_for_d_on_d)
    contradicts = (actual != h_prediction_for_d_on_d)
    if h_prediction_for_d_on_d == HALTS:
        explanation = (
            f"H predicts D(D) HALTS. But by construction, when H(<D,D>) says HALTS, D's own rule is to loop "
            f"forever - so D(D) actually {actual}. H's prediction was wrong."
        )
    else:
        explanation = (
            f"H predicts D(D) DOES NOT HALT. But by construction, when H(<D,D>) says DOES NOT HALT, D's own rule "
            f"is to halt - so D(D) actually {actual}. H's prediction was wrong."
        )
    return DiagonalCaseResult(h_prediction_for_d_on_d, actual, contradicts, explanation)


def both_cases_contradict() -> tuple[DiagonalCaseResult, DiagonalCaseResult]:
    """Evaluate BOTH possible predictions H could make about D(D) - a
    correct decider must give one of exactly these two answers, and this
    function shows both lead to contradiction, which is the actual proof
    (not merely one anecdotal case)."""
    return evaluate_self_input_case(HALTS), evaluate_self_input_case(DOES_NOT_HALT)


# ============================================================================
# Structured proof-skeleton (mirrors toc_pumping_model.PROOF_BLOCK_ROLES'
# "structured roles, not free text" discipline).
# ============================================================================

PROOF_STEPS = (
    "ASSUMPTION", "CONSTRUCTION", "SELF_REFERENCE", "CASE_HALTS", "CASE_DOES_NOT_HALT",
    "CONTRADICTION", "CONCLUSION",
)

PROOF_STEP_DESCRIPTIONS = {
    "ASSUMPTION": "Assume, for contradiction, that a TM H exists that decides HALT: H(<M,w>) always halts and correctly outputs HALTS or DOES NOT HALT.",
    "CONSTRUCTION": "Construct a new TM D that, on input <M>, computes H(<M,M>): if H says M halts on M, D loops forever; if H says M does not halt on M, D halts.",
    "SELF_REFERENCE": "Run D on its own description: consider D(<D>).",
    "CASE_HALTS": "If H(<D,D>) says D(D) HALTS, then by D's own construction, D(D) loops forever - contradiction.",
    "CASE_DOES_NOT_HALT": "If H(<D,D>) says D(D) DOES NOT HALT, then by D's own construction, D(D) halts - contradiction.",
    "CONTRADICTION": "Either way, H's prediction about D(D) is wrong.",
    "CONCLUSION": "No such H can exist. HALT is undecidable.",
}


def validate_proof_order(picks: list[str | None]) -> bool:
    return list(picks) == list(PROOF_STEPS)


def diagnose_proof_order(picks: list[str | None]) -> list[str]:
    issues = []
    for i, (pick, expected) in enumerate(zip(picks, PROOF_STEPS)):
        if pick != expected:
            issues.append(f"Position {i + 1}: expected the role that fits here, but got {pick!r}.")
    if len(picks) != len(PROOF_STEPS):
        issues.append(f"Expected {len(PROOF_STEPS)} steps, got {len(picks)}.")
    return issues


# ============================================================================
# complement(HALT) is not recognizable - a structured argument, not a claim.
# ============================================================================

COMPLEMENT_HALT_ARGUMENT = (
    "Suppose complement(HALT) were also recognizable.",
    "HALT itself is recognizable (simulate M on w; accept if it halts).",
    "If both HALT and complement(HALT) were recognizable, dovetailing them would decide HALT.",
    "But HALT is undecidable (established by diagonalization).",
    "This is a contradiction.",
    "Therefore complement(HALT) is not recognizable.",
)


def validate_complement_halt_argument(picks: list[str | None]) -> bool:
    return list(picks) == list(COMPLEMENT_HALT_ARGUMENT)


# ============================================================================
# ARC 15 REMEDIATION ADDITIONS (additive; everything above is unchanged).
#
# Mission 15.4 lets the learner (a) test candidate "halting oracles" against REAL machines, (b) treat the oracle as a black box,
# (c) build the reversal rule and the diagonal machine D, and (d) assemble the proof from structured pieces. The contradiction
# is derived: each piece is computed from the oracle's actual prediction and D's actual construction.
# ============================================================================

import dataclasses as _dc  # noqa: E402

from components.theory_of_computation import toc_arc15_machines as _am  # noqa: E402
from components.theory_of_computation import toc_tm_model as _tm  # noqa: E402

PROBE_SUITE = (            # (machine key, input): real machines/inputs the oracles are tested on
    ("contains_one_decider", ""), ("contains_one_decider", "0101"), ("find_one_recognizer", "1"), ("find_one_recognizer", "000"),
    ("no_one_recognizer", "000"), ("no_one_recognizer", "010"), ("scan_accept_ones", "111"), ("scan_accept_ones", "101"),
    ("empty_loops_contains_one", ""), ("empty_loops_contains_one", "00"), ("accepts_first_one_else_loops", "1"), ("accepts_first_one_else_loops", "01"),
    ("scan_accept_ones", "1" * 9), ("contains_one_decider", "0" * 8 + "1"),
)


def halts_truth(key: str, w: str) -> str:
    """HALTS / DOES NOT HALT from the machine's CONSTRUCTION (MachineFact), never from a bounded run."""
    fact = _am.MACHINE_FACTS[key]
    return DOES_NOT_HALT if (fact.loops_on is not None and fact.loops_on(w)) else HALTS


@dataclass(frozen=True)
class Oracle:
    key: str
    title: str
    description: str
    budget: int | None = None


def oracle_predict(oracle: Oracle, machine_key: str, w: str) -> str:
    """What the candidate oracle answers for (machine, w). Each oracle is an honest algorithm that always answers."""
    if oracle.key == "always_halts":
        return HALTS
    if oracle.key == "never_halts":
        return DOES_NOT_HALT
    machine = _am.machine(machine_key)
    if oracle.key == "budget":
        ending, _ = _am.observe(machine, w, oracle.budget or 0)
        return DOES_NOT_HALT if ending == _am.STATUS_NO_HALT else HALTS
    if oracle.key == "loop_detector":
        # proves a loop when a configuration recurs with no left move; otherwise runs a small budget and guesses HALTS
        from components.theory_of_computation import toc_decidability_model as _dm
        if _dm.loop_proof(machine, w, 120).proved:
            return DOES_NOT_HALT
        return HALTS
    raise ValueError(f"unknown oracle {oracle.key!r}")


ORACLES = (
    Oracle("always_halts", "The Optimist", "answers HALTS for every program"),
    Oracle("never_halts", "The Pessimist", "answers DOES NOT HALT for every program"),
    Oracle("budget", "The Stopwatch (50 steps)", "runs the program 50 steps: HALTS if it stopped, otherwise DOES NOT HALT", 50),
    Oracle("budget", "The Stopwatch (5 steps)", "runs the program 5 steps: HALTS if it stopped, otherwise DOES NOT HALT", 5),
    Oracle("loop_detector", "The Loop Detector", "answers DOES NOT HALT when it can see a configuration repeat, otherwise HALTS"),
)


def oracle_id(o: Oracle) -> str:
    return o.key if o.budget is None else f"{o.key}_{o.budget}"


def oracle_report(oracle: Oracle) -> list[dict]:
    rows = []
    for key, w in PROBE_SUITE:
        pred = oracle_predict(oracle, key, w)
        truth = halts_truth(key, w)
        rows.append({"machine": key, "input": w, "predicted": pred, "truth": truth, "correct": pred == truth})
    return rows


# ---------------------------------------------------------------------------------------------------- the diagonal construction, evaluated mechanically
@dataclass(frozen=True)
class DiagonalProof:
    """The structured proof object. Every field is DERIVED; none is a stored 'contradiction' string."""
    oracle_prediction: str            # what H(<D,D>) says (the assumed branch)
    construction_rule: str            # what D's rule says to do given that prediction
    actual_behavior: str              # what D(<D>) actually does
    contradiction: bool               # actual_behavior != oracle_prediction
    conclusion: str | None            # set only when the contradiction holds on the branch


def build_diagonal_proof(oracle_prediction: str) -> DiagonalProof:
    rule = construction_rule(oracle_prediction)
    actual = rule                     # D does exactly what its rule prescribes
    contradiction = actual != oracle_prediction
    return DiagonalProof(oracle_prediction, rule, actual, contradiction,
                         "H is wrong about D(<D>) on this branch" if contradiction else None)


def diagonal_for_oracle(oracle: Oracle) -> DiagonalProof:
    """Plug a CONCRETE candidate oracle into the construction. The oracle's own answer for H(<D,D>) picks the branch.
    D is not a probe-suite machine: its answer for <D,D> is the oracle's answer for a machine that applies the reversal, so
    the analytic rule is used (an oracle that answers every input the same way gives the same branch for D)."""
    if oracle.key == "always_halts":
        pred = HALTS
    elif oracle.key == "never_halts":
        pred = DOES_NOT_HALT
    elif oracle.key == "budget":
        # D(<D>) first calls H on <D,D>, which calls H again, ... the stopwatch cannot finish within its budget, so it answers
        pred = DOES_NOT_HALT
    else:
        pred = HALTS                  # no repeated configuration is visible for D(<D>)
    return build_diagonal_proof(pred)


PROOF_PIECES = ("oracle_prediction", "construction_rule", "actual_behavior", "contradiction", "conclusion")


def check_proof_pieces(oracle_prediction: str, claimed: dict) -> dict:
    """`claimed` maps a piece name to the learner's answer; returns piece -> bool. The reference values are recomputed from the
    branch, so a piece is correct only if it matches what the construction really produces. `conclusion` is accepted only when
    the OTHER pieces are all correct (the theorem is shown only after the proof is assembled)."""
    ref = build_diagonal_proof(oracle_prediction)
    expect = {"oracle_prediction": oracle_prediction, "construction_rule": ref.construction_rule, "actual_behavior": ref.actual_behavior,
              "contradiction": "H's prediction differs from D's actual behavior" if ref.contradiction else "no contradiction",
              "conclusion": "no decider for HALT can exist"}
    ok = {p: claimed.get(p) == expect[p] for p in PROOF_PIECES}
    ok["conclusion"] = ok["conclusion"] and all(ok[p] for p in PROOF_PIECES if p != "conclusion")
    return ok
