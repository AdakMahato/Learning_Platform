"""Educational DNS resolution explorer.

A stateful, step-by-step walkthrough of resolving a domain name through the
DNS hierarchy, following the same architecture as components.computer_networks.arp_simulator
and components.computer_networks.icmp_simulator:

    Mission / Sandbox
          v
    DNS explorer (this module) - owns step state, cache, and a simulated clock
          v
    Packet (components.packet_inspector) - message field state, not owned here
          v
    Packet Inspector - the only Streamlit-aware rendering shared with the
    other protocol simulators

Unlike ARP and ICMP, this component does NOT reuse components.computer_networks.network_graph:
the DNS hierarchy (client -> recursive resolver -> root -> TLD ->
authoritative) is a logical role hierarchy, not the physical LAN topology
those simulators model, so it gets its own small hierarchy visualization
instead of forcing it onto NetworkModel/NetworkX.

This is an educational abstraction of DNS, not a real resolver:
- Every domain/record comes from a small built-in sample zone (or a
  caller-supplied override) - nothing here performs a real DNS query.
- Only a single illustrative query/response exchange is stepped through.
- TTL countdown is simulated via a manual "advance time" control, not real
  waiting.
- Referrals, negative caching, DNSSEC, and the full DNS message format are
  intentionally simplified.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import packet_inspector

RECORD_TYPES: tuple[str, ...] = ("A", "AAAA", "CNAME", "MX", "NS")

# Which response field holds the record's value, per type - kept distinct
# because "Address" is only correct terminology for A/AAAA records.
RECORD_TYPE_FIELD_NAME: dict[str, str] = {
    "A": "address",
    "AAAA": "address",
    "CNAME": "canonical_name",
    "MX": "mail_exchange",
    "NS": "name_server",
}

DEFAULT_TTL = 300

# A small built-in sample zone. Educationally consistent, not real-time data.
SAMPLE_ZONE: dict[str, dict[str, list[str]]] = {
    "example.com": {
        "A": ["93.184.216.34"],
        "AAAA": ["2606:2800:220:1:248:1893:25c8:1946"],
        "MX": ["mail.example.com"],
        "NS": ["a.iana-servers.net", "b.iana-servers.net"],
    },
    "www.example.com": {
        "CNAME": ["example.com"],
    },
}

SIMULATE_MODES: tuple[str, ...] = (
    "Normal",
    "Resolver unavailable",
    "Authoritative server unavailable",
    "Force domain not found",
)

# The step sequence for a lookup that isn't a cache hit. "idle" is the
# pre-start state and isn't part of this list - see STEP_LABELS for its
# display text. For an NXDOMAIN outcome, _advance/_go_back skip
# "cache_updated" (there's nothing positive to cache).
STEPS: tuple[str, ...] = (
    "query_created",
    "cache_checked",
    "resolver_query",
    "root_query",
    "tld_query",
    "authoritative_query",
    "response_received",
    "cache_updated",
    "complete",
)

STEP_LABELS: dict[str, str] = {
    "idle": "Not started",
    "query_created": "Create query",
    "cache_checked": "Check local cache",
    "resolver_query": "Query recursive resolver",
    "root_query": "Query root server",
    "tld_query": "Query TLD server",
    "authoritative_query": "Query authoritative server",
    "response_received": "Response received",
    "cache_updated": "Cache updated",
    "complete": "Resolution complete",
}

STEP_EXPLANATIONS: dict[str, str] = {
    "query_created": "The client builds a DNS query asking for this name's record.",
    "cache_checked": "Before going anywhere on the network, the resolver checks whether it already has a valid cached answer.",
    "resolver_query": "The client asks its configured recursive resolver to find the answer on its behalf.",
    "root_query": "The resolver asks a root server. Root doesn't know the answer, but points toward the right top-level domain (TLD) server.",
    "tld_query": "The resolver asks the TLD server, which points toward this domain's authoritative server.",
    "authoritative_query": "The resolver asks the authoritative server - the one that actually holds this domain's records.",
    "response_received": "The authoritative server's answer travels back to the resolver.",
    "cache_updated": "The resolver caches the answer for the record's TTL, so it doesn't repeat this process for a while.",
    "complete": "The resolver returns the answer to the client - resolution is complete.",
}

# Mode-specific explanatory text overrides for the hierarchy-walking steps,
# so "Recursive" vs "Iterative" changes what the student reads, not just a
# label - see components.computer_networks.dns_explorer's module docstring for scope.
_MODE_STEP_EXPLANATIONS: dict[str, dict[str, str]] = {
    "Recursive": {
        "resolver_query": "In recursive mode, the client simply asks its resolver to \"figure it out\" and waits for one final answer - the resolver handles the entire hierarchy walk itself.",
        "root_query": "The resolver (not the client) queries the root server on the client's behalf.",
        "tld_query": "The resolver queries the TLD server, still without involving the client at all.",
        "authoritative_query": "The resolver queries the authoritative server directly and gets the real answer.",
    },
    "Iterative": {
        "resolver_query": "In iterative mode, the resolver makes a series of individual queries, following each server's referral to the next - rather than being handed one final answer.",
        "root_query": "The root server doesn't know the answer, but returns a referral: \"ask the TLD server for this extension.\"",
        "tld_query": "The TLD server also doesn't know the final answer, but refers the resolver onward: \"ask this authoritative server.\"",
        "authoritative_query": "The authoritative server is the first one that actually holds this domain's records, so it returns the real answer - not another referral.",
    },
}

_LEARNING_QUESTIONS: dict[str, str] = {
    "cache_checked": "🤔 What would happen if this domain were already in the cache?",
    "root_query": "🤔 Why don't we contact the authoritative server every time, instead of going through root and TLD first?",
    "cache_updated": "🤔 Why does TTL matter here?",
}

HIERARCHY_STAGES: tuple[tuple[str, str, str], ...] = (
    ("client", "💻", "Client"),
    ("resolver", "🧭", "Recursive Resolver"),
    ("root", "🌐", "Root"),
    ("tld", "🏷️", "TLD"),
    ("authoritative", "📖", "Authoritative DNS"),
)

_STEP_TO_ACTIVE_STAGE: dict[str, str] = {
    "query_created": "client",
    "cache_checked": "client",
    "resolver_query": "resolver",
    "root_query": "root",
    "tld_query": "tld",
    "authoritative_query": "authoritative",
    "response_received": "authoritative",
    "cache_updated": "resolver",
    "complete": "client",
}


# --- Simulation state (pure logic, no Streamlit) --------------------------


def _get_sim_state(instance_id: str, domain: str, record_type: str) -> dict[str, Any]:
    """Return this DNS explorer instance's session-state slice.

    Resets to idle if the domain/record type no longer match what's stored
    (e.g. the student edited the domain or switched record type).
    """
    all_instances = st.session_state.setdefault("dns_sim_instances", {})
    state = all_instances.get(instance_id)
    if state is None or state["domain"] != domain or state["record_type"] != record_type:
        state = {"step": "idle", "domain": domain, "record_type": record_type, "outcome": None}
        all_instances[instance_id] = state
    return state


def _get_cache(instance_id: str) -> dict[str, dict[str, Any]]:
    """Return this instance's DNS cache: {"domain|TYPE": {"value", "ttl", "cached_at"}}."""
    all_caches = st.session_state.setdefault("dns_caches", {})
    return all_caches.setdefault(instance_id, {})


