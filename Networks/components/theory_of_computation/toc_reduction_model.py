"""Theory of Computation - Arc 15 model layer, part 4 (mapping reductions -
Mission 15.5, "Reduction Forge").

A mapping reduction A <=m B is a COMPUTABLE function f such that
x in A iff f(x) in B (spec S17). This module represents a reduction as an
explicit, separately-checkable object (spec S16's "the UI should
separately show TRANSFORMATION EXISTS / MEMBERSHIP EQUIVALENCE VERIFIED /
REDUCTION DIRECTION CORRECT / CONCLUSION VALID - do not collapse all into
one badge") and provides ONE real, fully-constructed reduction:

    HALT <=m A_TM

Given <M, w>, `build_halt_to_atm_machine` constructs a REAL
`toc_tm_model.TM` (call it N, taking its own input x, which it deliberately
ignores) such that N halts and accepts x iff M halts on w - regardless of
whether M itself would have accepted or rejected w. This is a genuine
machine construction, executed by the real Arc 14 engine, not a
described-but-unbuilt idea (spec S46's mandatory documentation of exactly
what is implemented):

CONSTRUCTION (concrete, always terminating in structure even though the
resulting machine N may itself not halt on some inputs - that IS the
point):
    1. WRITE w onto N's tape, overwriting whatever N's real input held,
       one hardcoded symbol at a time (w is baked into N as a constant -
       this is the "computable transformation," produced once, not
       re-derived per execution).
    2. WIPE any leftover characters of N's original input beyond
       position len(w) (so M does not see stray input symbols as tape
       content it never wrote).
    3. RETURN the head to position 0 (found by walking left until a
       genuinely blank cell is reached - never written, since input tapes
       start at 0 - then stepping back right by one).
    4. RUN a renamed copy of M's own transitions from that point. Every
       transition that would move M into `accept_state` OR `reject_state`
       instead moves N into N's own single accept state - so N accepts
       exactly when M halts, by either verdict.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from components.theory_of_computation import toc_tm_model as tm


# ============================================================================
# The reduction object itself - separately checkable properties (spec S16).
# ============================================================================


@dataclass(frozen=True)
class ReductionCheck:
    transformation_exists: bool
    membership_equivalence_verified: bool
    direction_correct: bool
    conclusion_valid: bool
    per_case: tuple[tuple[str, bool, bool], ...]  # (case_label, expected_in_A, actual_f_in_B)
    explanation: str


def check_reduction(source_label: str, target_label: str, cases: list[tuple[str, bool, bool]],
                     source_known_undecidable: bool) -> ReductionCheck:
    """`cases` is a list of (label, expected_membership_in_A, actual_membership_in_f_of_x_in_B) -
    each independently computed by the caller (never by re-running the same
    transform twice and calling that "independent"). Direction is correct
    only when the reduction is being used SOURCE ≤m TARGET with SOURCE
    already known undecidable (spec S43-44: A ≤m B, with A undecidable,
    is what lets us conclude B is undecidable - the reverse direction
    proves nothing)."""
    transformation_exists = len(cases) > 0
    equivalence_ok = all(expected == actual for _, expected, actual in cases)
    direction_correct = source_known_undecidable
    conclusion_valid = transformation_exists and equivalence_ok and direction_correct
    if conclusion_valid:
        explanation = (f"{source_label} ≤m {target_label}, with {source_label} already known undecidable, so "
                        f"a decider for {target_label} would give a decider for {source_label} - contradiction. "
                        f"{target_label} is undecidable.")
    elif not equivalence_ok:
        bad = [c for c in cases if c[1] != c[2]]
        explanation = f"Membership equivalence FAILS on {len(bad)} case(s) - this is not a valid reduction as constructed."
    elif not direction_correct:
        explanation = (f"Even with equivalence verified, {source_label} is not already known undecidable in this "
                        f"argument, so this reduction alone does not establish {target_label} is undecidable.")
    else:
        explanation = "No test cases were checked - transformation existence cannot be confirmed."
    return ReductionCheck(transformation_exists, equivalence_ok, direction_correct, conclusion_valid,
                           tuple(cases), explanation)


def compose(inner_source_undecidable: bool, a_leq_b_valid: bool, b_leq_c_valid: bool) -> bool:
    """A ≤m B and B ≤m C implies A ≤m C (spec S45/Theorem 9) - composition
    is valid exactly when both constituent reductions are valid."""
    return inner_source_undecidable and a_leq_b_valid and b_leq_c_valid


# ============================================================================
# The concrete HALT ≤m A_TM construction (spec S17.10 / S46).
# ============================================================================


def build_halt_to_atm_machine(machine: tm.TM, w: str) -> tm.TM:
    n_accept, n_reject = "n_accept", "n_reject"
    tape_alpha = sorted(set(machine.tape_alphabet) | {"0", "1", machine.blank})
    input_alpha = sorted(set(machine.input_alphabet) | {"0", "1"})
    transitions: list[tm.TMTransition] = []

    # Phase 1: write w (fixed, hardcoded) over positions 0..len(w)-1. A
    # write step must match ANY symbol currently on that cell, since it is
    # unconditionally overwritten; TMTransition has no wildcard, so emit
    # one transition per possible existing symbol at that position.
    write_states = [f"n_write_{i}" for i in range(len(w))]
    entry_state = write_states[0] if w else "n_wipe_tail"
    for i, ch in enumerate(w):
        cur = write_states[i]
        nxt = write_states[i + 1] if i + 1 < len(w) else "n_wipe_tail"
        for existing in tape_alpha:
            transitions.append(tm.TMTransition(cur, existing, ch, tm.RIGHT, nxt))

    # Phase 2: wipe any leftover original-input tail beyond len(w).
    for existing in tape_alpha:
        if existing == machine.blank:
            transitions.append(tm.TMTransition("n_wipe_tail", existing, existing, tm.LEFT, "n_return"))
        else:
            transitions.append(tm.TMTransition("n_wipe_tail", existing, machine.blank, tm.RIGHT, "n_wipe_tail"))

    # Phase 3: return to position 0 - walk left to a genuinely blank cell
    # (never written, since real input starts at 0), then step right once.
    m_start = f"m_{machine.start}"
    for existing in tape_alpha:
        if existing == machine.blank:
            transitions.append(tm.TMTransition("n_return", existing, existing, tm.RIGHT, m_start))
        else:
            transitions.append(tm.TMTransition("n_return", existing, existing, tm.LEFT, "n_return"))

    # Phase 4: renamed copy of M's own transitions; halting -> n_accept.
    def rename(state: str) -> str:
        if state in (machine.accept_state, machine.reject_state):
            return n_accept
        return f"m_{state}"

    for t in machine.transitions:
        transitions.append(tm.TMTransition(rename(t.from_state), t.read_symbol, t.write_symbol, t.direction, rename(t.to_state)))

    # M's own convention (spec S31) treats an UNDEFINED transition as an
    # implicit reject - which is still a HALT. Without this, N would get
    # stuck in the same spot M does and REJECT (via its own implicit-reject
    # convention) instead of ACCEPTING - silently breaking the "N accepts
    # iff M halts, by either verdict" guarantee for every machine that ever
    # relies on an implicit (rather than explicit) reject.
    defined = {(t.from_state, t.read_symbol) for t in machine.transitions}
    for state in machine.states:
        if state in (machine.accept_state, machine.reject_state):
            continue
        for sym in tape_alpha:
            if (state, sym) not in defined:
                transitions.append(tm.TMTransition(rename(state), sym, sym, tm.STAY, n_accept))

    states = (write_states + ["n_wipe_tail", "n_return", n_accept, n_reject]
              + [f"m_{s}" for s in machine.states])
    return tm.TM(
        states=states, input_alphabet=input_alpha, tape_alphabet=tape_alpha, blank=machine.blank,
        start=entry_state, accept_state=n_accept, reject_state=n_reject, transitions=transitions,
        meanings={n_accept: "M halted on w (either verdict) - N accepts", n_reject: "unreachable by construction"},
    )


def halt_to_atm_membership(machine: tm.TM, w: str, x0: str, max_steps: int = 2000) -> tuple[bool, bool, str]:
    """Returns (in_HALT, in_A_TM_for_N, status_of_N) computed INDEPENDENTLY:
    `in_HALT` from directly running M on w; `in_A_TM_for_N` from directly
    running the constructed N on x0. These must agree for every case
    (spec S69's membership-equivalence property test)."""
    m_run = tm.run_deterministic(machine, w, max_steps)
    in_halt = m_run.status in (tm.STATUS_ACCEPTED, tm.STATUS_REJECTED)
    n = build_halt_to_atm_machine(machine, w)
    n_run = tm.run_deterministic(n, x0, max_steps)
    in_a_tm = (n_run.status == tm.STATUS_ACCEPTED)
    return in_halt, in_a_tm, n_run.status


# ============================================================================
# ARC 15 REMEDIATION ADDITIONS (additive; everything above is unchanged).
#
# Mission 15.5 builds reductions as STRUCTURED objects with independent checks, in a fixed order, and a verdict that names the
# FIRST thing that is wrong: INVALID_DIRECTION, NONCOMPUTABLE_MAPPING, MEMBERSHIP_NOT_PRESERVED or VALID_REDUCTION.
# ============================================================================

from components.theory_of_computation import toc_arc15_machines as _am  # noqa: E402

INVALID_DIRECTION = "INVALID_DIRECTION"
NONCOMPUTABLE_MAPPING = "NONCOMPUTABLE_MAPPING"
MEMBERSHIP_NOT_PRESERVED = "MEMBERSHIP_NOT_PRESERVED"
VALID_REDUCTION = "VALID_REDUCTION"


@dataclass(frozen=True)
class Problem:
    key: str
    title: str
    instance_kind: str            # "string" | "machine_input"
    member: Callable              # ground-truth membership (computed independently of any mapping)
    known_undecidable: bool       # established earlier in the course (HALT) - never inferred from a reduction in this module


def _halt_member(inst) -> bool:
    key, w = inst
    from components.theory_of_computation import toc_diagonalization as _dg
    return _dg.halts_truth(key, w) == _dg.HALTS


PROBLEMS: dict = {
    "EVEN_LEN": Problem("EVEN_LEN", "EVEN_LEN: is the length of w even?", "string", lambda w: len(w) % 2 == 0, False),
    "ENDS_0": Problem("ENDS_0", "ENDS_0: does w end with 0?", "string", lambda w: w.endswith("0"), False),
    "STARTS_0": Problem("STARTS_0", "STARTS_0: does w start with 0?", "string", lambda w: w.startswith("0"), False),
    "HALT_PROBE": Problem("HALT_PROBE", "HALT: does machine M halt on input w?", "machine_input", _halt_member, True),
}


@dataclass(frozen=True)
class Mapping:
    key: str
    description: str
    source: str
    target: str
    apply: Callable | None        # None for a mapping that cannot be written as a computation
    computable: bool              # decided by the mapping's STRUCTURE (does it need an answer nobody can compute?), not by luck
    why: str


def _oracle_map(inst):            # "look the answer up": possible only with an oracle for HALT
    return "0" if _halt_member(inst) else "1"


MAPPINGS: dict = {
    "parity_to_last": Mapping("parity_to_last", "output 0 if |w| is even, otherwise 1", "EVEN_LEN", "ENDS_0",
                              lambda w: "0" if len(w) % 2 == 0 else "1", True, "one pass over w: count the symbols"),
    "append_zero": Mapping("append_zero", "output w followed by 0", "EVEN_LEN", "ENDS_0",
                           lambda w: w + "0", True, "copy w and add a symbol"),
    "reverse": Mapping("reverse", "output w reversed", "ENDS_0", "STARTS_0",
                       lambda w: w[::-1], True, "copy w backwards"),
    "ask_halt_oracle": Mapping("ask_halt_oracle", "output 0 if M halts on w, otherwise 1", "HALT_PROBE", "ENDS_0",
                               _oracle_map, False, "to produce its output the mapping must already know whether M halts on w: computing it would decide HALT"),
}


@dataclass(frozen=True)
class ReductionVerdict:
    status: str
    first_problem: str
    direction_ok: bool
    computable_ok: bool | None      # None: not evaluated (an earlier check already failed)
    membership_ok: bool | None
    counterexample: object | None       # an instance x where [x in A] != [f(x) in B]
    checked: int


def sample_instances(problem_key: str) -> list:
    p = PROBLEMS[problem_key]
    if p.instance_kind == "string":
        return _am.all_strings(5)
    from components.theory_of_computation import toc_diagonalization as _dg
    return list(_dg.PROBE_SUITE)


def evaluate_reduction(mapping_key: str, claim_source: str, claim_target: str, conclusion: str) -> ReductionVerdict:
    """`claim_source <=m claim_target` is the reduction the learner asserts using `mapping_key`; `conclusion` is 'target_undecidable',
    'source_undecidable' or 'target_decidable'. The verdict reports the FIRST failing check in this fixed order:
    direction -> computability -> membership preservation."""
    m = MAPPINGS[mapping_key]
    src, tgt = PROBLEMS[claim_source], PROBLEMS[claim_target]
    if (m.source, m.target) != (claim_source, claim_target):
        return ReductionVerdict(INVALID_DIRECTION, "the mapping does not run from the claimed source to the claimed target", False, None, None, None, 0)
    if conclusion == "target_undecidable" and not src.known_undecidable:
        return ReductionVerdict(INVALID_DIRECTION, f"{claim_source} is not known to be undecidable, so a reduction FROM it says nothing about {claim_target}", False, None, None, None, 0)
    if conclusion == "source_undecidable":
        return ReductionVerdict(INVALID_DIRECTION, "a reduction from A to B never shows that A is hard; hardness is carried FROM A TO B", False, None, None, None, 0)
    if not m.computable:
        return ReductionVerdict(NONCOMPUTABLE_MAPPING, m.why, True, False, None, None, 0)
    instances = sample_instances(claim_source)
    for x in instances:
        if bool(src.member(x)) != bool(tgt.member(m.apply(x))):
            return ReductionVerdict(MEMBERSHIP_NOT_PRESERVED, "some x is in A but f(x) is not in B (or the reverse)", True, True, False, x, len(instances))
    return ReductionVerdict(VALID_REDUCTION, "direction, computability and membership are all in order", True, True, True, None, len(instances))


def compose_mappings(first_key: str, second_key: str) -> Mapping:
    """g after f: valid only when first.target == second.source. The composite is computable iff BOTH are."""
    f, g = MAPPINGS[first_key], MAPPINGS[second_key]
    if f.target != g.source:
        raise ValueError(f"cannot compose: {first_key} ends in {f.target} but {second_key} starts from {g.source}")
    both = f.computable and g.computable
    return Mapping(f"{first_key}+{second_key}", f"first {f.description}; then {g.description}", f.source, g.target,
                   (lambda x, f=f, g=g: g.apply(f.apply(x))) if both else None, both,
                   "the composition of two computable mappings is computable" if both else "one of the two mappings is not computable")


def halt_reduction_table(cases: list, max_steps: int = 600) -> list:
    """HALT <=m A_TM on real machines: for each (machine key, w) build N and run it on a fixed input; compare with M's real behavior
    taken from the machine's construction (loops or not), not from the same bounded run."""
    rows = []
    for key, w in cases:
        machine = _am.machine(key)
        truth_halts = _halt_member((key, w))
        n = build_halt_to_atm_machine(machine, w)
        run = tm.run_deterministic(n, "0", max_steps)
        in_atm = run.status == tm.STATUS_ACCEPTED
        rows.append({"machine": key, "input": w, "halts": truth_halts, "n_status": run.status, "n_accepts": in_atm,
                     "agree": (truth_halts == in_atm) if run.status != tm.STATUS_TRUNCATED else (not truth_halts)})
    return rows


# ---- further toy mappings used by the Build-the-Reduction workshop (Mission 15.5 stage 4) and one composite
MAPPINGS["identity"] = Mapping("identity", "output w unchanged", "EVEN_LEN", "ENDS_0", lambda w: w, True, "copy w")
MAPPINGS["constant_zero"] = Mapping("constant_zero", "always output 0", "EVEN_LEN", "ENDS_0", lambda w: "0", True, "write one symbol")
MAPPINGS["parity_to_last+reverse"] = compose_mappings("parity_to_last", "reverse")


def parity_mapping(even_output: str, odd_output: str) -> Mapping:
    """f(w) = even_output if |w| is even, odd_output otherwise (each a single symbol). A valid EVEN_LEN <=m ENDS_0 reduction exactly
    when even_output == '0' and odd_output == '1'; the workshop lets the learner REPAIR a wrong pair."""
    if even_output not in ("0", "1") or odd_output not in ("0", "1"):
        raise ValueError("outputs must be '0' or '1'")
    return Mapping(f"parity_{even_output}{odd_output}", f"output {even_output} if |w| is even, otherwise {odd_output}", "EVEN_LEN", "ENDS_0",
                   lambda w, e=even_output, o=odd_output: e if len(w) % 2 == 0 else o, True, "count the symbols")


def first_failure(mapping: Mapping) -> str | None:
    """The shortest string w with [w in source] != [f(w) in target], or None. Independent of `evaluate_reduction`."""
    src, tgt = PROBLEMS[mapping.source], PROBLEMS[mapping.target]
    for w in _am.all_strings(6):
        if bool(src.member(w)) != bool(tgt.member(mapping.apply(w))):
            return w
    return None


PROBLEM_STATUS = {"HALT": "known undecidable (Mission 15.4)", "A_TM": "not yet classified", "EVEN_LEN": "decidable", "ENDS_0": "decidable"}
