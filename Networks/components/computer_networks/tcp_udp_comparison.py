"""Educational TCP vs. UDP delivery comparison.

A guided side-by-side comparison of TCP-like and UDP-like delivery
behavior, culminating in a game-state-update experiment that makes the
practical difference concrete rather than purely definitional. Built on
top of existing pieces:

    Mission / Sandbox / Concepts
          v
    Comparison model (this module) - owns the fixed update sequence and
    per-experiment widget state only
          v
    components.guidance_panel - the only Streamlit-aware instructional
    framing this module drives

This module does not implement TCP or UDP - it's a conceptual
illustration of the one property that matters most for this comparison
(ordered, gap-filling delivery vs. immediate, gap-tolerant delivery), not
a protocol simulation:
- No real retransmission, timers, sequence numbers, or checksums exist
  here - see components.computer_networks.tcp_simulator for the actual three-way handshake.
- "TCP-like" delivery in this module means "delivered to the application
  strictly in order, waiting for any earlier update," which is the
  behavioral consequence relevant here - not every TCP mechanism that
  produces it.

Reusable well beyond Mission 3: nothing here hard-codes a specific
mission - the update sequence and delay are plain, config-free widget
state owned entirely by this module.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

UPDATE_COUNT = 5
# Which update (1-indexed) is deliberately delayed/lost in the experiment.
DELAYED_UPDATE = 3


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("tcp_udp_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"delay_rounds": 2, "ran": False}
    return all_instances[instance_id]


def is_complete(instance_id: str) -> bool:
    """Whether the student has run the game-state experiment at least
    once. Used by the Mission Engine to gate stage progression.
    """
    state = st.session_state.get("tcp_udp_instances", {}).get(instance_id)
    return bool(state and state["ran"])


def render(config: dict[str, Any] | None = None) -> None:
    """Render the TCP vs. UDP comparison and game-state experiment.

    config:
        instance_id: namespaces state (default "default").
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🆚 TCP vs. UDP")
    guidance_panel.render_task_intro(
        "You already met TCP's three-way handshake in an earlier mission. Now let's compare "
        "how TCP and UDP actually deliver data once a connection - or just a stream of "
        "messages - is underway.",
        why="Neither one is simply \"better\" - they make opposite trade-offs, and which one "
            "fits depends entirely on what the application actually needs.",
    )

    _render_comparison_table()
    st.divider()
    _render_game_state_experiment(instance_id)


def _render_comparison_table() -> None:
    st.markdown("###### At a glance")
    st.table({
        "": ["Connection", "Reliability", "Ordering", "Overhead", "Typical use"],
        "TCP": [
            "Connection-oriented (handshake first)",
            "Reliable - lost data is retransmitted",
            "Ordered byte stream - data arrives in the order it was sent",
            "Higher - handshake, acknowledgments, retransmission logic",
            "File transfer, web pages, anything needing complete/correct data",
        ],
        "UDP": [
            "Connectionless - no handshake, just send",
            "No built-in guarantee - lost data simply stays lost",
            "No ordering guarantee - datagrams can arrive out of order",
            "Low - just enough to get a datagram to the right port",
            "Live video/voice, competitive games - anything where late data is worse than missing data",
        ],
    })

    with st.expander("📖 Learn more: TCP"):
        st.markdown(
            "**TCP (Transmission Control Protocol)** is **connection-oriented**: as you saw with the "
            "three-way handshake, both sides establish a connection before exchanging data. It "
            "provides **reliable delivery** - missing data gets retransmitted - and treats the "
            "connection as one continuous **ordered byte stream**, not a series of independent "
            "messages. It also includes **congestion control**: the sender deliberately slows down "
            "when it detects the network is struggling, rather than continuing to push data into an "
            "already-overloaded path."
        )
    with st.expander("📖 Learn more: UDP"):
        st.markdown(
            "**UDP (User Datagram Protocol)** is **connectionless** - there's no handshake, a sender "
            "just sends **datagrams** (independent messages) directly. It provides **no built-in "
            "retransmission guarantee** and **no ordering guarantee**: if a datagram is lost, UDP "
            "itself does nothing about it, and datagrams can arrive in a different order than they "
            "were sent. In exchange, it has **low protocol overhead** and lower latency for any "
            "single message, since there's no handshake delay and no waiting for earlier data before "
            "delivering later data."
        )


