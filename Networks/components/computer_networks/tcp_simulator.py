"""Educational TCP three-way handshake simulator.

A stateful, step-by-step walkthrough of a TCP connection's three-way
handshake (SYN, SYN-ACK, ACK), built entirely on top of existing pieces:

    Mission / Sandbox / Concepts
          v
    TCP handshake simulation (this module) - owns step state only
          v
    NetworkModel (components.computer_networks.network_graph) - device/link state, not owned here
          v
    Packet (components.packet_inspector) - segment field state, not owned here
          v
    Network Graph + Packet Inspector - the only Streamlit-aware rendering
          v
    components.guidance_panel - the only Streamlit-aware instructional framing

This module never builds a NetworkX graph, renders packet fields, or
renders instructional panels itself - it drives the existing NetworkModel,
Packet Inspector, and guidance panel through their public APIs, and only
owns what's genuinely TCP-specific: the current handshake step and the
example port/sequence-number values used to illustrate it.

This is an educational abstraction of TCP's handshake, not a protocol
implementation:
- Only the three-way handshake is modeled - established-connection data
  transfer, retransmission timers, and connection teardown (FIN/RST) are
  out of scope here.
- Sequence and acknowledgment numbers are small, fixed illustrative values,
  not real randomized initial sequence numbers.
- The "packet loss" experiment illustrates the *consequence* of a lost
  segment (the handshake doesn't complete) without implementing real TCP
  retransmission/timeout logic - that's a later mission's material.

Reusable well beyond Mission 2: nothing here hard-codes a specific mission,
scenario, or fixed pair of endpoints beyond the example network used when
the caller doesn't supply one.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, packet_inspector
from components.computer_networks import network_graph

# --- Step sequence --------------------------------------------------------

STEPS: tuple[str, ...] = ("syn_sent", "syn_ack_received", "ack_sent", "established")

STEP_LABELS: dict[str, str] = {
    "syn_sent": "1. Client sends SYN",
    "syn_ack_received": "2. Server responds SYN-ACK",
    "ack_sent": "3. Client sends ACK",
    "established": "4. Connection established",
}

# Client/server TCP state at each step, shown in the state diagram - a
# deliberate beginner simplification of the real TCP state machine (which
# also includes states like SYN-RECEIVED, FIN-WAIT, TIME-WAIT, etc., not
# covered by this mission).
CLIENT_STATE: dict[str, str] = {
    "idle": "CLOSED", "syn_sent": "SYN-SENT", "syn_ack_received": "SYN-SENT",
    "ack_sent": "ESTABLISHED", "established": "ESTABLISHED",
}
SERVER_STATE: dict[str, str] = {
    "idle": "LISTEN", "syn_sent": "LISTEN", "syn_ack_received": "SYN-RECEIVED",
    "ack_sent": "SYN-RECEIVED", "established": "ESTABLISHED",
}

# Example values used throughout the walkthrough - illustrative, not real
# randomized TCP initial sequence numbers.
CLIENT_ISN = "1000"
SERVER_ISN = "5000"
HTTPS_PORT = "443"


# --- Simulation state (pure logic, no Streamlit) --------------------------


def _get_sim_state(
    instance_id: str, source: str, destination: str, client_port: str, server_port: str,
) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("tcp_sim_instances", {})
    state = all_instances.get(instance_id)
    if state is None or state["source"] != source or state["destination"] != destination:
        state = {
            "step": "idle", "source": source, "destination": destination,
            "client_port": client_port, "server_port": server_port, "outcome": None,
        }
        all_instances[instance_id] = state
    return state


def _step_index(step: str) -> int:
    return -1 if step == "idle" else STEPS.index(step)


def _can_advance(sim: dict[str, Any]) -> bool:
    step = sim["step"]
    if sim.get("outcome") in ("lost", "unreachable") and step == "syn_sent":
        # Either the SYN-ACK was specifically lost, or there's no working
        # path to the destination at all - either way, nothing arrives
        # back, so the walkthrough halts right here.
        return False
    return _step_index(step) < len(STEPS) - 1


def _can_go_back(sim: dict[str, Any]) -> bool:
    return sim["step"] != "idle"


def _advance(sim: dict[str, Any]) -> None:
    index = _step_index(sim["step"])
    if index + 1 < len(STEPS):
        sim["step"] = STEPS[index + 1]


def _go_back(sim: dict[str, Any]) -> None:
    index = _step_index(sim["step"])
    if index <= 0:
        sim["step"] = "idle"
    else:
        sim["step"] = STEPS[index - 1]


def is_complete(instance_id: str) -> bool:
    """Whether the handshake reached ESTABLISHED. Used by the Mission
    Engine to gate stage progression.
    """
    sim = st.session_state.get("tcp_sim_instances", {}).get(instance_id)
    return bool(sim and sim["step"] == "established" and sim.get("outcome") not in ("lost", "unreachable"))


# --- Packet building (delegates display to packet_inspector) --------------


def _build_segment_for_step(
    sim: dict[str, Any], model: network_graph.NetworkModel, source: str, destination: str,
) -> packet_inspector.Packet | None:
    step = sim["step"]
    if step == "idle":
        return None

    source_ip = model.graph.nodes[source].get("ip", "(unknown)")
    dest_ip = model.graph.nodes[destination].get("ip", "(unknown)")
    client_port = sim["client_port"]
    server_port = sim["server_port"]

    if step == "syn_sent":
        packet = packet_inspector.Packet(label="TCP Segment: SYN")
        packet.set_field("IP", "source_ip", source_ip, source="Client")
        packet.set_field("IP", "destination_ip", dest_ip, source="Client")
        packet.set_field("IP", "protocol", "TCP", source="IP header")
        packet.set_field("TCP", "source_port", client_port, source="Client",
                          explanation="Identifies this specific connection on the client side - different browser tabs/requests typically use different source ports.")
        packet.set_field("TCP", "destination_port", server_port, source="Client",
                          explanation="HTTPS commonly uses TCP port 443 in traditional HTTP-over-TCP deployments.")
        packet.set_field("TCP", "sequence_number", CLIENT_ISN, source="Client",
                          explanation="The client's starting sequence number for this connection's byte stream.")
        packet.set_field("TCP", "flags", "SYN", source="Client",
                          explanation="SYN (synchronize) signals the client wants to start a new connection.")
        return packet

    if step in ("syn_ack_received", "ack_sent", "established") and sim.get("outcome") not in ("lost", "unreachable"):
        if step == "syn_ack_received":
            packet = packet_inspector.Packet(label="TCP Segment: SYN-ACK")
            packet.set_field("IP", "source_ip", dest_ip, source="Server")
            packet.set_field("IP", "destination_ip", source_ip, source="Server")
            packet.set_field("IP", "protocol", "TCP", source="IP header")
            packet.set_field("TCP", "source_port", server_port, source="Server")
            packet.set_field("TCP", "destination_port", client_port, source="Server")
            packet.set_field("TCP", "sequence_number", SERVER_ISN, source="Server",
                              explanation="The server's own starting sequence number for its side of the byte stream.")
            packet.set_field("TCP", "acknowledgement_number", str(int(CLIENT_ISN) + 1), source="Server",
                              explanation="Acknowledges the client's SYN by confirming the next byte number it expects.")
            packet.set_field("TCP", "flags", "SYN, ACK", source="Server",
                              explanation="SYN because the server is also proposing its own sequence number; ACK because it's acknowledging the client's SYN.")
            return packet

        packet = packet_inspector.Packet(label="TCP Segment: ACK")
        packet.set_field("IP", "source_ip", source_ip, source="Client")
        packet.set_field("IP", "destination_ip", dest_ip, source="Client")
        packet.set_field("IP", "protocol", "TCP", source="IP header")
        packet.set_field("TCP", "source_port", client_port, source="Client")
        packet.set_field("TCP", "destination_port", server_port, source="Client")
        packet.set_field("TCP", "sequence_number", str(int(CLIENT_ISN) + 1), source="Client")
        packet.set_field("TCP", "acknowledgement_number", str(int(SERVER_ISN) + 1), source="Client",
                          explanation="Acknowledges the server's SYN by confirming the next byte number it expects.")
        packet.set_field("TCP", "flags", "ACK", source="Client",
                          explanation="With this ACK, both sides have confirmed each other's sequence numbers - the handshake is complete.")
        return packet

    return None


# --- Step content (instructional text) -------------------------------------

_TASK: dict[str, str] = {
    "idle": "Start the TCP connection.",
    "syn_sent": "Inspect the server's response.",
    "syn_ack_received": "The client now confirms the server's response.",
    "ack_sent": "Review the completed handshake below.",
}
_WHY: dict[str, str] = {
    "idle": "The client needs to begin a TCP connection with the server before any data can be exchanged.",
    "syn_sent": "The server needs to both acknowledge the client's SYN and propose its own sequence number.",
    "syn_ack_received": "Both sides need to confirm they've seen each other's sequence numbers before data can flow safely.",
    "ack_sent": "The endpoints have completed the basic three-way handshake.",
}
_LOOK_FOR: dict[str, str] = {
    "syn_sent": "The SYN flag, and the client's chosen source port and sequence number.",
    "syn_ack_received": "Two flags set at once (SYN and ACK), and a new acknowledgement number field.",
    "ack_sent": "Just the ACK flag this time - no more SYN, since the connection is already forming.",
    "established": "Both the client and server state now read ESTABLISHED.",
}
_LEARN_MORE: dict[str, str] = {
    "idle": (
        "TCP (Transmission Control Protocol) is a transport-layer protocol that provides "
        "**connection-oriented** communication: before either side sends real data, they first "
        "agree the connection exists, via this three-way handshake. This is different from simply "
        "firing data at a destination and hoping it arrives."
    ),
    "syn_sent": (
        "The SYN segment carries a source port (identifying this specific connection on the "
        "client), a destination port (identifying which server application to reach), and a "
        "sequence number (where this side's byte stream will start counting from). The SYN flag "
        "itself just means \"I'd like to start a connection.\""
    ),
    "syn_ack_received": (
        "The server's reply does two things in one segment: SYN proposes the server's own starting "
        "sequence number, and ACK acknowledges the client's SYN by echoing back client_sequence + 1. "
        "Combining both into one segment is a deliberate efficiency - TCP doesn't need two separate "
        "round trips here."
    ),
    "ack_sent": (
        "The client's final ACK confirms the server's sequence number the same way - by "
        "acknowledging server_sequence + 1. Once both sides have acknowledged each other's starting "
        "sequence numbers, both consider the connection ESTABLISHED and real data can now flow in "
        "either direction."
    ),
}
_NEXT: dict[str, str] = {
    "idle": "Click Start Connection to send the SYN.",
    "syn_sent": "Advance to see the server's SYN-ACK response.",
    "syn_ack_received": "Advance to send the client's final ACK.",
    "ack_sent": "Advance to confirm the connection is established.",
    "established": "Try the guided experiments below, or reset to run through it again.",
}


# --- Rendering --------------------------------------------------------


def render(config: dict[str, Any] | None = None) -> None:
    """Render the interactive TCP handshake walkthrough.

    config:
        instance_id: namespaces state (default "default").
        source: initiating (client) device id (default: the network's first host).
        destination: responding (server) device id (default: the network's first server).
        network: optional {"nodes": [...], "links": [...]} passed straight
            through to the embedded Network Graph. Without it, a small
            default client/router/server network is used.
        client_port: source port shown for the client (default "49512") -
            lets a caller keep this consistent with a port already shown
            elsewhere (e.g. a mission's own port-introduction stage).
        server_port: destination port shown for the server (default
            HTTPS_PORT, "443") - same rationale.
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    graph_instance_id = f"{instance_id}_tcp_graph"
    network_config = dict(config.get("network") or _default_network())
    network_config["instance_id"] = graph_instance_id
    network_config["guided"] = True

    try:
        model = network_graph.get_model(graph_instance_id, network_config)
    except network_graph.NetworkConfigError as exc:
        st.error(f"Invalid network configuration: {exc}")
        return

    source = config.get("source") or _default_client(model)
    destination = config.get("destination") or _default_server(model)
    if source not in model.graph or destination not in model.graph:
        st.error("TCP simulation config references an unknown source or destination device.")
        return

    client_port = config.get("client_port", "49512")
    server_port = config.get("server_port", HTTPS_PORT)
    sim = _get_sim_state(instance_id, source, destination, client_port, server_port)
    step = sim["step"]

    st.markdown("#### 🤝 TCP Three-Way Handshake")
    st.caption(
        f"How **{_label(model, source)}** establishes a TCP connection with "
        f"**{_label(model, destination)}**."
    )

    if step == "idle":
        guidance_panel.render_task_intro(_TASK["idle"], why=_WHY["idle"])
        with st.expander("📖 Learn more: why does a handshake happen at all?"):
            st.markdown(_LEARN_MORE["idle"])

    _render_state_diagram(sim, model, source, destination)
    st.divider()

    graph_col, packet_col = st.columns([3, 2])
    with graph_col:
        if sim.get("_highlighted_step") != step:
            _apply_highlight(graph_instance_id, source, destination, sim)
            sim["_highlighted_step"] = step
        network_graph.render(network_config)
    with packet_col:
        packet = _build_segment_for_step(sim, model, source, destination)
        if packet is not None:
            packet_inspector.render(packet, key_prefix=f"{instance_id}_tcp_packet")
        else:
            st.caption("No segment sent yet.")

    st.divider()
    if step != "idle":
        if sim.get("outcome") == "lost" and step == "syn_sent":
            st.error(
                "🚫 **The SYN-ACK was lost.** The server actually did respond, but that response "
                "never reached the client. The client is still waiting in SYN-SENT and has no way "
                "to know the server ever replied. In a real TCP stack, the client's retransmission "
                "timer would eventually fire and it would resend the SYN - retransmission timing "
                "itself is covered in a later mission."
            )
            guidance_panel.render_next_step("This is a dead end for this attempt - reset to try a normal handshake, or go back to review the SYN.")
        elif sim.get("outcome") == "unreachable" and step == "syn_sent":
            st.error(
                "🚫 **No response came back at all.** The SYN was sent, but there's currently no "
                "working path to the destination - a device or link somewhere along the route is "
                "down. Unlike a single lost segment, nothing is going to arrive here no matter how "
                "long the client waits."
            )
            guidance_panel.render_next_step("Check the Network Graph to see where the path is actually broken.")
        else:
            guidance_panel.render_task_intro(_TASK.get(step, ""), why=_WHY.get(step, ""), look_for=_LOOK_FOR.get(step))
            if step in _LEARN_MORE:
                with st.expander("📖 Learn more"):
                    st.markdown(_LEARN_MORE[step])
            guidance_panel.render_next_step(_NEXT.get(step, ""))

    st.divider()
    _render_controls(instance_id, sim, model, source)

    if is_complete(instance_id):
        st.divider()
        _render_experiments(instance_id, sim)


def _default_network() -> dict[str, Any]:
    return {
        "nodes": [
            {"id": "client", "type": "host", "label": "Laptop", "ip": "192.168.1.42", "mac": "AA:BB:CC:11:22:33"},
            {"id": "router", "type": "router", "label": "Router", "ip": "192.168.1.1", "mac": "AA:BB:CC:00:00:FF"},
            {"id": "server", "type": "server", "label": "Web Server", "ip": "203.0.113.10", "mac": "AA:BB:CC:00:00:50"},
        ],
        "links": [
            {"source": "client", "target": "router", "type": "ethernet"},
            {"source": "router", "target": "server", "type": "wan"},
        ],
    }


def _default_client(model: network_graph.NetworkModel) -> str:
    for node_id, data in model.graph.nodes(data=True):
        if data.get("node_type") == "host":
            return node_id
    return next(iter(model.graph.nodes), "")


def _default_server(model: network_graph.NetworkModel) -> str:
    for node_id, data in model.graph.nodes(data=True):
        if data.get("node_type") == "server":
            return node_id
    return next(iter(model.graph.nodes), "")


def _label(model: network_graph.NetworkModel, node_id: str) -> str:
    return model.graph.nodes[node_id].get("label", node_id)


def _apply_highlight(graph_instance_id: str, source: str, destination: str, sim: dict[str, Any]) -> None:
    step = sim["step"]
    if step == "idle":
        return
    active = destination if step == "syn_ack_received" else source
    network_graph.set_highlight(graph_instance_id, selected_node=active, source=source, destination=destination)


def _render_state_diagram(sim: dict[str, Any], model: network_graph.NetworkModel, source: str, destination: str) -> None:
    step = sim["step"]
    outcome = sim.get("outcome")
    if outcome == "lost" and step == "syn_sent":
        # The server did respond internally, but the client never receives
        # that response - illustrating exactly why the client is "stuck".
        client_state, server_state = "SYN-SENT", "SYN-RECEIVED"
    elif outcome == "unreachable" and step == "syn_sent":
        # The SYN itself never arrives anywhere - the server never even
        # learns a connection was attempted, unlike the "lost" case above.
        client_state, server_state = "SYN-SENT", "LISTEN"
    else:
        client_state, server_state = CLIENT_STATE[step], SERVER_STATE[step]

    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**{_label(model, source)} (client)**")
        st.markdown("`CLOSED → SYN-SENT → ESTABLISHED`")
        st.info(f"Current state: **{client_state}**")
    with col2:
        st.markdown(f"**{_label(model, destination)} (server)**")
        st.markdown("`LISTEN → SYN-RECEIVED → ESTABLISHED`")
        st.info(f"Current state: **{server_state}**")


def _render_controls(instance_id: str, sim: dict[str, Any], model: network_graph.NetworkModel, source: str) -> None:
    key = f"tcp_{instance_id}"
    step = sim["step"]

    if step == "idle":
        blocked = not model.is_node_up(source)
        if blocked:
            st.error(f"{_label(model, source)} is currently failed and can't start a connection.")
        if st.button("▶ Start Connection", key=f"{key}_start", disabled=blocked):
            # Deliberately does NOT touch sim["outcome"]: a fresh session
            # already has outcome=None, but restarting after the guided
            # "simulate a lost SYN-ACK" experiment relies on outcome
            # staying "lost" across this exact transition (idle -> syn_sent)
            # so the loss actually plays out once the student re-sends the
            # SYN. Only the Reset button clears outcome back to None.
            sim["step"] = STEPS[0]
            if sim.get("outcome") != "lost":
                destination = sim["destination"]
                sim["outcome"] = None if model.is_reachable(source, destination) else "unreachable"
            st.rerun()
        return

    prev_col, next_col, reset_col = st.columns(3)
    with prev_col:
        if st.button("← Previous Step", key=f"{key}_prev", disabled=not _can_go_back(sim)):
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


# --- Guided experiments -----------------------------------------------


def _render_experiments(instance_id: str, sim: dict[str, Any]) -> None:
    st.markdown("##### 🧪 Guided experiments")
    st.caption("A few guided what-ifs, now that the handshake has completed normally.")

    with st.expander("Experiment 1: Change the source port"):
        st.markdown("**What happens if the browser uses a different source port for this connection?**")
        alt_port = st.text_input("Try a different client source port:", value="52000", key=f"tcp_{instance_id}_exp1")
        st.info(
            f"Using port `{alt_port}` instead of `{sim['client_port']}` would identify this as a "
            "**different connection/transport endpoint** on the client - even to the exact same "
            "server and destination port. This is exactly how a browser can have several "
            "simultaneous connections to the same website open at once."
        )

    with st.expander("Experiment 2: What if the SYN-ACK is lost?"):
        st.markdown("**Predict:** what do you think happens if the server's SYN-ACK never reaches the client?")
        predicted = st.radio(
            "Pick one:",
            [
                "The client automatically moves on to ESTABLISHED anyway",
                "The client stays stuck waiting - it has no way to know the server ever responded",
                "The server cancels the connection attempt",
            ],
            key=f"tcp_{instance_id}_exp2_predict", index=None,
        )
        if predicted is not None:
            if predicted.startswith("The client stays"):
                st.success("Correct - that's exactly what you'll see if you run the loss scenario below.")
            else:
                st.warning("Not quite - try running the loss scenario below and see what actually happens.")
            if st.button("▶ Run it: simulate a lost SYN-ACK", key=f"tcp_{instance_id}_exp2_run"):
                sim["step"] = "idle"
                sim["outcome"] = "lost"
                st.rerun()

    with st.expander("Experiment 3: Skip a handshake stage"):
        st.markdown(
            "What if the client sent its final ACK without ever having received a SYN-ACK? "
            "This isn't something this simulator lets you actually trigger out of order - a real "
            "TCP stack wouldn't send a meaningful ACK without something to acknowledge in the first "
            "place."
        )
        st.info(
            "If a connection is missing any of the three steps, it is **not** considered "
            "established - both sides need to have both sent and received confirmation of the "
            "other's starting sequence number. Partial handshakes are exactly what the SYN-ACK-loss "
            "experiment above demonstrates: the client is stuck in SYN-SENT, never ESTABLISHED."
        )