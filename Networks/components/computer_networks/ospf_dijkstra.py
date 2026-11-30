"""OSPF and Dijkstra's shortest-path algorithm.

    Story / Sandbox
          v
    Pure graph/Dijkstra functions (this module) - a real, general
    implementation of Dijkstra's algorithm with a full step-by-step trace,
    plus the OSPF cost formula
          v
    Streamlit rendering - link-state concept, cost calculator, algorithm
    walkthrough, and routing-table construction from the result
"""

from __future__ import annotations

import heapq
from typing import Any

import streamlit as st

from components import guidance_panel

# --- Pure graph / Dijkstra implementation (no Streamlit) -------------------

Graph = dict[str, dict[str, float]]

SAMPLE_GRAPH: Graph = {
    "A": {"B": 5, "D": 2},
    "B": {"A": 5, "C": 3, "D": 10},
    "C": {"B": 3, "D": 3},
    "D": {"A": 2, "B": 10, "C": 3},
}


def ospf_cost(reference_bandwidth_mbps: float, interface_bandwidth_mbps: float) -> float:
    """OSPF's standard cost formula: reference bandwidth / interface
    bandwidth. Both must be in the same units (Mbps here).
    """
    if interface_bandwidth_mbps <= 0:
        return float("inf")
    return reference_bandwidth_mbps / interface_bandwidth_mbps


def dijkstra_with_trace(graph: Graph, source: str) -> tuple[dict[str, float], dict[str, str | None], list[dict[str, Any]]]:
    """A real, general implementation of Dijkstra's algorithm.

    Returns (final_distances, previous_hop, trace) where trace is a list
    of step dicts, one per node visited, each recording exactly what the
    algorithm did at that step - the actual state driving the story's
    displayed calculations, not narration written separately from the math.
    """
    distances: dict[str, float] = {node: float("inf") for node in graph}
    distances[source] = 0
    previous: dict[str, str | None] = {node: None for node in graph}
    visited: set[str] = set()
    trace: list[dict[str, Any]] = []

    heap: list[tuple[float, str]] = [(0, source)]
    while heap:
        current_distance, current_node = heapq.heappop(heap)
        if current_node in visited:
            continue
        visited.add(current_node)

        relaxations = []
        for neighbor, weight in graph.get(current_node, {}).items():
            if neighbor in visited:
                continue
            candidate = current_distance + weight
            improved = candidate < distances[neighbor]
            relaxations.append({
                "neighbor": neighbor, "edge_weight": weight, "candidate": candidate,
                "previous_distance": distances[neighbor], "improved": improved,
            })
            if improved:
                distances[neighbor] = candidate
                previous[neighbor] = current_node
                heapq.heappush(heap, (candidate, neighbor))

        trace.append({
            "node": current_node, "distance": current_distance, "relaxations": relaxations,
        })

    return distances, previous, trace


def path_to(previous: dict[str, str | None], target: str) -> list[str]:
    path = []
    node: str | None = target
    while node is not None:
        path.append(node)
        node = previous.get(node)
    return list(reversed(path))