def _get_clock(instance_id: str) -> int:
    """Return this instance's simulated clock (seconds), used for TTL countdown."""
    clocks = st.session_state.setdefault("dns_clocks", {})
    return clocks.setdefault(instance_id, 0)


def _advance_clock(instance_id: str, seconds: int) -> None:
    clocks = st.session_state.setdefault("dns_clocks", {})
    clocks[instance_id] = clocks.get(instance_id, 0) + seconds


def _resolve_zone_record(
    domain: str, record_type: str, custom_records: dict[str, Any] | None
) -> list[str] | None:
    """Look up a domain/record_type in the sample zone (or a config override).

    Returns None if the domain or that record type isn't found - the
    simulated equivalent of NXDOMAIN/NODATA in this abstraction.
    """
    zone = custom_records if custom_records else SAMPLE_ZONE
    domain_records = zone.get(domain)
    if not domain_records:
        return None
    return domain_records.get(record_type)


def _start(
    sim: dict[str, Any], cache: dict[str, Any], clock: int,
    domain: str, record_type: str, custom_records: dict[str, Any] | None, simulate_mode: str,
) -> None:
    """Decide this lookup's outcome and enter the first step.

    The outcome is frozen here, mirroring arp_simulator/icmp_simulator: a
    resolution in flight isn't retroactively changed by a later cache clear
    or mode change.
    """
    key = f"{domain}|{record_type}"
    entry = cache.get(key)
    if entry is not None:
        remaining = entry["ttl"] - (clock - entry["cached_at"])
        if remaining > 0:
            sim["outcome"] = "cache_hit"
            sim["step"] = "complete"
            return

    if simulate_mode == "Authoritative server unavailable":
        sim["outcome"] = "authoritative_unavailable"
    elif simulate_mode == "Force domain not found":
        sim["outcome"] = "nxdomain"
    else:
        values = _resolve_zone_record(domain, record_type, custom_records)
        sim["outcome"] = "success" if values else "nxdomain"

    sim["step"] = STEPS[0]


