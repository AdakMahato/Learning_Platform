"""QoS fundamentals: the opening scenario, queue formation, congestion vs. QoS, and application needs.

    Workshop / Sandbox
          v
    components.computer_networks.qos_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components import numeric_predict
from components.computer_networks.qos_model import offered_load_summary, queue_backlog_growth_mb

_OPENING_TRAFFIC: dict[str, float] = {"Voice (VoIP)": 2, "Video conferencing": 35, "Interactive": 10, "Bulk file transfers": 60, "Backup": 30}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "opening_scenario")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown qos_fundamentals section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("qos_fund_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("qos_fund_instances", {})[instance_id] = True


# --- Section 1: Opening Scenario --------------------------------------


def _render_opening_scenario(instance_id: str) -> None:
    st.markdown("#### 🏫 100 Mbps, Five Applications, One Link")
    guidance_panel.render_task_intro(
        "Look at what's trying to use the campus's WAN link at 10:00 AM.",
        why="This exact tension - too much demand, not enough capacity - is what this entire Workshop exists to help you engineer around.",
        look_for="Whether the total actually fits through the link.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Link capacity:** `100 Mbps`")
    st.table({"Application": list(_OPENING_TRAFFIC.keys()), "Demand": [f"{v} Mbps" for v in _OPENING_TRAFFIC.values()]})

    st.markdown("**What happens when all of these applications want the link at the same time?**")
    answer = st.radio("Your prediction", ["Everything just fits, somehow", "Something has to give", "Not sure"], key=f"qos_fund_{instance_id}_predict", index=None)
    if answer == "Something has to give":
        st.caption("Let's calculate exactly how much - see the next section.")

    guidance_panel.render_next_step("Do the actual arithmetic.")


# --- Section 2: Offered Load Calculation --------------------------------


def _render_offered_load(instance_id: str) -> None:
    st.markdown("#### 🧮 Offered Load vs. Capacity")
    key = f"qos_fund_{instance_id}_offered"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Add up every application's demand yourself and compare it to the link's actual capacity, before checking.",
            why="This is the real arithmetic behind the entire scenario - not an approximation.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    result = offered_load_summary(_OPENING_TRAFFIC, 100)
    predict_key = f"{key}_predict"
    submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[(app, f"{demand} Mbps") for app, demand in _OPENING_TRAFFIC.items()] + [("Link capacity", "100 Mbps")],
        ask="What is the total offered load, and how much does it exceed the link's capacity?",
        fields=[
            {"label": "Total offered load", "field_key": "total", "correct": result["total_offered_mbps"], "unit": "Mbps", "tolerance": 0.5},
            {"label": "Excess over capacity", "field_key": "excess", "correct": result["excess_mbps"], "unit": "Mbps", "tolerance": 0.5},
        ],
        hints=["Add up every application's demand first.", "Then subtract the link's capacity from that total - a negative or zero result would mean everything fits."],
        formula="Total offered = sum of every application's demand\nExcess = Total offered - Capacity",
        derivation=[
            f"Total offered = {' + '.join(str(int(v)) for v in _OPENING_TRAFFIC.values())} = {result['total_offered_mbps']:.0f} Mbps",
            f"Excess = {result['total_offered_mbps']:.0f} - {result['capacity_mbps']:.0f} = {result['excess_mbps']:.0f} Mbps",
        ],
        result_line=f"Total = {result['total_offered_mbps']:.0f} Mbps, Excess = {result['excess_mbps']:.0f} Mbps",
        interpretation=(
            f"Something has to happen to that {result['excess_mbps']:.0f} Mbps of excess demand: packets wait, queues grow, "
            "packets may eventually be dropped, and different applications experience the consequences "
            "differently. This is exactly what creates the need for traffic management."
        ),
    )

    if submitted:
        st.error(f"The network cannot send {result['total_offered_mbps']:.0f} Mbps through a {result['capacity_mbps']:.0f} Mbps link at the same instant.")
        guidance_panel.render_next_step("See exactly where that excess traffic actually goes.")


# --- Section 3: The Queue ------------------------------------------------


def _render_the_queue(instance_id: str) -> None:
    st.markdown("#### 📥 What Happens to Excess Traffic?")
    key = f"qos_fund_{instance_id}_queue"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Increase the offered load and watch what happens to the queue.",
            why="A queue is the network's way of holding traffic that can't be sent immediately.",
            look_for="The point where the queue stops being stable and starts growing without bound.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    offered = st.select_slider("Offered load (Mbps)", options=[50, 100, 120, 150], value=100, key=f"{key}_load")
    capacity = 100
    if offered < capacity:
        st.success(f"Offered ({offered} Mbps) < capacity ({capacity} Mbps): queue stays small/empty.")
    elif offered == capacity:
        st.warning(f"Offered ({offered} Mbps) = capacity ({capacity} Mbps): queue stays near-stable, right at the edge.")
    else:
        st.error(f"Offered ({offered} Mbps) > capacity ({capacity} Mbps): the queue grows, and keeps growing as long as this persists.")

    guidance_panel.render_next_step("Put a real number on exactly how fast that backlog grows.")


# --- Section 4: Queue Growth Calculation --------------------------------


def _render_queue_growth(instance_id: str) -> None:
    st.markdown("#### 📈 Queue Growth Calculation")
    key = f"qos_fund_{instance_id}_growth"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Predict how much backlog builds up over time at a given arrival rate, before checking.",
            why="This is a simplified educational model - real queue behavior depends on packet timing, buffer size, and scheduling - but the core relationship (sustained excess accumulates) is real.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    predict_arrival, predict_duration = 130, 8
    predict_backlog = queue_backlog_growth_mb(predict_arrival, 100, predict_duration)
    predict_key = f"{key}_predict"
    submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[("Arrival rate", f"{predict_arrival} Mbps"), ("Link capacity", "100 Mbps"), ("Duration", f"{predict_duration} seconds")],
        ask="How much backlog (in Mb) has accumulated after this duration, assuming the excess simply queues up?",
        fields=[{"label": "Backlog", "field_key": "backlog", "correct": predict_backlog, "unit": "Mb", "tolerance": 1}],
        hints=["First find how much traffic exceeds capacity per second.", "Backlog = excess rate × duration."],
        formula="Excess = Arrival rate - Capacity\nBacklog = Excess × Duration",
        derivation=[
            f"Excess = {predict_arrival} - 100 = {predict_arrival - 100} Mbps",
            f"Backlog over {predict_duration}s = {predict_arrival - 100} × {predict_duration} = {predict_backlog:.0f} Mb",
        ],
        result_line=f"{predict_backlog:.0f} Mb",
        interpretation="As long as arrivals keep exceeding capacity, this backlog keeps growing without bound - it only stops growing once arrivals drop back to or below capacity.",
    )

    if submitted:
        st.markdown("**▶ Explore dynamically**")
        arrival = st.slider("Arrival rate (Mbps)", 100, 150, 120, key=f"{key}_arrival")
        duration = st.select_slider("Duration (seconds)", options=[1, 5, 10], value=5, key=f"{key}_duration")
        backlog = queue_backlog_growth_mb(arrival, 100, duration)
        st.code(f"Excess = {arrival} - 100 = {arrival - 100} Mbps\nBacklog over {duration}s = {arrival - 100} × {duration} = {backlog:.0f} Mb", language=None)
        guidance_panel.render_next_step("Learn the crucial distinction: does QoS actually fix this problem, or just manage it?")


# --- Section 5: Congestion vs. QoS ---------------------------------------


def _render_congestion_vs_qos(instance_id: str) -> None:
    st.markdown("#### ⚖️ Congestion vs. QoS")
    guidance_panel.render_task_intro(
        "Read this distinction carefully before anything else in this Workshop.",
        why="This is the single most important misconception this Workshop needs to prevent.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Congestion:** demand exceeds available capacity, creating contention.")
    st.markdown("**QoS:** how traffic is treated/managed under those conditions.")
    st.error("**QoS does NOT create bandwidth.** A 100 Mbps link stays a 100 Mbps link, no matter what QoS policy runs on it.")
    st.info("Instead, QoS decides *how* that fixed 100 Mbps is managed: which traffic is served first, how traffic is paced, how excess is handled, how queues are managed.")

    guidance_panel.render_next_step("See why different applications actually need different treatment in the first place.")


# --- Section 6: Why Applications Care Differently -----------------------


def _render_why_apps_differ(instance_id: str) -> None:
    st.markdown("#### 📞🎥🌐📥 Why Applications Care Differently")
    guidance_panel.render_task_intro(
        "Think through whether every packet should receive identical treatment.",
        why="Different applications genuinely have different sensitivities - this motivates everything from classification through scheduling.",
    )
    _mark_interacted(instance_id)

    st.markdown("**📞 Voice:** very sensitive to delay/jitter/loss.")
    st.markdown("**🎥 Video:** sensitive to delay/loss, often bandwidth-intensive.")
    st.markdown("**🌐 Interactive data:** cares about responsiveness.")
    st.markdown("**📥 Bulk transfer:** often more tolerant of delay, though throughput still matters.")
    st.caption("No application is *always* more important in every organization - QoS policy depends on actual business/application requirements, not a universal ranking.")

    guidance_panel.render_next_step("Connect this directly to latency vs. throughput trade-offs from the earlier performance story.")


_SECTION_RENDERERS = {
    "opening_scenario": _render_opening_scenario,
    "offered_load": _render_offered_load,
    "the_queue": _render_the_queue,
    "queue_growth": _render_queue_growth,
    "congestion_vs_qos": _render_congestion_vs_qos,
    "why_apps_differ": _render_why_apps_differ,
}