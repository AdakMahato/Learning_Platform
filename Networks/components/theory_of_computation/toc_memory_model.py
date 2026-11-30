"""Theory of Computation - Arc 2 model layer ("Remembering Just Enough").

Pure Python: semantic memory machines (hand-designed reference models for
each Arc 2 case) plus the "does a continuation distinguish two histories"
helper, which is nothing more than a direct reuse of Arc 1's own
evaluate_rule - Arc 2 deliberately does not build a second, independent
notion of language membership.

A MemoryMachine here is intentionally NOT a formal DFA object: it has no
tuple (Q, Sigma, delta, q0, F) presentation and no transition-function
notation. It exists purely to (a) drive the semantic "memory card"
execution trace shown to the learner, and (b) let this module
independently verify, in tests, that the hand-designed semantic states
this arc teaches are behaviorally identical to the Arc 1 rule they
summarize - never assumed, always checked.

No eval()/exec() - every transition is an explicit dict lookup.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from components.theory_of_computation import toc_model as m


@dataclass(frozen=True)
class MemoryState:
    name: str
    meaning: str


@dataclass(frozen=True)
class MemoryMachine:
    case_id: str
    states: tuple[MemoryState, ...]
    start: str
    transition: dict[tuple[str, str], str]
    accept: frozenset[str]

    def state_names(self) -> list[str]:
        return [s.name for s in self.states]

    def meaning_of(self, state_name: str) -> str:
        for s in self.states:
            if s.name == state_name:
                return s.meaning
        raise ValueError(f"Unknown state: {state_name!r}")

    def step(self, state: str, symbol: str) -> str:
        try:
            return self.transition[(state, symbol)]
        except KeyError:
            raise ValueError(f"No transition defined for state={state!r}, symbol={symbol!r}")

    def state_after(self, w: str) -> str:
        s = self.start
        for ch in w:
            s = self.step(s, ch)
        return s

    def accepts(self, w: str) -> bool:
        return self.state_after(w) in self.accept

    def run_trace(self, w: str) -> list[dict[str, Any]]:
        """One entry per step, including a synthetic "step 0" (before any
        symbol is read) so the initial state is always visible."""
        trace = [{"position": 0, "symbol": None, "prev_state": None, "next_state": self.start}]
        s = self.start
        for i, ch in enumerate(w, start=1):
            prev = s
            s = self.step(prev, ch)
            trace.append({"position": i, "symbol": ch, "prev_state": prev, "next_state": s})
        return trace


def continuation_distinguishes(history_a: str, history_b: str, continuation: str, rule: m.Rule) -> bool:
    """Whether appending `continuation` to both histories produces a
    different membership verdict under `rule` - the entire "future
    distinguishes histories" idea, expressed with zero new machinery by
    reusing Arc 1's own evaluate_rule directly."""
    return m.evaluate_rule(history_a + continuation, rule) != m.evaluate_rule(history_b + continuation, rule)


# --- Reference memory machines ---------------------------------------------
#
# case_a and case_b/case_c below reuse the EXACT SAME case_id as the
# Arc 1 LanguageCase objects in toc_model.py - the Case File entries these
# point at are the SAME persistent records the learner already built in
# Arc 1, now extended with memory-design fields (see case_file.py).

MACHINE_EVEN_ODD = MemoryMachine(
    case_id="case_a",
    states=(
        MemoryState("EVEN", "An even number of 1s have been seen so far."),
        MemoryState("ODD", "An odd number of 1s have been seen so far."),
    ),
    start="EVEN",
    transition={
        ("EVEN", "0"): "EVEN", ("EVEN", "1"): "ODD",
        ("ODD", "0"): "ODD", ("ODD", "1"): "EVEN",
    },
    accept=frozenset({"EVEN"}),
)

# A brand-new case introduced fresh in Arc 2 (not an Arc 1 reuse).
DIV3_CASE = m.LanguageCase(
    id="case_div3", case_number="#005", title="Divisible by Three",
    alphabet=["0", "1"],
    hidden_rule=m.Rule(m.RULE_COUNT_DIVISIBLE_BY, {"symbol": "1", "n": 3}),
    specimens=["0", "1", "11", "111", "110", "1010", "111000", "11011"],
)

MACHINE_DIV3 = MemoryMachine(
    case_id="case_div3",
    states=(
        MemoryState("REMAINDER_0", "The number of 1s seen so far, divided by 3, leaves remainder 0."),
        MemoryState("REMAINDER_1", "The number of 1s seen so far, divided by 3, leaves remainder 1."),
        MemoryState("REMAINDER_2", "The number of 1s seen so far, divided by 3, leaves remainder 2."),
    ),
    start="REMAINDER_0",
    transition={
        ("REMAINDER_0", "0"): "REMAINDER_0", ("REMAINDER_0", "1"): "REMAINDER_1",
        ("REMAINDER_1", "0"): "REMAINDER_1", ("REMAINDER_1", "1"): "REMAINDER_2",
        ("REMAINDER_2", "0"): "REMAINDER_2", ("REMAINDER_2", "1"): "REMAINDER_0",
    },
    accept=frozenset({"REMAINDER_0"}),
)

