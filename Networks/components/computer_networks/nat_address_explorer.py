"""Private vs. public IPv4 addressing, and the core NAT concept.

The foundational multi-section component for the NAT investigation -
establishes the private/public distinction and the specific problem
(private addresses aren't globally routable) that NAT exists to solve,
before showing what NAT actually does to a packet.

    Investigation / Sandbox
          v
    Pure address-classification and translation functions (this module) -
    reuses components.computer_networks.routing_fundamentals.ip_in_network rather than a
    second IPv4-range implementation
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, packet_inspector
from components.computer_networks.routing_fundamentals import ip_in_network

PRIVATE_RANGES: list[tuple[str, str, int]] = [
    ("10.0.0.0/8", "10.0.0.0", 8),
    ("172.16.0.0/12", "172.16.0.0", 12),
    ("192.168.0.0/16", "192.168.0.0", 16),
]


def is_private_ipv4(ip: str) -> bool:
    """Whether an IPv4 address falls in one of the three standard
    private-use ranges - reuses components.computer_networks.routing_fundamentals.ip_in_network,
    not a second range-matching implementation.
    """
    return any(ip_in_network(ip, network, prefix) for _, network, prefix in PRIVATE_RANGES)


def classify_address(ip: str) -> dict[str, str]:
    """Return a classification dict: category, reason, and typical use -
    the actual logic driving the address explorer, testable independent
    of any rendering.
    """
    if is_private_ipv4(ip):
        matching_range = next(cidr for cidr, network, prefix in PRIVATE_RANGES if ip_in_network(ip, network, prefix))
        return {
            "category": "Private",
            "reason": f"Falls within {matching_range}, one of the three ranges reserved for private/internal use.",
            "use_case": "Used inside a local network (home, office, campus) - reused independently by many unrelated networks worldwide, and not treated as a globally unique Internet destination.",
        }
    return {
        "category": "Public",
        "reason": "Does not fall within any of the three standard private IPv4 ranges.",
        "use_case": "Intended to be globally unique and reachable as an Internet destination under normal public routing.",
    }


def build_translation_packet(stage: str, config: dict[str, str]) -> packet_inspector.Packet:
    """Build a simplified 'educational representation' packet showing
    addressing before or after NAT translation - reuses
    components.packet_inspector.Packet, not a new packet representation.
    """
    packet = packet_inspector.Packet(label=f"Outbound packet ({stage} translation)")
    if stage == "before":
        packet.set_field("IPv4", "source", config["inside_local_ip"], source="Client")
        packet.set_field("TCP", "source_port", config["inside_local_port"], source="Client")
    else:
        packet.set_field("IPv4", "source", config["inside_global_ip"], source="Router (translated)",
                          explanation="The router replaced the private source address with its own public address.")
        packet.set_field("TCP", "source_port", config["inside_global_port"], source="Router (translated)",
                          explanation="The router also replaced the source port, so it can later tell which internal connection a reply belongs to.")
    packet.set_field("IPv4", "destination", config["destination_ip"], source="Client",
                      explanation="The destination is never touched by outbound source NAT - only the source side changes.")
    packet.set_field("TCP", "destination_port", config["destination_port"], source="Client")
    return packet


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "address_classifier")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown nat_address_explorer section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("nat_address_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("nat_address_instances", {})[instance_id] = True


# --- Section 1: Address Classifier -----------------------------------


_EXAMPLE_IPS = ["192.168.1.20", "10.4.2.8", "172.16.5.10", "8.8.8.8", "1.1.1.1"]


def _render_address_classifier(instance_id: str) -> None:
    st.markdown("#### 🌐 Private vs. Public Addresses")
    key = f"nat_addr_{instance_id}_classifier"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Pick an IP address and see whether it's classified as private or public, and why.",
            why="Five devices sharing one Internet connection is this investigation's whole mystery - understanding this classification is the first real step toward explaining it.",
            look_for="Which specific range each private address falls into, and what that range is actually for.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    ip = st.selectbox("IP address", _EXAMPLE_IPS, key=f"{key}_select")
    result = classify_address(ip)

    st.markdown(f"**Address:** `{ip}`")
    if result["category"] == "Private":
        st.warning(f"**Category: {result['category']}**")
    else:
        st.success(f"**Category: {result['category']}**")
    st.markdown(f"**Why:** {result['reason']}")
    st.markdown(f"**Typical use:** {result['use_case']}")

    with st.expander("📖 Learn more: the three private IPv4 ranges"):
        st.markdown(
            "\n".join(f"- `{cidr}`" for cidr, _, _ in PRIVATE_RANGES)
            + "\n\nAny address in one of these three ranges is treated as private, reused independently "
            "inside millions of unrelated networks - your home router almost certainly uses one of them "
            "right now."
        )
    guidance_panel.render_explanation(
        "**Important distinction:** a private address *can* still access the Internet - it just can't "
        "be used as a globally unique destination the rest of the Internet routes to directly. A host "
        "using a private address reaches the Internet through a mechanism at the network edge - which "
        "this investigation is about to uncover."
    )
    guidance_panel.render_next_step("Follow one specific packet and see exactly where this distinction becomes a real problem.")


# --- Section 2: The Reply Problem --------------------------------------


def _render_reply_problem(instance_id: str) -> None:
    st.markdown("#### 🤔 Can the Internet Reply Directly to 192.168.1.20?")
    guidance_panel.render_task_intro(
        "Think through what would happen if a web server tried to reply directly to a private address.",
        why="This is the exact problem that makes some kind of translation mechanism necessary at the network edge.",
        look_for="Why 192.168.1.20 specifically can't work as a return address on the public Internet.",
    )
    _mark_interacted(instance_id)

    st.code("📱 Phone\n\nSource: 192.168.1.20:51542\nDestination: 93.184.216.34:443", language=None)
    st.markdown("**Imagine the web server replies directly to `192.168.1.20`. Where would the reply go?**")

    answer = st.radio(
        "Your prediction",
        ["It would reach the phone directly", "It couldn't reliably reach the phone at all"],
        key=f"nat_addr_{instance_id}_reply_predict", index=None,
    )
    if answer:
        if "couldn't" in answer:
            st.success("Correct.")
        else:
            st.info("Actually, no - here's why.")
        guidance_panel.render_explanation(
            "`192.168.1.20` is reused independently inside millions of unrelated private networks - "
            "the public Internet has no way to know *which* `192.168.1.20` a reply is meant for, and "
            "normal public routing doesn't treat it as a real, globally unique destination at all. "
            "The phone's own gateway has to provide some mechanism that lets this traffic cross the "
            "private/public boundary in both directions."
        )
    guidance_panel.render_next_step("Meet that mechanism: NAT.")


# --- Section 3: What NAT Does ---------------------------------------


def _render_what_nat_does(instance_id: str) -> None:
    st.markdown("#### 🔀 NAT: Network Address Translation")
    guidance_panel.render_task_intro(
        "Read through what NAT actually does to solve the problem from the last section.",
        why="It's tempting to think of NAT as simply \"making a private address public\" - the real mechanism is more specific than that.",
    )
    _mark_interacted(instance_id)

    st.info(
        "**NAT changes addressing information according to a translation mapping, so traffic can "
        "cross the public/private boundary.**"
    )
    st.caption("Not: \"NAT makes a private address public.\" The router creates and uses a mapping - it doesn't erase the distinction between private and public.")

    guidance_panel.render_explanation(
        "The router sits exactly at the boundary between the private network and the public Internet. "
        "For outbound traffic, it can substitute its own public address (and, as you'll see shortly, "
        "often a specific port) in place of the private source - then remember that substitution, so "
        "it knows exactly how to handle the reply when it comes back."
    )
    guidance_panel.render_next_step("Watch this translation actually happen to a real packet.")


# --- Section 4: Packet Before/After (flagship) ---------------------------

_TRANSLATION_EXAMPLE: dict[str, str] = {
    "inside_local_ip": "192.168.1.20", "inside_local_port": "51542",
    "inside_global_ip": "203.0.113.10", "inside_global_port": "40001",
    "destination_ip": "93.184.216.34", "destination_port": "443",
}


def _render_packet_before_after(instance_id: str) -> None:
    st.markdown("#### 📦 Watch the Packet Change")
    key = f"nat_addr_{instance_id}_before_after"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Inspect the packet before translation, then after - compare every field.",
            why="Seeing the exact before/after fields, side by side, makes NAT concrete instead of abstract.",
            look_for="Which fields change, and - just as important - which fields stay exactly the same.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**BEFORE**")
        packet_inspector.render(build_translation_packet("before", _TRANSLATION_EXAMPLE), key_prefix=f"{key}_before")
    with col2:
        st.markdown("**AFTER**")
        packet_inspector.render(build_translation_packet("after", _TRANSLATION_EXAMPLE), key_prefix=f"{key}_after")

    st.caption(
        "This example uses port translation so multiple internal connections can share one public "
        "address - not every NAT implementation necessarily changes the source port."
    )
    guidance_panel.render_explanation(
        "The **source** IP and port changed - from the private `192.168.1.20:51542` to the public "
        "`203.0.113.10:40001`. The **destination** never changed at all - the router only touches the "
        "side of the packet closer to the private network for this kind of outbound translation."
    )
    guidance_panel.render_next_step("See where the router actually keeps track of this mapping.")


_SECTION_RENDERERS = {
    "address_classifier": _render_address_classifier,
    "reply_problem": _render_reply_problem,
    "what_nat_does": _render_what_nat_does,
    "packet_before_after": _render_packet_before_after,
}