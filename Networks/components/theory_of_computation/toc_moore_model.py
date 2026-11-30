"""Arc 5's Moore-machine model: finite-state behavior that PRODUCES OUTPUT
associated with STATE (spec S28-32) - a genuinely different kind of object
from a language-recognizing DFA/NFA, not "a DFA that also has labels"
(spec S4). Pure model layer, no Streamlit.

The single most important, easiest-to-get-wrong fact this module encodes
directly in `run_trace`: a Moore machine already has an output the moment
it starts, before any input symbol is read (spec S31/S91.16 misconception
"there is no initial output"). `run_trace`'s first step always has
`symbol_read=None` and a real `output` value - this is not an edge case
to remember to handle, it is the first line of the trace.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Moore:
    states: list[str]
    input_alphabet: list[str]
    output_alphabet: list[str]
    transitions: dict[tuple[str, str], str]
    state_output: dict[str, str]
    start: str
    meanings: dict[str, str] = field(default_factory=dict)

    def formal_label(self, state: str) -> str:
        return f"q{self.states.index(state)}" if state in self.states else state


class MooreExecutionError(Exception):
    pass


def is_valid_structure(moore: Moore) -> tuple[bool, list[str]]:
    problems = []
    state_set = set(moore.states)
    if moore.start not in state_set:
        problems.append(f"Start state `{moore.start}` is not one of the declared states.")
    for s in moore.states:
        if s not in moore.state_output:
            problems.append(f"State `{s}` has no output assigned - every Moore state needs exactly one.")
        elif moore.state_output[s] not in moore.output_alphabet:
            problems.append(f"State `{s}`'s output `{moore.state_output[s]}` is not in the declared output alphabet.")
    for s in moore.states:
        for a in moore.input_alphabet:
            if (s, a) not in moore.transitions:
                problems.append(f"State `{s}` has no transition on `{a}` - a Moore machine used for execution needs a complete transition function.")
            elif moore.transitions[(s, a)] not in state_set:
                problems.append(f"`{s}` + `{a}` goes to `{moore.transitions[(s, a)]}`, which is not a declared state.")
    return not problems, problems


def run_trace(moore: Moore, w: str) -> list[dict[str, Any]]:
    """The full input/state/output timeline (spec S31's worked example).
    Step 0 always exists with symbol_read=None - the machine's output
    BEFORE any input is consumed. Precomputed in full (never
    recomputed step-by-step), matching the platform's String Conveyor
    convention (spec S21/CLAUDE.md's "never make continuous animation a
    correctness dependency")."""
    state = moore.start
    trace = [{"position": 0, "symbol_read": None, "state": state, "output": moore.state_output[state]}]
    for i, c in enumerate(w):
        state = moore.transitions[(state, c)]
        trace.append({"position": i + 1, "symbol_read": c, "state": state, "output": moore.state_output[state]})
    return trace


def output_sequence(trace: list[dict[str, Any]]) -> list[str]:
    """Includes the initial (position-0) output - length = len(w) + 1,
    never just len(w) (spec S30's "output sequence naturally includes the
    initial output... do not hide this")."""
    return [step["output"] for step in trace]


# --- Reference machine: binary parity output (spec S27-33's own example) ---
# "output 1 when the number of 1s seen so far is odd, otherwise 0."

MOORE_PARITY = Moore(
    states=["EVEN", "ODD"],
    input_alphabet=["0", "1"],
    output_alphabet=["0", "1"],
    transitions={
        ("EVEN", "0"): "EVEN", ("EVEN", "1"): "ODD",
        ("ODD", "0"): "ODD", ("ODD", "1"): "EVEN",
    },
    state_output={"EVEN": "0", "ODD": "1"},
    start="EVEN",
    meanings={"EVEN": "an even number of 1s seen so far (output 0)", "ODD": "an odd number of 1s seen so far (output 1)"},
)
