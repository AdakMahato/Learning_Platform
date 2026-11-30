"""Educational ICMP (ping) simulator.

A stateful, step-by-step walkthrough of an ICMP Echo Request/Reply exchange,
built entirely on top of existing pieces - the same architecture as
components.computer_networks.arp_simulator:

    Mission / Sandbox
          v
    ICMP simulation (this module) - owns step state and the frozen outcome
          v
    NetworkModel (components.computer_networks.network_graph) - device/link state, not owned here
          v
    Packet (components.packet_inspector) - frame field state, not owned here
          v
    Network Graph + Packet Inspector - the only Streamlit-aware rendering

This module never builds a NetworkX graph or renders packet fields itself -
it drives the existing NetworkModel and Packet Inspector through their
public APIs, and only owns what's genuinely ICMP-specific: the current
step and which outcome a ping is heading toward.

This is an educational abstraction of ICMP, not a network measurement tool:
- All timing (RTT) and packet-loss figures shown are simulated, not measured.
- Only a single representative Echo Request/Reply exchange is stepped
  through; the "Ping Results" summary simulates what a real 4-probe `ping`
  would report, derived from the same frozen reachability outcome.
- ICMP operates alongside IPv4 (carried directly in an IP packet), not
  inside a transport-layer protocol like TCP or UDP.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import packet_inspector
from components.computer_networks import network_graph

# The step sequence for a ping that gets a reply. "idle" is the pre-start
# state and isn't part of this list - see STEP_LABELS for its display text.
STEPS: tuple[str, ...] = (
    "request_created",
    "request_sent",
    "destination_receives",
    "reply_created",
    "reply_returns",
    "complete",
)

STEP_LABELS: dict[str, str] = {
    "idle": "Not started",
    "request_created": "Create Echo Request",
    "request_sent": "Send Request",
    "destination_receives": "Destination Receives",
    "reply_created": "Create Echo Reply",
    "reply_returns": "Reply Returns",
    "complete": "Ping Complete",
}

STEP_EXPLANATIONS: dict[str, str] = {
    "request_created": "The source builds an ICMP Echo Request addressed to the destination's IP.",
    "request_sent": "The request travels across the network toward the destination.",
    "destination_receives": "The destination receives the Echo Request.",
    "reply_created": "The destination builds an ICMP Echo Reply back to the source.",
    "reply_returns": "The reply travels back across the network to the source.",
    "complete": "The source receives the reply - the round trip is complete.",
}


# --- Simulation state (pure logic, no Streamlit) --------------------------


def _get_sim_state(instance_id: str, source: str, destination: str) -> dict[str, Any]:
    """Return this ICMP simulator instance's session-state slice.

    Resets to idle if the caller's source/destination no longer match what's
    stored (e.g. config changed for this instance_id).
    """
    all_instances = st.session_state.setdefault("icmp_sim_instances", {})
    state = all_instances.get(instance_id)
    if state is None or state["source"] != source or state["destination"] != destination:
        state = {"step": "idle", "source": source, "destination": destination, "outcome": None}
        all_instances[instance_id] = state
    return state


def _default_source(model: network_graph.NetworkModel) -> str:
    for node_id, data in model.graph.nodes(data=True):
        if data.get("node_type") == "host":
            return node_id
    return next(iter(model.graph.nodes), "")


def _default_destination(model: network_graph.NetworkModel, source: str) -> str:
    for node_id, data in model.graph.nodes(data=True):
        if node_id != source and data.get("node_type") in ("router", "server"):
            return node_id
    for node_id in model.graph.nodes:
        if node_id != source:
            return node_id
    return source


def _label(model: network_graph.NetworkModel, node_id: str) -> str:
    return model.graph.nodes[node_id].get("label", node_id)


def _unreachable_reason(model: network_graph.NetworkModel, source: str, destination: str) -> str:
    if not model.is_node_up(source):
        return f"{_label(model, source)} is currently failed."
    if not model.is_node_up(destination):
        return f"{_label(model, destination)} is currently failed."
    return "there's no operational path between these devices right now (a link or intermediate device along the way is down)."


def _start(sim: dict[str, Any], model: network_graph.NetworkModel, source: str, destination: str) -> None:
    """Decide this ping's outcome and enter the first step.

    The outcome is frozen here and doesn't change if the network changes
    mid-walkthrough - a real exchange in flight isn't retroactively undone
    by a later failure. The "Ping Results" summary uses this same frozen
    outcome, so the step-by-step story and the results always agree.
    """
    sim["outcome"] = "success" if model.is_reachable(source, destination) else "unreachable"
    sim["step"] = STEPS[0]


def _can_advance(sim: dict[str, Any]) -> bool:
    step, outcome = sim["step"], sim.get("outcome")
    if step == "complete":
        return False
    if outcome == "unreachable" and step == "request_sent":
        return False  # walkthrough halts here - no reply is ever coming
    return True


def _advance(sim: dict[str, Any]) -> None:
    if sim["step"] not in STEPS:
        return
    index = STEPS.index(sim["step"])
    if index + 1 < len(STEPS):
        sim["step"] = STEPS[index + 1]


def _go_back(sim: dict[str, Any]) -> None:
    if sim["step"] not in STEPS:
        return
    index = STEPS.index(sim["step"])
    sim["step"] = "idle" if index == 0 else STEPS[index - 1]


def is_complete(instance_id: str) -> bool:
    """Whether this ICMP instance reached a terminal state (reply received
    or halted-unreachable) - i.e. the student ran the ping through to a
    conclusion. Used by the Mission Engine to gate stage progression.
    """
    sim = st.session_state.get("icmp_sim_instances", {}).get(instance_id)
    if sim is None or sim["step"] == "idle":
        return False
    return not _can_advance(sim)


def _simulate_rtts(hop_count: int) -> list[int]:
    """Deterministic, plausible-looking RTT values (ms) that scale with hops.

    Not a real measurement - purely illustrative, so a shorter path shows a
    lower RTT than a longer one, which is the pedagogically relevant point.
    """
    base = max(1, hop_count)
    return [base, base + 1, base, base + 2]


# --- Packet building (delegates display to packet_inspector) --------------


def _build_packet_for_step(
    sim: dict[str, Any], model: network_graph.NetworkModel, source: str, destination: str,
) -> packet_inspector.Packet | None:
    """Build the frame currently "in flight" for the Packet Inspector to show."""
    step = sim["step"]
    if step == "idle":
        return None

    source_ip = model.graph.nodes[source].get("ip") or "(unknown)"
    dest_ip = model.graph.nodes[destination].get("ip") or "(unknown)"
    source_label = _label(model, source)
    dest_label = _label(model, destination)

    is_reply_phase = (
        sim.get("outcome") == "success" and step in ("reply_created", "reply_returns", "complete")
    )

    if not is_reply_phase:
        packet = packet_inspector.Packet(label="ICMP Echo Request")
        packet.set_field("IPv4", "source_ip", source_ip, source=source_label)
        packet.set_field("IPv4", "destination_ip", dest_ip, source=source_label)
        packet.set_field("IPv4", "protocol", "ICMP", source="IP header")
        packet.set_field(
            "ICMP", "type", "Echo Request", source=source_label,
            explanation="Echo Request (ICMP type 8) asks the destination to send back an identical Echo Reply.",
        )
        packet.set_field("ICMP", "code", "0", source="ICMP standard")
        packet.set_field("ICMP", "identifier", "1", source=source_label)
        packet.set_field("ICMP", "sequence", "1", source=source_label)
        return packet

    packet = packet_inspector.Packet(label="ICMP Echo Reply")
    packet.set_field("IPv4", "source_ip", dest_ip, source=dest_label)
    packet.set_field("IPv4", "destination_ip", source_ip, source=dest_label)
    packet.set_field("IPv4", "protocol", "ICMP", source="IP header")
    packet.set_field(
        "ICMP", "type", "Echo Reply", source=dest_label,
        explanation="Echo Reply (ICMP type 0) confirms the destination received the request and is responding.",
    )
    packet.set_field("ICMP", "code", "0", source="ICMP standard")
    packet.set_field(
        "ICMP", "identifier", "1", source=dest_label,
        explanation="The reply echoes the same identifier/sequence so the sender can match it to its original request.",
    )
    packet.set_field("ICMP", "sequence", "1", source=dest_label)
    return packet


# --- Network graph highlighting (delegates rendering to network_graph) ----


def _apply_highlight(
    graph_instance_id: str, source: str, destination: str, sim: dict[str, Any],
) -> None:
    step = sim["step"]
    if step == "idle":
        # Don't force a selection while idle - let the student freely use
        # the embedded graph's own controls before sending a ping.
        return

    active_node = {
        "destination_receives": destination, "reply_created": destination, "reply_returns": destination,
    }.get(step, source)

    network_graph.set_highlight(
        graph_instance_id, selected_node=active_node, source=source, destination=destination
    )


# --- Rendering ----------------------------------------------------------


def render(config: dict[str, Any] | None = None) -> None:
    """Render the interactive ICMP (ping) walkthrough.

    config:
        instance_id: namespaces state, like network_graph (default "default").
        source: initiating device id (default: the network's first host).
        destination: target device id (default: the network's first
            router/server that isn't the source).
        network: optional {"nodes": [...], "links": [...]} passed straight
            through to the embedded Network Graph. Without it, the Network
            Graph's own default educational network is used.
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    graph_instance_id = f"{instance_id}_icmp_graph"
    network_config = dict(config.get("network", {}))
    network_config["instance_id"] = graph_instance_id

    try:
        model = network_graph.get_model(graph_instance_id, network_config)
    except network_graph.NetworkConfigError as exc:
        st.error(f"Invalid network configuration: {exc}")
        return

    source = config.get("source") or _default_source(model)
    destination = config.get("destination") or _default_destination(model, source)

    if source not in model.graph:
        st.error(f"ICMP simulation config references unknown source device '{source}'.")
        return
    if destination not in model.graph:
        st.error(f"ICMP simulation config references unknown destination device '{destination}'.")
        return
    if source == destination:
        st.error("ICMP simulation source and destination must be different devices.")
        return

    sim = _get_sim_state(instance_id, source, destination)

    st.markdown("#### 📡 ICMP / Ping")
    st.caption(f"Ping from **{_label(model, source)}** to **{_label(model, destination)}**.")
    st.caption("This is an educational simulation - it does not measure your real network.")

    _render_timeline(sim)
    st.divider()

    graph_col, packet_col = st.columns([3, 2])
    with graph_col:
        # Only (re)apply highlighting when the step has actually changed
        # since last render - not on every rerun. Otherwise this would
        # fight the student's ability to use the embedded graph's own
        # device/link controls (e.g. failing or restoring a device) while
        # a walkthrough is in progress, since those controls and the
        # highlight both drive the same underlying selection state.
        if sim.get("_highlighted_step") != sim["step"]:
            _apply_highlight(graph_instance_id, source, destination, sim)
            sim["_highlighted_step"] = sim["step"]
        network_graph.render(network_config)
    with packet_col:
        _render_step_explanation(sim, model, source, destination)
        packet = _build_packet_for_step(sim, model, source, destination)
        if packet is not None:
            packet_inspector.render(packet, key_prefix=f"{instance_id}_icmp_packet")

    st.divider()
    _render_ping_results(sim, model, source, destination)
    st.divider()
    _render_controls(instance_id, sim, model, source, destination)
    st.divider()
    _render_concept_explanations()


def _render_timeline(sim: dict[str, Any]) -> None:
    step, outcome = sim["step"], sim.get("outcome")

    if step == "idle":
        st.caption("Timeline: not started yet.")
        return

    reached_index = STEPS.index(step) if step in STEPS else -1
    halted = outcome == "unreachable" and step == "request_sent"

    lines = []
    for i, s in enumerate(STEPS):
        marker = "●" if i <= reached_index else ("⊘" if halted else "○")
        lines.append(f"{marker} {STEP_LABELS[s]}")
    st.markdown("  \n".join(lines))


def _render_step_explanation(
    sim: dict[str, Any], model: network_graph.NetworkModel, source: str, destination: str,
) -> None:
    step, outcome = sim["step"], sim.get("outcome")

    if step == "idle":
        st.caption("Click **Send Ping** to begin.")
        return

    st.info(STEP_EXPLANATIONS.get(step, ""))

    if outcome == "unreachable" and step == "request_sent":
        st.warning(f"No reply is coming: {_unreachable_reason(model, source, destination)}")


def _render_ping_results(
    sim: dict[str, Any], model: network_graph.NetworkModel, source: str, destination: str,
) -> None:
    st.markdown("###### 📊 Ping Results")
    if sim["step"] == "idle":
        st.caption("Results will appear here once you send a ping.")
        return

    outcome = sim.get("outcome")
    sent = 4

    if outcome == "success":
        received = 4
        loss_pct = 0
        path = model.shortest_path(source, destination) or [source]
        hop_count = max(1, len(path) - 1)
        rtts = _simulate_rtts(hop_count)
        avg_rtt: float | None = sum(rtts) / len(rtts)
        reachability = "Available ✅"
    else:
        received = 0
        loss_pct = 100
        avg_rtt = None
        reachability = "Unavailable ❌"

    stats = {
        "Packets sent": str(sent),
        "Packets received": str(received),
        "Packet loss": f"{loss_pct}%",
        "Approximate RTT": f"{avg_rtt:.0f} ms" if avg_rtt is not None else "N/A",
        "Reachability": reachability,
    }
    st.table({"Metric": list(stats.keys()), "Value": list(stats.values())})
    st.caption("These values are simulated for this educational abstraction, not measurements of a real network.")

    if outcome == "success":
        st.success(
            "A successful ping shows the destination is reachable at the "
            "IP/ICMP level. It does **not** prove that a web server, DNS "
            "service, or other application on that device is actually working."
        )
    else:
        st.error(
            f"Ping failed: {_unreachable_reason(model, source, destination)} This "
            "shows a lack of basic IP/ICMP reachability - the underlying cause "
            "could be the destination itself, an intermediate device, or a "
            "broken link along the path."
        )


def _render_controls(
    instance_id: str, sim: dict[str, Any], model: network_graph.NetworkModel, source: str, destination: str,
) -> None:
    key = f"icmp_{instance_id}"
    step = sim["step"]

    if step == "idle":
        blocked_reason = None
        if not model.is_node_up(source):
            blocked_reason = f"{_label(model, source)} is currently failed and can't send a ping."

        if blocked_reason:
            st.error(blocked_reason)
        if st.button("📶 Send Ping", key=f"{key}_start", disabled=bool(blocked_reason)):
            _start(sim, model, source, destination)
            st.rerun()
        return

    prev_col, next_col, reset_col = st.columns(3)
    with prev_col:
        if st.button("← Previous Step", key=f"{key}_prev"):
            _go_back(sim)
            st.rerun()
    with next_col:
        if st.button("Next Step →", key=f"{key}_next", disabled=not _can_advance(sim)):
            _advance(sim)
            st.rerun()
    with reset_col:
        if st.button("↺ Reset", key=f"{key}_reset"):
            sim["step"] = "idle"
            sim["outcome"] = None
            st.rerun()


def _render_concept_explanations() -> None:
    st.markdown("###### 📖 About ICMP")
    st.caption(
        "ICMP (Internet Control Message Protocol) carries diagnostic and "
        "error messages for IP - Echo Request/Reply (what `ping` uses) is "
        "just one of its message types."
    )

    with st.expander("Learn more about ICMP"):
        st.markdown(
            "**What ICMP is.** ICMP operates alongside IPv4 - it's carried "
            "directly inside an IP packet (protocol number 1), not inside a "
            "transport-layer protocol like TCP or UDP - to report conditions "
            "the network itself needs to communicate. It isn't used to carry "
            "application data."
        )
        st.markdown(
            "**Echo Request / Echo Reply.** `ping` sends an ICMP Echo "
            "Request (type 8) and expects an Echo Reply (type 0) with a "
            "matching identifier and sequence number, so the sender can tell "
            "which reply answers which request."
        )
        st.markdown(
            "**What a successful ping proves - and doesn't.** A reply "
            "confirms the destination is reachable and responding at the "
            "IP/ICMP level. It says nothing about whether a specific "
            "application (a web server, DNS, etc.) on that device is "
            "actually working - that requires testing the application itself."
        )
        st.markdown(
            "**Packet loss and RTT.** Real ping tools send several probes "
            "and report the percentage that received no reply (packet loss) "
            "and the round-trip time (RTT) for each - how long it took the "
            "reply to come back. Loss and high or variable RTT are both "
            "signs of an unhealthy path, even when some replies do arrive."
        )
        st.markdown(
            "**ICMP error reporting.** Beyond Echo Request/Reply, routers "
            "use ICMP to report problems - for example, \"Destination "
            "Unreachable\" when no route exists, or \"Time Exceeded\" when a "
            "packet's TTL (Time To Live) reaches zero before arriving."
        )
        st.markdown(
            "**Traceroute, conceptually.** Traceroute sends packets with "
            "deliberately low TTL values (1, then 2, then 3, ...). Each "
            "router along the path that discards a packet for hitting TTL 0 "
            "sends back a Time Exceeded message identifying itself - so "
            "increasing the TTL one hop at a time reveals the path, one "
            "router per step."
        )