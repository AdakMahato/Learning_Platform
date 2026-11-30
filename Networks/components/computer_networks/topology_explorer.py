"""Network topology explorer.

A guided comparison of the five classic network topologies - bus, ring,
star, mesh, and tree - built entirely on the existing Network Graph
component for visualization and fault-injection (fail a link, fail a
device, check connectivity), rather than a new graph renderer. This
module owns only the topology layouts themselves and the narrative
framing around each one.

    Story / Sandbox
          v
    Topology layouts (this module) - plain node/link data per topology,
    no simulation logic of its own
          v
    components.computer_networks.network_graph - the actual graph model, rendering, and
    guided fail/restore/connectivity-check controls, reused unchanged

Every topology's node positions are hinted so the rendered layout
resembles its textbook shape (a line for bus, a circle for ring, a hub-
and-spoke for star, and so on) - network_graph lays out nodes from
whatever positions/links it's given, so no new layout engine is needed.
"""

from __future__ import annotations

import math
from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks import network_graph

# --- Topology layouts (pure data) ---------------------------------------


def _bus_topology() -> dict[str, Any]:
    nodes = [{"id": f"pc{i}", "type": "host", "label": f"PC {i}", "x": i * 2.0, "y": 0.0} for i in range(1, 6)]
    links = [{"source": f"pc{i}", "target": f"pc{i+1}", "type": "ethernet"} for i in range(1, 5)]
    return {"nodes": nodes, "links": links}


def _ring_topology() -> dict[str, Any]:
    count = 5
    nodes = []
    for i in range(count):
        angle = 2 * math.pi * i / count
        nodes.append({
            "id": f"pc{i+1}", "type": "host", "label": f"PC {i+1}",
            "x": math.cos(angle) * 2, "y": math.sin(angle) * 2,
        })
    links = [{"source": f"pc{i+1}", "target": f"pc{(i+1) % count + 1}", "type": "ethernet"} for i in range(count)]
    return {"nodes": nodes, "links": links}


def _star_topology() -> dict[str, Any]:
    nodes = [{"id": "switch", "type": "switch", "label": "Switch", "x": 0.0, "y": 0.0}]
    links = []
    for i in range(1, 5):
        angle = 2 * math.pi * i / 4
        nodes.append({
            "id": f"pc{i}", "type": "host", "label": f"PC {i}",
            "x": math.cos(angle) * 2.5, "y": math.sin(angle) * 2.5,
        })
        links.append({"source": "switch", "target": f"pc{i}", "type": "ethernet"})
    return {"nodes": nodes, "links": links}


def _mesh_topology() -> dict[str, Any]:
    positions = {"a": (-1.5, 1.5), "b": (1.5, 1.5), "c": (-1.5, -1.5), "d": (1.5, -1.5)}
    nodes = [{"id": nid, "type": "host", "label": f"PC {nid.upper()}", "x": x, "y": y}
             for nid, (x, y) in positions.items()]
    ids = list(positions.keys())
    links = [{"source": ids[i], "target": ids[j], "type": "ethernet"}
             for i in range(len(ids)) for j in range(i + 1, len(ids))]
    return {"nodes": nodes, "links": links}


def _tree_topology() -> dict[str, Any]:
    nodes = [
        {"id": "core", "type": "router", "label": "Core Switch", "x": 0.0, "y": 2.0},
        {"id": "dist_a", "type": "switch", "label": "Distribution A", "x": -1.5, "y": 1.0},
        {"id": "dist_b", "type": "switch", "label": "Distribution B", "x": 1.5, "y": 1.0},
        {"id": "access_a1", "type": "switch", "label": "Access A1", "x": -2.2, "y": 0.0},
        {"id": "access_a2", "type": "switch", "label": "Access A2", "x": -0.8, "y": 0.0},
        {"id": "access_b1", "type": "switch", "label": "Access B1", "x": 0.8, "y": 0.0},
        {"id": "access_b2", "type": "switch", "label": "Access B2", "x": 2.2, "y": 0.0},
    ]
    links = [
        {"source": "core", "target": "dist_a", "type": "ethernet"},
        {"source": "core", "target": "dist_b", "type": "ethernet"},
        {"source": "dist_a", "target": "access_a1", "type": "ethernet"},
        {"source": "dist_a", "target": "access_a2", "type": "ethernet"},
        {"source": "dist_b", "target": "access_b1", "type": "ethernet"},
        {"source": "dist_b", "target": "access_b2", "type": "ethernet"},
    ]
    return {"nodes": nodes, "links": links}


