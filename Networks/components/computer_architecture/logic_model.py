"""Pure Boolean / digital-logic model for Computer Architecture Arc 2.

No Streamlit here - every function is independently testable, mirroring
the separation bits_model.py already established for Arc 1. The six Arc 2
visualization engines (logic_gate_lab.py, mux_demux_explorer.py,
decoder_encoder_explorer.py, sequential_logic_lab.py,
flipflop_clock_lab.py, state_machine_explorer.py) all import from here and
own no Boolean/logic calculation of their own - the same "engines render,
model.py computes" split used throughout this platform.
"""

from __future__ import annotations

from itertools import product
from typing import Any, Callable

# --- Basic gates ------------------------------------------------------------


def gate_and(a: int, b: int) -> int:
    return 1 if (a and b) else 0


def gate_or(a: int, b: int) -> int:
    return 1 if (a or b) else 0


def gate_not(a: int) -> int:
    return 0 if a else 1


def gate_xor(a: int, b: int) -> int:
    """1 when exactly one input is 1 - never when both are, unlike OR."""
    return 1 if (a != b) else 0


def gate_nand(a: int, b: int) -> int:
    return gate_not(gate_and(a, b))


def gate_nor(a: int, b: int) -> int:
    return gate_not(gate_or(a, b))


GATES: dict[str, Callable[..., int]] = {
    "AND": gate_and, "OR": gate_or, "NOT": gate_not, "XOR": gate_xor,
    "NAND": gate_nand, "NOR": gate_nor,
}

GATE_ARITY: dict[str, int] = {
    "AND": 2, "OR": 2, "NOT": 1, "XOR": 2, "NAND": 2, "NOR": 2,
}


# --- Truth tables -----------------------------------------------------------


def truth_table(n_inputs: int, fn: Callable[..., int]) -> list[dict[str, Any]]:
    """Every 2^n input combination, in standard counting order (00, 01, 10,
    11, ...- the same order Arc 1 used for bit patterns), each row's
    computed output alongside its raw input tuple."""
    return [{"inputs": combo, "output": fn(*combo)} for combo in product((0, 1), repeat=n_inputs)]


def gate_truth_table(gate_name: str) -> list[dict[str, Any]]:
    fn = GATES[gate_name]
    return truth_table(GATE_ARITY[gate_name], fn)


def identify_gate_from_outputs(outputs: tuple[int, ...]) -> str | None:
    """Given a 2-input truth table's output column, in standard row order,
    return which single/double-input gate produces exactly that column, or
    None if it matches none of them."""
    for name in ("AND", "OR", "XOR", "NAND", "NOR"):
        rows = gate_truth_table(name)
        if tuple(r["output"] for r in rows) == outputs:
            return name
    return None


# --- Named Boolean expressions (Experience 2.3) -----------------------------


def authorized_access(authorized: int, valid_pin: int, override: int) -> int:
    """authorized AND (valid_pin OR override) - the running example for
    building a composite decision out of simpler ones."""
    return gate_and(authorized, gate_or(valid_pin, override))


def de_morgan_not_and(a: int, b: int) -> int:
    return gate_not(gate_and(a, b))


def de_morgan_or_of_nots(a: int, b: int) -> int:
    return gate_or(gate_not(a), gate_not(b))


def de_morgan_equivalence_table() -> list[dict[str, Any]]:
    """Side-by-side NOT(A AND B) vs (NOT A) OR (NOT B) for every input
    combination - the equivalence is verified, not asserted."""
    rows = []
    for a, b in product((0, 1), repeat=2):
        rows.append({
            "inputs": (a, b),
            "not_and": de_morgan_not_and(a, b),
            "or_of_nots": de_morgan_or_of_nots(a, b),
            "match": de_morgan_not_and(a, b) == de_morgan_or_of_nots(a, b),
        })
    return rows


def de_morgan_not_or(a: int, b: int) -> int:
    return gate_not(gate_or(a, b))


def de_morgan_and_of_nots(a: int, b: int) -> int:
    return gate_and(gate_not(a), gate_not(b))


def de_morgan_or_side_table() -> list[dict[str, Any]]:
    """The mirror law: NOT(A OR B) vs (NOT A) AND (NOT B), for every input
    combination - checked by table exactly like the AND-side law, so the
    OR-side equivalence is verified too, not left as a citation."""
    rows = []
    for a, b in product((0, 1), repeat=2):
        rows.append({
            "inputs": (a, b),
            "not_or": de_morgan_not_or(a, b),
            "and_of_nots": de_morgan_and_of_nots(a, b),
            "match": de_morgan_not_or(a, b) == de_morgan_and_of_nots(a, b),
        })
    return rows


# --- Selector-bit math (shared by MUX / DEMUX / decoder) --------------------


def select_bits_required(n_choices: int) -> dict[str, Any]:
    """Smallest k with 2^k >= n_choices, with every intermediate power shown
    so the relationship is derived, never just stated."""
    k = 0
    powers = []
    while True:
        p = 1 << k
        powers.append((k, p))
        if p >= n_choices:
            break
        k += 1
    return {"n_choices": n_choices, "k": k, "powers_tried": powers}


# --- Multiplexer (Experience 2.4) -------------------------------------------


def mux_select(inputs: list[Any], select_bits: tuple[int, ...]) -> dict[str, Any]:
    """Route exactly one of `inputs` (length 2^k) to the single output,
    chosen by the select-bit pattern read as a plain binary index."""
    index = int("".join(str(b) for b in select_bits), 2) if select_bits else 0
    selected = inputs[index] if 0 <= index < len(inputs) else None
    return {
        "index": index,
        "select_pattern": "".join(str(b) for b in select_bits),
        "selected_value": selected,
        "n_inputs": len(inputs),
    }


