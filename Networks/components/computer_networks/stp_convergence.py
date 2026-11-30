"""Blocking the redundant path, failure/recovery, convergence, RSTP, and integration with VLANs/trunks/MAC learning.

    Story / Sandbox
          v
    components.computer_networks.stp_model + components.computer_networks.vlan_model (VLAN/trunk reuse)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.stp_model import has_loop
from components.computer_networks.vlan_model import frame_crosses_link


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "block_redundant_path")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown stp_convergence section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("stp_conv_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("stp_conv_instances", {})[instance_id] = True


# --- Section 1: Block the Redundant Path ------------------------------


def _render_block_redundant_path(instance_id: str) -> None:
    st.markdown("#### 🚧 Blocking the Redundant Path")
    guidance_panel.render_task_intro(
        "See the actual solution applied to the campus's two switches.",
        why="This is the moment the entire story's mystery gets resolved.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Physical:** both links still exist.")
    st.code("Switch A ══ Link 1 ══ Switch B\nSwitch A ══ Link 2 ══ Switch B", language=None)
    st.markdown("**Logical (after STP):**")
    forwarding = has_loop(["A", "B"], [("A", "B")])
    st.success(f"Link 1: FORWARDING") 
    st.warning(f"Link 2: NON-FORWARDING (alternate)")
    st.caption(f"Currently forwarding set contains a loop: {forwarding}")

    guidance_panel.render_explanation(
        "The cable for Link 2 still physically exists, and the port can still participate in STP - "
        "it's simply not forwarding ordinary data traffic right now, specifically to avoid the loop "
        "you experienced earlier in this story."
    )
    guidance_panel.render_next_step("This backup link exists for a reason - test what happens when the active link actually fails.")


# --- Section 2: Link Failure and Recovery --------------------------------


def _render_link_failure_recovery(instance_id: str) -> None:
    st.markdown("#### 🔄 Link Failure and Recovery")
    key = f"stp_conv_{instance_id}_recovery"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Fail the primary link and watch what happens to the backup.",
            why="This is the entire original point of adding redundancy in the first place - now demonstrated correctly.",
            look_for="Whether the backup link actually becomes usable once the primary fails.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    if st.button("💥 Fail Link 1 (the active path)", key=f"{key}_fail"):
        st.session_state[f"{key}_failed"] = True

    if st.session_state.get(f"{key}_failed"):
        st.error("Link 1: DOWN ✗")
        st.success("Link 2: now FORWARDING (was alternate)")
        st.info("Building A and Building B remain connected - the redundancy is finally paying off, without ever having created a loop.")

    guidance_panel.render_explanation(
        "This is exactly what redundancy was supposed to provide from the very beginning of this "
        "story - the difference is that STP made sure only one path was ever actively forwarding at "
        "a time, so the network never had both benefits and the loop simultaneously."
    )
    guidance_panel.render_next_step("Understand the process the network goes through to make this transition happen.")


# --- Section 3: Convergence -----------------------------------------


def _render_convergence(instance_id: str) -> None:
    st.markdown("#### ⏱️ Convergence")
    guidance_panel.render_task_intro(
        "Read through the steps between a link failing and the network becoming usable again.",
        why="This transition doesn't happen instantly - understanding the process matters as much as the end result.",
    )
    _mark_interacted(instance_id)

    st.code("Link failure\n  ↓\nTopology information changes\n  ↓\nSTP recalculates/re-evaluates\n  ↓\nAlternate path becomes usable\n  ↓\nTraffic resumes", language=None)
    st.info("**Convergence:** the process by which the network transitions to a new usable topology after a change.")
    with st.expander("⚠️ Educational simplification"):
        st.caption("This story doesn't simulate exact timing - real convergence duration depends heavily on the specific protocol variant and implementation.")

    guidance_panel.render_next_step("See exactly what changes in the topology itself during this transition.")


# --- Section 4: Topology Change ---------------------------------------


def _render_topology_change(instance_id: str) -> None:
    st.markdown("#### 🔀 Topology Change")
    guidance_panel.render_task_intro(
        "Watch a three-switch topology adapt after a link fails elsewhere in the network.",
        why="STP's decisions aren't permanent - the whole tree can shift in response to a single link change.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Before:**")
    st.code("A\n|\nB\n|\nC", language=None)
    if st.button("💥 Fail link B-C", key=f"stp_conv_{instance_id}_topochange"):
        st.session_state[f"stp_conv_{instance_id}_changed"] = True
    if st.session_state.get(f"stp_conv_{instance_id}_changed"):
        st.markdown("**After (if an alternate path exists):**")
        st.code("A\n \\\n  C\n(reached via a different path, if the physical topology provides one)", language=None)
        st.caption("The exact resulting shape depends on what alternate physical links actually exist - this example assumes one does.")

    guidance_panel.render_next_step("Meet the more modern version of this same protocol.")


# --- Section 5: RSTP -----------------------------------------------------


def _render_rstp(instance_id: str) -> None:
    st.markdown("#### ⚡ RSTP — Rapid Spanning Tree Protocol")
    guidance_panel.render_task_intro(
        "Read through what changed between classic STP and its more modern successor.",
        why="RSTP is what most current networks actually deploy - worth knowing how it relates to everything you just learned.",
    )
    _mark_interacted(instance_id)

    st.info("**RSTP** is designed to converge faster than traditional STP.")
    st.markdown("Focus areas: **faster convergence**, refined **port roles**, and improved **alternate path behavior** - not a different fundamental concept, an improved mechanism for reaching the same loop-free goal.")

    guidance_panel.render_next_step("Compare the two directly.")


# --- Section 6: STP vs. RSTP ----------------------------------------------


def _render_stp_vs_rstp(instance_id: str) -> None:
    st.markdown("#### ⚖️ STP vs. RSTP")
    guidance_panel.render_task_intro(
        "Compare link-failure response between the two.",
        why="The core loop-prevention idea is identical - the practical difference is how quickly the network recovers.",
    )
    _mark_interacted(instance_id)

    st.table({"": ["Link failure response"], "Classic STP": ["Slower transition in the educational model"], "RSTP": ["Faster transition"]})
    with st.expander("⚠️ Educational simplification"):
        st.caption("Exact convergence times are not shown as universal numbers - they depend on the specific implementation, topology, and configuration.")

    guidance_panel.render_next_step("Step back and ask why this problem couldn't just be handled by routers instead.")


# --- Section 7: Why Not Just Routing --------------------------------------


def _render_why_not_routing(instance_id: str) -> None:
    st.markdown("#### 🤔 Why Not Just Use Routing?")
    guidance_panel.render_task_intro(
        "Think through why Layer-3 routers don't already solve this problem for us.",
        why="This connects directly back to why Layer-2 and Layer-3 remain genuinely separate concerns throughout this platform.",
    )
    _mark_interacted(instance_id)

    answer = st.radio("Why can't routers just prevent this loop?", ["The problem happens inside the Layer-2 switching domain, before routing is involved", "Routers are too slow", "This actually is a routing problem"],
                       key=f"stp_conv_{instance_id}_why", index=None)
    if answer and answer.startswith("The problem happens"):
        st.success("Correct.")
    elif answer:
        st.error("Not quite - see the explanation below.")

    guidance_panel.render_explanation(
        "The problem occurs entirely inside the Layer-2 switching domain. Devices often need genuine "
        "Layer-2 connectivity - for local communication, VLANs, and broadcast-dependent behavior - "
        "that a router wouldn't even see. Layer-2 switches need their own loop-prevention mechanism, "
        "operating at the same layer the problem actually occurs at."
    )
    guidance_panel.render_next_step("See exactly how STP fits alongside the VLANs you already know.")


# --- Section 8: STP + VLANs ----------------------------------------------


def _render_stp_vlans(instance_id: str) -> None:
    st.markdown("#### 🔀 STP + VLANs")
    guidance_panel.render_task_intro(
        "Connect STP directly to the VLAN Lab you already completed.",
        why="Real campus networks run both simultaneously - worth being explicit about how they relate.",
    )
    _mark_interacted(instance_id)

    st.code("VLAN 10: Students\nVLAN 20: Faculty\nVLAN 30: Administration\n\n(multiple physical switches, redundant trunks)", language=None)
    st.info("STP must help maintain a loop-free Layer-2 topology across this entire multi-VLAN infrastructure.")
    with st.expander("📖 Learn more: per-VLAN spanning trees"):
        st.caption("Different STP implementations may calculate trees per VLAN, per group of VLANs, or use one common tree, depending on the technology - not a single universal approach across every vendor.")

    guidance_panel.render_next_step("See specifically how this interacts with the trunk links carrying those VLANs.")


# --- Section 9: STP + Trunks + MAC Learning -----------------------------


def _render_stp_trunks_mac(instance_id: str) -> None:
    st.markdown("#### 🔗 STP + Trunks + MAC Learning")
    guidance_panel.render_task_intro(
        "Trace how STP, trunking, and MAC learning all come together to close the loop this story opened with.",
        why="This ties every prior concept - trunking from the VLAN Lab, MAC flapping from earlier in this story - into one coherent picture.",
    )
    _mark_interacted(instance_id)

    st.code("Switch A ══ TRUNK 1 ══ Switch B\nSwitch A ══ TRUNK 2 ══ Switch B\n\n802.1Q carries VLAN traffic on both trunks.\nSTP places one logical path into a non-forwarding role.", language=None)

    st.markdown("**MAC-table behavior, revisited:**")
    st.markdown("- **Looped network:** the same MAC address appears on multiple ports repeatedly (flapping).")
    st.markdown("- **STP-enabled network:** the redundant path isn't forwarding, so MAC learning stabilizes.")

    guidance_panel.render_explanation(
        "802.1Q and STP solve genuinely different problems - tagging carries VLAN identity across a "
        "shared link, while STP prevents that same physical topology from forming a forwarding loop. "
        "They operate together at the same network boundary, and the MAC-table stability you're now "
        "seeing is the direct, visible confirmation the earlier flapping problem has actually been resolved."
    )
    guidance_panel.render_next_step("Apply everything you've learned to a systematic troubleshooting process.")


_SECTION_RENDERERS = {
    "block_redundant_path": _render_block_redundant_path,
    "link_failure_recovery": _render_link_failure_recovery,
    "convergence": _render_convergence,
    "topology_change": _render_topology_change,
    "rstp": _render_rstp,
    "stp_vs_rstp": _render_stp_vs_rstp,
    "why_not_routing": _render_why_not_routing,
    "stp_vlans": _render_stp_vlans,
    "stp_trunks_mac": _render_stp_trunks_mac,
}