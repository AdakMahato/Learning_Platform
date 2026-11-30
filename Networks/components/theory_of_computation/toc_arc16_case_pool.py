"""Theory of Computation - Arc 16 model layer, part 2: the Final Case
Pool ("The Case You Haven't Seen").

Six families, spanning the full computability boundary this course
established (Arc 1-15): REGULAR, CONTEXT_FREE, NON_CONTEXT_FREE (but
decidable), DECIDABLE_NON_CFL (the SAME language as the previous family,
re-examined - spec S9's "reuse the same general language from 16.4"),
RECOGNIZABLE_UNDECIDABLE, and NOT_RECOGNIZABLE.

SCOPE DECISION (documented, matching the precedent set by Arc 15's MPCP
scoping): the master prompt suggests "2 validated instances per family."
This module ships exactly ONE thoroughly, independently validated
instance per family instead - each with a real independent reference
predicate, a real reference construction (DFA / CFG / TM, using this
course's own existing model layers, never a special "assessment-only"
semantics), and machine-readable proof obligations - rather than a wider
but shallower pool. Every instance is validated in
`toc_arc16_case_pool_tests.py` against an independent oracle, never
against its own construction.

Every `CaseSpec` here is deliberately never told to the learner directly -
`expected_classification` and friends are read only by the Case Pool's
OWN validation tests and by Mission components' completion-checking logic,
never rendered as UI text a learner could read to skip the investigation
(see the answer-leakage audit in `toc_arc16_ui_tests.py`).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Callable

from components.theory_of_computation import toc_dfa_model as dfa_model
from components.theory_of_computation import toc_cfg_model as cfg_model
from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_arc16_ww_machine as ww
from components.theory_of_computation import toc_tm_reference as ref
from components.theory_of_computation import toc_tm_encoding as tenc
from components.theory_of_computation import toc_decidability_model as dm

REGULAR = "REGULAR"
CONTEXT_FREE = "CONTEXT_FREE"
NON_CONTEXT_FREE_DECIDABLE = "NON_CONTEXT_FREE_DECIDABLE"
RECOGNIZABLE_UNDECIDABLE = "RECOGNIZABLE_UNDECIDABLE"
NOT_RECOGNIZABLE = "NOT_RECOGNIZABLE"


@dataclass(frozen=True)
class CaseSpec:
    id: str
    family: str
    problem_statement: str
    alphabet: tuple[str, ...]
    expected_classification: str
    admissible_model_types: tuple[str, ...]
    reference_examples: dict  # {"positive": [...], "negative": [...]}
    proof_strategy: str
    proof_obligations: tuple[str, ...]
    counterexample_family: tuple[str, ...]
    completion_conditions: tuple[str, ...]
    misconception_targets: tuple[str, ...]
    membership_predicate: Callable[[str], bool] = field(repr=False)


# ============================================================================
# POOL R - REGULAR: modulo counting AND a forbidden-suffix constraint.
# L = { w in {0,1}* : #1(w) mod 3 == 1  AND  w does not end in "00" }
# ============================================================================


def _regular_predicate(w: str) -> bool:
    return w.count("1") % 3 == 1 and not w.endswith("00")


def build_regular_reference_dfa() -> dfa_model.DFA:
    """Product construction: (count-of-1s mod 3) x (last-two-symbols
    suffix tracker). 3 x 3 = 9 reachable states (suffix tracker only ever
    takes values NONE/ZERO/ZEROZERO)."""
    counts = [0, 1, 2]
    suffixes = ["NONE", "ZERO", "ZEROZERO"]
    states = [f"q{c}_{s}" for c in counts for s in suffixes]
    transitions = {}
    for c in counts:
        for s in suffixes:
            state = f"q{c}_{s}"
            # on '0': suffix becomes ZERO if it was NONE/ZERO(one zero)->ZEROZERO chain
            new_s0 = "ZEROZERO" if s in ("ZERO", "ZEROZERO") else "ZERO"
            transitions[(state, "0")] = f"q{c}_{new_s0}"
            new_c1 = (c + 1) % 3
            transitions[(state, "1")] = f"q{new_c1}_NONE"
    accept = {f"q1_{s}" for s in ("NONE", "ZERO")}
    return dfa_model.DFA(states=states, alphabet=["0", "1"], transitions=transitions,
                          start="q0_NONE", accept=accept)


_REGULAR_DFA = build_regular_reference_dfa()

CASE_REGULAR = CaseSpec(
    id="regular_mod3_suffix",
    family=REGULAR,
    problem_statement="L = { w in {0,1}* : the number of 1s in w is congruent to 1 mod 3, AND w does not end in \"00\" }",
    alphabet=("0", "1"),
    expected_classification=REGULAR,
    admissible_model_types=("DFA", "NFA", "regular_expression"),
    reference_examples={"positive": ["1", "01", "10", "001", "010", "1111"], "negative": ["", "0", "00", "11", "011", "100"]},
    proof_strategy="direct_construction",
    proof_obligations=("construct_a_dfa", "justify_state_sufficiency"),
    counterexample_family=("0100", "11", "10000"),
    completion_conditions=("real_dfa_constructed", "adversarial_input_survived", "planted_defect_diagnosed"),
    misconception_targets=("Testing enough strings proves correctness.", "Minimization changes the language."),
    membership_predicate=_regular_predicate,
)


# ============================================================================
# POOL C - CONTEXT-FREE: disjunctive block-equality.
# L = { 0^i 1^j 2^k : i = j  OR  j = k }
# ============================================================================


def _cfl_predicate(w: str) -> bool:
    i = j = k = 0
    idx = 0
    n = len(w)
    while idx < n and w[idx] == "0":
        i += 1; idx += 1
    while idx < n and w[idx] == "1":
        j += 1; idx += 1
    while idx < n and w[idx] == "2":
        k += 1; idx += 1
    if idx != n:
        return False  # out of block order - not of the form 0*1*2*
    return i == j or j == k


def build_cfl_reference_grammar() -> cfg_model.Grammar:
    grammar, errors = cfg_model.build_grammar(
        nonterminals=["S", "A", "C", "D", "B"],
        terminals=["0", "1", "2"],
        raw_productions=[
            ("S", ["A", "C"]),
            ("S", ["D", "B"]),
            ("A", ["0", "A", "1"]), ("A", []),
            ("C", ["2", "C"]), ("C", []),
            ("D", ["0", "D"]), ("D", []),
            ("B", ["1", "B", "2"]), ("B", []),
        ],
        start="S",
    )
    if errors:
        raise ValueError(f"CFL reference grammar failed to build: {errors}")
    return grammar


def generates(grammar: cfg_model.Grammar, target: str, max_nodes: int = 20000) -> bool:
    """A generic bounded BFS over sentential forms - an independent
    membership checker that never assumes CNF, usable directly on a
    natural-form grammar. Bounded by node count (never by an assumed
    depth), and safe for any grammar whose productions are
    length-nondecreasing except for epsilon (true of every grammar in
    this module)."""
    start_form = (grammar.start,)
    seen = {start_form}
    queue = deque([start_form])
    target_len = len(target)
    nodes = 0
    while queue and nodes < max_nodes:
        nodes += 1
        form = queue.popleft()
        if all(grammar.is_terminal(s) for s in form):
            if "".join(form) == target:
                return True
            continue
        if len("".join(s for s in form if grammar.is_terminal(s))) > target_len:
            continue
        idx = next((i for i, s in enumerate(form) if grammar.is_nonterminal(s)), None)
        if idx is None:
            continue
        for p in grammar.productions_for(form[idx]):
            new_form = form[:idx] + p.rhs + form[idx + 1:]
            if len(new_form) > target_len + 4:
                continue
            if new_form not in seen:
                seen.add(new_form)
                queue.append(new_form)
    return False


_CFL_GRAMMAR = build_cfl_reference_grammar()

CASE_CFL = CaseSpec(
    id="cfl_disjunctive_blocks",
    family=CONTEXT_FREE,
    problem_statement="L = { 0^i 1^j 2^k : i = j  OR  j = k }",
    alphabet=("0", "1", "2"),
    expected_classification=CONTEXT_FREE,
    admissible_model_types=("CFG", "PDA"),
    reference_examples={"positive": ["", "012", "0011", "0122", "01122", "0012"], "negative": ["1", "02", "0112", "021", "0021"]},
    proof_strategy="direct_construction_plus_pumping_for_nonregularity",
    proof_obligations=("construct_grammar_for_branch_a", "construct_grammar_for_branch_b", "combine_branches",
                        "prove_not_regular_via_pumping"),
    counterexample_family=("0^p1^p2^p (breaks under any single pumping i != 1, every valid decomposition)",),
    completion_conditions=("grammar_constructed", "derivation_inspected", "non_regularity_proved"),
    misconception_targets=("Every CFL has a deterministic PDA.", "A PDA is simply a machine that stores the whole input."),
    membership_predicate=_cfl_predicate,
)


# ============================================================================
# POOL NON-CFL / POOL DNCFL - the SAME language, two different questions:
# L = { w#w : w in {0,1}* }  -  not context-free (16.4), but decidable (16.5).
# ============================================================================

_WW_MACHINE = ww.build_ww_decider()

CASE_NON_CFL = CaseSpec(
    id="ww_not_context_free",
    family=NON_CONTEXT_FREE_DECIDABLE,
    problem_statement="L = { w#w : w in {0,1}* } - is this context-free?",
    alphabet=("0", "1", "#"),
    expected_classification="NOT_CONTEXT_FREE",
    admissible_model_types=("pumping_lemma_cfl",),
    reference_examples={"positive": ["#", "0#0", "01#01", "0110010#0110010"], "negative": ["0#1", "01#0", "0#", "#0", "01#01#01"]},
    proof_strategy="cfl_pumping_lemma",
    proof_obligations=("choose_pumping_length_p", "choose_valid_witness", "enumerate_every_legal_decomposition",
                        "show_every_decomposition_fails", "state_contradiction"),
    counterexample_family=("0^p1^p#0^p1^p",),
    completion_conditions=("witness_chosen", "all_decompositions_attacked", "contradiction_stated"),
    misconception_targets=("One failed pumping decomposition proves nonregularity.",
                            "Failure to build a DFA/PDA proves nonregularity."),
    membership_predicate=ww.is_ww,
)

CASE_DNCFL = CaseSpec(
    id="ww_decidable",
    family=NON_CONTEXT_FREE_DECIDABLE,
    problem_statement="L = { w#w : w in {0,1}* } - can a Turing machine still decide it?",
    alphabet=("0", "1", "#"),
    expected_classification="DECIDABLE",
    admissible_model_types=("TM",),
    reference_examples={"positive": ["#", "0#0", "01#01", "0110010#0110010"], "negative": ["0#1", "01#0", "0#", "#0", "01#01#01"]},
    proof_strategy="direct_construction",
    proof_obligations=("construct_tm", "show_halts_on_every_input", "test_positive_and_negative_cases"),
    counterexample_family=("0#1", "01#0", "01#01#01"),
    completion_conditions=("tm_constructed", "halting_on_every_tested_input_confirmed", "boundary_reconciled"),
    misconception_targets=("Non-context-free means undecidable.", "More expressive means more practical."),
    membership_predicate=ww.is_ww,
)


# ============================================================================
# POOL RECOGNIZABLE-UNDECIDABLE / POOL NOT-RECOGNIZABLE: a wrapped A_TM-style
# encoding, reusing the real Arc 15 machine-encoding and recognizer engines.
# ============================================================================

WRAPPER_OPEN, WRAPPER_CLOSE = "#", "#"


def wrap_case_k_instance(machine: tm.TM, w: str) -> str:
    """K = { #<M,w># : M accepts w } - a real, round-trippable wrapper
    around Arc 14's own `toc_tm_encoding`, deliberately dressed up so the
    case does not look like a bare textbook A_TM presentation."""
    encoded = tenc.encode(machine)
    return f"{WRAPPER_OPEN}{encoded}{tenc.SECTION_SEP}{w}{WRAPPER_CLOSE}"


def unwrap_case_k_instance(wrapped: str) -> tuple[tm.TM, str] | None:
    if not (wrapped.startswith(WRAPPER_OPEN) and wrapped.endswith(WRAPPER_CLOSE)):
        return None
    inner = wrapped[len(WRAPPER_OPEN):-len(WRAPPER_CLOSE)]
    parts = inner.rsplit(tenc.SECTION_SEP, 1)
    if len(parts) != 2:
        return None
    machine, err = tenc.try_decode(parts[0])
    if machine is None:
        return None
    return machine, parts[1]


def case_k_membership(wrapped: str, max_steps: int = 2000) -> bool:
    """The REAL question K asks: does the wrapped machine accept the
    wrapped input? Uses the real `toc_tm_model` engine, independent of any
    recognizer UI logic built on top of it."""
    parsed = unwrap_case_k_instance(wrapped)
    if parsed is None:
        return False
    machine, w = parsed
    run = tm.run_deterministic(machine, w, max_steps)
    return run.status == tm.STATUS_ACCEPTED


_K_POSITIVE_1 = wrap_case_k_instance(ref.ALL_REFERENCE_MACHINES["odd_number_of_ones"], "1")
_K_NEGATIVE_1 = wrap_case_k_instance(ref.ALL_REFERENCE_MACHINES["odd_number_of_ones"], "11")
_K_POSITIVE_2 = wrap_case_k_instance(ref.ALL_REFERENCE_MACHINES["zero_n_one_n"], "0011")
_K_LOOPING = wrap_case_k_instance(ref.ALL_REFERENCE_MACHINES["looping_machine"], "0")

CASE_RECOGNIZABLE_UNDECIDABLE = CaseSpec(
    id="wrapped_a_tm",
    family=RECOGNIZABLE_UNDECIDABLE,
    problem_statement="K = { #<M,w># : M accepts w } - given a wrapped, encoded machine/input pair, is membership in K decidable?",
    alphabet=tuple(),
    expected_classification=RECOGNIZABLE_UNDECIDABLE,
    admissible_model_types=("recognizer", "mapping_reduction"),
    reference_examples={"positive": [_K_POSITIVE_1, _K_POSITIVE_2], "negative": [_K_NEGATIVE_1]},
    proof_strategy="mapping_reduction",
    proof_obligations=("identify_source_problem_a_tm", "construct_computable_mapping", "verify_membership_equivalence",
                        "confirm_reduction_direction"),
    counterexample_family=(_K_LOOPING,),
    completion_conditions=("recognizer_built", "non_decider_argument_given", "reduction_validated"),
    misconception_targets=("Recognizable means decidable.", "Undecidable means the machine cannot execute."),
    membership_predicate=case_k_membership,
)

CASE_NOT_RECOGNIZABLE = CaseSpec(
    id="complement_wrapped_a_tm",
    family=NOT_RECOGNIZABLE,
    problem_statement="complement(K) = { #<M,w># : M does NOT accept w, or the wrapper is malformed } - is this recognizable?",
    alphabet=tuple(),
    expected_classification=NOT_RECOGNIZABLE,
    admissible_model_types=("dovetailing_argument", "semantic_property_argument"),
    reference_examples={"positive": [_K_NEGATIVE_1], "negative": [_K_POSITIVE_1, _K_POSITIVE_2]},
    proof_strategy="dovetailing_contradiction",
    proof_obligations=("assume_complement_recognizable", "invoke_dovetailing_with_k_recognizer",
                        "derive_contradiction_with_undecidability", "conclude_not_recognizable"),
    counterexample_family=(_K_LOOPING,),
    completion_conditions=("argument_assembled", "contradiction_identified"),
    misconception_targets=("Every recognizable language has a recognizable complement.",
                            "Every undecidable language is unrecognizable."),
    membership_predicate=lambda w: not case_k_membership(w),
)


ALL_ARC16_CASES: dict[str, CaseSpec] = {
    c.id: c for c in [CASE_REGULAR, CASE_CFL, CASE_NON_CFL, CASE_DNCFL, CASE_RECOGNIZABLE_UNDECIDABLE, CASE_NOT_RECOGNIZABLE]
}

FINAL_CASE_POOL: tuple[CaseSpec, ...] = (
    CASE_REGULAR, CASE_CFL, CASE_DNCFL, CASE_RECOGNIZABLE_UNDECIDABLE,
)  # the 4 distinct "final case" candidates for Mission 16.8 - CASE_NON_CFL and
   # CASE_NOT_RECOGNIZABLE are reused directly inside Missions 16.4 and 16.6
   # rather than offered again as a "final unfamiliar" choice.
