"""Routing fundamentals: routing vs. forwarding, CIDR, and longest-prefix matching.

The foundational multi-section component for the "Inside the Router"
story - everything downstream (static routing, RIP, OSPF, BGP) assumes
the student already understands what a route is, how CIDR/prefixes work,
and how a router picks the best matching route for a destination.

    Story / Sandbox
          v
    Pure CIDR/matching functions (this module) - real IPv4 arithmetic,
    no networking-library dependency, fully testable in isolation
          v
    Streamlit rendering - guided sections, one per concept

Every number shown is genuinely computed from the inputs shown alongside
it (never a canned "the answer is X") - see the pure functions below.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components import numeric_predict

# --- Pure IPv4/CIDR arithmetic (no Streamlit) ------------------------------


def ip_to_int(ip: str) -> int:
    octets = [int(part) for part in ip.split(".")]
    value = 0
    for octet in octets:
        value = (value << 8) | octet
    return value


def int_to_ip(value: int) -> str:
    return ".".join(str((value >> shift) & 0xFF) for shift in (24, 16, 8, 0))


def ip_to_binary(ip: str) -> str:
    return ".".join(f"{int(part):08b}" for part in ip.split("."))


def prefix_to_mask(prefix_length: int) -> str:
    mask_int = (0xFFFFFFFF << (32 - prefix_length)) & 0xFFFFFFFF if prefix_length > 0 else 0
    return int_to_ip(mask_int)


def network_address(ip: str, prefix_length: int) -> str:
    ip_int = ip_to_int(ip)
    mask_int = (0xFFFFFFFF << (32 - prefix_length)) & 0xFFFFFFFF if prefix_length > 0 else 0
    return int_to_ip(ip_int & mask_int)


def broadcast_address(ip: str, prefix_length: int) -> str:
    ip_int = ip_to_int(ip)
    mask_int = (0xFFFFFFFF << (32 - prefix_length)) & 0xFFFFFFFF if prefix_length > 0 else 0
    wildcard = (~mask_int) & 0xFFFFFFFF
    return int_to_ip(ip_int | wildcard)


def host_bits(prefix_length: int) -> int:
    return 32 - prefix_length


def total_addresses(prefix_length: int) -> int:
    return 2 ** host_bits(prefix_length)


def usable_hosts(prefix_length: int) -> int:
    """Usable host addresses, excluding network and broadcast - the
    standard IPv4 convention. /31 and /32 are special-cased (0 by this
    convention, though /31 point-to-point links are a well-known real
    exception this component deliberately doesn't model in depth).
    """
    if prefix_length >= 31:
        return 0
    return max(0, total_addresses(prefix_length) - 2)


def ip_in_network(ip: str, network: str, prefix_length: int) -> bool:
    """Whether `ip` falls within `network/prefix_length`."""
    mask_int = (0xFFFFFFFF << (32 - prefix_length)) & 0xFFFFFFFF if prefix_length > 0 else 0
    return (ip_to_int(ip) & mask_int) == (ip_to_int(network) & mask_int)


def longest_prefix_match(destination_ip: str, routes: list[tuple[str, int]]) -> tuple[str, int] | None:
    """Return the (network, prefix_length) route with the longest prefix
    that matches destination_ip, or None if no route matches at all
    (not even a default route). Ties (impossible for genuinely distinct
    prefixes matching the same address, but defensively) resolve to the
    first match found.
    """
    matches = [(net, plen) for net, plen in routes if ip_in_network(destination_ip, net, plen)]
    if not matches:
        return None
    return max(matches, key=lambda route: route[1])


def can_summarize(networks: list[tuple[str, int]], summary_prefix: int) -> tuple[bool, str]:
    """Whether a list of same-size networks can be validly summarized
    into one block at `summary_prefix`. Returns (is_valid, explanation).
    Valid summarization requires: all networks the same size, a count
    that's an exact power of two, and starting on a correctly aligned
    boundary for that block size.
    """
    if not networks:
        return False, "No networks given."
    prefix_lengths = {plen for _, plen in networks}
    if len(prefix_lengths) != 1:
        return False, "The networks aren't all the same size (same prefix length), so they can't summarize into one clean block."
    original_prefix = prefix_lengths.pop()
    if summary_prefix >= original_prefix:
        return False, f"/{summary_prefix} isn't actually shorter (less specific) than the original /{original_prefix} networks."

    count_needed = 2 ** (summary_prefix_bits := (original_prefix - summary_prefix))
    if len(networks) != count_needed:
        return False, f"/{summary_prefix} would need exactly {count_needed} contiguous /{original_prefix} networks, but {len(networks)} were given."

    sorted_ints = sorted(ip_to_int(net) for net, _ in networks)
    block_size = total_addresses(original_prefix)
    expected_start = sorted_ints[0]
    for i, value in enumerate(sorted_ints):
        if value != expected_start + i * block_size:
            return False, "The networks aren't contiguous - there's a gap or an out-of-order network in the list."

    summary_network = network_address(int_to_ip(sorted_ints[0]), summary_prefix)
    if summary_network != int_to_ip(sorted_ints[0]):
        return False, f"The starting network isn't aligned to a /{summary_prefix} boundary - summarization requires the whole block to start at a multiple of its own size."

    return True, f"Valid: all {len(networks)} networks are contiguous, correctly aligned /{original_prefix} blocks that combine exactly into {summary_network}/{summary_prefix}."


# --- Section registry --------------------------------------------------

SECTIONS: tuple[tuple[str, str], ...] = (
    ("routing_vs_forwarding", "🧭 Routing vs. Forwarding"),
    ("route_anatomy", "🗂️ What Is a Route?"),
    ("first_routing_table", "📋 Your First Routing Table"),
    ("connected_routes", "🔌 Connected Routes"),
    ("cidr_basics", "🧮 CIDR & Prefixes"),
    ("binary_prefix", "🔢 Binary Prefix Visualizer"),
    ("lookup_and_lpm", "🔍 Longest-Prefix Matching"),
    ("default_route", "🌐 The Default Route"),
    ("route_summarization", "📦 Route Summarization"),
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "routing_vs_forwarding")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown routing_fundamentals section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("routing_fundamentals_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("routing_fundamentals_instances", {})[instance_id] = True


# --- Section 1: Routing vs. Forwarding --------------------------------


def _render_routing_vs_forwarding(instance_id: str) -> None:
    st.markdown("#### 🧭 Routing vs. Forwarding")
    key = f"routing_{instance_id}_rvf"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Toggle between Routing and Forwarding below and compare what each view actually shows.",
            why="These two words get used almost interchangeably in casual conversation, but they "
                "describe genuinely different processes - a router does both, at different times, "
                "for different reasons.",
            look_for="Whether the view is about *learning* paths, or *using* an already-known path for one packet.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    mode = st.radio("View", ["Routing", "Forwarding"], key=f"{key}_mode", horizontal=True)
    if mode == "Routing":
        st.code("Routers exchange information\n  ->\nRouter learns: \"Network 192.168.2.0/24 is reachable via 10.0.0.2\"\n  ->\nRoute added to the routing table", language=None)
        st.info("**Routing** = determining or learning how destinations can be reached, in general - before any specific packet exists.")
    else:
        st.code("Packet arrives: destination 192.168.2.55\n  ->\nLook up 192.168.2.55 in the already-known routing table\n  ->\nFound: via 10.0.0.2, interface eth1\n  ->\nForward the packet out eth1 toward 10.0.0.2", language=None)
        st.info("**Forwarding** = applying already-known routing information to one specific, individual packet.")

    guidance_panel.render_explanation(
        "Routing happens continuously, independent of any particular packet - it's how the network "
        "*knows* what's reachable. Forwarding happens once per packet, using whatever routing "
        "information already exists at that moment. A router builds its routing knowledge through "
        "routing, then applies it billions of times through forwarding."
    )
    with st.expander("📖 Learn more: this distinction, and real implementations"):
        st.markdown(
            "This story keeps the two ideas conceptually separate throughout - notice later how "
            "**RIB** (the broader collection of learned routing information) and **FIB** (the "
            "optimized structure actually used for fast forwarding lookups) mirror this exact "
            "routing/forwarding split. Real router architectures differ in exactly how they "
            "implement this separation, but the conceptual distinction itself is universal."
        )
    guidance_panel.render_next_step("Now let's look at exactly what information makes up one single route.")


# --- Section 2: Route Anatomy -------------------------------------------

_ROUTE_FIELDS = [
    {"field": "Destination", "value": "192.168.2.0", "why": "Which network this route describes - the router needs to know *what* this entry is even for."},
    {"field": "Prefix", "value": "/24", "why": "How much of the destination address must match for this route to apply - covered in depth shortly."},
    {"field": "Next hop", "value": "10.0.0.2", "why": "Where to actually send the packet next - the router doesn't need to know the *entire* remaining path, just the next step."},
    {"field": "Interface", "value": "eth1", "why": "Which physical/logical interface to send the packet out of, to actually reach that next hop."},
    {"field": "Metric", "value": "10", "why": "A number used to compare this route against other routes to the same destination, if more than one exists."},
]


def _render_route_anatomy(instance_id: str) -> None:
    st.markdown("#### 🗂️ What Is a Route?")
    key = f"routing_{instance_id}_anatomy"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Click each field of the route card below to see what it means and why the router needs it.",
            why="Before looking at a full routing table, it helps to understand what a single row in it actually represents.",
            look_for="How each field answers a genuinely different question about the route.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    cols = st.columns(len(_ROUTE_FIELDS))
    for column, field in zip(cols, _ROUTE_FIELDS):
        with column:
            if st.button(f"{field['field']}\n\n`{field['value']}`", key=f"{key}_{field['field']}", width="stretch"):
                st.session_state[f"{key}_selected"] = field["field"]

    selected = st.session_state.get(f"{key}_selected")
    if selected:
        field = next(f for f in _ROUTE_FIELDS if f["field"] == selected)
        with st.container(border=True):
            st.markdown(f"**{field['field']}** (`{field['value']}`)")
            st.markdown(field["why"])
    else:
        st.caption("Click a field above to see what it means.")

    guidance_panel.render_next_step("See how several of these route entries together form a routing table.")


# --- Section 3: First Routing Table -------------------------------------

_SAMPLE_TABLE = [
    {"destination": "192.168.1.0", "prefix": "/24", "next_hop": "connected", "interface": "LAN1", "metric": "0", "type": "Connected"},
    {"destination": "192.168.2.0", "prefix": "/24", "next_hop": "10.0.0.2", "interface": "WAN1", "metric": "10", "type": "Static"},
    {"destination": "10.0.0.0", "prefix": "/30", "next_hop": "connected", "interface": "WAN1", "metric": "0", "type": "Connected"},
    {"destination": "0.0.0.0", "prefix": "/0", "next_hop": "10.0.0.2", "interface": "WAN1", "metric": "100", "type": "Default (static)"},
]


def _render_first_routing_table(instance_id: str) -> None:
    st.markdown("#### 📋 Your First Routing Table")
    guidance_panel.render_task_intro(
        "Look through this real (illustrative) routing table, row by row.",
        why="A routing table is just a collection of routes, like the one you just examined - now see several together.",
        look_for="The 'type' column - notice not every route was configured the same way.",
    )
    _mark_interacted(instance_id)

    st.table({
        "Destination": [r["destination"] for r in _SAMPLE_TABLE],
        "Prefix": [r["prefix"] for r in _SAMPLE_TABLE],
        "Next hop": [r["next_hop"] for r in _SAMPLE_TABLE],
        "Interface": [r["interface"] for r in _SAMPLE_TABLE],
        "Metric": [r["metric"] for r in _SAMPLE_TABLE],
    })

    guidance_panel.render_observation("Some routes say 'connected,' others show a real next-hop address, and one has prefix /0.")
    guidance_panel.render_explanation(
        "**Connected** routes appear automatically because the router has a live interface directly "
        "on that network - no configuration or protocol needed. **Static** routes were typed in by "
        "an administrator. **Dynamic/learned** routes (not shown yet) come from a routing protocol "
        "exchanging information with neighbors. The **default route** (`0.0.0.0/0`) is the "
        "catch-all - covered in detail shortly."
    )
    with st.expander("📖 Learn more: does every vendor show exactly this?"):
        st.markdown(
            "The general concept - destination, next hop, interface, some kind of preference/metric "
            "- is universal, but the exact columns, formatting, and terminology genuinely vary "
            "between vendors and platforms. This table is a representative, not universal, layout."
        )
    guidance_panel.render_next_step("See exactly how a router derives that first 'connected' route, without any configuration.")


# --- Section 4: Connected Routes -----------------------------------------


def _render_connected_routes(instance_id: str) -> None:
    st.markdown("#### 🔌 Connected Routes")
    key = f"routing_{instance_id}_connected"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Set a router interface's own IP address and prefix, and watch the connected route get derived automatically.",
            why="This is the one kind of route a router builds entirely on its own, with zero configuration or protocol exchange - worth understanding first.",
            look_for="How the network address is calculated from the interface address and prefix - not just copied.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        ip = st.text_input("Router interface IP", value="192.168.1.1", key=f"{key}_ip")
    with col2:
        prefix = st.slider("Prefix length", 8, 30, 24, key=f"{key}_prefix")

    try:
        mask = prefix_to_mask(prefix)
        net = network_address(ip, prefix)
    except (ValueError, IndexError):
        st.error("Enter a valid IPv4 address (e.g. 192.168.1.1).")
        return

    st.markdown("**Calculation**")
    st.code(f"Interface IP:     {ip}\nMask (/{prefix}):     {mask}\n\nNetwork address = IP AND mask\n                = {net}", language=None)
    st.success(f"Derived connected route: **{net}/{prefix}**")

    guidance_panel.render_explanation(
        "The router already knows its own interface address and mask - deriving the network address "
        "is pure arithmetic (a bitwise AND between the address and the mask), needing no "
        "communication with any other device at all. That's exactly why connected routes appear "
        "instantly, with zero configuration or routing protocol."
    )
    guidance_panel.render_next_step("Before going further, make sure the CIDR notation itself (that /24) is completely clear.")


# --- Section 5: CIDR Basics ----------------------------------------------


def _render_cidr_basics(instance_id: str) -> None:
    st.markdown("#### 🧮 CIDR & Prefixes")
    key = f"routing_{instance_id}_cidr"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Change the prefix length below and watch every derived value update.",
            why="CIDR notation (like /24) is used constantly in routing - a route's prefix length is exactly what determines how specific it is.",
            look_for="How network bits, host bits, and the number of addresses all relate to each other as the prefix changes.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    ip = st.text_input("IP address", value="192.168.1.0", key=f"{key}_ip")
    prefix = st.select_slider("Prefix length", options=[8, 16, 24, 26, 28, 30], value=24, key=f"{key}_prefix")

    try:
        hbits = host_bits(prefix)
        total = total_addresses(prefix)
        usable = usable_hosts(prefix)
        net = network_address(ip, prefix)
        bcast = broadcast_address(ip, prefix)
    except (ValueError, IndexError):
        st.error("Enter a valid IPv4 address.")
        return

    col1, col2, col3 = st.columns(3)
    col1.metric("Network bits", prefix)
    col2.metric("Host bits", hbits)
    col3.metric("Total addresses", f"2^{hbits} = {total}")

    st.markdown("**Usable host calculation**")
    st.code(f"Total addresses  = 2^{hbits} = {total}\nMinus network + broadcast = {total} - 2\nUsable host addresses    = {usable}", language=None)

    st.markdown(f"Network address: `{net}/{prefix}`  •  Broadcast address: `{bcast}`")

    guidance_panel.render_explanation(
        f"32 total IPv4 bits split into {prefix} network bits and {hbits} host bits. The network "
        f"bits identify *which network*; the host bits identify *which device on that network* - "
        "2 addresses out of the total are conventionally reserved (the network address itself, and "
        "the broadcast address), which is why usable hosts is total minus 2."
    )
    with st.expander("📖 Learn more: exceptions to the -2 rule"):
        st.markdown(
            "A /31 (2 addresses) is a well-known real exception, commonly used for point-to-point "
            "links where both addresses are usable and there's no broadcast address in the "
            "conventional sense - this component simplifies /31 and /32 to 0 usable hosts by the "
            "standard convention rather than modeling that exception in depth."
        )
    guidance_panel.render_next_step("See the exact same relationship in binary - where the network/host boundary really lives.")


# --- Section 6: Binary Prefix Visualizer ---------------------------------


def _render_binary_prefix(instance_id: str) -> None:
    st.markdown("#### 🔢 Binary Prefix Visualizer")
    key = f"routing_{instance_id}_binary"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Change the prefix length and watch exactly which bits are 'network' bits versus 'host' bits.",
            why="CIDR notation is really just a shorthand for a specific split point in the address's binary representation.",
            look_for="How the mask's 1s line up exactly with the network portion of the address.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    ip = st.text_input("IP address", value="10.2.15.7", key=f"{key}_ip")
    prefix = st.slider("Prefix length", 1, 31, 24, key=f"{key}_prefix")

    try:
        ip_bin = ip_to_binary(ip).replace(".", "")
        mask_bin = prefix_to_mask(prefix)
        mask_bin_str = ip_to_binary(mask_bin).replace(".", "")
    except (ValueError, IndexError):
        st.error("Enter a valid IPv4 address.")
        return

    network_part = ip_bin[:prefix]
    host_part = ip_bin[prefix:]
    st.markdown(f"**Address:** `{ip}`")
    st.code(f"NETWORK BITS: {network_part}\nHOST BITS:    {' ' * len(network_part)}{host_part}\nMASK (/{prefix}):    {mask_bin_str}", language=None)

    guidance_panel.render_explanation(
        f"Every bit where the mask is `1` is a network bit ({prefix} of them here); every bit "
        f"where the mask is `0` is a host bit ({32 - prefix} of them). CIDR notation, the dotted "
        "mask, and this binary split are three different ways of expressing the exact same thing."
    )
    guidance_panel.render_next_step("Now put this to work: see how a router actually picks a route for a real destination.")


# --- Section 7: Lookup + Longest-Prefix Matching -------------------------

_LPM_TABLE = [("10.0.0.0", 8), ("10.2.0.0", 16), ("10.2.15.0", 24), ("0.0.0.0", 0)]
_LPM_EXAMPLES = ["10.2.15.7", "10.2.100.5", "10.9.1.5", "8.8.8.8"]


def _render_lookup_and_lpm(instance_id: str) -> None:
    st.markdown("#### 🔍 Longest-Prefix Matching")
    key = f"routing_{instance_id}_lpm"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Pick a destination address and see which routes match - then which one actually wins.",
            why="Real routing tables often have multiple entries that all technically match a given destination. The router needs a rule to pick exactly one.",
            look_for="That more than one route can match at once - and which one gets selected.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Routing table**")
    st.table({
        "Network": [f"{net}/{plen}" for net, plen in _LPM_TABLE],
    })

    destination = st.selectbox("Destination address", _LPM_EXAMPLES, key=f"{key}_dest")
    _mark_interacted(instance_id)

    st.markdown("**Matching**")
    matches = []
    for net, plen in _LPM_TABLE:
        matched = ip_in_network(destination, net, plen)
        matches.append((net, plen, matched))
        st.markdown(f"`{net}/{plen}` {'✅ MATCH' if matched else '❌ no match'}")

    best = longest_prefix_match(destination, _LPM_TABLE)
    if best:
        st.success(f"Selected route: **{best[0]}/{best[1]}** - the *most specific* (longest prefix) of every route that matched.")
    else:
        st.error("No route matches at all - not even a default route. This destination is unreachable.")

    guidance_panel.render_explanation(
        "\"Most specific\" isn't just \"the bigger-looking number\" - it means the route whose "
        "network portion is defined by the most bits, i.e. describes the smallest, most precisely "
        "targeted block of addresses. A /24 match is more specific than a /8 match because it "
        "narrows the destination down using 16 more bits of certainty."
    )
    with st.expander("📖 Learn more: why does this matter?"):
        st.markdown(
            "Without longest-prefix matching, a router with both a broad `10.0.0.0/8` route and a "
            "precise `10.2.15.0/24` route for a specific subnet would have no principled way to "
            "choose between them for a destination inside that subnet - always preferring the most "
            "specific match is what lets general and precise routes coexist correctly in the same "
            "table."
        )
    guidance_panel.render_next_step("Try 8.8.8.8 above if you haven't yet - see what happens with no specific match at all.")

    st.markdown("---")
    st.markdown("**Now you try: a different organization's routing table.**")
    transfer_table = [("172.16.0.0", 12), ("172.16.32.0", 20), ("172.16.32.128", 25), ("0.0.0.0", 0)]
    transfer_dest = "172.16.32.130"
    transfer_matches = sum(1 for net, plen in transfer_table if ip_in_network(transfer_dest, net, plen))
    transfer_best = longest_prefix_match(transfer_dest, transfer_table)
    predict_key = f"{key}_transfer"
    submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[("Routing table", ", ".join(f"{net}/{plen}" for net, plen in transfer_table)), ("Destination", transfer_dest)],
        ask="How many of these routes match the destination at all, and which single route does the router actually select?",
        fields=[
            {"label": "Number of matching routes", "field_key": "count", "correct": transfer_matches},
            {"label": "Selected route (network/prefix)", "field_key": "selected", "correct": f"{transfer_best[0]}/{transfer_best[1]}", "kind": "text"},
        ],
        hints=[
            "Check the destination against every route's network and prefix length independently - more than one can match.",
            "Among every route that matches, the router selects the one with the longest (most specific) prefix - not the first one listed, not the shortest.",
        ],
        formula="A route matches if the destination falls within its network/prefix. Among all matches, the longest prefix wins.",
        derivation=[f"`{net}/{plen}` {'✅ MATCH' if ip_in_network(transfer_dest, net, plen) else '❌ no match'}" for net, plen in transfer_table] + [f"Selected: {transfer_best[0]}/{transfer_best[1]} (longest prefix among the matches)"],
        result_line=f"{transfer_matches} routes match; selected route = {transfer_best[0]}/{transfer_best[1]}",
        interpretation="This table is a genuinely different network from the worked example above - the same longest-prefix-matching rule applies regardless of which organization's addressing scheme you're looking at.",
    )
    if submitted:
        st.success("✅ Longest-prefix matching transfers directly to any routing table, once you understand the rule rather than memorizing one example.")


# --- Section 8: Default Route ---------------------------------------------


def _render_default_route(instance_id: str) -> None:
    st.markdown("#### 🌐 The Default Route")
    guidance_panel.render_task_intro(
        "Look at what happens when 8.8.8.8 is looked up against the same table from the last section.",
        why="Almost every real router has a default route - understanding exactly what it does (and doesn't) do matters.",
        look_for="Which route wins for a destination with no specific match at all.",
    )
    _mark_interacted(instance_id)

    st.code("0.0.0.0/0", language=None)
    st.caption("Zero fixed network bits - every single IPv4 address satisfies this prefix.")

    destination = "8.8.8.8"
    best = longest_prefix_match(destination, _LPM_TABLE)
    st.markdown(f"Looking up `{destination}` against the same table:")
    for net, plen in _LPM_TABLE:
        matched = ip_in_network(destination, net, plen)
        st.markdown(f"`{net}/{plen}` {'✅ MATCH' if matched else '❌ no match'}")
    if best:
        st.success(f"Selected route: **{best[0]}/{best[1]}**")

    guidance_panel.render_explanation(
        "8.8.8.8 doesn't fall inside any of the specific 10.x.x.x networks, so none of them match - "
        "only `0.0.0.0/0` does, because /0 matches literally everything. The default route acts as "
        "a catch-all for anything not covered by a more specific route."
    )
    with st.expander("📖 Learn more: the default route is never automatically preferred"):
        st.markdown(
            "It's tempting to think of the default route as special or overriding - it isn't. It "
            "wins here purely because it's the *only* match, not because default routes get any "
            "special priority. If a more specific route existed for 8.8.8.8, longest-prefix matching "
            "would pick that instead, every time."
        )
    guidance_panel.render_next_step("One more addressing idea before moving to static routing: combining several routes into one.")


# --- Section 9: Route Summarization ---------------------------------------

_SUMMARIZATION_VALID_EXAMPLE = [("192.168.0.0", 24), ("192.168.1.0", 24), ("192.168.2.0", 24), ("192.168.3.0", 24)]
_SUMMARIZATION_INVALID_EXAMPLE = [("192.168.0.0", 24), ("192.168.1.0", 24), ("192.168.3.0", 24)]


def _render_route_summarization(instance_id: str) -> None:
    st.markdown("#### 📦 Route Summarization")
    key = f"routing_{instance_id}_summ"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "See whether four /24 networks can be combined into one summary route - then see a case where it fails.",
            why="A router (or an administrator) advertising one summary route instead of many individual ones reduces the size of everyone else's routing table.",
            look_for="What specifically has to be true about the networks for a summary to actually be valid.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    example = st.radio("Example", ["Valid summarization", "Invalid summarization"], key=f"{key}_example", horizontal=True)
    networks = _SUMMARIZATION_VALID_EXAMPLE if example == "Valid summarization" else _SUMMARIZATION_INVALID_EXAMPLE
    summary_prefix = 22

    st.markdown("**Networks**")
    for net, plen in networks:
        st.code(f"{net}/{plen}  =  {ip_to_binary(net)}", language=None)

    valid, explanation = can_summarize(networks, summary_prefix)
    if valid:
        st.success(explanation)
    else:
        st.error(explanation)

    guidance_panel.render_explanation(
        "Summarization works by finding the common leading bits shared by every network in the "
        "group - if (and only if) the networks are the same size, form an exact power-of-two count, "
        "and start on a correctly aligned boundary for that size, that shared prefix becomes one "
        "valid, shorter summary route covering the whole group."
    )
    guidance_panel.render_next_step("With the addressing foundation solid, it's time to actually configure some routes.")


_SECTION_RENDERERS = {
    "routing_vs_forwarding": _render_routing_vs_forwarding,
    "route_anatomy": _render_route_anatomy,
    "first_routing_table": _render_first_routing_table,
    "connected_routes": _render_connected_routes,
    "cidr_basics": _render_cidr_basics,
    "binary_prefix": _render_binary_prefix,
    "lookup_and_lpm": _render_lookup_and_lpm,
    "default_route": _render_default_route,
    "route_summarization": _render_route_summarization,
}