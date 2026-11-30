"""DNS failure modes and integration: authoritative vs recursive, NXDOMAIN/SERVFAIL/timeout,
DNS vs IP connectivity, and DHCP/NAT/firewall relationships.

    Workshop / Sandbox
          v
    components.computer_networks.dns_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.dns_model import classify_dns_response, diagnose_connectivity_layer


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "authoritative_vs_recursive")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown dns_failures section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("dns_fail_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("dns_fail_instances", {})[instance_id] = True


# --- Section 1: Authoritative vs. Recursive -----------------------------


def _render_authoritative_vs_recursive(instance_id: str) -> None:
    st.markdown("#### ⚖️ Authoritative vs. Recursive")
    guidance_panel.render_task_intro(
        "Compare these two service roles directly, now that you understand what each actually manages.",
        why="Confusing these two roles is a common source of DNS misunderstanding.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Recursive resolver**")
        st.caption("\"Find the answer for the client.\"")
        st.markdown("- Does the hierarchy-walking work")
        st.markdown("- Caches answers")
        st.markdown("- Talks to root/TLD/authoritative servers")
    with col2:
        st.markdown("**Authoritative server**")
        st.caption("\"Provide authoritative information for the zone.\"")
        st.markdown("- Holds the actual, source-of-truth records")
        st.markdown("- Doesn't cache other zones' data")
        st.markdown("- Is *asked by* recursive resolvers")

    guidance_panel.render_next_step("Learn to distinguish the different ways a DNS query can actually fail.")


# --- Section 2: NXDOMAIN vs. SERVFAIL vs. Timeout ------------------------


def _render_failure_types(instance_id: str) -> None:
    st.markdown("#### 🚫 NXDOMAIN vs. SERVFAIL vs. Timeout")
    key = f"dns_fail_{instance_id}_types"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Classify three different failure conditions using the actual decision logic.",
            why="These three outcomes look similar to a beginner but mean genuinely different things.",
            look_for="That each condition maps to exactly one distinct classification.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    scenarios = [
        {"label": "The domain genuinely doesn't exist", "record_exists": False, "resolver_reachable": True, "upstream_failure": False},
        {"label": "The resolver can't be reached at all", "record_exists": True, "resolver_reachable": False, "upstream_failure": False},
        {"label": "The resolver is reachable, but resolution fails upstream", "record_exists": True, "resolver_reachable": True, "upstream_failure": True},
    ]
    for s in scenarios:
        result = classify_dns_response(s["record_exists"], s["resolver_reachable"], s["upstream_failure"])
        st.markdown(f"**{s['label']}** → `{result.upper()}`")

    st.info("**NXDOMAIN:** the queried domain name does not exist according to authoritative DNS information.")
    st.info("**SERVFAIL:** the resolver failed to complete resolution successfully - upstream failure, validation failure, timeout/communication problems, or DNSSEC failure are all possible causes; it doesn't mean one specific thing.")
    st.info("**Timeout:** no response arrives at all - often because the resolver itself is unreachable.")

    guidance_panel.render_next_step("Learn one of the most important troubleshooting distinctions: DNS failure vs. general connectivity failure.")


# --- Section 3: DNS vs. IP Connectivity ----------------------------------


def _render_dns_vs_connectivity(instance_id: str) -> None:
    st.markdown("#### 🔍 DNS vs. IP Connectivity")
    key = f"dns_fail_{instance_id}_layers"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Diagnose three different combinations of DNS/connectivity/service status.",
            why="This is one of the most important real-world troubleshooting skills this Workshop teaches.",
            look_for="That each combination points to a genuinely different layer being the actual problem.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    cases = [
        {"label": "DNS fails, but pinging a known IP directly works", "dns_works": False, "ip_reachable": True, "service_port_open": True},
        {"label": "DNS works, but pinging a known IP fails", "dns_works": True, "ip_reachable": False, "service_port_open": True},
        {"label": "DNS works, IP is reachable, but TCP/443 is blocked", "dns_works": True, "ip_reachable": True, "service_port_open": False},
    ]
    for c in cases:
        result = diagnose_connectivity_layer(c["dns_works"], c["ip_reachable"], c["service_port_open"])
        st.markdown(f"**{c['label']}**")
        st.error(f"→ Problem layer: {result['layer']} - {result['reason']}") if result["layer"] else st.success(result["reason"])

    guidance_panel.render_explanation(
        "Network connectivity can work while name resolution is broken, DNS can be fine while "
        "network connectivity is broken, and DNS *and* connectivity can both work while a firewall "
        "or service still blocks the actual application traffic. These are genuinely separate "
        "layers - exactly the same diagnostic reasoning from the firewall and CLI diagnostics you've "
        "already learned, now applied specifically to DNS."
    )
    guidance_panel.render_next_step("See exactly how DNS connects to DHCP - a service that configures which resolver a client even uses.")


# --- Section 4: DNS + DHCP -------------------------------------------


def _render_dns_dhcp(instance_id: str) -> None:
    st.markdown("#### 📡 DNS + DHCP")
    guidance_panel.render_task_intro(
        "Connect DNS back to the DHCP Puzzle you already completed.",
        why="DHCP is exactly how a client normally learns which DNS resolver to actually use.",
    )
    _mark_interacted(instance_id)

    st.code("DHCP provides:\n  IP address\n  Subnet mask\n  Default gateway\n  DNS server → 192.168.1.1\n\nClient → configured DNS resolver (192.168.1.1)", language=None)
    st.warning("DHCP **provides DNS configuration information** - it doesn't \"provide DNS\" itself. DHCP and DNS remain separate protocols/services, each doing a genuinely different job.")

    guidance_panel.render_next_step("See how DNS resolution relates to the NAT translation you already learned.")


# --- Section 5: DNS + NAT -------------------------------------------


def _render_dns_nat(instance_id: str) -> None:
    st.markdown("#### 🔀 DNS + NAT")
    guidance_panel.render_task_intro(
        "Trace the order DNS resolution and NAT translation actually happen in.",
        why="DNS resolution typically completes before NAT gets involved at all.",
    )
    _mark_interacted(instance_id)

    st.code("Client asks resolver: www.example.com\n  ↓\nGets: 93.184.216.34\n  ↓\nClient connects to: 93.184.216.34:443\n  ↓\n(NAT may translate THIS connection)", language=None)
    st.warning("**DNS does not perform NAT.** Resolution happens first, entirely independently - NAT only becomes relevant once the client actually starts a connection to the resolved address.")

    guidance_panel.render_next_step("Learn how firewalls can affect DNS traffic itself, not just the connections DNS helps you reach.")


# --- Section 6: DNS + Firewall / Transport --------------------------------


def _render_dns_firewall_transport(instance_id: str) -> None:
    st.markdown("#### 🛡️ DNS + Firewall, and DNS Transport")
    guidance_panel.render_task_intro(
        "Read through how firewalls interact with DNS traffic, and which transport protocols DNS actually uses.",
        why="Blocked DNS traffic looks like a DNS failure but is actually a firewall problem - the same layer-separation lesson as before, applied here specifically.",
    )
    _mark_interacted(instance_id)

    st.markdown("**DNS transport:**")
    st.markdown("- **UDP port 53** - commonly used for standard queries.")
    st.markdown("- **TCP port 53** - used for larger responses, zone transfers, and other fallback/protocol requirements.")
    st.warning("**DNS does not always use UDP.** Assuming it does can lead to misdiagnosing a legitimate TCP/53 DNS exchange as unrelated traffic.")

    st.code("DNS query (UDP/53)\n  ↓\nFirewall\n  ↓\nResolver", language=None)
    st.info("A firewall rule blocking UDP/53 (or TCP/53) would make DNS resolution fail entirely - looking, from the client's perspective, like a DNS problem, even though the actual cause is a firewall policy.")

    guidance_panel.render_next_step("With every core failure mode covered, look at the message format DNS actually uses to communicate.")


_SECTION_RENDERERS = {
    "authoritative_vs_recursive": _render_authoritative_vs_recursive,
    "failure_types": _render_failure_types,
    "dns_vs_connectivity": _render_dns_vs_connectivity,
    "dns_dhcp": _render_dns_dhcp,
    "dns_nat": _render_dns_nat,
    "dns_firewall_transport": _render_dns_firewall_transport,
}