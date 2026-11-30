"""Microoperation Lab: the Arc 3 engine for Experience 3.5 - a compact
laboratory over every microoperation class (transfer/arithmetic/logic/
shift), all sharing one calculation path (datapath_model.run_microop) so
this engine, the ALU, and the datapath all execute operations identically.

    Arc 3 experience 3.5
          v
    components.computer_architecture.datapath_model.run_microop
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.bits_model import to_binary
from components.computer_architecture.datapath_model import MICROOP_CLASS, run_microop

_OPS_NEEDING_B = {"ADD", "SUB", "AND", "OR", "XOR"}
_OP_LABELS: dict[str, str] = {
    "ADD": "ADD  (R3 ← R1 + R2)", "SUB": "SUB  (R3 ← R1 - R2)", "INC": "INC  (R3 ← R1 + 1)",
    "AND": "AND  (R3 ← R1 AND R2)", "OR": "OR  (R3 ← R1 OR R2)", "XOR": "XOR  (R3 ← R1 XOR R2)", "NOT": "NOT  (R3 ← NOT R1)",
    "SHL": "SHL  (R3 ← SHL R1)", "SHR": "SHR  (R3 ← SHR R1, logical)", "SHR_ARITH": "SHR_ARITH  (R3 ← SHR R1, arithmetic)",
}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "operations")
    renderer = {"operations": _render_operations}.get(mode)
    if renderer is None:
        st.error(f"Unknown microoperation_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "microop")


def _render_operations(instance_id: str, config: dict[str, Any]) -> None:
    width = config.get("width", 8)
    st.markdown("#### ⚙️ One Small Operation at a Time")
    key = f"microop_{instance_id}"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "R1 and R2 hold values. Pick one microoperation, predict the result, then run it and inspect every bit that changed.",
            why="A large computation is eventually broken into a short sequence of exactly these small, well-defined operations.",
        )
    st.session_state[key] = True

    r1 = st.session_state.get(f"{key}_r1", to_binary(config.get("r1", 13), width))
    r2 = st.session_state.get(f"{key}_r2", to_binary(config.get("r2", 5), width))
    st.session_state[f"{key}_r1"], st.session_state[f"{key}_r2"] = r1, r2

    col1, col2 = st.columns(2)
    col1.metric("R1", f"{r1} = {int(r1, 2)}")
    col2.metric("R2", f"{r2} = {int(r2, 2)}")

    ops = config.get("ops", list(_OP_LABELS.keys()))
    op = st.selectbox("Microoperation", ops, format_func=lambda o: _OP_LABELS.get(o, o), key=f"{key}_op")
    op_class = MICROOP_CLASS[op]
    st.caption(f"Classification: **{op_class}** microoperation")

    predicted = st.text_input("Predict the decimal result before running", key=f"{key}_predicted")

    if st.button("Run", key=f"{key}_run"):
        if not predicted.strip():
            st.info("Enter your predicted decimal result above first - that's the point of running it.")
        else:
            b = r2 if op in _OPS_NEEDING_B else None
            result = run_microop(op, r1, b)
            st.session_state[f"{key}_last"] = {"op": op, "result": result, "predicted": predicted.strip()}
            st.rerun()

    last = st.session_state.get(f"{key}_last")
    if last:
        # Running a microoperation WITH a committed prediction is the
        # required interaction here.
        interaction_tracking.mark_interacted(instance_id, "microop")

        st.divider()
        r = last["result"]
        result_bits = r["result_bits"]
        actual_decimal = int(result_bits, 2)
        st.code(f"{last['op']}({int(r1, 2)}" + (f", {int(r2, 2)}" if last["op"] in _OPS_NEEDING_B else "") + f") = {result_bits} = {actual_decimal}", language=None)

        if str(actual_decimal) == last["predicted"]:
            guidance_panel.render_observation("Prediction matched.")
        else:
            guidance_panel.render_think_again(f"You predicted {last['predicted']}, actual result is {actual_decimal}.")

        if last["op"] in ("SHL", "SHR", "SHR_ARITH"):
            st.markdown("**Shift detail - discarded and inserted bits**")
            st.code(f"Input:    {r1}\nOutput:   {result_bits}\nDiscarded bit: {r['discarded']}   Inserted bit: {r['inserted']}", language=None)
            if last["op"] == "SHR_ARITH":
                guidance_panel.render_explanation(
                    "Arithmetic right shift replicates the SIGN bit into the new position instead of inserting 0 - exactly the same "
                    "sign-preservation idea as Arc 1's sign extension. A logical shift would insert 0 here regardless of sign, silently corrupting a negative value's sign."
                )
            st.caption("Careful: fixed width means a shifted-out bit is genuinely gone - a left shift is NOT guaranteed to equal exact multiplication once a 1 bit is discarded off the top.")

        if last["op"] == "SUB":
            st.markdown("**Subtraction used the shared adder** - see Experience 3.8's adder/subtractor for the full mechanism.")

        st.divider()
        st.markdown(f"**Classify:** `{last['op']}` is a **{MICROOP_CLASS[last['op']]}** microoperation.")

    if config.get("show_classification_table", True):
        st.divider()
        with st.expander("📋 Full microoperation classification"):
            rows = [f"{op}: {cls}" for op, cls in MICROOP_CLASS.items()]
            st.code("\n".join(rows), language=None)
