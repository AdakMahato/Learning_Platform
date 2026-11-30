"""Encapsulation, decapsulation, hop-by-hop vs. end-to-end, router hop
behavior, and NAT/firewall's connection to the layered model.

    Workshop / Sandbox
          v
    components.computer_networks.osi_model (data) + components.computer_networks.osi_resource_links (navigation)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks import osi_model
from components.computer_networks.osi_resource_links import render_resource_link


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "encapsulation")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown osi_encapsulation section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("osienc_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("osienc_instances", {})[instance_id] = True


# --- Section 1: Encapsulation (interactive, HTTPS example) ----------------


def _render_encapsulation(instance_id: str) -> None:
    st.markdown("#### 📦 Encapsulation")
    key = f"osienc_{instance_id}_encap"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Watch an HTTPS request get wrapped, one layer at a time, on its way out of a device.",
            why="This is the actual mechanism connecting every layer you've learned - each one adds its own piece before handing off to the layer below.",
            look_for="What specifically gets added at each stage, and why.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    step_index = st.session_state.get(f"{key}_step", 0)
    col1, col2 = st.columns(2)
    if col1.button("▶ Next layer", key=f"{key}_next", disabled=step_index >= len(osi_model.ENCAPSULATION_STAGES) - 1):
        st.session_state[f"{key}_step"] = step_index + 1
        st.rerun()
    if col2.button("↺ Restart", key=f"{key}_restart"):
        st.session_state[f"{key}_step"] = 0
        st.rerun()

    for i, stage in enumerate(osi_model.ENCAPSULATION_STAGES[:step_index + 1]):
        marker = "→" if i == step_index else "✓"
        st.code(f"{marker} {stage['layer']} adds: {stage['adds']}\n    Why: {stage['why']}\n    Example: {stage['example']}", language=None)

    if step_index >= len(osi_model.ENCAPSULATION_STAGES) - 1:
        st.success("The data is now ready to physically travel as real signals.")

    guidance_panel.render_next_step("Watch the exact reverse process happen at the receiving end.")


# --- Section 2: Decapsulation (interactive, reverse) -----------------------


def _render_decapsulation(instance_id: str) -> None:
    st.markdown("#### 🔄 Decapsulation")
    key = f"osienc_{instance_id}_decap"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Watch the exact same journey happen in reverse, as the receiving device unwraps each layer.",
            why="Every layer that added something on the way out removes exactly that same thing on the way in.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    reversed_stages = list(reversed(osi_model.ENCAPSULATION_STAGES))
    step_index = st.session_state.get(f"{key}_step", 0)
    col1, col2 = st.columns(2)
    if col1.button("▶ Next layer", key=f"{key}_next", disabled=step_index >= len(reversed_stages) - 1):
        st.session_state[f"{key}_step"] = step_index + 1
        st.rerun()
    if col2.button("↺ Restart", key=f"{key}_restart"):
        st.session_state[f"{key}_step"] = 0
        st.rerun()

    for i, stage in enumerate(reversed_stages[:step_index + 1]):
        marker = "→" if i == step_index else "✓"
        st.code(f"{marker} {stage['layer']} removes: {stage['adds']}\n    (Having used it for exactly the purpose stated: {stage['why']})", language=None)

    if step_index >= len(reversed_stages) - 1:
        st.success("The original HTTP request is now available to the receiving application - exactly what was sent.")

    guidance_panel.render_next_step("Learn which parts of this journey are hop-by-hop, and which are end-to-end.")


# --- Section 3: Hop-by-Hop vs. End-to-End ----------------------------------


def _render_hop_by_hop_vs_end_to_end(instance_id: str) -> None:
    st.markdown("#### 🔀 Hop-by-Hop vs. End-to-End")
    guidance_panel.render_task_intro(
        "Trace a packet: Host A → Switch → Router → Router → Host B. Which layers change at every hop, and which stay consistent the whole way?",
        why="This distinction explains a lot of confusing behavior you may have seen elsewhere in this course - like why MAC addresses keep changing but IP addresses usually don't.",
    )
    _mark_interacted(instance_id)

    st.code("Host A → Switch → Router → Router → Host B", language=None)
    for item in osi_model.HOP_BY_HOP_VS_END_TO_END:
        st.markdown(f"**{item['layer']}:** {item['scope']}")

    st.caption("This is a conceptual model - real implementations have nuances (for instance, NAT changes end-to-end addressing in a way ordinary routing does not).")

    guidance_panel.render_next_step("See exactly what happens at one specific router, step by step.")


# --- Section 4: What Changes at a Router? (interactive synthesis) --------


def _render_router_hop(instance_id: str) -> None:
    st.markdown("#### 🔧 What Changes at a Router?")
    key = f"osienc_{instance_id}_router"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "This is a major synthesis moment - watch exactly what a router changes, and what it deliberately leaves alone.",
            why="This ties together Data Link, Network, and Transport layer behavior into one concrete example.",
            look_for="That MAC addresses change at every hop, but IP addresses and ports generally don't - unless something like NAT is involved.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    behavior = osi_model.ROUTER_HOP_BEHAVIOR
    st.markdown("**At Host A (before sending):**")
    st.code(f"Frame:   {behavior['at_host_a']['frame']}\nPacket:  {behavior['at_host_a']['packet']}\nTCP:     {behavior['at_host_a']['transport']}", language=None)

    st.markdown("**At the router:**")
    for step in behavior["at_router"]:
        st.markdown(f"- {step}")

    st.markdown("**At the next hop:**")
    st.info(behavior["at_next_hop"])

    guidance_panel.render_next_step("See what happens when NAT specifically gets involved in this same picture.")


# --- Section 5: NAT Connection -----------------------------------------


def _render_nat_connection(instance_id: str) -> None:
    st.markdown("#### 🔁 NAT's Connection to This Model")
    guidance_panel.render_task_intro(
        "Recall NAT from the NAT Investigation - now see exactly why it doesn't fit the \"ordinary routing\" picture from the last section.",
        why="Ordinary routing leaves IP addresses and ports alone end-to-end - NAT deliberately changes them.",
    )
    _mark_interacted(instance_id)

    st.code("Private source: 192.168.1.20:51544\n  ↓ NAT ↓\nPublic source:  203.0.113.20:40001", language=None)
    st.warning("NAT may change both the **IP address** and the **transport port** - genuinely altering end-to-end addressing information, which is exactly why NAT is not simply \"ordinary Layer-3 routing.\"")

    render_resource_link("nat_investigation", label="→ Revisit the NAT Investigation", key=f"osienc_{instance_id}_nat_link")

    guidance_panel.render_next_step("See how a firewall fits into this same layered picture.")


# --- Section 6: Firewall Connection -------------------------------------


def _render_firewall_connection(instance_id: str) -> None:
    st.markdown("#### 🛡️ Firewalls' Connection to This Model")
    guidance_panel.render_task_intro(
        "Recall the Firewall Investigation - now see exactly which layers a firewall decision can actually draw on.",
        why="A firewall decision can involve source/destination address, protocol, port, connection state, and policy - spanning multiple layers depending on the firewall's actual capability.",
    )
    _mark_interacted(instance_id)

    st.code("Packet\n  ↓\nFirewall evaluates: source, destination, protocol, port, state, policy\n  ↓\nALLOW / DENY", language=None)
    st.warning("**Firewall behavior can involve multiple layers** - from simple address/port filtering (Layer 3/4) to full application-aware inspection (Layer 7) - depending on the specific firewall's functionality.")

    render_resource_link("firewall_investigation", label="→ Revisit the Firewall Investigation", key=f"osienc_{instance_id}_fw_link")

    guidance_panel.render_next_step("Trace one complete, realistic connection from DNS all the way through TLS and HTTP.")


_SECTION_RENDERERS = {
    "encapsulation": _render_encapsulation,
    "decapsulation": _render_decapsulation,
    "hop_by_hop_vs_end_to_end": _render_hop_by_hop_vs_end_to_end,
    "router_hop": _render_router_hop,
    "nat_connection": _render_nat_connection,
    "firewall_connection": _render_firewall_connection,
}