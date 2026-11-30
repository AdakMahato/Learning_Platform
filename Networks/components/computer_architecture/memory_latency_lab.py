"""Memory Latency Lab: the Arc 7 engine for Experience 7.1.

    pipeline_wait      - a LOAD in the Arc 6 pipeline, with memory access
                        taking far longer than one cycle - the pipeline
                        stage timeline shown genuinely stalled, waiting.
    locality_discovery - two real access sequences, classified by the
                        actual cache_model.classify_locality() function,
                        with the learner asked to describe the pattern
                        BEFORE spatial/temporal locality are named.

TECHNOLOGY NOTE: reuses pipeline_model.render_timeline_html for the
pipeline-wait grid (same proven technique from Arc 6); the locality
visualization uses plain st.code / st.metric - a short list of addresses
needs no layout engine.

    Arc 7 experience 7.1
          v
    components.computer_architecture.pipeline_model / cache_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.pipeline_model import simulate_pipeline, render_timeline_html
from components.computer_architecture.cache_model import classify_locality


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "pipeline_wait")
    renderer = {"pipeline_wait": _render_pipeline_wait, "locality_discovery": _render_locality}.get(mode)
    if renderer is None:
        st.error(f"Unknown memory_latency_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "memlatency")


def _render_pipeline_wait(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⏳ The CPU Is Waiting Again")
    key = f"memlatency_{instance_id}_wait"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Arc 6 kept the pipeline moving by overlapping instructions. Here's a LOAD, moving through that same pipeline. Step through it and "
            "watch what happens when its MEM stage needs to reach all the way out to main memory.",
            why="Your Arc 6 pipeline assumed every stage takes one cycle - but a real memory access from a fast CPU can take dozens of cycles, not one.",
        )
    st.session_state[key] = True

    program = {100: "LOAD R1, [20]", 101: "ADD R2, R1, R3", 102: "SUB R4, R2, R3"}
    memory_cycles = config.get("memory_wait_cycles", 20)
    st.markdown(f"**Teaching assumption for this activity:** every ordinary pipeline stage still takes 1 cycle, but THIS LOAD's actual memory access takes **{memory_cycles} cycles**, not 1 - a deliberately extreme number, chosen to make the wait impossible to miss.")

    schedule = simulate_pipeline(program, 100, forwarding=True)
    if f"{key}_step" not in st.session_state:
        st.session_state[f"{key}_step"] = 1
    total = len(schedule["trace"])
    cur = min(st.session_state[f"{key}_step"], total)

    b1, b2 = st.columns(2)
    with b1:
        if st.button("▶ STEP", key=f"{key}_next", disabled=cur >= total):
            st.session_state[f"{key}_step"] = cur + 1
            interaction_tracking.mark_interacted(instance_id, "memlatency")
            st.rerun()
    with b2:
        if st.button("↺ RESET", key=f"{key}_reset"):
            st.session_state[f"{key}_step"] = 1
            st.rerun()

    st.markdown(render_timeline_html({"trace": schedule["trace"][:cur], "journeys": schedule["journeys"]}), unsafe_allow_html=True)

    if cur >= total:
        st.divider()
        st.error(
            f"In this teaching pipeline's normal timing, this whole 3-instruction program finished in {total} cycles. "
            f"But the LOAD's real memory access alone would cost {memory_cycles} cycles if paid in full every single time - "
            f"the ADD and SUB behind it would sit stalled that entire time, doing nothing, if nothing better existed."
        )
        st.markdown("**The real question this creates**")
        st.info("How can we keep the information the CPU commonly needs physically closer, so most accesses don't pay this full cost?")


def _render_locality(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔎 What Pattern Do You See?")
    key = f"memlatency_{instance_id}_locality"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Two real address sequences below. For each, describe the pattern in your own words before anything is named.",
            why="Real programs don't touch memory randomly - recognizing the actual shape of their access patterns is what makes a cache worth building at all.",
        )
    st.session_state[key] = True

    seq1 = config.get("sequence_1", [100, 101, 102, 103, 104, 105])
    seq2 = config.get("sequence_2", [200, 500, 200, 500, 200, 500])

    st.markdown(f"**Sequence 1:** `{seq1}`")
    desc1 = st.radio("What pattern do you see in Sequence 1?",
                      ["Completely random addresses, no pattern", "Each address is very close to the one before it", "The same few addresses keep repeating"],
                      key=f"{key}_desc1", index=None)
    st.markdown(f"**Sequence 2:** `{seq2}`")
    desc2 = st.radio("What pattern do you see in Sequence 2?",
                      ["Completely random addresses, no pattern", "Each address is very close to the one before it", "The same few addresses keep repeating"],
                      key=f"{key}_desc2", index=None)

    if desc1 is not None and desc2 is not None:
        interaction_tracking.mark_interacted(instance_id, "memlatency")
        loc1 = classify_locality(seq1)
        loc2 = classify_locality(seq2)
        st.divider()
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Sequence 1, named**")
            st.code(f"Consecutive differences: {loc1['diffs']}", language=None)
            st.success("**Spatial locality**: nearby addresses are accessed close together in time.")
        with c2:
            st.markdown("**Sequence 2, named**")
            st.code(f"Repeat counts: {loc2['repeat_counts']}", language=None)
            st.success("**Temporal locality**: the SAME address is accessed again soon after.")
        guidance_panel.render_explanation(
            "Sequence 1 is what a program reading through an array, one element after another, looks like - spatial locality. "
            "Sequence 2 is what a program repeatedly using the same variable or loop counter looks like - temporal locality. "
            "Real programs usually show both at once, which is exactly why a cache is worth building."
        )
        st.divider()
        st.markdown("**Try a third pattern**")
        seq3 = config.get("sequence_3", [10, 200, 45, 900, 12, 300])
        st.markdown(f"**Sequence 3:** `{seq3}`")
        choice3 = st.radio("Classify Sequence 3:", ["Spatial", "Temporal", "Both", "Neither"], key=f"{key}_desc3", index=None)
        if choice3 is not None:
            loc3 = classify_locality(seq3)
            actual = "Both" if (loc3["spatial"] and loc3["temporal"]) else ("Spatial" if loc3["spatial"] else ("Temporal" if loc3["temporal"] else "Neither"))
            if choice3 == actual:
                st.success(f"Correct - Sequence 3 has {actual.lower()} locality (or none), confirmed by the real address differences: {loc3['diffs']}.")
            else:
                st.error(f"Not quite - the real classification is **{actual}**, based on the actual address differences: {loc3['diffs']} and repeat counts: {loc3['repeat_counts']}.")
