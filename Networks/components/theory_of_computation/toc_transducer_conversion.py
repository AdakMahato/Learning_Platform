"""Arc 5's Moore <-> Mealy conversion (spec S39-41): small, controlled
examples only (spec S76: 2-6 states) - never a general arbitrary-size
conversion system. Pure model layer; the UI workbench (§204) only ever
calls these two functions and renders their results.

Both directions come with an explicit, honest timing note (spec S38-39:
never an unqualified "output sequences are identical" claim) rather than
silently producing a machine and letting the learner assume perfect
equivalence.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from components.theory_of_computation import toc_mealy_model as me, toc_moore_model as mo


@dataclass
class ConversionResult:
    moore: "mo.Moore | None"
    mealy: "me.Mealy | None"
    timing_note: str
    split_notes: list[str]


def moore_to_mealy(moore: "mo.Moore") -> ConversionResult:
    """Core idea (spec S39): if Moore state q has output x, every
    transition ENTERING q can carry output x on the Mealy side."""
    transitions = dict(moore.transitions)
    transition_output = {(s, a): moore.state_output[dest] for (s, a), dest in moore.transitions.items()}
    mealy = me.Mealy(
        states=list(moore.states), input_alphabet=list(moore.input_alphabet),
        output_alphabet=list(moore.output_alphabet), transitions=transitions,
        transition_output=transition_output, start=moore.start, meanings=dict(moore.meanings),
    )
    note = (
        f"The Moore machine's initial output (state `{moore.start}` already outputs "
        f"`{moore.state_output[moore.start]}` before any input is read) has no Mealy equivalent - "
        "a Mealy machine never produces output before the first input symbol is consumed. Under "
        "this conversion, the two machines' outputs agree symbol-for-symbol from the first input "
        "onward, but the Moore output sequence has one extra (initial) entry the Mealy sequence "
        "does not."
    )
    return ConversionResult(moore=None, mealy=mealy, timing_note=note, split_notes=[])


def mealy_to_moore(mealy: "me.Mealy") -> ConversionResult:
    """Core idea (spec S40): a Moore state has exactly ONE output. If a
    Mealy state is entered by transitions requiring different outputs, it
    must be split into one Moore state per distinct required output."""
    incoming_outputs: dict[str, set[str]] = defaultdict(set)
    for (s, a), dest in mealy.transitions.items():
        incoming_outputs[dest].add(mealy.transition_output[(s, a)])

    split_map: dict[str, dict[str, str]] = {}
    state_output: dict[str, str] = {}
    split_notes: list[str] = []
    timing_notes: list[str] = []

    for state in mealy.states:
        outs = incoming_outputs.get(state, set())
        if state == mealy.start and not outs:
            chosen = mealy.output_alphabet[0]
            split_map[state] = {chosen: state}
            state_output[state] = chosen
            timing_notes.append(
                f"Start state `{mealy.start}` has no incoming transition in this machine, so no "
                f"required output could be read off it - a placeholder output (`{chosen}`) was "
                "assigned for its Moore state output."
            )
        elif len(outs) <= 1:
            val = next(iter(outs)) if outs else mealy.output_alphabet[0]
            split_map[state] = {val: state}
            state_output[state] = val
        else:
            split_map[state] = {}
            for val in sorted(outs):
                new_name = f"{state}_{val}"
                split_map[state][val] = new_name
                state_output[new_name] = val
            split_notes.append(
                f"`{state}` was split into {list(split_map[state].values())} because incoming "
                f"transitions require different outputs ({sorted(outs)}), and a single Moore "
                "state can only ever carry one output."
            )

    if len(split_map[mealy.start]) > 1:
        start_val = sorted(split_map[mealy.start].keys())[0]
        new_start = split_map[mealy.start][start_val]
        timing_notes.append(
            f"Start state `{mealy.start}` was itself one of the split states; `{new_start}` "
            f"(output `{start_val}`) was chosen as the Moore machine's start state."
        )
    else:
        new_start = next(iter(split_map[mealy.start].values()))

    transitions: dict[tuple[str, str], str] = {}
    for (s, a), dest in mealy.transitions.items():
        out = mealy.transition_output[(s, a)]
        dest_copy = split_map[dest][out]
        for src_copy in split_map[s].values():
            transitions[(src_copy, a)] = dest_copy

    new_states = [name for mapping in split_map.values() for name in mapping.values()]
    moore = mo.Moore(
        states=new_states, input_alphabet=list(mealy.input_alphabet), output_alphabet=list(mealy.output_alphabet),
        transitions=transitions, state_output=state_output, start=new_start, meanings={},
    )
    timing_note = " ".join(timing_notes) if timing_notes else (
        "Every state's required output was determined uniquely by its incoming transitions - no "
        "placeholder was needed for this machine."
    )
    return ConversionResult(moore=moore, mealy=None, timing_note=timing_note, split_notes=split_notes)


# --- Small, deliberately controlled reference machines (spec S76: 2-6 states)

# MOORE_PARITY -> Mealy: a clean 1:1 conversion, no splitting needed - lets
# the learner see the "attach state output to incoming edges" rule with
# nothing else going on.
MEALY_PARITY = moore_to_mealy(mo.MOORE_PARITY).mealy

# A small Mealy machine specifically engineered so ONE state (q1) is
# entered with two different required outputs, forcing state splitting -
# the concrete instance of spec S40's own q0--a/0-->q1, q2--b/1-->q1
# illustration, completed into a total, executable 3-state machine.
MEALY_NEEDS_SPLITTING = me.Mealy(
    states=["q0", "q1", "q2"],
    input_alphabet=["a", "b"],
    output_alphabet=["0", "1"],
    transitions={
        ("q0", "a"): "q1", ("q0", "b"): "q2",
        ("q1", "a"): "q1", ("q1", "b"): "q2",
        ("q2", "a"): "q0", ("q2", "b"): "q1",
    },
    transition_output={
        ("q0", "a"): "0", ("q0", "b"): "0",
        ("q1", "a"): "1", ("q1", "b"): "0",
        ("q2", "a"): "1", ("q2", "b"): "1",
    },
    start="q0",
    meanings={"q0": "start", "q1": "seen an a most recently along one path", "q2": "seen a b most recently along one path"},
)