def _can_advance(sim: dict[str, Any]) -> bool:
    step, outcome = sim["step"], sim.get("outcome")
    if outcome == "cache_hit" or step == "complete":
        return False
    if outcome == "authoritative_unavailable" and step == "authoritative_query":
        return False  # walkthrough halts here - no response is ever coming
    return True


def _advance(sim: dict[str, Any]) -> None:
    if sim["step"] not in STEPS:
        return
    index = STEPS.index(sim["step"])
    next_index = index + 1
    if sim.get("outcome") == "nxdomain" and sim["step"] == "response_received":
        next_index = index + 2  # skip cache_updated - nothing positive to cache
    if next_index < len(STEPS):
        sim["step"] = STEPS[next_index]


def _go_back(sim: dict[str, Any]) -> None:
    if sim["step"] not in STEPS:
        return
    index = STEPS.index(sim["step"])
    prev_index = index - 1
    if sim.get("outcome") == "nxdomain" and sim["step"] == "complete":
        prev_index = index - 2  # skip cache_updated going backward too
    sim["step"] = "idle" if prev_index < 0 else STEPS[prev_index]


def is_complete(instance_id: str) -> bool:
    """Whether this DNS instance reached a terminal state (success, cache
    hit, NXDOMAIN, or halted-unreachable) - i.e. the student ran the lookup
    through to a conclusion. Used by the Mission Engine to gate stage
    progression.
    """
    sim = st.session_state.get("dns_sim_instances", {}).get(instance_id)
    if sim is None or sim["step"] == "idle":
        return False
    return not _can_advance(sim)


# --- Packet building (delegates display to packet_inspector) --------------


