"""Educational network performance simulator.

A multi-section guided exploration of why a network can have high
bandwidth and still feel slow: delay breakdown, latency/RTT, packet loss,
jitter, bandwidth vs. throughput, congestion/queuing, and bufferbloat.
Built on top of existing pieces:

    Mission / Sandbox / Concepts
          v
    Performance model (this module) - owns simplified delay/queue/loss
    formulas as pure functions, and per-section widget state only
          v
    Plotly - the only rendering-aware piece this module drives beyond
    plain Streamlit widgets

This module never builds a NetworkModel or a real network stack - the
formulas below are a deliberately SIMPLIFIED EDUCATIONAL MODEL, not a
physically exact network simulator:
- Propagation speed is a single fixed constant (roughly typical for
  fiber/copper), not per-medium accurate.
- Queuing delay uses an M/M/1-inspired formula (average queue length ~=
  utilization / (1 - utilization)) - a standard, well-known simplification
  from queueing theory, not a packet-by-packet discrete-event simulation.
- Bufferbloat and throughput-under-loss use simplified closed-form
  approximations, not real TCP/UDP stack behavior.
Every section explicitly labels itself as an educational model where this
matters pedagogically, per the project's accuracy requirements.

Reusable well beyond Mission 3: nothing here hard-codes a specific mission
or scenario - every parameter is a plain, config-free interactive control
owned entirely by this module's own widget state.
"""

from __future__ import annotations

import random
from typing import Any

import plotly.graph_objects as go
import streamlit as st

from components import guidance_panel
from components import numeric_predict

# --- Pure physics model (no Streamlit) -------------------------------------
# All formulas are simplified educational approximations - see module
# docstring. Units are called out explicitly in each function's docstring
# and in the UI, since silently mixing units is one of the most common
# sources of confusion when first learning these formulas.

PROPAGATION_SPEED_KM_PER_MS = 200.0  # ~200,000 km/s, typical for fiber/copper


def transmission_delay_ms(packet_size_bytes: float, bandwidth_mbps: float) -> float:
    """Transmission delay = packet size / transmission rate.

    packet_size_bytes: packet size in bytes.
    bandwidth_mbps: link bandwidth in megabits per second.
    Returns delay in milliseconds.
    """
    if bandwidth_mbps <= 0:
        return float("inf")
    packet_size_bits = packet_size_bytes * 8
    bandwidth_bps = bandwidth_mbps * 1_000_000
    return (packet_size_bits / bandwidth_bps) * 1000


def propagation_delay_ms(distance_km: float) -> float:
    """Propagation delay = distance / propagation speed."""
    return distance_km / PROPAGATION_SPEED_KM_PER_MS


def queue_utilization(arrival_rate_pps: float, capacity_pps: float) -> float:
    """Utilization (offered load as a fraction of capacity), clamped to
    [0, 0.99] to keep the M/M/1 formula below from blowing up to infinity
    at exactly 100%.
    """
    if capacity_pps <= 0:
        return 0.99
    return min(0.99, max(0.0, arrival_rate_pps / capacity_pps))


def average_queue_length(utilization: float) -> float:
    """Average number of packets waiting, via the standard M/M/1 formula:
    L = utilization / (1 - utilization). A well-known simplification
    (Poisson arrivals, exponential service times) - not a packet-by-packet
    simulation.
    """
    if utilization >= 1:
        return float("inf")
    return utilization / (1 - utilization)


def queuing_delay_ms(utilization: float, service_time_ms: float) -> float:
    """Queuing delay ~= average queue length x time to service one packet."""
    length = average_queue_length(utilization)
    if length == float("inf"):
        return float("inf")
    return length * service_time_ms


def total_delay_ms(transmission: float, propagation: float, processing: float, queuing: float) -> float:
    return transmission + propagation + processing + queuing


def effective_throughput_mbps(bandwidth_mbps: float, loss_probability: float, utilization: float) -> float:
    """Simplified: throughput is bandwidth actually usable, reduced by loss
    and by how much of the capacity is actually being offered. Not a real
    TCP congestion-control model - just enough to show "higher bandwidth
    doesn't automatically mean higher throughput."
    """
    offered_fraction = min(1.0, utilization)
    return bandwidth_mbps * offered_fraction * (1 - loss_probability)


