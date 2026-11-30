"""Educational TLS/HTTPS handshake visualizer.

A stateful, step-by-step walkthrough of a simplified TLS handshake
(ClientHello, ServerHello, Certificate, secure session established), built
entirely on top of existing pieces:

    Mission / Sandbox / Concepts
          v
    TLS walkthrough (this module) - owns step state only
          v
    NetworkModel (components.computer_networks.network_graph) - device/link state, not owned here
          v
    Packet (components.packet_inspector) - message field state, not owned here
          v
    Network Graph + Packet Inspector - the only Streamlit-aware rendering
          v
    components.guidance_panel - the only Streamlit-aware instructional framing

This module never builds a NetworkX graph, renders packet fields, or
implements real cryptography - it drives the existing NetworkModel, Packet
Inspector, and guidance panel through their public APIs, and only owns
what's genuinely specific to this walkthrough: the current step and the
simulated certificate's illustrative field values.

This is an educational simulation of TLS, explicitly NOT a cryptographic
implementation:
- No real keys, certificates, or cryptographic operations exist anywhere
  in this module. Every value shown is illustrative.
- Full PKI mechanics (certificate chains, revocation, key exchange math)
  are out of scope - this teaches *what* TLS accomplishes and roughly
  *when* each message happens, not the underlying mathematics.
- HTTPS is presented as HTTP carried over a TLS-protected connection, not
  as a separate application protocol.

Reusable well beyond Mission 2: nothing here hard-codes a specific mission
or a specific pair of endpoints beyond the illustrative default network.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, packet_inspector
from components.computer_networks import network_graph

STEPS: tuple[str, ...] = ("client_hello", "server_hello", "certificate", "established")

STEP_LABELS: dict[str, str] = {
    "client_hello": "1. ClientHello",
    "server_hello": "2. ServerHello",
    "certificate": "3. Certificate",
    "established": "4. Secure session established",
}

_CERT_DOMAIN = "example.com"
_CERT_ISSUER = "Example Certificate Authority"
_CERT_PUBLIC_KEY = "(illustrative public key - not a real cryptographic value)"


# --- Simulation state (pure logic, no Streamlit) --------------------------


def _get_sim_state(instance_id: str, source: str, destination: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("tls_sim_instances", {})
    state = all_instances.get(instance_id)
    if state is None or state["source"] != source or state["destination"] != destination:
        state = {"step": "idle", "source": source, "destination": destination}
        all_instances[instance_id] = state
    return state


def _step_index(step: str) -> int:
    return -1 if step == "idle" else STEPS.index(step)


def _can_advance(sim: dict[str, Any]) -> bool:
    return _step_index(sim["step"]) < len(STEPS) - 1


def _can_go_back(sim: dict[str, Any]) -> bool:
    return sim["step"] != "idle"


def _advance(sim: dict[str, Any]) -> None:
    index = _step_index(sim["step"])
    if index + 1 < len(STEPS):
        sim["step"] = STEPS[index + 1]


def _go_back(sim: dict[str, Any]) -> None:
    index = _step_index(sim["step"])
    sim["step"] = "idle" if index <= 0 else STEPS[index - 1]


def is_complete(instance_id: str) -> bool:
    """Whether the handshake reached the established step. Used by the
    Mission Engine to gate stage progression.
    """
    sim = st.session_state.get("tls_sim_instances", {}).get(instance_id)
    return bool(sim and sim["step"] == "established")


# --- Packet building (delegates display to packet_inspector) --------------


def _build_message_for_step(step: str, source: str, destination: str, domain: str) -> packet_inspector.Packet | None:
    if step == "idle":
        return None

    if step == "client_hello":
        packet = packet_inspector.Packet(label="TLS: ClientHello")
        packet.set_field("TLS", "message_type", "ClientHello", source="Client")
        packet.set_field("TLS", "supported_versions", "TLS 1.3 (illustrative)", source="Client",
                          explanation="The client proposes which TLS versions and cryptographic options it supports.")
        packet.set_field("TLS", "random", "(client random value)", source="Client",
                          explanation="A random value both sides mix into the key material later - shown here as a placeholder.")
        return packet

    if step == "server_hello":
        packet = packet_inspector.Packet(label="TLS: ServerHello")
        packet.set_field("TLS", "message_type", "ServerHello", source="Server")
        packet.set_field("TLS", "chosen_version", "TLS 1.3 (illustrative)", source="Server",
                          explanation="The server picks one of the options the client offered.")
        packet.set_field("TLS", "random", "(server random value)", source="Server")
        return packet

    if step == "certificate":
        packet = packet_inspector.Packet(label="TLS: Certificate")
        packet.set_field("TLS", "message_type", "Certificate", source="Server")
        packet.set_field("Certificate", "domain", domain, source="Server",
                          explanation="Confirms this certificate is specifically for this domain.")
        packet.set_field("Certificate", "issued_by", _CERT_ISSUER, source="Certificate Authority",
                          explanation="The organization that verified the server's identity and vouches for this certificate.")
        packet.set_field("Certificate", "public_key", _CERT_PUBLIC_KEY, source="Server",
                          explanation="Used, along with cryptographic math beyond this mission's scope, to help establish a shared secret without ever sending it in the clear.")
        packet.set_field("Certificate", "valid", "Yes (illustrative)", source="Certificate Authority")
        return packet

    return None


# --- Step content (instructional text) -------------------------------------

_TASK: dict[str, str] = {
    "idle": "Start the TLS handshake.",
    "client_hello": "Inspect the server's ServerHello response.",
    "server_hello": "Inspect the certificate the server sends.",
    "certificate": "Review the completed handshake below.",
}
_WHY: dict[str, str] = {
    "idle": "HTTP describes what the browser and server say to each other. HTTPS adds security so that "
            "communication can be protected - the client needs to establish that protection first.",
    "client_hello": "The server needs to agree on connection options and identify itself before anything else can happen.",
    "server_hello": "The client needs proof that it's actually talking to the real server, not an impostor.",
    "certificate": "Once both sides trust the connection, the secure session can begin.",
}
_LOOK_FOR: dict[str, str] = {
    "client_hello": "The proposed TLS version - the starting point for what protection this connection will use.",
    "server_hello": "The server's chosen version, matching one of the client's proposals.",
    "certificate": "The domain name on the certificate, and who issued it.",
    "established": "The connection is now marked as secure - HTTP traffic can safely flow through it.",
}
_LEARN_MORE: dict[str, str] = {
    "idle": (
        "TLS protects a connection in three specific ways, in beginner-friendly terms:\n\n"
        "- **Confidentiality** - nobody eavesdropping on the connection can read the actual content.\n"
        "- **Integrity** - nobody can silently tamper with the content in transit without it being detected.\n"
        "- **Authentication** - the client gets proof it's actually talking to the real server it intended to reach.\n\n"
        "HTTPS is HTTP carried over a TLS-protected connection - not a separate application protocol of its "
        "own: `HTTPS = HTTP + TLS protection`."
    ),
    "client_hello": (
        "ClientHello is the client's opening message: here are the TLS versions and cryptographic options "
        "I support, plus a random value that will later be mixed into the connection's key material."
    ),
    "server_hello": (
        "ServerHello is the server's reply: here's the version and option I've picked from your list, plus "
        "my own random value. At this point, both sides have agreed on *how* they'll protect the "
        "connection - but the client still hasn't verified *who* it's actually talking to."
    ),
    "certificate": (
        "A **certificate** is how the server proves its identity. It states which domain the certificate "
        "is for, and is issued (digitally signed) by a **certificate authority (CA)** - an organization "
        "the client's browser already trusts. The certificate also carries the server's **public key**, "
        "which - through cryptographic math beyond this mission's scope - lets both sides establish a "
        "shared secret without ever transmitting it directly. If the domain doesn't match, or the issuer "
        "isn't trusted, the browser will refuse to proceed and warn the user instead."
    ),
}
_NEXT: dict[str, str] = {
    "idle": "Click Start Handshake to send the ClientHello.",
    "client_hello": "Advance to see the server's ServerHello.",
    "server_hello": "Advance to see the server's certificate.",
    "certificate": "Advance to confirm the secure session is established.",
    "established": "Inspect the certificate again below, or reset to run through it again.",
}


# --- Rendering --------------------------------------------------------


def render(config: dict[str, Any] | None = None) -> None:
    """Render the interactive TLS handshake walkthrough.

    config:
        instance_id: namespaces state (default "default").
        source: initiating (client) device id (default: the network's first host).
        destination: responding (server) device id (default: the network's first server).
        network: optional {"nodes": [...], "links": [...]} passed straight
            through to the embedded Network Graph. Without it, a small
            default client/router/server network is used.
        domain: domain name shown on the simulated certificate (default
            _CERT_DOMAIN, "example.com") - lets a caller keep this
            consistent with a hostname already shown elsewhere.
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    graph_instance_id = f"{instance_id}_tls_graph"
    network_config = dict(config.get("network") or _default_network())
    network_config["instance_id"] = graph_instance_id
    network_config["guided"] = True
    domain = config.get("domain", _CERT_DOMAIN)

    try:
        model = network_graph.get_model(graph_instance_id, network_config)
    except network_graph.NetworkConfigError as exc:
        st.error(f"Invalid network configuration: {exc}")
        return

    source = config.get("source") or _default_client(model)
    destination = config.get("destination") or _default_server(model)
    if source not in model.graph or destination not in model.graph:
        st.error("TLS simulation config references an unknown source or destination device.")
        return

    sim = _get_sim_state(instance_id, source, destination)
    step = sim["step"]

    st.markdown("#### 🔒 TLS / HTTPS Handshake")
    st.caption(
        f"How **{_label(model, source)}** establishes a secure connection with "
        f"**{_label(model, destination)}**."
    )

    if step == "idle":
        guidance_panel.render_task_intro(_TASK["idle"], why=_WHY["idle"])
        with st.expander("📖 Learn more: what does TLS actually protect?"):
            st.markdown(_LEARN_MORE["idle"])

    _render_progress(step)
    st.divider()

    graph_col, packet_col = st.columns([3, 2])
    with graph_col:
        if sim.get("_highlighted_step") != step:
            _apply_highlight(graph_instance_id, source, destination, step)
            sim["_highlighted_step"] = step
        network_graph.render(network_config)
    with packet_col:
        message = _build_message_for_step(step, source, destination, domain)
        if message is not None:
            packet_inspector.render(message, key_prefix=f"{instance_id}_tls_packet")
        else:
            st.caption("No TLS message sent yet.")

    st.divider()
    if step != "idle":
        guidance_panel.render_task_intro(_TASK.get(step, ""), why=_WHY.get(step, ""), look_for=_LOOK_FOR.get(step))
        if step in _LEARN_MORE:
            with st.expander("📖 Learn more"):
                st.markdown(_LEARN_MORE[step])
        guidance_panel.render_next_step(_NEXT.get(step, ""))
    elif step == "established":
        guidance_panel.render_next_step(_NEXT["established"])

    st.divider()
    _render_controls(instance_id, sim, model, source)

    if is_complete(instance_id):
        st.divider()
        _render_https_comparison()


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


def _apply_highlight(graph_instance_id: str, source: str, destination: str, step: str) -> None:
    if step == "idle":
        return
    active = source if step == "client_hello" else destination
    network_graph.set_highlight(graph_instance_id, selected_node=active, source=source, destination=destination)


def _render_progress(step: str) -> None:
    if step == "idle":
        st.caption("Timeline: not started yet.")
        return
    reached = _step_index(step)
    lines = [f"{'●' if i <= reached else '○'} {STEP_LABELS[s]}" for i, s in enumerate(STEPS)]
    st.markdown("  \n".join(lines))


def _render_controls(instance_id: str, sim: dict[str, Any], model: network_graph.NetworkModel, source: str) -> None:
    key = f"tls_{instance_id}"
    step = sim["step"]

    if step == "idle":
        blocked = not model.is_node_up(source)
        if blocked:
            st.error(f"{_label(model, source)} is currently failed and can't start a handshake.")
        if st.button("▶ Start Handshake", key=f"{key}_start", disabled=blocked):
            sim["step"] = STEPS[0]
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
            st.rerun()


def _render_https_comparison() -> None:
    st.markdown("##### HTTP vs. HTTPS")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**HTTP**")
        st.code("Application message\n(HTTP request/response)\n      |\nSent as plain text", language=None)
    with col2:
        st.markdown("**HTTPS**")
        st.code("Application message\n(HTTP request/response)\n      |\nTLS protection\n      |\nSent, protected", language=None)
    st.info(
        "**HTTPS is HTTP carried over a TLS-protected connection** - not a separate application "
        "protocol. Everything you already learned about GET requests, status codes, and headers still "
        "applies exactly the same way; TLS just wraps that same HTTP conversation in a protected layer "
        "before it goes out over the network."
    )