"""MUX/DEMUX Explorer: the Arc 2 engine for Experiences 2.4-2.5.

    mux    - 2.4: many candidate sources, one destination - which one gets
             through is chosen by select bits, with the selector-bit math
             (2^k >= N) worked in full.
    demux  - 2.5: the reverse problem - one source, many destinations.
    compare- 2.5: MUX and DEMUX operated side by side, so the "many→one vs
             one→many" distinction is experienced, not just stated.

    Arc 2 experiences 2.4-2.5
          v
    components.computer_architecture.logic_model - pure routing logic
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.logic_model import demux_route, mux_select, select_bits_required


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "mux")
    renderer = {"mux": _render_mux, "demux": _render_demux, "compare": _render_compare}.get(mode)
    if renderer is None:
        st.error(f"Unknown mux_demux_explorer mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "muxdemux")


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, "muxdemux")


def _render_selector_math(n_choices: int, key: str) -> int:
    """The N -> k derivation, every intermediate power of two shown."""
    result = select_bits_required(n_choices)
    lines = [f"2^{p_k} = {p_v}" + ("  <- big enough" if p_v >= n_choices else "  <- not enough") for p_k, p_v in result["powers_tried"]]
    st.code(f"N = {n_choices} choices, need smallest k with 2^k >= N:\n" + "\n".join(lines) + f"\n\nk = {result['k']} select bits", language=None)
    return result["k"]


def _render_mux(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔀 One Wire, Many Sources — the Multiplexer")
    key = f"muxdemux_{instance_id}_mux"
    n_inputs = config.get("n_inputs", 4)
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"{n_inputs} data sources (D0..D{n_inputs - 1}) all want to reach ONE destination wire. Only one at a time can win. "
            "Set the data values, then set the select bits and predict which one gets through before running it.",
            why="This is the actual routing problem every shared resource in a machine has to solve.",
        )
    st.session_state[key] = True

    st.markdown("**Selector-bit math**")
    k = _render_selector_math(n_inputs, key)

    st.markdown(f"**Set the {n_inputs} data inputs**")
    cols = st.columns(n_inputs)
    inputs = []
    max_val = max(99, (n_inputs - 1) * 10)
    for i, col in enumerate(cols):
        with col:
            inputs.append(st.number_input(f"D{i}", min_value=0, max_value=max_val, value=(i * 10), key=f"{key}_d{i}"))

    n_patterns = 1 << k
    is_non_power_of_two = n_patterns != n_inputs
    if is_non_power_of_two:
        st.caption(
            f"Notice: k={k} select bits produce {n_patterns} possible patterns, but there are only {n_inputs} real "
            f"data inputs. {n_patterns - n_inputs} pattern(s) don't name any input at all - a real, common situation "
            "whenever N isn't an exact power of two."
        )

    st.markdown(f"**Set the {k} select bit(s)**")
    sel_cols = st.columns(k)
    select_bits = []
    for i, col in enumerate(sel_cols):
        with col:
            select_bits.append(int(st.checkbox(f"S{k - 1 - i}", key=f"{key}_s{i}")))

    predict_key = f"{key}_predicted"
    predict_options = [f"D{i}" for i in range(n_inputs)]
    if is_non_power_of_two:
        predict_options.append("None of these - this pattern doesn't name a real input")
    predicted = st.selectbox("Predict: which data input will reach the output?", predict_options, key=predict_key, index=None, placeholder="Pick one")

    if st.button("Run the MUX", key=f"{key}_run"):
        if predicted is None:
            st.info("Make your prediction above first - that's the point of running it.")
        else:
            st.session_state[f"{key}_ran"] = True

    if st.session_state.get(f"{key}_ran"):
        # Clicking Run WITH a committed prediction is the required
        # interaction - a rendered slider/checkbox set at its starting
        # values is not.
        _mark(instance_id)

        result = mux_select(inputs, tuple(select_bits))
        unused_pattern = result["selected_value"] is None
        if unused_pattern:
            st.code(f"Select pattern {result['select_pattern']} read as binary = index {result['index']}\n→ no input D0..D{n_inputs - 1} exists at index {result['index']} - this pattern is simply unused.", language=None)
            st.warning(f"**Output is undefined - select pattern `{result['select_pattern']}` (index {result['index']}) doesn't correspond to any of the {n_inputs} real inputs.**")
        else:
            st.code(f"Select pattern {result['select_pattern']} read as binary = index {result['index']}\n→ D{result['index']} is routed to the output.", language=None)
            st.success(f"**Output = D{result['index']} = {result['selected_value']}**")

        if predicted is not None:
            predicted_unused = predicted.startswith("None of these")
            if unused_pattern:
                if predicted_unused:
                    guidance_panel.render_observation("Correct - with N not a power of two, some select patterns are simply left over, naming no real input.")
                else:
                    guidance_panel.render_think_again(f"You predicted {predicted}, but select pattern `{result['select_pattern']}` is index {result['index']}, which is one of the unused patterns - no input actually wins here.")
            elif predicted == f"D{result['index']}":
                guidance_panel.render_observation("Your prediction was correct - the select bits, read as a binary index, point straight at the winning input.")
            else:
                guidance_panel.render_think_again(f"You predicted {predicted}, but the select pattern `{result['select_pattern']}` is binary for {result['index']}, so D{result['index']} actually won.")

        st.divider()
        st.markdown("**Visual route**")
        route_lines = []
        for i in range(n_inputs):
            marker = " ══► OUT" if i == result["index"] else "    (blocked)"
            route_lines.append(f"D{i} = {inputs[i]:>3}{marker}")
        if unused_pattern:
            route_lines.append(f"(pattern {result['select_pattern']} = index {result['index']}: no input here at all)")
        st.code("\n".join(route_lines), language=None)

    st.divider()
    with st.expander("📐 Try the selector math at other sizes"):
        for n in (6, 8, 16):
            r = select_bits_required(n)
            leftover = (1 << r["k"]) - n
            note = f" - {leftover} pattern(s) unused, since {n} isn't a power of two" if leftover else ""
            st.markdown(f"- N = {n} choices → k = {r['k']} select bits (2^{r['k']} = {1 << r['k']}){note}")


def _render_demux(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔀 One Signal, Many Destinations — the Demultiplexer")
    key = f"muxdemux_{instance_id}_demux"
    n_outputs = config.get("n_outputs", 4)
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Now reverse the problem: ONE data value needs to go to exactly one of {n_outputs} destinations. "
            "Set the data value and the select bits, predict which destination will receive it, then run.",
            why="Routing works both ways - one source choosing among many destinations is the mirror image of many sources sharing one destination.",
        )
    st.session_state[key] = True

    k = select_bits_required(n_outputs)["k"]
    st.code(f"{n_outputs} destinations need k = {k} select bit(s) (2^{k} = {1 << k}) - same math as the MUX, same formula.", language=None)

    data = st.number_input("Data value to route", min_value=0, max_value=999, value=42, key=f"{key}_data")
    sel_cols = st.columns(k)
    select_bits = []
    for i, col in enumerate(sel_cols):
        with col:
            select_bits.append(int(st.checkbox(f"S{k - 1 - i}", key=f"{key}_s{i}")))

    predicted = st.selectbox("Predict: which output line will receive the data?", [f"Out{i}" for i in range(n_outputs)], key=f"{key}_predicted", index=None, placeholder="Pick one")

    if st.button("Run the DEMUX", key=f"{key}_run"):
        if predicted is None:
            st.info("Make your prediction above first - that's the point of running it.")
        else:
            st.session_state[f"{key}_ran"] = True

    if st.session_state.get(f"{key}_ran"):
        # Clicking Run WITH a committed prediction is the required
        # interaction.
        _mark(instance_id)

        result = demux_route(data, tuple(select_bits), n_outputs)
        st.success(f"**Out{result['index']} = {data}** — every other output line reads 0.")
        lines = [f"Out{i} = {v}" for i, v in enumerate(result["outputs"])]
        st.code("\n".join(lines), language=None)
        if predicted is not None:
            if predicted == f"Out{result['index']}":
                guidance_panel.render_observation("Correct - the same binary-index rule as the MUX, just pointing at an output instead of an input.")
            else:
                guidance_panel.render_think_again(f"The select pattern points at index {result['index']}, so Out{result['index']} received the data, not {predicted}.")


def _render_compare(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚖️ MUX vs. DEMUX, Side by Side")
    key = f"muxdemux_{instance_id}_compare"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Operate both mechanisms on the same 2-bit select value and compare what each one actually does.",
            why="A common mix-up is treating MUX and DEMUX as the same mechanism - they are exact opposites in direction.",
        )
    st.session_state[key] = True

    touch = interaction_tracking.make_touch_callback(f"{key}_sel")
    sel_cols = st.columns(2)
    with sel_cols[0]:
        s1 = int(st.checkbox("S1", key=f"{key}_s1", on_change=touch))
    with sel_cols[1]:
        s0 = int(st.checkbox("S0", key=f"{key}_s0", on_change=touch))
    select_bits = (s1, s0)

    left, right = st.columns(2)
    with left:
        st.markdown("**MUX: 4 sources → 1 destination**")
        inputs = [10, 20, 30, 40]
        mux_result = mux_select(inputs, select_bits)
        st.code(f"D0={inputs[0]} D1={inputs[1]} D2={inputs[2]} D3={inputs[3]}\nselect={mux_result['select_pattern']} → OUT = D{mux_result['index']} = {mux_result['selected_value']}", language=None)
    with right:
        st.markdown("**DEMUX: 1 source → 4 destinations**")
        demux_result = demux_route(99, select_bits, 4)
        lines = [f"Out{i} = {v}" for i, v in enumerate(demux_result["outputs"])]
        st.code("data=99\nselect=" + demux_result["select_pattern"] + "\n" + "\n".join(lines), language=None)

    guidance_panel.render_explanation(
        "MUX: many wires compete for one output - the select bits pick the WINNER among sources. "
        "DEMUX: one wire has many possible destinations - the select bits pick the RECEIVER among destinations. "
        "Same select-bit math, opposite direction of data flow."
    )

    # Changing the shared select bits away from their starting 00 is the
    # required interaction - both panels simply rendering at select=00 is
    # not.
    if interaction_tracking.was_touched(f"{key}_sel"):
        _mark(instance_id)
