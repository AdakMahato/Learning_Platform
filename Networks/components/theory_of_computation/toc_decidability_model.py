"""Theory of Computation - Arc 15 model layer, part 1 ("Can Any Program
Answer This?": deciders, recognizers, HALT, A_TM, and the complement
trap).

Reuses Arc 14's real `toc_tm_model` engine and `toc_tm_reference` machines
throughout - this module never re-implements TM execution; it only
INTERPRETS real `toc_tm_model.run_deterministic` results through the
decider/recognizer vocabulary.

FORMAL DEFINITIONS (spec S7):
  DECIDABLE: a language L is decidable if some TM D halts on every input,
    accepting exactly L.
  RECOGNIZABLE: a language L is recognizable if some TM R accepts every
    w in L (eventually), while on w not in L, R may reject OR run forever.

HALT vs A_TM (spec S37-39) - these are DIFFERENT languages and this module
keeps them operationally distinct:
  HALT = { <M, w> : M halts on w }              (accept OR reject counts)
  A_TM = { <M, w> : M accepts w }                (only accept counts)

Both are interpreted here directly against a real `toc_tm_model.TM` object
(never against a serialized <M,w> string) - Arc 15's own encoding stage
(Mission 15.7) is what actually round-trips a real `<M,w>` string through
`toc_tm_encoding`/`toc_tm_universal`; this module's recognizers operate on
the decoded machine object directly, which is the same semantic content.

HONESTY DISCIPLINE (spec S5/S6): a bounded simulation that has not halted
is reported as STILL_RUNNING, never "rejected," never "will never halt,"
and never itself treated as evidence of undecidability. Undecidability is
a claim about the NONEXISTENCE of any decider (established in Mission 15.4
via `toc_diagonalization`), never a consequence of one bounded run.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.theory_of_computation import toc_tm_model as tm

STATUS_ACCEPT = "ACCEPT"
STATUS_REJECT = "REJECT"
STATUS_STILL_RUNNING = "STILL RUNNING (execution limit reached)"


def _interpret(run: tm.DeterministicRunResult) -> str:
    if run.status == tm.STATUS_ACCEPTED:
        return STATUS_ACCEPT
    if run.status == tm.STATUS_REJECTED:
        return STATUS_REJECT
    return STATUS_STILL_RUNNING  # TRUNCATED or AMBIGUOUS - both are "no verdict yet, not a rejection"


# ============================================================================
# HALT and A_TM recognizers - real interpreters over a real decoded machine.
# ============================================================================


@dataclass(frozen=True)
class RecognizerVerdict:
    problem: str  # "HALT" | "A_TM"
    status: str  # STATUS_ACCEPT | STATUS_REJECT | STATUS_STILL_RUNNING
    explanation: str
    steps_observed: int


def recognize_halt(machine: tm.TM, w: str, max_steps: int = 500) -> RecognizerVerdict:
    """HALT = {<M,w> : M halts on w}. The recognizer: simulate M(w); if M
    halts at all (accept OR reject), ACCEPT <M,w>. If the bound is reached
    without M halting, this recognizer has produced no verdict yet - it
    may still accept on more steps, and the correct report is
    STATUS_STILL_RUNNING, never STATUS_REJECT (spec S38)."""
    run = tm.run_deterministic(machine, w, max_steps)
    steps = len(run.configurations) - 1
    if run.status in (tm.STATUS_ACCEPTED, tm.STATUS_REJECTED):
        return RecognizerVerdict("HALT", STATUS_ACCEPT,
                                  f"M halted on {w!r} after {steps} steps (as {run.status.lower()}), "
                                  f"so <M,w> ∈ HALT - the recognizer accepts.", steps)
    return RecognizerVerdict("HALT", STATUS_STILL_RUNNING,
                              f"M has not halted on {w!r} within {max_steps} steps. This is NOT evidence "
                              f"that <M,w> ∉ HALT - only that this recognizer has not yet accepted.", steps)


def recognize_a_tm(machine: tm.TM, w: str, max_steps: int = 500) -> RecognizerVerdict:
    """A_TM = {<M,w> : M accepts w}. The recognizer: simulate M(w); accept
    iff M accepts. If M explicitly rejects, this recognizer may also
    reject (spec S39 - this particular implementation choice is allowed,
    though the formal minimum definition only requires eventual accept on
    members). If M has not halted, no verdict - STILL_RUNNING, never
    REJECT."""
    run = tm.run_deterministic(machine, w, max_steps)
    steps = len(run.configurations) - 1
    if run.status == tm.STATUS_ACCEPTED:
        return RecognizerVerdict("A_TM", STATUS_ACCEPT, f"M accepted {w!r} after {steps} steps, so <M,w> ∈ A_TM.", steps)
    if run.status == tm.STATUS_REJECTED:
        return RecognizerVerdict("A_TM", STATUS_REJECT, f"M rejected {w!r} after {steps} steps, so <M,w> ∉ A_TM.", steps)
    return RecognizerVerdict("A_TM", STATUS_STILL_RUNNING,
                              f"M has not halted on {w!r} within {max_steps} steps - no verdict yet.", steps)


# ============================================================================
# Recognizer vs. decider classification - bounded, honest, evidence-only.
# ============================================================================


@dataclass(frozen=True)
class ClassificationResult:
    per_input: tuple[tuple[str, str], ...]  # (input, status)
    all_halted: bool
    label: str  # "BOUNDED OBSERVATION: behaves like a decider on these inputs"
                # or "BOUNDED OBSERVATION: at least one input did not halt within the bound"


def classify_over_inputs(machine: tm.TM, inputs: list[str], max_steps: int = 500) -> ClassificationResult:
    """Never claims a PROOF of decidability - only reports whether every
    tested input halted within the bound (spec S69's property-testing
    discipline: this is evidence a learner can gather, not a substitute
    for the formal definition, which requires ALL inputs, not a finite
    sample)."""
    per_input = []
    all_halted = True
    for w in inputs:
        run = tm.run_deterministic(machine, w, max_steps)
        status = _interpret(run)
        per_input.append((w, status))
        if status == STATUS_STILL_RUNNING:
            all_halted = False
    label = ("BOUNDED OBSERVATION: every tested input halted within the bound (consistent with, but not proof of, a decider)"
             if all_halted else
             "BOUNDED OBSERVATION: at least one tested input did not halt within the bound (this machine is not behaving as a decider here)")
    return ClassificationResult(tuple(per_input), all_halted, label)


# ============================================================================
# The complement trap (spec S12/§21 of Mission 15.2): naively swapping
# accept/reject state labels does NOT recognize the complement of a
# language whose recognizer loops (rather than explicitly rejects) on some
# non-members.
# ============================================================================


def naive_complement_swap(machine: tm.TM) -> tm.TM:
    """Returns a new TM identical to `machine` except accept_state and
    reject_state are swapped. This is the naive "just flip accept/reject"
    idea a learner might try - deliberately NOT smarter than that idea, so
    its failure on a genuine recognizer (one with a real non-halting
    branch) is real, not staged."""
    return tm.TM(
        states=list(machine.states),
        input_alphabet=list(machine.input_alphabet),
        tape_alphabet=list(machine.tape_alphabet),
        blank=machine.blank,
        start=machine.start,
        accept_state=machine.reject_state,
        reject_state=machine.accept_state,
        transitions=list(machine.transitions),
        meanings=dict(machine.meanings),
    )


@dataclass(frozen=True)
class ComplementTrapResult:
    member_input: str
    looping_input: str
    original_on_member: str
    swapped_on_member: str
    original_on_looping: str
    swapped_on_looping: str
    trap_demonstrated: bool
    explanation: str


def demonstrate_complement_trap(leaky_machine: tm.TM, member_input: str, looping_input: str,
                                 max_steps: int = 200) -> ComplementTrapResult:
    """`leaky_machine` must be a recognizer that ACCEPTS `member_input` and
    LOOPS FOREVER (never explicitly rejects) on `looping_input` - i.e. a
    genuine recognizer-but-not-decider. The naive swap correctly turns the
    member's ACCEPT into a REJECT (consistent - a member is not in the
    complement), but on the looping input it is STILL STILL_RUNNING after
    the swap, because swapping labels cannot convert "never reaches
    reject_state" into "halts." The complement is therefore NOT correctly
    recognized by the swap on that input - the trap is demonstrated by a
    real divergence, not an assertion."""
    swapped = naive_complement_swap(leaky_machine)
    orig_member = _interpret(tm.run_deterministic(leaky_machine, member_input, max_steps))
    swap_member = _interpret(tm.run_deterministic(swapped, member_input, max_steps))
    orig_loop = _interpret(tm.run_deterministic(leaky_machine, looping_input, max_steps))
    swap_loop = _interpret(tm.run_deterministic(swapped, looping_input, max_steps))
    trap = (orig_loop == STATUS_STILL_RUNNING and swap_loop == STATUS_STILL_RUNNING)
    explanation = (
        f"On the member {member_input!r}: original {orig_member} -> swapped {swap_member} (correctly flips). "
        f"On {looping_input!r}, which the original recognizer never explicitly rejects (it loops): "
        f"original {orig_loop} -> swapped {swap_loop}. Swapping labels cannot turn a genuine infinite "
        f"loop into a halt, so the swapped machine still fails to accept this true complement member."
        if trap else
        "This particular pair of inputs did not demonstrate the trap - the looping input must be one the "
        "original recognizer truly never halts on."
    )
    return ComplementTrapResult(member_input, looping_input, orig_member, swap_member, orig_loop, swap_loop, trap, explanation)


# ============================================================================
# ARC 15 REMEDIATION ADDITIONS (additive; every function above is unchanged).
#
# Missions 15.1 / 15.2 need the learner to BUILD a decision machine, to test the "just wait longer" strategy
# and to see the difference between a bounded observation and a proof. Everything below drives the same
# frozen `toc_tm_model` engine.
# ============================================================================

from components.theory_of_computation import toc_arc15_machines as _am  # noqa: E402

ENDING_ACCEPT = _am.STATUS_ACCEPT
ENDING_REJECT = _am.STATUS_REJECT
ENDING_NO_HALT = _am.STATUS_NO_HALT        # "NO HALT OBSERVED": a statement about the bound, never a proof


@dataclass(frozen=True)
class Observation:
    ending: str                 # ENDING_ACCEPT | ENDING_REJECT | ENDING_NO_HALT
    steps: int
    bound: int
    evidence_label: str         # always says what kind of statement this is


def observe(machine: tm.TM, w: str, bound: int = 60) -> Observation:
    ending, steps = _am.observe(machine, w, bound)
    label = ("a verdict: the machine reached its accept state" if ending == ENDING_ACCEPT else
             "a verdict: the machine halted without accepting" if ending == ENDING_REJECT else
             f"BOUNDED OBSERVATION: it had not halted after {steps} steps - this says nothing about step {steps + 1}")
    return Observation(ending, steps, bound, label)


# ---------------------------------------------------------------------------------------------------- the "just wait longer" strategy
def strategy_answer(machine: tm.TM, w: str, n_steps: int) -> str:
    """'Run for N steps. If it has not accepted by then, answer NO.' Returns YES if the machine accepted within N steps, else NO."""
    ending, _ = _am.observe(machine, w, n_steps)
    return "YES" if ending == ENDING_ACCEPT else "NO"


def find_strategy_counterexample(machine: tm.TM, language, n_steps: int, max_len: int = 12) -> str | None:
    """The shortest input on which the N-step strategy disagrees with the true language (`language` is the language the machine
    accepts, by construction). Returns None if the strategy is right on every input up to `max_len`."""
    # every string up to length 8, plus the long single-pattern families 0^k, 1^k, 0^k1 (exhaustive search over long strings is exponential)
    candidates = set(_am.all_strings(min(max_len, 8)))
    for k in range(max_len + 1):
        candidates.update(("0" * k, "1" * k, "0" * k + "1", "1" * k + "0"))
    for w in sorted(candidates, key=lambda s: (len(s), s)):
        truth = "YES" if language(w) else "NO"
        if strategy_answer(machine, w, n_steps) != truth:
            return w
    return None


# ---------------------------------------------------------------------------------------------------- non-halting: observation vs. a real argument
@dataclass(frozen=True)
class LoopProof:
    proved: bool
    first_step: int | None
    repeat_step: int | None
    reason: str


def loop_proof(machine: tm.TM, w: str, bound: int = 400) -> LoopProof:
    """A genuine argument that a run NEVER halts: a configuration recurs with no LEFT move in between. The head position is
    ignored once the head is past every written cell (the blank tail looks the same wherever the head is). proved=False means
    only that no such repetition was found - NOT that the machine halts or that it loops."""
    config = tm.start_configuration(machine, w)
    seen: dict[tuple, int] = {}
    moves: list[str] = []
    for step in range(bound):
        cells = config.tape.cells
        hi = config.tape.bounds()[1]
        beyond = (config.head > hi) if cells else (config.head > 0)
        sig = (config.state, tuple(sorted(cells.items())), "BEYOND" if beyond else config.head)
        if sig in seen and tm.LEFT not in moves[seen[sig]:]:
            return LoopProof(True, seen[sig], step, f"the configuration at step {seen[sig]} recurs at step {step} and the head never moved left in between, so the run repeats forever")
        seen.setdefault(sig, step)
        result = tm.step_once(machine, config)
        if result.status != "stepped":
            return LoopProof(False, None, None, "the machine halted on this input")
        moves.append(result.transition.direction)
        config = result.configuration
    return LoopProof(False, None, None, f"no repeated configuration within {bound} steps: this is a bounded observation, not a conclusion")


# ---------------------------------------------------------------------------------------------------- the decider workshop: a REAL machine built from chosen rules
SYMBOLS = ("0", "1", tm.DEFAULT_BLANK)
ACTIONS = ("ACCEPT", "REJECT", "GO_Q0", "GO_Q1", "STAY")
ACTION_TEXT = {"ACCEPT": "accept (halt, yes)", "REJECT": "reject (halt, no)", "GO_Q0": "move right, go to q0", "GO_Q1": "move right, go to q1", "STAY": "stay: same state, same cell"}


@dataclass(frozen=True)
class WorkshopLanguage:
    key: str
    label: str
    predicate: object
    states: tuple[str, ...]
    solution: dict            # one correct rule table (never shown to the learner)


_B = tm.DEFAULT_BLANK
WORKSHOP: dict[str, WorkshopLanguage] = {
    "starts_with_1": WorkshopLanguage("starts_with_1", "w starts with a 1", lambda w: w.startswith("1"), ("q0",),
                                      {("q0", "1"): "ACCEPT", ("q0", "0"): "REJECT", ("q0", _B): "REJECT"}),
    "contains_1": WorkshopLanguage("contains_1", "w contains a 1", lambda w: "1" in w, ("q0",),
                                   {("q0", "0"): "GO_Q0", ("q0", "1"): "ACCEPT", ("q0", _B): "REJECT"}),
    "even_length": WorkshopLanguage("even_length", "w has even length", lambda w: len(w) % 2 == 0, ("q0", "q1"),
                                    {("q0", "0"): "GO_Q1", ("q0", "1"): "GO_Q1", ("q0", _B): "ACCEPT",
                                     ("q1", "0"): "GO_Q0", ("q1", "1"): "GO_Q0", ("q1", _B): "REJECT"}),
    "ends_with_1": WorkshopLanguage("ends_with_1", "w ends with a 1", lambda w: w.endswith("1"), ("q0", "q1"),
                                    {("q0", "0"): "GO_Q0", ("q0", "1"): "GO_Q1", ("q0", _B): "REJECT",
                                     ("q1", "0"): "GO_Q0", ("q1", "1"): "GO_Q1", ("q1", _B): "ACCEPT"}),
}


def cells_of(language_key: str) -> list[tuple[str, str]]:
    return [(s, a) for s in WORKSHOP[language_key].states for a in SYMBOLS]


def build_rule_machine(language_key: str, rules: dict) -> tm.TM:
    """A real TM from a rule table. Every move writes the symbol it read (workshop machines never change the tape). A missing
    cell gets no transition, so the course's implicit-reject convention applies."""
    states = list(WORKSHOP[language_key].states) + ["q_acc", "q_rej"]
    transitions = []
    for (state, sym), action in rules.items():
        if action == "ACCEPT":
            transitions.append(tm.TMTransition(state, sym, sym, tm.STAY, "q_acc"))
        elif action == "REJECT":
            transitions.append(tm.TMTransition(state, sym, sym, tm.STAY, "q_rej"))
        elif action == "GO_Q0":
            transitions.append(tm.TMTransition(state, sym, sym, tm.RIGHT, "q0"))
        elif action == "GO_Q1":
            transitions.append(tm.TMTransition(state, sym, sym, tm.RIGHT, "q1"))
        elif action == "STAY":
            transitions.append(tm.TMTransition(state, sym, sym, tm.STAY, state))
        else:
            raise ValueError(f"unknown action {action!r}; expected one of {ACTIONS}")
    return tm.TM(states=states, input_alphabet=["0", "1"], tape_alphabet=["0", "1", _B], blank=_B, start="q0", accept_state="q_acc", reject_state="q_rej", transitions=transitions)


