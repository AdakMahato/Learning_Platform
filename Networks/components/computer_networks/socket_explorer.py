"""Socket lifecycle: server/client sequences, a practical example, and endpoint identification practice.

    Workshop / Sandbox
          v
    components.computer_networks.application_services_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.application_services_model import identify_socket_roles


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "sockets_intro")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown socket_explorer section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("sockx_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("sockx_instances", {})[instance_id] = True


# --- Section 1: Sockets Intro (connect to Transport Workshop) --------------


def _render_sockets_intro(instance_id: str) -> None:
    st.markdown("#### 🔌 Sockets, Revisited")
    guidance_panel.render_task_intro(
        "Recall the socket concept from the Transport Workshop - now see the actual API calls involved.",
        why="Every application service in this Workshop - FTP, SMTP, IMAP - ultimately runs on top of exactly this mechanism.",
    )
    _mark_interacted(instance_id)

    st.info("Applications use **sockets** to interact with transport services - the interface between an application and TCP/UDP.")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Server**")
        st.code("socket()\nbind()\nlisten()\naccept()", language=None)
    with col2:
        st.markdown("**Client**")
        st.code("socket()\nconnect()", language=None)
    st.markdown("**Both sides, once connected:** `send()` / `receive()` ... eventually `close()`.")

    guidance_panel.render_next_step("Walk through this exact sequence step by step.")


# --- Section 2: Socket Lifecycle (interactive step-through) ---------------


def _render_socket_lifecycle(instance_id: str) -> None:
    st.markdown("#### 🔄 Socket Lifecycle")
    key = f"sockx_{instance_id}_lifecycle"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Step through the server and client socket sequence.",
            why="Every step here has a real purpose - none of these calls are optional or interchangeable.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    steps = [
        ("Server", "socket()", "Create a new socket."), ("Server", "bind()", "Associate the socket with a local address/port."),
        ("Server", "listen()", "Mark the socket as ready to accept incoming connections."),
        ("Client", "socket()", "Create the client's own socket."), ("Client", "connect()", "Initiate a connection to the server's address/port."),
        ("Server", "accept()", "Accept the incoming connection, producing a new connected socket."),
        ("Both", "send() / receive()", "Exchange application data over the now-established connection."),
        ("Both", "close()", "Terminate the connection and release the socket."),
    ]
    step_index = st.session_state.get(f"{key}_step", 0)
    col1, col2 = st.columns(2)
    if col1.button("▶ Next step", key=f"{key}_next", disabled=step_index >= len(steps) - 1):
        st.session_state[f"{key}_step"] = step_index + 1
        st.rerun()
    if col2.button("↺ Restart", key=f"{key}_restart"):
        st.session_state[f"{key}_step"] = 0
        st.rerun()

    for i, (who, call, explanation) in enumerate(steps[:step_index + 1]):
        marker = "→" if i == step_index else "✓"
        st.code(f"{marker} [{who}] {call}\n    {explanation}", language=None)

    guidance_panel.render_next_step("See this exact sequence with real IP addresses and ports.")


# --- Section 3: Socket Practical Example -----------------------------


def _render_socket_practical(instance_id: str) -> None:
    st.markdown("#### 📍 A Practical Example")
    guidance_panel.render_task_intro(
        "Look at a real server/client socket pair with actual addresses.",
        why="This makes the abstract lifecycle concrete - and reveals an important distinction about the server's own socket.",
    )
    _mark_interacted(instance_id)

    st.code("Server: 10.0.0.10:5000  (listening socket)\nClient: 10.0.0.20:50001  (ephemeral client socket)", language=None)
    st.warning("The server's original **listening socket** stays open to accept new connections - `accept()` produces a *separate*, newly-connected socket the server uses to actually communicate with this specific client.")

    guidance_panel.render_next_step("Practice identifying these roles yourself from raw addressing alone.")


# --- Section 4: Socket Addressing Practice (interactive) -------------------


def _render_socket_addressing_practice(instance_id: str) -> None:
    st.markdown("#### ✍️ Socket Addressing Practice")
    key = f"sockx_{instance_id}_practice"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Given a server and client address pair, identify each role - then check against the real computed answer.",
            why="This is exactly the reasoning skill needed to read any real connection log or packet capture.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Server:** `192.168.1.10:8080`  •  **Client:** `192.168.1.20:51234`")
    answer = st.radio("Which is the destination port for traffic the client sends?", ["8080", "51234"], key=f"{key}_q", index=None)
    result = identify_socket_roles("192.168.1.10", 8080, "192.168.1.20", 51234)
    if answer:
        correct = str(result["destination_port_from_client"])
        if answer == correct:
            st.success(f"Correct - {correct} is the server's listening port, and the client's traffic is destined for it.")
        else:
            st.error(f"Not quite - the destination port from the client's perspective is {correct} (the server's listening port). {answer} is the client's own ephemeral source port.")

    guidance_panel.render_next_step("See a simple, complete socket exchange end to end.")


# --- Section 5: Simple Socket Demo -----------------------------------


def _render_socket_demo(instance_id: str) -> None:
    st.markdown("#### 💻 A Simple Socket Exchange")
    guidance_panel.render_task_intro(
        "Watch a minimal client-server exchange over a raw socket - no application protocol on top, just the socket mechanism itself.",
        why="This is the same underlying mechanism every application protocol you've learned in this course actually runs on.",
    )
    _mark_interacted(instance_id)

    st.code(
        "Server listens: TCP 5000\n\n"
        "Client connects.\n\n"
        "Client sends: \"HELLO\"\n"
        "Server responds: \"HELLO CLIENT\"",
        language=None,
    )
    st.caption("Labeled as an educational socket-level demonstration - a real socket server would typically implement an actual application protocol on top of this same mechanism.")

    guidance_panel.render_next_step("With sockets fully covered, shift from applications people directly use to applications that manage the network itself.")


_SECTION_RENDERERS = {
    "sockets_intro": _render_sockets_intro,
    "socket_lifecycle": _render_socket_lifecycle,
    "socket_practical": _render_socket_practical,
    "socket_addressing_practice": _render_socket_addressing_practice,
    "socket_demo": _render_socket_demo,
}