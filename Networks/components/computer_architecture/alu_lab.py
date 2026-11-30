"""ALU Lab: the Arc 3 engine for Experience 3.9.

    alu             - operation-select ALU over the arithmetic/logic/shift
                      hardware already built in 3.5-3.8, plus basic status
                      flags read directly off the real result.
    three_state_bus - the shared-bus problem: enable/disable drivers and
                       watch normal operation, a floating bus, and genuine
                       bus contention.

    Arc 3 experience 3.9
          v
    components.computer_architecture.datapath_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.bits_model import to_binary
from components.computer_architecture.datapath_model import ALU_OPCODES, alu_execute, bus_resolve


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "alu")
    renderer = {"alu": _render_alu, "three_state_bus": _render_bus}.get(mode)
    if renderer is None:
        st.error(f"Unknown alu_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "alulab")


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, "alulab")


def _render_alu(instance_id: str, config: dict[str, Any]) -> None:
    width = config.get("width", 8)
    st.markdown("#### 🧮 The ALU - One Selected Operation, Many Available")
    key = f"alulab_{instance_id}"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Choose an operation code below and watch the ALU route A and B through the matching hardware from Experiences 3.6-3.8, then read the result and its flags.",
            why="Building a completely separate output path for every operation would be wasteful - the same MUX idea from Arc 2 lets ONE selected result reach the output.",
        )
    st.session_state[key] = True

    a_val, b_val = config.get("a", 13), config.get("b", 5)
    a_bits, b_bits = to_binary(a_val, width), to_binary(b_val, width)

    st.markdown("**Conceptual selection path**")
    st.code(
        "arithmetic result ──┐\n"
        "logic result ───────┤\n"
        "shift result ───────┼──►  MUX  ──►  result\n"
        "                    │\n"
        "                    └── operation select (same MUX mechanism as Arc 2)",
        language=None,
    )

    st.markdown(f"**A = {a_val} ({a_bits})   B = {b_val} ({b_bits})**")
    opcode = st.selectbox("Operation code (control bits select the operation)", list(ALU_OPCODES.keys()), format_func=lambda c: f"{c} → {ALU_OPCODES[c]}", key=f"{key}_op")

    predicted = st.text_input("Predict the decimal result before running", key=f"{key}_predicted")
    if st.button("Run ALU", key=f"{key}_run"):
        if not predicted.strip():
            st.info("Enter your predicted decimal result above first.")
        else:
            result = alu_execute(a_bits, b_bits, opcode)
            st.session_state[f"{key}_last"] = {"opcode": opcode, "result": result, "predicted": predicted.strip()}
            st.rerun()

    last = st.session_state.get(f"{key}_last")
    if last:
        # Running the ALU WITH a committed prediction is the required
        # interaction.
        _mark(instance_id)

        st.divider()
        r = last["result"]
        actual = int(r["result_bits"], 2) if r["negative"] == 0 else int(r["result_bits"], 2) - (1 << width)
        st.code(f"Selected operation: {r['op']}\nResult bits: {r['result_bits']}\nResult (unsigned): {int(r['result_bits'], 2)}", language=None)

        if last["predicted"] in (str(int(r["result_bits"], 2)), str(actual)):
            guidance_panel.render_observation("Prediction matched.")
        else:
            guidance_panel.render_think_again(f"You predicted {last['predicted']}, actual unsigned result is {int(r['result_bits'], 2)}.")

        if r["op"] == "SUB":
            st.markdown("**Subtraction detail (shared adder, conditional invert + Cin=1)**")
            st.code(f"B used by adder: {r['detail']['b_used']}\ncarry-out: {r['detail']['carry_out']}", language=None)

        st.divider()
        st.markdown("**Status flags, read directly off this real result**")
        f1, f2, f3, f4 = st.columns(4)
        f1.metric("Zero", r["zero"])
        f2.metric("Negative", r["negative"])
        f3.metric("Carry", r["carry"])
        f4.metric("Overflow", r["overflow"])
        if r["op"] not in ("ADD", "SUB"):
            st.caption("Carry and Overflow are only meaningful for ADD/SUB - they read as 0 here because this operation isn't an addition.")

    if config.get("show_zero_flag_example", True):
        st.divider()
        st.markdown("**Deliberate example: forcing the Zero flag**")
        zero_case = alu_execute(a_bits, a_bits, "001")
        st.code(f"{a_val} SUB {a_val} = {int(zero_case['result_bits'], 2)}  ->  Zero flag = {zero_case['zero']}", language=None)

    if config.get("show_overflow_example", True):
        st.divider()
        st.markdown("**Deliberate example: signed overflow (carry and overflow disagree)**")
        ov = alu_execute(to_binary(100, width), to_binary(50, width), "000")
        st.code(f"100 + 50 (8-bit signed) -> result={int(ov['result_bits'],2)}, Carry={ov['carry']}, Overflow={ov['overflow']}\nCarry=0 but Overflow=1 - two independent signals, exactly as Arc 1/Arc 2 established.", language=None)

    st.divider()
    guidance_panel.render_explanation(
        "The ALU itself invents nothing new - it's a composition of exactly the mechanisms already built: the adder/subtractor from 3.6-3.8, "
        "the bitwise logic gates from Arc 2, the shifters from 3.5, and a MUX-style selector choosing which one's result actually reaches the output."
    )


def _render_bus(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🚌 The Shared Bus - Who's Allowed to Drive It?")
    key = f"alulab_{instance_id}_bus"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Three registers can each drive this one shared bus. Enable exactly one, then try enabling more than one at once.",
            why="A shared bus is cheaper than a dedicated wire between every pair of components, but it only works if exactly one source drives it at a time.",
        )
    st.session_state[key] = True

    values = config.get("values", {"R1": 13, "R2": 42, "R3": 7})
    names = list(values.keys())
    cols = st.columns(len(names))
    enabled = {}
    for col, name in zip(cols, names):
        with col:
            enabled[name] = st.checkbox(f"{name} enable (value {values[name]})", key=f"{key}_en_{name}")

    predicted = st.selectbox("Predict: what will the bus show?", ["A specific value", "Floating (no driver)", "CONTENTION (multiple drivers)"], key=f"{key}_predicted", index=None, placeholder="Pick one")

    if st.button("Check the bus", key=f"{key}_run"):
        if predicted is None:
            st.info("Make your prediction above first.")
        else:
            drivers = [(enabled[n], str(values[n])) for n in names]
            result = bus_resolve(drivers)
            st.session_state[f"{key}_last"] = {"result": result, "predicted": predicted}
            st.rerun()

    last = st.session_state.get(f"{key}_last")
    if last:
        # Checking the bus WITH a committed prediction is the required
        # interaction.
        _mark(instance_id)

        st.divider()
        r = last["result"]
        st.markdown("**Wiring**")
        st.code("\n".join(f"{n} ── enable={int(enabled[n])} ──┐" for n in names) + "\n                              ├── BUS", language=None)

        if r["status"] == "ok":
            st.success(f"**Bus value = {r['value']}** - exactly one driver enabled.")
            actual = "A specific value"
        elif r["status"] == "floating":
            st.warning("**Bus is floating (high impedance / undefined)** - no driver is enabled, so nothing is actually connected to the bus right now.")
            actual = "Floating (no driver)"
        else:
            st.error(f"**BUS CONTENTION** - {r['n_drivers']} drivers are enabled simultaneously. This is not a valid state for this shared-bus design, and no defined logical value results from it.")
            actual = "CONTENTION (multiple drivers)"

        if last["predicted"] == actual:
            guidance_panel.render_observation("Prediction matched.")
        else:
            guidance_panel.render_think_again(f"You predicted \"{last['predicted']}\", but the actual outcome was \"{actual}\".")

    st.divider()
    guidance_panel.render_explanation(
        "**High impedance (Z)** means a driver has electrically disconnected itself from the bus - not \"outputting 0.\" A three-state output can produce 0, 1, or Z, "
        "and Z is what makes sharing one wire among several sources possible at all: every non-selected source goes to Z, leaving exactly one real driver. "
        "This is a logical-design guarantee, not a claim about how real physical voltage conflicts resolve on an actual wire - that's a separate, lower-level concern."
    )
    if config.get("show_bus_count_tradeoff", True):
        st.divider()
        st.markdown("**One bus vs. multiple buses - a real tradeoff**")
        st.code("One shared bus:      simpler, less hardware, but only one transfer at a time.\nMultiple buses:      more simultaneous movement, at the cost of more hardware and more control logic.", language=None)
