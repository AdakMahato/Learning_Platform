"""Educational ARP resolution simulator.

A stateful, step-by-step walkthrough of resolving an IPv4 address to a MAC
address via ARP, built entirely on top of existing pieces:

    Mission / Sandbox
          v
    ARP simulation (this module) - owns step state + a per-device ARP cache
          v
    NetworkModel (components.computer_networks.network_graph) - device/link state, not owned here
          v
    Packet (components.packet_inspector) - frame field state, not owned here
          v
    Network Graph + Packet Inspector - the only Streamlit-aware rendering

This module never builds a NetworkX graph or renders packet fields itself -
it drives the existing NetworkModel and Packet Inspector through their
public APIs (network_graph.get_model/set_highlight/render,
packet_inspector.Packet/render), and only owns what's genuinely ARP-specific:
the current step, which outcome a run is heading toward, and each device's
ARP cache.

This is an educational abstraction of ARP, not a protocol implementation:
- ARP resolves an IPv4 address to a MAC address on a local network; it is
  carried inside an Ethernet frame, not a transport-layer protocol.
- The request is sent to the Ethernet broadcast address because the sender
  doesn't yet know who owns the target IP; the reply is unicast directly
  back to the requester.
- The ARP cache is local state kept by the requesting host - it isn't
  synchronized or validated here beyond what this walkthrough itself does.
- Timing, retransmission, and gratuitous ARP are not modeled.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import packet_inspector
from components.computer_networks import network_graph

# The step sequence for a successful resolution. "idle" is the pre-start
# state and isn't part of this list - see STEP_LABELS for its display text.
STEPS: tuple[str, ...] = (
    "request_created",
    "request_broadcast",
    "request_received",
    "reply_created",
    "reply_sent",
    "reply_received",
    "cache_updated",
    "complete",
)

STEP_LABELS: dict[str, str] = {
    "idle": "Not started",
    "request_created": "Create request",
    "request_broadcast": "Broadcast request",
    "request_received": "Router receives",
    "reply_created": "Router replies",
    "reply_sent": "Reply sent",
    "reply_received": "Laptop receives",
    "cache_updated": "Cache updated",
    "complete": "Complete",
}

STEP_EXPLANATIONS: dict[str, str] = {
    "request_created": "The sender knows the destination's IP address but not yet its MAC address.",
    "request_broadcast": "ARP requests go to the Ethernet broadcast address, since the sender doesn't know which device owns the target IP.",
    "request_received": "The device that owns the target IP receives the broadcast request.",
    "reply_created": "That device builds an ARP reply addressed directly back to the sender.",
    "reply_sent": "The reply is sent as a unicast Ethernet frame back to the original sender.",
    "reply_received": "The sender receives the reply and now knows the target's MAC address.",
    "cache_updated": "The sender caches the IP-to-MAC mapping to avoid repeating this process.",
    "complete": "ARP resolution is complete.",
}

BROADCAST_MAC = "FF:FF:FF:FF:FF:FF"
ARP_ETHERTYPE = "0x0806"


# --- Simulation state (pure logic, no Streamlit) --------------------------


def _get_sim_state(instance_id: str, source: str, target_ip: str) -> dict[str, Any]:
    """Return this ARP simulator instance's session-state slice.

    Resets to idle if the caller's source/target_ip no longer match what's
    stored (e.g. config changed for this instance_id). The ARP cache lives
    separately (see _get_cache) so it survives a walkthrough reset - that's
    what lets the "already cached" and "repeated resolution" scenarios work.
    """
    all_instances = st.session_state.setdefault("arp_sim_instances", {})
    state = all_instances.get(instance_id)
    if state is None or state["source"] != source or state["target_ip"] != target_ip:
        state = {"step": "idle", "source": source, "target_ip": target_ip, "outcome": None}
        all_instances[instance_id] = state
    return state


def _get_cache(instance_id: str, source: str) -> dict[str, str]:
    """Return the ARP cache for `source` within this simulator instance."""
    all_caches = st.session_state.setdefault("arp_caches", {})
    return all_caches.setdefault(f"{instance_id}:{source}", {})


def _clear_cache(instance_id: str, source: str) -> None:
    all_caches = st.session_state.setdefault("arp_caches", {})
    all_caches[f"{instance_id}:{source}"] = {}


def _find_node_by_ip(model: network_graph.NetworkModel, ip: str) -> str | None:
    for node_id, data in model.graph.nodes(data=True):
        if data.get("ip") == ip:
            return node_id
    return None


def _default_source(model: network_graph.NetworkModel) -> str:
    for node_id, data in model.graph.nodes(data=True):
        if data.get("node_type") == "host":
            return node_id
    return next(iter(model.graph.nodes), "")


def _default_target_ip(model: network_graph.NetworkModel) -> str | None:
    for node_id, data in model.graph.nodes(data=True):
        if data.get("node_type") == "router" and data.get("ip"):
            return data["ip"]
    for node_id, data in model.graph.nodes(data=True):
        if data.get("ip"):
            return data["ip"]
    return None


def _label(model: network_graph.NetworkModel, node_id: str) -> str:
    return model.graph.nodes[node_id].get("label", node_id)


def _start(
    sim: dict[str, Any], cache: dict[str, str], model: network_graph.NetworkModel,
    source: str, target_id: str | None, target_ip: str,
) -> None:
    """Decide this run's outcome and enter the first step.

    The outcome is frozen here and doesn't change if the network changes
    mid-walkthrough (e.g. the student fails a device after starting) - a
    real exchange in flight isn't retroactively undone by a later failure.
    """
    if target_ip in cache:
        sim["outcome"] = "cache_hit"
        sim["step"] = "complete"
        return
    reachable = target_id is not None and model.is_reachable(source, target_id)
    sim["outcome"] = "success" if reachable else "unreachable"
    sim["step"] = STEPS[0]


def _can_advance(sim: dict[str, Any]) -> bool:
    step, outcome = sim["step"], sim.get("outcome")
    if outcome == "cache_hit" or step == "complete":
        return False
    if outcome == "unreachable" and step == "request_broadcast":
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
    """Whether this ARP instance reached a terminal state (success, cache
    hit, or halted-unreachable) - i.e. the student ran it through to a
    conclusion, not just opened it. Used by the Mission Engine to gate
    stage progression for missions that require this activity be completed.
    """
    sim = st.session_state.get("arp_sim_instances", {}).get(instance_id)
    if sim is None or sim["step"] == "idle":
        return False
    return not _can_advance(sim)


# --- Packet building (delegates display to packet_inspector) --------------


def _build_packet_for_step(
    sim: dict[str, Any], model: network_graph.NetworkModel,
    source: str, target_id: str | None, target_ip: str,
) -> packet_inspector.Packet | None:
    """Build the frame currently "in flight" for the Packet Inspector to show.

    Returns None when there's no frame to show: before starting, or when
    the run was a cache hit (a real host skips the exchange entirely).
    """
    step = sim["step"]
    if step == "idle" or sim.get("outcome") == "cache_hit":
        return None

    source_node = model.graph.nodes[source]
    source_mac = source_node.get("mac") or "(unknown)"
    source_ip = source_node.get("ip") or "(unknown)"
    target_mac = model.graph.nodes[target_id].get("mac") if target_id else None

    is_reply_phase = (
        sim.get("outcome") == "success"
        and step in ("reply_created", "reply_sent", "reply_received", "cache_updated", "complete")
    )

    if not is_reply_phase:
        packet = packet_inspector.Packet(label="ARP Request")
        packet.set_field("Ethernet", "source_mac", source_mac, source=_label(model, source))
        packet.set_field(
            "Ethernet", "destination_mac", BROADCAST_MAC, source="ARP broadcast convention",
            explanation="ARP requests go to the Ethernet broadcast address because the "
            "sender doesn't yet know who owns the target IP.",
        )
        packet.set_field("Ethernet", "ethertype", ARP_ETHERTYPE, source="ARP EtherType")

        packet.set_field("ARP", "operation", "Request", source=_label(model, source))
        packet.set_field("ARP", "sender_mac", source_mac, source=_label(model, source))
        packet.set_field("ARP", "sender_ip", source_ip, source=_label(model, source))
        packet.set_field(
            "ARP", "target_ip", target_ip, source=_label(model, source),
            explanation="The sender is asking which device owns this IP address.",
        )
        packet.declare_field(
            "ARP", "target_mac",
            explanation="At this point the sender knows the target's IP address but "
            "hasn't yet learned its MAC address.",
        )
        return packet

    responder_label = _label(model, target_id) if target_id else "the target"
    packet = packet_inspector.Packet(label="ARP Reply")
    packet.set_field("Ethernet", "source_mac", target_mac or "(unknown)", source=responder_label)
    packet.set_field(
        "Ethernet", "destination_mac", source_mac, source=responder_label,
        explanation="Unlike the request, the reply doesn't need to be broadcast - it's "
        "sent directly back to the device that asked.",
    )
    packet.set_field("Ethernet", "ethertype", ARP_ETHERTYPE, source="ARP EtherType")

    packet.set_field("ARP", "operation", "Reply", source=responder_label)
    packet.set_field("ARP", "sender_mac", target_mac or "(unknown)", source=responder_label)
    packet.set_field("ARP", "sender_ip", target_ip, source=responder_label)
    packet.set_field(
        "ARP", "target_mac", source_mac, source=responder_label,
        explanation="The reply supplies the MAC address associated with the requested IP.",
    )
    packet.set_field("ARP", "target_ip", source_ip, source=responder_label)
    return packet


# --- Network graph highlighting (delegates rendering to network_graph) ----


def _apply_highlight(
    graph_instance_id: str, source: str, target_id: str | None, sim: dict[str, Any],
) -> None:
    step = sim["step"]
    if step == "idle":
        # Don't force a selection while idle - the student should be free to
        # use the embedded graph's own controls (select/fail/restore any
        # device) before starting a resolution, without this fighting them.
        return

    active_node = {
        "request_received": target_id, "reply_created": target_id, "reply_sent": target_id,
    }.get(step, source)

    if target_id:
        network_graph.set_highlight(
            graph_instance_id, selected_node=active_node, source=source, destination=target_id
        )
    else:
        network_graph.set_highlight(graph_instance_id, selected_node=active_node)


# --- Rendering ----------------------------------------------------------


def render(config: dict[str, Any] | None = None) -> None:
    """Render the interactive ARP resolution walkthrough.

    config:
        instance_id: namespaces state, like network_graph (default "default").
        source: initiating device id (default: the network's first host).
        target_ip: IP address to resolve (default: the network's first
            router's IP, if any).
        network: optional {"nodes": [...], "links": [...]} passed straight
            through to the embedded Network Graph. Without it, the Network
            Graph's own default educational network is used.
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    graph_instance_id = f"{instance_id}_arp_graph"
    network_config = dict(config.get("network", {}))
    network_config["instance_id"] = graph_instance_id

    try:
        model = network_graph.get_model(graph_instance_id, network_config)
    except network_graph.NetworkConfigError as exc:
        st.error(f"Invalid network configuration: {exc}")
        return

    source = config.get("source") or _default_source(model)
    target_ip = config.get("target_ip") or _default_target_ip(model)

    if source not in model.graph:
        st.error(f"ARP simulation config references unknown source device '{source}'.")
        return
    if not target_ip:
        st.error("ARP simulation has no target IP to resolve and none could be inferred.")
        return

    sim = _get_sim_state(instance_id, source, target_ip)
    cache = _get_cache(instance_id, source)
    target_id = _find_node_by_ip(model, target_ip)

    # Once resolution succeeds and reaches "cache_updated", record the
    # mapping. Idempotent and safe to check every render; only ever adds.
    if sim["step"] in ("cache_updated", "complete") and sim.get("outcome") == "success" and target_id:
        target_mac = model.graph.nodes[target_id].get("mac")
        if target_mac and target_ip not in cache:
            cache[target_ip] = target_mac

    st.markdown("#### 🔎 ARP Resolution")
    st.caption(f"How **{_label(model, source)}** learns the MAC address for **{target_ip}**.")

    _render_timeline(sim)
    st.divider()

    graph_col, packet_col = st.columns([3, 2])
    with graph_col:
        # Only (re)apply highlighting when the step has actually changed
        # since last render - see components.computer_networks.icmp_simulator for why this
        # guard matters (it prevents fighting the student's manual use of
        # the embedded graph's own controls mid-walkthrough).
        if sim.get("_highlighted_step") != sim["step"]:
            _apply_highlight(graph_instance_id, source, target_id, sim)
            sim["_highlighted_step"] = sim["step"]
        network_graph.render(network_config)
    with packet_col:
        _render_step_explanation(sim, cache, target_ip, target_id)
        packet = _build_packet_for_step(sim, model, source, target_id, target_ip)
        if packet is not None:
            packet_inspector.render(packet, key_prefix=f"{instance_id}_arp_packet")
        elif sim["step"] != "idle":
            st.info("No ARP frame was sent - the mapping was already cached, so resolution was skipped.")
        _render_cache_panel(cache)

    st.divider()
    _render_controls(instance_id, sim, cache, model, source, target_id, target_ip)


def _render_timeline(sim: dict[str, Any]) -> None:
    step, outcome = sim["step"], sim.get("outcome")

    if step == "idle":
        st.caption("Timeline: not started yet.")
        return

    if outcome == "cache_hit":
        lines = [f"⊘ {STEP_LABELS[s]}" for s in STEPS[:-1]]
        lines.append(f"● {STEP_LABELS['complete']} (cache hit - resolution skipped)")
        st.markdown("  \n".join(lines))
        return

    reached_index = STEPS.index(step) if step in STEPS else -1
    halted = outcome == "unreachable" and step == "request_broadcast"

    lines = []
    for i, s in enumerate(STEPS):
        marker = "●" if i <= reached_index else ("⊘" if halted else "○")
        lines.append(f"{marker} {STEP_LABELS[s]}")
    st.markdown("  \n".join(lines))


def _render_step_explanation(
    sim: dict[str, Any], cache: dict[str, str], target_ip: str, target_id: str | None,
) -> None:
    step, outcome = sim["step"], sim.get("outcome")

    if step == "idle":
        if target_id is None:
            st.warning(f"No device in this network has IP address {target_ip}.")
        elif target_ip in cache:
            st.info(f"{target_ip} is already in the ARP cache - starting will demonstrate the cache-hit shortcut.")
        st.caption("Click **Start ARP Resolution** to begin.")
        return

    if outcome == "cache_hit":
        st.success(
            f"{target_ip} was already in the ARP cache (`{cache.get(target_ip)}`). A real "
            "host skips resolution entirely and uses the cached entry - no request was broadcast."
        )
        return

    st.info(STEP_EXPLANATIONS.get(step, ""))

    if outcome == "unreachable" and step == "request_broadcast":
        st.warning(
            "No reply is coming: there's no operational path to the target right now, so "
            "the broadcast reaches no one. A real host would eventually time out."
        )


def _render_cache_panel(cache: dict[str, str]) -> None:
    st.markdown("###### 🗂️ ARP Cache")
    if not cache:
        st.caption("(empty)")
    else:
        st.table({"IP Address": list(cache.keys()), "MAC Address": list(cache.values())})
    st.caption("The ARP cache lets a device skip resolution for IPs it has already learned.")


def _render_controls(
    instance_id: str, sim: dict[str, Any], cache: dict[str, str],
    model: network_graph.NetworkModel, source: str, target_id: str | None, target_ip: str,
) -> None:
    key = f"arp_{instance_id}"
    step, outcome = sim["step"], sim.get("outcome")

    if step == "idle":
        blocked_reason = None
        if not model.is_node_up(source):
            blocked_reason = f"{_label(model, source)} is currently failed and can't initiate ARP resolution."
        elif target_id is None:
            blocked_reason = f"No device in this network has IP address {target_ip}."

        if blocked_reason:
            st.error(blocked_reason)
        if st.button("▶ Start ARP Resolution", key=f"{key}_start", disabled=bool(blocked_reason)):
            _start(sim, cache, model, source, target_id, target_ip)
            st.rerun()
        return

    prev_col, next_col, reset_col = st.columns(3)
    with prev_col:
        if st.button("← Previous Step", key=f"{key}_prev", disabled=(outcome == "cache_hit")):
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

    if st.button("🧹 Clear ARP cache (dev)", key=f"{key}_clear_cache"):
        _clear_cache(instance_id, source)
        # Also reset the walkthrough: otherwise, while still parked at
        # "complete"/"cache_updated", the auto-populate check a few lines up
        # in render() would immediately write the entry straight back in.
        sim["step"] = "idle"
        sim["outcome"] = None
        st.rerun()