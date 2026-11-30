"""Arithmetic Datapath Lab: the Arc 8 engine for Experience 8.7 ("Put It
Inside the Machine") - the architectural-integration lesson connecting
Arc 8's algorithms back to Arc 3's real registers/bus/ALU and Arc 4's
real control-unit/sequencing vocabulary, and Arc 6's cycle-counting
language.

    multiply_datapath        - the multiply RTL microoperation sequence
                                (ACC<-ACC+M; M<-M<<1; Q<-Q>>1; COUNT<-
                                COUNT-1), one real iteration from
                                simulate_shift_add, mapped onto named
                                registers.
    divide_datapath           - the equivalent RTL sequence for
                                restoring division.
    control_vs_datapath_fault - a fault demonstrating that "the ALU/
                                registers are correct, but a WRONG
                                control signal choice" is a genuinely
                                different failure class than a broken
                                arithmetic circuit.
    cycle_timing               - explicit cycle accounting: 1
                                initialization + N iterations + 1
                                finalization, for a real operand pair.

    Arc 8 experience 8.7
          v
    components.computer_architecture.computer_arithmetic_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.computer_arithmetic_model import (
    simulate_shift_add, simulate_restoring_division,
)

_NAMESPACE = "arithdatapathlab"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "multiply_datapath")
    renderer = {
        "multiply_datapath": _render_multiply_datapath,
        "divide_datapath": _render_divide_datapath,
        "control_vs_datapath_fault": _render_control_vs_datapath_fault,
        "cycle_timing": _render_cycle_timing,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown arithmetic_datapath_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- multiply_datapath ------------------------------------------------


def _render_multiply_datapath(instance_id: str, config: dict[str, Any]) -> None:
    multiplicand = config.get("multiplicand", 6)
    multiplier = config.get("multiplier", 11)
    width = config.get("width", 8)
    key = f"{_NAMESPACE}_{instance_id}_mul"

    trace = simulate_shift_add(multiplicand, multiplier, width=width)

    st.markdown("#### 🏗️ Where Multiplication Actually Lives: Registers, Bus, ALU, Control")
    guidance_panel.render_task_intro(
        "This is the exact Arc 3 datapath (Register -> Bus -> ALU -> Bus -> Register) plus a counter - "
        "multiplication is not a separate piece of hardware bolted on, it's the SAME pieces, sequenced by control.",
        why="Arc 3 built the datapath. Arc 4 built control that sequences it. Arc 8's algorithms are what control does with them, repeated.",
    )
    st.markdown(
        "```\n"
        "Multiplicand (M)  →  shift-left datapath\n"
        "Multiplier (Q)    →  shift-right datapath, low bit inspected\n"
        "Accumulator (ACC) →  Arc 3's ALU adds M in, conditionally\n"
        "Counter           →  counts iterations down to zero\n"
        "Control           →  decides: add-or-skip, then always shift, then decrement counter\n"
        "```"
    )
    step = min(st.session_state.get(f"{key}_step", 0), width - 1)
    current = trace["states"][step]
    st.markdown(f"**Iteration {step + 1} of {width} - the microoperation sequence control issues, in order:**")
    st.code(
        f"1. Q0 = {current['multiplier_bit']}                         (control inspects the low bit of Q)\n"
        f"2. {'ACC <- ACC + M   (control asserts the ALU ADD signal)' if current['added'] else 'no ALU operation this cycle (control asserts nothing)'}\n"
        f"3. M <- M << 1                          (control asserts the shift-left signal)\n"
        f"4. Q <- Q >> 1                          (control asserts the shift-right signal)\n"
        f"5. COUNT <- COUNT - 1                   (control asserts the decrement signal)",
        language=None,
    )
    nav1, nav2 = st.columns(2)
    with nav1:
        if step > 0 and st.button("← Previous iteration", key=f"{key}_prev"):
            st.session_state[f"{key}_step"] = step - 1
            st.rerun()
    with nav2:
        if step < width - 1:
            if st.button("Next iteration →", key=f"{key}_next", type="primary"):
                st.session_state[f"{key}_step"] = step + 1
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                st.rerun()
        else:
            st.success(f"After {width} iterations: ACC holds the final product {trace['result']['product']}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    guidance_panel.render_explanation(
        "Multiplication is not one atomic ALU operation - it's a MULTI-CYCLE sequence of ordinary microoperations "
        "(the same kind Arc 3 named), issued one at a time by control, repeated until the counter reaches zero. "
        "The datapath moves and transforms values; control decides which microoperation happens on which cycle."
    )


# --- divide_datapath --------------------------------------------------


def _render_divide_datapath(instance_id: str, config: dict[str, Any]) -> None:
    dividend = config.get("dividend", 41)
    divisor = config.get("divisor", 5)
    width = config.get("width", 8)
    key = f"{_NAMESPACE}_{instance_id}_div"

    trace = simulate_restoring_division(dividend, divisor, width=width)

    st.markdown("#### 🏗️ Division's Datapath: The Same Pieces, Mirrored")
    guidance_panel.render_task_intro(
        "Dividend/Remainder register, Divisor register, the same ALU (now subtracting), a counter, and control - "
        "the mirror image of the multiply datapath above.",
        why="Notice there is no new hardware primitive anywhere in this arc - only new control sequencing of Arc 3's existing pieces.",
    )
    st.markdown(
        "```\n"
        "Remainder/Quotient →  shift-left datapath (brings in the next dividend bit)\n"
        "Divisor            →  held fixed, compared via the ALU\n"
        "Remainder          →  Arc 3's ALU subtracts the divisor, conditionally kept or restored\n"
        "Counter            →  counts iterations down to zero\n"
        "Control            →  decides: keep-or-restore, always shift, always decrement\n"
        "```"
    )
    step = min(st.session_state.get(f"{key}_step", 0), width - 1)
    current = trace["states"][step]
    st.markdown(f"**Iteration {step + 1} of {width}:**")
    st.code(
        f"1. Remainder <- (Remainder << 1) | next dividend bit\n"
        f"2. trial <- Remainder - Divisor           (control asserts the ALU SUBTRACT signal, unconditionally)\n"
        f"3. {'Remainder <- trial ; quotient bit = 1  (control keeps the subtraction)' if current['valid'] else 'Remainder <- restored value ; quotient bit = 0  (control asserts RESTORE)'}\n"
        f"4. COUNT <- COUNT - 1",
        language=None,
    )
    nav1, nav2 = st.columns(2)
    with nav1:
        if step > 0 and st.button("← Previous iteration", key=f"{key}_prev"):
            st.session_state[f"{key}_step"] = step - 1
            st.rerun()
    with nav2:
        if step < width - 1:
            if st.button("Next iteration →", key=f"{key}_next", type="primary"):
                st.session_state[f"{key}_step"] = step + 1
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                st.rerun()
        else:
            q, r = trace["result"]["quotient"], trace["result"]["remainder"]
            st.success(f"After {width} iterations: quotient = {q}, remainder = {r}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


# --- control_vs_datapath_fault ------------------------------------------


def _render_control_vs_datapath_fault(instance_id: str, config: dict[str, Any]) -> None:
    multiplicand = config.get("multiplicand", 6)
    multiplier = config.get("multiplier", 11)
    width = config.get("width", 8)
    key = f"{_NAMESPACE}_{instance_id}_cd"

    correct = simulate_shift_add(multiplicand, multiplier, width=width)
    # Fault: the ALU/registers are fine, but control asserts SUBTRACT instead of ADD on a should-add cycle.
    from components.computer_architecture.computer_arithmetic_model import to_unsigned, bits
    n = width
    m_reg = to_unsigned(multiplicand, 2 * n)
    q_reg = multiplier
    acc = 0
    for i in range(n):
        bit = q_reg & 1
        if bit:
            acc = to_unsigned(acc - m_reg, 2 * n)  # BUG: control asserted SUBTRACT instead of ADD
        m_reg = to_unsigned(m_reg << 1, 2 * n)
        q_reg = q_reg >> 1
    faulty_product = acc

    st.markdown("#### 🩺 Is This a Datapath Fault, or a Control Fault?")
    guidance_panel.render_task_intro(
        f"Computing {multiplicand} x {multiplier}. The ALU itself, the registers themselves, and the shift logic "
        "have all been tested independently and work correctly in isolation.",
        why="A wrong RESULT can come from a genuinely correct datapath being told to do the WRONG thing, just as easily as from broken hardware - the same distinction Arc 6/7's diagnostics kept returning to.",
    )
    st.code(f"Observed result: {faulty_product}\nExpected result: {correct['result']['product']}", language=None)

    answered_key = f"{key}_answered"
    if not st.session_state.get(answered_key):
        choice = st.radio(
            "Given that the ALU, registers, and shift logic all independently test as correct, where is the real fault?",
            ["The datapath (ALU/registers/shifters) is broken", "Control is selecting the wrong ALU operation (subtract instead of add)", "The counter is miscounting"],
            key=f"{key}_choice", index=None,
        )
        if st.button("Submit diagnosis", key=f"{key}_submit", disabled=choice is None):
            st.session_state[answered_key] = True
            st.session_state[f"{key}_correct"] = choice is not None and choice.startswith("Control is selecting")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    st.success("Correct.") if st.session_state.get(f"{key}_correct") else st.warning("Not quite.")
    guidance_panel.render_explanation(
        "The datapath performed exactly what it was told - subtraction, correctly. The fault is that CONTROL asserted "
        "the wrong ALU operation signal on a cycle where the multiplier bit called for addition. Datapath correctness "
        "and control correctness are independent claims; a wrong final answer can come from either one."
    )


# --- cycle_timing ----------------------------------------------------------


def _render_cycle_timing(instance_id: str, config: dict[str, Any]) -> None:
    multiplicand = config.get("multiplicand", 6)
    multiplier = config.get("multiplier", 11)
    width = config.get("width", 8)
    key = f"{_NAMESPACE}_{instance_id}_cycle"

    st.markdown(f"#### ⏱️ How Many Cycles Does {multiplicand} × {multiplier} Actually Take?")
    guidance_panel.render_task_intro(
        f"This implementation: 1 initialization cycle + {width} iteration cycles (one per multiplier bit) + 1 finalization cycle.",
        why="Arc 6 already gave you the vocabulary (cycle, latency) to talk about cost - this is the first time you can apply it to something other than an instruction fetch/decode/execute step.",
    )

    if not st.session_state.get(f"{key}_answered"):
        guess = st.number_input(f"Predict: how many total cycles will this specific implementation take for {width}-bit operands?", min_value=0, max_value=100, value=0, key=f"{key}_guess")
        if st.button("Check", key=f"{key}_check"):
            st.session_state[f"{key}_answered"] = True
            st.session_state[f"{key}_correct"] = guess == width + 2
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        return

    total = width + 2
    if st.session_state.get(f"{key}_correct"):
        st.success(f"Correct - {total} cycles.")
    else:
        st.warning(f"Not quite - {total} cycles.")
    st.code(f"1 (initialization) + {width} (one cycle per multiplier bit) + 1 (finalization) = {total} cycles", language=None)
    guidance_panel.render_explanation(
        "This algorithm's cost scales directly with operand width - a wider multiplier means more iteration cycles, "
        "not a fixed cost. Different algorithms and implementations change this number; that's exactly the question "
        "Arc 9 picks up next, once the arithmetic itself is fully understood."
    )