MACHINE_EXACTLY_TWO = MemoryMachine(
    case_id="case_c",  # reuses Arc 1's CASE_C (exactly two a's)
    states=(
        MemoryState("ZERO", "Zero a's have been seen so far."),
        MemoryState("ONE", "Exactly one a has been seen so far."),
        MemoryState("TWO", "Exactly two a's have been seen so far."),
        MemoryState("MORE_THAN_TWO", "More than two a's have been seen so far - the exact count no longer matters."),
    ),
    start="ZERO",
    transition={
        ("ZERO", "a"): "ONE", ("ZERO", "b"): "ZERO",
        ("ONE", "a"): "TWO", ("ONE", "b"): "ONE",
        ("TWO", "a"): "MORE_THAN_TWO", ("TWO", "b"): "TWO",
        ("MORE_THAN_TWO", "a"): "MORE_THAN_TWO", ("MORE_THAN_TWO", "b"): "MORE_THAN_TWO",
    },
    accept=frozenset({"TWO"}),
)

# Deliberately BROKEN reference machine used only for the "too little
# memory" debugging experience (spec S27/S71) - ONE_PLUS conflates "one a"
# and "two a's", which a future "a" continuation exposes as insufficient.
BROKEN_MACHINE_ONE_PLUS = MemoryMachine(
    case_id="case_c",
    states=(
        MemoryState("ZERO", "Zero a's have been seen so far."),
        MemoryState("ONE_PLUS", "At least one a has been seen so far."),
    ),
    start="ZERO",
    transition={
        ("ZERO", "a"): "ONE_PLUS", ("ZERO", "b"): "ZERO",
        ("ONE_PLUS", "a"): "ONE_PLUS", ("ONE_PLUS", "b"): "ONE_PLUS",
    },
    accept=frozenset(),  # never used for acceptance - this machine exists only to be shown insufficient
)

MACHINE_STARTS_A_ENDS_B = MemoryMachine(
    case_id="case_b",  # reuses Arc 1's CASE_B (starts with a, ends with b)
    states=(
        MemoryState("START", "No symbols have been read yet."),
        MemoryState("A_A", "The first symbol was a; the most recent symbol was a."),
        MemoryState("A_B", "The first symbol was a; the most recent symbol was b."),
        MemoryState("B_A", "The first symbol was b; the most recent symbol was a."),
        MemoryState("B_B", "The first symbol was b; the most recent symbol was b."),
    ),
    start="START",
    transition={
        ("START", "a"): "A_A", ("START", "b"): "B_B",
        ("A_A", "a"): "A_A", ("A_A", "b"): "A_B",
        ("A_B", "a"): "A_A", ("A_B", "b"): "A_B",
        ("B_A", "a"): "B_A", ("B_A", "b"): "B_B",
        ("B_B", "a"): "B_A", ("B_B", "b"): "B_B",
    },
    accept=frozenset({"A_B"}),
)

# The Arc 2 capstone's unfamiliar case - never used earlier in the course.
ENDS01_CASE = m.LanguageCase(
    id="case_ends01", case_number="#006", title="The Final Two Symbols",
    alphabet=["0", "1"],
    hidden_rule=m.Rule(m.RULE_ENDS_WITH, {"suffix": "01"}),
    specimens=["01", "001", "101", "10", "11", "0", "1", "1101", "010"],
)

MACHINE_ENDS01 = MemoryMachine(
    case_id="case_ends01",
    # This is the genuinely minimal design - only 3 situations, not one per
    # possible "last two symbols" combination. Reasoning: for "ends with
    # 01" the only fact that ever matters for the future is whether the
    # MOST RECENT symbol was a 0 (a candidate to complete "01") - nothing
    # about the symbol before that ever changes what happens next, and
    # "no symbols read yet" behaves exactly like "most recent symbol was
    # 1" (in both cases, a single incoming 0 is what's being waited for).
    # Deliberately kept this minimal: Arc 2's own lesson is "just enough
    # memory," and the capstone reference model has to model that, not
    # contradict it with unnecessary states of its own.
    states=(
        MemoryState("WAITING", "The string does not currently end in 0 - seeing a 1 next would not complete the pattern."),
        MemoryState("SAW_ZERO", "The most recent symbol read was 0 - one more 1 would complete the pattern."),
        MemoryState("JUST_COMPLETED", "The last two symbols read were 0 then 1 - the string currently ends in 01."),
    ),
    start="WAITING",
    transition={
        ("WAITING", "0"): "SAW_ZERO", ("WAITING", "1"): "WAITING",
        ("SAW_ZERO", "0"): "SAW_ZERO", ("SAW_ZERO", "1"): "JUST_COMPLETED",
        ("JUST_COMPLETED", "0"): "SAW_ZERO", ("JUST_COMPLETED", "1"): "WAITING",
    },
    accept=frozenset({"JUST_COMPLETED"}),
)

ALL_MACHINES: dict[str, MemoryMachine] = {
    mch.case_id: mch for mch in (MACHINE_EVEN_ODD, MACHINE_DIV3, MACHINE_EXACTLY_TWO, MACHINE_STARTS_A_ENDS_B, MACHINE_ENDS01)
}

ALL_MEMORY_CASES: dict[str, m.LanguageCase] = {
    "case_a": m.CASE_A, "case_div3": DIV3_CASE, "case_c": m.CASE_C,
    "case_b": m.CASE_B, "case_ends01": ENDS01_CASE,
}