def simulate_packet_loss(count: int, loss_probability: float, seed: int | None = None) -> list[bool]:
    """Return a list of `count` booleans (True = delivered) via independent
    Bernoulli trials at `loss_probability` each - a simplification; real
    loss is often bursty/correlated, not independent per packet.
    """
    rng = random.Random(seed)
    return [rng.random() >= loss_probability for _ in range(count)]


def simulate_jitter_ms(base_delay_ms: float, variability_ms: float, count: int, seed: int | None = None) -> list[float]:
    """Return `count` sampled one-way delays varying around `base_delay_ms`
    by roughly `variability_ms` (Gaussian, clamped to stay non-negative) -
    a simplification of real jitter's typically bursty and asymmetric
    distribution.
    """
    rng = random.Random(seed)
    return [max(0.0, rng.gauss(base_delay_ms, variability_ms)) for _ in range(count)]


# --- Section registry -------------------------------------------------------

SECTIONS: tuple[tuple[str, str], ...] = (
    ("delay_breakdown", "⏱️ Delay Breakdown"),
    ("rtt", "🔁 Latency / RTT"),
    ("packet_loss", "📉 Packet Loss"),
    ("jitter", "📶 Jitter"),
    ("bandwidth_throughput", "🚰 Bandwidth vs. Throughput"),
    ("congestion_queue", "🚦 Congestion / Queuing"),
    ("bufferbloat", "🎈 Bufferbloat"),
)
_SECTION_LABELS = dict(SECTIONS)