TOPOLOGIES: dict[str, dict[str, Any]] = {
    "bus": {
        "label": "Bus", "layout": _bus_topology,
        "intro": "One shared cable that every device connects directly to - the simplest possible layout.",
        "task": "Fail one of the links in the middle of the line, then check connectivity between a PC on the left end and a PC on the right end.",
        "why": "We want to see exactly how a single shared cable reacts when part of it breaks.",
        "look_for": "Whether devices on opposite sides of the break can still reach each other.",
        "explanation": (
            "A bus topology has no alternate path - every device shares the exact same physical "
            "cable, so a single break splits the network into two isolated groups that can no longer "
            "reach each other at all."
        ),
        "learn_more": (
            "**Advantages:** very little cable needed, simple to set up for a small network. "
            "**Disadvantages:** a single cable fault can take down the whole network (or split it), "
            "and every device shares the same capacity - more devices means more contention. "
            "**Scalability:** poor - adding devices means tapping into the shared cable, and "
            "performance degrades as more devices share it. **Fault tolerance:** very low - this is "
            "largely a historical topology today for exactly this reason."
        ),
    },
    "ring": {
        "label": "Ring", "layout": _ring_topology,
        "intro": "Each device connects to exactly two neighbors, forming a closed loop - data travels around the ring.",
        "task": "Fail one link in the ring, then check connectivity between two devices that are still connected to each other only via the long way around.",
        "why": "A ring has two paths between any two points in normal operation - let's see what happens when one is cut.",
        "look_for": "Whether the remaining single path can still carry traffic all the way around.",
        "explanation": (
            "Unlike a bus, breaking one link in a ring doesn't necessarily disconnect anything - "
            "traffic can still go the long way around through the remaining connections. But if a "
            "*second* link fails, the ring can split into two pieces, just like a bus."
        ),
        "learn_more": (
            "**Circular communication:** each device passes data along to its neighbor. Historically, "
            "some ring networks used **token passing** - a small control message ('token') that a "
            "device must hold before it's allowed to transmit, avoiding collisions predictably. "
            "**Predictable access:** with token passing, every device gets a fair, bounded-wait turn. "
            "**Fault sensitivity:** a single break is often survivable (traffic reroutes the other "
            "way), but a second break can isolate part of the ring."
        ),
    },
    "star": {
        "label": "Star", "layout": _star_topology,
        "intro": "Every device connects individually to one central point - almost always a switch in modern networks.",
        "task": "First fail the link to a single PC and check the effect. Then restore it and fail the switch itself instead.",
        "why": "A star topology has two very different kinds of failure - we want to see both.",
        "look_for": "How a single-device failure compares to a central-device failure.",
        "explanation": (
            "Losing the link to one PC only affects that one PC - everyone else keeps working "
            "normally. But losing the central switch takes down the *entire* network at once, "
            "since every device's only path runs through it."
        ),
        "learn_more": (
            "**Centralized architecture:** all traffic passes through one central device. "
            "**Fault isolation:** a single cable or device failure at the edge only affects that one "
            "device - a major practical advantage over bus and ring. **Modern Ethernet design:** this "
            "is the topology almost every real office, classroom, or home network actually uses today "
            "- what you'll encounter in real networks is a star (or, as covered next, a tree of stars)."
        ),
    },
    "mesh": {
        "label": "Mesh", "layout": _mesh_topology,
        "intro": "Every device connects directly to every other device - maximum redundancy, at the cost of a lot of cabling.",
        "task": "Fail two or three links at once (not all of them), then check connectivity between two devices whose direct link you failed.",
        "why": "A full mesh has many alternate paths - let's see how much failure it actually takes before communication breaks.",
        "look_for": "Whether two devices can still reach each other through a third device, even with their direct link down.",
        "explanation": (
            "Because every device has a direct connection to every other device, losing any single "
            "link still leaves an alternate path through a third device - communication continues "
            "using a route that just takes one extra hop."
        ),
        "learn_more": (
            "**Redundancy:** multiple independent paths between any two devices. **Reliability:** "
            "extremely high - many simultaneous failures are needed before two devices are actually "
            "cut off from each other. **Multiple paths:** this exact idea - that a network can route "
            "around a failure - becomes central when you study **routing** next: routers make "
            "real-time decisions about which of several available paths to use."
        ),
    },
    "tree": {
        "label": "Tree", "layout": _tree_topology,
        "intro": "A hierarchical structure - a core connects to distribution points, which connect to access points, which connect to end devices.",
        "task": "Fail an access-layer link, then fail a distribution-layer link, and compare how much of the network each one affects.",
        "why": "A tree's hierarchy means failures at different levels have very different consequences.",
        "look_for": "How many devices become unreachable in each case.",
        "explanation": (
            "Failing a link low in the hierarchy (access layer) only affects the devices below that "
            "specific point. Failing a link higher up (distribution layer) affects everything "
            "beneath it - an entire branch of the tree, not just one device."
        ),
        "learn_more": (
            "**Hierarchical design:** a tree is really a structured combination of stars - each "
            "distribution switch is the center of its own local star, and those stars connect up to "
            "a core. **Enterprise networks:** this layered core/distribution/access structure is the "
            "standard design pattern for real enterprise and campus networks. **Campus networks:** "
            "the university's own network - connecting the main building, the new engineering "
            "building, and everything inside each of them - is naturally a tree, exactly like the "
            "diagram above."
        ),
    },
}

