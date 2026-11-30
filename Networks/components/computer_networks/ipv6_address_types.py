"""IPv6 address types: link-local, unique-local, global unicast, multicast, and classification practice.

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
from components.computer_networks.ipv6_model import classify_ipv6_address

_TYPE_LABELS: dict[str, str] = {
    "loopback": "Loopback", "unspecified": "Unspecified", "link-local": "Link-local",
    "unique-local": "Unique local (ULA)", "multicast": "Multicast",
    "global-unicast": "Global unicast", "documentation": "Documentation (reserved)", "other": "Other",
}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "link_local")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown ipv6_address_types section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("ipv6_types_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("ipv6_types_instances", {})[instance_id] = True


# --- Section 1: Link-Local -------------------------------------------


def _render_link_local(instance_id: str) -> None:
    st.markdown("#### 🔗 Link-Local Addresses")
    guidance_panel.render_task_intro(
        "Classify fe80::1a2b:3c4d:5e6f:7890 and think about how far this address can actually travel.",
        why="Link-local addresses are genuinely unlike anything in IPv4 - every IPv6-capable interface has one automatically.",
    )
    _mark_interacted(instance_id)

    address = "fe80::1a2b:3c4d:5e6f:7890"
    classification = classify_ipv6_address(address)
    st.code(f"{address}\n  ↓\n{_TYPE_LABELS[classification]}", language=None)
    st.info("**Link-local addresses (fe80::/10)** are valid only within a single local network segment - not routable beyond it.")
    st.warning("Every IPv6-capable interface **automatically self-configures** a link-local address - it doesn't wait for DHCP, SLAAC, or any external configuration.")

    guidance_panel.render_next_step("See a private counterpart that, unlike link-local, is intended to work across an entire private network.")


# --- Section 2: Unique Local ---------------------------------------


def _render_unique_local(instance_id: str) -> None:
    st.markdown("#### 🏠 Unique Local Addresses (ULA)")
    guidance_panel.render_task_intro(
        "Compare a ULA against the private IPv4 ranges you already know from the NAT Investigation.",
        why="ULA is IPv6's conceptual counterpart to RFC 1918 private addressing - similar purpose, different mechanics.",
    )
    _mark_interacted(instance_id)

    address = "fd12:3456:789a::1"
    classification = classify_ipv6_address(address)
    st.code(f"{address}\n  ↓\n{_TYPE_LABELS[classification]}", language=None)
    st.info("**Unique Local Addresses (fc00::/7, commonly seen as fd00::/8)** are intended for private/local use - conceptually similar to RFC 1918 IPv4 private addressing, though the actual mechanics differ.")
    st.caption("Unlike IPv4 private ranges, ULA prefixes are typically generated with a pseudo-random component, making collisions between independently-generated ULA prefixes highly unlikely.")

    guidance_panel.render_next_step("Learn the address type that's actually intended to be reachable across the public Internet.")


# --- Section 3: Global Unicast ---------------------------------------


def _render_global_unicast(instance_id: str) -> None:
    st.markdown("#### 🌐 Global Unicast Addresses")
    guidance_panel.render_task_intro(
        "Classify a real, globally-routable IPv6 address.",
        why="This is IPv6's actual counterpart to a public IPv4 address - and, importantly, doesn't need NAT to be reachable.",
    )
    _mark_interacted(instance_id)

    address = "2606:4700:4700::1111"
    classification = classify_ipv6_address(address)
    st.code(f"{address}\n  ↓\n{_TYPE_LABELS[classification]}", language=None)
    st.info("**Global unicast addresses (2000::/3)** are intended to be publicly routable on the Internet.")
    st.warning("Because IPv6's address space is vastly larger than IPv4's, devices can commonly be assigned globally unique addresses directly - **NAT is not required for basic IPv6 connectivity** the way it commonly is for IPv4.")

    guidance_panel.render_next_step("Learn the address type used for one-to-many delivery, replacing IPv4's broadcast entirely.")


# --- Section 4: Multicast (replaces broadcast) --------------------------


def _render_multicast(instance_id: str) -> None:
    st.markdown("#### 📢 Multicast — IPv6 Has No Broadcast")
    guidance_panel.render_task_intro(
        "Think through what IPv6 uses instead of IPv4 broadcast.",
        why="This is a genuine architectural difference, not just a renamed concept.",
    )
    _mark_interacted(instance_id)

    address = "ff02::1"
    classification = classify_ipv6_address(address)
    st.code(f"{address}\n  ↓\n{_TYPE_LABELS[classification]}", language=None)
    st.error("**IPv6 has no broadcast address at all.**")
    st.info("**Multicast (ff00::/8)** delivers to a defined group of interested recipients instead - `ff02::1` specifically means \"all nodes on this link.\"")

    guidance_panel.render_explanation(
        "This directly replaces mechanisms like ARP requests (which relied on Ethernet broadcast) - "
        "IPv6's Neighbor Discovery Protocol, covered shortly, uses multicast instead. This is a "
        "deliberate design improvement: multicast only reaches interested/relevant recipients, "
        "rather than interrupting every device on the segment."
    )
    guidance_panel.render_next_step("Practice classifying a mixed batch of addresses yourself.")


# --- Section 5: Classification Practice -----------------------------------

_PRACTICE_ADDRESSES = ["::1", "fe80::a1b2:c3d4:e5f6:7890", "fd00:1234:5678::1", "2001:4860:4860::8888", "ff02::2"]


def _render_classification_practice(instance_id: str) -> None:
    st.markdown("#### ✍️ Classify These Addresses")
    key = f"ipv6_types_{instance_id}_practice"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Classify each address below before checking your answers.",
            why="This is the exact skill you'll need throughout the rest of this story - recognizing address type at a glance.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    options = list(_TYPE_LABELS.values())
    for i, addr in enumerate(_PRACTICE_ADDRESSES):
        choice = st.selectbox(f"`{addr}`", options, key=f"{key}_{i}", index=None, placeholder="Select a type")
        if choice:
            correct = _TYPE_LABELS[classify_ipv6_address(addr)]
            st.success(f"Correct - {correct}") if choice == correct else st.error(f"Actually {correct}")

    guidance_panel.render_next_step("With every core address type covered, learn how a device actually obtains one automatically.")


_SECTION_RENDERERS = {
    "link_local": _render_link_local,
    "unique_local": _render_unique_local,
    "global_unicast": _render_global_unicast,
    "multicast": _render_multicast,
    "classification_practice": _render_classification_practice,
}