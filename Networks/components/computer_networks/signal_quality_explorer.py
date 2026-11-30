"""Educational long-range wireless explorer.

Three related sections - point-to-point microwave, satellite, and
cellular - grouped in one module since all three solve the same broad
problem (wireless connectivity over distances far beyond typical Wi-Fi
range) with genuinely different trade-offs. Built on top of existing
pieces:

    Mission / Sandbox / Story
          v
    Cellular handover state (this module) - the only genuinely stateful
    piece here; microwave/satellite are guided comparisons, not
    simulations
          v
    components.computer_networks.term_browser - drives the GEO vs. LEO satellite comparison
          v
    components.guidance_panel - framing throughout

This module does not simulate real link budgets, orbital mechanics, or
actual RF propagation - microwave/satellite/cellular are explained and
compared conceptually, with the one interactive simulation (cellular
handover) being a simple, clearly-labeled state model, not a physical one.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks import term_browser

SATELLITE_ORBITS: list[dict[str, Any]] = [
    {
        "id": "geo", "icon": "🛰️", "name": "GEO (Geostationary)",
        "tagline": "A single satellite far above the equator, appearing fixed in the sky.",
        "role": "Wide, fixed coverage from one satellite", "scope": "~35,786 km altitude",
        "example": "Traditional satellite TV and older satellite internet services",
        "details": (
            "A GEO satellite orbits at an altitude (~35,786 km) where its orbital period exactly "
            "matches Earth's rotation, so it appears stationary relative to a point on the ground. "
            "One GEO satellite can cover a huge area, but that huge distance means a much longer "
            "round trip for a signal - a real latency cost, not eliminated by better equipment. "
            "Well-suited for broadcast-style services (TV) and connectivity in remote areas with no "
            "other infrastructure, less ideal for latency-sensitive applications."
        ),
    },
    {
        "id": "leo", "icon": "🌍", "name": "LEO (Low Earth Orbit)",
        "tagline": "Many satellites much closer to Earth, moving quickly across the sky.",
        "role": "Lower latency, requires a large constellation", "scope": "~500-2,000 km altitude",
        "example": "Modern LEO broadband satellite internet constellations",
        "details": (
            "LEO satellites orbit much closer to Earth (roughly 500-2,000 km, versus GEO's ~35,786 km), "
            "which means a much shorter round trip and correspondingly lower latency. The trade-off: "
            "any single LEO satellite is only overhead briefly, so a usable service needs a large "
            "constellation of many satellites and ground stations handing off coverage continuously - "
            "genuinely more complex than one fixed GEO satellite, but increasingly practical with "
            "modern satellite manufacturing and launch costs."
        ),
    },
]


def render(config: dict[str, Any] | None = None) -> None:
    """Render one section of the long-range wireless explorer.

    config:
        instance_id: namespaces state (default "default").
        section: "microwave" (default), "satellite", or "cellular".
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "microwave")

    if section == "satellite":
        _render_satellite(instance_id)
    elif section == "cellular":
        _render_cellular(instance_id)
    else:
        _render_microwave(instance_id)


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("long_range_wireless_instances", {}).get(instance_id)
    return bool(state and state.get("interacted"))


def _mark_interacted(instance_id: str) -> None:
    all_instances = st.session_state.setdefault("long_range_wireless_instances", {})
    all_instances.setdefault(instance_id, {})["interacted"] = True


# --- Section 1: Point-to-Point Microwave --------------------------------


def _render_microwave(instance_id: str) -> None:
    st.markdown("#### 🗼 Point-to-Point Microwave")
    guidance_panel.render_task_intro(
        "Unlike Wi-Fi's broad coverage area, point-to-point microwave focuses a radio signal "
        "tightly between two specific locations.",
        why="It's a common, cost-effective way to connect two buildings or sites where running "
            "cable isn't practical - exactly the kind of decision the campus story will eventually "
            "ask you to make.",
        look_for="What happens to the link when an obstacle blocks the direct line between the two towers.",
    )
    st.code("Tower A  ))))))))))  Tower B", language=None)

    obstacle = st.toggle("Introduce an obstacle (e.g. a new building) directly between the towers", key=f"lrw_{instance_id}_mw_obstacle")
    _mark_interacted(instance_id)

    if obstacle:
        st.error(
            "🚫 With an obstacle now blocking the direct path, the link fails (or degrades severely) - "
            "point-to-point microwave generally requires clear **line of sight** between the two antennas."
        )
    else:
        st.success("✅ Clear line of sight - the link works as expected.")

    guidance_panel.render_observation(
        "The link's success depends entirely on whether the direct path between the two antennas stays clear."
    )
    guidance_panel.render_explanation(
        "Microwave frequencies used for these links travel in a fairly direct, narrow beam, and don't "
        "bend around obstacles the way lower-frequency signals sometimes can - a tree growing tall "
        "enough, or a new building constructed between two towers, can break a previously-working link."
    )
    with st.expander("📖 Learn more: alignment, distance, and weather"):
        st.markdown(
            "Beyond a clear obstacle, point-to-point microwave links also need careful **alignment** - "
            "the antennas must point precisely at each other, not just have a generally clear path. "
            "**Distance** affects signal strength like any wireless link. Certain weather conditions "
            "(heavy rain, in particular, for higher-frequency microwave links) can also degrade "
            "performance, an environmental consideration ground-based cable doesn't share. Despite "
            "these requirements, microwave remains a common, relatively fast-to-deploy option for "
            "**backhaul** (connecting a site back to the main network) and building-to-building links."
        )
    guidance_panel.render_next_step("Compare this against satellite, which solves distance very differently.")


