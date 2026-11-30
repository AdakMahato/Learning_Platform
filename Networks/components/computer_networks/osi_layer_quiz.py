"""The layer-identification quiz - deliberately including genuinely
cross-layer questions that reward nuance over simplistic memorization.

    Workshop / Sandbox
          v
    Streamlit rendering (no external engine dependency - purely
    conceptual quiz content)
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

# Each question either has ONE clean correct layer, or is explicitly
# marked as genuinely cross-layer (in which case every "reasonable"
# option is accepted, and the explanation is what actually matters).
_QUESTIONS: tuple[dict[str, Any], ...] = (
    {"symptom": "Incorrect subnet mask.", "options": ["Physical", "Data Link", "Network", "Transport"], "correct": "Network", "cross_layer": False,
     "explanation": "Subnet masks are part of IPv4 addressing - a Network-layer (Layer 3) concept."},
    {"symptom": "VLAN configuration is wrong.", "options": ["Physical", "Data Link", "Network", "Transport"], "correct": "Data Link", "cross_layer": False,
     "explanation": "VLANs and 802.1Q tagging operate at the Data Link layer (Layer 2)."},
    {"symptom": "Cable disconnected.", "options": ["Physical", "Data Link", "Network", "Transport"], "correct": "Physical", "cross_layer": False,
     "explanation": "A physically disconnected cable is a Layer 1 (Physical) problem - no signal can travel at all."},
    {"symptom": "TCP retransmissions are elevated.", "options": ["Network", "Transport", "Application", "Physical"], "correct": "Transport", "cross_layer": False,
     "explanation": "Retransmissions are a TCP (Transport-layer, Layer 4) mechanism responding to detected loss."},
    {"symptom": "DNS lookup fails.", "options": ["Network", "Transport", "Application", "Data Link"], "correct": "Application", "cross_layer": False,
     "explanation": "DNS is an application-layer (Layer 7) protocol, even though it commonly runs over UDP."},
    {"symptom": "Certificate hostname mismatch.", "options": ["Network", "Presentation", "Application", "It genuinely spans a boundary"], "correct": "It genuinely spans a boundary", "cross_layer": True,
     "explanation": "This sits at the Security/TLS/application boundary - TLS is conceptually presentation-adjacent (encryption), but real implementations and this specific check happen in practice at the application/security layer, not a strict standalone Layer 6."},
    {"symptom": "Firewall blocks TCP port 443.", "options": ["Network", "Transport", "Application", "Depends on the firewall's actual functionality"], "correct": "Depends on the firewall's actual functionality", "cross_layer": True,
     "explanation": "A simple packet-filtering firewall makes this decision using Layer 3/4 information (IP + port) - but an application-aware firewall could also be inspecting Layer 7 content. The exact layer genuinely depends on what the specific firewall does."},
    {"symptom": "ARP fails to resolve a MAC address.", "options": ["Data Link", "Network", "It genuinely spans a boundary", "Physical"], "correct": "It genuinely spans a boundary", "cross_layer": True,
     "explanation": "ARP resolves a Layer-3 (IP) address into a Layer-2 (MAC) address - it doesn't fit cleanly into a single layer of the seven-layer model."},
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "quiz")
    if section == "quiz":
        _render_quiz(instance_id)
    else:
        st.error(f"Unknown osi_layer_quiz section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("osilq_instances", {}).get(instance_id, {})
    return len(state.get("answered", set())) >= len(_QUESTIONS)


def _render_quiz(instance_id: str) -> None:
    st.markdown("#### 🧩 Layer Identification Quiz")
    all_instances = st.session_state.setdefault("osilq_instances", {})
    state = all_instances.setdefault(instance_id, {"answered": set()})

    if not state["answered"]:
        guidance_panel.render_task_intro(
            "For each symptom, identify the most relevant layer - or recognize when the honest answer is that it genuinely spans more than one.",
            why="Several of these are deliberately tricky - forcing a clean single-layer answer onto a genuinely cross-layer concept would be teaching something false.",
            look_for="Questions where 'it depends' or 'it spans a boundary' is actually the most correct answer, not a cop-out.",
        )

    for i, q in enumerate(_QUESTIONS):
        st.markdown(f"**{i + 1}. \"{q['symptom']}\"**")
        answer = st.radio("Most relevant layer / classification", q["options"], key=f"osilq_{instance_id}_{i}", index=None)
        if answer:
            state["answered"].add(i)
            if answer == q["correct"]:
                st.success(f"Correct. {q['explanation']}")
            else:
                verdict = "Not quite the cleanest answer here" if q["cross_layer"] else "Not quite"
                st.error(f"{verdict}. {q['explanation']}")
        st.divider()

    if len(state["answered"]) >= len(_QUESTIONS):
        st.success(f"All {len(_QUESTIONS)} questions answered.")

    guidance_panel.render_next_step("Apply this same reasoning to a full, evidence-based troubleshooting scenario.")