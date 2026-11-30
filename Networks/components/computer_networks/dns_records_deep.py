"""DNS records in depth: CNAME chains, NS, MX priority, TXT, PTR/reverse DNS, SOA, zones.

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
from components.computer_networks.dns_model import mx_priority_winner, reverse_dns_name


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "cname_chain")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown dns_records_deep section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("dns_records_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("dns_records_instances", {})[instance_id] = True


# --- Section 1: CNAME Resolution Chain --------------------------------


def _render_cname_chain(instance_id: str) -> None:
    st.markdown("#### 🔗 CNAME Resolution Chain")
    guidance_panel.render_task_intro(
        "Follow the resolver as it chases a CNAME alias to find the actual address record.",
        why="A CNAME never stores an IP address directly - understanding what it actually does prevents a common misconception.",
        look_for="That two separate lookups are actually happening here, chained together.",
    )
    _mark_interacted(instance_id)

    st.code("www.example.com\n  CNAME → edge.example.net\n\nedge.example.net\n  A → 93.184.216.34", language=None)
    st.info("**CNAME:** creates an alias from one DNS name to another canonical name - it points to a *name*, not an IP address.")

    guidance_panel.render_explanation(
        "The resolver first learns `www.example.com` is really just an alias for `edge.example.net` "
        "- then it has to resolve *that* name to actually get an address. CNAME doesn't shortcut this "
        "process; it adds a step where the resolver follows the alias to obtain the final address record."
    )
    guidance_panel.render_next_step("Learn the record type that identifies which servers are authoritative for a zone in the first place.")


# --- Section 2: NS Records -----------------------------------------


def _render_ns_records(instance_id: str) -> None:
    st.markdown("#### 🗂️ NS Records")
    guidance_panel.render_task_intro(
        "Read through what an NS record actually identifies.",
        why="This connects directly back to the delegation hierarchy from earlier in this Workshop.",
    )
    _mark_interacted(instance_id)

    st.code("example.com\n  NS → ns1.example-dns.com\n  NS → ns2.example-dns.com", language=None)
    st.info("**NS record:** identifies the authoritative name servers for a zone.")
    st.caption("These are exactly the servers a TLD server refers a resolver toward, as part of the delegation hierarchy you saw earlier.")

    guidance_panel.render_next_step("Learn the record type responsible for routing email to a domain.")


# --- Section 3: MX Records and Priority --------------------------------


def _render_mx_records(instance_id: str) -> None:
    st.markdown("#### 📧 MX Records and Priority")
    key = f"dns_records_{instance_id}_mx"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Compare two MX records with different preference values and determine which is actually preferred.",
            why="MX priority is a common source of confusion - worth confirming your intuition against the real rule.",
            look_for="Whether the lower or higher number actually wins.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    records = [{"preference": 10, "host": "mail.example.com"}, {"preference": 20, "host": "backup-mail.example.com"}]
    st.table({"Preference": [r["preference"] for r in records], "Mail server": [r["host"] for r in records]})

    answer = st.radio("Which mail server is preferred?", ["mail.example.com (preference 10)", "backup-mail.example.com (preference 20)"],
                       key=f"{key}_answer", index=None)
    winner = mx_priority_winner(records)
    if answer and answer.startswith(winner["host"]):
        st.success(f"Correct - {winner['host']} (lower preference value wins).")
    elif answer:
        st.error(f"Actually {winner['host']} - lower preference value is preferred, not higher.")

    guidance_panel.render_explanation(
        "**MX records identify the mail servers for a domain**, each with a preference number. "
        "**Lower preference values are preferred** in standard MX semantics - explicitly the "
        "opposite of \"higher number = higher priority,\" a genuinely common point of confusion."
    )
    guidance_panel.render_next_step("Learn a record type with a much more flexible purpose: TXT.")


# --- Section 4: TXT Records ---------------------------------------------


def _render_txt_records(instance_id: str) -> None:
    st.markdown("#### 📝 TXT Records")
    guidance_panel.render_task_intro(
        "Read through what TXT records are actually used for.",
        why="Unlike A, MX, or NS, TXT doesn't have one single fixed purpose.",
    )
    _mark_interacted(instance_id)

    st.code("example.com\n  TXT → \"v=spf1 include:_spf.example.com ~all\"", language=None)
    st.info("**TXT records** can store arbitrary text associated with DNS names.")
    st.markdown("Common uses: **domain ownership verification**, **SPF-related email policy publishing**, and various other **verification/policy purposes** - not one single fixed use.")

    guidance_panel.render_next_step("Learn how DNS works in the reverse direction: IP address to name.")


# --- Section 5: PTR / Reverse DNS Workshop ------------------------------


def _render_ptr_reverse_dns(instance_id: str) -> None:
    st.markdown("#### 🔄 PTR / Reverse DNS")
    key = f"dns_records_{instance_id}_ptr"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try converting an IP address into the reverse-DNS name DNS actually queries for it.",
            why="Reverse DNS answers 'what name goes with this IP?' - the opposite direction from everything else in this Workshop.",
            look_for="How the IPv4 octets get reversed before the in-addr.arpa suffix is added.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Forward:** Name → IP  •  **Reverse:** IP → Name")
    ip = st.text_input("Try an IPv4 address", value="192.0.2.25", key=f"{key}_ip")
    if ip.strip():
        try:
            reverse_name = reverse_dns_name(ip.strip())
            st.code(f"{ip}\n  ↓\n{reverse_name}\n  ↓ PTR\nserver.example.com", language=None)
        except (ValueError, IndexError):
            st.error("Enter a valid IPv4 address.")

    guidance_panel.render_explanation(
        "**PTR records** map an IP address back to a name, using a special reverse-DNS zone: the "
        "octets are reversed and `in-addr.arpa` is appended. IPv6 reverse DNS uses the equivalent "
        "`ip6.arpa` zone conceptually - the full notation is considerably longer and isn't required "
        "to memorize here."
    )
    guidance_panel.render_next_step("Learn about SOA - the record describing a zone's own administrative details.")


# --- Section 6: SOA -----------------------------------------------------


def _render_soa(instance_id: str) -> None:
    st.markdown("#### 📋 SOA — Start of Authority")
    guidance_panel.render_task_intro(
        "Read through this optional, more advanced record type.",
        why="Not needed for the core Workshop, but useful context for understanding zone administration.",
    )
    _mark_interacted(instance_id)

    with st.expander("📖 Learn more: SOA fields"):
        st.markdown("- **Primary/authoritative server** - the main authoritative source for the zone.")
        st.markdown("- **Serial** - a version number, incremented when the zone changes.")
        st.markdown("- **Refresh** - how often secondary servers should check for updates.")
        st.markdown("- **Retry** - how long to wait before retrying after a failed refresh.")
        st.markdown("- **Expire** - how long a secondary can keep serving stale data before giving up.")
        st.markdown("- **Negative caching TTL** - how long a negative answer (like NXDOMAIN) can be cached.")

    guidance_panel.render_next_step("Learn how all these record types come together into one administratively managed unit: a zone.")


# --- Section 7: DNS Zones ------------------------------------------------


def _render_dns_zones(instance_id: str) -> None:
    st.markdown("#### 🗺️ DNS Zones")
    guidance_panel.render_task_intro(
        "See every record type you've learned about, grouped together as one zone.",
        why="This ties every record type in this section into one coherent administrative unit.",
    )
    _mark_interacted(instance_id)

    st.code("example.com zone:\n\n  A     → 93.184.216.34\n  AAAA  → 2606:2800:220:1:248:1893:25c8:1946\n  CNAME (www) → example.com\n  MX    → 10 mail.example.com\n  NS    → ns1.example-dns.com\n  TXT   → \"v=spf1 ...\"\n  SOA   → (zone administration details)", language=None)
    st.info("**A DNS zone** is an administratively managed portion of the DNS namespace.")
    st.caption("A domain and a DNS zone are related but not always identical in administrative structure - not exact synonyms.")

    guidance_panel.render_next_step("Compare authoritative and recursive service directly, since you now understand what each one actually manages.")


# --- Section 8: Multiple A/AAAA Records ---------------------------------


def _render_multiple_records(instance_id: str) -> None:
    st.markdown("#### 🔀 Multiple A/AAAA Records")
    guidance_panel.render_task_intro(
        "See a domain with several address records at once.",
        why="A single name resolving to multiple addresses is common in real infrastructure - worth understanding what it's for.",
    )
    _mark_interacted(instance_id)

    st.table({"Type": ["A", "A", "AAAA"], "Value": ["192.0.2.10", "192.0.2.11", "2001:db8::10"]})

    guidance_panel.render_explanation(
        "DNS can return multiple addresses for one name - used for **redundancy**, **load "
        "distribution**, and supporting both **IPv4 and IPv6** clients simultaneously. DNS alone "
        "doesn't guarantee sophisticated load balancing on its own - it provides the addressing "
        "building block that other infrastructure builds on top of."
    )
    guidance_panel.render_next_step("With records covered in depth, return to the full resolution animation and watch every piece work together.")


_SECTION_RENDERERS = {
    "cname_chain": _render_cname_chain,
    "ns_records": _render_ns_records,
    "mx_records": _render_mx_records,
    "txt_records": _render_txt_records,
    "ptr_reverse_dns": _render_ptr_reverse_dns,
    "soa": _render_soa,
    "dns_zones": _render_dns_zones,
    "multiple_records": _render_multiple_records,
}