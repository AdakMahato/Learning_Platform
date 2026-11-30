"""Dual-stack networking, IPv6's relationship to routing/DNS/firewall, transition
mechanisms, and resolving this story's opening mystery.

    Story / Sandbox
          v
    components.computer_networks.ipv6_model - the shared engine (diagnose_dual_stack is the
    real computational piece; routing/DNS/firewall sections are conceptual
    walkthroughs, since IPv4-specific helpers like longest_prefix_match
    assume 32-bit addresses and would be genuinely incorrect if reused
    directly on IPv6 addresses)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.ipv6_model import diagnose_dual_stack


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "dual_stack_concept")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown ipv6_dual_stack section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("ipv6_dual_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("ipv6_dual_instances", {})[instance_id] = True


# --- Section 1: Dual Stack -------------------------------------------


def _render_dual_stack_concept(instance_id: str) -> None:
    st.markdown("#### 🔀 Dual Stack")
    guidance_panel.render_task_intro(
        "Look at a device with both an IPv4 and an IPv6 address configured simultaneously.",
        why="This is how the overwhelming majority of real IPv6 deployments actually work today - not an instant IPv4-to-IPv6 switch.",
    )
    _mark_interacted(instance_id)

    st.code("Device\n  IPv4: 192.168.1.42\n  IPv6: 2001:db8:acad:1::1a2b\n\nBoth active at the same time.", language=None)
    st.info("**Dual stack:** a device or network runs IPv4 and IPv6 simultaneously.")

    guidance_panel.render_explanation(
        "This is the overwhelmingly dominant, pragmatic transition strategy - rather than an abrupt, "
        "risky switch, both protocols coexist, and a connection can succeed over whichever one "
        "actually works. This directly foreshadows the mystery from the very start of this story: a "
        "dual-stack device with a broken IPv6 path might still work fine over IPv4 - or vice versa."
    )
    guidance_panel.render_next_step("See how routing infrastructure itself needs to support this same dual-protocol reality.")


# --- Section 2: IPv6 Routing (conceptual) --------------------------------


def _render_ipv6_routing(instance_id: str) -> None:
    st.markdown("#### 🧭 IPv6 Routing")
    guidance_panel.render_task_intro(
        "Compare an IPv6 routing table entry against the IPv4 entries you already know well.",
        why="The underlying routing concepts from the Routing story transfer directly - only the address format changes.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**IPv4 routing table**")
        st.code("192.168.10.0/24 → eth0\n0.0.0.0/0 → 10.0.0.1", language=None)
    with col2:
        st.markdown("**IPv6 routing table**")
        st.code("2001:db8:acad:1::/64 → eth0\n::/0 → fe80::1", language=None)

    st.info("**Longest-prefix match** - the exact same rule from the Routing story - still applies to IPv6 routes. `::/0` is IPv6's default-route notation, the conceptual equivalent of IPv4's `0.0.0.0/0`.")
    st.caption("A router commonly needs separate routing table entries and separate routing protocol instances (or dual-stack-capable protocol configuration) for IPv4 and IPv6 - they aren't automatically unified into one table.")

    guidance_panel.render_next_step("See how DNS - which already returned both A and AAAA records in the DNS Workshop - fits into this dual-stack picture.")


# --- Section 3: IPv6 + DNS -----------------------------------------------


def _render_ipv6_dns(instance_id: str) -> None:
    st.markdown("#### 🌐 IPv6 + DNS")
    guidance_panel.render_task_intro(
        "Recall the AAAA record from the DNS Workshop, now in its full context.",
        why="This connects directly back to material you've already learned - not a new DNS concept.",
    )
    _mark_interacted(instance_id)

    st.code("www.example.com\n  A    → 93.184.216.34\n  AAAA → 2606:2800:220:1:248:1893:25c8:1946", language=None)
    st.info("A dual-stack client can receive **both** A and AAAA records for the same name - which one it actually uses to connect depends on the client's own address-selection behavior, not DNS itself.")
    st.caption("DNS simply returns whatever records exist - it doesn't decide which protocol version wins; that decision happens on the client side, which is exactly relevant to this story's opening mystery.")

    guidance_panel.render_next_step("See how firewall/ACL policy needs to account for this same dual-protocol reality.")


# --- Section 4: IPv6 + Firewall -----------------------------------------


def _render_ipv6_firewall(instance_id: str) -> None:
    st.markdown("#### 🛡️ IPv6 + Firewall")
    guidance_panel.render_task_intro(
        "Think through whether an IPv4-only firewall policy automatically protects IPv6 traffic too.",
        why="This is a genuinely common, real-world oversight in dual-stack deployments.",
    )
    _mark_interacted(instance_id)

    answer = st.radio("Does a firewall policy written only for IPv4 automatically also apply to IPv6 traffic?",
                       ["Yes, automatically", "No - IPv6 traffic needs its own explicit policy"], key=f"ipv6_dual_{instance_id}_fw", index=None)
    if answer and answer.startswith("No"):
        st.success("Correct.")
    elif answer:
        st.error("Not quite - see the explanation below.")

    st.warning("**Firewall/ACL rules commonly need explicit IPv6-specific policy** - an IPv4-only ruleset does not automatically protect or restrict IPv6 traffic on a dual-stack network. This is a genuinely common real-world security gap.")

    guidance_panel.render_next_step("Learn about the strategies that let IPv6-only and IPv4-only systems still communicate, when necessary.")


# --- Section 5: Transition Mechanisms ------------------------------------


def _render_transition_mechanisms(instance_id: str) -> None:
    st.markdown("#### 🌉 Transition Mechanisms")
    guidance_panel.render_task_intro(
        "Read through the strategies networks use during the (very long) transition to IPv6.",
        why="Dual stack, which you already learned, is only one of several approaches in active use.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Dual stack** (already covered) - run both protocols simultaneously; the dominant, preferred strategy where practical.")
    st.markdown("**Tunneling** - encapsulate IPv6 traffic to travel across an IPv4-only network segment (or vice versa).")
    st.markdown("**NAT64 / DNS64** - lets an IPv6-only client reach an IPv4-only destination, using DNS64 to synthesize an AAAA-shaped response and NAT64 to translate the actual traffic.")

    with st.expander("📖 Learn more: why not just switch everyone to IPv6 at once?"):
        st.caption("IPv6 adoption has been gradual for real operational reasons - equipment lifecycle, application readiness, staff training, and the practical difficulty of coordinating a global, simultaneous cutover. Transition mechanisms exist specifically to make gradual adoption workable rather than requiring an all-or-nothing switch.")

    guidance_panel.render_next_step("With every mechanism covered, return to this story's opening mystery and actually diagnose it.")


# --- Section 6: Mystery Resolution ----------------------------------------


def _render_mystery_resolution(instance_id: str) -> None:
    st.markdown("#### 🔎 Solving the Mystery")
    key = f"ipv6_dual_{instance_id}_mystery"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Test different combinations of conditions and see which ones actually explain the story's opening symptoms.",
            why="This uses the exact same diagnostic reasoning as every other troubleshooting section in this platform - just applied to dual-stack connectivity specifically.",
            look_for="That more than one genuinely different cause can produce a similar-looking symptom.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        slaac = st.toggle("Client received SLAAC configuration", value=True, key=f"{key}_slaac")
        route = st.toggle("IPv6 route to destination exists", value=True, key=f"{key}_route")
    with col2:
        dest_v6 = st.toggle("Destination has an IPv6 address", value=True, key=f"{key}_destv6")
        ipv4_ok = st.toggle("IPv4 itself is working", value=True, key=f"{key}_v4ok")

    result = diagnose_dual_stack(ipv4_ok, slaac, route, dest_v6)
    if result["cause"] is None:
        st.success(result["reason"])
    else:
        st.error(result["reason"])

    guidance_panel.render_explanation(
        "Notice how many genuinely different combinations can produce a similar symptom - \"can't "
        "reach the server.\" A missing SLAAC configuration, a missing IPv6 route, a destination that "
        "simply has no IPv6 address at all, and a masked IPv4 problem all look similar from the "
        "outside, but require completely different fixes."
    )
    guidance_panel.render_next_step("Take everything you've learned into a hands-on troubleshooting workflow.")


_SECTION_RENDERERS = {
    "dual_stack_concept": _render_dual_stack_concept,
    "ipv6_routing": _render_ipv6_routing,
    "ipv6_dns": _render_ipv6_dns,
    "ipv6_firewall": _render_ipv6_firewall,
    "transition_mechanisms": _render_transition_mechanisms,
    "mystery_resolution": _render_mystery_resolution,
}