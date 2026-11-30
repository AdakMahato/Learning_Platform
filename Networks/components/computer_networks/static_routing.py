"""Static routing: manual configuration, failure, and why it doesn't scale.

    Story / Sandbox
          v
    Route-table state (this module) - a small list of route dicts per
    instance, plus simple packet-path simulation reusing
    components.computer_networks.routing_fundamentals.longest_prefix_match
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.routing_fundamentals import ip_in_network, longest_prefix_match

_INITIAL_ROUTES = [
    {"destination": "192.168.1.0", "prefix": 24, "next_hop": "connected", "interface": "LAN-A", "type": "Connected"},
]


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("static_routing_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"routes": [dict(r) for r in _INITIAL_ROUTES], "removed_route": None}
    return all_instances[instance_id]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "build_table")
    renderer = {
        "build_table": _render_build_table,
        "failure": _render_failure,
        "scaling": _render_scaling,
    }.get(section)
    if renderer is None:
        st.error(f"Unknown static_routing section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("static_routing_instances", {})


# --- Section 1: Build the table ------------------------------------------


def _render_build_table(instance_id: str) -> None:
    st.markdown("#### 🛠️ Static Route Editor")
    key = f"static_{instance_id}"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Add a static route for network 192.168.2.0/24, reachable via next hop 10.0.0.2 on interface WAN1.",
            why="Static routing means an administrator configures routes by hand - let's actually do it once, rather than just reading about it.",
            look_for="How the table and a test packet's result both change the moment you add the route.",
        )
    st.session_state[key] = True

    state = _get_state(instance_id)

    st.markdown("**Current routing table**")
    _render_table(state["routes"])

    with st.form(key=f"{key}_add_form"):
        st.markdown("**Add a static route**")
        col1, col2, col3, col4 = st.columns(4)
        dest = col1.text_input("Destination", value="192.168.2.0")
        prefix = col2.number_input("Prefix", min_value=0, max_value=32, value=24)
        next_hop = col3.text_input("Next hop", value="10.0.0.2")
        interface = col4.text_input("Interface", value="WAN1")
        submitted = st.form_submit_button("➕ Add Route")
        if submitted:
            state["routes"].append({
                "destination": dest, "prefix": int(prefix), "next_hop": next_hop,
                "interface": interface, "type": "Static",
            })
            st.rerun()

    st.markdown("**Test a packet**")
    test_dest = st.text_input("Destination IP to test", value="192.168.2.55", key=f"{key}_test")
    routes_as_tuples = [(r["destination"], r["prefix"]) for r in state["routes"]]
    best = longest_prefix_match(test_dest, routes_as_tuples)
    if best:
        matched_route = next(r for r in state["routes"] if (r["destination"], r["prefix"]) == best)
        st.success(f"Delivered via **{matched_route['next_hop']}** on **{matched_route['interface']}** (matched {best[0]}/{best[1]})")
    else:
        st.error(f"No route matches {test_dest} - this destination is currently unreachable.")

    guidance_panel.render_explanation(
        "The moment you added the route, it became eligible for longest-prefix matching against any "
        "packet - exactly the same lookup process from the previous section, now happening against "
        "a table you built yourself."
    )
    guidance_panel.render_next_step("See what happens to that same test packet if the route disappears.")


def _render_table(routes: list[dict[str, Any]]) -> None:
    if not routes:
        st.caption("(no routes)")
        return
    st.table({
        "Destination": [f"{r['destination']}/{r['prefix']}" for r in routes],
        "Next hop": [r["next_hop"] for r in routes],
        "Interface": [r["interface"] for r in routes],
        "Type": [r["type"] for r in routes],
    })


# --- Section 2: Failure ---------------------------------------------------


def _render_failure(instance_id: str) -> None:
    st.markdown("#### 🚫 Static Routing Failure")
    key = f"static_{instance_id}_fail"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Remove the static route you added, then test the same packet again.",
            why="Static routes don't fix themselves - if a route disappears (deleted, or the "
                "administrator never added a backup), the router has no other way to know about that path.",
            look_for="The exact failure message a router gives when no route matches at all.",
        )
    st.session_state[key] = True

    state = _get_state(instance_id)
    static_routes = [r for r in state["routes"] if r["type"] == "Static"]

    if not static_routes:
        st.info("Add a static route in the previous section first, then come back here to remove it.")
        return

    route_labels = [f"{r['destination']}/{r['prefix']} via {r['next_hop']}" for r in static_routes]
    to_remove = st.selectbox("Remove which route?", route_labels, key=f"{key}_select")

    if st.button("🗑️ Remove Route", key=f"{key}_remove"):
        index = route_labels.index(to_remove)
        removed = static_routes[index]
        state["routes"] = [r for r in state["routes"] if r is not removed]
        state["removed_route"] = removed
        st.rerun()

    if state["removed_route"]:
        removed = state["removed_route"]
        test_dest = "192.168.2.55" if removed["destination"] == "192.168.2.0" else removed["destination"]
        routes_as_tuples = [(r["destination"], r["prefix"]) for r in state["routes"]]
        best = longest_prefix_match(test_dest, routes_as_tuples)
        st.markdown(f"Testing `{test_dest}` again, now that `{removed['destination']}/{removed['prefix']}` is gone:")
        if best:
            st.warning(f"A less specific route still matches: {best[0]}/{best[1]} - check whether that's actually correct for this destination.")
        else:
            st.error(f"🚫 Destination unreachable - no route in the table matches {test_dest} anymore.")
        guidance_panel.render_explanation(
            "The router has no memory of the route beyond what's currently configured - once it's "
            "gone, that destination is simply unreachable until someone manually re-adds it. Nothing "
            "about static routing detects this or attempts to fix it automatically."
        )
        if st.button("↩️ Restore the route", key=f"{key}_restore"):
            state["routes"].append(removed)
            state["removed_route"] = None
            st.rerun()

    guidance_panel.render_next_step("This raises a real question: what happens as a network grows far beyond 2 routers?")


# --- Section 3: Why static routing doesn't scale --------------------------

_SCALING_DATA = [
    {"routers": 2, "routes_per_router": 1, "total_config_lines": 2},
    {"routers": 5, "routes_per_router": 4, "total_config_lines": 20},
    {"routers": 10, "routes_per_router": 9, "total_config_lines": 90},
    {"routers": 20, "routes_per_router": 19, "total_config_lines": 380},
]


def _render_scaling(instance_id: str) -> None:
    st.markdown("#### 📈 Why Static Routing Doesn't Scale")
    _get_state(instance_id)  # marks this instance as viewed, for is_complete()
    guidance_panel.render_task_intro(
        "Look at how many static routes a fully-connected network needs, as the router count grows.",
        why="Two routers is easy to configure by hand. Real campus and enterprise networks aren't two routers.",
        look_for="How fast the total configuration effort grows compared to the number of routers.",
    )
    st.markdown("Assuming every router needs a route to every other router's network (worst case):")
    st.table({
        "Routers": [d["routers"] for d in _SCALING_DATA],
        "Routes needed per router": [d["routes_per_router"] for d in _SCALING_DATA],
        "Total static route entries": [d["total_config_lines"] for d in _SCALING_DATA],
    })
    st.caption("For N fully-connected routers: each needs routes to the other (N-1) networks, so total entries grow roughly with N x (N-1).")

    st.warning(
        "Now imagine one link fails in the 20-router case. Every route that depended on that link "
        "needs to be manually found and repaired, on every affected router, by hand - with no "
        "automatic detection that anything even broke."
    )
    guidance_panel.render_explanation(
        "Static routing's core limitation isn't that it doesn't work - it's that it doesn't "
        "*scale* or *adapt*. Every route, and every fix to every route, requires a human. That's "
        "exactly the gap dynamic routing protocols were built to close: routers that can discover "
        "and adapt to their own topology automatically."
    )
    guidance_panel.render_next_step("Time to see what dynamic routing actually looks like, starting with distance-vector routing.")