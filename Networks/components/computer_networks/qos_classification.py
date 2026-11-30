"""Classification, marking, DSCP, and the distinction between marking and scheduling.

    Workshop / Sandbox
          v
    components.computer_networks.qos_model + components.packet_inspector
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, packet_inspector
from components.computer_networks.qos_model import classify_packet, dscp_for_class


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "classification_intro")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown qos_classification section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("qos_class_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("qos_class_instances", {})[instance_id] = True


# --- Section 1: Classification Intro ------------------------------------


def _render_classification_intro(instance_id: str) -> None:
    st.markdown("#### 🔍 Classification")
    guidance_panel.render_task_intro(
        "Think through how the network could possibly know what kind of traffic a packet represents, before it can be treated differently.",
        why="Every scheduling decision this Workshop teaches depends on the network first being able to tell traffic apart.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Possible classification inputs:**")
    st.markdown("- Source/destination IP")
    st.markdown("- Protocol")
    st.markdown("- Source/destination port")
    st.markdown("- Interface or VLAN")
    st.markdown("- Existing DSCP marking")
    st.markdown("- Application identity, in more advanced systems")
    st.caption("Not every device supports every method - this is a range of possibilities, not a universal checklist.")

    guidance_panel.render_next_step("Try classifying some real packets yourself using this method.")


# --- Section 2: Packet Classification Workshop ---------------------------

_PRACTICE_PACKETS = [
    {"label": "Packet 1: UDP, destination port 5060", "protocol": "UDP", "port": 5060, "large_transfer": False},
    {"label": "Packet 2: TCP, destination port 443", "protocol": "TCP", "port": 443, "large_transfer": False},
    {"label": "Packet 3: TCP, large transfer", "protocol": "TCP", "port": 51234, "large_transfer": True},
]


def _render_classification_workshop(instance_id: str) -> None:
    st.markdown("#### ✍️ Packet Classification Workshop")
    key = f"qos_class_{instance_id}_workshop"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Classify each packet into a traffic class before checking your answer.",
            why="Port-based classification is genuinely how this works in many simplified systems - and it has real limitations, which the explanation covers.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    options = ["voice", "video", "interactive", "bulk", "best_effort"]
    for i, p in enumerate(_PRACTICE_PACKETS):
        st.markdown(f"**{p['label']}**")
        choice = st.selectbox("Traffic class", options, key=f"{key}_{i}", index=None, placeholder="Select a class")
        if choice:
            correct = classify_packet(p["protocol"], p["port"], large_transfer=p["large_transfer"])
            st.success(f"Correct - {correct}") if choice == correct else st.error(f"Actually {correct}")

    guidance_panel.render_explanation(
        "**Ports alone do not always prove application identity** - a device could use port 5060 for "
        "something other than voice, or an application could use a non-standard port. This is a "
        "simplified educational classification example, not a claim that port-matching is foolproof."
    )
    guidance_panel.render_next_step("Once traffic is classified, learn how the network actually records that decision on the packet itself.")


# --- Section 3: Marking -----------------------------------------------


def _render_marking(instance_id: str) -> None:
    st.markdown("#### 🏷️ Marking")
    guidance_panel.render_task_intro(
        "Read through what marking actually accomplishes once classification has happened.",
        why="Classification without marking would need to be redone at every single device - marking lets the decision travel with the packet.",
    )
    _mark_interacted(instance_id)

    st.info("Once traffic is classified, the network can **mark** packets so downstream devices can recognize the desired treatment without reclassifying from scratch.")
    st.markdown("**IPv4:** DS field (a repurposed part of the old ToS-related field).")
    st.markdown("**IPv6:** Traffic Class field.")
    st.caption("Both carry the same conceptual DSCP marking mechanism - just in slightly different header locations.")

    guidance_panel.render_next_step("See the actual marking values this Workshop uses.")


# --- Section 4: DSCP ---------------------------------------------------


def _render_dscp(instance_id: str) -> None:
    st.markdown("#### 🎫 DSCP")
    key = f"qos_class_{instance_id}_dscp"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Inspect a marked packet and see its DSCP value.",
            why="DSCP is the actual field carrying the classification decision as the packet travels.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    traffic_class = st.selectbox("Traffic class", ["voice", "video", "interactive", "bulk"], key=f"{key}_class")
    dscp = dscp_for_class(traffic_class)

    p = packet_inspector.Packet(label=f"{traffic_class.title()} packet - DSCP marked")
    p.set_field("IP Header", "dscp", dscp, explanation="The Differentiated Services Code Point - identifies this packet's requested treatment.")
    packet_inspector.render(p, key_prefix=f"qos_class_{instance_id}_dscp_inspector")

    st.warning("These are common, standardized-looking values shown for illustration - **not every environment uses one universal application-to-DSCP mapping.** DSCP is a marking/classification mechanism; the actual treatment (the PHB) depends on network policy and implementation.")

    guidance_panel.render_next_step("With classification and marking both covered, make sure you understand exactly what they don't do on their own.")


# --- Section 5: Marking Is Not Scheduling --------------------------------


def _render_marking_not_scheduling(instance_id: str) -> None:
    st.markdown("#### ⚠️ Marking Is Not Scheduling")
    guidance_panel.render_task_intro(
        "Read this distinction carefully - it's easy to conflate the two.",
        why="A packet can be perfectly classified and marked, and still receive no special treatment at all, if nothing downstream actually acts on that marking.",
    )
    _mark_interacted(instance_id)

    st.code("Classification\n  ↓\nMarking\n  ↓\nQueue\n  ↓\nScheduling", language=None)
    st.markdown("**Marking** answers: *\"What class does this packet belong to?\"*")
    st.markdown("**Scheduling** answers: *\"When should this packet actually be transmitted?\"*")
    st.error("These are genuinely separate steps - marking a packet correctly guarantees nothing about how it's actually scheduled.")

    guidance_panel.render_next_step("Learn the mechanisms that actually act on these markings: scheduling algorithms.")


_SECTION_RENDERERS = {
    "classification_intro": _render_classification_intro,
    "classification_workshop": _render_classification_workshop,
    "marking": _render_marking,
    "dscp": _render_dscp,
    "marking_not_scheduling": _render_marking_not_scheduling,
}