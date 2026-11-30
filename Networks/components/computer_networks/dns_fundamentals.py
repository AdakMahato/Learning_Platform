"""DNS fundamentals: the opening mystery, name breakdown, distribution, and resolver roles.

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
from components.computer_networks.dns_model import parse_fqdn


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "opening_mystery")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown dns_fundamentals section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("dns_fund_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("dns_fund_instances", {})[instance_id] = True


# --- Section 1: Opening Mystery ------------------------------------------


def _render_opening_mystery(instance_id: str) -> None:
    st.markdown("#### 🌐 You Type a Website Name")
    guidance_panel.render_task_intro(
        "You open a browser, type www.example.com, and press Enter. Think about what the network actually needs before it can connect.",
        why="This exact question drives everything in this Workshop.",
        look_for="Which of the options below the network genuinely needs first.",
    )
    _mark_interacted(instance_id)

    st.code("Browser: www.example.com [Enter]", language=None)
    answer = st.radio("What does the network actually need before it can connect to the web server?", ["Domain name", "IP address", "MAC address", "VLAN ID"],
                       key=f"dns_fund_{instance_id}_mystery", index=None)
    if answer == "IP address":
        st.success("Correct.")
    elif answer:
        st.error("Not quite - see the explanation below.")

    guidance_panel.render_explanation(
        "**Your computer cannot send an Ethernet frame to a name.** It eventually needs an IP "
        "address. The application starts with a name; the network ultimately needs an IP "
        "destination. Something has to bridge that gap - that's exactly why DNS exists."
    )
    guidance_panel.render_next_step("Consider why we don't just skip names entirely and use IP addresses directly.")


# --- Section 2: Why Not Just IPs -------------------------------------


def _render_why_not_ips(instance_id: str) -> None:
    st.markdown("#### 🤔 Why Not Just Use IP Addresses?")
    guidance_panel.render_task_intro(
        "Compare remembering an IP address against remembering a name.",
        why="This motivates DNS's existence - but the real reasons go beyond simple convenience.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.code("93.184.216.34", language=None)
    with col2:
        st.code("www.example.com", language=None)
    st.markdown("**Which would you rather remember?**")

    guidance_panel.render_explanation(
        "Humans prefer meaningful names; networks need numeric addressing. DNS creates a naming "
        "layer between people/applications and IP addresses - but it's not *just* for human "
        "convenience. DNS also supports **service discovery**, **distributed administration**, "
        "**aliases**, **mail routing**, **infrastructure naming**, **load distribution**, and "
        "**delegation** - a name can stay stable even as the infrastructure behind it changes "
        "entirely."
    )
    guidance_panel.render_next_step("Break down exactly what a name like www.example.com is actually made of.")


# --- Section 3: Hostname, Domain, FQDN --------------------------------


def _render_hostname_domain_fqdn(instance_id: str) -> None:
    st.markdown("#### 🔤 Hostname, Domain, FQDN")
    key = f"dns_fund_{instance_id}_fqdn"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try breaking down a few different names yourself.",
            why="Every DNS concept for the rest of this Workshop builds on being able to parse a name correctly.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    name = st.text_input("Try a name", value="www.example.com", key=f"{key}_name")
    if name.strip():
        parts = parse_fqdn(name)
        st.code(f"Hostname:  {parts['hostname']}\nDomain:    {parts['domain']}\nFQDN:      {parts['fqdn']}", language=None)

    guidance_panel.render_explanation(
        "The **hostname** is the specific machine/service name (`www`). The **domain** is the "
        "broader namespace it belongs to (`example.com`). The **fully qualified domain name "
        "(FQDN)** is the complete, unambiguous name - including a trailing dot representing the "
        "DNS root, though you'll rarely need to type that dot yourself."
    )
    guidance_panel.render_next_step("See how this hierarchy of names maps to an actual hierarchy of DNS infrastructure.")


# --- Section 4: DNS Hierarchy -------------------------------------------


def _render_dns_hierarchy(instance_id: str) -> None:
    st.markdown("#### 🌳 The DNS Hierarchy")
    guidance_panel.render_task_intro(
        "Look at how www.example.com maps onto a hierarchy of DNS infrastructure.",
        why="This hierarchy is the actual structure the rest of this Workshop's resolution walkthrough follows.",
    )
    _mark_interacted(instance_id)

    st.code(".\n  ↓\ncom\n  ↓\nexample.com\n  ↓\nwww.example.com", language=None)
    st.markdown("**Root:** the top of the DNS hierarchy.")
    st.markdown("**TLD (Top-Level Domain):** examples include `.com`, `.org`, `.edu`.")
    st.markdown("**Domain:** `example.com`")
    st.markdown("**Host/name:** `www`")
    st.caption("Not every DNS name has exactly these semantic labels in every context - the hierarchy itself is the important idea.")

    guidance_panel.render_next_step("Think about why this hierarchy needs to be distributed across many organizations at all.")


# --- Section 5: DNS Is Distributed -----------------------------------


def _render_dns_distributed(instance_id: str) -> None:
    st.markdown("#### 🌍 DNS Is Distributed")
    guidance_panel.render_task_intro(
        "Think through whether one computer could realistically store every domain name on Earth.",
        why="The answer explains why DNS's architecture looks the way it does.",
    )
    _mark_interacted(instance_id)

    answer = st.radio("Could one computer store every domain name on Earth?", ["Yes, with enough storage", "No - it needs to be distributed"], key=f"dns_fund_{instance_id}_distributed", index=None)
    if answer and answer.startswith("No"):
        st.success("Correct.")
    elif answer:
        st.error("Even with unlimited storage, a single point serving every DNS query worldwide would be impractical and fragile - see below.")

    st.code("Root\n  ↓\nTLD\n  ↓\nDomain's authoritative servers", language=None)
    guidance_panel.render_explanation(
        "DNS uses **delegation**: different organizations control different parts of the "
        "hierarchy. Root operators don't manage `.com`; `.com`'s registry doesn't manage "
        "`example.com`'s actual records. This **distributed administration** is what makes DNS "
        "scale to a global namespace without any single point controlling (or being responsible for) everything."
    )
    guidance_panel.render_next_step("Meet the three server roles that make up this hierarchy, one at a time.")


# --- Section 6: Root, TLD, Authoritative Roles --------------------------


def _render_server_roles(instance_id: str) -> None:
    st.markdown("#### 🏛️ Root, TLD, and Authoritative Servers")
    key = f"dns_fund_{instance_id}_roles"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Click each role below to see what it's actually responsible for.",
            why="Each of these roles answers a genuinely different question in the resolution process.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    roles = {
        "Root": "Provides referrals to the appropriate TLD infrastructure - it does not store every final website IP address itself.",
        "TLD": "Responsible for information about domains under one top-level domain (like .com). Refers the resolver to the authoritative servers for a specific domain - it doesn't necessarily hold the final A/AAAA record either.",
        "Authoritative": "Holds the actual, source-of-truth DNS records for a specific zone - this is where the real answer ultimately comes from.",
    }
    choice = st.radio("Select a role", list(roles.keys()), key=f"{key}_choice", horizontal=True)
    st.info(roles[choice])

    guidance_panel.render_next_step("Meet the service that actually does this hierarchy-walking on your behalf.")


# --- Section 7: Recursive Resolver ------------------------------------


def _render_recursive_resolver(instance_id: str) -> None:
    st.markdown("#### 🧭 Recursive Resolver")
    guidance_panel.render_task_intro(
        "Read through what a recursive resolver actually does for a client.",
        why="Understanding this role is what makes the full resolution animation, coming up next, make sense.",
    )
    _mark_interacted(instance_id)

    st.code("Client\n  ↓\nRecursive Resolver\n  ↓\nRoot → TLD → Authoritative\n  ↓\nRecursive Resolver\n  ↓\nClient", language=None)
    st.info("The client typically asks a **configured recursive resolver** to find the answer - an ISP resolver, an enterprise resolver, a public resolver, or a local network resolver.")
    st.warning("The client usually does **not** contact root/TLD/authoritative servers directly during ordinary application resolution - the recursive resolver does that work on the client's behalf.")

    guidance_panel.render_next_step("See the precise distinction between how the client talks to its resolver, versus how the resolver talks to everyone else.")


_SECTION_RENDERERS = {
    "opening_mystery": _render_opening_mystery,
    "why_not_ips": _render_why_not_ips,
    "hostname_domain_fqdn": _render_hostname_domain_fqdn,
    "dns_hierarchy": _render_dns_hierarchy,
    "dns_distributed": _render_dns_distributed,
    "server_roles": _render_server_roles,
    "recursive_resolver": _render_recursive_resolver,
}