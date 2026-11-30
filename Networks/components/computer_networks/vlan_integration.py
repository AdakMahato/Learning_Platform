"""VLAN integration: DHCP per VLAN, firewall/ACL policy, security deep dive, and an STP preview.

    Lab / Sandbox
          v
    components.computer_networks.vlan_model + components.computer_networks.subnet_calculator + components.computer_networks.firewall_basics
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.firewall_basics import evaluate_first_match
from components.computer_networks.subnet_calculator import usable_range, validate_dhcp_scope
from components.computer_networks.vlan_model import requires_l3_routing


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "vlan_dhcp")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown vlan_integration section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("vlan_integ_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("vlan_integ_instances", {})[instance_id] = True


# --- Section 1: VLAN + DHCP -----------------------------------------


def _render_vlan_dhcp(instance_id: str) -> None:
    st.markdown("#### 📡 VLAN + DHCP")
    key = f"vlan_integ_{instance_id}_dhcp"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Validate a proposed DHCP scope for VLAN 10, reusing exactly the same check from the Subnetting Lab.",
            why="This reuses the DHCP Puzzle and Subnetting Lab directly - nothing new to learn about DHCP itself, just applied per VLAN.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    network, prefix = "192.168.10.0", 24
    first, last = usable_range(network, prefix)
    st.markdown(f"**VLAN 10:** `{network}/{prefix}`  •  Usable range: `{first}` - `{last}`")
    scope_start, scope_end = "192.168.10.100", "192.168.10.200"
    result = validate_dhcp_scope(scope_start, scope_end, network, prefix)
    st.markdown(f"**Proposed DHCP scope:** `{scope_start}` - `{scope_end}`")
    st.success("Valid scope.") if result["valid"] else st.error(result["issues"])

    guidance_panel.render_explanation(
        "A client joining VLAN 10 receives IP, subnet mask, default gateway, and DNS - exactly the "
        "same DHCP process from the DHCP Puzzle, simply scoped to whichever VLAN/subnet the client's "
        "port belongs to."
    )
    guidance_panel.render_next_step("See how this still works when the DHCP server itself isn't local to every VLAN.")


# --- Section 2: DHCP Relay + VLAN -----------------------------------------


def _render_dhcp_relay_vlan(instance_id: str) -> None:
    st.markdown("#### 🌉 DHCP Relay + VLAN")
    guidance_panel.render_task_intro(
        "Read through how one central DHCP server can still serve multiple VLANs.",
        why="Connects directly to the DHCP relay material from the DHCP Puzzle - VLANs are just another reason a client and the DHCP server might not be on the same local network.",
    )
    _mark_interacted(instance_id)

    st.code("VLAN 10 ─┐\nVLAN 20 ─┼─→ Relay ─→ Central DHCP Server\nVLAN 30 ─┘", language=None)

    guidance_panel.render_explanation(
        "Different VLANs represent different subnets - but the DHCP server itself can still be "
        "centralized. A **relay** forwards client DHCP messages across the routed boundary between "
        "each VLAN's subnet and the DHCP server's own subnet, exactly as in the DHCP Puzzle."
    )
    guidance_panel.render_next_step("Connect VLAN segmentation to the firewall policy you learned earlier.")


# --- Section 3: VLAN + Firewall/ACL ---------------------------------------


def _render_vlan_firewall(instance_id: str) -> None:
    st.markdown("#### 🛡️ VLAN + Firewall/ACL")
    key = f"vlan_integ_{instance_id}_firewall"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Test whether a Student device can reach the Faculty subnet, given both VLAN routing and a firewall policy.",
            why="VLAN segmentation and firewall/ACL enforcement are genuinely distinct, complementary controls - exactly like the Firewall Investigation taught.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("Students (VLAN 10) → Faculty (VLAN 20): routing exists, but is it actually permitted?")
    rule = {"id": 1, "action": "DENY", "source": "192.168.10.0/24", "destination": "192.168.20.0/24"}
    packet = {"source_ip": "192.168.10.50", "destination_ip": "192.168.20.50", "protocol": "TCP", "destination_port": "443"}
    decision = evaluate_first_match([rule], packet)

    st.markdown(f"**Rule:** DENY Students subnet → Faculty subnet")
    st.markdown(f"**Inter-VLAN routing:** {'✅ path exists' if requires_l3_routing(10, 20) else 'not needed'}")
    st.error(f"**Firewall decision:** {decision['action']}") if decision else st.success("Firewall decision: ALLOW (implicit)")

    guidance_panel.render_explanation(
        "Inter-VLAN routing being configured correctly doesn't mean traffic is actually allowed - "
        "exactly the same lesson from the Firewall Investigation, now applied specifically to VLAN "
        "boundaries. VLAN segmentation and firewall/ACL enforcement are distinct controls that "
        "complement each other, not substitutes for one another."
    )
    guidance_panel.render_next_step("A brief, optional look at VLAN-specific security considerations.")


# --- Section 4: VLAN Security (optional deep dive) -------------------------


def _render_vlan_security(instance_id: str) -> None:
    st.markdown("#### 🔒 VLAN Security")
    guidance_panel.render_task_intro(
        "Read through defensive VLAN configuration practices.",
        why="Purely defensive framing - understanding these considerations helps you design a genuinely more resilient network.",
    )
    _mark_interacted(instance_id)

    st.markdown("- Disable unused switch ports.")
    st.markdown("- Be deliberate about which VLAN is used for switch/management traffic.")
    st.markdown("- Configure trunks securely - explicitly limit allowed VLANs rather than allowing everything by default.")
    st.markdown("- Be intentional about native VLAN configuration, since untagged-traffic handling can be a source of misconfiguration.")

    with st.expander("🔵 Optional: VLAN hopping (conceptual)"):
        st.caption(
            "An attacker may attempt to cross VLAN boundaries through switch configuration weaknesses "
            "- this Lab does not provide operational exploitation instructions. Defenses: correct "
            "access/trunk configuration, disabling unused interfaces, explicitly limiting allowed "
            "VLANs, avoiding unnecessary native VLAN configuration risk, and protecting management-plane access."
        )

    guidance_panel.render_next_step("One last preview before the hands-on design work: a problem redundant links will introduce.")


# --- Section 5: STP Preview ------------------------------------------------


def _render_stp_preview(instance_id: str) -> None:
    st.markdown("#### 🔵 Preview: What About Redundant Links?")
    guidance_panel.render_task_intro(
        "Think about what happens if two switches are connected by two separate trunk links, for redundancy.",
        why="This motivates a future Lab - just a short preview here, not the full topic.",
    )
    _mark_interacted(instance_id)

    st.code("Switch A\n  ══╗ ╔══\n    ║ ║\n  ══╝ ╚══\nSwitch B\n\n(two redundant links)", language=None)
    st.warning("Two redundant Layer-2 links between the same switches can create a **loop** - broadcasts and unknown traffic could circulate indefinitely.")
    st.info("**Spanning Tree Protocol (STP)** determines how to prevent this - the subject of a future learning experience, not covered in depth here.")

    guidance_panel.render_next_step("With every VLAN concept covered, put it all together in the hands-on design work.")


_SECTION_RENDERERS = {
    "vlan_dhcp": _render_vlan_dhcp,
    "dhcp_relay_vlan": _render_dhcp_relay_vlan,
    "vlan_firewall": _render_vlan_firewall,
    "vlan_security": _render_vlan_security,
    "stp_preview": _render_stp_preview,
}