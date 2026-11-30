"""Delay mechanics: transmission delay, queueing delay, the FIFO problem, and BDP.

    Workshop / Sandbox
          v
    components.computer_networks.qos_model (reuses components.computer_networks.network_performance directly)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components import numeric_predict
from components.computer_networks.qos_model import bandwidth_delay_product_kb, queuing_delay_ms, transmission_delay_ms


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "transmission_delay")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown qos_delay section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("qos_delay_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("qos_delay_instances", {})[instance_id] = True


# --- Section 1: Transmission Delay -----------------------------------


def _render_transmission_delay(instance_id: str) -> None:
    st.markdown("#### ⏱️ Transmission (Serialization) Delay")
    key = f"qos_delay_{instance_id}_trans"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Compare the same packet's transmission delay across three different link speeds.",
            why="This is the exact same calculation from the earlier performance story - now the foundation for everything QoS does with timing.",
            look_for="How dramatically transmission delay shrinks as link speed increases.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    packet_size = 1500
    for bandwidth in [10, 100, 1000]:
        delay = transmission_delay_ms(packet_size, bandwidth)
        bits = packet_size * 8
        st.code(f"{packet_size} bytes × 8 = {bits} bits\n{bits} bits / {bandwidth} Mbps = {delay:.4f} ms", language=None)

    guidance_panel.render_explanation(
        "A higher link rate reduces serialization delay - but it does **not** automatically remove "
        "propagation delay, processing delay, queueing delay, or jitter from other causes. "
        "Transmission delay is only one piece of the total delay picture."
    )
    guidance_panel.render_next_step("Meet the delay component that's actually caused by congestion, not link speed.")


# --- Section 2: Queueing Delay ---------------------------------------


def _render_queueing_delay(instance_id: str) -> None:
    st.markdown("#### ⏳ Queueing Delay")
    key = f"qos_delay_{instance_id}_queue"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Increase utilization and watch queueing delay grow - genuinely computed, not narrated.",
            why="Transmission delay is time to put bits on the wire; queueing delay is time waiting before that even starts.",
            look_for="How queueing delay grows sharply as utilization approaches 100%, not gradually.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    predict_util = 80
    predict_delay = queuing_delay_ms(predict_util / 100, service_time_ms=1.0)
    predict_key = f"{key}_predict"
    submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[("Link utilization", f"{predict_util}%"), ("Service time per packet", "1.0 ms")],
        ask="Using the M/M/1 approximation, what is the queueing delay?",
        fields=[{"label": "Queueing delay", "field_key": "delay", "correct": predict_delay, "unit": "ms", "tolerance": 0.2}],
        hints=["Average queue length L = utilization / (1 - utilization).", "Queueing delay = L × service time per packet."],
        formula="L = ρ / (1 - ρ)\nQueueing delay = L × service time",
        derivation=[
            f"L = {predict_util/100} / (1 - {predict_util/100}) = {(predict_util/100)/(1-predict_util/100):.2f} packets",
            f"Queueing delay = {(predict_util/100)/(1-predict_util/100):.2f} × 1.0 ms = {predict_delay:.2f} ms",
        ],
        result_line=f"{predict_delay:.2f} ms",
        interpretation="Notice how sharply this grows as utilization approaches 100% - this is why a link that feels fine at 50% busy can feel dramatically worse at 90% busy, even though traffic only increased modestly.",
    )

    if submitted:
        st.markdown("**▶ Explore dynamically**")
        utilization_pct = st.slider("Link utilization (%)", 10, 95, 50, key=f"{key}_util")
        delay = queuing_delay_ms(utilization_pct / 100, service_time_ms=1.0)
        st.code(f"Utilization: {utilization_pct}%\nQueueing delay: {delay:.2f} ms", language=None)
        st.caption("This uses a standard simplified queueing formula (M/M/1) - not a packet-by-packet simulation.")
        guidance_panel.render_next_step("See exactly why this matters more for some traffic than others: the FIFO problem.")


# --- Section 3: The FIFO Problem ---------------------------------------


def _render_fifo_problem(instance_id: str) -> None:
    st.markdown("#### 🚶 The Problem with First-Come-First-Served")
    guidance_panel.render_task_intro(
        "Watch a voice packet wait behind a run of bulk-transfer packets in a plain FIFO queue.",
        why="FIFO is simple and fair in arrival order - but it doesn't distinguish application requirements at all.",
    )
    _mark_interacted(instance_id)

    arrival_order = ["📥 Download", "📥 Download", "📥 Download", "📞 Voice", "📥 Download"]
    st.code(" → ".join(arrival_order), language=None)
    st.markdown("**FIFO service order:** exactly the arrival order above - voice waits behind three downloads ahead of it.")

    guidance_panel.render_explanation(
        "FIFO isn't *bad* - it's simple, predictable, and fair in the sense that arrival order is "
        "respected. The trade-off is that it can't tell voice apart from bulk downloads, so a "
        "latency-sensitive packet can end up waiting behind several latency-tolerant ones."
    )
    guidance_panel.render_next_step("Understand one more delay concept before moving to classification: how much data can be in flight at once.")


# --- Section 4: Bandwidth-Delay Product ----------------------------------


def _render_bdp(instance_id: str) -> None:
    st.markdown("#### 📏 Bandwidth-Delay Product (Optional Deep Dive)")
    key = f"qos_delay_{instance_id}_bdp"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Calculate how much data can be \"in flight\" on a 100 Mbps link with a 50ms RTT.",
            why="This matters for understanding long-delay/high-bandwidth paths - not needed for every QoS decision, but useful context.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    bandwidth, rtt = 100, 50
    bdp = bandwidth_delay_product_kb(bandwidth, rtt)
    st.code(
        f"BDP = Bandwidth × RTT\n"
        f"= {bandwidth} Mbps × {rtt} ms\n"
        f"= {bandwidth * 1_000_000} bits/s × {rtt / 1000} s\n"
        f"= {int(bandwidth * 1_000_000 * (rtt / 1000)):,} bits\n"
        f"= {int(bandwidth * 1_000_000 * (rtt / 1000) / 8):,} bytes ≈ {bdp:.0f} KB",
        language=None,
    )
    st.caption("This is a simplified estimate of data 'in flight' - a real transport protocol's actual window behavior is more complex.")

    guidance_panel.render_next_step("With delay mechanics covered, learn how the network actually recognizes different traffic in the first place.")


_SECTION_RENDERERS = {
    "transmission_delay": _render_transmission_delay,
    "queueing_delay": _render_queueing_delay,
    "fifo_problem": _render_fifo_problem,
    "bdp": _render_bdp,
}