"""Medium access: ALOHA, CSMA, CSMA/CD, backoff, collision domains, and HDLC/PPP context.

    Lab / Sandbox
          v
    components.computer_networks.datalink_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.datalink_model import (
    backoff_time_us, binary_exponential_backoff_range, pure_aloha_throughput, slotted_aloha_throughput,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "aloha_intro")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown medium_access section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("medium_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("medium_instances", {})[instance_id] = True


# --- Section 1: ALOHA Intro -------------------------------------------


def _render_aloha_intro(instance_id: str) -> None:
    st.markdown("#### 📡 ALOHA")
    guidance_panel.render_task_intro(
        "Think through what happens when several devices share one medium with no central traffic controller.",
        why="This is a genuinely different problem from everything else in this Lab - who gets to transmit, not whether the data arrived correctly.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Basic idea:** transmit whenever you have data. If a collision occurs, retry after a random delay.")
    st.code("Station A: ──[frame]──\nStation B:      ──[frame]──\n                 ^^^^ collision", language=None)

    guidance_panel.render_next_step("See a straightforward improvement: restricting exactly when stations are allowed to transmit.")


# --- Section 2: Slotted ALOHA ------------------------------------------


def _render_slotted_aloha(instance_id: str) -> None:
    st.markdown("#### ⏱️ Slotted ALOHA")
    guidance_panel.render_task_intro(
        "Compare transmitting at any time against transmitting only at fixed slot boundaries.",
        why="This single restriction meaningfully reduces the window during which collisions can happen.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Pure ALOHA**")
        st.caption("Transmit any time.")
    with col2:
        st.markdown("**Slotted ALOHA**")
        st.caption("Transmit only at slot boundaries.")
    st.info("Restricting transmission timing to slot boundaries reduces the **vulnerable period** - the window during which a collision can occur - which is exactly why Slotted ALOHA achieves higher throughput, as the next section shows numerically.")

    guidance_panel.render_next_step("Put real numbers on exactly how much better Slotted ALOHA performs.")


# --- Section 3: ALOHA Efficiency Calculations ------------------------------


def _render_aloha_efficiency(instance_id: str) -> None:
    st.markdown("#### 🧮 ALOHA Efficiency")
    key = f"medium_{instance_id}_efficiency"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different offered-load values (G) and watch throughput (S) calculated live for both models.",
            why="These simplified classical formulas explain exactly why more offered load doesn't always mean more actual throughput.",
            look_for="The point where increasing G further actually starts to *decrease* throughput.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**G** = offered load (attempted transmissions per frame time). **S** = actual throughput (successful transmissions per frame time).")
    g = st.slider("Offered load (G)", 0.0, 2.0, 0.5, step=0.1, key=f"{key}_g")
    pure_s = pure_aloha_throughput(g)
    slotted_s = slotted_aloha_throughput(g)
    st.code(f"Pure ALOHA:    S = G·e^(-2G) = {g}·e^(-{2*g:.1f}) = {pure_s:.4f}\nSlotted ALOHA: S = G·e^(-G)  = {g}·e^(-{g:.1f})  = {slotted_s:.4f}", language=None)

    st.markdown("**Maximum throughput (the peak of each curve):**")
    st.code(
        f"Pure ALOHA max at G=0.5: S = 0.5·e^-1 ≈ {pure_aloha_throughput(0.5):.3f} ≈ 18.4%\n"
        f"Slotted ALOHA max at G=1: S = 1·e^-1 ≈ {slotted_aloha_throughput(1.0):.3f} ≈ 36.8%",
        language=None,
    )
    st.caption("These are simplified classical throughput models with their own assumptions (Poisson arrivals, fixed frame size) - not a guarantee for every real-world traffic pattern.")

    guidance_panel.render_next_step("Learn a fundamentally different strategy: listening before transmitting at all.")


# --- Section 4: CSMA --------------------------------------------------


def _render_csma(instance_id: str) -> None:
    st.markdown("#### 👂 CSMA — Carrier Sense Multiple Access")
    guidance_panel.render_task_intro(
        "Read through the core idea: \"listen before talk.\"",
        why="Neither Pure nor Slotted ALOHA ever checks whether the medium is already busy - CSMA changes that.",
    )
    _mark_interacted(instance_id)

    st.code("Before transmitting:\n  Listen to the medium\n  If idle → transmit\n  If busy → wait (according to the protocol variant)", language=None)
    st.markdown("**Common variants:** 1-persistent (transmit as soon as idle), non-persistent (wait a random time before re-checking), p-persistent (transmit with probability p when idle).")

    guidance_panel.render_next_step("See why listening first doesn't actually eliminate collisions entirely.")


# --- Section 5: Propagation Delay / Vulnerable Period ---------------------


def _render_propagation_delay(instance_id: str) -> None:
    st.markdown("#### ⏳ Propagation Delay and the Vulnerable Period")
    guidance_panel.render_task_intro(
        "Trace through a scenario where two stations both correctly 'listen first' - and still collide.",
        why="This reveals a real physical limitation CSMA alone can't solve.",
    )
    _mark_interacted(instance_id)

    st.code("Station A transmits.\nStation B is physically far away.\nThe signal hasn't reached B yet.\nB senses the medium as idle (it genuinely is, from B's perspective, so far).\nB transmits.\nCOLLISION.", language=None)
    st.warning("**Propagation delay** - the time a signal takes to physically travel through the medium - is exactly why collisions can still happen even when every station correctly listens before transmitting.")

    guidance_panel.render_next_step("Meet the mechanism that actually detects a collision once it happens.")


# --- Section 6: CSMA/CD -----------------------------------------------


def _render_csma_cd(instance_id: str) -> None:
    st.markdown("#### 💥 CSMA/CD — Collision Detection")
    guidance_panel.render_task_intro(
        "Read through the full CSMA/CD sequence.",
        why="This was historically central to shared half-duplex Ethernet - worth understanding precisely, including its modern relevance (or lack of it).",
    )
    _mark_interacted(instance_id)

    st.code("Listen\n  ↓\nTransmit\n  ↓\nDetect collision (if one occurs)\n  ↓\nStop transmitting\n  ↓\nSend jam signal (in the modeled scenario)\n  ↓\nBack off\n  ↓\nRetry", language=None)
    st.error("**Modern switched full-duplex Ethernet normally does not use CSMA/CD for ordinary operation** - collisions are largely absent in that environment. CSMA/CD remains historically important specifically for shared half-duplex Ethernet.")

    guidance_panel.render_next_step("Learn exactly how a station chooses its retry delay after a collision.")


# --- Section 7: Binary Exponential Backoff --------------------------------


def _render_backoff(instance_id: str) -> None:
    st.markdown("#### ⏲️ Binary Exponential Backoff")
    key = f"medium_{instance_id}_backoff"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different collision counts and watch the backoff range and an actual chosen delay calculated live.",
            why="The retry range genuinely grows with repeated collisions - a real mechanism, not an arbitrary wait.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    collision_num = st.slider("Collision number", 1, 5, 1, key=f"{key}_coll")
    range_result = binary_exponential_backoff_range(collision_num)
    st.code(f"After collision #{collision_num}: choose k from 0 to {range_result['max_k']} (2^{min(collision_num, 10)} - 1)", language=None)

    k = st.slider("Chosen k for this example", 0, max(range_result["max_k"], 1), min(3, range_result["max_k"]), key=f"{key}_k")
    slot_time = 51.2
    backoff = backoff_time_us(slot_time, k)
    st.code(f"Backoff = k × slot time = {k} × {slot_time} μs = {backoff:.1f} μs", language=None)
    st.caption("This specific range is a simplified educational Ethernet model - not a universal implementation detail beyond this Lab's model.")

    guidance_panel.render_next_step("Connect all of this back to the switches and Ethernet you already know well.")


# --- Section 8: Collision Domain, Hub vs. Switch --------------------------


def _render_collision_domain(instance_id: str) -> None:
    st.markdown("#### 🔀 Collision Domains: Hub vs. Switch")
    guidance_panel.render_task_intro(
        "Compare a shared hub against a switch, connecting directly to the switching material from earlier in this course.",
        why="This explains precisely why modern switched networks don't experience the collision behavior CSMA/CD was designed around.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Hub**")
        st.markdown("- Shared medium")
        st.markdown("- Collisions possible")
        st.markdown("- Broadcast-like forwarding")
    with col2:
        st.markdown("**Switch**")
        st.markdown("- Learns MAC addresses")
        st.markdown("- Forwards selectively")
        st.markdown("- Each port can form a separate collision domain in typical full-duplex operation")

    st.info("**Collision domain:** the set of devices where a transmission could collide with another. A shared hub-like medium is one collision domain; a switch, in typical full-duplex operation, gives each port its own.")

    guidance_panel.render_next_step("Round out this section with a brief look at two link-layer protocols outside the Ethernet/shared-medium world.")


# --- Section 9: HDLC and PPP (brief) --------------------------------------


def _render_hdlc_ppp(instance_id: str) -> None:
    st.markdown("#### 🔗 HDLC and PPP")
    guidance_panel.render_task_intro(
        "Read through two link-layer protocols used outside the shared-Ethernet-medium context.",
        why="Framing, error detection, and link control aren't unique to Ethernet - these protocols solve related problems differently.",
    )
    _mark_interacted(instance_id)

    st.markdown("**HDLC (High-Level Data Link Control):** covers framing, synchronization, error detection, and acknowledgements/control - commonly in a point-to-point/data-link role.")
    st.markdown("**PPP (Point-to-Point Protocol):** covers framing, link establishment (LCP), an authentication concept, and network-layer configuration (NCP).")
    st.caption("PPP is point-to-point-oriented; Ethernet is LAN-oriented - genuinely different environments with different framing/negotiation goals, not a modern replacement relationship.")

    guidance_panel.render_next_step("With every mechanism covered, apply everything to a real troubleshooting and hand-work challenge.")


_SECTION_RENDERERS = {
    "aloha_intro": _render_aloha_intro,
    "slotted_aloha": _render_slotted_aloha,
    "aloha_efficiency": _render_aloha_efficiency,
    "csma": _render_csma,
    "propagation_delay": _render_propagation_delay,
    "csma_cd": _render_csma_cd,
    "backoff": _render_backoff,
    "collision_domain": _render_collision_domain,
    "hdlc_ppp": _render_hdlc_ppp,
}