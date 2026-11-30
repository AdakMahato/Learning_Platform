"""Educational Ethernet physical-layer standards timeline.

A guided browse through the evolution of copper-based Ethernet speed
standards, reusing components.computer_networks.term_browser for the actual comparison
rendering rather than building a second one. Also includes a naming-
convention breakdown ("what does 1000BASE-T actually mean?") as a
separate, additive section - the default section's content and framing
are unchanged from before, so any existing caller that doesn't pass a
`section` still sees exactly what it always has.

Standard names, nominal rates, and introduction years are the real IEEE
802.3 standard designations - not invented. Practical/contextual
limitations are described at a beginner-appropriate level, not
exhaustively.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks import term_browser

ETHERNET_STANDARDS: list[dict[str, Any]] = [
    {
        "id": "10base_t", "icon": "🐢", "name": "10BASE-T", "year": "1990",
        "tagline": "The original twisted-pair Ethernet standard: 10 Mbps.",
        "role": "10 Mbps nominal link rate", "scope": "Twisted-pair copper, up to 100 m",
        "example": "Historical - effectively obsolete for new deployments today",
        "details": (
            "10BASE-T (1990) was the first widely-adopted twisted-pair Ethernet standard: **10** "
            "Mbps, **BASE**band signaling (the full channel dedicated to one signal at a time, not "
            "shared across multiple channels), over **T**wisted-pair copper. It's effectively obsolete "
            "today, but its naming pattern (`speed`-`BASE`-`medium`) is exactly what every later "
            "standard below still follows."
        ),
    },
    {
        "id": "100base_tx", "icon": "🚶", "name": "100BASE-TX", "year": "1995",
        "tagline": "Fast Ethernet: 100 Mbps, a 10x jump over 10BASE-T.",
        "role": "100 Mbps nominal link rate", "scope": "Twisted-pair copper (Cat5+), up to 100 m",
        "example": "Still found on some older/lower-cost equipment",
        "details": (
            "100BASE-TX (\"Fast Ethernet\", 1995) increased the nominal rate to 100 Mbps over the same "
            "twisted-pair copper medium, requiring at minimum Category 5 cable. Common for many years "
            "as the mainstream Ethernet speed before Gigabit became standard."
        ),
    },
    {
        "id": "1000base_t", "icon": "🏃", "name": "1000BASE-T", "year": "1999",
        "tagline": "Gigabit Ethernet: 1000 Mbps (1 Gbps) - the long-standing mainstream standard.",
        "role": "1000 Mbps (1 Gbps) nominal link rate", "scope": "Twisted-pair copper (Cat5e+), up to 100 m",
        "example": "The default speed for most office/home Ethernet ports today",
        "details": (
            "1000BASE-T (\"Gigabit Ethernet\", 1999) reaches 1 Gbps over Cat5e or better, still within "
            "the standard 100 m run. It remains the most common Ethernet port speed on everyday "
            "laptops, desktops, and consumer equipment."
        ),
    },
    {
        "id": "2_5gbase_t", "icon": "🚗", "name": "2.5GBASE-T", "year": "2016",
        "tagline": "A stepping stone above Gigabit, running on existing Cat5e cabling.",
        "role": "2.5 Gbps nominal link rate", "scope": "Twisted-pair copper (Cat5e+), up to 100 m",
        "example": "Increasingly common on newer consumer routers/switches and laptops",
        "details": (
            "2.5GBASE-T is one of the \"NBASE-T\" standards created specifically so upgrading beyond "
            "1 Gbps didn't strictly require re-cabling a building with Cat6a - it can run over existing "
            "Cat5e cabling. It's become common on newer consumer and small-business networking gear as "
            "a practical middle ground."
        ),
    },
    {
        "id": "5gbase_t", "icon": "🏎️", "name": "5GBASE-T", "year": "2016",
        "tagline": "The next NBASE-T step: 5 Gbps, typically needing Cat6 cabling.",
        "role": "5 Gbps nominal link rate", "scope": "Twisted-pair copper (Cat6+), up to 100 m",
        "example": "Higher-end consumer/prosumer networking equipment",
        "details": (
            "5GBASE-T, also part of the NBASE-T family, typically requires Cat6 cabling to reach the "
            "full 100 m run reliably. Less universally deployed than 2.5GBASE-T, but increasingly "
            "available on higher-end equipment."
        ),
    },
    {
        "id": "10gbase_t", "icon": "🚀", "name": "10GBASE-T", "year": "2006",
        "tagline": "10 Gbps over twisted-pair copper - needs Cat6a for the full 100 m.",
        "role": "10000 Mbps (10 Gbps) nominal link rate", "scope": "Twisted-pair copper (Cat6a+ for full 100 m), up to 100 m",
        "example": "Server/switch interconnects, high-performance workstations",
        "details": (
            "10GBASE-T reaches 10 Gbps over copper, but reliably over the full 100 m run generally "
            "needs Cat6a or better (plain Cat6 can support it only at reduced distance, as the Copper "
            "Explorer's cable-category section covers). Common for server and switch interconnects "
            "rather than typical desktop connections."
        ),
    },
    {
        "id": "40gbase", "icon": "🏭", "name": "40G Ethernet", "year": "2010",
        "tagline": "40 Gbps - moves beyond copper twisted-pair into fiber or short direct-attach cabling.",
        "role": "40000 Mbps (40 Gbps) nominal link rate", "scope": "Typically fiber or short direct-attach copper, data-center distances",
        "example": "Data-center switch uplinks and aggregation",
        "details": (
            "At 40 Gbps, standard twisted-pair copper generally isn't practical anymore for the full "
            "100 m reach - deployments typically use fiber, or short direct-attach copper cables for "
            "very short runs. This standard belongs to a different deployment context than desktop "
            "Ethernet: data-center switch uplinks connecting racks together, not individual workstations."
        ),
    },
    {
        "id": "100gbase", "icon": "🏢", "name": "100G Ethernet", "year": "2010",
        "tagline": "100 Gbps - core data-center and service-provider backbone links.",
        "role": "100000 Mbps (100 Gbps) nominal link rate", "scope": "Fiber, data-center and backbone distances",
        "example": "Data-center core switching, service-provider backbone links",
        "details": (
            "100G Ethernet is standard for core switching inside large data centers and for "
            "service-provider backbone links - the kind of aggregation point where traffic from many "
            "40G or 10G links converges. Virtually always fiber at this speed."
        ),
    },
    {
        "id": "400gbase", "icon": "🌐", "name": "400G Ethernet", "year": "2017",
        "tagline": "400 Gbps - current-generation hyperscale data-center and backbone capacity.",
        "role": "400000 Mbps (400 Gbps) nominal link rate", "scope": "Fiber, hyperscale data-center and backbone distances",
        "example": "Hyperscale data-center interconnects, high-capacity backbone links",
        "details": (
            "400G Ethernet represents current-generation top-end capacity, deployed where enormous "
            "aggregate traffic needs to move between major infrastructure points - the kind of link "
            "you'd find between large data centers, not anywhere close to a typical desktop or even a "
            "typical office switch."
        ),
    },
]

# Breaking apart one standard's name, piece by piece - reused by the
# "naming_breakdown" section below.
NAME_PARTS: list[dict[str, str]] = [
    {"part": "1000", "label": "Speed", "explanation": "1000 Mbps - the nominal link rate, i.e. 1 Gbps."},
    {"part": "BASE", "label": "Signaling", "explanation": "Baseband signaling - the full channel carries one signal at a time, rather than splitting it across multiple simultaneous channels (as \"broadband\" signaling would)."},
    {"part": "T", "label": "Medium", "explanation": "Twisted-pair copper cable. Other letters appear in other standards' names for other media - for example 'SR' or 'LR' variants typically indicate fiber, over short or long reach respectively."},
]


def render(config: dict[str, Any] | None = None) -> None:
    """Render one section of the Ethernet standards explorer.

    config:
        instance_id: namespaces state (default "default").
        section: "timeline" (default, unchanged from before this module
            gained sections) or "naming_breakdown".
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "timeline")

    if section == "naming_breakdown":
        _render_naming_breakdown(instance_id)
    else:
        _render_timeline(instance_id)


