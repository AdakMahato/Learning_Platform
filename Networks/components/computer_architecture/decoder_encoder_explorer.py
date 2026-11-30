"""Decoder/Encoder Explorer: the Arc 2 engine for Experiences 2.6-2.7.

    decoder - 2.6: a k-bit binary code activates exactly one of 2^k output
              lines - "find the one" the code is pointing at.
    encoder - 2.7: the reverse - given exactly one active input line,
              produce its compact binary code. Deliberately exposes the
              simple encoder's one-active-input assumption and lets the
              learner break it (zero or multiple active lines) to
              experience the resulting ambiguity firsthand.
    compare - a decoder and a DEMUX (its data input tied permanently to 1)
              operated side by side on the same select bits, so the claim
              "a DEMUX with data tied to 1 behaves like a decoder" is
              actually shown, not only asserted in the decoder's own
              concept text.

    Arc 2 experiences 2.6-2.7
          v
    components.computer_architecture.logic_model - pure mapping logic
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.logic_model import decoder_outputs, demux_route, encoder_code, select_bits_required


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "decoder")
    renderer = {"decoder": _render_decoder, "encoder": _render_encoder, "compare": _render_compare}.get(mode)
    if renderer is None:
        st.error(f"Unknown decoder_encoder_explorer mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "decenc")


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, "decenc")


def _render_decoder(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🎯 Find the One — the Decoder")
    key = f"decenc_{instance_id}_dec"
    k = config.get("input_bits", 3)
    n_outputs = 1 << k
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"A {k}-bit binary code must activate exactly one of {n_outputs} output lines - think of it as selecting one memory location, one device, or one control line by number.",
            why="This is the same 2^n relationship from Arc 1's bit patterns, now used to activate hardware instead of just representing a value.",
        )
    st.session_state[key] = True

    st.code(f"{k} input bits → 2^{k} = {n_outputs} possible output lines - exactly one active at a time.", language=None)

    cols = st.columns(k)
    bits = []
    for i, col in enumerate(cols):
        with col:
            bits.append(int(st.checkbox(f"b{k - 1 - i}", key=f"{key}_b{i}")))

    predicted = st.selectbox("Predict: which output line activates?", [f"Line {i}" for i in range(n_outputs)], key=f"{key}_predicted", index=None, placeholder="Pick one")

    if st.button("Decode it", key=f"{key}_go"):
        if predicted is None:
            st.info("Make your prediction above first - that's the point of running it.")
        else:
            st.session_state[f"{key}_ran"] = True

    if st.session_state.get(f"{key}_ran"):
        # Clicking Decode WITH a committed prediction is the required
        # interaction.
        _mark(instance_id)

        result = decoder_outputs(tuple(bits))
        st.success(f"**Input `{result['input_pattern']}` = {result['index']} → Line {result['index']} activates.**")
        # Compact grid instead of n_outputs separate cards.
        row_str = "  ".join(("[●]" if v else " · ") for v in result["outputs"])
        idx_str = "  ".join(f"{i:^3}" for i in range(n_outputs))
        st.code(f"Line:  {idx_str}\nState: {row_str}", language=None)
        if predicted is not None:
            if predicted == f"Line {result['index']}":
                guidance_panel.render_observation("Correct - the binary code IS the line number, read directly.")
            else:
                guidance_panel.render_think_again(f"`{result['input_pattern']}` in binary is {result['index']}, so Line {result['index']} activated, not {predicted}.")

    st.divider()
    with st.expander("📐 Same math at a different size"):
        for kk in (2, 3):
            n = 1 << kk
            st.markdown(f"- k = {kk} input bits → 2^{kk} = {n} output lines")


def _render_encoder(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔢 Tell the Machine Which One Arrived — the Encoder")
    key = f"decenc_{instance_id}_enc"
    n_inputs = config.get("n_inputs", 4)
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Reverse the decoder: {n_inputs} input lines come in, and the machine must report a compact binary code for WHICH ONE is active.",
            why="A decoder expands a code into many lines; an encoder compresses many lines back into a code - but only under one specific assumption.",
            look_for="The simple encoder assumes exactly one input is active. Try breaking that assumption once you've seen it work correctly.",
        )
    st.session_state[key] = True

    st.markdown(f"**Set which of the {n_inputs} input lines are active**")
    cols = st.columns(n_inputs)
    active = []
    touch = interaction_tracking.make_touch_callback(f"{key}_active")
    for i, col in enumerate(cols):
        with col:
            active.append(int(st.checkbox(f"In{i}", key=f"{key}_in{i}", on_change=touch)))

    result = encoder_code(active)
    k = result["k"]

    if result["status"] == "ok":
        st.success(f"**Exactly one input active (In{result['active'][0]}) → code = `{result['code']}`** ({k} bits, since 2^{k} = {n_inputs}).")
    elif result["status"] == "none_active":
        st.warning("**No input is active.** The simple encoder has no defined code for this - there's nothing to report.")
    else:
        st.error(f"**Ambiguous: inputs {result['active']} are ALL active at once.** The simple encoder has no way to report more than one line - it can only produce one code, and it doesn't know which one you meant.")
        guidance_panel.render_explanation(
            "This is the simple encoder's one-active-input assumption breaking, on purpose. A real system facing this either forbids it "
            "by design, or needs a priority encoder - a genuinely different (and more complex) mechanism that picks a winner by priority "
            "rank instead of failing. That's a real, useful idea, but it's a topic for later, not something to build out here."
        )

    def _force_case(pattern_fn):
        # Runs as an on_click CALLBACK, which Streamlit executes BEFORE the
        # script reruns from the top - at this point none of this run's
        # checkbox widgets exist yet, so writing their backing session_state
        # keys here is safe. Doing this same write inline inside an
        # `if st.button(...):` body (the previous, broken approach) crashes,
        # because the checkboxes above already instantiated with those exact
        # keys earlier in that same run.
        for i in range(n_inputs):
            st.session_state[f"{key}_in{i}"] = pattern_fn(i)
        st.session_state[f"{key}_active__touched"] = True

    st.divider()
    st.markdown("**Try each case deliberately**")
    b1, b2, b3 = st.columns(3)
    with b1:
        st.button("One active (valid)", key=f"{key}_case_one", on_click=_force_case, args=(lambda i: i == 1,))
    with b2:
        st.button("Zero active", key=f"{key}_case_zero", on_click=_force_case, args=(lambda i: False,))
    with b3:
        st.button("Two active (ambiguous)", key=f"{key}_case_two", on_click=_force_case, args=(lambda i: i in (0, 2),))

    # Toggling an input checkbox directly, or using one of the three
    # deliberate-case buttons, is the required interaction - the
    # starting all-zero reading is not.
    if interaction_tracking.was_touched(f"{key}_active"):
        _mark(instance_id)


def _render_compare(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚖️ Decoder vs. DEMUX (Data Tied to 1), Side by Side")
    key = f"decenc_{instance_id}_compare"
    k = config.get("input_bits", 2)
    n = 1 << k
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Operate a {k}-bit decoder and a 1-to-{n} DEMUX on the SAME select bits, with the DEMUX's data input "
            "permanently fixed at 1. Compare their output patterns directly.",
            why="A decoder's concept text claims a DEMUX with its data line tied to 1 behaves exactly like a decoder - "
            "worth actually checking, not just reading.",
        )
    st.session_state[key] = True

    touch = interaction_tracking.make_touch_callback(f"{key}_bits")
    cols = st.columns(k)
    bits = []
    for i, col in enumerate(cols):
        with col:
            bits.append(int(st.checkbox(f"b{k - 1 - i}", key=f"{key}_b{i}", on_change=touch)))

    dec_result = decoder_outputs(tuple(bits))
    demux_result = demux_route(1, tuple(bits), n)

    left, right = st.columns(2)
    with left:
        st.markdown(f"**Decoder** (code `{dec_result['input_pattern']}` in)")
        row_str = "  ".join(("[●]" if v else " · ") for v in dec_result["outputs"])
        st.code(f"Outputs: {row_str}", language=None)
    with right:
        st.markdown(f"**DEMUX** (data=1, select `{demux_result['select_pattern']}`)")
        row_str = "  ".join(("[●]" if v else " · ") for v in demux_result["outputs"])
        st.code(f"Outputs: {row_str}", language=None)

    identical = dec_result["outputs"] == demux_result["outputs"]
    if identical:
        st.success("Identical output patterns for every select value - a DEMUX with its data line fixed at 1 really does behave exactly like a decoder.")
    else:
        st.error("These don't match - that would indicate a real defect in one of the two engines, since the claim being tested says they always should.")
    guidance_panel.render_explanation(
        "They aren't the SAME mechanism, though: the DEMUX still has an actual data input (routing whatever value is "
        "there, currently forced to 1), while the decoder never had a data value to route at all - tying the DEMUX's "
        "data to 1 makes the two coincide in behavior, without making them the same thing."
    )

    # Changing the shared select bits away from their starting all-zero
    # pattern is the required interaction - both panels rendering at the
    # default reading is not.
    if interaction_tracking.was_touched(f"{key}_bits"):
        _mark(instance_id)
