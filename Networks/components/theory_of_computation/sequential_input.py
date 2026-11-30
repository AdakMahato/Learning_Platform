"""TOC-2.1: sequential input arrival and the naive full-history memory
problem (Arc 2 spec S8-S11).

Modes via config["mode"]:
    "arrival"       - stepwise reveal of a string arriving one symbol at a
                      time; only the read portion is shown, the rest is
                      visibly hidden (never continuous animation).
    "naive_memory"  - shows a naive "remember everything read so far"
                      memory growing in lockstep with the input, then
                      poses (without yet answering) whether all of it is
                      actually needed.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_memory_model as mm

_NAMESPACE = "toc_sequential_input"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    if mode == "arrival":
        _render_arrival(config)
    elif mode == "naive_memory":
        _render_naive_memory(config)
    else:
        st.error(f"Unknown sequential_input mode: '{mode}'")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_arrival(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    full = config.get("full_string", "101101")
    case_id = config.get("case_id", "case_a")
    case = mm.ALL_MEMORY_CASES[case_id]

    st.markdown("#### 📥 The String Starts Arriving")
    st.caption(
        "In your Arc 1 investigation, you decided whether a COMPLETE string belonged to the "
        "language. Now the string arrives one symbol at a time - the machine has to decide "
        "using only the part of the input it has seen so far."
    )
    st.caption(f"Alphabet: Σ = {{{', '.join(case.alphabet)}}}")

    default_step = 0
    step = st.slider("Symbols read so far:", 0, len(full), default_step, key=f"{instance_id}_step")
    cols = st.columns(len(full))
    for i, (col, ch) in enumerate(zip(cols, full)):
        with col:
            if i < step:
                st.markdown(f"### `{ch}`")
            else:
                st.markdown("### `·`")
    read_part = full[:step]
    st.caption(
        f"The part of the input the machine has seen so far: "
        f"{read_part if read_part else '(nothing yet)'}. The rest is hidden - the machine "
        f"cannot look ahead."
    )

    if interaction_tracking.track_change(f"{instance_id}_step_track", step, default_step):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Watched the input arrive symbol by symbol.")


def _render_naive_memory(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    full = config.get("full_string", "101101")

    st.markdown("#### 🗃️ What If the Machine Remembers Everything?")
    st.markdown("**What if the machine simply remembers everything it has seen?**")

    default_step = 1
    step = st.slider("Symbols read so far:", 1, len(full), default_step, key=f"{instance_id}_step")
    prefix = full[:step]

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Input read so far**")
        st.code(prefix, language=None)
        st.caption(f"length: {len(prefix)}")
    with col2:
        st.markdown("**Memory retained (naive: everything)**")
        st.code(prefix, language=None)
        st.caption(f"amount retained: {len(prefix)} symbols")

    st.markdown(
        "As the input grows, this naive memory grows right along with it - one symbol in, "
        "one symbol added to memory, forever."
    )
    st.markdown("**Do we actually need to remember all of this?**")
    st.caption(
        "There may be a smaller summary that captures everything the machine still needs. "
        "Hold that question - the next investigation answers it."
    )

    if interaction_tracking.track_change(f"{instance_id}_step_track", step, default_step):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Observed naive memory growing with the input.")
