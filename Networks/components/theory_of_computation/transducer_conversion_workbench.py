"""Arc 5 TOC-5.6's Moore<->Mealy conversion piece + Sandbox conversion
workshop (spec S41). Small, controlled examples only (spec S76: 2-6
states) - this never becomes a general arbitrary-size conversion tool.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import moore_mealy_graph as mmg
from components.theory_of_computation import toc_mealy_model as me
from components.theory_of_computation import toc_moore_model as mo
from components.theory_of_computation import toc_transducer_conversion as conv

_NAMESPACE = "toc_transducer_conversion"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "moore_to_mealy")
    if mode == "moore_to_mealy":
        _render_moore_to_mealy(config)
    elif mode == "mealy_to_moore":
        _render_mealy_to_moore(config)
    else:
        st.error(f"Unknown transducer_conversion_workbench mode: '{mode}'")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_moore_to_mealy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    moore = mo.MOORE_PARITY
    st.markdown("#### ➡️ Convert Moore → Mealy")
    st.markdown("**Original Moore machine** (output on state):")
    st.plotly_chart(mmg.render_moore_figure(moore), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_moore_fig")
    if st.button("Convert", key=f"{instance_id}_convert"):
        st.session_state[f"{instance_id}_converted"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if st.session_state.get(f"{instance_id}_converted"):
        result = conv.moore_to_mealy(moore)
        st.markdown("**Resulting Mealy machine** (output attached to the incoming transition):")
        st.plotly_chart(mmg.render_mealy_figure(result.mealy), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_mealy_fig")
        st.warning(result.timing_note)
        test_input = st.selectbox("Compare outputs for input:", ["1", "101", "1010"], key=f"{instance_id}_test")
        moore_out = mo.output_sequence(mo.run_trace(moore, test_input))
        mealy_out = me.output_sequence(me.run_trace(result.mealy, test_input))
        st.markdown(f"Moore output: `{moore_out}` (length {len(moore_out)})")
        st.markdown(f"Mealy output: `{mealy_out}` (length {len(mealy_out)})")
        st.caption("Notice: dropping Moore's first (initial) entry aligns exactly with the Mealy sequence.")
    if is_complete(instance_id):
        st.caption("✓ Performed a Moore → Mealy conversion and inspected the timing alignment.")


def _render_mealy_to_moore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    mealy = conv.MEALY_NEEDS_SPLITTING
    st.markdown("#### ➡️ Convert Mealy → Moore")
    st.markdown("**Original Mealy machine** (output on transitions):")
    st.plotly_chart(mmg.render_mealy_figure(mealy), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_mealy_fig")

    incoming: dict[str, set[str]] = {}
    for (s, a), dest in mealy.transitions.items():
        incoming.setdefault(dest, set()).add(mealy.transition_output[(s, a)])
    conflicted = [s for s, outs in incoming.items() if len(outs) > 1]
    st.markdown(f"**Inspect incoming outputs per state:** " + "  ·  ".join(f"`{s}`: {sorted(incoming.get(s, set()))}" for s in mealy.states))
    if conflicted:
        st.info(f"State(s) {conflicted} receive DIFFERENT required outputs on different incoming transitions - a single Moore state cannot carry two outputs at once.")

    if st.button("Convert (with state splitting where needed)", key=f"{instance_id}_convert"):
        st.session_state[f"{instance_id}_converted"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if st.session_state.get(f"{instance_id}_converted"):
        result = conv.mealy_to_moore(mealy)
        st.markdown("**Resulting Moore machine:**")
        st.plotly_chart(mmg.render_moore_figure(result.moore), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_moore_fig")
        for note in result.split_notes:
            st.warning(note)
        st.caption(result.timing_note)
        test_input = st.selectbox("Compare outputs for input:", ["a", "ab", "aba", "bab"], key=f"{instance_id}_test")
        mealy_out = me.output_sequence(me.run_trace(mealy, test_input))
        moore_out = mo.output_sequence(mo.run_trace(result.moore, test_input))[1:]
        st.markdown(f"Original Mealy output: `{mealy_out}`")
        st.markdown(f"Converted Moore output (after dropping its own initial entry): `{moore_out}`")
        st.success("Match.") if mealy_out == moore_out else st.error("Mismatch - inspect the split states above.")
    if is_complete(instance_id):
        st.caption("✓ Performed a Mealy → Moore conversion and saw why state splitting was necessary.")