# --- Section 2: Satellite (reuses term_browser) -------------------------


def _render_satellite(instance_id: str) -> None:
    st.markdown("#### 🛰️ Satellite")
    guidance_panel.render_task_intro(
        "Compare two fundamentally different satellite orbit choices for network connectivity.",
        why="Orbit choice is a genuine engineering trade-off between coverage simplicity and latency - "
            "not a solved problem with one obviously correct answer.",
        look_for="How altitude relates to both coverage area and how far a signal has to travel.",
    )
    st.markdown(
        "```\n"
        "GEO:\n"
        "Ground -> far-away satellite -> Ground\n\n"
        "LEO:\n"
        "Ground -> lower orbit -> Ground\n"
        "```"
    )
    _mark_interacted(instance_id)

    term_browser.render({"instance_id": f"{instance_id}_orbits", "mode": "cards", "terms": SATELLITE_ORBITS})

    with st.expander("📖 Learn more: orbit isn't the only factor in latency"):
        st.markdown(
            "Altitude strongly influences round-trip latency, but it isn't the only factor - the "
            "distance from the ground station to the satellite, the number of hops through a "
            "constellation's own network, and processing at each ground station all contribute too. "
            "Orbit choice sets a strong baseline, not an exact guarantee."
        )
    guidance_panel.render_next_step("Compare against cellular, which uses many ground-based cells rather than orbiting satellites.")


# --- Section 3: Cellular -----------------------------------------------


def _get_cellular_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("cellular_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"cell": "A"}
    return all_instances[instance_id]


def _render_cellular(instance_id: str) -> None:
    st.markdown("#### 📱 Cellular")
    guidance_panel.render_task_intro(
        "Move a phone from one cell's coverage area to another and watch what has to happen for "
        "the connection to stay alive.",
        why="Cellular networks cover wide, often mobile areas by dividing geography into many "
            "overlapping cells rather than one giant coverage zone - understanding why requires "
            "seeing a handover happen.",
        look_for="What has to happen at the exact moment the phone crosses from one cell into the next.",
    )
    st.code("       Cell A       Cell B\n         📡           📡\n        /  \\         /  \\\n       📱  📱       📱  📱", language=None)

    state = _get_cellular_state(instance_id)
    _mark_interacted(instance_id)

    if st.button("📱 Move phone to the other cell", key=f"lrw_{instance_id}_handover"):
        state["cell"] = "B" if state["cell"] == "A" else "A"

    st.markdown(f"**Phone is currently in Cell {state['cell']}, served by that cell's base station.**")

    with st.expander("📖 Learn more: cell, base station, handover"):
        st.markdown(
            "- **Cell** - one base station's coverage area; the network is built from many overlapping "
            "cells rather than one enormous coverage zone.\n"
            "- **Base station** - the fixed infrastructure (often called a \"cell tower\") that serves "
            "every device currently within its cell.\n"
            "- **Handover** - the process of transferring an active connection from one base station to "
            "the next as a device physically moves between cells, ideally without the user ever "
            "noticing an interruption.\n\n"
            "`Cell A -> handover -> Cell B`"
        )

    st.markdown("###### 4G LTE and 5G, briefly")
    st.markdown(
        "**4G LTE** and **5G** are cellular generations, each improving on **capacity** (more data, "
        "more simultaneously connected devices), **mobility** (reliable handover even at higher "
        "speeds), and, for 5G specifically, much lower **latency** goals than earlier generations - "
        "important for applications like real-time control systems, not just faster downloads."
    )
    with st.expander("📖 Deep dive: massive MIMO, network slicing, edge computing (optional)"):
        st.markdown(
            "These are **not** prerequisites for understanding basic cellular connectivity above - "
            "optional context for later. **Massive MIMO** uses a very large number of antenna elements "
            "at the base station to serve many devices simultaneously with less interference. "
            "**Network slicing** lets an operator carve one physical 5G network into multiple virtual "
            "networks with different guarantees (e.g. one slice prioritizing low latency, another "
            "prioritizing raw throughput). **Edge computing** places compute resources physically "
            "close to cell sites, reducing the round-trip distance for latency-sensitive applications."
        )
    guidance_panel.render_next_step("You've now compared microwave, satellite, and cellular - all solving the \"beyond typical Wi-Fi range\" problem differently.")