"""Campus building-to-building engineering decision challenge.

The one deliberately less-guided part of the "Connect the Campus" story:
presents the fixed 600 m, 500+ user scenario established earlier in the
story, asks for three specific decisions, and provides detailed,
evidence-based feedback per decision - never a bare "Correct/Incorrect."

    Story
          v
    Campus decision model (this module) - owns the fixed scenario,
    the evaluation matrix, and submission state only
          v
    plain Streamlit widgets - no new visualization system

This is a single, fixed scenario (unlike components.computer_networks.website_diagnostic_challenge's
randomized fault bank) because the story itself established one specific
set of requirements - there's nothing to randomize here. Reusable beyond
this one story only in the sense that a future story could reuse the same
"present options, evaluate each choice against fixed requirements, explain
the trade-offs" pattern with its own scenario, not by reusing this exact
data.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

REQUIREMENTS: list[str] = [
    "500+ simultaneous users",
    "Wi-Fi coverage throughout the building",
    "Computer labs, IP cameras, VoIP phones, local servers",
    "High-capacity backbone to the main campus network",
    "Room for future expansion",
    "600 meters between the main building and the new building",
]

PRIMARY_OPTIONS: dict[str, dict[str, Any]] = {
    "Fiber optic": {
        "verdict": "strong",
        "feedback": (
            "**Strong fit.** At 600 m, fiber is well within single-mode fiber's normal operating "
            "range (kilometers, not meters) with no distance-driven signal-quality concerns. It "
            "offers by far the highest capacity of any option here, easily supporting hundreds of "
            "simultaneous users plus cameras, VoIP, and servers today, with substantial headroom for "
            "future expansion. It's also immune to electromagnetic interference, which matters for a "
            "backbone link running near power infrastructure. The trade-off is installation cost and "
            "effort - trenching or conduit work between buildings isn't free or instant, but for a "
            "permanent backbone link at this distance and capacity requirement, it's the technology "
            "built for exactly this job."
        ),
    },
    "Copper (twisted-pair Ethernet)": {
        "verdict": "weak",
        "feedback": (
            "**Weak fit - distance is the deciding factor.** Standard Ethernet-over-copper is "
            "specified for runs up to about 100 m; even the Copper Explorer's experiment, which "
            "models up to 150 m, already showed degraded signal quality well before that point. At "
            "600 m - six times the standard's maximum - a direct copper run isn't a realistic option "
            "without repeaters at multiple points along the way, which adds cost and complexity "
            "copper wasn't designed to need for a link this long. Copper remains the right choice "
            "*inside* each building for wall jacks and desk connections, just not for this "
            "building-to-building span."
        ),
    },
    "Point-to-point microwave": {
        "verdict": "moderate",
        "feedback": (
            "**A workable but weather- and sight-line-dependent choice.** 600 m with clear line of "
            "sight between two rooftops is well within typical point-to-point microwave range, and it "
            "avoids trenching entirely - a real advantage if digging between buildings is expensive "
            "or disruptive. Capacity can be quite high, though generally still short of what modern "
            "fiber delivers. The catch is that it needs a genuinely clear, precisely aligned path - a "
            "tree, a new structure, or certain weather conditions can degrade or break the link in a "
            "way a buried fiber cable simply isn't exposed to. Often chosen when trenching truly isn't "
            "feasible, less often as the first choice when it is."
        ),
    },
    "Wi-Fi (building-to-building)": {
        "verdict": "weak",
        "feedback": (
            "**Weak fit for this purpose.** Standard Wi-Fi is designed for local coverage within a "
            "building or campus, not as a dedicated high-capacity backbone between two buildings - "
            "at 600 m, ordinary Wi-Fi range and capacity fall well short of what 500+ simultaneous "
            "users plus cameras, VoIP, and servers would demand from a single backbone link. Wi-Fi "
            "absolutely belongs in this design - just as the *internal* wireless access technology "
            "inside the new building, which is a separate decision from what carries traffic *between* "
            "the two buildings."
        ),
    },
    "Cellular": {
        "verdict": "weak",
        "feedback": (
            "**Weak fit for a fixed backbone link.** Cellular capacity is shared across every device "
            "using that provider's network in the area, and typical service isn't provisioned for "
            "sustained, high-capacity fixed infrastructure the way a dedicated link is. It's built for "
            "wide-area device mobility, not as the primary connection for a building carrying hundreds "
            "of users' traffic. It could reasonably serve as an emergency fallback, but not as the "
            "primary path here."
        ),
    },
    "Satellite": {
        "verdict": "weak",
        "feedback": (
            "**Weak fit here.** Satellite exists to reach locations with no other infrastructure "
            "available at all - two buildings 600 m apart on the same campus is about as far from "
            "that situation as it gets. Satellite capacity is typically far below what fiber or even "
            "microwave can deliver, latency (especially GEO) is higher, and cost per unit of capacity "
            "is high. There's no distance or terrain obstacle here that would justify it."
        ),
    },
}

BACKUP_OPTIONS: dict[str, dict[str, Any]] = {
    "No backup (single path only)": {
        "verdict": "weak",
        "feedback": (
            "**Risky for a link this important.** With 500+ users, cameras, phones, and servers "
            "depending on this connection, a single point of failure means the entire new building "
            "loses connectivity to the rest of the campus if the primary link is ever cut or fails - "
            "even briefly. A backup, even a lower-capacity one, is generally worth having for a link "
            "this critical."
        ),
    },
    "Point-to-point microwave": {
        "verdict": "strong",
        "feedback": (
            "**Strong backup choice.** It's physically independent of the primary fiber path (a "
            "backhoe cutting the fiber trench wouldn't affect a rooftop microwave link), reasonably "
            "fast to bring up, and can carry meaningful capacity while the primary link is restored - "
            "a common, sensible real-world pairing with a fiber primary."
        ),
    },
    "Cellular": {
        "verdict": "moderate",
        "feedback": (
            "**Reasonable as a lower-capacity fallback.** It won't carry full building traffic, but "
            "for keeping critical services minimally reachable during a primary-link outage, existing "
            "cellular infrastructure requiring no new fixed installation is a pragmatic, low-effort "
            "backup."
        ),
    },
    "Satellite": {
        "verdict": "moderate",
        "feedback": (
            "**Works, but likely overkill as a backup here.** Satellite's independence from any local "
            "path is a genuine advantage for a backup, but given this is a same-campus link (not a "
            "remote site), microwave or cellular backup would typically be more cost-effective while "
            "still providing real path diversity."
        ),
    },
    "Fiber optic (separate path)": {
        "verdict": "moderate",
        "feedback": (
            "**Excellent capacity, but check the diversity.** A second fiber run only helps as a "
            "backup if it takes a genuinely different physical path than the primary - two fiber "
            "cables in the same trench both fail to the same backhoe. If true path diversity is "
            "achievable, this is a strong option; if not, it doesn't actually solve the single-point-"
            "of-failure problem."
        ),
    },
}

INTERNAL_WIRELESS_OPTIONS: dict[str, dict[str, Any]] = {
    "Wi-Fi 6 / 6E": {
        "verdict": "strong",
        "feedback": (
            "**Strong fit.** Wi-Fi 6's efficiency improvements (like OFDMA, letting an access point "
            "serve multiple devices' smaller data needs at once) are specifically valuable in exactly "
            "this situation: many simultaneous devices - 500+ users, plus cameras and phones - in one "
            "building. Wi-Fi 6E's additional 6 GHz spectrum gives extra breathing room as device "
            "density grows."
        ),
    },
    "Wi-Fi 7": {
        "verdict": "strong",
        "feedback": (
            "**Strong fit, if budget and device support allow.** Wi-Fi 7 builds on Wi-Fi 6's "
            "efficiency gains further, and Multi-Link Operation is a genuine capacity advantage in a "
            "dense deployment. The main practical question isn't technical suitability but cost and "
            "whether the building's actual client devices support it yet - Wi-Fi 6/6E remains a "
            "perfectly strong, more cost-conservative choice for the same requirements today."
        ),
    },
    "Older Wi-Fi (802.11n/ac)": {
        "verdict": "weak",
        "feedback": (
            "**Weak fit for this scale.** Older generations lack the efficiency improvements that "
            "matter most for many simultaneous devices in one building - they'll technically work, "
            "but degrade noticeably faster as user count grows, which is exactly the situation this "
            "500+ user building creates from day one."
        ),
    },
    "Wired connections only (no Wi-Fi)": {
        "verdict": "weak",
        "feedback": (
            "**Doesn't meet the stated requirement.** The building's requirements explicitly include "
            "Wi-Fi coverage throughout - laptops, phones, and mobile devices need wireless access "
            "regardless of how well-provisioned the wired network is. Wired connections remain "
            "essential for fixed devices (desktops, servers, cameras with PoE), but they don't replace "
            "the Wi-Fi requirement."
        ),
    },
}

_VERDICT_ICON = {"strong": "✅", "moderate": "🟡", "weak": "⚠️"}


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("campus_decision_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"submitted": False}
    return all_instances[instance_id]


def is_complete(instance_id: str) -> bool:
    """Whether the student has submitted a decision. Used by the Mission
    Engine to gate stage progression.
    """
    state = st.session_state.get("campus_decision_instances", {}).get(instance_id)
    return bool(state and state["submitted"])


def render(config: dict[str, Any] | None = None) -> None:
    """Render the campus engineering decision challenge.

    config:
        instance_id: namespaces state (default "default").
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _get_state(instance_id)

    st.markdown("#### 🏗️ Connect the Two Buildings")
    st.info(
        "You've investigated copper, fiber, wireless, and the media decision trade-offs. "
        "It's time to make the actual call."
    )
    st.markdown("###### Requirements")
    for requirement in REQUIREMENTS:
        st.markdown(f"- {requirement}")

    if state["submitted"]:
        _render_feedback(state)
        if st.button("🔄 Reconsider", key=f"campus_{instance_id}_reconsider"):
            state["submitted"] = False
            st.rerun()
        return

    st.markdown("###### Your decision")
    primary = st.selectbox(
        "1. Primary building-to-building medium", list(PRIMARY_OPTIONS.keys()),
        key=f"campus_{instance_id}_primary", index=None, placeholder="Choose one...",
    )
    backup = st.selectbox(
        "2. Backup technology (optional, but consider whether you want one)",
        list(BACKUP_OPTIONS.keys()), key=f"campus_{instance_id}_backup",
        index=None, placeholder="Choose one...",
    )
    internal_wireless = st.selectbox(
        "3. Internal wireless access technology for the new building", list(INTERNAL_WIRELESS_OPTIONS.keys()),
        key=f"campus_{instance_id}_wireless", index=None, placeholder="Choose one...",
    )
    justification = st.text_area(
        "Briefly justify your choices using evidence from what you've investigated:",
        key=f"campus_{instance_id}_justification", height=100,
    )

    ready = primary is not None and backup is not None and internal_wireless is not None
    if st.button("Submit Decision", key=f"campus_{instance_id}_submit", disabled=not ready):
        state.update({
            "submitted": True, "primary": primary, "backup": backup,
            "internal_wireless": internal_wireless, "justification": justification,
        })
        st.rerun()
    if not ready:
        st.caption("Choose all three before submitting.")


def _render_feedback(state: dict[str, Any]) -> None:
    st.markdown("###### 📋 Engineering Review")

    for label, options, choice in (
        ("Primary medium", PRIMARY_OPTIONS, state["primary"]),
        ("Backup technology", BACKUP_OPTIONS, state["backup"]),
        ("Internal wireless", INTERNAL_WIRELESS_OPTIONS, state["internal_wireless"]),
    ):
        entry = options[choice]
        icon = _VERDICT_ICON[entry["verdict"]]
        with st.container(border=True):
            st.markdown(f"**{label}: {choice}** {icon}")
            st.markdown(entry["feedback"])

    if state.get("justification", "").strip():
        st.markdown("###### Your justification")
        st.caption(state["justification"])

    st.divider()
    st.markdown(
        "**A note on \"correct\" answers:** real network design depends on constraints this scenario "
        "doesn't fully specify - exact budget, whether trenching rights already exist, how soon the "
        "link is needed. The feedback above reflects what best fits the *stated* requirements, not a "
        "single universally correct design. A different real-world constraint (e.g. a strict, urgent "
        "deadline with no time to trench) could reasonably justify a different primary choice, like "
        "microwave, even though fiber best fits the requirements as written here."
    )