"""Shared network-conditions dashboard for the gaming-lag story.

Owns ONE shared "network conditions" state per story instance, and
derives every displayed metric (latency, RTT, loss, jitter, throughput,
queue status, game experience rating) from that single state using the
exact same pure formulas already built and tested in
components.computer_networks.network_performance - never independently-chosen decorative
numbers.

    Story stages
          v
    Shared conditions state (this module) - one dict per instance_id
          v
    components.computer_networks.network_performance's pure functions - the actual delay/
    queue/throughput math, reused, not duplicated
          v
    This module's own pure functions - derive the dashboard's metrics and
    qualitative game-experience rating from that math
          v
    Streamlit rendering - the only UI-aware part of this module

Reusable beyond the gaming story only in the sense that the underlying
conditions/metrics shape is generic - but the "game experience" framing
is specific to this story, so this module isn't registered as a general
Sandbox tool the way network_performance itself is.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks import network_performance

# --- Shared conditions state (pure logic, no Streamlit) --------------------

DEFAULT_CONDITIONS: dict[str, float] = {
    "bandwidth_mbps": 500.0,
    "packet_size_bytes": 1200.0,
    "distance_km": 1500.0,
    "processing_delay_ms": 0.5,
    "offered_load_pct": 30.0,
    "queue_size": 50.0,
    "loss_probability": 0.005,
    "jitter_variability_ms": 4.0,
}


def get_conditions(instance_id: str) -> dict[str, float]:
    """Return this story instance's shared network conditions, creating
    them from DEFAULT_CONDITIONS on first access. This is the ONE state
    every dashboard view, experiment stage, and the final diagnostic
    challenge all read from and write to - there is no second, unrelated
    copy anywhere in the story.
    """
    all_instances = st.session_state.setdefault("game_network_conditions", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = dict(DEFAULT_CONDITIONS)
    return all_instances[instance_id]


def set_conditions(instance_id: str, **overrides: float) -> None:
    """Update one story instance's shared conditions in place."""
    conditions = get_conditions(instance_id)
    conditions.update(overrides)


def reset_conditions(instance_id: str) -> None:
    all_instances = st.session_state.setdefault("game_network_conditions", {})
    all_instances[instance_id] = dict(DEFAULT_CONDITIONS)


def compute_metrics(conditions: dict[str, float]) -> dict[str, float]:
    """Derive every dashboard metric from the shared conditions, using
    components.computer_networks.network_performance's own pure formulas throughout - the
    same math the Delay Breakdown, RTT, Bandwidth vs. Throughput, and
    Congestion sections use, applied here to one consistent scenario
    instead of scattered independent widget state.
    """
    trans = network_performance.transmission_delay_ms(
        conditions["packet_size_bytes"], conditions["bandwidth_mbps"]
    )
    prop = network_performance.propagation_delay_ms(conditions["distance_km"])
    utilization = conditions["offered_load_pct"] / 100
    queue_delay = network_performance.queuing_delay_ms(utilization, trans)
    latency_ms = network_performance.total_delay_ms(
        trans, prop, conditions["processing_delay_ms"], queue_delay
    )
    rtt_ms = latency_ms * 2
    throughput_mbps = network_performance.effective_throughput_mbps(
        conditions["bandwidth_mbps"], conditions["loss_probability"], utilization
    )
    avg_queue_length = network_performance.average_queue_length(utilization)

    if avg_queue_length == float("inf") or avg_queue_length > conditions["queue_size"]:
        queue_status = "Overflowing"
    elif utilization > 0.75:
        queue_status = "Building up"
    else:
        queue_status = "Normal"

    return {
        "transmission_delay_ms": trans,
        "propagation_delay_ms": prop,
        "processing_delay_ms": conditions["processing_delay_ms"],
        "queuing_delay_ms": queue_delay,
        "latency_ms": latency_ms,
        "rtt_ms": rtt_ms,
        "loss_pct": conditions["loss_probability"] * 100,
        "jitter_ms": conditions["jitter_variability_ms"],
        "throughput_mbps": throughput_mbps,
        "queue_status": queue_status,
        "utilization_pct": utilization * 100,
    }


def rate_game_experience(metrics: dict[str, float]) -> dict[str, str]:
    """Derive a qualitative responsiveness/stability rating from the same
    metrics the numeric dashboard shows - an illustrative simplification
    (see the "educational model" note in the rendered dashboard), not a
    real game-engine latency budget.
    """
    if metrics["rtt_ms"] < 100:
        responsiveness = "🟢 Good"
    elif metrics["rtt_ms"] < 200:
        responsiveness = "🟡 Fair"
    else:
        responsiveness = "🔴 Poor"

    if metrics["jitter_ms"] < 10 and metrics["loss_pct"] < 1:
        stability = "🟢 Good"
    elif metrics["jitter_ms"] < 30 and metrics["loss_pct"] < 3:
        stability = "🟡 Fair"
    else:
        stability = "🔴 Poor"

    if any("🔴" in s for s in (responsiveness, stability)):
        overall = "Needs investigation"
    elif any("🟡" in s for s in (responsiveness, stability)):
        overall = "Playable, but not ideal"
    else:
        overall = "Good"

    return {"responsiveness": responsiveness, "stability": stability, "overall": overall}


