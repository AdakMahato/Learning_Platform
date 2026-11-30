"""SLAAC, EUI-64, DHCPv6, and Neighbor Discovery Protocol (replacing ARP).

    Story / Sandbox
          v
    components.computer_networks.ipv6_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.ipv6_model import generate_eui64


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "router_advertisement")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown ipv6_slaac section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("ipv6_slaac_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("ipv6_slaac_instances", {})[instance_id] = True


# --- Section 1: Router Advertisement -----------------------------------


def _render_router_advertisement(instance_id: str) -> None:
    st.markdown("#### 📡 Router Advertisement (RA)")
    guidance_panel.render_task_intro(
        "Read through how a device learns it's on an IPv6 network at all, before any address is assigned.",
        why="This is the actual trigger for the entire self-configuration process this section covers.",
    )
    _mark_interacted(instance_id)

    st.code("Router\n  → Router Advertisement (multicast, all-nodes) →\nEvery device on the link", language=None)
    st.info("**Router Advertisement (RA):** periodically (and on request) sent by routers, announcing the network prefix and configuration parameters available on this link.")
    st.caption("RAs are sent via multicast to the all-nodes address, not broadcast - directly connecting back to the multicast section.")

    guidance_panel.render_next_step("See exactly how a device turns this prefix announcement into a complete, usable address.")


# --- Section 2: SLAAC + EUI-64 -----------------------------------------


def _render_slaac_eui64(instance_id: str) -> None:
    st.markdown("#### 🛠️ SLAAC: Stateless Address Autoconfiguration")
    key = f"ipv6_slaac_{instance_id}_eui64"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try your own MAC address and watch the EUI-64 interface ID - and the resulting full address - derive live.",
            why="This is a real, reproducible calculation, not a black box - the exact same process every SLAAC-configured device performs.",
            look_for="Which specific bit of the MAC address changes, and why.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    mac = st.text_input("MAC address", value="00:1A:2B:3C:4D:5E", key=f"{key}_mac")
    prefix = st.text_input("Announced prefix", value="2001:db8:acad:1::/64", key=f"{key}_prefix")
    if mac.strip() and prefix.strip():
        try:
            address = generate_eui64(mac.strip(), prefix.strip())
            mac_clean = mac.replace(":", "").replace("-", "").lower()
            st.code(
                f"MAC: {mac}\n\nStep 1: split into two halves - {mac_clean[:6]} | {mac_clean[6:]}\n"
                f"Step 2: insert FFFE in the middle\n"
                f"Step 3: flip the universal/local bit of the first byte\n\n"
                f"Resulting address: {address}",
                language=None,
            )
        except ValueError as e:
            st.error(str(e))

    st.info("**SLAAC (Stateless Address Autoconfiguration):** a device combines the announced network prefix with a self-generated interface identifier - no central server has to track which address went to which device.")

    guidance_panel.render_next_step("Compare this directly to the DHCPv4 process you already know well.")


# --- Section 3: SLAAC vs. DHCPv4 -----------------------------------------


def _render_slaac_vs_dhcp(instance_id: str) -> None:
    st.markdown("#### ⚖️ SLAAC vs. DHCPv4")
    guidance_panel.render_task_intro(
        "Compare SLAAC directly against the DORA process from the DHCP Puzzle.",
        why="These solve the same fundamental problem - automatic configuration - through genuinely different mechanisms.",
    )
    _mark_interacted(instance_id)

    st.table({
        "": ["Address source", "Central tracking", "Message exchange"],
        "DHCPv4": ["Server allocates from a pool", "Server tracks a lease table", "Discover / Offer / Request / ACK"],
        "SLAAC": ["Device self-generates via EUI-64 (or similar)", "No central lease tracking required", "Router Advertisement, then the device computes its own address"],
    })

    guidance_panel.render_explanation(
        "DHCPv4 is fundamentally **stateful** - a server actively tracks who has which address. "
        "SLAAC is fundamentally **stateless** - no server needs to track anything, since each device "
        "derives its own address independently. Both remain in active use; IPv6 doesn't eliminate "
        "server-based configuration entirely, as the next section shows."
    )
    guidance_panel.render_next_step("Meet IPv6's own server-based configuration option.")


# --- Section 4: DHCPv6 (Stateful vs. Stateless) --------------------------


def _render_dhcpv6(instance_id: str) -> None:
    st.markdown("#### 🖥️ DHCPv6")
    guidance_panel.render_task_intro(
        "Read through how DHCPv6 can work alongside SLAAC, rather than only replacing it.",
        why="This is a common point of confusion - DHCPv6 isn't simply 'DHCP for IPv6' in the same shape as DHCPv4.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Stateful DHCPv6**")
        st.caption("Assigns the actual IPv6 address, similar in spirit to DHCPv4.")
    with col2:
        st.markdown("**Stateless DHCPv6**")
        st.caption("Address comes from SLAAC - DHCPv6 provides only additional configuration (like DNS servers).")

    st.info("Which mode is used is signaled by flags in the Router Advertisement itself, commonly referred to as the **M (Managed)** and **O (Other configuration)** flags.")
    st.caption("Exact flag semantics can vary somewhat by implementation/context - the core distinction (does DHCPv6 assign the address itself, or just supplement SLAAC) is what matters here.")

    guidance_panel.render_next_step("Now that addressing is covered, learn how a device on this network actually finds another device's MAC address - IPv6's replacement for ARP.")


# --- Section 5: Neighbor Discovery Protocol (replaces ARP) ----------------


def _render_neighbor_discovery(instance_id: str) -> None:
    st.markdown("#### 🔍 Neighbor Discovery Protocol (NDP)")
    guidance_panel.render_task_intro(
        "Compare NDP directly against the ARP process you learned in Mission 1 and the Security Investigation.",
        why="IPv6 doesn't reuse ARP at all - it replaces the entire mechanism.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**IPv4: ARP**")
        st.code("ARP Request (broadcast)\n  ↓\nARP Reply (unicast)", language=None)
    with col2:
        st.markdown("**IPv6: NDP**")
        st.code("Neighbor Solicitation (multicast)\n  ↓\nNeighbor Advertisement (unicast)", language=None)

    st.info("**Neighbor Discovery Protocol (NDP)** replaces ARP's address-resolution role, along with several other functions (like Router Discovery) - and it uses multicast rather than broadcast, directly connecting back to the earlier multicast section.")
    st.warning("This also means the ARP-spoofing security concepts from the Security Investigation have a genuinely different (though conceptually related) IPv6 counterpart - NDP has its own analogous spoofing risks, which aren't identical to classic ARP spoofing.")

    guidance_panel.render_next_step("Learn one more piece of the self-configuration story: how a device checks its chosen address isn't already in use.")


# --- Section 6: Duplicate Address Detection -----------------------------


def _render_dad(instance_id: str) -> None:
    st.markdown("#### 🔁 Duplicate Address Detection (DAD)")
    guidance_panel.render_task_intro(
        "Read through the check every SLAAC-configured device performs before actually using its new address.",
        why="Self-generating an address, as SLAAC does, needs some safeguard against two devices computing the exact same one.",
    )
    _mark_interacted(instance_id)

    st.code("Device computes a tentative address\n  ↓\nSends a Neighbor Solicitation for its OWN address\n  ↓\nNo response? → Address is unique, safe to use\nResponse received? → Address conflict - do not use", language=None)
    st.info("**DAD** uses the exact same NDP messages from the previous section - a device essentially asks \"is anyone else already using this address?\" before committing to it.")

    guidance_panel.render_next_step("With self-configuration fully covered, learn how a network can run IPv4 and IPv6 side by side - directly relevant to this story's opening mystery.")


_SECTION_RENDERERS = {
    "router_advertisement": _render_router_advertisement,
    "slaac_eui64": _render_slaac_eui64,
    "slaac_vs_dhcp": _render_slaac_vs_dhcp,
    "dhcpv6": _render_dhcpv6,
    "neighbor_discovery": _render_neighbor_discovery,
    "dad": _render_dad,
}