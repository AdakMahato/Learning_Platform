"""Scheduling: priority queuing (with real starvation), weighted/fair scheduling, and the trade-off.

    Workshop / Sandbox
          v
    components.computer_networks.qos_model.schedule_priority / schedule_weighted - real
    allocation algorithms, not narrated outcomes
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.qos_model import schedule_priority, schedule_weighted


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "priority_queuing")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown qos_scheduling section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("qos_sched_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("qos_sched_instances", {})[instance_id] = True


# --- Section 1: Priority Queuing --------------------------------------


def _render_priority_queuing(instance_id: str) -> None:
    st.markdown("#### 🥇 Priority Queuing")
    guidance_panel.render_task_intro(
        "Read through how a scheduler can serve one traffic class ahead of others.",
        why="This directly solves the FIFO problem from earlier - voice no longer has to wait behind bulk downloads.",
    )
    _mark_interacted(instance_id)

    st.markdown("**High Priority:** Voice")
    st.markdown("**Normal:** Video")
    st.markdown("**Best Effort:** Web")
    st.markdown("**Bulk:** Downloads")
    st.info("The scheduler always selects the highest-priority non-empty queue first.")
    st.warning("**But:** if high-priority traffic is unrestricted, lower-priority traffic can starve entirely. This trade-off is real, not hypothetical - see the next section.")

    guidance_panel.render_next_step("See exactly when that starvation actually happens, with real numbers.")


# --- Section 2: Priority Queue Calculation (real starvation demo) --------


def _render_priority_calculation(instance_id: str) -> None:
    st.markdown("#### 🧮 Priority Scheduling: Watch Starvation Happen")
    key = f"qos_sched_{instance_id}_priority_calc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Increase voice traffic and watch what happens to bulk's actual service.",
            why="This is a real scheduling algorithm, genuinely computed - not a narrated outcome.",
            look_for="The exact point where bulk traffic's service drops to zero.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    voice_demand = st.slider("Voice demand (Mbps)", 20, 100, 20, key=f"{key}_voice")
    bulk_demand = 100 - (voice_demand - 20) if voice_demand > 20 else 80
    st.markdown(f"**Voice demand:** {voice_demand} Mbps  •  **Bulk demand:** {bulk_demand} Mbps  •  **Link capacity:** 100 Mbps")

    result = schedule_priority({"voice": voice_demand, "bulk": bulk_demand}, ["voice", "bulk"], 100)
    st.code(f"Voice served: {result['served_mbps']['voice']:.0f} Mbps\nBulk served: {result['served_mbps']['bulk']:.0f} Mbps", language=None)
    if "bulk" in result["starved_classes"]:
        st.error("Bulk traffic is completely starved - it receives zero service while voice consumes the entire link.")
    else:
        st.success("Bulk traffic still receives some service.")

    guidance_panel.render_explanation(
        "Priority is a **policy decision**, not a free improvement. It genuinely helps the "
        "prioritized class's latency under congestion, but uncontrolled strict priority can starve "
        "everything else - exactly what you just watched happen."
    )
    guidance_panel.render_next_step("Meet a scheduling approach specifically designed to avoid this all-or-nothing outcome.")


# --- Section 3: Weighted / Fair Scheduling --------------------------------


def _render_weighted_scheduling(instance_id: str) -> None:
    st.markdown("#### ⚖️ Weighted / Fair Scheduling")
    key = f"qos_sched_{instance_id}_weighted"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Assign weights to voice, video, and bulk, and watch the resulting service split, genuinely computed.",
            why="Weighted scheduling allocates capacity proportionally rather than all-or-nothing - a real alternative to strict priority.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    col1, col2, col3 = st.columns(3)
    with col1:
        voice_w = st.slider("Voice weight", 1, 10, 4, key=f"{key}_vw")
    with col2:
        video_w = st.slider("Video weight", 1, 10, 3, key=f"{key}_vidw")
    with col3:
        bulk_w = st.slider("Bulk weight", 1, 10, 1, key=f"{key}_bw")

    demands = {"voice": 100, "video": 100, "bulk": 100}
    weights = {"voice": voice_w, "video": video_w, "bulk": bulk_w}
    served = schedule_weighted(demands, weights, 100)
    st.table({"Class": list(served.keys()), "Weight": [voice_w, video_w, bulk_w], "Service received (Mbps)": [f"{v:.1f}" for v in served.values()]})

    guidance_panel.render_explanation(
        "Unlike strict priority, **every class still receives some service**, proportional to its "
        "weight relative to the others - no single class can completely starve another under "
        "sustained contention. This isn't automatically \"better\" than priority; it's a different "
        "policy with a different trade-off."
    )
    guidance_panel.render_next_step("Compare both approaches directly against the same objectives.")


# --- Section 4: Fairness vs. Latency Trade-off ----------------------------


def _render_fairness_vs_latency(instance_id: str) -> None:
    st.markdown("#### 🎯 Fairness vs. Latency")
    guidance_panel.render_task_intro(
        "Compare strict priority against weighted scheduling on the same objectives.",
        why="\"Best\" genuinely depends on what you're optimizing for - there's no universally correct answer.",
    )
    _mark_interacted(instance_id)

    st.table({
        "": ["Voice latency", "Bulk throughput", "Starvation risk"],
        "Strict priority": ["Lowest possible", "Can drop to zero", "Real, if voice is unrestricted"],
        "Weighted scheduling": ["Higher than strict priority", "Always gets some share", "None, by design"],
    })

    guidance_panel.render_explanation(
        "If minimizing voice latency is the only goal, strict priority wins. If guaranteeing every "
        "class *some* service matters more, weighted scheduling wins. Neither is universally "
        "correct - the right choice depends on your actual objectives, exactly what a network "
        "engineer has to reason through."
    )
    guidance_panel.render_next_step("Learn the mechanisms that control traffic *before* it even reaches the scheduler: shaping and policing.")


_SECTION_RENDERERS = {
    "priority_queuing": _render_priority_queuing,
    "priority_calculation": _render_priority_calculation,
    "weighted_scheduling": _render_weighted_scheduling,
    "fairness_vs_latency": _render_fairness_vs_latency,
}