# --- Rendering --------------------------------------------------------


def render(config: dict[str, Any] | None = None) -> None:
    """Render the persistent game network status dashboard.

    config:
        instance_id: namespaces the shared conditions state (default "default").
        adjustable: if True, show controls for the student to change
            conditions directly from the dashboard (default False - most
            story stages instead change conditions via a specific guided
            experiment, then return here to see the effect).
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    adjustable = config.get("adjustable", False)
    conditions = get_conditions(instance_id)

    st.markdown("#### 🎮 Game Network Status")
    st.caption(
        "📐 Educational model: every value below is derived from one shared, consistent set of "
        "network conditions using the same simplified formulas as the Network Performance Simulator - "
        "not independently chosen numbers."
    )

    if adjustable:
        # Controls are rendered - and conditions updated in place - BEFORE
        # metrics are computed below, so a slider move is reflected in the
        # SAME rerun that moved it, not one rerun later. Getting this
        # ordering backwards is a genuine, confusing bug: the displayed
        # numbers would silently lag one interaction behind the controls.
        _render_adjustable_controls(instance_id, conditions)
        st.divider()

    metrics = compute_metrics(conditions)
    experience = rate_game_experience(metrics)

    col1, col2, col3 = st.columns(3)
    col1.metric("Latency", f"{metrics['latency_ms']:.0f} ms")
    col1.metric("RTT", f"{metrics['rtt_ms']:.0f} ms")
    col2.metric("Packet loss", f"{metrics['loss_pct']:.1f} %")
    col2.metric("Jitter", f"{metrics['jitter_ms']:.0f} ms")
    col3.metric("Throughput", f"{metrics['throughput_mbps']:.0f} Mbps")
    col3.metric("Queue", metrics["queue_status"])

    st.markdown("##### Game experience")
    exp_col1, exp_col2, exp_col3 = st.columns(3)
    exp_col1.markdown(f"**Responsiveness**  \n{experience['responsiveness']}")
    exp_col2.markdown(f"**Stability**  \n{experience['stability']}")
    exp_col3.markdown(f"**Overall**  \n{experience['overall']}")


def _render_adjustable_controls(instance_id: str, conditions: dict[str, float]) -> None:
    st.markdown("##### Adjust network conditions")
    col1, col2 = st.columns(2)
    with col1:
        conditions["bandwidth_mbps"] = st.slider(
            "Bandwidth (Mbps)", 1, 1000, int(conditions["bandwidth_mbps"]), key=f"gnd_{instance_id}_bw"
        )
        conditions["distance_km"] = st.slider(
            "Distance (km)", 1, 10000, int(conditions["distance_km"]), key=f"gnd_{instance_id}_dist"
        )
        conditions["offered_load_pct"] = st.slider(
            "Traffic load (% of capacity)", 0, 99, int(conditions["offered_load_pct"]), key=f"gnd_{instance_id}_load"
        )
        conditions["queue_size"] = st.slider(
            "Queue size (packets)", 5, 200, int(conditions["queue_size"]), key=f"gnd_{instance_id}_queue"
        )
    with col2:
        conditions["packet_size_bytes"] = st.slider(
            "Packet size (bytes)", 64, 9000, int(conditions["packet_size_bytes"]), key=f"gnd_{instance_id}_pktsize"
        )
        conditions["loss_probability"] = st.slider(
            "Loss probability (%)", 0.0, 20.0, conditions["loss_probability"] * 100, key=f"gnd_{instance_id}_loss"
        ) / 100
        conditions["jitter_variability_ms"] = st.slider(
            "Jitter variability (ms)", 0, 100, int(conditions["jitter_variability_ms"]), key=f"gnd_{instance_id}_jitter"
        )
        conditions["processing_delay_ms"] = st.slider(
            "Processing delay (ms)", 0.0, 10.0, conditions["processing_delay_ms"], key=f"gnd_{instance_id}_proc"
        )

    if st.button("↺ Reset to baseline", key=f"gnd_{instance_id}_reset"):
        reset_conditions(instance_id)
        st.rerun()


def is_complete(instance_id: str) -> bool:
    """Whether the dashboard's shared conditions exist yet for this
    instance - i.e. the student has viewed it at least once. Used by the
    Mission Engine to gate stage progression.
    """
    return instance_id in st.session_state.get("game_network_conditions", {})