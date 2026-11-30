"""STP fundamentals: introducing the protocol, the spanning-tree concept, root bridge selection, and BPDUs.

    Story / Sandbox
          v
    components.computer_networks.stp_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, packet_inspector
from components.computer_networks.stp_model import compare_bridge_ids, select_root_bridge


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "meet_stp")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown stp_fundamentals section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("stp_fund_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("stp_fund_instances", {})[instance_id] = True


# --- Section 1: Meet STP -----------------------------------------------


def _render_meet_stp(instance_id: str) -> None:
    st.markdown("#### 🌳 Spanning Tree Protocol")
    guidance_panel.render_task_intro(
        "Read through what STP actually does, now that you've felt the problem it solves firsthand.",
        why="This definition will actually mean something now - you've watched exactly the failure it prevents.",
    )
    _mark_interacted(instance_id)

    st.info("**STP allows switches to maintain redundant Layer-2 connectivity while logically preventing loops, by placing some redundant paths into a non-forwarding state.**")
    st.warning("**Important:** the backup link is NOT physically removed. It remains available - the network simply avoids using it for normal forwarding while another path is active.")

    guidance_panel.render_next_step("See this idea as the single clearest visual in this entire story.")


# --- Section 2: The Aha Moment ------------------------------------------


def _render_aha_moment(instance_id: str) -> None:
    st.markdown("#### 💡 Before and After")
    guidance_panel.render_task_intro(
        "Compare the two states directly.",
        why="This single comparison is the core insight the rest of this story builds on.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Before STP**")
        st.code("Two physical paths\n+\nBoth forwarding\n=\nLOOP", language=None)
    with col2:
        st.markdown("**With STP**")
        st.code("Two physical paths\n+\nOne forwarding\n+\nOne alternate\n=\nLoop-free redundancy", language=None)

    guidance_panel.render_next_step("Learn where the name 'spanning tree' actually comes from.")


# --- Section 3: What Is a Spanning Tree -------------------------------


def _render_what_is_spanning_tree(instance_id: str) -> None:
    st.markdown("#### 🌲 What Is a Spanning Tree?")
    key = f"stp_fund_{instance_id}_tree"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Toggle between the full physical topology and the logical spanning tree STP selects from it.",
            why="The name literally describes what STP computes - worth seeing both views side by side.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    view = st.radio("View", ["Full physical topology", "Logical spanning tree"], key=f"{key}_view", horizontal=True)
    if view == "Full physical topology":
        st.code("      A\n     / \\\n    B   C\n     \\ /\n      D\n\n(every physical link shown, including the one forming a loop)", language=None)
    else:
        st.code("      A\n     / \\\n    B   C\n      \n      D (reached via B or C, not both)\n\n(one redundant link removed from the LOGICAL topology)", language=None)

    st.markdown("A **tree**: connects every necessary node, and contains no cycles.")
    guidance_panel.render_explanation(
        "The physical network can contain multiple paths - the **spanning tree** is the loop-free "
        "logical subset of links STP selects to actually connect every device, without cycles. The "
        "physical redundancy never disappears; only the logical, in-use topology changes."
    )
    guidance_panel.render_next_step("STP needs a reference point to build this tree from - meet the root bridge.")


# --- Section 4: Root Bridge --------------------------------------------


def _render_root_bridge(instance_id: str) -> None:
    st.markdown("#### 👑 Root Bridge")
    guidance_panel.render_task_intro(
        "Read through why STP needs one specific switch to serve as its reference point.",
        why="Every other STP decision in this story - root ports, designated ports, path cost - is measured relative to this one switch.",
    )
    _mark_interacted(instance_id)

    st.markdown("STP needs a reference point. One switch becomes the **root** of the spanning-tree calculation - selected through a real comparison, not arbitrarily.")
    guidance_panel.render_next_step("See exactly how that comparison works.")


# --- Section 5: Bridge ID Comparison -------------------------------------


def _render_bridge_id_comparison(instance_id: str) -> None:
    st.markdown("#### 🔢 Bridge ID Comparison")
    key = f"stp_fund_{instance_id}_bridgeid"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Compare three switches' bridge IDs and see which one wins the root-bridge election.",
            why="This is a real comparison you can reproduce by hand - not a black box.",
            look_for="That Switch C wins here specifically because of its lower priority, not anything about its MAC address.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    switches = [
        {"name": "A", "priority": 32768, "mac": "AA:AA:AA:AA:AA:AA"},
        {"name": "B", "priority": 32768, "mac": "BB:BB:BB:BB:BB:BB"},
        {"name": "C", "priority": 28672, "mac": "CC:CC:CC:CC:CC:CC"},
    ]
    st.table({"Switch": [s["name"] for s in switches], "Priority": [s["priority"] for s in switches], "MAC": [s["mac"] for s in switches]})

    root = select_root_bridge(switches)
    st.code(f"Compare A vs B: priorities tie (32768) -> compare MAC -> A wins (lower MAC)\nCompare A vs C: {switches[0]['priority']} vs {switches[2]['priority']} -> C wins (lower priority)\n\nRoot bridge: Switch {root['name']}", language=None)

    guidance_panel.render_explanation(
        "**Lower bridge priority is preferred.** If priority is tied, the **lower MAC address** "
        "determines the winner in this simplified comparison. Real STP bridge IDs also incorporate "
        "an extended system ID (often carrying VLAN information in per-VLAN spanning tree "
        "implementations) - covered separately as a deep dive, since it isn't needed to understand "
        "the core comparison."
    )
    guidance_panel.render_next_step("Try this yourself with a fresh set of priorities.")


# --- Section 6: Root Bridge Selection Experiment -------------------------


def _render_root_selection_experiment(instance_id: str) -> None:
    st.markdown("#### ✍️ Root Bridge Selection Experiment")
    key = f"stp_fund_{instance_id}_experiment"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Given these three priorities, calculate which switch becomes root yourself before checking.",
            why="Predicting the result yourself, before seeing it confirmed, is what actually builds the skill.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    switches = [
        {"name": "A", "priority": 24576, "mac": "AA:AA:AA:AA:AA:AA"},
        {"name": "B", "priority": 32768, "mac": "BB:BB:BB:BB:BB:BB"},
        {"name": "C", "priority": 24576, "mac": "11:11:11:11:11:11"},
    ]
    st.table({"Switch": [s["name"] for s in switches], "Priority": [s["priority"] for s in switches], "MAC": [s["mac"] for s in switches]})

    answer = st.radio("Which switch becomes root?", ["A", "B", "C"], key=f"{key}_answer", index=None)
    if answer:
        root = select_root_bridge(switches)
        if answer == root["name"]:
            st.success(f"Correct - Switch {root['name']}.")
        else:
            st.error(f"Not quite - Switch {root['name']} wins.")
        st.code(f"A vs C: priorities tie (24576) -> compare MAC -> C wins (11:... < AA:...)\nC vs B: {switches[2]['priority']} vs {switches[1]['priority']} -> C wins (lower priority)", language=None)

    guidance_panel.render_next_step("Learn how switches actually exchange the information needed to make this comparison in the first place.")


# --- Section 7: BPDUs ---------------------------------------------------


def _render_bpdus(instance_id: str) -> None:
    st.markdown("#### 📨 BPDUs — Bridge Protocol Data Units")
    guidance_panel.render_task_intro(
        "Inspect a simplified BPDU and see what information it actually carries.",
        why="Switches don't just magically know each other's bridge IDs - BPDUs are how that information actually spreads.",
    )
    _mark_interacted(instance_id)

    st.code("Switch A → BPDU → Switch B\nSwitch B → BPDU → Switch C", language=None)
    st.info("**BPDU:** an STP control message switches use to exchange the information needed to construct and maintain the spanning tree.")

    p = packet_inspector.Packet(label="Educational BPDU representation")
    p.set_field("BPDU", "root_bridge_id", "Switch C (priority 28672)", explanation="Which switch this sender currently believes is the root.")
    p.set_field("BPDU", "sender_bridge_id", "Switch A (priority 32768)", explanation="Identifies which switch sent this BPDU.")
    p.set_field("BPDU", "root_path_cost", "8", explanation="The sender's total cost to reach the root bridge.")
    packet_inspector.render(p, key_prefix=f"stp_fund_{instance_id}_bpdu")

    with st.expander("📖 Learn more: this is a simplified representation"):
        st.caption("Real BPDUs include additional fields (message age, timers, port information) not shown here - simplified to focus on the information this story actually uses: root identity, sender identity, and cost.")

    guidance_panel.render_next_step("With a root bridge established, learn how every other switch finds its own best path toward it.")


_SECTION_RENDERERS = {
    "meet_stp": _render_meet_stp,
    "aha_moment": _render_aha_moment,
    "what_is_spanning_tree": _render_what_is_spanning_tree,
    "root_bridge": _render_root_bridge,
    "bridge_id_comparison": _render_bridge_id_comparison,
    "root_selection_experiment": _render_root_selection_experiment,
    "bpdus": _render_bpdus,
}