def _render_game_state_experiment(instance_id: str) -> None:
    st.markdown("###### 🧪 Experiment: game-state updates")
    guidance_panel.render_task_intro(
        f"You're sending {UPDATE_COUNT} game-state updates in a row, one every 50 ms. Update "
        f"#{DELAYED_UPDATE} is delayed - use the slider to control by how much - while the "
        "rest arrive right on schedule. Watch what each delivery model does about it.",
        why="This is exactly the situation a real-time multiplayer game faces constantly: a single "
            "update runs late, while everything after it is already ready to go.",
        look_for="Whether later updates wait for the late one, or get used immediately.",
    )

    state = _get_state(instance_id)
    state["delay_rounds"] = st.slider(
        f"How many rounds late is update #{DELAYED_UPDATE}?", 1, 5, state["delay_rounds"],
        key=f"tcpudp_{instance_id}_delay_rounds",
    )

    if st.button("▶ Run the experiment", key=f"tcpudp_{instance_id}_run"):
        state["ran"] = True

    if not state["ran"]:
        return

    delay_rounds = state["delay_rounds"]
    tcp_delivered, tcp_arrival_round = _simulate_tcp_like(delay_rounds)
    udp_delivered, udp_arrival_round = _simulate_udp_like(delay_rounds)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**TCP-like: strictly ordered**")
        _render_delivery_timeline(tcp_delivered, tcp_arrival_round)
    with col2:
        st.markdown("**UDP-like: deliver as it arrives**")
        _render_delivery_timeline(udp_delivered, udp_arrival_round)

    guidance_panel.render_observation(
        f"Updates #{DELAYED_UPDATE + 1}-#{UPDATE_COUNT} physically arrived on time in both cases - "
        "but under TCP-like delivery, the application didn't receive any of them until the late "
        f"update #{DELAYED_UPDATE} finally showed up, {delay_rounds} round(s) late."
    )
    guidance_panel.render_explanation(
        "This is **head-of-line blocking**: strictly ordered, reliable delivery means everything "
        "after a gap has to wait for that gap to be filled, even if it arrived perfectly fine on "
        "its own. UDP-like delivery hands each update to the application the moment *it* arrives, "
        "regardless of what happened to earlier ones - the application can then simply discard the "
        f"late update #{DELAYED_UPDATE} once it finally shows up, since a newer, more current update "
        "has already superseded it."
    )
    with st.expander("📖 Learn more: why games often prefer UDP-like behavior"):
        st.markdown(
            "A game-state update describes where things were *at a specific moment*. By the time a "
            "late update finally arrives, that moment has already passed - a newer update already "
            "describes the current state better. Waiting for the late one wouldn't just delay "
            "things; it would mean displaying *stale* information once it arrives. This is why many "
            "real-time multiplayer games send state updates over UDP (or a UDP-based protocol) "
            "instead of TCP, and build only the specific reliability they actually need - like "
            "player actions that truly can't be dropped - on top of it themselves."
        )


def _simulate_tcp_like(delay_rounds: int) -> tuple[list[int | None], dict[int, int]]:
    """Return (delivered_order, arrival_round_by_update).

    delivered_order[i] is which update number(s) were delivered to the
    application at round i+1 (None if nothing could be delivered that
    round - still waiting on the gap). Strictly ordered: update N cannot
    be delivered until 1..N-1 have all already been delivered. If several
    updates become deliverable in the same round (e.g. the late update
    arrives and unblocks ones already waiting), all of them are delivered
    together in that same round, matching how a real receive buffer would
    flush everything it's been holding the instant the gap is filled.
    """
    arrival_round = {
        i: (i + delay_rounds if i == DELAYED_UPDATE else i) for i in range(1, UPDATE_COUNT + 1)
    }
    total_rounds = max(arrival_round.values())
    arrived_by_round: dict[int, list[int]] = {}
    for update, round_num in arrival_round.items():
        arrived_by_round.setdefault(round_num, []).append(update)

    delivered: list[list[int] | None] = []
    next_expected = 1
    pending: set[int] = set()
    for round_num in range(1, total_rounds + 1):
        pending.update(arrived_by_round.get(round_num, []))
        delivered_this_round: list[int] = []
        while next_expected in pending:
            delivered_this_round.append(next_expected)
            pending.discard(next_expected)
            next_expected += 1
        delivered.append(delivered_this_round or None)
    return delivered, arrival_round


def _simulate_udp_like(delay_rounds: int) -> tuple[list[list[int] | None], dict[int, int]]:
    """Same shape as _simulate_tcp_like, but each update is delivered the
    instant it individually arrives - no waiting on any other update.
    """
    arrival_round = {
        i: (i + delay_rounds if i == DELAYED_UPDATE else i) for i in range(1, UPDATE_COUNT + 1)
    }
    total_rounds = max(arrival_round.values())
    arrived_by_round: dict[int, list[int]] = {}
    for update, round_num in arrival_round.items():
        arrived_by_round.setdefault(round_num, []).append(update)
    return [arrived_by_round.get(r) for r in range(1, total_rounds + 1)], arrival_round


def _render_delivery_timeline(delivered: list[list[int] | None], arrival_round: dict[int, int]) -> None:
    lines = []
    for round_num, updates in enumerate(delivered, start=1):
        if not updates:
            lines.append(f"Round {round_num}: — (waiting)")
            continue
        parts = []
        for update in updates:
            if update == DELAYED_UPDATE:
                parts.append(f"⏱️ Update #{update} (was late)")
            else:
                parts.append(f"✓ Update #{update}")
        lines.append(f"Round {round_num}: " + ", ".join(parts))
    st.markdown("  \n".join(lines))