def _render_timeline(instance_id: str) -> None:
    st.markdown("#### 📈 Ethernet Physical Standards, Over Time")
    guidance_panel.render_task_intro(
        "Browse how Ethernet's speed standards evolved, from 10 Mbps up through 400 Gbps.",
        why="The goal isn't memorizing standard names - it's seeing the pattern of steady evolution, "
            "and understanding what each jump actually required (new cabling, shorter reach, a "
            "different deployment context entirely).",
        look_for="What stayed the same (baseband signaling, the general naming pattern) and what had "
            "to change (medium, distance, typical deployment) at each step - especially the jump from "
            "copper to fiber once speeds get very high.",
    )
    _mark_interacted(instance_id)

    st.caption(
        "Naming pattern: `speed` - `BASE` (baseband signaling) - `medium`. "
        "`1000BASE-T` = 1000 Mbps, baseband, Twisted-pair. Click any card below for its introduction "
        "year, typical use, and details."
    )
    term_browser.render({
        "instance_id": f"{instance_id}_standards", "mode": "cards", "terms": ETHERNET_STANDARDS,
    })

    with st.expander("📖 Learn more: nominal rate vs. what you'll actually see"):
        st.markdown(
            "Every rate above is the standard's **nominal link rate** - the rate the physical link "
            "itself operates at. It is not the same as the actual application-level throughput you'd "
            "measure transferring a file, which is always somewhat lower due to protocol overhead - "
            "exactly the distinction the Link Rate vs. Throughput explorer covers in depth."
        )
    guidance_panel.render_next_step("Compare these copper standards against fiber, which takes a completely different approach to reaching higher speeds and distances.")


