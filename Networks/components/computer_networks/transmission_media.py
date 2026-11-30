"""Educational transmission media overview and duplex modes.

Two small, related sections - "what transmission media exist" and "what
duplex mode means" - grouped in one module because both are foundational,
short concepts a student needs before any specific medium (copper, fiber,
wireless) makes sense on its own. Built on top of existing pieces:

    Mission / Sandbox / Story
          v
    Overview data (this module) - owns the media roster and duplex
    examples as plain data only
          v
    components.computer_networks.term_browser - the only Streamlit-aware rendering this
    module drives for the media comparison
          v
    components.guidance_panel - the only other Streamlit-aware piece,
    for framing and the duplex section

This module never builds a NetworkModel or simulates any actual signal -
it's a guided comparison of categories, not a physical simulation.

Reusable well beyond one story: nothing here hard-codes a specific
scenario - the media roster is plain data any future unit can reuse.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks import term_browser

MEDIA_TERMS: list[dict[str, Any]] = [
    {
        "id": "twisted_pair",
        "icon": "🔌",
        "name": "Twisted-Pair Copper",
        "tagline": "Paired copper wires, twisted together to reduce interference - the cable behind most Ethernet ports.",
        "role": "Wired, electrical signaling",
        "scope": "Short-to-medium distance, in-building",
        "example": "The Ethernet cable running from a wall jack to your PC",
        "details": (
            "Twisted-pair copper carries information as electrical signals over pairs of insulated "
            "copper wires, twisted together specifically to reduce interference (covered in depth in "
            "the Copper Explorer). It's inexpensive, easy to install, and dominant for connecting end "
            "devices within a building - but limited to roughly 100 meters per run for common Ethernet "
            "standards, and more susceptible to electromagnetic interference than fiber."
        ),
        "related": ["Fiber Optic", "Ethernet Standards"],
    },
    {
        "id": "coaxial",
        "icon": "📺",
        "name": "Coaxial Cable",
        "tagline": "A center copper conductor surrounded by shielding - historically common for cable TV and early Ethernet.",
        "role": "Wired, electrical signaling",
        "scope": "Medium distance",
        "example": "Cable TV/cable internet connections into a home",
        "details": (
            "Coaxial cable has a center conductor, insulation, a metallic shield, and an outer "
            "jacket - the shielding gives it good interference resistance for its era. It was used in "
            "early Ethernet (like 10BASE2) and remains common today for cable television and "
            "cable-modem internet service, though modern in-building networking has largely moved to "
            "twisted-pair and fiber."
        ),
        "related": ["Twisted-Pair Copper"],
    },
    {
        "id": "fiber",
        "icon": "💡",
        "name": "Fiber Optic",
        "tagline": "Carries information as pulses of light through a glass or plastic core, not electricity.",
        "role": "Wired, optical signaling",
        "scope": "Short (multimode) to very long distance (single-mode)",
        "example": "Backbone links between buildings, and long-haul internet infrastructure",
        "details": (
            "Fiber optic cable carries information as light rather than electricity - see the Fiber "
            "Optic Explorer for the single-mode vs. multimode distinction. It's immune to electromagnetic "
            "interference, supports very high capacity, and can travel far greater distances than copper "
            "before the signal needs regenerating - at higher material and installation cost."
        ),
        "related": ["Twisted-Pair Copper"],
    },
    {
        "id": "wifi",
        "icon": "📶",
        "name": "Wi-Fi / Radio",
        "tagline": "Wireless local networking using radio waves at specific frequency bands.",
        "role": "Wireless, radio signaling",
        "scope": "Short-to-medium range, in-building/campus",
        "example": "A laptop connecting to a home or office access point",
        "details": (
            "Wi-Fi uses radio waves at defined frequency bands (2.4/5/6 GHz) to connect devices "
            "wirelessly to a local network. Covered in depth in the Wireless Explorer - range, "
            "throughput, and reliability all depend heavily on distance, obstacles, and interference "
            "from other radio sources."
        ),
        "related": ["2.4/5/6 GHz bands", "Wi-Fi generations"],
    },
    {
        "id": "microwave",
        "icon": "🗼",
        "name": "Point-to-Point Microwave",
        "tagline": "Directional radio links between two fixed points, typically requiring line of sight.",
        "role": "Wireless, directional radio",
        "scope": "Medium-to-long distance, fixed points",
        "example": "A wireless backhaul link between two buildings or towers",
        "details": (
            "Unlike Wi-Fi's broad coverage area, point-to-point microwave focuses a radio signal "
            "tightly between two specific antennas, usually requiring clear line of sight. It's common "
            "for connecting buildings or sites where running cable isn't practical - covered in the "
            "Long-Range Wireless Explorer."
        ),
        "related": ["Satellite", "Cellular"],
    },
    {
        "id": "cellular",
        "icon": "📱",
        "name": "Cellular",
        "tagline": "Wide-area wireless networking built from many overlapping coverage cells, each served by a base station.",
        "role": "Wireless, wide-area radio",
        "scope": "Wide area, mobile",
        "example": "4G LTE or 5G data on a phone while moving between locations",
        "details": (
            "Cellular networks divide geography into overlapping cells, each served by a base station, "
            "so a mobile device can move between cells (via handover) while staying connected. Covered "
            "in the Long-Range Wireless Explorer, alongside how 4G and 5G differ in capacity, latency "
            "goals, and device density."
        ),
        "related": ["Point-to-Point Microwave"],
    },
    {
        "id": "satellite",
        "icon": "🛰️",
        "name": "Satellite",
        "tagline": "Radio links relayed through an orbiting satellite - useful where no ground infrastructure reaches.",
        "role": "Wireless, orbital radio relay",
        "scope": "Very wide area, including remote locations",
        "example": "Internet access in a rural area far from fiber or cellular infrastructure",
        "details": (
            "Satellite links relay radio signals through a satellite in orbit, reaching locations no "
            "ground-based medium can practically serve. Covered in the Long-Range Wireless Explorer, "
            "including how orbit choice (GEO vs. LEO) affects distance and latency."
        ),
        "related": ["Point-to-Point Microwave"],
    },
]


def render(config: dict[str, Any] | None = None) -> None:
    """Render one section of the transmission media overview.

    config:
        instance_id: namespaces state (default "default").
        section: "overview" (default) or "duplex".
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "overview")

    if section == "duplex":
        _render_duplex(instance_id)
    else:
        _render_overview(instance_id)


