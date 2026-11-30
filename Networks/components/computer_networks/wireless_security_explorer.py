"""Wireless security: WEP/WPA/WPA2/WPA3 evolution and enterprise vs. personal authentication.

    Workshop / Sandbox
          v
    Streamlit rendering (no engine dependency - purely conceptual content)
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "wifi_security_evolution")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown wireless_security_explorer section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("wsec_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("wsec_instances", {})[instance_id] = True


# --- Section 1: Wi-Fi Security Evolution ------------------------------


def _render_wifi_security_evolution(instance_id: str) -> None:
    st.markdown("#### 📶 Wi-Fi Security's Evolution")
    guidance_panel.render_task_intro(
        "Recall the Wi-Fi connectivity material from earlier in this course. Now focus specifically on how Wi-Fi traffic has been protected over time.",
        why="Wi-Fi security has gone through several genuinely different generations - not every one of them is still considered safe.",
    )
    _mark_interacted(instance_id)

    st.table({
        "Standard": ["WEP", "WPA", "WPA2", "WPA3"],
        "Status": ["Broken - should not be used", "Transitional, largely obsolete", "Widely deployed", "Current standard"],
    })
    st.error("**WEP is fundamentally broken and should never be used** - real, well-known cryptographic weaknesses make it straightforward to compromise.")

    guidance_panel.render_next_step("Learn what actually changed with WPA3's most notable security improvement.")


# --- Section 2: WPA3 Improvements ---------------------------------------


def _render_wpa3_improvements(instance_id: str) -> None:
    st.markdown("#### 🔒 What WPA3 Actually Improved")
    guidance_panel.render_task_intro(
        "Read through WPA3's most significant change.",
        why="This connects directly to a concept you already learned earlier in this Workshop.",
    )
    _mark_interacted(instance_id)

    st.info("**WPA3** introduces **SAE (Simultaneous Authentication of Equals)**, replacing WPA2's pre-shared-key handshake with a mechanism resistant to certain offline password-guessing attacks - and one that provides forward secrecy.")
    st.caption("This directly echoes the forward-secrecy concept from the TLS section - a genuinely recurring theme in modern protocol design, not a coincidence.")

    guidance_panel.render_next_step("Learn the two fundamentally different authentication models Wi-Fi networks can use.")


# --- Section 3: Enterprise vs. Personal Authentication ---------------------


def _render_enterprise_vs_personal(instance_id: str) -> None:
    st.markdown("#### 🏢 Enterprise vs. Personal Wi-Fi Authentication")
    guidance_panel.render_task_intro(
        "Compare a home Wi-Fi password against how a university campus network actually authenticates thousands of individual users.",
        why="A single shared password doesn't scale to an organization needing per-user accountability.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Personal (PSK)**")
        st.caption("One shared pre-shared key for the whole network.")
    with col2:
        st.markdown("**Enterprise (802.1X)**")
        st.caption("Individual per-user authentication, commonly against a central directory/RADIUS server.")

    st.warning("A university campus network needs **per-user accountability and revocation** - enterprise authentication (802.1X) provides that; a single shared PSK genuinely cannot.")

    guidance_panel.render_next_step("With wireless security covered, apply everything from this Workshop to systematic troubleshooting.")


_SECTION_RENDERERS = {
    "wifi_security_evolution": _render_wifi_security_evolution,
    "wpa3_improvements": _render_wpa3_improvements,
    "enterprise_vs_personal": _render_enterprise_vs_personal,
}