COMPARISON_ROWS: list[dict[str, Any]] = [
    {"criterion": "Cost", "bus": "Low", "ring": "Low-Medium", "star": "Medium", "mesh": "Very high", "tree": "Medium-High"},
    {"criterion": "Reliability", "bus": "Low", "ring": "Medium", "star": "Medium-High", "mesh": "Very high", "tree": "High"},
    {"criterion": "Scalability", "bus": "Poor", "ring": "Poor-Medium", "star": "Good", "mesh": "Poor (grows fast)", "tree": "Very good"},
    {"criterion": "Complexity", "bus": "Very simple", "ring": "Simple", "star": "Simple", "mesh": "Very complex", "tree": "Moderate"},
    {"criterion": "Maintenance", "bus": "Hard (shared cable)", "ring": "Moderate", "star": "Easy (isolated faults)", "mesh": "Hard (many links)", "tree": "Moderate-Easy"},
]


def render(config: dict[str, Any] | None = None) -> None:
    """Render the topology explorer.

    config:
        instance_id: namespaces state (default "default").
        section: which topology to show ("bus", "ring", "star", "mesh",
            "tree"), or "comparison" for the side-by-side table.
            Default "bus".
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "bus")

    if section == "comparison":
        _render_comparison(instance_id)
    elif section in TOPOLOGIES:
        _render_topology(instance_id, section)
    else:
        st.error(f"Unknown topology section: '{section}'")


def _render_topology(instance_id: str, topology_id: str) -> None:
    topology = TOPOLOGIES[topology_id]
    st.markdown(f"#### 🔗 {topology['label']} Topology")
    key = f"topology_{instance_id}_{topology_id}"

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            topology["task"], why=topology["why"], look_for=topology["look_for"],
        )
    st.caption(topology["intro"])
    st.session_state[key] = True
    _mark_interacted(instance_id)

    graph_instance_id = f"{instance_id}_{topology_id}_graph"
    network_graph.render({**topology["layout"](), "instance_id": graph_instance_id, "guided": False})

    guidance_panel.render_explanation(topology["explanation"])
    with st.expander("📖 Learn more"):
        st.markdown(topology["learn_more"])


def _render_comparison(instance_id: str) -> None:
    st.markdown("#### 📊 Topology Comparison")
    guidance_panel.render_task_intro(
        "Compare all five topologies side by side across the criteria that actually drive real "
        "network design decisions.",
        why="No topology wins on every criterion - the right choice always depends on which "
            "trade-offs actually matter for a given situation.",
    )
    _mark_interacted(instance_id)

    criteria = [row["criterion"] for row in COMPARISON_ROWS]
    table = {"Criterion": criteria}
    for topo_id, topo in TOPOLOGIES.items():
        table[topo["label"]] = [row[topo_id] for row in COMPARISON_ROWS]
    st.table(table)

    with st.expander("📖 Learn more: why star (and tree, its natural extension) dominates real networks"):
        st.markdown(
            "Star (and tree, which is really many stars connected hierarchically) offers the best "
            "practical balance: single-device failures stay isolated, adding a new device is "
            "straightforward, and cabling cost stays reasonable - which is exactly why it's what "
            "real offices, campuses, and homes actually use, even though mesh is technically more "
            "reliable and bus is technically cheaper."
        )


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("topology_explorer_instances", {}).get(instance_id)
    return bool(state and state.get("interacted"))


def _mark_interacted(instance_id: str) -> None:
    all_instances = st.session_state.setdefault("topology_explorer_instances", {})
    all_instances.setdefault(instance_id, {})["interacted"] = True