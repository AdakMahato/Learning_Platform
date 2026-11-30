"""Capstone final phase: defend the design, generate the final report,
and a compact independent transfer challenge (a second organization).

    Workshop / Sandbox
          v
    components.computer_networks.capstone_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.capstone_model import PROJECT_BRIEF, build_ipv4_address_plan


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "design_defense")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown capstone_defense section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("cdef_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("cdef_instances", {})[instance_id] = True

_DEFENSE_QUESTIONS = (
    {"objection": "\"Why not remove VLANs and keep everything on one flat network?\"", "sample_answer": "VLANs contain broadcast traffic and enforce departmental isolation (R4) - without them, Guest Wi-Fi and Administration would share the same broadcast domain."},
    {"objection": "\"You have routing between departments - why do you still need STP?\"", "sample_answer": "STP operates at Layer 2, preventing loops in the switched topology itself - routing operates at Layer 3, a genuinely separate concern. Redundant switch links need STP regardless of routing above them."},
    {"objection": "\"Why use NAT instead of just giving every device a public IP?\"", "sample_answer": "The private IPv4 allocation (10.50.0.0/16) can't be routed on the public Internet - NAT is what allows outbound access without needing thousands of public IPv4 addresses."},
    {"objection": "\"Why prioritize VoIP traffic specifically?\"", "sample_answer": "VoIP is sensitive to congestion (R2) - without prioritization, voice traffic competes equally with bulk transfers and degrades noticeably under load."},
)


# --- Section 1: Design Defense (interactive Q&A) --------------------------


def _render_design_defense(instance_id: str) -> None:
    st.markdown("#### 🎤 Defend Your Design")
    key = f"cdef_{instance_id}_defense"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "The university administration is asking pointed questions about your design. Answer in your own words before checking a sample answer.",
            why="Being able to justify a design decision - not just make it - is the actual mark of an engineer, not just someone who followed a checklist.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    for i, q in enumerate(_DEFENSE_QUESTIONS):
        st.markdown(f"**{q['objection']}**")
        st.text_area("Your answer", key=f"{key}_{i}", height=70)
        with st.expander("Sample reasoning"):
            st.info(q["sample_answer"])
        st.divider()

    guidance_panel.render_next_step("Generate the final structured design report.")


# --- Section 2: Final Design Report --------------------------------------


def _render_final_report(instance_id: str) -> None:
    st.markdown("#### 📄 Final Design Report")
    guidance_panel.render_task_intro(
        "Your actual design, assembled into a structured engineering report.",
        why="This is what a real engineer delivers at the end of a project - not raw configuration dumps, but a readable justification of every decision.",
    )
    _mark_interacted(instance_id)

    plan = build_ipv4_address_plan()
    st.markdown(f"### Executive Summary: {PROJECT_BRIEF['organization']}")
    st.caption("A segmented, redundant campus network supporting administration, faculty, engineering, student and guest Wi-Fi, servers, CCTV, and VoIP - designed within budget and validated against every stated requirement.")

    with st.expander("IPv4 Address Plan"):
        st.table({"Department": [p["name"] for p in plan], "Network": [f"{p.get('network','?')}/{p.get('prefix','?')}" for p in plan]})
    with st.expander("IPv6 Address Plan"):
        st.caption(f"Base allocation: {PROJECT_BRIEF['ipv6_allocation']} - a /64 assigned per department LAN.")
    with st.expander("Security Design"):
        st.caption("Departmental firewall segmentation with Guest Wi-Fi explicitly denied access to Administration and internal servers.")
    with st.expander("Resilience"):
        st.caption("Redundant core switch links protected by STP; dual WAN links for Internet redundancy.")

    guidance_panel.render_next_step("Apply everything you've learned to a brand-new organization, with far less guidance.")


# --- Section 3: Transfer Challenge (compact, independent) ----------------

_TRANSFER_BRIEF = {
    "organization": "Riverside Regional Hospital",
    "departments": [{"name": "Clinical Systems", "hosts": 200}, {"name": "Administration", "hosts": 80}, {"name": "Guest Wi-Fi", "hosts": 300}],
    "requirements": ["Clinical systems must never be reachable from Guest Wi-Fi.", "Remote staff need secure access to internal systems.", "The network must tolerate a single core link failure."],
}


def _render_transfer_challenge(instance_id: str) -> None:
    st.markdown(f"#### 🏥 Transfer Challenge: {_TRANSFER_BRIEF['organization']}")
    key = f"cdef_{instance_id}_transfer"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A new organization, with much less guidance this time. Apply the same principles independently.",
            why="This proves transfer of learning - not just repetition of the Northstar University example.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.table({"Department": [d["name"] for d in _TRANSFER_BRIEF["departments"]], "Hosts": [str(d["hosts"]) for d in _TRANSFER_BRIEF["departments"]]})
    st.markdown("**Requirements:**")
    for r in _TRANSFER_BRIEF["requirements"]:
        st.markdown(f"- {r}")

    st.markdown("**Your design approach** (VLANs, addressing, security, redundancy):")
    st.text_area("Describe your design", key=f"{key}_design", height=120)

    if st.button("Submit Design Approach", key=f"{key}_submit"):
        st.success("Design approach recorded. A real engineer would now validate this against the same categories used at Northstar: addressing, redundancy, firewall policy, and requirement traceability.")

    guidance_panel.render_next_step("You've completed the Final Network Engineering Capstone.")


_SECTION_RENDERERS = {
    "design_defense": _render_design_defense,
    "final_report": _render_final_report,
    "transfer_challenge": _render_transfer_challenge,
}