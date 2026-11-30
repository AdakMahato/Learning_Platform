"""I/O Timing Lab: the Arc 11 engine for Experience 11.5.

    sync_async_intro    - synchronous vs. asynchronous is a TIMING
                        question (does the sender wait in lockstep?),
                        deliberately separated from polling vs.
                        interrupts (a NOTICING mechanism question).
    handshake_walkthrough - step through REQUEST -> READY -> ACKNOWLEDGE
                        -> TRANSFER -> IDLE against io_model's real
                        handshake state sequence.
    handshake_numerical - 120 + 30 + 20 = 170ns transaction latency,
                        fully derived.
    orthogonality_check - explicit misconception check: sync != polling
                        and async != interrupts are NOT the same axis.

    Arc 11 experience 11.5
          v
    components.computer_architecture.io_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.io_model import (
    compute_transaction_latency, handshake_states,
)

_NAMESPACE = "iotiming"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "handshake_walkthrough")
    renderer = {
        "sync_async_intro": _render_sync_async_intro,
        "handshake_walkthrough": _render_handshake_walkthrough,
        "handshake_numerical": _render_numerical,
        "orthogonality_check": _render_orthogonality,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown io_timing_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_sync_async_intro(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⏱️ Does Time Stand Still While You Wait?")
    key = f"{_NAMESPACE}_{instance_id}_intro"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Two CPU/device transactions: (1) the CPU issues a request and does nothing else until a response "
            "arrives on a fixed clock edge; (2) the CPU issues a request and the response can arrive at an "
            "unpredictable, un-clocked time. Predict which property this distinction actually describes.",
            why="This is a genuinely different question from 'how does the CPU notice completion' - and the two get "
            "confused constantly.",
        )
    st.session_state[key] = True

    guess = st.radio(
        "What does synchronous vs. asynchronous actually describe?",
        [
            "Whether the CPU polls or gets interrupted",
            "Whether the transfer is timed against a shared clock (synchronous) or can happen at an unpredictable time with no shared clock reference (asynchronous)",
        ],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("Whether the transfer"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again(
                "That's the polling-vs-interrupt question (how the CPU NOTICES something). Synchronous vs. "
                "asynchronous is about TIMING - whether events are locked to a shared clock or not."
            )
        st.markdown("**Synchronous transfer** - both sides agree on timing via a shared clock; events happen on known clock edges.")
        st.markdown("**Asynchronous transfer** - no shared clock; completion can occur at an arbitrary time, so an explicit handshake is needed to agree when data is valid.")
        guidance_panel.render_explanation(
            "Keep this distinct in your head from polling/interrupts. They answer different questions: TIMING "
            "(sync/async) versus NOTICING MECHANISM (polling/interrupt). The next task makes that independence explicit."
        )


def _render_handshake_walkthrough(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🤝 Step Through a Real Handshake")
    key = f"{_NAMESPACE}_{instance_id}_hs"
    states = handshake_states()

    if key not in st.session_state:
        st.session_state[f"{key}_idx"] = 0
        guidance_panel.render_task_intro(
            "Without a shared clock, both sides need an explicit protocol to agree data is valid. Step through the "
            "real handshake state by state.",
            why="Each click advances the SAME state sequence the model itself defines - not a decorative animation.",
        )
    st.session_state[key] = True

    idx = st.session_state[f"{key}_idx"]
    st.code(" -> ".join(f"[{s}]" if i == idx else s for i, s in enumerate(states)), language=None)
    st.markdown(f"**Current state:** `{states[idx]}` ({idx + 1} / {len(states)})")

    if idx < len(states) - 1:
        if st.button("Advance handshake", key=f"{key}_advance"):
            st.session_state[f"{key}_idx"] += 1
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
    else:
        st.success("✅ Handshake returned to IDLE - one full transaction complete.")
        if st.button("Restart", key=f"{key}_restart"):
            st.session_state[f"{key}_idx"] = 0
            st.rerun()

    st.markdown(
        "- **REQUEST** - initiator signals it wants a transfer.\n"
        "- **READY** - the other side signals it can proceed.\n"
        "- **ACKNOWLEDGE** - the initiator confirms it saw READY.\n"
        "- **TRANSFER** - data actually moves.\n"
        "- **IDLE** - back to the resting state, transaction complete."
    )


def _render_numerical(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 What Does a Handshake Actually Cost in Time?")
    key = f"{_NAMESPACE}_{instance_id}_num"
    request_to_ready = config.get("request_to_ready", 120)
    acknowledge = config.get("acknowledge", 30)
    transfer = config.get("transfer", 20)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"REQUEST-to-READY delay = {request_to_ready}ns. ACKNOWLEDGE = {acknowledge}ns. TRANSFER = {transfer}ns. "
            "Predict the total transaction latency, BEFORE calculating.",
            why="An asynchronous handshake's total latency is the sum of its real component delays - not a single fixed number.",
        )
    st.session_state[key] = True

    guess = st.number_input("Predict total transaction latency (ns):", min_value=0.0, step=5.0, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        total = compute_transaction_latency(request_to_ready, acknowledge, transfer)
        st.code(
            f"total latency = request_to_ready + acknowledge + transfer\n"
            f"              = {request_to_ready} + {acknowledge} + {transfer}\n"
            f"              = {total:.0f} ns",
            language=None,
        )
        if abs(guess - total) < 1:
            guidance_panel.render_success(f"Correct: {total:.0f} ns.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}; it's {total:.0f} ns.")
        guidance_panel.render_explanation(
            "Every handshake stage before a shared clock existed had to be paid for explicitly in time - this is "
            "part of the real cost of asynchronous coordination, independent of whether the CPU is polling or "
            "getting interrupted about the outcome."
        )


def _render_orthogonality(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧭 Two Different Axes, Not One")
    key = f"{_NAMESPACE}_{instance_id}_ortho"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Predict: is a synchronous transfer always polled, and an asynchronous transfer always interrupt-driven?",
            why="These sound like they should line up. They don't - and assuming they do is one of the most common mistakes in this material.",
        )
    st.session_state[key] = True

    guess = st.radio(
        "Are sync/async and polling/interrupt the same distinction?",
        ["Yes - synchronous means polled, asynchronous means interrupt-driven", "No - they are independent axes: a transfer can be synchronous AND either polled or interrupt-driven, and likewise for asynchronous"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("No"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("They are independent. Sync/async is about TIMING; polling/interrupt is about how completion is NOTICED. Either combination is possible.")
        st.markdown(
            "| | Polled | Interrupt-driven |\n|---|---|---|\n"
            "| **Synchronous** | CPU checks status on clock-aligned steps | Device signals completion; timing is still clock-aligned |\n"
            "| **Asynchronous** | CPU checks status with no fixed timing assumption | Device signals completion at an arbitrary time |"
        )
        guidance_panel.render_explanation(
            "Keeping these two questions separate - WHEN does something happen (sync/async) vs. HOW does the CPU "
            "find out (polling/interrupt) - is exactly what lets the next experiences (DMA, bus arbitration) compose "
            "cleanly instead of becoming one tangled special case."
        )
