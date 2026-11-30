"""The DNS -> TCP/QUIC -> TLS -> HTTP journey, and the final flagship
end-to-end website journey through the full protocol stack.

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
from components.computer_networks.osi_resource_links import render_resource_link


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "protocol_stack_journey")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown osi_packet_journey section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("osipj_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("osipj_instances", {})[instance_id] = True

_JOURNEY_STAGES = (
    {"stage": "DNS lookup", "layer": "Application", "does": "Resolves the hostname to an IP address.", "activity_id": "dns_workshop"},
    {"stage": "TCP handshake (or QUIC)", "layer": "Transport", "does": "Establishes a reliable connection to the server's IP and port.", "activity_id": "tcp_workshop"},
    {"stage": "TLS handshake", "layer": "Presentation-adjacent (see the misconception note earlier)", "does": "Establishes an encrypted, authenticated channel over that connection.", "activity_id": "security_protocols_workshop"},
    {"stage": "HTTP request/response", "layer": "Application", "does": "The actual web request and response travel over the now-secured connection.", "activity_id": "application_services_workshop"},
)


# --- Section 1: DNS -> TCP/QUIC -> TLS -> HTTP -----------------------------


def _render_protocol_stack_journey(instance_id: str) -> None:
    st.markdown("#### 🌐 DNS → TCP/QUIC → TLS → HTTP")
    key = f"osipj_{instance_id}_stack"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A user types https://example.com. Step through every protocol that has to run before a single byte of the actual page arrives.",
            why="This ties together four entire Workshops you've already completed into one connected sequence.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    step_index = st.session_state.get(f"{key}_step", 0)
    col1, col2 = st.columns(2)
    if col1.button("▶ Next stage", key=f"{key}_next", disabled=step_index >= len(_JOURNEY_STAGES) - 1):
        st.session_state[f"{key}_step"] = step_index + 1
        st.rerun()
    if col2.button("↺ Restart", key=f"{key}_restart"):
        st.session_state[f"{key}_step"] = 0
        st.rerun()

    for i, stage in enumerate(_JOURNEY_STAGES[:step_index + 1]):
        marker = "→" if i == step_index else "✓"
        st.code(f"{marker} {stage['stage']}  ({stage['layer']})\n    {stage['does']}", language=None)

    current = _JOURNEY_STAGES[step_index]
    render_resource_link(current["activity_id"], label=f"→ Deep dive: {current['stage']}", key=f"{key}_link_{step_index}")

    guidance_panel.render_next_step("Now trace this exact journey across a full multi-router network, one layer at a time.")


# --- Section 2: Final Flagship End-to-End Website Journey ------------------

_FLAGSHIP_STAGES = (
    {"layer": "Application", "detail": "DNS resolves portal.example.edu to an IP address.", "activity_id": "dns_workshop"},
    {"layer": "Transport", "detail": "A TCP (or QUIC) connection is established to that IP on port 443.", "activity_id": "tcp_workshop"},
    {"layer": "Application/Security", "detail": "A TLS handshake secures the connection before any HTTP data is exchanged.", "activity_id": "security_protocols_workshop"},
    {"layer": "Application", "detail": "The actual HTTP request and response travel over the secured connection.", "activity_id": "application_services_workshop"},
    {"layer": "Network", "detail": "Each packet is routed hop-by-hop toward the destination IP, potentially through multiple routers.", "activity_id": "inside_the_router"},
    {"layer": "Data Link", "detail": "Each hop involves a fresh Ethernet (or Wi-Fi) frame with new MAC addresses for that specific link.", "activity_id": "datalink_lab"},
    {"layer": "Physical", "detail": "Every frame ultimately travels as real electrical, optical, or radio signals.", "activity_id": "connect_the_campus"},
)


def _render_flagship_journey(instance_id: str) -> None:
    st.markdown("#### 🏛️ The Complete Journey: https://portal.example.edu")
    key = f"osipj_{instance_id}_flagship"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "This is the flagship synthesis of this entire Workshop - and, in a real sense, of this entire course. Step through every layer this one request actually touches.",
            why="Every single stage below is something you've already learned in detail - this is where it all connects.",
            look_for="How many separate Workshops and Labs this one ordinary web request actually depends on.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    step_index = st.session_state.get(f"{key}_step", 0)
    col1, col2 = st.columns(2)
    if col1.button("▶ Next layer", key=f"{key}_next", disabled=step_index >= len(_FLAGSHIP_STAGES) - 1):
        st.session_state[f"{key}_step"] = step_index + 1
        st.rerun()
    if col2.button("↺ Restart", key=f"{key}_restart"):
        st.session_state[f"{key}_step"] = 0
        st.rerun()

    for i, stage in enumerate(_FLAGSHIP_STAGES[:step_index + 1]):
        marker = "→" if i == step_index else "✓"
        st.code(f"{marker} {stage['layer']}\n    {stage['detail']}", language=None)

    current = _FLAGSHIP_STAGES[step_index]
    render_resource_link(current["activity_id"], label="→ Deep dive into this layer", key=f"{key}_link_{step_index}")

    if step_index >= len(_FLAGSHIP_STAGES) - 1:
        st.success("Every layer of the model, in one real request - and every one of them is something you've already built or diagnosed yourself.")

    guidance_panel.render_next_step("With the full journey mapped, practice identifying which layer a given symptom actually belongs to.")


_SECTION_RENDERERS = {
    "protocol_stack_journey": _render_protocol_stack_journey,
    "flagship_journey": _render_flagship_journey,
}