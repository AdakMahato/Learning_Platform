"""Application services, the client/server model, service ports, and
application-vs-transport protocol.

    Workshop / Sandbox
          v
    Streamlit rendering (no engine dependency - purely conceptual content)
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "what_is_a_service")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown client_server_intro section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("csi_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("csi_instances", {})[instance_id] = True


# --- Section 1: What Is an Application-Layer Service? ---------------------


def _render_what_is_a_service(instance_id: str) -> None:
    st.markdown("#### 📨 What Is an Application-Layer Service?")
    guidance_panel.render_task_intro(
        "A laptop connects across the network to a server. Think about what the server is actually providing.",
        why="Every protocol in this Workshop - FTP, email, SNMP, sockets - is really just a different answer to this same question.",
    )
    _mark_interacted(instance_id)

    st.code("Laptop\n  ↓\nNetwork\n  ↓\nServer", language=None)
    st.markdown("**What is the server actually providing?**")
    st.info("A **network service** is a function made available to clients over the network - web service, DNS service, mail service, file transfer, remote access, monitoring.")
    st.caption("The application layer defines protocols and message formats applications use to communicate - it doesn't require a single traditional 'dedicated server process' architecture in every case.")

    guidance_panel.render_next_step("Learn the two roles every one of these services involves.")


# --- Section 2: Client / Server Model --------------------------------------


def _render_client_server_model(instance_id: str) -> None:
    st.markdown("#### 🖥️ Client / Server Model")
    guidance_panel.render_task_intro(
        "Look at three different services through the same two-role lens.",
        why="This single pattern - request/response between a client and a server - underlies almost everything in this Workshop.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Client:** requests/uses a service. **Server:** provides the service.")
    st.code("Client → request → Server\nServer → response → Client", language=None)
    st.table({"Client": ["Web browser", "Mail client", "FTP client"], "Server": ["Web server", "Mail server", "FTP server"]})

    guidance_panel.render_next_step("Make sure you don't walk away with an overly simple mental model of what a client or server actually is.")


# --- Section 3: Client/Server Is Not "One Device = Client" -----------------


def _render_not_one_device(instance_id: str) -> None:
    st.markdown("#### 🔀 Client/Server Isn't \"One Device = Client\"")
    guidance_panel.render_task_intro(
        "Look at everything a single laptop might actually be running at once.",
        why="Client and server are roles an application plays - not a permanent label for a physical device.",
    )
    _mark_interacted(instance_id)

    st.markdown("**A laptop might simultaneously run:**")
    st.markdown("- DNS client, web browser, SSH client *(all client roles)*")
    st.markdown("- ...but it could also run a web server or file server *(server roles)*")
    st.warning("The same physical machine can run both client and server applications at once - \"client\" and \"server\" describe a role in a specific interaction, not a fixed identity for the device.")

    guidance_panel.render_next_step("Connect these services directly to the Transport Workshop you already completed.")


# --- Section 4: Service Ports ------------------------------------------


def _render_service_ports(instance_id: str) -> None:
    st.markdown("#### 🔌 Service Ports")
    guidance_panel.render_task_intro(
        "Review the conventional ports for several application services.",
        why="This connects directly to the ports/sockets material from the Transport Workshop - now applied to specific real services.",
    )
    _mark_interacted(instance_id)

    st.table({
        "Service": ["HTTP", "HTTPS", "FTP", "SSH", "SMTP", "DNS", "IMAP", "POP3", "SNMP"],
        "Common Port": ["80", "443", "21", "22", "25", "53", "143", "110", "161/162"],
    })
    st.error("**Do not treat these as immutable.** Ports are conventional defaults - administrators can and do configure services differently.")

    guidance_panel.render_next_step("Learn a distinction that trips up a lot of students: application protocol vs. transport protocol.")


# --- Section 5: Application Protocol + TCP/UDP -----------------------------


def _render_app_vs_transport(instance_id: str) -> None:
    st.markdown("#### 🗂️ Application Protocol vs. Transport Protocol")
    guidance_panel.render_task_intro(
        "Compare the full protocol stack for three different services.",
        why="Confusing these two layers is a common source of confusion - they answer genuinely different questions.",
    )
    _mark_interacted(instance_id)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("**Web browsing**")
        st.code("Browser\n  ↓\nHTTP\n  ↓\nTCP\n  ↓\nIP\n  ↓\nEthernet", language=None)
    with col2:
        st.markdown("**DNS lookup**")
        st.code("Resolver\n  ↓\nDNS\n  ↓\nUDP/TCP\n  ↓\nIP\n  ↓\nEthernet", language=None)
    with col3:
        st.markdown("**Monitoring**")
        st.code("Manager\n  ↓\nSNMP\n  ↓\nUDP\n  ↓\nIP\n  ↓\nEthernet", language=None)

    st.info("**Application protocol** (HTTP, DNS, SNMP) is not the same thing as **transport protocol** (TCP, UDP) - each application protocol chooses whichever transport fits its needs.")

    guidance_panel.render_next_step("See what a server actually does internally, in general terms, before diving into specific protocols.")


# --- Section 6: What Does a Server Actually Do? ----------------------------


def _render_server_workflow(instance_id: str) -> None:
    st.markdown("#### ⚙️ What Does a Server Actually Do?")
    guidance_panel.render_task_intro(
        "Read through the general workflow every server follows, regardless of which specific protocol it implements.",
        why="Every protocol you learn in this Workshop is a specific version of this same general pattern.",
    )
    _mark_interacted(instance_id)

    st.code("Listen\n  ↓\nReceive request\n  ↓\nParse request\n  ↓\nPerform application logic\n  ↓\nCreate response\n  ↓\nSend response", language=None)
    st.caption("The protocol defines what messages *mean*; the application implements the actual service behavior behind those messages.")

    guidance_panel.render_next_step("Apply this exact pattern to a real, concrete problem: moving a large file between two machines.")


_SECTION_RENDERERS = {
    "what_is_a_service": _render_what_is_a_service,
    "client_server_model": _render_client_server_model,
    "not_one_device": _render_not_one_device,
    "service_ports": _render_service_ports,
    "app_vs_transport": _render_app_vs_transport,
    "server_workflow": _render_server_workflow,
}