def is_complete(instance_id: str) -> bool:
    """Whether the student has interacted with this section at least once."""
    state = st.session_state.get("transmission_media_instances", {}).get(instance_id)
    return bool(state and state.get("interacted"))


def _mark_interacted(instance_id: str) -> None:
    all_instances = st.session_state.setdefault("transmission_media_instances", {})
    all_instances.setdefault(instance_id, {})["interacted"] = True


def _render_overview(instance_id: str) -> None:
    st.markdown("#### 🛤️ Transmission Media")
    guidance_panel.render_task_intro(
        "Every network connection needs a physical or wireless pathway for signals to travel "
        "through. Explore the main options below.",
        why="Different situations - distance, mobility, budget, interference - call for genuinely "
            "different media, not one universally \"best\" choice.",
        look_for="What each medium is fundamentally good at, and where it struggles.",
    )
    st.markdown(
        "```\n"
        "Sender\n"
        "  |\n"
        "Network interface\n"
        "  |\n"
        "Transmission medium\n"
        "  |\n"
        "Network interface\n"
        "  |\n"
        "Receiver\n"
        "```"
    )
    st.caption(
        "A **signal** is the electrical, optical, or radio representation of information as it "
        "actually travels. A **transmission medium** is the physical or wireless pathway that "
        "signal travels through - copper wire, glass fiber, or open air, for example."
    )
    _mark_interacted(instance_id)
    term_browser.render({"instance_id": f"{instance_id}_media_gallery", "mode": "cards", "terms": MEDIA_TERMS})
    guidance_panel.render_next_step("Explore Copper, Fiber, or Wireless in depth using their dedicated explorers.")


_DUPLEX_MODES: list[dict[str, str]] = [
    {"name": "Simplex", "diagram": "A -----> B", "explanation": "Information flows in one direction only. Neither side ever sends back.", "example": "An old-fashioned radio or TV broadcast: the station only ever transmits."},
    {"name": "Half-Duplex", "diagram": "A -----> B\nB -----> A\n(not at the same time)", "explanation": "Both directions are possible, but only one side can transmit at a time.", "example": "A walkie-talkie: you release the button to let the other person speak."},
    {"name": "Full-Duplex", "diagram": "A <----> B\n(simultaneously)", "explanation": "Both sides can transmit and receive at the same time.", "example": "A modern phone call, or a modern switched Ethernet connection."},
]


def _render_duplex(instance_id: str) -> None:
    st.markdown("#### ↔️ Duplex Modes")
    guidance_panel.render_task_intro(
        "Pick each duplex mode below and compare how information is allowed to flow.",
        why="Whether both sides can talk at once has a direct, practical effect on how fast a "
            "conversation - human or network - can actually proceed.",
    )
    _mark_interacted(instance_id)

    cols = st.columns(3)
    for column, mode in zip(cols, _DUPLEX_MODES):
        with column:
            st.markdown(f"**{mode['name']}**")
            st.code(mode["diagram"], language=None)
            st.caption(mode["explanation"])

    with st.expander("📖 Learn more: where you'll encounter these"):
        for mode in _DUPLEX_MODES:
            st.markdown(f"- **{mode['name']}**: {mode['example']}")
    guidance_panel.render_next_step("Keep duplex in mind as you explore specific media - it comes up again with Ethernet and Wi-Fi.")