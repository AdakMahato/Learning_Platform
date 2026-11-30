"""DNS packet anatomy, flags, TTL arithmetic, and cache staleness.

    Workshop / Sandbox
          v
    components.computer_networks.dns_model + components.packet_inspector
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, packet_inspector
from components.computer_networks.dns_model import is_cache_valid, ttl_remaining


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "message_anatomy")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown dns_packet_transport section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("dns_packet_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("dns_packet_instances", {})[instance_id] = True


# --- Section 1: DNS Message Anatomy --------------------------------------


def _render_message_anatomy(instance_id: str) -> None:
    st.markdown("#### 📦 DNS Message Anatomy")
    guidance_panel.render_task_intro(
        "Inspect a real DNS message's structure, section by section.",
        why="This is what a DNS query/response actually looks like underneath the visual resolution walkthroughs you've been using.",
    )
    _mark_interacted(instance_id)

    p = packet_inspector.Packet(label="DNS query/response - educational representation")
    p.set_field("Header", "transaction_id", "0x1a2b", explanation="Matches a response to its query.")
    p.set_field("Header", "qdcount", "1", explanation="Question count.")
    p.set_field("Header", "ancount", "1", explanation="Answer record count.")
    p.set_field("Header", "nscount", "0", explanation="Authority record count.")
    p.set_field("Header", "arcount", "1", explanation="Additional record count.")
    p.set_field("Question", "name", "www.example.com", explanation="What's being asked about.")
    p.set_field("Question", "type", "A", explanation="What kind of record is requested.")
    p.set_field("Answer", "value", "93.184.216.34", explanation="The actual returned record data.")
    packet_inspector.render(p, key_prefix=f"dns_packet_{instance_id}_anatomy")

    st.caption("Question, Answer, Authority, and Additional are the message's four sections - not every response populates all of them.")
    guidance_panel.render_next_step("Learn what the header's flag bits actually signal.")


# --- Section 2: DNS Flags ------------------------------------------------


def _render_dns_flags(instance_id: str) -> None:
    st.markdown("#### 🚩 DNS Flags")
    key = f"dns_packet_{instance_id}_flags"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Click each flag to see what it actually signals.",
            why="These small bits carry real meaning about how a query/response should be handled.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    flags = {
        "QR": "Query/Response - distinguishes whether this message is a question or an answer.",
        "RD": "Recursion Desired - the client is asking the resolver to do the full hierarchy-walk on its behalf.",
        "RA": "Recursion Available - the resolver confirms it's willing/able to do recursive resolution.",
        "AA": "Authoritative Answer - this response comes directly from a server authoritative for the zone, not a cache.",
        "TC": "Truncated - the response was too large to fit and was cut short (a signal to retry over TCP).",
    }
    choice = st.radio("Select a flag", list(flags.keys()), key=f"{key}_choice", horizontal=True)
    st.info(f"**{choice}:** {flags[choice]}")

    guidance_panel.render_next_step("Put a number on how long a cached DNS answer can actually be reused.")


# --- Section 3: TTL Numerical Interactive --------------------------------


def _render_ttl_interactive(instance_id: str) -> None:
    st.markdown("#### ⏱️ TTL, With Real Numbers")
    key = f"dns_packet_{instance_id}_ttl"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different TTL and elapsed-time combinations and watch the remaining cache validity calculated live.",
            why="This is the exact arithmetic behind every 'is this cached answer still good?' question.",
            look_for="What happens once elapsed time exceeds the TTL itself.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        ttl = st.select_slider("TTL (seconds)", options=[30, 300, 3600, 86400], value=300, key=f"{key}_ttl")
    with col2:
        elapsed = st.slider("Time elapsed (seconds)", 0, 3600, 250, key=f"{key}_elapsed")

    remaining = ttl_remaining(ttl, elapsed)
    valid = is_cache_valid(ttl, elapsed)
    st.code(f"TTL: {ttl}\nElapsed: {elapsed}\n\nRemaining = max(0, {ttl} - {elapsed}) = {remaining} seconds", language=None)
    st.success(f"Cache entry still valid - {remaining}s remaining.") if valid else st.error("Cache entry has expired - a fresh resolution is required.")

    guidance_panel.render_explanation(
        "**Short TTL** means more frequent re-resolution - changes propagate faster, but at the cost "
        "of more DNS traffic and slightly higher latency per lookup. **Long TTL** means longer "
        "caching and less traffic, but slower propagation of changes. This is a real trade-off "
        "network operators actually make, not an arbitrary setting."
    )
    guidance_panel.render_next_step("See exactly what a real-world 'my DNS change didn't take effect immediately' incident actually looks like.")


# --- Section 4: Why Didn't My DNS Change Take Effect? ---------------------


def _render_stale_cache_scenario(instance_id: str) -> None:
    st.markdown("#### 🕐 \"Why Didn't My DNS Change Take Effect Immediately?\"")
    key = f"dns_packet_{instance_id}_stale"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Watch a resolver keep serving an old cached answer even after the authoritative record has already changed.",
            why="This is one of the most common real-world DNS confusions - understanding it prevents a lot of unnecessary troubleshooting panic.",
            look_for="Exactly when the resolver would actually pick up the new value.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.code("Authoritative record changes:\n  93.184.216.34  →  93.184.216.50\n\nTTL: 300 seconds", language=None)
    elapsed = st.slider("Time since the change (seconds)", 0, 400, 100, key=f"{key}_elapsed")
    valid = is_cache_valid(300, elapsed)
    if valid:
        st.warning(f"At {elapsed}s: resolver still returns the OLD cached answer (93.184.216.34) - {ttl_remaining(300, elapsed)}s of validity remain.")
    else:
        st.success(f"At {elapsed}s: the cache entry has expired - a fresh lookup now returns the NEW answer (93.184.216.50).")

    guidance_panel.render_explanation(
        "The authoritative data changed immediately - but cached data may remain valid, and "
        "therefore still returned, until its TTL permits a refresh. Not every user's resolver "
        "expires its cache at exactly the same instant, either, since each one may have cached the "
        "old answer at a slightly different time."
    )
    guidance_panel.render_next_step("With TTL and caching fully concrete, learn which record type identifies IPv6 addresses specifically.")


# --- Section 5: A vs AAAA (IPv6 bridge) -----------------------------------


def _render_a_vs_aaaa(instance_id: str) -> None:
    st.markdown("#### 🔢 A vs. AAAA")
    guidance_panel.render_task_intro(
        "Compare these two address record types directly.",
        why="This connects DNS directly to IPv6, a topic you'll see again in a future learning experience.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.code("A record\n93.184.216.34", language=None)
        st.caption("Maps a name to an IPv4 address.")
    with col2:
        st.code("AAAA record\n2606:2800:220:1:248:1893:25c8:1946", language=None)
        st.caption("Maps a name to an IPv6 address.")
    st.warning("An AAAA record is not \"four times an A record\" in any technical sense - the name is just a mnemonic (IPv6 addresses are four times as long in bits as IPv4), not a mathematical relationship.")

    guidance_panel.render_next_step("With records, transport, and caching all covered, learn about DNS's approach to trust and authenticity.")


_SECTION_RENDERERS = {
    "message_anatomy": _render_message_anatomy,
    "dns_flags": _render_dns_flags,
    "ttl_interactive": _render_ttl_interactive,
    "stale_cache_scenario": _render_stale_cache_scenario,
    "a_vs_aaaa": _render_a_vs_aaaa,
}