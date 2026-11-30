"""DHCP lease lifecycle: duration, timeline, and T1/T2 renewal.

    Puzzle / Sandbox
          v
    Pure timeline functions (this module) - real minute-based T1/T2
    calculations for a chosen lease duration
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

LEASE_STATES: list[str] = ["Available", "Offered", "Requested", "Active", "Renewal (T1)", "Rebinding (T2)", "Expired"]

# T1/T2 as fractions of the lease time - a common simplified educational
# model (real implementations/RFCs allow this to be configured
# differently) - explicitly labeled as such wherever shown.
T1_FRACTION = 0.5
T2_FRACTION = 0.875


def lease_hours_to_minutes(hours: float) -> float:
    return hours * 60


def t1_t2_minutes(lease_minutes: float) -> tuple[float, float]:
    """Return (T1, T2) in minutes from the start of the lease, using this
    simulator's configured T1=50%/T2=87.5% educational model.
    """
    return lease_minutes * T1_FRACTION, lease_minutes * T2_FRACTION


def lease_phase_at(elapsed_minutes: float, lease_minutes: float) -> str:
    t1, t2 = t1_t2_minutes(lease_minutes)
    if elapsed_minutes >= lease_minutes:
        return "Expired"
    if elapsed_minutes >= t2:
        return "Rebinding (T2)"
    if elapsed_minutes >= t1:
        return "Renewal (T1)"
    return "Active"


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("dhcp_lease_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"lease_hours": 8, "elapsed_minutes": 0}
    return all_instances[instance_id]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "lease_intro")
    renderer = {"lease_intro": _render_lease_intro, "timeline": _render_timeline, "renewal": _render_renewal}.get(section)
    if renderer is None:
        st.error(f"Unknown dhcp_lease section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("dhcp_lease_instances", {})


def _mark_interacted(instance_id: str) -> None:
    _get_state(instance_id)


# --- Section 1: Lease Intro ---------------------------------------------


def _render_lease_intro(instance_id: str) -> None:
    st.markdown("#### ⏱️ DHCP Lease")
    guidance_panel.render_task_intro(
        "Look at the states an address moves through over its lifecycle.",
        why="A DHCP-assigned address usually isn't permanent - it's assigned for a period of time, and knowing that lifecycle matters for troubleshooting later.",
    )
    _mark_interacted(instance_id)

    st.info("A DHCP address is commonly assigned for a period of time rather than permanently.")
    st.code(" → ".join(LEASE_STATES), language=None)

    guidance_panel.render_explanation(
        "**Available** (unused, in the pool) → **Offered** (tentatively reserved during DORA) → "
        "**Requested** (client has confirmed its choice) → **Active** (the lease is valid and in "
        "use) → **Renewal/Rebinding** (the client periodically tries to keep the lease) → "
        "**Expired/Released** (the address returns to the available pool)."
    )
    guidance_panel.render_next_step("Change the lease duration and watch the timeline play out.")


# --- Section 2: Timeline --------------------------------------------------


def _render_timeline(instance_id: str) -> None:
    st.markdown("#### 📅 Lease Timeline")
    key = f"dhcp_lease_{instance_id}_timeline"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Choose a lease duration, then advance time and watch the address's state change.",
            why="A short lease and a long lease behave identically in structure - only the timing differs - worth seeing directly.",
            look_for="Exactly when the state changes as elapsed time increases.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)
    state = _get_state(instance_id)

    lease_hours = st.select_slider("Lease duration", options=[10 / 60, 1, 8, 24], value=8,
                                    format_func=lambda h: "10 minutes" if h < 1 else f"{int(h)} hour(s)",
                                    key=f"{key}_duration")
    state["lease_hours"] = lease_hours
    lease_minutes = lease_hours_to_minutes(lease_hours)

    elapsed_pct = st.slider("Time elapsed (% of lease)", 0, 100, 0, key=f"{key}_elapsed")
    elapsed_minutes = lease_minutes * (elapsed_pct / 100)

    phase = lease_phase_at(elapsed_minutes, lease_minutes)
    t1, t2 = t1_t2_minutes(lease_minutes)

    st.markdown(f"**Lease length:** {lease_minutes:.0f} minutes  •  **T1:** {t1:.0f} min  •  **T2:** {t2:.0f} min")
    st.markdown(f"**Elapsed:** {elapsed_minutes:.0f} minutes")
    st.metric("Current phase", phase)

    guidance_panel.render_explanation(
        f"With this simulator's configured model, T1 occurs at {T1_FRACTION*100:.0f}% of the lease "
        f"and T2 at {T2_FRACTION*100:.0f}% - move the elapsed-time slider past each threshold to see "
        "the phase change exactly there. Real implementations can use different specific fractions; "
        "the general shape (renewal attempt, then a broader rebinding attempt, then expiration) is "
        "what matters most here."
    )
    guidance_panel.render_next_step("Look specifically at what happens at each of those two thresholds.")


# --- Section 3: Renewal --------------------------------------------------


def _render_renewal(instance_id: str) -> None:
    st.markdown("#### 🔄 Renewal: T1 and T2")
    guidance_panel.render_task_intro(
        "Read through what happens at each threshold, in order.",
        why="Renewal isn't a single event - it's a sequence of progressively broader attempts to keep the lease valid.",
    )
    _mark_interacted(instance_id)

    with st.container(border=True):
        st.markdown("**At T1**")
        st.caption("The client attempts renewal directly with the original server that issued the lease.")
    with st.container(border=True):
        st.markdown("**If unsuccessful, at T2**")
        st.caption("The client enters a broader rebinding phase, attempting to renew with any DHCP server, not just the original one.")
    with st.container(border=True):
        st.markdown("**If the lease expires with no renewal**")
        st.caption("The address should no longer be used - the client must restart the full DORA process to obtain a new lease.")

    guidance_panel.render_explanation(
        "This T1-then-T2-then-expiration structure gives a lease multiple chances to be renewed "
        "before the client actually loses its address - first trying the specific server it already "
        "has a relationship with, then broadening the search if that fails. The exact timing "
        "assumptions shown here (T1/T2 as fractions of the lease) are this simulator's own "
        "configured educational model, not a universal implementation detail."
    )
    guidance_panel.render_next_step("Now consider a network where the DHCP server isn't even on the same subnet as the client.")