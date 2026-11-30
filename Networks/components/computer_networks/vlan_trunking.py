"""Trunking: the need for tagging, 802.1Q, trunk ports, allowed VLANs, native VLAN, multi-switch propagation.

    Lab / Sandbox
          v
    components.computer_networks.vlan_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, packet_inspector
from components.computer_networks.vlan_model import frame_crosses_link, vlan_allowed_on_trunk


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "why_tagging")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown vlan_trunking section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("vlan_trunk_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("vlan_trunk_instances", {})[instance_id] = True


# --- Section 1: Why Tagging Is Needed --------------------------------


def _render_why_tagging(instance_id: str) -> None:
    st.markdown("#### 🤔 Why Do We Need Tagging?")
    guidance_panel.render_task_intro(
        "Think through this question before any terminology is introduced.",
        why="Understanding the problem first is what makes 802.1Q tagging feel like an obvious solution rather than an arbitrary rule.",
    )
    _mark_interacted(instance_id)

    st.markdown("**If one cable connects two switches, and must carry traffic from multiple VLANs, how does the receiving switch know which VLAN each frame belongs to?**")
    answer = st.radio("Your hypothesis", ["The switches guess based on the source MAC", "Each frame needs to somehow carry its VLAN information", "It's not actually possible over one cable"],
                       key=f"vlan_trunk_{instance_id}_why", index=None)
    if answer:
        st.caption("The second option is exactly right - see the mechanism below.")

    guidance_panel.render_next_step("Meet the actual standard that solves this.")


# --- Section 2: 802.1Q Intro ------------------------------------------


def _render_8021q_intro(instance_id: str) -> None:
    st.markdown("#### 🏷️ IEEE 802.1Q")
    guidance_panel.render_task_intro(
        "Read through what 802.1Q tagging actually does.",
        why="This is the mechanism that makes one physical link able to carry multiple VLANs' traffic simultaneously.",
    )
    _mark_interacted(instance_id)

    st.info("A **VLAN tag** can be inserted into the Ethernet frame on a trunk link to identify the VLAN associated with that frame.")
    st.code("Ethernet frame:\n[Dest MAC][Src MAC][802.1Q tag: VLAN ID][EtherType][Payload]", language=None)

    guidance_panel.render_explanation(
        "You don't need to memorize every bit of the 802.1Q header - the core idea is what matters: "
        "a small tag identifying the VLAN gets added to the frame specifically for its trip across "
        "the shared link, so the receiving switch always knows exactly which VLAN each frame belongs to."
    )
    guidance_panel.render_next_step("Meet the specific port configuration that uses this tagging mechanism.")


# --- Section 3: Trunk Ports --------------------------------------------


def _render_trunk_ports(instance_id: str) -> None:
    st.markdown("#### 🔗 Trunk Ports")
    guidance_panel.render_task_intro(
        "See how one physical link between two switches can carry three separate VLANs.",
        why="A trunk is specifically designed for exactly this - links between switches, not links to ordinary end devices.",
    )
    _mark_interacted(instance_id)

    st.code("Switch A\n========\n TRUNK\n========\nSwitch B\n\nCarries: VLAN 10, VLAN 20, VLAN 30", language=None)
    st.info("**Trunk link:** designed to carry traffic for multiple VLANs between network devices.")

    guidance_panel.render_next_step("Send actual traffic across a trunk and watch the tagging happen.")


# --- Section 4: Trunk Interactive Demo --------------------------------


def _render_trunk_demo(instance_id: str) -> None:
    st.markdown("#### 🧪 Trunk Interactive Demonstration")
    key = f"vlan_trunk_{instance_id}_demo"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Send traffic for VLAN 10, then VLAN 20, across the same trunk link.",
            why="Watching the exact same physical link carry two genuinely different VLANs' traffic makes trunking concrete.",
            look_for="The VLAN ID shown on the trunk changing between the two sends.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    trunk_a = {"mode": "trunk", "allowed_vlans": [10, 20, 30]}
    trunk_b = {"mode": "trunk", "allowed_vlans": [10, 20, 30]}

    col1, col2 = st.columns(2)
    with col1:
        if st.button("▶ Send VLAN 10 traffic (PC A → PC B)", key=f"{key}_v10"):
            ok, reason = frame_crosses_link(10, trunk_a, trunk_b)
            st.session_state[f"{key}_v10_result"] = (ok, reason)
        r = st.session_state.get(f"{key}_v10_result")
        if r:
            st.code(f"On the trunk: 802.1Q tag = VLAN ID 10", language=None)
            st.success("Delivered - destination access port receives normal, untagged Ethernet framing.")
    with col2:
        if st.button("▶ Send VLAN 20 traffic (PC C → PC D)", key=f"{key}_v20"):
            ok, reason = frame_crosses_link(20, trunk_a, trunk_b)
            st.session_state[f"{key}_v20_result"] = (ok, reason)
        r = st.session_state.get(f"{key}_v20_result")
        if r:
            st.code(f"On the trunk: 802.1Q tag = VLAN ID 20", language=None)
            st.success("Delivered - destination access port receives normal, untagged Ethernet framing.")

    guidance_panel.render_explanation(
        "The exact same physical cable carried both VLANs' traffic - the only difference was the "
        "802.1Q tag identifying which VLAN each individual frame belonged to. Tag handling depends on "
        "the receiving port's mode: an access port strips the concept away entirely, delivering "
        "normal Ethernet framing to the end host."
    )
    guidance_panel.render_next_step("Inspect the actual frame fields on a trunk, field by field.")


# --- Section 5: 802.1Q Tag Inspector --------------------------------------


def _render_tag_inspector(instance_id: str) -> None:
    st.markdown("#### 🔍 802.1Q Tag Inspector")
    guidance_panel.render_task_intro(
        "Inspect a tagged frame's fields, one at a time.",
        why="Reuses the same Packet Inspector from every earlier protocol you've studied - VLAN tagging is just another frame field.",
    )
    _mark_interacted(instance_id)

    p = packet_inspector.Packet(label="802.1Q-tagged frame on a trunk link")
    p.set_field("Ethernet", "source_mac", "AA:AA:AA:AA:AA:01")
    p.set_field("Ethernet", "destination_mac", "AA:AA:AA:AA:AA:02")
    p.set_field("802.1Q", "vlan_id", "10", explanation="Identifies which VLAN this frame belongs to - the core purpose of the tag.")
    p.set_field("802.1Q", "tagging_status", "Tagged", explanation="This frame carries a tag because it's traveling on a trunk link.")
    packet_inspector.render(p, key_prefix=f"vlan_trunk_{instance_id}_inspector")

    with st.expander("📖 Learn more: additional 802.1Q fields"):
        st.caption("Real 802.1Q tags also include a Priority Code Point (PCP, for traffic prioritization) and a Drop Eligible Indicator (DEI) - not essential to this Lab's core learning goal, but worth knowing they exist.")

    guidance_panel.render_next_step("Compare access and trunk ports directly, side by side.")


# --- Section 6: Access vs. Trunk ------------------------------------------


def _render_access_vs_trunk(instance_id: str) -> None:
    st.markdown("#### ⚖️ Access vs. Trunk")
    guidance_panel.render_task_intro(
        "Compare these two port modes directly, then classify a few example links.",
        why="Confusing which mode a given link should use is one of the most common real VLAN misconfigurations.",
    )
    _mark_interacted(instance_id)

    st.table({
        "": ["Carries", "Typical use", "Tagging"],
        "Access": ["One VLAN", "PC → Switch", "Untagged toward the end device"],
        "Trunk": ["Multiple VLANs", "Switch ↔ Switch (or Switch ↔ Router)", "802.1Q tagged"],
    })

    st.markdown("**Classify these links:**")
    for link, correct in [("A laptop connecting to a switch", "Access"), ("Two switches connected together", "Trunk"), ("A switch connecting to a router carrying 3 VLANs", "Trunk")]:
        choice = st.radio(link, ["Access", "Trunk"], key=f"vlan_trunk_{instance_id}_classify_{link}", index=None, horizontal=True)
        if choice:
            st.success("Correct.") if choice == correct else st.error(f"Actually {correct}.")

    guidance_panel.render_next_step("Learn that a trunk doesn't automatically carry every VLAN that exists.")


# --- Section 7: Trunk Allowed VLANs ---------------------------------------


def _render_trunk_allowed_vlans(instance_id: str) -> None:
    st.markdown("#### 🚧 Trunk Allowed VLANs")
    key = f"vlan_trunk_{instance_id}_allowed"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "This trunk only allows VLANs 10, 20, and 30. Try sending VLAN 40 traffic across it.",
            why="A trunk's allowed-VLAN list is a real, independent policy - not automatic just because a VLAN exists somewhere on the network.",
            look_for="Whether VLAN 40 traffic gets through despite the trunk physically connecting both switches.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    allowed = [10, 20, 30]
    st.markdown(f"**Trunk allowed VLANs:** {allowed}")
    test_vlan = st.selectbox("Send traffic for VLAN", [10, 20, 30, 40], index=3, key=f"{key}_vlan")

    if st.button("▶ Send", key=f"{key}_send"):
        result = vlan_allowed_on_trunk(test_vlan, allowed)
        st.success(f"VLAN {test_vlan} crosses the trunk.") if result else st.error(f"VLAN {test_vlan} is blocked - it's not in this trunk's allowed-VLAN list.")

    guidance_panel.render_explanation(
        "The trunk's allowed-VLAN policy is an independent gate on top of the VLAN's own existence "
        "elsewhere in the network. VLAN 40 could be perfectly configured on both switches - it still "
        "won't cross this specific trunk unless explicitly permitted."
    )
    guidance_panel.render_next_step("One more trunk detail, introduced only now that basic trunking is solid: untagged traffic.")


# --- Section 8: Native VLAN -------------------------------------------


def _render_native_vlan(instance_id: str) -> None:
    st.markdown("#### 🏷️ Native VLAN")
    guidance_panel.render_task_intro(
        "Read through how untagged traffic on a trunk is handled.",
        why="This is genuinely implementation/configuration-dependent, worth understanding as a concept without assuming one fixed universal behavior.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Tagged:** VLAN 10, VLAN 20 (explicit 802.1Q tags)")
    st.markdown("**Native/untagged traffic:** commonly associated with a specific configured VLAN (often labeled VLAN 99 or similar in examples) in common trunk implementations.")

    st.warning("802.1Q trunking can have a **native VLAN** associated with untagged traffic - this is configuration-dependent, not automatic. Untagged traffic does not automatically mean 'VLAN 1' on every implementation.")

    guidance_panel.render_next_step("See VLANs propagate across more than just two switches.")


# --- Section 9: Multiple Switches -----------------------------------------


def _render_multiple_switches(instance_id: str) -> None:
    st.markdown("#### 🏢 Multiple Switches")
    guidance_panel.render_task_intro(
        "Trace VLAN 10 traffic from a device on Switch A to a device on Switch C, crossing two trunk links.",
        why="Real campus networks rarely have just two switches - VLANs need to propagate across an entire switching infrastructure.",
    )
    _mark_interacted(instance_id)

    st.code("Switch A\n  ||  TRUNK\nSwitch B\n  ||  TRUNK\nSwitch C\n\nVLAN 10: Students (devices on all three switches)", language=None)

    trunk1 = {"mode": "trunk", "allowed_vlans": [10, 20, 30]}
    trunk2 = {"mode": "trunk", "allowed_vlans": [10, 20, 30]}
    hop1_ok, _ = frame_crosses_link(10, trunk1, trunk1)
    hop2_ok, _ = frame_crosses_link(10, trunk2, trunk2)
    st.markdown(f"Switch A → Switch B (VLAN 10): {'✅' if hop1_ok else '❌'}")
    st.markdown(f"Switch B → Switch C (VLAN 10): {'✅' if hop2_ok else '❌'}")

    guidance_panel.render_explanation(
        "As long as VLAN 10 is allowed on every trunk along the path, a Student device on Switch C "
        "and a Student device on Switch A behave as though they're on the same local network - "
        "exactly the VLAN propagation that makes large switched campus networks work."
    )
    guidance_panel.render_next_step("With Layer-2 switching and trunking both solid, confront the question this Lab has been building toward: what happens between different VLANs?")


_SECTION_RENDERERS = {
    "why_tagging": _render_why_tagging,
    "8021q_intro": _render_8021q_intro,
    "trunk_ports": _render_trunk_ports,
    "trunk_demo": _render_trunk_demo,
    "tag_inspector": _render_tag_inspector,
    "access_vs_trunk": _render_access_vs_trunk,
    "trunk_allowed_vlans": _render_trunk_allowed_vlans,
    "native_vlan": _render_native_vlan,
    "multiple_switches": _render_multiple_switches,
}