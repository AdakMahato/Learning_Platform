"""Arc 5's Mealy-machine model: finite-state behavior that produces output
associated with the TRANSITION, not the state (spec S34-38) - genuinely
different timing from Moore, not merely a relabeling. Pure model layer.

The fact `run_trace` encodes directly, symmetric to toc_moore_model's own
central fact: a Mealy machine produces NO output before the first input
symbol is consumed (spec S38/S91.19 misconception "output exists before
the first input transition"). Step 0 has `output=None` - there is
nothing to report yet, because no transition has fired yet.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Mealy:
    states: list[str]
    input_alphabet: list[str]
    output_alphabet: list[str]
    transitions: dict[tuple[str, str], str]
    transition_output: dict[tuple[str, str], str]
    start: str
    meanings: dict[str, str] = field(default_factory=dict)

    def formal_label(self, state: str) -> str:
        return f"q{self.states.index(state)}" if state in self.states else state


def is_valid_structure(mealy: Mealy) -> tuple[bool, list[str]]:
    problems = []
    state_set = set(mealy.states)
    if mealy.start not in state_set:
        problems.append(f"Start state `{mealy.start}` is not one of the declared states.")
    for s in mealy.states:
        for a in mealy.input_alphabet:
            if (s, a) not in mealy.transitions:
                problems.append(f"State `{s}` has no transition on `{a}` - a Mealy machine used for execution needs a complete transition function.")
            elif mealy.transitions[(s, a)] not in state_set:
                problems.append(f"`{s}` + `{a}` goes to `{mealy.transitions[(s, a)]}`, which is not a declared state.")
            if (s, a) not in mealy.transition_output:
                problems.append(f"`{s}` + `{a}` has no output assigned - every Mealy transition needs exactly one.")
            elif mealy.transition_output[(s, a)] not in mealy.output_alphabet:
                problems.append(f"`{s}` + `{a}`'s output `{mealy.transition_output[(s, a)]}` is not in the declared output alphabet.")
    return not problems, problems


def run_trace(mealy: Mealy, w: str) -> list[dict[str, Any]]:
    """Step 0 has output=None - no transition has fired yet, so there is
    genuinely nothing to report (spec S36's synchronized view: "output
    should appear at the same moment as the consumed transition")."""
    state = mealy.start
    trace = [{"position": 0, "symbol_read": None, "state": state, "output": None}]
    for i, c in enumerate(w):
        out = mealy.transition_output[(state, c)]
        state = mealy.transitions[(state, c)]
        trace.append({"position": i + 1, "symbol_read": c, "state": state, "output": out})
    return trace


def output_sequence(trace: list[dict[str, Any]]) -> list[str]:
    """Length = len(w), never len(w) + 1 - no pre-input entry (spec S38's
    "output sequence lengths may differ" between Moore and Mealy under the
    natural convention)."""
    return [step["output"] for step in trace if step["output"] is not None]
