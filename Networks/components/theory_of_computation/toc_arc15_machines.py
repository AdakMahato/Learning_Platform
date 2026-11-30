"""Theory of Computation - Arc 15 machine library.

Small, REAL `toc_tm_model.TM` machines used by Arc 15's labs. Each one is a genuine machine executed by the
frozen Arc 14 engine; nothing here is a description of a machine that is never built. They are kept in
their own module (rather than added to the Arc 14 `toc_tm_reference`) so no frozen module changes.

Every machine carries its GROUND-TRUTH behavior as data (`MachineFact`): the language it accepts and what
it does on inputs it does not accept. That ground truth is established by the construction (each machine
is a few transitions, so the argument is short and written next to it), never read back from a bounded
simulation - a bounded simulation is evidence, and the lab separates the two.

THE MACHINES
  contains_one_decider     accepts w iff w contains a 1; REJECTS every other input   -> a decider
  find_one_recognizer      accepts w iff w contains a 1; on every other input it moves right forever
                           (it NEVER says no)                                         -> a recognizer only
  no_one_recognizer        accepts w iff w contains no 1; on any input with a 1 it STAYs on that cell
                           forever (it never says no)                                 -> a recognizer only
  scan_accept_ones         accepts 1^k after k+1 steps; rejects as soon as it sees a 0 -> a decider (slow accepts)
  starts_with_one          accepts w iff w starts with a 1; always halts            -> a (different) decider
  empty_loops_contains_one accepts w iff w contains a 1; loops forever ONLY on the empty input
  contains_11_decider      accepts w iff w contains the substring 11 (decider)
  only_zero_decider        accepts exactly the string 0 (decider; a finite language)
  accepts_first_one_else_loops
                           accepts w iff w starts with a 1; on every other input it moves right forever
"""

from __future__ import annotations

from dataclasses import dataclass

from components.theory_of_computation import toc_tm_model as tm

R, S, L = tm.RIGHT, tm.STAY, tm.LEFT
B = tm.DEFAULT_BLANK


def _machine(states: list[str], start: str, transitions: list[tuple[str, str, str, str, str]], *, accept: str = "q_acc", reject: str = "q_rej", meanings: dict[str, str] | None = None) -> tm.TM:
    return tm.TM(states=list(states), input_alphabet=["0", "1"], tape_alphabet=["0", "1", B], blank=B, start=start, accept_state=accept, reject_state=reject,
                 transitions=[tm.TMTransition(*t) for t in transitions], meanings=dict(meanings or {}))


def build_contains_one_decider() -> tm.TM:
    return _machine(["q0", "q_acc", "q_rej"], "q0", [("q0", "0", "0", R, "q0"), ("q0", "1", "1", S, "q_acc"), ("q0", B, B, S, "q_rej")],
                    meanings={"q0": "scanning right for a 1", "q_acc": "found a 1", "q_rej": "reached the end with no 1"})


def build_find_one_recognizer() -> tm.TM:
    return _machine(["q0", "q_acc", "q_rej"], "q0", [("q0", "0", "0", R, "q0"), ("q0", "1", "1", S, "q_acc"), ("q0", B, B, R, "q0")],
                    meanings={"q0": "scanning right, past the end if need be", "q_acc": "found a 1", "q_rej": "never entered"})


def build_no_one_recognizer() -> tm.TM:
    return _machine(["q0", "q_acc", "q_rej"], "q0", [("q0", "0", "0", R, "q0"), ("q0", B, B, S, "q_acc"), ("q0", "1", "1", S, "q0")],
                    meanings={"q0": "scanning right; stays put forever on a 1", "q_acc": "reached the end with no 1", "q_rej": "never entered"})


def build_scan_accept_ones() -> tm.TM:
    return _machine(["q0", "q_acc", "q_rej"], "q0", [("q0", "1", "1", R, "q0"), ("q0", B, B, S, "q_acc"), ("q0", "0", "0", S, "q_rej")],
                    meanings={"q0": "scanning right over 1s"})


def build_starts_with_one() -> tm.TM:
    return _machine(["q0", "q_acc", "q_rej"], "q0", [("q0", "1", "1", S, "q_acc"), ("q0", "0", "0", S, "q_rej"), ("q0", B, B, S, "q_rej")])