def static_totality(language_key: str, rules: dict) -> tuple[bool, str]:
    """EXACT totality analysis for the workshop's machine class (right moves, STAY, halting, no writes). The machine halts on
    EVERY input iff no reachable (state, symbol) cell is a STAY and no chain of reachable blank-cell moves cycles. Reachable cells
    are computed over all inputs, so this is a statement about all inputs, not a bounded observation."""
    states = WORKSHOP[language_key].states
    reach: set = set()
    work = [(states[0], a) for a in SYMBOLS]
    while work:
        cell = work.pop()
        if cell in reach:
            continue
        reach.add(cell)
        s, a = cell
        act = rules.get((s, a))
        if act in ("GO_Q0", "GO_Q1"):
            nxt = "q0" if act == "GO_Q0" else "q1"
            if nxt not in states:
                continue
            work.extend((nxt, b) for b in ((_B,) if a == _B else SYMBOLS))
    for (s, a) in sorted(reach):
        if rules.get((s, a)) == "STAY":
            return False, f"in state {s} reading {a!r} the machine stays on the same cell in the same state: if an input ever reaches it, the run never ends"
    blank_next = {s: {"GO_Q0": "q0", "GO_Q1": "q1"}.get(rules.get((s, _B))) for s in states}
    for s, a in reach:
        if a != _B:
            continue
        seen, cur = set(), s
        while cur is not None and cur not in seen:
            seen.add(cur)
            cur = blank_next.get(cur)
        if cur is not None:
            return False, f"past the end of the input the machine keeps moving right through blank cells (state {cur} reading a blank leads back to itself): on such an input it never halts"
    return True, "every reachable cell either halts or moves the head right, and past the end of the input every chain of blank cells ends in a halt: the machine halts on every input"


