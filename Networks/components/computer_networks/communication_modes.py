"""Communication mode simulator (simplex / half-duplex / full-duplex).

Complements (does not replace) the conceptual simplex/half/full-duplex
comparison already in components.computer_networks.transmission_media - this module adds a
hands-on TALK-button simulation showing what "only one direction at a
time" actually feels like in practice, plus a throughput/waiting-time
comparison across all three modes for the same amount of data.

    Story / Sandbox
          v
    Talk-turn state (this module) - a small, explicit state machine per
    instance_id tracking whose turn it is and how much time has been
    spent waiting
          v
    plain Streamlit widgets - no new visualization system

The waiting-time/throughput comparison is an explicitly simplified
educational model (fixed per-message time, no real transmission delay
calculation) - see the note rendered alongside it.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

MESSAGE_TIME_MS = 200  # illustrative, fixed time to "say" one message


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("comm_modes_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {
            "half_turn": None, "half_messages_a": 0, "half_messages_b": 0, "half_blocked_attempts": 0,
            "full_messages_a": 0, "full_messages_b": 0,
        }
    return all_instances[instance_id]


def render(config: dict[str, Any] | None = None) -> None:
    """Render one section of the communication mode simulator.

    config:
        instance_id: namespaces state (default "default").
        section: "simplex" (default), "half_duplex", "full_duplex", or "comparison".
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "simplex")

    renderer = {
        "simplex": _render_simplex,
        "half_duplex": _render_half_duplex,
        "full_duplex": _render_full_duplex,
        "comparison": _render_comparison,
    }.get(section)
    if renderer is None:
        st.error(f"Unknown communication mode section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("comm_modes_instances", {})


def _mark_interacted(instance_id: str) -> None:
    _get_state(instance_id)


# --- Simplex ------------------------------------------------------------


def _render_simplex(instance_id: str) -> None:
    st.markdown("#### 📺 Simplex")
    guidance_panel.render_task_intro(
        "Watch a simplex connection: information flows in exactly one direction, always.",
        why="Before comparing the more common two-way modes, it helps to see the simplest possible case first.",
    )
    _mark_interacted(instance_id)
    st.code("TV Station\n   |\n   v\nTelevision", language=None)
    st.caption("Examples: television broadcast, radio broadcast - the receiver has no way to talk back on this same channel.")
    guidance_panel.render_explanation(
        "There's no 'other direction' to even ask about here - the television never sends anything "
        "back to the station over this channel. This is the baseline every other mode adds "
        "capability on top of."
    )


# --- Half-duplex ----------------------------------------------------------


def _render_half_duplex(instance_id: str) -> None:
    st.markdown("#### 🎙️ Half-Duplex")
    key = f"comm_{instance_id}_half"

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Press TALK as device A, then try pressing TALK as device B while A is still talking.",
            why="A walkie-talkie is the classic half-duplex example - we want to feel the specific limitation, not just read about it.",
            look_for="What happens when you try to talk while the other side is already talking.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    state = _get_state(instance_id)
    st.code("Walkie-talkie\nA <-> B\n(not at the same time)", language=None)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Device A**")
        if st.button("🎙️ TALK (A)", key=f"{key}_talk_a", disabled=state["half_turn"] == "B"):
            state["half_turn"] = "A"
            state["half_messages_a"] += 1
    with col2:
        st.markdown("**Device B**")
        blocked = state["half_turn"] == "A"
        if st.button("🎙️ TALK (B)", key=f"{key}_talk_b", disabled=blocked):
            state["half_turn"] = "B"
            state["half_messages_b"] += 1

    if state["half_turn"] == "A":
        st.info("🔴 A is transmitting. B's TALK button is disabled until A releases.")
    elif state["half_turn"] == "B":
        st.info("🔴 B is transmitting. A's TALK button is disabled until B releases.")

    if st.button("🔓 Release", key=f"{key}_release"):
        state["half_turn"] = None

    st.caption(f"Messages sent - A: {state['half_messages_a']}, B: {state['half_messages_b']}")

    if state["half_messages_a"] and state["half_messages_b"]:
        guidance_panel.render_explanation(
            "Notice you could never press both TALK buttons successfully at once - one side always "
            "has to wait for the other to release before it can transmit. That waiting time is the "
            "direct cost of half-duplex communication, even though both directions are technically "
            "possible over the same link."
        )
        with st.expander("📖 Learn more"):
            st.markdown(
                "Only one device can transmit at a time, even though the link itself supports both "
                "directions. Older Ethernet hubs operated this way - if two devices transmitted "
                "simultaneously, a **collision** occurred and both had to retransmit after a random "
                "wait. Modern switched Ethernet avoids this entirely (see full-duplex, next)."
            )


# --- Full-duplex ----------------------------------------------------------


def _render_full_duplex(instance_id: str) -> None:
    st.markdown("#### 📞 Full-Duplex")
    key = f"comm_{instance_id}_full"

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Press TALK as device A and device B at the same time - notice neither one is ever disabled.",
            why="A phone call is the classic full-duplex example - both people can talk and listen simultaneously.",
            look_for="Whether either button is ever blocked, no matter what order you press them in.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    state = _get_state(instance_id)
    st.code("Telephone call\nA <=> B\n(simultaneously)", language=None)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Device A**")
        if st.button("📞 TALK (A)", key=f"{key}_talk_a"):
            state["full_messages_a"] += 1
    with col2:
        st.markdown("**Device B**")
        if st.button("📞 TALK (B)", key=f"{key}_talk_b"):
            state["full_messages_b"] += 1

    st.success("🟢 Both directions are always available - neither button is ever disabled.")
    st.caption(f"Messages sent - A: {state['full_messages_a']}, B: {state['full_messages_b']}")

    if state["full_messages_a"] and state["full_messages_b"]:
        guidance_panel.render_explanation(
            "Unlike half-duplex, neither device ever had to wait for the other - both directions "
            "have their own independent capacity. This is exactly why modern switched Ethernet "
            "connections run full-duplex: a device can send and receive at the same time without "
            "any collision risk at all."
        )


# --- Comparison -----------------------------------------------------------


def _render_comparison(instance_id: str) -> None:
    st.markdown("#### ⚖️ Communication Mode Comparison")
    guidance_panel.render_task_intro(
        "Send the same 10 messages in each direction under all three modes, and compare how long it takes.",
        why="The TALK-button feel is useful intuition - now let's see the actual time cost in numbers.",
        look_for="How much slower half-duplex is than full-duplex for the exact same amount of data.",
    )
    _mark_interacted(instance_id)

    message_count = st.slider("Messages to send, each direction", 1, 20, 10, key=f"comm_{instance_id}_count")

    full_duplex_time = message_count * MESSAGE_TIME_MS
    half_duplex_time = message_count * 2 * MESSAGE_TIME_MS  # both directions share the same channel serially
    simplex_time_one_direction = message_count * MESSAGE_TIME_MS

    col1, col2, col3 = st.columns(3)
    col1.metric("Simplex (one direction only)", f"{simplex_time_one_direction} ms", help="The other direction simply isn't possible at all.")
    col2.metric("Half-duplex (both directions)", f"{half_duplex_time} ms")
    col3.metric("Full-duplex (both directions)", f"{full_duplex_time} ms")

    st.caption(
        f"Effective throughput for {message_count} messages each direction: half-duplex takes "
        f"**{half_duplex_time / full_duplex_time:.1f}x** as long as full-duplex, since the two "
        "directions have to take turns instead of running simultaneously."
    )
    guidance_panel.render_explanation(
        "This is exactly why modern Ethernet uses full-duplex: with a dedicated switch port per "
        "device (rather than a shared hub), there's no reason to make both directions take turns - "
        "the cabling itself has separate send and receive paths, so both can be used at once with "
        "zero collision risk."
    )
    with st.expander("📖 Learn more: this is a simplified model"):
        st.markdown(
            "This comparison uses a fixed, illustrative time per message - it doesn't model real "
            "transmission delay, propagation delay, or protocol overhead (covered in depth in the "
            "Network Performance Simulator). The *relative* pattern - half-duplex taking roughly "
            "twice as long as full-duplex for the same two-way traffic - is the real, general "
            "takeaway."
        )