def render(config: dict[str, Any] | None = None) -> None:
    """Render one section of the network performance simulator.

    config:
        instance_id: namespaces state (default "default").
        section: which section to show - one of SECTIONS' identifiers
            (default "delay_breakdown"). A mission stage typically fixes
            this to embed one focused experiment at a time; the Sandbox
            can expose a selector across all of them.
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "delay_breakdown")

    st.caption(
        "📐 Educational model: these formulas are simplified for teaching, not a physically "
        "exact network simulator."
    )

    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown network performance section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    """Whether the student has interacted with this section's controls at
    least once. Used by the Mission Engine to gate stage progression.
    """
    state = st.session_state.get("network_performance_instances", {}).get(instance_id)
    return bool(state and state.get("interacted"))


def _mark_interacted(instance_id: str) -> None:
    all_instances = st.session_state.setdefault("network_performance_instances", {})
    all_instances.setdefault(instance_id, {})["interacted"] = True


# --- Section 1: Delay Breakdown --------------------------------------------


def _render_delay_breakdown(instance_id: str) -> None:
    st.markdown("#### ⏱️ Delay Breakdown")
    key = f"netperf_{instance_id}_delay"

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A network can have high bandwidth and still feel slow. Let's find out why by "
            "building up total delay from four separate pieces.",
            why="Each piece is caused by something completely different - fixing one won't help "
                "if a different one is actually dominating.",
        )

    with st.expander("📖 Learn more: the four delays, before you touch anything"):
        st.markdown(
            "- **Transmission delay** - time to push all the packet's bits onto the link. "
            "`Transmission delay = packet size / transmission rate`.\n"
            "- **Propagation delay** - time for a bit to physically travel the distance between "
            "sender and receiver, at close to the speed of light in the medium.\n"
            "- **Processing delay** - time a router/host spends examining the packet's header "
            "before forwarding it.\n"
            "- **Queuing delay** - time a packet waits in a buffer before its turn to be sent, "
            "which depends on how busy the link already is."
        )

    col1, col2 = st.columns(2)
    with col1:
        packet_size = st.slider("Packet size (bytes)", 64, 9000, 1500, key=f"{key}_size")
        bandwidth = st.slider("Bandwidth (Mbps)", 1, 1000, 100, key=f"{key}_bw")
    with col2:
        distance = st.slider("Distance (km)", 1, 10000, 1000, key=f"{key}_dist")
        processing = st.slider("Processing delay (ms)", 0.0, 10.0, 0.5, key=f"{key}_proc")

    st.markdown("**Worked example: transmission delay**")
    st.code(
        "T = L / R\n\n"
        "Packet size (L) = 12 Mb = 12,000,000 bits\n"
        "Link rate (R) = 100 Mbps = 100,000,000 bps\n\n"
        "T = 12,000,000 / 100,000,000\n"
        "  = 0.12 s\n"
        "  = 120 ms",
        language=None,
    )
    st.caption("Notice the unit conversion: packet size and link rate must both be in bits (or both in bytes) before you divide.")

    st.markdown("**Now you try:**")
    predict_bytes, predict_bandwidth = 2_000_000, 50
    predict_key = f"{key}_predict"
    predict_submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[("Packet size (L)", "2,000,000 bytes"), ("Link rate (R)", "50 Mbps")],
        ask="What is the transmission delay T = L / R, in milliseconds?",
        fields=[{"label": "Transmission delay", "field_key": "delay_ms", "correct": transmission_delay_ms(predict_bytes, predict_bandwidth), "unit": "ms", "tolerance": 0.5}],
        hints=[
            "Convert the packet size from bytes to bits first (×8), and the link rate from Mbps to bps (×1,000,000).",
            "T = L (bits) / R (bits per second) gives seconds - multiply by 1000 to get milliseconds.",
        ],
        formula="T = L / R",
        derivation=[
            f"L = {predict_bytes:,} bytes × 8 = {predict_bytes * 8:,} bits",
            f"R = {predict_bandwidth} Mbps = {predict_bandwidth * 1_000_000:,} bps",
            f"T = {predict_bytes * 8:,} / {predict_bandwidth * 1_000_000:,} s = {(predict_bytes * 8) / (predict_bandwidth * 1_000_000):.3f} s = {transmission_delay_ms(predict_bytes, predict_bandwidth):.1f} ms",
        ],
        result_line=f"{transmission_delay_ms(predict_bytes, predict_bandwidth):.1f} ms",
        interpretation="A bigger packet or a slower link both increase transmission delay directly and proportionally - this is the one delay component that's entirely under your control by choosing packet size or upgrading the link.",
    )
    if not predict_submitted:
        return

    st.markdown("**▶ Explore dynamically**")
    st.markdown("###### Queuing (how busy is the link right now?)")
    queue_load = st.slider("Traffic load (% of link capacity)", 0, 99, 50, key=f"{key}_load")

    _mark_interacted(instance_id)

    trans = transmission_delay_ms(packet_size, bandwidth)
    prop = propagation_delay_ms(distance)
    utilization = queue_load / 100
    queue_delay = queuing_delay_ms(utilization, trans)
    total = total_delay_ms(trans, prop, processing, queue_delay)

    _render_delay_bar(trans, prop, processing, queue_delay)
    st.metric("Total delay", f"{total:.2f} ms")

    dominant = max(
        [("Transmission", trans), ("Propagation", prop), ("Processing", processing), ("Queuing", queue_delay)],
        key=lambda pair: pair[1],
    )
    guidance_panel.render_observation(f"**{dominant[0]} delay** is currently the biggest contributor to the total.")
    guidance_panel.render_explanation(
        _delay_explanation(dominant[0], packet_size, bandwidth, distance, queue_load)
    )
    with st.expander("📖 Worked example: transmission delay"):
        st.markdown(
            f"`Transmission delay = packet size / transmission rate`\n\n"
            f"= {packet_size} bytes x 8 bits/byte / ({bandwidth} Mbps x 1,000,000)\n\n"
            f"= {packet_size * 8} bits / {bandwidth * 1_000_000:,} bps\n\n"
            f"= **{trans:.4f} ms**"
        )
    guidance_panel.render_next_step("Try Latency / RTT next to see how these delays combine over a round trip.")


def _render_delay_bar(trans: float, prop: float, processing: float, queue: float) -> None:
    fig = go.Figure(go.Bar(
        x=["Transmission", "Propagation", "Processing", "Queuing"],
        y=[trans, prop, processing, queue],
        marker_color=["#4C78A8", "#F58518", "#54A24B", "#E45756"],
    ))
    fig.update_layout(
        title="Delay by component (ms)", yaxis_title="Delay (ms)",
        height=350, margin=dict(t=40, b=20),
    )
    st.plotly_chart(fig, width="stretch")


def _delay_explanation(dominant: str, packet_size: int, bandwidth: int, distance: int, load: int) -> str:
    if dominant == "Transmission":
        return (
            f"At {bandwidth} Mbps with a {packet_size}-byte packet, most of the delay is simply "
            "the time to push all those bits onto the link. Increasing bandwidth or shrinking the "
            "packet would reduce this directly."
        )
    if dominant == "Propagation":
        return (
            f"At {distance} km, most of the delay is just the physical travel time - light/electricity "
            "can only move so fast. No amount of extra bandwidth changes this; only distance does."
        )
    if dominant == "Queuing":
        return (
            f"At {load}% of capacity, packets are spending real time waiting in line behind other "
            "traffic before they can even start transmitting. This is the delay that changes fastest "
            "as a network gets busier."
        )
    return "Processing delay - time spent examining the packet's header - is currently the largest piece, though it's usually the smallest in real networks."


# --- Section 2: Latency / RTT -----------------------------------------------


def _render_rtt(instance_id: str) -> None:
    st.markdown("#### 🔁 Latency / Round-Trip Time (RTT)")
    key = f"netperf_{instance_id}_rtt"

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Send a request, and see how long the response takes to come back.",
            why="Most measurements you'll ever see - a ping, a page load - report round-trip time, not one-way delay.",
            look_for="How RTT relates to the one-way delay you just built in Delay Breakdown.",
        )

    st.markdown(
        "```\n"
        "Client -----------> Server\n"
        "       request\n\n"
        "Client <----------- Server\n"
        "       response\n"
        "```"
    )
    st.caption(
        "**Latency** is the time for a message to travel one way. **RTT (round-trip time)** is "
        "the time for a message to reach the destination and for a response to come back."
    )

    distance = st.slider("Distance (km)", 1, 10000, 1000, key=f"{key}_dist")
    bandwidth = st.slider("Bandwidth (Mbps)", 1, 1000, 100, key=f"{key}_bw")
    packet_size = st.slider("Packet size (bytes)", 64, 9000, 500, key=f"{key}_size")

    _mark_interacted(instance_id)

    one_way = transmission_delay_ms(packet_size, bandwidth) + propagation_delay_ms(distance)
    rtt = one_way * 2

    col1, col2 = st.columns(2)
    col1.metric("One-way latency", f"{one_way:.2f} ms")
    col2.metric("RTT", f"{rtt:.2f} ms")

    guidance_panel.render_observation("RTT is simply double the one-way latency here - this simplified model assumes a symmetric path.")
    guidance_panel.render_explanation(
        "Real RTT can be asymmetric (a different path or load in each direction), and includes any "
        "processing/queuing delay at the far end too - this model keeps it simple to isolate the "
        "propagation+transmission relationship."
    )
    with st.expander("📖 Learn more: why RTT, not one-way delay?"):
        st.markdown(
            "Most tools (like `ping`) can only measure RTT directly, because the client doesn't have "
            "a perfectly synchronized clock with the server to time one-way delay precisely. RTT only "
            "needs one clock - the client's own."
        )
    guidance_panel.render_next_step("Try Packet Loss next - not every packet you send is guaranteed to arrive at all.")


# --- Section 3: Packet Loss --------------------------------------------


def _render_packet_loss(instance_id: str) -> None:
    st.markdown("#### 📉 Packet Loss")
    key = f"netperf_{instance_id}_loss"

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Send a batch of packets at a chosen loss probability, and see exactly which ones arrive.",
            why="Packet loss isn't just a number - different applications react to losing a packet very differently.",
            look_for="Which specific packets get marked as lost, not just the overall percentage.",
        )

    loss_prob = st.slider("Loss probability (%)", 0, 50, 5, key=f"{key}_prob") / 100

    if st.button("📤 Send 20 packets", key=f"{key}_send"):
        st.session_state[f"{key}_results"] = simulate_packet_loss(20, loss_prob)
    _mark_interacted(instance_id)

    results = st.session_state.get(f"{key}_results")
    if results:
        _render_loss_sequence(results)
        delivered = sum(results)
        actual_loss_pct = 100 * (1 - delivered / len(results))
        st.metric("Actual loss rate this run", f"{actual_loss_pct:.0f}%")
        guidance_panel.render_observation(
            f"{delivered} of {len(results)} packets arrived. Even at a fixed {loss_prob*100:.0f}% "
            "probability, the actual outcome varies run to run - that's randomness, not a bug."
        )
        with st.expander("📖 Learn more: how different applications react"):
            st.markdown(
                "- A **file download** (TCP) notices the gap and retransmits the missing packet - "
                "slower, but complete and correct.\n"
                "- A **video call** (usually UDP-based) often just skips the missing chunk - a brief "
                "glitch, but no pause waiting for a retransmission.\n"
                "- An **online game** update for a moment in time that's already passed is often "
                "simply useless once it finally arrives - waiting for it would make things worse, not better."
            )
        guidance_panel.render_next_step("Try Jitter next - even packets that *do* arrive don't all take exactly the same time.")


def _render_loss_sequence(results: list[bool]) -> None:
    line = "  ".join(f"{i+1}:{'✓' if ok else '✗'}" for i, ok in enumerate(results))
    st.markdown(f"`{line}`")


# --- Section 4: Jitter ----------------------------------------------------


def _render_jitter(instance_id: str) -> None:
    st.markdown("#### 📶 Jitter")
    key = f"netperf_{instance_id}_jitter"

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Send a batch of packets and watch their individual delays, not just the average.",
            why="Two packets can both average 50 ms while arriving at very different actual times - that variation matters on its own.",
            look_for="How spread out the individual delay values are, not just the average delay.",
        )

    base_delay = st.slider("Average one-way delay (ms)", 10, 200, 50, key=f"{key}_base")
    variability = st.slider("Variability (ms)", 0, 60, 10, key=f"{key}_var")

    if st.button("📤 Send 10 packets", key=f"{key}_send"):
        st.session_state[f"{key}_results"] = simulate_jitter_ms(base_delay, variability, 10)
    _mark_interacted(instance_id)

    results = st.session_state.get(f"{key}_results")
    if results:
        fig = go.Figure(go.Scatter(
            x=list(range(1, len(results) + 1)), y=results, mode="lines+markers",
            marker=dict(size=10), line=dict(color="#E45756"),
        ))
        fig.add_hline(y=base_delay, line_dash="dash", annotation_text="average")
        fig.update_layout(
            title="Per-packet delay (ms)", xaxis_title="Packet #", yaxis_title="Delay (ms)",
            height=350, margin=dict(t=40, b=20),
        )
        st.plotly_chart(fig, width="stretch")

        spread = max(results) - min(results)
        st.metric("Jitter (max - min this run)", f"{spread:.1f} ms")
        guidance_panel.render_observation(
            "Even though every packet was sent under the same conditions, no two delays are identical."
        )
        guidance_panel.render_explanation(
            "**Jitter** is this variation in delay between packets in the same stream, not the delay "
            "itself. Real-time applications - voice and video calls, competitive games - care about "
            "jitter specifically because a receiver has to buffer *enough* to smooth over the "
            "variation without adding too much of its own extra delay."
        )
        with st.expander("📖 Learn more: how applications handle jitter"):
            st.markdown(
                "Many real-time applications use a **jitter buffer**: a small holding area that "
                "deliberately delays playback slightly, so that packets which arrive a bit early wait "
                "briefly, smoothing out packets that arrive a bit late. Too small a buffer and jitter "
                "causes audible glitches; too large a buffer and the added delay itself becomes "
                "noticeable."
            )
        guidance_panel.render_next_step("Try Bandwidth vs. Throughput next - a fast link doesn't automatically mean fast delivery.")


# --- Section 5: Bandwidth vs. Throughput ------------------------------------


def _render_bandwidth_throughput(instance_id: str) -> None:
    st.markdown("#### 🚰 Bandwidth vs. Throughput")
    key = f"netperf_{instance_id}_bw"

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Compare a link's rated bandwidth against the throughput it actually delivers.",
            why="Higher bandwidth does not automatically mean lower latency, or even more data actually delivered - loss and congestion eat into it.",
        )
        with st.expander("📖 Learn more: bandwidth vs. throughput, defined"):
            st.markdown(
                "**Bandwidth** is the capacity/rate a link is *rated* for - the theoretical maximum. "
                "**Throughput** is the amount of useful data *actually* delivered over time - always "
                "less than or equal to bandwidth, often considerably less."
            )

    st.markdown("**Now you try:**")
    predict_bandwidth, predict_traffic_pct, predict_loss_pct = 200, 90, 10
    predict_key = f"{key}_predict"
    predict_submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[("Link bandwidth", f"{predict_bandwidth} Mbps"), ("Traffic offered", f"{predict_traffic_pct}% of bandwidth"), ("Loss", f"{predict_loss_pct}%")],
        ask="What is the actual throughput, in Mbps?",
        fields=[{"label": "Actual throughput", "field_key": "throughput", "correct": effective_throughput_mbps(predict_bandwidth, predict_loss_pct / 100, predict_traffic_pct / 100), "unit": "Mbps", "tolerance": 1}],
        hints=[
            "First find how much of the bandwidth is actually offered as traffic.",
            "Then reduce that by the loss percentage - lost data never counts as delivered throughput.",
        ],
        formula="Throughput = bandwidth × (traffic offered fraction) × (1 - loss fraction)",
        derivation=[
            f"Offered = {predict_bandwidth} Mbps × {predict_traffic_pct/100} = {predict_bandwidth * predict_traffic_pct/100:.0f} Mbps",
            f"Throughput = {predict_bandwidth * predict_traffic_pct/100:.0f} Mbps × (1 - {predict_loss_pct/100}) = {effective_throughput_mbps(predict_bandwidth, predict_loss_pct/100, predict_traffic_pct/100):.0f} Mbps",
        ],
        result_line=f"{effective_throughput_mbps(predict_bandwidth, predict_loss_pct/100, predict_traffic_pct/100):.0f} Mbps",
        interpretation="Even a high-bandwidth link delivers well under its rated capacity once you account for how much is actually offered and how much of that is lost - bandwidth alone never tells the whole story.",
    )
    if not predict_submitted:
        return

    st.markdown("**▶ Explore dynamically**")
    bandwidth = st.slider("Link bandwidth (Mbps)", 1, 1000, 1000, key=f"{key}_bw")
    traffic_pct = st.slider("Traffic offered (% of bandwidth)", 0, 100, 80, key=f"{key}_traffic")
    loss_pct = st.slider("Loss (%)", 0, 50, 20, key=f"{key}_loss")

    _mark_interacted(instance_id)

    utilization = traffic_pct / 100
    loss_prob = loss_pct / 100
    throughput = effective_throughput_mbps(bandwidth, loss_prob, utilization)

    col1, col2 = st.columns(2)
    col1.metric("Link bandwidth", f"{bandwidth} Mbps")
    col2.metric("Actual throughput", f"{throughput:.0f} Mbps")

    guidance_panel.render_observation(
        f"Throughput is {throughput/bandwidth*100:.0f}% of bandwidth - the gap comes entirely from "
        "loss and how much traffic is actually being offered."
    )
    guidance_panel.render_explanation(
        "Loss forces retransmissions (for reliable protocols) or simply means data never arrives at "
        "all - either way, useful delivered data drops. This is why a 1 Gbps link on a congested, "
        "lossy path can deliver far less than a much slower link on a clean one."
    )
    guidance_panel.render_next_step("Try Congestion / Queuing next to see exactly where that loss and delay come from.")


# --- Section 6: Congestion / Queuing -----------------------------------


def _render_congestion_queue(instance_id: str) -> None:
    st.markdown("#### 🚦 Congestion / Queuing")
    key = f"netperf_{instance_id}_queue"

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Increase offered traffic toward a link's capacity and watch the queue build up.",
            why="A link doesn't fail suddenly when it gets busy - queuing delay rises smoothly, then loss appears once the buffer fills.",
            look_for="What happens to queue length and delay as traffic approaches 100% of capacity.",
        )

    arrival_rate = st.slider("Arrival rate (packets/sec)", 1, 990, 500, key=f"{key}_arrival")
    link_capacity = st.slider("Link capacity (packets/sec)", 1, 1000, 1000, key=f"{key}_capacity")
    queue_size = st.slider("Queue size (max packets)", 5, 200, 50, key=f"{key}_size")

    _mark_interacted(instance_id)

    utilization = queue_utilization(arrival_rate, link_capacity)
    avg_queue = average_queue_length(utilization)
    service_time_ms = 1000 / link_capacity if link_capacity else 0
    delay = queuing_delay_ms(utilization, service_time_ms)
    overflow = avg_queue > queue_size

    _render_queue_diagram(avg_queue, queue_size)

    col1, col2, col3 = st.columns(3)
    col1.metric("Utilization", f"{utilization*100:.0f}%")
    col2.metric("Avg. queue length", f"{avg_queue:.1f} packets" if avg_queue != float("inf") else "unbounded")
    col3.metric("Queuing delay", f"{delay:.2f} ms" if delay != float("inf") else "unbounded")

    if overflow:
        st.warning(
            f"⚠️ The average queue length ({avg_queue:.1f}) exceeds this queue's size ({queue_size}) - "
            "the buffer overflows and incoming packets get dropped instead of queued."
        )
    guidance_panel.render_observation(
        f"At {utilization*100:.0f}% utilization, queuing delay is "
        f"{'climbing sharply' if utilization > 0.8 else 'still fairly small'}."
    )
    guidance_panel.render_explanation(
        "As utilization approaches 100%, small increases in traffic cause disproportionately large "
        "increases in queuing delay - this is why a link that seems fine at 70% busy can feel "
        "dramatically worse at 95% busy, even though the traffic increase was modest."
    )
    with st.expander("📖 Learn more: congestion, queue, buffer overflow"):
        st.markdown(
            "**Congestion** happens when offered traffic approaches or exceeds a link's capacity. "
            "A **queue** (or **buffer**) holds packets that have arrived but can't be sent yet, so "
            "they aren't simply discarded the instant the link is busy. If the queue fills up "
            "completely, additional arriving packets are dropped - this is **buffer overflow**, one "
            "of the most common real causes of packet loss on a busy network."
        )
    guidance_panel.render_next_step("Try Bufferbloat next - a bigger buffer isn't a free win.")


def _render_queue_diagram(avg_queue: float, queue_size: int) -> None:
    filled = min(avg_queue, queue_size) if avg_queue != float("inf") else queue_size
    fig = go.Figure(go.Bar(
        x=["Queue occupancy"], y=[filled], name="Filled",
        marker_color="#E45756", width=[0.4],
    ))
    fig.add_trace(go.Bar(
        x=["Queue occupancy"], y=[max(0, queue_size - filled)], name="Free",
        marker_color="#E0E0E0", width=[0.4],
    ))
    fig.update_layout(
        barmode="stack", title=f"Queue (capacity: {queue_size} packets)",
        yaxis_title="Packets", height=300, margin=dict(t=40, b=20), showlegend=True,
    )
    st.plotly_chart(fig, width="stretch")


# --- Section 7: Bufferbloat --------------------------------------------


def _render_bufferbloat(instance_id: str) -> None:
    st.markdown("#### 🎈 Bufferbloat")
    key = f"netperf_{instance_id}_bufferbloat"

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Compare a small queue against a large one, at the same busy traffic level.",
            why="It's tempting to assume a bigger buffer is always better - it isn't.",
            look_for="How drops and delay trade off between the small and large queue.",
        )

    arrival_rate = st.slider("Arrival rate (packets/sec)", 1, 990, 950, key=f"{key}_arrival")
    link_capacity = st.slider("Link capacity (packets/sec)", 1, 1000, 1000, key=f"{key}_capacity")

    _mark_interacted(instance_id)

    utilization = queue_utilization(arrival_rate, link_capacity)
    avg_queue = average_queue_length(utilization)
    service_time_ms = 1000 / link_capacity if link_capacity else 0

    small_size, large_size = 10, 500
    small_dropped = avg_queue > small_size
    large_delay = min(avg_queue, large_size) * service_time_ms
    large_dropped = avg_queue > large_size

    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**Small queue** ({small_size} packets)")
        st.metric("Queuing delay", f"{min(avg_queue, small_size) * service_time_ms:.1f} ms")
        st.markdown("🔴 Drops likely" if small_dropped else "🟢 No overflow")
    with col2:
        st.markdown(f"**Large queue** ({large_size} packets)")
        st.metric("Queuing delay", f"{large_delay:.1f} ms")
        st.markdown("🔴 Drops likely" if large_dropped else "🟢 No overflow")

    guidance_panel.render_observation(
        "The large queue avoids drops that the small queue suffers - but at the cost of dramatically "
        "higher waiting time for every packet stuck behind a full buffer."
    )
    guidance_panel.render_explanation(
        "A very large buffer can reduce immediate packet drops while causing packets to wait for a "
        "long time, increasing latency - this is **bufferbloat**. A packet doesn't need to be dropped "
        "to hurt a real-time application; sitting in a huge queue for hundreds of milliseconds is "
        "often just as bad, or worse, for something like a video call or an online game."
    )
    with st.expander("📖 Learn more: this is a simplified model"):
        st.markdown(
            "This section compares two fixed queue sizes at one utilization level using the same "
            "simplified M/M/1-style formula as the Congestion section - real bufferbloat mitigation "
            "(like **CoDel** or **fq_codel**) uses active queue management to actively cap delay "
            "rather than just cap queue size, which is more effective but beyond this simplified model."
        )


_SECTION_RENDERERS = {
    "delay_breakdown": _render_delay_breakdown,
    "rtt": _render_rtt,
    "packet_loss": _render_packet_loss,
    "jitter": _render_jitter,
    "bandwidth_throughput": _render_bandwidth_throughput,
    "congestion_queue": _render_congestion_queue,
    "bufferbloat": _render_bufferbloat,
}