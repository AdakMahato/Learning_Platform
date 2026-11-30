"""The complete router decision, MAC-vs-IP behavior, TTL, and RIB/FIB.

The "flagship" component of the "Inside the Router" story - ties every
earlier concept (routing table, longest-prefix matching, next hop) into
one concrete, step-by-step walkthrough of an actual packet crossing
multiple routers, plus the specific misconception-correcting explanation
of how MAC addresses change hop-by-hop while IP addresses normally don't.

    Story / Sandbox
          v
    Pure step/TTL/RIB-FIB data (this module)
          v
    Streamlit rendering - a 12-step clickable walkthrough, a 3-hop
    MAC/IP comparison, a TTL decrement trace, and a RIB->FIB diagram
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.routing_fundamentals import longest_prefix_match

ROUTER_STEPS: list[dict[str, str]] = [
    {"title": "1. Incoming Ethernet frame", "detail": "A frame arrives on the router's inbound interface, addressed (at Layer 2) to this router's own MAC address."},
    {"title": "2. Decapsulate to the IP packet", "detail": "The router strips the Ethernet header/trailer, exposing the IP packet inside - it doesn't need anything else from the frame to make a routing decision."},
    {"title": "3. Read destination IP", "detail": "The router reads the packet's destination IP address - this is what the whole rest of the decision hinges on."},
    {"title": "4. Decrement TTL / Hop Limit", "detail": "The packet's TTL (IPv4) or Hop Limit (IPv6) is decremented by one - if it reaches zero, the packet is discarded instead of forwarded (covered in detail shortly)."},
    {"title": "5. Perform forwarding lookup", "detail": "The destination IP is checked against the router's forwarding information."},
    {"title": "6. Find matching route entries", "detail": "Every route whose network the destination falls inside is a candidate - often more than one, as you saw earlier."},
    {"title": "7. Apply longest-prefix match", "detail": "Among every matching route, the most specific (longest prefix) one is selected - exactly the process from earlier in this story."},
    {"title": "8. Determine next hop", "detail": "The selected route specifies where to send the packet next - one specific neighboring device, not necessarily the final destination."},
    {"title": "9. Determine outgoing interface", "detail": "The route also specifies which physical/logical interface leads toward that next hop."},
    {"title": "10. Resolve next-hop link-layer address", "detail": "The router needs the next hop's MAC address to actually address a new Ethernet frame - this is exactly what ARP (covered in an earlier mission) provides on that local link."},
    {"title": "11. Construct a new outgoing frame", "detail": "A brand-new Ethernet frame is built, addressed to the next hop's MAC address - the original frame's header is gone, replaced entirely."},
    {"title": "12. Transmit", "detail": "The new frame is sent out the determined interface, toward the next hop - which will repeat this entire process itself if it's another router."},
]

_MAC_IP_HOPS = [
    {"hop": "PC → Router A", "src_mac": "PC", "dst_mac": "Router A", "src_ip": "PC", "dst_ip": "Server"},
    {"hop": "Router A → Router B", "src_mac": "Router A", "dst_mac": "Router B", "src_ip": "PC", "dst_ip": "Server"},
    {"hop": "Router B → Server", "src_mac": "Router B", "dst_mac": "Server", "src_ip": "PC", "dst_ip": "Server"},
]


def ttl_trace(initial_ttl: int, hop_count: int) -> list[dict[str, Any]]:
    """Return one entry per hop showing TTL before/after decrement, and
    whether the packet survives that hop. A pure simulation of TTL
    decrement - the actual arithmetic driving the rendered walkthrough.
    """
    trace = []
    current = initial_ttl
    for hop in range(1, hop_count + 1):
        before = current
        after = before - 1
        survives = after > 0
        trace.append({"hop": hop, "ttl_before": before, "ttl_after": after, "survives": survives})
        current = after
        if not survives:
            break
    return trace


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "complete_decision")
    renderer = {
        "complete_decision": _render_complete_decision,
        "mac_vs_ip": _render_mac_vs_ip,
        "ttl_traceroute": _render_ttl_traceroute,
        "rib_fib": _render_rib_fib,
    }.get(section)
    if renderer is None:
        st.error(f"Unknown packet_forwarding_simulator section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("packet_forwarding_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("packet_forwarding_instances", {})[instance_id] = True


# --- Section 1: Complete Decision -----------------------------------------


def _render_complete_decision(instance_id: str) -> None:
    st.markdown("#### 🧭 The Complete Router Decision")
    key = f"pfs_{instance_id}_decision"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Click through every step a router actually performs for one packet, in order.",
            why="Every piece you've learned so far (routing table, longest-prefix match, next hop) is one part of this exact sequence - seeing it all together should make the whole picture click.",
            look_for="Which steps you already understand well, and which ones feel newest.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.caption("Packet: Source 192.168.1.10, Destination 10.20.30.40, TTL 64")

    step_index = st.session_state.get(f"{key}_step", 0)
    col1, col2 = st.columns(2)
    with col1:
        if st.button("▶ Next step", key=f"{key}_next", disabled=step_index >= len(ROUTER_STEPS) - 1):
            st.session_state[f"{key}_step"] = step_index + 1
            st.rerun()
    with col2:
        if st.button("↺ Restart", key=f"{key}_restart"):
            st.session_state[f"{key}_step"] = 0
            st.rerun()

    for i, step in enumerate(ROUTER_STEPS[:step_index + 1]):
        with st.container(border=True):
            st.markdown(f"**{step['title']}**")
            st.caption(step["detail"])

    if step_index >= len(ROUTER_STEPS) - 1:
        guidance_panel.render_explanation(
            "Notice steps 5-7 are exactly the routing-table lookup and longest-prefix matching from "
            "earlier - and step 10 (resolving the next hop's MAC address) is exactly the ARP process "
            "from an earlier mission. Nothing here is a new mechanism on its own; this is those "
            "pieces working together in the order a real router actually uses them."
        )
    guidance_panel.render_next_step("One detail in steps 10-11 deserves its own close look: what changes about the packet at each hop, and what doesn't.")


# --- Section 2: MAC vs. IP --------------------------------------------


def _render_mac_vs_ip(instance_id: str) -> None:
    st.markdown("#### 🔑 MAC vs. IP: What Changes at Each Hop")
    guidance_panel.render_task_intro(
        "Compare the source/destination MAC and IP addresses at each of the three hops below.",
        why="This is one of the most common points of confusion when first learning routing - worth making completely explicit.",
        look_for="Which addresses change every hop, and which ones stay exactly the same the whole way.",
    )
    _mark_interacted(instance_id)

    for hop in _MAC_IP_HOPS:
        with st.container(border=True):
            st.markdown(f"**{hop['hop']}**")
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"Source MAC: `{hop['src_mac']}`  \nDestination MAC: `{hop['dst_mac']}`")
            with col2:
                st.markdown(f"Source IP: `{hop['src_ip']}`  \nDestination IP: `{hop['dst_ip']}`")

    st.success("The MAC addresses are different at every hop. The IP addresses never change, at any hop.")
    guidance_panel.render_explanation(
        "**MAC addresses are normally hop-by-hop, local to one physical link** - each router "
        "replaces the frame's source/destination MAC entirely, addressing the *new* frame to "
        "whatever device is next on that specific link. **The IP source and destination remain "
        "end-to-end** in this basic routed case - the packet is still fundamentally \"from the PC, "
        "to the Server\" no matter how many routers it crosses, because routing decisions are made "
        "by reading the IP header, not by rewriting it."
    )
    with st.expander("⚠️ An important exception: NAT"):
        st.markdown(
            "**Network Address Translation (NAT)** is a separate mechanism that genuinely *can* "
            "change source/destination IP addresses as a packet crosses a NAT device - deliberately "
            "kept outside this core routing simulator, since it's a distinct topic on its own. "
            "Everything shown here describes basic IP routing/forwarding *without* NAT involved."
        )
    guidance_panel.render_next_step("Now look at that TTL field from step 4 in more depth - it plays an important safety role.")


# --- Section 3: TTL & Traceroute -----------------------------------------


def _render_ttl_traceroute(instance_id: str) -> None:
    st.markdown("#### ⏳ TTL, Hop Limit, and Traceroute")
    key = f"pfs_{instance_id}_ttl"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Set a starting TTL and a number of router hops, and watch exactly when (or whether) the packet gets discarded.",
            why="TTL is directly connected to the routing-loop problem from the RIP section - it's the network's last line of defense against a packet circulating forever.",
            look_for="What happens once TTL reaches zero.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        initial_ttl = st.slider("Starting TTL", 1, 8, 4, key=f"{key}_initial")
    with col2:
        hops = st.slider("Router hops along the path", 1, 10, 6, key=f"{key}_hops")

    trace = ttl_trace(initial_ttl, hops)
    for entry in trace:
        icon = "✅" if entry["survives"] else "🚫"
        st.markdown(f"{icon} **Router {entry['hop']}:** TTL {entry['ttl_before']} → {entry['ttl_after']}")
    if not trace[-1]["survives"]:
        st.error(f"TTL reached 0 at router {trace[-1]['hop']} - the packet is discarded here, and never reaches the destination.")
    else:
        st.success("The packet survived every hop with TTL to spare.")

    guidance_panel.render_explanation(
        "IPv4 calls this field **TTL (Time To Live)**; IPv6 calls the equivalent field **Hop "
        "Limit** - same idea, different name. Every router along the path decrements it by exactly "
        "one; once it hits zero, the packet is discarded rather than forwarded again. This directly "
        "prevents a packet caught in a routing loop (like the one you saw in the RIP section) from "
        "circulating the network forever - it guarantees the packet eventually gets dropped instead."
    )

    st.markdown("###### Traceroute")
    st.caption(
        "Traceroute deliberately sends packets with TTL 1, then 2, then 3... - each one expires at "
        "successive routers, which (conceptually) send back a notification. This step-by-step "
        "expiration is how traceroute reveals each hop along a path, one router at a time."
    )
    st.markdown(f"`1. Router A` → `2. Router B` → `3. Router C` → `4. Router D` → `5. Destination`")
    with st.expander("⚠️ Traceroute's real limitations"):
        st.markdown(
            "Traceroute does **not** necessarily reveal a perfect, complete map: some routers don't "
            "reveal themselves at all, some rate-limit or filter the relevant responses entirely, "
            "return paths can be genuinely asymmetric (different from the forward path shown), and "
            "the displayed path may not exactly match what every other packet in the same "
            "conversation actually takes."
        )
    guidance_panel.render_next_step("One more architectural idea ties everything together: how a router organizes all its route sources.")


# --- Section 4: RIB vs. FIB --------------------------------------------

_ROUTE_SOURCES = ["Connected", "Static", "RIP", "OSPF", "BGP"]


def _render_rib_fib(instance_id: str) -> None:
    st.markdown("#### 🗂️ RIB vs. FIB")
    guidance_panel.render_task_intro(
        "Trace how routes from every source you've learned about end up in one final forwarding decision.",
        why="A router doesn't just have one flat list of routes - it has to combine routes from very different sources, then optimize the result for fast lookups.",
        look_for="How many different sources feed into just one forwarding decision.",
    )
    _mark_interacted(instance_id)

    st.code(
        " + ".join(_ROUTE_SOURCES)
        + "\n        ↓\nRouting information\n        ↓\nRIB / routing decision process\n        ↓\nForwarding information\n        ↓\nFIB\n        ↓\nFast packet lookup",
        language=None,
    )

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**RIB (Routing Information Base)**")
        st.caption("The conceptual collection of every route the router has learned, from every source, along with routing-decision logic for handling conflicts between sources.")
    with col2:
        st.markdown("**FIB (Forwarding Information Base)**")
        st.caption("An optimized structure containing only the routes actually selected for use - built from the RIB, specifically to make the high-speed longest-prefix-match lookup from earlier as fast as possible.")

    guidance_panel.render_explanation(
        "This mirrors the routing-vs-forwarding distinction from the very start of this story: the "
        "RIB is where *routing* (learning and comparing routes from every source) happens; the FIB "
        "is what actual *forwarding* (the per-packet lookup) uses. Separating them lets a router "
        "handle the potentially complex work of comparing routes from five different sources without "
        "slowing down the simple, extremely frequent lookup every single packet needs."
    )
    with st.expander("⚠️ This split isn't identical across every device"):
        st.markdown(
            "The RIB/FIB conceptual split is broadly universal, but exact architecture - what's "
            "implemented in software versus specialized hardware, how updates propagate between "
            "them - genuinely differs between vendors and device classes. The concept, not the exact "
            "implementation, is what matters here."
        )
    guidance_panel.render_next_step("With the full picture assembled, it's time for one independent investigation of your own.")