# --- Demultiplexer (Experience 2.5) -----------------------------------------


def demux_route(data: Any, select_bits: tuple[int, ...], n_outputs: int) -> dict[str, Any]:
    """Route the single `data` value to exactly one of `n_outputs` output
    lines, chosen by the select-bit pattern - every other line reads 0
    (or the explicit "inactive" marker), never the data value."""
    index = int("".join(str(b) for b in select_bits), 2) if select_bits else 0
    outputs = [data if i == index else 0 for i in range(n_outputs)]
    return {
        "index": index,
        "select_pattern": "".join(str(b) for b in select_bits),
        "outputs": outputs,
        "n_outputs": n_outputs,
    }


# --- Decoder (Experience 2.6) -----------------------------------------------


def decoder_outputs(input_bits: tuple[int, ...]) -> dict[str, Any]:
    """A k-bit binary code activates exactly one of 2^k output lines -
    "one-hot" output, everything else 0."""
    index = int("".join(str(b) for b in input_bits), 2) if input_bits else 0
    n_outputs = 1 << len(input_bits)
    outputs = [1 if i == index else 0 for i in range(n_outputs)]
    return {
        "index": index,
        "input_pattern": "".join(str(b) for b in input_bits),
        "outputs": outputs,
        "n_outputs": n_outputs,
    }


# --- Encoder (Experience 2.7) -----------------------------------------------


def encoder_code(active_inputs: list[int]) -> dict[str, Any]:
    """The simple-encoder assumption: exactly one input line is active.
    Reports the compact binary code for that line when the assumption
    holds, and the specific way it fails (none active / more than one
    active) when it doesn't - the ambiguity is a first-class result, not
    an exception."""
    n_inputs = len(active_inputs)
    active = [i for i in range(n_inputs) if active_inputs[i]]
    k = select_bits_required(max(n_inputs, 1))["k"]
    if len(active) == 0:
        return {"status": "none_active", "active": active, "code": None, "k": k}
    if len(active) > 1:
        return {"status": "ambiguous", "active": active, "code": None, "k": k}
    return {"status": "ok", "active": active, "code": format(active[0], f"0{k}b"), "k": k}


# --- Combinational vs. sequential (Experience 2.8) --------------------------


def combinational_and(a: int, b: int) -> int:
    """Depends only on the CURRENT inputs - the same (a, b) always produces
    the same output, no matter what happened before."""
    return gate_and(a, b)


def toggle_lamp_next(button_pressed: int, current_lamp_state: int) -> int:
    """The counterexample: pressing the button (button_pressed=1) flips the
    lamp - so button_pressed=1 alone does NOT determine the output. The
    SAME current input produces a DIFFERENT result depending on what the
    lamp was already doing. This is the behavior that makes memory
    necessary, before the term "sequential logic" is ever used."""
    if button_pressed:
        return gate_not(current_lamp_state)
    return current_lamp_state


# --- Flip-flop / clock (Experience 2.9) -------------------------------------


def flipflop_next(current_q: int, d: int, clock_edge: bool, reset: bool) -> int:
    """A D flip-flop's next stored value: reset wins outright; otherwise Q
    only changes exactly on a clock edge, taking on whatever D currently
    is at that instant. With no edge (and no reset), Q holds - D can
    change freely in between and Q simply does not react."""
    if reset:
        return 0
    if clock_edge:
        return d
    return current_q


# --- State machine (Experience 2.10 / integration challenge) ---------------

DOOR_STATES: tuple[str, ...] = ("LOCKED", "UNLOCKED")
DOOR_ACTIONS: tuple[str, ...] = ("unlock", "close", "reset")


def door_transition(current_state: str, action: str) -> dict[str, Any]:
    """current_state + action -> next_state. An action that doesn't apply
    to the current state is simply ignored (no transition) - not an
    error, just "nothing to do here yet."""
    if action == "reset":
        next_state = "LOCKED"
    elif current_state == "LOCKED" and action == "unlock":
        next_state = "UNLOCKED"
    elif current_state == "UNLOCKED" and action == "close":
        next_state = "LOCKED"
    else:
        next_state = current_state
    return {"current_state": current_state, "action": action, "next_state": next_state,
            "changed": next_state != current_state}


def safety_activate(door_closed: int, armed: int, override: int, bug: str = "none") -> int:
    """The Arc 2 integration challenge's combinational core:
    activate = (door_closed AND armed) OR emergency_override.

    `bug` deliberately reproduces one broken variant for the diagnose/repair
    stages - never used for the correct ("none") path.
    """
    if bug == "wrong_gate":
        # OR instead of AND between door_closed and armed: the guard no
        # longer requires the door to be closed at all.
        return gate_or(gate_or(door_closed, armed), override)
    if bug == "ignored_override":
        # Emergency override wired to nothing: the OR branch is dropped.
        return gate_and(door_closed, armed)
    if bug == "stuck_armed":
        # The armed input is ignored; behaves as if permanently armed.
        return gate_or(gate_and(door_closed, 1), override)
    return gate_or(gate_and(door_closed, armed), override)


def safety_controller_truth_table(bug: str = "none") -> list[dict[str, Any]]:
    rows = []
    for d, a, o in product((0, 1), repeat=3):
        rows.append({
            "door_closed": d, "armed": a, "override": o,
            "activate": safety_activate(d, a, o, bug=bug),
            "expected": safety_activate(d, a, o, bug="none"),
        })
    return rows