def _render_naming_breakdown(instance_id: str) -> None:
    st.markdown("#### 🔤 What Does a Standard's Name Actually Mean?")
    key = f"ethernet_{instance_id}_naming"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Click each part of the name `1000BASE-T` below to see what it actually specifies.",
            why="Once you can read one standard's name, you can read all of them - the pattern is "
                "completely consistent.",
            look_for="How each part maps to a genuinely different piece of information: speed, "
                "signaling method, and medium.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("### `1000` `BASE` `-T`")
    cols = st.columns(3)
    for column, part in zip(cols, NAME_PARTS):
        with column:
            if st.button(f"`{part['part']}`", key=f"{key}_{part['part']}", width="stretch"):
                st.session_state[f"{key}_selected"] = part["part"]

    selected_part_id = st.session_state.get(f"{key}_selected")
    if selected_part_id:
        selected = next(p for p in NAME_PARTS if p["part"] == selected_part_id)
        with st.container(border=True):
            st.markdown(f"**{selected['part']} → {selected['label']}**")
            st.markdown(selected["explanation"])
    else:
        st.caption("Click a piece of the name above to see what it means.")

    with st.expander("📖 Learn more: does this pattern always hold exactly?"):
        st.markdown(
            "The `speed-BASE-medium` pattern is consistent across the IEEE 802.3 Ethernet family, "
            "though the medium suffix has grown more varied at higher speeds - fiber-based standards "
            "use letters like `SR` (short reach), `LR` (long reach), or `ER` (extended reach) instead "
            "of a simple `T`, and very high-speed standards sometimes add extra qualifiers. The "
            "underlying idea - speed first, baseband signaling always, then a code for the medium - "
            "still holds throughout."
        )


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ethernet_standards_instances", {}).get(instance_id)
    return bool(state and state.get("interacted"))


def _mark_interacted(instance_id: str) -> None:
    all_instances = st.session_state.setdefault("ethernet_standards_instances", {})
    all_instances.setdefault(instance_id, {})["interacted"] = True