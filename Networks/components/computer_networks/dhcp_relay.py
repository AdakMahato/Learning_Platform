"""DHCP relay: why broadcast doesn't cross routers, and relay configuration.

    Puzzle / Sandbox
          v
    Pure relay-configuration check (this module) - a small, genuinely
    testable "does the configured relay target actually match the real
    server" check
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

REAL_DHCP_SERVER = "192.168.50.10"


def relay_forward_result(configured_target: str) -> tuple[bool, str]:
    """Whether a relay configured to forward to `configured_target` would
    actually reach the real DHCP server, and a short reason.
    """
    if configured_target.strip() == REAL_DHCP_SERVER:
        return True, f"The relay forwards to {REAL_DHCP_SERVER} - the request reaches the real DHCP server."
    return False, f"The relay is configured to forward to {configured_target or '(nothing)'}, not the real server at {REAL_DHCP_SERVER} - the request fails to reach a working DHCP server."


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("dhcp_relay_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {}
    return all_instances[instance_id]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "relay_intro")
    renderer = {"relay_intro": _render_relay_intro, "visualization": _render_visualization, "configuration": _render_configuration}.get(section)
    if renderer is None:
        st.error(f"Unknown dhcp_relay section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("dhcp_relay_instances", {})


def _mark_interacted(instance_id: str) -> None:
    _get_state(instance_id)


# --- Section 1: Relay Intro ------------------------------------------


def _render_relay_intro(instance_id: str) -> None:
    st.markdown("#### 🌉 What If the Server Is Somewhere Else?")
    key = f"dhcp_relay_{instance_id}_intro"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Predict what happens when a client's DHCP Discover broadcast reaches a router, if the DHCP server is on a different subnet entirely.",
            why="Every DORA example so far assumed the server was reachable directly - real networks often centralize DHCP on one server for many subnets.",
            look_for="Whether you think the broadcast simply continues across the router.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.code("Client subnet\n   |\nRouter / DHCP Relay\n   |\nServer subnet\n   |\nDHCP Server", language=None)

    prediction = st.radio("Will the client's broadcast simply cross the router to reach the server?", ["Yes, broadcasts cross routers normally", "No, routers generally don't forward ordinary broadcast traffic"], key=f"{key}_predict", index=None)
    if prediction:
        if "No" in prediction:
            st.success("Correct.")
        else:
            st.info("Actually, no - routers generally do not forward ordinary IPv4 broadcast traffic between subnets.")
        guidance_panel.render_explanation(
            "A broadcast is deliberately scoped to the local network segment - routers exist partly "
            "to *contain* broadcast traffic, not spread it everywhere. Without something specifically "
            "designed to help, a client's Discover broadcast would never reach a DHCP server on "
            "another subnet at all."
        )
    guidance_panel.render_next_step("Meet the mechanism that solves exactly this problem: the DHCP relay agent.")


# --- Section 2: Visualization -------------------------------------------


def _render_visualization(instance_id: str) -> None:
    st.markdown("#### 🔀 DHCP Relay Agent")
    guidance_panel.render_task_intro(
        "Click each device in the exchange below to see exactly what it's doing.",
        why="A relay agent's whole job is to bridge exactly the gap you just identified.",
        look_for="How the relay converts a broadcast into something that can actually cross the router.",
    )
    _mark_interacted(instance_id)

    st.info("**DHCP Relay Agent** - receives DHCP messages from clients and forwards them toward a DHCP server, allowing centralized DHCP service across routed subnets.")

    choice = st.radio("Inspect:", ["Client", "Relay", "Server"], key=f"dhcp_relay_{instance_id}_viz_choice", horizontal=True)
    st.code("Client\n  | DHCP Discover (broadcast)\n  v\nRelay\n  | DHCP Discover (unicast, to the server)\n  v\nDHCP Server\n  | DHCP Offer\n  v\nRelay\n  | DHCP Offer\n  v\nClient", language=None)

    if choice == "Client":
        st.caption("The client behaves exactly as before - broadcasting a Discover with no knowledge that a relay is even involved.")
    elif choice == "Relay":
        st.caption("The relay (commonly running on the router) receives the broadcast on the client's subnet, then re-sends it as a normal unicast message directly to the DHCP server's actual address - something a plain broadcast could never do on its own.")
    else:
        st.caption("The DHCP server sees a request that looks like it's coming from the relay, and sends its response back through the relay, which then delivers it to the original client.")

    guidance_panel.render_explanation(
        "The relay doesn't generate any configuration itself - it purely bridges the addressing gap, "
        "converting a broadcast the router wouldn't forward into a normal unicast message the router "
        "handles just like any other packet."
    )
    guidance_panel.render_next_step("Try configuring a relay yourself.")


# --- Section 3: Configuration Puzzle --------------------------------------


def _render_configuration(instance_id: str) -> None:
    st.markdown("#### 🛠️ Configure the Relay")
    key = f"dhcp_relay_{instance_id}_config"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"The router/relay is at 192.168.20.1. The real DHCP server is at {REAL_DHCP_SERVER}. Configure the relay's forwarding target, then test it.",
            why="A relay is only useful if it's actually pointed at the real server - worth seeing what happens when it isn't.",
            look_for="What happens if you deliberately configure the wrong target.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown(f"**Router / Relay:** `192.168.20.1`  •  **Actual DHCP Server:** `{REAL_DHCP_SERVER}`")
    target = st.text_input("DHCP server address to forward to", value="", key=f"{key}_target", placeholder=REAL_DHCP_SERVER)

    if st.button("Test the request", key=f"{key}_test"):
        success, message = relay_forward_result(target)
        st.session_state[f"{key}_result"] = (success, message)

    result = st.session_state.get(f"{key}_result")
    if result:
        success, message = result
        if success:
            st.success(message)
        else:
            st.error(message)
        guidance_panel.render_explanation(
            "The relay's forwarding target is just a configuration value like any other - if it "
            "doesn't exactly match a real, working DHCP server, every request that depends on it "
            "fails, even though the client and the relay itself are both behaving correctly."
        )
    guidance_panel.render_next_step("With the network side covered, it's time to focus on what happens when DHCP fails.")