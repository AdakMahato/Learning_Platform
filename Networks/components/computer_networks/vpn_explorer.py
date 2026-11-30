"""VPNs: motivation, tunnel vs. transport mode, IPsec, and tunnel overhead.

    Workshop / Sandbox
          v
    components.computer_networks.security_protocols_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.security_protocols_model import vpn_tunnel_overhead_bytes


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "vpn_motivation")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown vpn_explorer section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("vpn_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("vpn_instances", {})[instance_id] = True


# --- Section 1: VPN Motivation --------------------------------------


def _render_vpn_motivation(instance_id: str) -> None:
    st.markdown("#### 🏢 Connecting Two Private Networks Across the Public Internet")
    guidance_panel.render_task_intro(
        "A university has a main campus and a satellite campus, connected only through the public Internet. They want systems on both sides to communicate as if they were on the same private network.",
        why="This is a genuinely different problem from anything else in this Workshop - protecting an entire network path, not a single connection.",
    )
    _mark_interacted(instance_id)

    st.info("A **VPN (Virtual Private Network)** creates a protected logical connection across an untrusted network - commonly the public Internet.")

    guidance_panel.render_next_step("Learn the two fundamentally different ways a VPN can actually wrap traffic.")


# --- Section 2: Tunnel vs. Transport Mode ----------------------------------


def _render_tunnel_vs_transport(instance_id: str) -> None:
    st.markdown("#### 🚇 Tunnel Mode vs. Transport Mode")
    guidance_panel.render_task_intro(
        "Compare what actually gets protected in each mode.",
        why="This distinction directly determines whether the VPN can hide the original internal addressing.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Tunnel mode**")
        st.code("[New IP header][Original packet, protected]", language=None)
        st.caption("The entire original packet - including its IP header - is protected inside a new outer packet.")
    with col2:
        st.markdown("**Transport mode**")
        st.code("[Original IP header][Protected payload]", language=None)
        st.caption("Only the payload is protected; the original IP header remains visible.")

    st.warning("**Site-to-site VPNs commonly use tunnel mode** - it protects the original internal addressing entirely, which matters when connecting two private networks across the public Internet.")

    guidance_panel.render_next_step("Compare two different VPN deployment scenarios.")


# --- Section 3: Site-to-Site vs. Remote Access -----------------------------


def _render_site_to_site_vs_remote(instance_id: str) -> None:
    st.markdown("#### 🖧 Site-to-Site vs. Remote Access VPN")
    guidance_panel.render_task_intro(
        "Compare connecting two campuses against a single remote employee connecting in.",
        why="Same underlying VPN concept, genuinely different deployment shape and purpose.",
    )
    _mark_interacted(instance_id)

    st.table({
        "": ["Connects", "Typical use"],
        "Site-to-site": ["Two networks (e.g. two campuses)", "Permanent inter-site connectivity"],
        "Remote access": ["One device to a network", "An individual user connecting in remotely"],
    })

    guidance_panel.render_next_step("Learn about the actual protocol suite commonly used to build these VPNs.")


# --- Section 4: IPsec (brief) ------------------------------------------


def _render_ipsec(instance_id: str) -> None:
    st.markdown("#### 🛡️ IPsec")
    guidance_panel.render_task_intro(
        "Read through the protocol suite this Workshop's VPN concepts are commonly built on.",
        why="IPsec isn't one single protocol - it's a genuine suite of related protocols working together.",
    )
    _mark_interacted(instance_id)

    st.markdown("**IPsec (IP Security)** is a suite providing authentication and encryption at the network layer.")
    st.markdown("- **AH (Authentication Header):** provides integrity/authentication.")
    st.markdown("- **ESP (Encapsulating Security Payload):** provides encryption (and can also provide authentication).")
    st.caption("Deep protocol internals aren't required here - understanding that IPsec operates as a suite, not a single protocol, is the key takeaway.")

    guidance_panel.render_next_step("Learn how VPN traffic actually interacts with NAT and firewalls - a genuinely common real-world complication.")


# --- Section 5: VPN + NAT/Firewall Interplay --------------------------------


def _render_vpn_nat_firewall(instance_id: str) -> None:
    st.markdown("#### 🔀 VPN + NAT/Firewall")
    guidance_panel.render_task_intro(
        "Recall NAT and firewalls from earlier in this course, now applied to VPN traffic specifically.",
        why="VPN traffic has to actually traverse NAT and firewall infrastructure - it isn't automatically exempt.",
    )
    _mark_interacted(instance_id)

    st.warning("VPN traffic must actually traverse NAT/firewall infrastructure like any other traffic. **NAT-Traversal (NAT-T)** techniques exist specifically to help IPsec-based VPNs work correctly through NAT, since some of IPsec's original design predates widespread NAT deployment.")
    st.caption("This connects directly to the NAT Investigation and Firewall Investigation you already completed - VPNs don't operate in an entirely separate world from those concerns.")

    guidance_panel.render_next_step("Calculate the actual bandwidth cost of wrapping every packet in a VPN tunnel.")


# --- Section 6: VPN Tunnel Overhead Calculation -----------------------------


def _render_tunnel_overhead_calc(instance_id: str) -> None:
    st.markdown("#### 🧮 VPN Tunnel Overhead")
    key = f"vpn_{instance_id}_overhead"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different original packet sizes and tunnel header sizes and watch the real overhead calculated live.",
            why="Encapsulation isn't free - every tunneled packet carries genuine additional bytes, which can matter for MTU and fragmentation.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    original = st.slider("Original packet size (bytes)", 500, 1500, 1400, step=50, key=f"{key}_orig")
    tunnel_header = st.slider("Tunnel header overhead (bytes)", 20, 100, 60, step=5, key=f"{key}_header")
    result = vpn_tunnel_overhead_bytes(original, tunnel_header)
    st.code(
        f"Original packet: {original} bytes\n"
        f"Tunnel header overhead: {tunnel_header} bytes\n\n"
        f"Total tunneled packet: {result['total_bytes']} bytes\n"
        f"Overhead: {result['overhead_percent']:.2f}%",
        language=None,
    )
    if result["total_bytes"] > 1500:
        st.error(f"⚠️ {result['total_bytes']} bytes exceeds a standard 1500-byte Ethernet MTU - this could cause fragmentation.")

    guidance_panel.render_next_step("With VPNs covered, learn how a completely different medium - Wi-Fi - protects its own traffic.")


_SECTION_RENDERERS = {
    "vpn_motivation": _render_vpn_motivation,
    "tunnel_vs_transport": _render_tunnel_vs_transport,
    "site_to_site_vs_remote": _render_site_to_site_vs_remote,
    "ipsec": _render_ipsec,
    "vpn_nat_firewall": _render_vpn_nat_firewall,
    "tunnel_overhead_calc": _render_tunnel_overhead_calc,
}