def _build_packet_for_step(
    sim: dict[str, Any], domain: str, record_type: str, resolved_values: list[str] | None,
) -> packet_inspector.Packet | None:
    """Build the DNS message currently "in flight" for the Packet Inspector."""
    step = sim["step"]
    if step == "idle" or sim.get("outcome") == "cache_hit":
        return None

    is_response_phase = step in ("response_received", "cache_updated", "complete")

    if not is_response_phase:
        packet = packet_inspector.Packet(label="DNS Query")
        packet.set_field("DNS Query", "transaction_id", "0x1a2b", source="Client")
        packet.set_field("DNS Query", "flags", "Standard query", source="Client")
        packet.set_field("DNS Query", "name", domain, source="Client")
        packet.set_field("DNS Query", "type", record_type, source="Client")
        packet.set_field("DNS Query", "class", "IN", source="Client",
                          explanation="\"IN\" (Internet) is the record class used for essentially all DNS records in practice.")
        return packet

    packet = packet_inspector.Packet(label="DNS Response")
    packet.set_field("DNS Response", "name", domain, source="Authoritative server")
    packet.set_field("DNS Response", "type", record_type, source="Authoritative server")

    if sim.get("outcome") == "nxdomain":
        packet.set_field(
            "DNS Response", "status", "NXDOMAIN", source="Authoritative server",
            explanation="No record of this type exists for this name.",
        )
        packet.declare_field(
            "DNS Response", RECORD_TYPE_FIELD_NAME.get(record_type, "value"),
            explanation="No value - the name/record type combination wasn't found.",
        )
        return packet

    field_name = RECORD_TYPE_FIELD_NAME.get(record_type, "value")
    value_display = ", ".join(resolved_values) if resolved_values else "(unknown)"
    packet.set_field("DNS Response", "status", "NOERROR", source="Authoritative server")
    packet.set_field("DNS Response", field_name, value_display, source="Authoritative server")
    packet.set_field(
        "DNS Response", "ttl", str(DEFAULT_TTL), source="Authoritative server",
        explanation="How long the resolver may cache this answer before it must ask again.",
    )
    return packet


# --- Hierarchy visualization ----------------------------------------------


def _render_hierarchy(sim: dict[str, Any]) -> None:
    st.markdown("###### 🗺️ DNS Hierarchy")
    step, outcome = sim["step"], sim.get("outcome")

    if step == "idle":
        st.caption("Client → Recursive Resolver → Root → TLD → Authoritative DNS")
        return

    if outcome == "cache_hit":
        cols = st.columns(len(HIERARCHY_STAGES))
        for col, (stage_id, icon, label) in zip(cols, HIERARCHY_STAGES):
            with col:
                if stage_id == "client":
                    st.markdown(f"**{icon} {label}**")
                    st.caption("answered from cache ✓")
                else:
                    st.markdown(f"~~{icon} {label}~~")
                    st.caption("skipped")
        return

    active_stage = _STEP_TO_ACTIVE_STAGE.get(step, "client")
    active_index = next(i for i, (sid, _, _) in enumerate(HIERARCHY_STAGES) if sid == active_stage)
    halted = outcome == "authoritative_unavailable" and step == "authoritative_query"

    cols = st.columns(len(HIERARCHY_STAGES))
    for i, (col, (stage_id, icon, label)) in enumerate(zip(cols, HIERARCHY_STAGES)):
        with col:
            if i < active_index:
                st.markdown(f"{icon} {label}")
                st.caption("✓ visited")
            elif i == active_index:
                marker = "⚠️" if halted else "●"
                st.markdown(f"**{icon} {label}** {marker}")
                st.caption("unreachable" if halted else "active")
            else:
                st.markdown(f"{icon} {label}")
                st.caption("not yet reached")


# --- Rendering ----------------------------------------------------------


