"""Stateless vs. stateful filtering, connection state, and direction.

    Investigation / Sandbox
          v
    Pure connection-state machine (this module) - a real, deterministic
    TCP-handshake-driven state progression, reused by every section here
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

TCP_FLOW: list[dict[str, str]] = [
    {"flag": "SYN", "direction": "Client → Server", "state_after": "NEW"},
    {"flag": "SYN-ACK", "direction": "Server → Client", "state_after": "NEW (response seen)"},
    {"flag": "ACK", "direction": "Client → Server", "state_after": "ESTABLISHED"},
]


def next_state(current_state: str, flag: str) -> str:
    """Given the connection's current state and the next TCP flag
    observed, return the new state - a pure, deterministic simplified
    state machine (not a complete production TCP/firewall state machine).
    """
    if flag == "SYN":
        return "NEW"
    if flag == "SYN-ACK":
        return "NEW (response seen)"
    if flag == "ACK":
        return "ESTABLISHED"
    return current_state


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "stateless")
    renderer = {
        "stateless": _render_stateless,
        "stateful": _render_stateful,
        "comparison": _render_comparison,
        "inbound_outbound": _render_inbound_outbound,
    }.get(section)
    if renderer is None:
        st.error(f"Unknown firewall_state section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("firewall_state_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("firewall_state_instances", {})[instance_id] = True


# --- Section 1: Stateless Filtering ------------------------------------


def _render_stateless(instance_id: str) -> None:
    st.markdown("#### 📄 Stateless Filtering")
    guidance_panel.render_task_intro(
        "Watch a TCP handshake, one packet at a time, from a stateless filter's point of view.",
        why="Understanding the simpler model first makes the stateful model's added value much clearer.",
        look_for="That each packet is judged entirely on its own - nothing is remembered between packets.",
    )
    _mark_interacted(instance_id)

    st.info("**Stateless filtering:** each packet is evaluated independently, using only that packet's own fields against the rule list - with no memory of any packet that came before it.")

    for step in TCP_FLOW:
        st.code(f"{step['direction']}: {step['flag']}", language=None)
    st.caption("A stateless filter checks each of these three packets against the rule list completely separately - it has no concept of them being part of the same conversation.")

    guidance_panel.render_explanation(
        "This means a stateless filter needs an explicit rule for *both* directions of a connection - "
        "one for the outbound request, and a separate one for the inbound reply - since it has no way "
        "to recognize the reply as \"belonging to\" a connection that was already permitted."
    )
    guidance_panel.render_next_step("See the alternative: a firewall that actually tracks the connection.")


# --- Section 2: Stateful Filtering ---------------------------------------


def _render_stateful(instance_id: str) -> None:
    st.markdown("#### 🔄 Stateful Firewalling")
    key = f"firewall_state_{instance_id}_stateful"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Step through the same handshake again, but now watch the connection-state table update.",
            why="This is the mechanism that lets a firewall automatically permit return traffic, without a separate explicit rule for it.",
            look_for="How the state changes with each packet, converging on ESTABLISHED.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.info("**Stateful firewall:** tracks connection/flow state, so it can recognize a packet as part of an existing, already-permitted connection rather than judging it in isolation.")

    step_index = st.session_state.get(f"{key}_step", 0)
    col1, col2 = st.columns(2)
    with col1:
        if st.button("▶ Next packet", key=f"{key}_next", disabled=step_index >= len(TCP_FLOW)):
            st.session_state[f"{key}_step"] = step_index + 1
            st.rerun()
    with col2:
        if st.button("↺ Restart", key=f"{key}_restart"):
            st.session_state[f"{key}_step"] = 0
            st.rerun()

    state = "(no connection yet)"
    for step in TCP_FLOW[:step_index]:
        state = next_state(state, step["flag"])
        st.markdown(f"**{step['direction']}: {step['flag']}** → state becomes `{state}`")

    st.markdown("**Connection table**")
    if step_index > 0:
        st.table({"Source": ["192.168.1.20:51542"], "Destination": ["93.184.216.34:443"], "Protocol": ["TCP"], "State": [state]})
    else:
        st.caption("(no entries yet)")

    if step_index >= len(TCP_FLOW):
        guidance_panel.render_explanation(
            "Once the connection reaches `ESTABLISHED`, the firewall recognizes any further packet "
            "belonging to this exact connection as return traffic - automatically, without needing a "
            "second explicit rule permitting the reply direction. Unsolicited traffic that doesn't "
            "match any tracked connection is handled according to the configured policy instead."
        )
    guidance_panel.render_next_step("Compare stateless and stateful side by side, directly.")


# --- Section 3: Comparison ----------------------------------------------


def _render_comparison(instance_id: str) -> None:
    st.markdown("#### ⚖️ Stateless vs. Stateful")
    guidance_panel.render_task_intro(
        "Compare both models across the same criteria.",
        why="Neither model is simply 'better' - each makes different trade-offs worth understanding clearly.",
    )
    _mark_interacted(instance_id)

    st.table({
        "": ["Information available", "Return traffic", "Connection tracking", "Unexpected/unsolicited packets"],
        "Stateless": ["Only the current packet's own fields", "Needs its own separate explicit rule", "None", "Evaluated like any other packet"],
        "Stateful": ["Current packet + tracked connection state", "Automatically recognized once established", "Maintains a connection table", "Can be flagged as not belonging to any known connection"],
    })

    guidance_panel.render_explanation(
        "Stateful filtering is more convenient (fewer explicit rules needed) and can reason about "
        "whole conversations, not just individual packets - but it requires the firewall to actually "
        "maintain that connection state, which is more resource-intensive than stateless filtering's "
        "simple independent packet checks. Neither is universally superior; the right choice depends "
        "on the specific device and its constraints."
    )
    guidance_panel.render_next_step("One more distinction before moving on: which direction traffic is flowing.")


# --- Section 4: Inbound vs. Outbound -------------------------------------


def _render_inbound_outbound(instance_id: str) -> None:
    st.markdown("#### ↔️ Inbound vs. Outbound")
    guidance_panel.render_task_intro(
        "Compare a policy applied to traffic leaving the network against one applied to traffic entering it.",
        why="Real firewall policy is very often different for each direction - worth being explicit about why.",
        look_for="Why a network might reasonably allow almost all outbound traffic while being strict about inbound traffic.",
    )
    _mark_interacted(instance_id)

    st.code("Internet\n   ↓\n[INBOUND POLICY]\n   ↓\nFirewall\n   ↓\n[OUTBOUND POLICY]\n   ↓\nLAN", language=None)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Outbound**")
        st.code("Laptop → Internet", language=None)
        st.caption("Traffic leaving the internal network, headed out.")
    with col2:
        st.markdown("**Inbound**")
        st.code("Internet → Internal Server", language=None)
        st.caption("Traffic arriving from outside, headed toward something internal.")

    guidance_panel.render_explanation(
        "A common real-world pattern: allow most outbound traffic (internal users generally initiate "
        "their own connections, and a stateful firewall then permits the returning replies "
        "automatically), while being much more restrictive inbound (external parties initiating "
        "connections toward internal resources is a meaningfully different risk). This isn't a "
        "universal rule - it's simply a common policy shape, built from the exact same rule-matching "
        "and direction concepts covered throughout this investigation."
    )
    guidance_panel.render_next_step("Connect this directly to what you already know: NAT.")