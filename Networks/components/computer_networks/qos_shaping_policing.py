"""Shaping, token bucket, policing, and queue management (tail drop, RED, ECN).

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
from components.computer_networks.qos_model import police_traffic, red_drop_tier, shape_traffic, token_bucket_burst_time_s


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "traffic_shaping")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown qos_shaping_policing section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("qos_shape_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("qos_shape_instances", {})[instance_id] = True


# --- Section 1: Traffic Shaping ----------------------------------------


def _render_traffic_shaping(instance_id: str) -> None:
    st.markdown("#### 💧 Traffic Shaping")
    key = f"qos_shape_{instance_id}_shaping"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Send a burst above the configured shaping rate and watch what happens to the excess.",
            why="Shaping is like a water tank with a controlled faucet - excess is buffered, not necessarily lost.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    predict_incoming, predict_rate = 25, 10
    predict_result = shape_traffic(predict_incoming, predict_rate)
    predict_key = f"{key}_predict"
    submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[("Incoming burst", f"{predict_incoming} Mbps"), ("Shaped rate", f"{predict_rate} Mbps")],
        ask="What is the shaper's output rate, and how much traffic gets buffered (delayed, not dropped)?",
        fields=[
            {"label": "Output", "field_key": "output", "correct": predict_result["output_mbps"], "unit": "Mbps", "tolerance": 0.5},
            {"label": "Buffered", "field_key": "buffered", "correct": predict_result["buffered_mbps"], "unit": "Mbps", "tolerance": 0.5},
        ],
        hints=["A shaper never outputs faster than its configured rate.", "Whatever comes in above that rate is buffered, not sent immediately."],
        formula="Output = min(incoming, shaped rate)\nBuffered = incoming - Output",
        derivation=[
            f"Output = min({predict_incoming}, {predict_rate}) = {predict_result['output_mbps']:.0f} Mbps",
            f"Buffered = {predict_incoming} - {predict_result['output_mbps']:.0f} = {predict_result['buffered_mbps']:.0f} Mbps",
        ],
        result_line=f"Output = {predict_result['output_mbps']:.0f} Mbps, Buffered = {predict_result['buffered_mbps']:.0f} Mbps",
        interpretation="Shaping generally smooths traffic by **delaying** excess traffic rather than immediately dropping it - though not every shaper implementation behaves identically.",
    )

    if submitted:
        st.markdown("**▶ Explore dynamically**")
        incoming = st.slider("Incoming burst (Mbps)", 10, 30, 20, key=f"{key}_in")
        result = shape_traffic(incoming, 10)
        st.code(f"Incoming: {incoming} Mbps\nShaped rate: 10 Mbps\n\nOutput: {result['output_mbps']:.0f} Mbps\nBuffered (delayed, not dropped): {result['buffered_mbps']:.0f} Mbps", language=None)
        guidance_panel.render_next_step("See the actual mechanism many shapers use internally: the token bucket.")


# --- Section 2: Token Bucket -------------------------------------------


def _render_token_bucket(instance_id: str) -> None:
    st.markdown("#### 🪣 Token Bucket")
    key = f"qos_shape_{instance_id}_bucket"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different burst sizes and token rates and watch the replenishment time calculated live.",
            why="This is the real arithmetic behind how a token bucket allows controlled bursts while enforcing a long-term average rate.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("Tokens accumulate at a configured rate; sending consumes tokens. Enough tokens means a packet/burst can go; otherwise it waits.")

    predict_burst, predict_rate = 15, 5
    predict_time = token_bucket_burst_time_s(predict_burst, predict_rate)
    predict_key = f"{key}_predict"
    submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[("Burst size", f"{predict_burst} Mb"), ("Token rate", f"{predict_rate} Mbps")],
        ask="How long does it take the bucket to fully replenish enough tokens for a burst this size?",
        fields=[{"label": "Replenish time", "field_key": "time", "correct": predict_time, "unit": "seconds", "tolerance": 0.1}],
        hints=["Tokens accumulate at the token rate, measured per second.", "Replenish time = burst size / token rate."],
        formula="Replenish time = Burst size / Token rate",
        derivation=[f"Replenish time = {predict_burst} / {predict_rate} = {predict_time:.2f} seconds"],
        result_line=f"{predict_time:.2f} seconds",
        interpretation="A bigger burst or a slower token rate both mean a longer wait before the bucket can support another burst of the same size - this is the arithmetic behind why token-bucket rate limits still allow short bursts without allowing unlimited ones.",
    )

    if submitted:
        st.markdown("**▶ Explore dynamically**")
        burst_mb = st.slider("Burst size (Mb)", 1, 20, 8, key=f"{key}_burst")
        rate = st.slider("Token rate (Mbps)", 1, 20, 10, key=f"{key}_rate")
        replenish_time = token_bucket_burst_time_s(burst_mb, rate)
        st.code(f"Burst: {burst_mb} Mb\nToken rate: {rate} Mbps\n\nReplenish time = {burst_mb} / {rate} = {replenish_time:.2f} seconds", language=None)
        guidance_panel.render_next_step("Compare shaping directly against its stricter cousin: policing.")


# --- Section 3: Traffic Policing ----------------------------------------


def _render_traffic_policing(instance_id: str) -> None:
    st.markdown("#### 🚨 Traffic Policing")
    key = f"qos_shape_{instance_id}_policing"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Send the same burst from the shaping section through a policer instead, and compare what happens to the excess.",
            why="Policing enforces a rate limit immediately - it doesn't buffer excess the way shaping does.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    predict_incoming, predict_rate = 22, 10
    predict_result = police_traffic(predict_incoming, predict_rate)
    predict_key = f"{key}_predict"
    submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[("Incoming", f"{predict_incoming} Mbps"), ("Policed rate", f"{predict_rate} Mbps")],
        ask="What is the policer's output rate, and how much traffic gets dropped (or remarked)?",
        fields=[
            {"label": "Output", "field_key": "output", "correct": predict_result["output_mbps"], "unit": "Mbps", "tolerance": 0.5},
            {"label": "Dropped/remarked", "field_key": "dropped", "correct": predict_result["dropped_mbps"], "unit": "Mbps", "tolerance": 0.5},
        ],
        hints=["A policer never passes more than its configured rate, and it does not buffer the excess.", "Whatever exceeds the rate is dropped or remarked immediately, not delayed."],
        formula="Output = min(incoming, policed rate)\nDropped = incoming - Output",
        derivation=[
            f"Output = min({predict_incoming}, {predict_rate}) = {predict_result['output_mbps']:.0f} Mbps",
            f"Dropped = {predict_incoming} - {predict_result['output_mbps']:.0f} = {predict_result['dropped_mbps']:.0f} Mbps",
        ],
        result_line=f"Output = {predict_result['output_mbps']:.0f} Mbps, Dropped = {predict_result['dropped_mbps']:.0f} Mbps",
        interpretation="Policing may **drop**, **mark down**, or otherwise immediately act on excess traffic - unlike shaping's buffer-and-delay approach, nothing here waits.",
    )

    if submitted:
        st.markdown("**▶ Explore dynamically**")
        incoming = st.slider("Incoming (Mbps)", 10, 30, 15, key=f"{key}_in")
        result = police_traffic(incoming, 10)
        st.code(f"Incoming: {incoming} Mbps\nPoliced rate: 10 Mbps\n\nOutput: {result['output_mbps']:.0f} Mbps\nDropped (or remarked): {result['dropped_mbps']:.0f} Mbps", language=None)
        guidance_panel.render_next_step("Put shaping and policing side by side directly.")


# --- Section 4: Shaping vs. Policing --------------------------------------


def _render_shaping_vs_policing(instance_id: str) -> None:
    st.markdown("#### ⚖️ Shaping vs. Policing")
    guidance_panel.render_task_intro(
        "Compare the exact same 15 Mbps into a 10 Mbps limit, shaped and policed.",
        why="Same input, same rate limit - genuinely different outcomes for latency and loss.",
    )
    _mark_interacted(instance_id)

    shaped = shape_traffic(15, 10)
    policed = police_traffic(15, 10)
    st.table({
        "": ["Excess treatment", "Latency impact", "Loss impact"],
        "Shaping": [f"{shaped['buffered_mbps']:.0f} Mbps buffered/delayed", "Increases (queued)", "None from shaping itself"],
        "Policing": [f"{policed['dropped_mbps']:.0f} Mbps dropped", "No added delay", "Excess is lost immediately"],
    })

    guidance_panel.render_next_step("Learn what happens once a queue itself starts filling up, regardless of shaping or policing.")


# --- Section 5: Queue Management + Tail Drop ------------------------------


def _render_queue_management(instance_id: str) -> None:
    st.markdown("#### 🗄️ Queue Management and Tail Drop")
    key = f"qos_shape_{instance_id}_tail"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Fill a queue toward capacity and see what happens to a new arriving packet once it's completely full.",
            why="Tail drop is the simplest possible queue-full behavior - worth understanding before its more sophisticated alternatives.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    occupancy = st.slider("Queue occupancy (%)", 0, 100, 100, key=f"{key}_occ")
    st.code(f"Queue: {'█' * (occupancy // 5)}{'░' * (20 - occupancy // 5)} {occupancy}%", language=None)
    if occupancy >= 100:
        st.error("Queue is FULL. New incoming packet → DROP.")
    else:
        st.success(f"Queue has room ({100 - occupancy}% free).")

    guidance_panel.render_explanation(
        "**Tail drop** is simple - drop new packets once the queue is completely full - but it can "
        "contribute to synchronized traffic behavior and long queues. It isn't always catastrophic, "
        "just a specific, simple trade-off."
    )
    guidance_panel.render_next_step("Meet an alternative that acts earlier, before the queue is completely full.")


# --- Section 6: RED and WRED ----------------------------------------------


def _render_red(instance_id: str) -> None:
    st.markdown("#### 🎲 RED — Random Early Detection")
    key = f"qos_shape_{instance_id}_red"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Move queue occupancy through different levels and watch the drop behavior change.",
            why="Instead of waiting for the queue to be completely full, RED begins probabilistically signaling congestion earlier.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    occupancy = st.slider("Queue occupancy (%)", 0, 100, 40, key=f"{key}_occ")
    tier = red_drop_tier(occupancy)
    tier_labels = {"no_early_drop": "✅ No early drop", "occasional_early_drop": "🟡 Occasional early drop/mark", "aggressive_drop": "🔴 Aggressive drop/signaling"}
    st.info(f"Occupancy: {occupancy}% → {tier_labels[tier]}")
    st.caption("This is a simplified three-tier educational model - not a mathematically exact RED implementation.")

    with st.expander("📖 Optional: WRED"):
        st.caption("WRED extends this idea with different thresholds/behavior for different traffic classes - connecting directly back to DSCP/classification.")

    guidance_panel.render_next_step("See a related mechanism that signals congestion without dropping anything at all.")


# --- Section 7: ECN --------------------------------------------------------


def _render_ecn(instance_id: str) -> None:
    st.markdown("#### 🚩 ECN — Explicit Congestion Notification")
    guidance_panel.render_task_intro(
        "Read through how ECN offers an alternative to dropping packets as a congestion signal.",
        why="Dropping is a blunt signal - ECN lets the network communicate congestion without discarding data.",
    )
    _mark_interacted(instance_id)

    st.code("Queue growing\n  ↓\nInstead of DROP:\n  MARK the packet\n  ↓\nEndpoint reacts according to transport/protocol behavior", language=None)
    st.warning("Not every TCP connection automatically uses ECN - it requires support and negotiation on both ends.")

    guidance_panel.render_next_step("With every core mechanism covered, revisit the central truth: QoS manages contention, but doesn't create capacity.")


_SECTION_RENDERERS = {
    "traffic_shaping": _render_traffic_shaping,
    "token_bucket": _render_token_bucket,
    "traffic_policing": _render_traffic_policing,
    "shaping_vs_policing": _render_shaping_vs_policing,
    "queue_management": _render_queue_management,
    "red": _render_red,
    "ecn": _render_ecn,
}