def render(config: dict[str, Any] | None = None) -> None:
    """Render the interactive DNS resolution walkthrough.

    config:
        instance_id: namespaces state (default "default").
        domain: starting domain name (default "example.com").
        record_type: starting record type - one of RECORD_TYPES (default "A").
        records: optional override/extension of SAMPLE_ZONE, same shape:
            {"domain": {"TYPE": ["value", ...]}}.
        simulate_mode: optional, one of SIMULATE_MODES. When set, the
            student's "Simulate" selectbox is replaced with this fixed
            value - lets a mission guarantee a specific scenario (e.g. "DNS
            fails while IP connectivity works") instead of leaving it up to
            the student's own selection.
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    key = f"dns_{instance_id}"

    st.markdown("#### 🔍 DNS Explorer")

    domain_col, type_col, mode_col = st.columns([2, 1, 2])
    with domain_col:
        domain = st.text_input(
            "Domain", value=str(config.get("domain", "example.com")), key=f"{key}_domain"
        ).strip()
    with type_col:
        default_record_type = config.get("record_type", "A")
        if default_record_type not in RECORD_TYPES:
            default_record_type = "A"
        record_type = st.selectbox(
            "Record type", RECORD_TYPES, index=RECORD_TYPES.index(default_record_type),
            key=f"{key}_record_type",
        )
    with mode_col:
        resolution_mode = st.radio(
            "Resolution mode", ["Recursive", "Iterative"], horizontal=True, key=f"{key}_mode"
        )

    if not domain:
        st.error("Enter a domain name to resolve.")
        return

    custom_records = config.get("records")
    sim = _get_sim_state(instance_id, domain, record_type)
    cache = _get_cache(instance_id)
    clock = _get_clock(instance_id)

    # Once resolution succeeds and reaches "cache_updated", record the
    # mapping. Idempotent and safe to check every render; only ever adds.
    if sim["step"] in ("cache_updated", "complete") and sim.get("outcome") == "success":
        cache_key = f"{domain}|{record_type}"
        if cache_key not in cache:
            values = _resolve_zone_record(domain, record_type, custom_records) or []
            cache[cache_key] = {"value": values, "ttl": DEFAULT_TTL, "cached_at": clock}

    st.caption(f"Resolving **{domain}** ({record_type}) - simulated data, not a real DNS query.")

    _render_timeline(sim)
    st.divider()

    hierarchy_col, packet_col = st.columns([3, 2])
    with hierarchy_col:
        _render_hierarchy(sim)
    with packet_col:
        _render_step_explanation(sim, resolution_mode)
        resolved_values = _resolve_zone_record(domain, record_type, custom_records)
        packet = _build_packet_for_step(sim, domain, record_type, resolved_values)
        if packet is not None:
            packet_inspector.render(packet, key_prefix=f"{instance_id}_dns_packet")
        elif sim["step"] != "idle":
            st.info("No DNS message was sent - the answer came from the local cache.")

    st.divider()
    _render_cache_panel(instance_id, cache, clock)
    st.divider()
    _render_controls(
        instance_id, sim, cache, clock, domain, record_type, custom_records,
        forced_mode=config.get("simulate_mode"),
    )
    st.divider()
    _render_concept_explanations()
    st.divider()
    _render_modern_connections()


def _render_timeline(sim: dict[str, Any]) -> None:
    step, outcome = sim["step"], sim.get("outcome")

    if step == "idle":
        st.caption("Timeline: not started yet.")
        return

    if outcome == "cache_hit":
        lines = [f"⊘ {STEP_LABELS[s]}" for s in STEPS[:-1]]
        lines.append(f"● {STEP_LABELS['complete']} (cache hit - hierarchy skipped)")
        st.markdown("  \n".join(lines))
        return

    reached_index = STEPS.index(step) if step in STEPS else -1
    halted = outcome == "authoritative_unavailable" and step == "authoritative_query"

    lines = []
    for i, s in enumerate(STEPS):
        if outcome == "nxdomain" and s == "cache_updated":
            marker = "⊘"  # skipped - nothing positive to cache for NXDOMAIN
        elif i <= reached_index:
            marker = "●"
        elif halted:
            marker = "⊘"
        else:
            marker = "○"
        lines.append(f"{marker} {STEP_LABELS[s]}")
    st.markdown("  \n".join(lines))


def _render_step_explanation(sim: dict[str, Any], resolution_mode: str) -> None:
    step, outcome = sim["step"], sim.get("outcome")

    if step == "idle":
        st.caption("Choose a **Simulate** mode below, then click **Start Resolution**.")
        return

    if outcome == "cache_hit":
        st.success("The answer was already cached and still valid - no hierarchy walk was needed.")
        return

    mode_text = _MODE_STEP_EXPLANATIONS.get(resolution_mode, {}).get(step)
    st.info(mode_text or STEP_EXPLANATIONS.get(step, ""))

    if outcome == "authoritative_unavailable" and step == "authoritative_query":
        st.warning("No response is coming: the authoritative server for this domain is unavailable right now.")

    if outcome == "nxdomain" and step == "response_received":
        st.warning(
            "The authoritative server responded, but no matching record exists "
            "for this name (an NXDOMAIN-style result)."
        )

    question = _LEARNING_QUESTIONS.get(step)
    if question:
        st.caption(question)


def _render_cache_panel(instance_id: str, cache: dict[str, Any], clock: int) -> None:
    st.markdown("###### 🗂️ DNS Cache")
    if not cache:
        st.caption("(empty)")
    else:
        domains, types, values, ttls = [], [], [], []
        for cache_key, entry in cache.items():
            domain_part, type_part = cache_key.split("|", 1)
            remaining = entry["ttl"] - (clock - entry["cached_at"])
            domains.append(domain_part)
            types.append(type_part)
            values.append(", ".join(entry["value"]) if entry["value"] else "(no value)")
            ttls.append(f"{remaining}s" if remaining > 0 else "EXPIRED")
        st.table({"Domain": domains, "Type": types, "Value": values, "TTL remaining": ttls})
    st.caption(
        "Caching lets a resolver skip the hierarchy walk for records it has "
        "already learned, until their TTL runs out. An expired entry isn't "
        "used automatically - it requires a fresh resolution."
    )

    key = f"dns_{instance_id}"
    seconds = st.slider(
        "Simulate time passing (seconds)", min_value=0, max_value=300, value=30, step=10,
        key=f"{key}_time_slider",
    )
    if st.button("⏩ Advance time", key=f"{key}_advance_time"):
        _advance_clock(instance_id, seconds)
        st.rerun()


def _render_controls(
    instance_id: str, sim: dict[str, Any], cache: dict[str, Any], clock: int,
    domain: str, record_type: str, custom_records: dict[str, Any] | None,
    forced_mode: str | None = None,
) -> None:
    key = f"dns_{instance_id}"
    step = sim["step"]

    if step == "idle":
        if forced_mode is not None:
            # A mission has already decided this scenario's outcome - don't
            # let the student pick a different one via the selectbox.
            simulate_mode = forced_mode
        else:
            simulate_mode = st.selectbox("Simulate", SIMULATE_MODES, key=f"{key}_simulate_mode")

        if simulate_mode == "Resolver unavailable":
            st.error("Cannot begin recursive resolution: the recursive resolver is unavailable.")
            st.button("▶ Start Resolution", key=f"{key}_start", disabled=True)
            return

        if st.button("▶ Start Resolution", key=f"{key}_start"):
            _start(sim, cache, clock, domain, record_type, custom_records, simulate_mode)
            st.rerun()
        return

    prev_col, next_col, reset_col = st.columns(3)
    with prev_col:
        if st.button("← Previous Step", key=f"{key}_prev", disabled=(sim.get("outcome") == "cache_hit")):
            _go_back(sim)
            st.rerun()
    with next_col:
        if st.button("Next Step →", key=f"{key}_next", disabled=not _can_advance(sim)):
            _advance(sim)
            st.rerun()
    with reset_col:
        if st.button("↺ Reset", key=f"{key}_reset"):
            sim["step"] = "idle"
            sim["outcome"] = None
            st.rerun()

    if st.button("🧹 Clear DNS cache (dev)", key=f"{key}_clear_cache"):
        st.session_state.setdefault("dns_caches", {})[instance_id] = {}
        # Also reset the walkthrough: otherwise, while still parked at
        # "complete"/"cache_updated", the auto-populate check in render()
        # would immediately write the entry straight back in.
        sim["step"] = "idle"
        sim["outcome"] = None
        st.rerun()


def _render_concept_explanations() -> None:
    st.markdown("###### 📖 About DNS")
    st.caption(
        "DNS (Domain Name System) translates human-readable names into the "
        "IP addresses - and other records - that networks actually route on."
    )

    with st.expander("Why DNS exists"):
        st.markdown(
            "Applications and routers operate on IP addresses, but those "
            "aren't practical for people to remember or for services to keep "
            "fixed forever. DNS lets a name stay stable (`example.com`) even "
            "as the IP address behind it changes - for load balancing, "
            "moving hosting providers, or failover."
        )

    with st.expander("The recursive resolver"):
        st.markdown(
            "A recursive resolver is the service a client actually asks - "
            "typically run by an ISP, a company, or a public provider. It "
            "does the work of walking the DNS hierarchy (or checking its "
            "cache) on the client's behalf and returns one final answer."
        )

    with st.expander("The DNS hierarchy: root, TLD, authoritative"):
        st.markdown(
            "DNS is organized as a tree. **Root** servers know which servers "
            "handle each top-level domain (`.com`, `.org`, ...). **TLD** "
            "servers know which authoritative servers handle each domain "
            "within that TLD. **Authoritative** servers hold the actual "
            "records for a specific domain - they're the source of truth."
        )

    with st.expander("Recursive vs. iterative resolution"):
        st.markdown(
            "These describe two different relationships in the same overall "
            "lookup. Between the **client and its resolver**, the exchange "
            "is recursive - the client asks once and gets a final answer. "
            "Between the **resolver and the root/TLD/authoritative "
            "servers**, the resolver typically works iteratively - each "
            "server either answers directly or refers the resolver to the "
            "next server, rather than doing the work itself."
        )

    with st.expander("Caching, TTL, and stale data"):
        st.markdown(
            "Walking the full hierarchy for every lookup would be slow and "
            "would put unnecessary load on root/TLD/authoritative servers. "
            "A resolver caches each answer for the duration of its **TTL** "
            "(time to live, in seconds) and reuses it for that long without "
            "asking again. Once the TTL expires, the entry is discarded and "
            "the next lookup starts fresh - this bounds how stale a cached "
            "answer can get if the real record changes."
        )

    with st.expander("Resource records: A, AAAA, CNAME, MX, NS"):
        st.markdown(
            "- **A** - maps a name to an IPv4 address.\n"
            "- **AAAA** - maps a name to an IPv6 address.\n"
            "- **CNAME** - an alias: this name is really another name, which "
            "gets resolved in turn.\n"
            "- **MX** - the mail server(s) responsible for a domain, used "
            "for routing email.\n"
            "- **NS** - the authoritative name servers for a domain."
        )

    with st.expander("What can go wrong"):
        st.markdown(
            "- **Resolver unavailable** - the client can't even begin "
            "resolution; nothing downstream matters until this is fixed.\n"
            "- **Domain doesn't exist** - the authoritative server "
            "responds, but says there's no such record (NXDOMAIN/NODATA-"
            "style result) - this is a valid, complete answer, not a "
            "failure to communicate.\n"
            "- **Authoritative server unavailable** - the resolver knows "
            "who to ask but gets no response, so resolution times out.\n"
            "- **Expired cache entry** - a stale entry can't be used; a "
            "fresh lookup is required, which is exactly what TTL is meant "
            "to enforce."
        )


def _render_modern_connections() -> None:
    with st.expander("🌐 Modern Connection: DNS today"):
        st.markdown(
            "**Public resolvers.** Many people configure a public resolver "
            "(like Google's `8.8.8.8` or Cloudflare's `1.1.1.1`) instead of "
            "their ISP's default, often for speed, privacy, or filtering "
            "features."
        )
        st.markdown(
            "**DNS over HTTPS (DoH) and DNS over TLS (DoT).** Traditional "
            "DNS queries are sent in plaintext, which lets anyone on the "
            "path see (and potentially tamper with) what names are being "
            "looked up. DoH and DoT encrypt DNS traffic - DoH by tunneling "
            "it inside regular HTTPS, DoT as its own encrypted protocol."
        )
        st.markdown(
            "**CDN-aware / geolocation-based DNS.** Large services often "
            "return *different* answers depending on where a query comes "
            "from, directing users to a nearby data center or CDN edge node "
            "- the same domain name can resolve to different IP addresses "
            "for different users."
        )
        st.markdown(
            "**Cloud DNS.** Cloud providers offer managed authoritative DNS "
            "services (e.g. Route 53, Cloud DNS) that integrate with load "
            "balancers and health checks, so DNS answers can automatically "
            "change in response to real infrastructure changes."
        )