# --- Section registry --------------------------------------------------


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "link_state_intro")
    renderer = {
        "link_state_intro": _render_link_state_intro,
        "cost_calculator": _render_cost_calculator,
        "dijkstra": _render_dijkstra,
        "routing_table": _render_routing_table,
    }.get(section)
    if renderer is None:
        st.error(f"Unknown ospf_dijkstra section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("ospf_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("ospf_instances", {})[instance_id] = True


# --- Section 1: Link-State Intro ------------------------------------------


def _render_link_state_intro(instance_id: str) -> None:
    st.markdown("#### 🗺️ Link-State Routing")
    guidance_panel.render_task_intro(
        "Compare how distance-vector and link-state routers each describe what they know.",
        why="RIP's approach (distance-vector) isn't the only way to build a routing table - link-state takes a fundamentally different strategy.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Distance-vector (RIP)**")
        st.info("\"Here is the destination, and the cost I believe I can reach it with.\"")
        st.caption("A router only knows what its neighbors tell it - not the shape of the whole network.")
    with col2:
        st.markdown("**Link-state (OSPF)**")
        st.info("\"Here is what I know about my own directly connected links.\"")
        st.caption("Every router shares this with every other router, so each one can build a complete picture of the topology, independently.")

    with st.expander("📖 Learn more: node, edge, weight, path"):
        st.markdown(
            "Link-state routing naturally describes a network as a **graph**: each router is a "
            "**node**, each link between two routers is an **edge**, and each edge has a **weight** "
            "(cost) reflecting how expensive that link is to use. A **path** is any sequence of "
            "edges connecting two nodes - the **shortest path** is the one with the lowest total "
            "weight, which is exactly what Dijkstra's algorithm calculates."
        )
    guidance_panel.render_next_step("See how routers actually build and share this topology information, before calculating anything.")


# --- Section 2: OSPF Cost Calculator ---------------------------------------


def _render_cost_calculator(instance_id: str) -> None:
    st.markdown("#### 🧮 OSPF Cost Calculator")
    key = f"ospf_{instance_id}_cost"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Change the interface bandwidth below and watch OSPF's cost recalculate.",
            why="Before running Dijkstra, you need real edge weights to work with - this is exactly how OSPF derives them.",
            look_for="How cost goes *down* as bandwidth goes *up* - a faster link is cheaper to use.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    reference_bw = st.selectbox("Reference bandwidth (this simulator's configured value)", [100], key=f"{key}_ref")
    st.caption(f"Reference bandwidth = {reference_bw} Mbps for this simulator's configuration.")
    interface_bw = st.select_slider("Interface bandwidth (Mbps)", options=[10, 100, 1000, 10000], value=100, key=f"{key}_iface")

    cost = ospf_cost(reference_bw, interface_bw)
    st.markdown("**Calculation**")
    st.code(f"Cost = reference bandwidth / interface bandwidth\n     = {reference_bw} / {interface_bw}\n     = {cost:g}", language=None)
    st.metric("OSPF cost", f"{cost:g}")

    guidance_panel.render_explanation(
        f"With this reference bandwidth, a {interface_bw} Mbps interface gets cost {cost:g} - "
        "faster interfaces get proportionally lower cost, meaning Dijkstra will prefer them, "
        "exactly the intuition that faster links should be preferred paths."
    )
    with st.expander("⚠️ Important: this reference bandwidth is not universal"):
        st.markdown(
            "100 Mbps is a very common **default** reference bandwidth in real OSPF implementations, "
            "but it's explicitly **configurable** - and modern networks with many links at 1 Gbps or "
            "faster often raise it, since every link at or above the reference bandwidth otherwise "
            "gets the same minimum cost, losing the ability to distinguish between them. There is no "
            "single reference bandwidth that's correct for every network."
        )
    guidance_panel.render_next_step("With real edge costs in hand, it's time to actually calculate shortest paths.")


# --- Section 3: Dijkstra --------------------------------------------------


def _render_dijkstra(instance_id: str) -> None:
    st.markdown("#### 🧭 Dijkstra's Shortest-Path Algorithm")
    key = f"ospf_{instance_id}_dijkstra"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Pick a source router, then step through the algorithm one node at a time.",
            why="This is the actual calculation OSPF performs internally to build its routing table from the topology it has learned.",
            look_for="How each step either confirms a node's final shortest distance, or improves (relaxes) a neighbor's tentative distance.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Network graph** (edge weights shown)")
    st.code("A --5-- B\nA --2-- D\nB --3-- C\nB --10-- D\nC --3-- D", language=None)

    source = st.selectbox("Source router", list(SAMPLE_GRAPH.keys()), key=f"{key}_source")
    distances, previous, trace = dijkstra_with_trace(SAMPLE_GRAPH, source)

    step_state_key = f"{key}_step_{source}"
    if step_state_key not in st.session_state:
        st.session_state[step_state_key] = 0
    current_step = st.session_state[step_state_key]

    col1, col2 = st.columns(2)
    with col1:
        if st.button("▶ Next step", key=f"{key}_next", disabled=current_step >= len(trace)):
            st.session_state[step_state_key] += 1
    with col2:
        if st.button("↺ Restart", key=f"{key}_restart"):
            st.session_state[step_state_key] = 0

    running_distances = {node: float("inf") for node in SAMPLE_GRAPH}
    running_distances[source] = 0

    for step in trace[:st.session_state[step_state_key]]:
        st.markdown(f"**Visiting {step['node']}** (confirmed distance: {step['distance']:g})")
        for relax in step["relaxations"]:
            arrow = "✅ updated" if relax["improved"] else "unchanged (not shorter)"
            st.markdown(
                f"- Edge {step['node']}→{relax['neighbor']} (weight {relax['edge_weight']:g}): "
                f"candidate = {step['distance']:g} + {relax['edge_weight']:g} = {relax['candidate']:g} "
                f"vs. current {relax['previous_distance'] if relax['previous_distance'] != float('inf') else '∞'} → {arrow}"
            )
            if relax["improved"]:
                running_distances[relax["neighbor"]] = relax["candidate"]

    st.markdown("**Distance table**")
    st.table({
        "Node": list(SAMPLE_GRAPH.keys()),
        "Distance from " + source: [
            (f"{running_distances[n]:g}" if running_distances[n] != float("inf") else "∞")
            for n in SAMPLE_GRAPH
        ],
    })

    if st.session_state[step_state_key] >= len(trace):
        guidance_panel.render_explanation(
            "At every step, the algorithm picks the unvisited node with the smallest confirmed "
            "distance, then checks (\"relaxes\") each of its neighbors: is going through this node "
            "actually shorter than whatever path we already knew about? If so, update it. Repeating "
            "this until every node is visited guarantees the shortest distance to each one - this is "
            "exactly what OSPF runs against its learned topology to build its routing table."
        )
    guidance_panel.render_next_step("See how this final distance table turns into actual routing table entries.")


# --- Section 4: Routing Table Construction ---------------------------------


def _render_routing_table(instance_id: str) -> None:
    st.markdown("#### 📋 From Shortest Paths to a Routing Table")
    guidance_panel.render_task_intro(
        "Pick a destination router and see exactly how its routing table entry was derived.",
        why="Dijkstra's output (a distance table) isn't itself a routing table - one more step turns it into one.",
        look_for="How the 'next hop' is the second node in the full shortest path, not the destination itself.",
    )
    _mark_interacted(instance_id)

    source = "A"
    distances, previous, _ = dijkstra_with_trace(SAMPLE_GRAPH, source)
    destinations = [n for n in SAMPLE_GRAPH if n != source]
    destination = st.selectbox("Destination router", destinations, key=f"ospf_{instance_id}_dest")

    full_path = path_to(previous, destination)
    next_hop = full_path[1] if len(full_path) > 1 else destination

    st.markdown(f"**Shortest path from {source}:** `{' → '.join(full_path)}`")
    st.markdown(f"**Total cost:** {distances[destination]:g}")

    st.table({
        "Destination": [f"{destination}'s network"],
        "Cost": [f"{distances[destination]:g}"],
        "Next hop": [next_hop],
        "Interface": [f"toward {next_hop}"],
    })

    guidance_panel.render_explanation(
        f"The routing table only needs the **next hop** ({next_hop}), not the entire path - {source} "
        f"doesn't need to remember every remaining router between itself and {destination}, only "
        "which direction to send the packet next. Every router along the way makes this exact same "
        "kind of decision independently, using its own Dijkstra calculation over the same "
        "topology information."
    )
    guidance_panel.render_next_step("With static, RIP, and OSPF all covered, it's worth comparing them directly.")