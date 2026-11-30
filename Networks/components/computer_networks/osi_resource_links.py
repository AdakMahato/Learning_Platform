"""The reusable "jump to an existing detailed activity" link, plus OSI vs.
TCP/IP comparison, common misconceptions, and optional deep dives.

This module's render_resource_link() is the single most important piece
of this Workshop: every other OSI component calls it, and it uses this
platform's existing generic mission hand-off (setting
st.session_state["requested_mission_id"] then st.rerun()) - the exact
same mechanism components.layout's Continue Learning card and
core.mission_engine's completion screen already use. There is no second
navigation system here.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks import osi_model
from core.course_context import get_active_course


def _get_course():
    """Return the platform's active course (see core.course_context) -
    since a live course object can't be threaded through a mission
    YAML's static config."""
    return get_active_course()


def render_resource_link(activity_id: str, label: str | None = None, key: str | None = None) -> None:
    """Render a "→ Explore <title>" button that genuinely navigates to a
    real activity, using this platform's existing generic mission
    hand-off - the exact mechanism Home's Continue Learning card and a
    mission's own completion screen already use, not a new one.

    If activity_id doesn't actually exist in the course (which
    osi_model.validate_links() checks for across the whole Workshop
    before this is ever reached), this renders a clearly-labeled error
    instead of a silently broken button.
    """
    course = _get_course()
    titles = osi_model.get_activity_titles(course)
    if activity_id not in titles:
        st.error(f"⚠️ No activity found for id '{activity_id}' - this link is broken.")
        return

    button_label = label or f"→ Explore {titles[activity_id]}"
    button_key = key or f"osi_link_{activity_id}"
    if st.button(button_label, key=button_key):
        st.session_state["requested_mission_id"] = activity_id
        st.rerun()


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "osi_vs_tcpip")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown osi_resource_links section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("osirl_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("osirl_instances", {})[instance_id] = True


# --- Section 1: OSI vs. TCP/IP -----------------------------------------


def _render_osi_vs_tcpip(instance_id: str) -> None:
    st.markdown("#### 🗂️ OSI vs. TCP/IP")
    guidance_panel.render_task_intro(
        "Compare the formal 7-layer OSI reference model against the simpler model actually used to describe Internet protocols.",
        why="Real Internet protocols are far more commonly described using a TCP/IP-style model than the full 7-layer OSI model.",
    )
    _mark_interacted(instance_id)

    for mapping in osi_model.TCPIP_MAPPING:
        st.code(f"{' + '.join(mapping['osi_layers'])}  →  TCP/IP: {mapping['tcpip_layer']}", language=None)

    st.warning("**Different textbooks describe TCP/IP with different layer counts** (commonly 4 or 5). This mapping is conceptual - the Internet is not literally implemented as seven perfectly separate OSI layers.")

    guidance_panel.render_next_step("Review the misconceptions this Workshop directly addresses.")


# --- Section 2: Common Misconceptions -----------------------------------


def _render_misconceptions(instance_id: str) -> None:
    st.markdown("#### ❗ Common Misconceptions")
    guidance_panel.render_task_intro(
        "Read through every one of these carefully - each is a real, common misunderstanding.",
        why="Getting these right matters more than memorizing layer numbers.",
    )
    _mark_interacted(instance_id)

    for item in osi_model.COMMON_MISCONCEPTIONS:
        icon = "❌" if item["verdict"] == "False" else "⚠️"
        st.markdown(f"**{icon} \"{item['claim']}\"** — {item['verdict']}")
        st.caption(item["explanation"])

    guidance_panel.render_next_step("Explore optional deep dives, or continue toward the final challenge.")


# --- Section 3: Optional Deep Dives ---------------------------------------


def _render_deep_dives(instance_id: str) -> None:
    st.markdown("#### 🔵 Optional Deep Dives")
    guidance_panel.render_task_intro(
        "These are genuinely optional - explore whichever interests you.",
        why="None of this is required for the final challenge ahead.",
    )
    _mark_interacted(instance_id)

    with st.expander("📜 OSI history and the ISO reference model"):
        st.caption("OSI was developed by ISO in the late 1970s/1980s as a vendor-neutral reference model - it was never fully adopted as an actual protocol suite the way TCP/IP was, but its layered thinking became the standard way to reason about networks.")
    with st.expander("🔢 4-layer vs. 5-layer TCP/IP models"):
        st.caption("Some texts combine Data Link and Physical into one \"Network Access\" layer (4-layer model); others keep them separate (5-layer model). Both are valid conceptual simplifications of the same underlying reality.")
    with st.expander("⚖️ Protocol-layer mapping controversies"):
        st.caption("ARP, ICMP, and firewalls are commonly-cited examples where forcing a single-layer label genuinely oversimplifies what the protocol/device actually does.")
    with st.expander("🌐 QUIC's positioning"):
        st.caption("QUIC runs over UDP but provides TCP-like reliability and TLS-like security itself - illustrating that modern protocols don't always respect traditional layer boundaries cleanly.")
    with st.expander("⚖️ Load balancers and modern stacks"):
        st.caption("A load balancer can operate as a simple Layer-4 (connection-based) balancer or a Layer-7 (application-aware) balancer - the same functional role, implemented at genuinely different layers depending on the product.")

    guidance_panel.render_next_step("With every concept covered, apply the model to real troubleshooting.")


_SECTION_RENDERERS = {
    "osi_vs_tcpip": _render_osi_vs_tcpip,
    "misconceptions": _render_misconceptions,
    "deep_dives": _render_deep_dives,
}