@dataclass(frozen=True)
class WorkshopReport:
    language_key: str
    machine: tm.TM
    complete: bool                         # every cell has an action
    total: bool                            # static: halts on every input
    total_reason: str
    tested: int
    wrong_members: tuple                   # members the machine does not accept (bounded)
    wrong_nonmembers: tuple                # nonmembers it accepts
    no_halt_inputs: tuple                  # inputs with no halt observed within the bound
    decider: bool                          # complete AND total AND no wrong answer on any tested input
    summary: str


def _show(w: str) -> str:
    return "the empty input" if w == "" else repr(w)


def check_rule_machine(language_key: str, rules: dict, max_len: int = 8, bound: int = 200) -> WorkshopReport:
    spec = WORKSHOP[language_key]
    valid = {c: a for c, a in rules.items() if a in ACTIONS}
    complete = all(c in valid for c in cells_of(language_key))
    machine = build_rule_machine(language_key, valid)
    total, why = static_totality(language_key, valid)
    wrong_m, wrong_n, no_halt = [], [], []
    inputs = _am.all_strings(max_len)
    for w in inputs:
        ending, _ = _am.observe(machine, w, bound)
        member = bool(spec.predicate(w))
        if ending == ENDING_NO_HALT:
            no_halt.append(w)
        elif member and ending != ENDING_ACCEPT:
            wrong_m.append(w)
        elif not member and ending == ENDING_ACCEPT:
            wrong_n.append(w)
    decider = complete and total and not wrong_m and not wrong_n and not no_halt
    parts = []
    if not complete:
        parts.append("some cell of the rule table has no action yet")
    if no_halt:
        parts.append(f"on {len(no_halt)} tested input(s) the machine had not halted within {bound} steps (for example {_show(no_halt[0])})")
    if wrong_m:
        parts.append(f"{len(wrong_m)} member(s) were not accepted (for example {_show(wrong_m[0])})")
    if wrong_n:
        parts.append(f"{len(wrong_n)} nonmember(s) were accepted (for example {_show(wrong_n[0])})")
    summary = (f"every string up to length {max_len} gets the right verdict, and the machine halts on every input" if decider
               else "; ".join(parts) or "no tested input shows a problem, but the table is not yet a verified decider")
    return WorkshopReport(language_key, machine, complete, total, why, len(inputs), tuple(wrong_m), tuple(wrong_n), tuple(no_halt), decider, summary)


# ---------------------------------------------------------------------------------------------------- comparing candidate machines for ONE language, on the same inputs
@dataclass(frozen=True)
class CandidateRow:
    key: str
    members_accepted: int
    members_total: int
    nonmembers_rejected: int
    nonmembers_total: int
    nonmembers_accepted: int
    no_halt: int
    tested: int
    decider_by_construction: bool       # ground truth from the machine's construction, never inferred from the sample


def candidate_row(key: str, language, inputs: list, bound: int = 120) -> CandidateRow:
    machine = _am.machine(key)
    fact = _am.MACHINE_FACTS[key]
    ma = mt = nr = nt = na = nh = 0
    for w in inputs:
        ending, _ = _am.observe(machine, w, bound)
        if language(w):
            mt += 1
            ma += ending == ENDING_ACCEPT
        else:
            nt += 1
            nr += ending == ENDING_REJECT
            na += ending == ENDING_ACCEPT
        nh += ending == ENDING_NO_HALT
    return CandidateRow(key, ma, mt, nr, nt, na, nh, len(inputs), fact.is_decider)
