"""Hazard Lab: the Arc 6 engine for Experience 6.4.

    dependency_trace - a real producer/consumer pair (ADD then SUB using
                        its result) traced cycle by cycle with forwarding
                        OFF, so the learner sees the raw conflict - I2
                        needs R1 in ITS EX stage, but I1 hasn't produced
                        it yet - BEFORE any hazard vocabulary is used.

TECHNOLOGY NOTE: reuses pipeline_model.render_timeline_html (see its own
docstring for the full technology evaluation) - the same grid, here with
forwarding disabled so the conflict is visible as an actual stall in the
trace, not just described.

    Arc 6 experience 6.4
          v
    components.computer_architecture.pipeline_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.pipeline_model import simulate_pipeline, render_timeline_html


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "dependency_trace")
    renderer = {"dependency_trace": _render_dependency}.get(mode)
    if renderer is None:
        st.error(f"Unknown hazard_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "hazardlab")


def _render_dependency(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔗 Can I2 Use a Value I1 Hasn't Produced Yet?")
    key = f"hazardlab_{instance_id}_dep"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "I1: ADD R1, R2, R3 computes a brand-new value for R1. I2: SUB R4, R1, R5 needs that exact value, immediately after. "
            "Predict: when I2 reaches the point where it needs R1, has I1 actually produced it yet?",
            why="This is the plainest possible instruction-overlap conflict - it has nothing to do with wrong answers or broken hardware, only with WHEN a value becomes available.",
        )
    st.session_state[key] = True

    i1 = config.get("i1", "ADD R1, R2, R3")
    i2 = config.get("i2", "SUB R4, R1, R5")
    st.code(f"I1: {i1}\nI2: {i2}", language=None)

    prediction = st.radio(
        "When I2 reaches its own EX stage (where it needs R1's value), has I1 already produced that value?",
        ["Yes - I1 finishes with plenty of time to spare", "No - I1 is still in the pipeline itself, one stage ahead, when I2 needs the value"],
        key=f"{key}_predict", index=None,
    )

    if prediction is not None:
        interaction_tracking.mark_interacted(instance_id, "hazardlab")
        program = {100: i1, 101: i2}
        schedule = simulate_pipeline(program, 100, forwarding=False, registers=config.get("registers", {2: 10, 3: 20, 5: 1}))
        st.markdown("**The real cycle-by-cycle trace (no shortcut path enabled yet)**")
        st.markdown(render_timeline_html(schedule), unsafe_allow_html=True)

        if prediction.startswith("No"):
            guidance_panel.render_success(
                "Correct. Look at the trace: when I2 (the consumer) is ready for its own EX stage, I1 (the producer) is only just now in MEM - "
                "its result exists, but it's sitting in a pipeline register I2's EX stage has no path to yet, so the machine must stall."
            )
        else:
            guidance_panel.render_think_again(
                "Look at the trace above - I2's EX would need to happen the cycle right after I1's own EX, but I1's result isn't written back "
                "for two more cycles yet. Without a shortcut, I2 has nowhere safe to get the value from."
            )

        st.divider()
        st.markdown("**Naming what you just found**")
        st.markdown(
            "- I1 is the **producer** (it creates R1's new value).\n"
            "- I2 is the **consumer** (it needs to read that value).\n"
            "- This is a real **dependency** between two instructions that are now overlapping in the pipeline.\n"
            "- Because I2 reads a register I1 writes, and I2 comes AFTER I1 in program order, this specific shape has a name: "
            "**RAW - Read After Write**. I2 tries to Read a register After I1 Writes it, before that write has actually happened yet."
        )
        st.caption(
            "In this course's simple in-order pipeline, RAW is the hazard that actually matters - a later instruction reading a register an "
            "earlier one hasn't produced yet. (The reverse orderings - a later instruction overwriting a value an earlier one hasn't read yet, "
            "or two instructions racing to write the same register - are called WAR and WAW; they matter in pipelines that can reorder "
            "instructions, which this in-order design never does, so they simply cannot occur here.)"
        )
        st.divider()
        st.markdown("**The formal name for the problem this creates**")
        st.info(
            "A **data hazard** is exactly this: overlapping two instructions would produce a WRONG result (or force a stall to avoid one) because "
            "of a real dependency between them. The trace above stalled to stay correct - that stall is the actual cost of this specific RAW "
            "hazard, in THIS pipeline, with no other mechanism yet in place to avoid it."
        )