def build_empty_loops_contains_one() -> tm.TM:
    return _machine(["q0", "q1", "q_acc", "q_rej"], "q0", [("q0", "0", "0", R, "q1"), ("q0", "1", "1", S, "q_acc"), ("q0", B, B, R, "q0"),
                                                           ("q1", "0", "0", R, "q1"), ("q1", "1", "1", S, "q_acc"), ("q1", B, B, S, "q_rej")])


def build_contains_11_decider() -> tm.TM:
    return _machine(["q0", "q1", "q_acc", "q_rej"], "q0", [("q0", "0", "0", R, "q0"), ("q0", "1", "1", R, "q1"), ("q0", B, B, S, "q_rej"),
                                                           ("q1", "0", "0", R, "q0"), ("q1", "1", "1", S, "q_acc"), ("q1", B, B, S, "q_rej")])


def build_only_zero_decider() -> tm.TM:
    return _machine(["q0", "q1", "q_acc", "q_rej"], "q0", [("q0", "0", "0", R, "q1"), ("q0", "1", "1", S, "q_rej"), ("q0", B, B, S, "q_rej"),
                                                           ("q1", B, B, S, "q_acc"), ("q1", "0", "0", S, "q_rej"), ("q1", "1", "1", S, "q_rej")])


def build_reject_all() -> tm.TM:
    """Rejects every input at once (its language is empty)."""
    return _machine(["q0", "q_acc", "q_rej"], "q0", [("q0", "0", "0", S, "q_rej"), ("q0", "1", "1", S, "q_rej"), ("q0", B, B, S, "q_rej")])


def build_accepts_first_one_else_loops() -> tm.TM:
    """Accepts w iff w starts with 1; on every other input it moves right forever (a recognizer for 'starts with 1')."""
    return _machine(["q0", "q1", "q_acc", "q_rej"], "q0", [("q0", "1", "1", S, "q_acc"), ("q0", "0", "0", R, "q1"), ("q0", B, B, R, "q1"),
                                                           ("q1", "0", "0", R, "q1"), ("q1", "1", "1", R, "q1"), ("q1", B, B, R, "q1")])


# ---------------------------------------------------------------------------------------------------- ground truth
def is_contains_one(w: str) -> bool:
    return "1" in w


def is_no_one(w: str) -> bool:
    return "1" not in w


def is_all_ones(w: str) -> bool:
    return all(c == "1" for c in w)


def is_starts_with_one(w: str) -> bool:
    return w.startswith("1")


def is_contains_11(w: str) -> bool:
    return "11" in w


def is_only_zero(w: str) -> bool:
    return w == "0"


@dataclass(frozen=True)
class MachineFact:
    """What a machine DOES, established by its construction (not by a bounded run).
    `language` decides membership in the accepted language L(M);
    `behavior_off_language` is what happens on w not in L(M): 'rejects' (a verdict) | 'loops' (never halts)
    | 'mixed' (rejects on some, loops on others); `loops_on` is a predicate naming exactly the inputs that
    loop (None when it never loops)."""
    key: str
    title: str
    language_label: str
    language: object
    behavior_off_language: str
    loops_on: object | None
    is_decider: bool


MACHINES = {
    "contains_one_decider": build_contains_one_decider, "find_one_recognizer": build_find_one_recognizer, "no_one_recognizer": build_no_one_recognizer, "scan_accept_ones": build_scan_accept_ones,
    "starts_with_one": build_starts_with_one, "empty_loops_contains_one": build_empty_loops_contains_one, "contains_11_decider": build_contains_11_decider, "only_zero_decider": build_only_zero_decider,
    "accepts_first_one_else_loops": build_accepts_first_one_else_loops, "reject_all": build_reject_all,
}

MACHINE_FACTS: dict[str, MachineFact] = {
    "contains_one_decider": MachineFact("contains_one_decider", "Scan for a 1 (says yes or no)", "w contains a 1", is_contains_one, "rejects", None, True),
    "find_one_recognizer": MachineFact("find_one_recognizer", "Scan for a 1 (never says no)", "w contains a 1", is_contains_one, "loops", lambda w: "1" not in w, False),
    "no_one_recognizer": MachineFact("no_one_recognizer", "Check for the absence of a 1 (never says no)", "w contains no 1", is_no_one, "loops", lambda w: "1" in w, False),
    "scan_accept_ones": MachineFact("scan_accept_ones", "Scan a block of 1s", "w is a block of 1s (possibly empty)", is_all_ones, "rejects", None, True),
    "starts_with_one": MachineFact("starts_with_one", "Look at the first symbol only", "w starts with a 1", is_starts_with_one, "rejects", None, True),
    "empty_loops_contains_one": MachineFact("empty_loops_contains_one", "Scan for a 1 (stuck on the empty input)", "w contains a 1", is_contains_one, "mixed", lambda w: w == "", False),
    "contains_11_decider": MachineFact("contains_11_decider", "Look for two 1s in a row", "w contains 11", is_contains_11, "rejects", None, True),
    "only_zero_decider": MachineFact("only_zero_decider", "Accept the string 0 only", "w = 0", is_only_zero, "rejects", None, True),
    "reject_all": MachineFact("reject_all", "Reject everything", "no string (empty language)", lambda w: False, "rejects", None, True),
    "accepts_first_one_else_loops": MachineFact("accepts_first_one_else_loops", "First symbol 1, otherwise runs on forever", "w starts with a 1", is_starts_with_one, "loops", lambda w: not w.startswith("1"), False),
}


def machine(key: str) -> tm.TM:
    return MACHINES[key]()


def all_strings(max_len: int, alphabet: str = "01") -> list[str]:
    out = [""]
    frontier = [""]
    for _ in range(max_len):
        frontier = [w + c for w in frontier for c in alphabet]
        out += frontier
    return out


# ---------------------------------------------------------------------------------------------------- language-preserving rewrites (the same language, written differently)
def rename_states(m: tm.TM, mapping: dict[str, str]) -> tm.TM:
    def f(s: str) -> str:
        return mapping.get(s, s)
    return tm.TM(states=[f(s) for s in m.states], input_alphabet=list(m.input_alphabet), tape_alphabet=list(m.tape_alphabet), blank=m.blank, start=f(m.start), accept_state=f(m.accept_state),
                 reject_state=f(m.reject_state), transitions=[tm.TMTransition(f(t.from_state), t.read_symbol, t.write_symbol, t.direction, f(t.to_state)) for t in m.transitions],
                 meanings={f(k): v for k, v in m.meanings.items()})


def add_unreachable_states(m: tm.TM, count: int = 2) -> tm.TM:
    extra = [f"spare{i}" for i in range(1, count + 1)]
    return tm.TM(states=list(m.states) + extra, input_alphabet=list(m.input_alphabet), tape_alphabet=list(m.tape_alphabet), blank=m.blank, start=m.start, accept_state=m.accept_state,
                 reject_state=m.reject_state, transitions=list(m.transitions), meanings=dict(m.meanings))


def syntactic_summary(m: tm.TM) -> dict[str, object]:
    return {"states": len(m.states), "start_state": m.start, "transitions": len(m.transitions), "state_names": tuple(m.states)}


# ---------------------------------------------------------------------------------------------------- bounded behavior, labelled honestly
STATUS_ACCEPT = "ACCEPT"
STATUS_REJECT = "REJECT"
STATUS_NO_HALT = "NO HALT OBSERVED"


def observe(m: tm.TM, w: str, bound: int = 60) -> tuple[str, int]:
    """(ending, steps) of a bounded run. NO HALT OBSERVED is a statement about the bound, never a proof."""
    # run_deterministic(k) checks the state before each of k transitions, so a halt reached AFTER the k-th transition is only seen with k+1
    run = tm.run_deterministic(m, w, bound + 1)
    steps = min(len(run.configurations) - 1, bound)
    if run.status == tm.STATUS_ACCEPTED:
        return STATUS_ACCEPT, steps
    if run.status == tm.STATUS_REJECTED:
        return STATUS_REJECT, steps
    return STATUS_NO_HALT, steps
