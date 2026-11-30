"""VLSM: variable-length subnet masking, allocation strategy, and an interactive workspace.

    Lab / Sandbox
          v
    components.computer_networks.subnet_calculator.allocate_vlsm - the real allocation
    algorithm, reused here rather than reimplemented
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.subnet_calculator import (
    allocate_vlsm, is_valid_network_boundary, minimum_prefix_for,
    subnets_overlap, usable_hosts,
)

_UNIVERSITY_REQUIREMENTS: list[dict[str, Any]] = [
    {"name": "Computer Lab", "hosts": 60}, {"name": "Guest Wi-Fi", "hosts": 40},
    {"name": "Administration", "hosts": 25}, {"name": "Faculty", "hosts": 25},
    {"name": "CCTV", "hosts": 20}, {"name": "Servers", "hosts": 10},
]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "vlsm_intro")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown vlsm_planner section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("vlsm_planner_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("vlsm_planner_instances", {})[instance_id] = True


# --- Section 1: VLSM Intro -----------------------------------------------


def _render_vlsm_intro(instance_id: str) -> None:
    st.markdown("#### 🧩 Variable Length Subnet Masking (VLSM)")
    guidance_panel.render_task_intro(
        "Look at the university's six actual department sizes and think about whether equal-size subnetting fits.",
        why="Equal-size subnetting - everything you've done so far - assumes every subnet needs the same capacity. Real organizations almost never work that way.",
    )
    _mark_interacted(instance_id)

    st.table({"Department": [r["name"] for r in _UNIVERSITY_REQUIREMENTS], "Hosts needed": [r["hosts"] for r in _UNIVERSITY_REQUIREMENTS]})
    st.caption("60, 40, 25, 25, 20, 10 - genuinely different sizes, not six copies of the same requirement.")

    guidance_panel.render_explanation(
        "**VLSM** allows different subnets within the same base network to have different sizes, "
        "each sized to its own actual requirement - rather than forcing every department into the "
        "same equal-size box, wasting space for the smaller ones or falling short for the larger ones."
    )
    guidance_panel.render_next_step("Work through the calculation for every one of these six departments.")


# --- Section 2: VLSM Calculations -----------------------------------------


def _render_vlsm_calculations(instance_id: str) -> None:
    st.markdown("#### 🧮 VLSM Calculations")
    guidance_panel.render_task_intro(
        "Follow the same minimum-prefix trial process from earlier, applied to all six departments.",
        why="VLSM doesn't need a new calculation method - it's the exact host-requirement process you already know, just applied repeatedly.",
        look_for="That every department gets its own independently-derived prefix.",
    )
    _mark_interacted(instance_id)

    for req in _UNIVERSITY_REQUIREMENTS:
        prefix = minimum_prefix_for(req["hosts"])
        capacity = usable_hosts(prefix)
        st.code(f"{req['name']}: {req['hosts']} hosts -> try host bits until capacity >= {req['hosts']} -> /{prefix} ({capacity} usable)", language=None)

    guidance_panel.render_next_step("Before allocating addresses, learn a practical strategy for the order to do it in.")


# --- Section 3: Largest-First Strategy -------------------------------------


def _render_largest_first_strategy(instance_id: str) -> None:
    st.markdown("#### 📊 Why Allocate Largest Networks First")
    guidance_panel.render_task_intro(
        "Read through the reasoning behind sorting requirements largest to smallest before allocating.",
        why="The order you allocate subnets in genuinely affects whether everything fits cleanly.",
    )
    _mark_interacted(instance_id)

    sorted_reqs = sorted(_UNIVERSITY_REQUIREMENTS, key=lambda r: r["hosts"], reverse=True)
    st.markdown("**Sorted largest to smallest:** " + ", ".join(f"{r['hosts']}" for r in sorted_reqs))

    guidance_panel.render_explanation(
        "Larger blocks are more difficult to fit later if smaller allocations have already fragmented "
        "the remaining space - allocating the biggest requirements first, while the address space is "
        "still whole, avoids that problem. This is a **practical allocation strategy**, not an "
        "absolute mathematical law for every possible address-plan design - but it's a reliable "
        "default."
    )
    guidance_panel.render_next_step("Put this into practice: allocate the actual VLSM plan yourself.")


# --- Section 4: Allocation Workspace ---------------------------------------


def _render_allocation_workspace(instance_id: str) -> None:
    st.markdown("#### 🗂️ VLSM Allocation Workspace")
    key = f"vlsm_{instance_id}_workspace"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Allocate all six departments into 192.168.10.0/24, then check your complete plan.",
            why="This is the actual design skill - not just calculating one subnet in isolation, but fitting several into one address space without conflicts.",
            look_for="Whether your allocation avoids overlaps and gives every department enough capacity.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Base network:** `192.168.10.0/24`")
    student_allocations = []
    for req in _UNIVERSITY_REQUIREMENTS:
        col1, col2 = st.columns([3, 1])
        with col1:
            network = st.text_input(f"{req['name']} ({req['hosts']} hosts) - network address", key=f"{key}_{req['name']}_net")
        with col2:
            prefix = st.number_input("Prefix", min_value=24, max_value=30, value=26, key=f"{key}_{req['name']}_prefix")
        student_allocations.append({"name": req["name"], "hosts": req["hosts"], "network": network, "prefix": prefix})

    if st.button("Check my allocation", key=f"{key}_check"):
        correct = {r["name"]: r for r in allocate_vlsm("192.168.10.0", 24, _UNIVERSITY_REQUIREMENTS)}
        for alloc in student_allocations:
            expected = correct[alloc["name"]]
            if not alloc["network"]:
                st.warning(f"{alloc['name']}: no network entered.")
                continue
            capacity_ok = usable_hosts(alloc["prefix"]) >= alloc["hosts"]
            matches_expected = alloc["network"] == expected["network"] and alloc["prefix"] == expected["prefix"]
            if matches_expected:
                st.success(f"{alloc['name']}: ✅ {alloc['network']}/{alloc['prefix']} - matches a correct allocation.")
            elif capacity_ok:
                st.info(f"{alloc['name']}: 🟡 {alloc['network']}/{alloc['prefix']} has enough capacity, but doesn't match the reference allocation ({expected['network']}/{expected['prefix']}) - check for overlaps with your other choices.")
            else:
                st.error(f"{alloc['name']}: ❌ /{alloc['prefix']} doesn't have enough capacity for {alloc['hosts']} hosts.")

        # Check for overlaps among the student's own choices.
        valid_entries = [a for a in student_allocations if a["network"]]
        for i, a in enumerate(valid_entries):
            for b in valid_entries[i + 1:]:
                try:
                    if subnets_overlap(a["network"], a["prefix"], b["network"], b["prefix"]):
                        st.error(f"⚠️ Overlap detected: {a['name']} ({a['network']}/{a['prefix']}) and {b['name']} ({b['network']}/{b['prefix']}) share address space.")
                except (ValueError, IndexError):
                    pass

        with st.expander("📐 Show the reference solution"):
            st.table({
                "Department": [r["name"] for r in correct.values()],
                "Prefix": [f"/{r['prefix']}" for r in correct.values()],
                "Network": [r["network"] for r in correct.values()],
                "Broadcast": [r["broadcast"] for r in correct.values()],
                "Usable range": [f"{r['first_usable']} - {r['last_usable']}" for r in correct.values()],
            })

    guidance_panel.render_next_step("Learn to specifically recognize when two subnets conflict, and why some addresses can't be used as network addresses at all.")


# --- Section 5: Overlap Detection ------------------------------------------


def _render_overlap_detection(instance_id: str) -> None:
    st.markdown("#### ⚠️ Overlap Detection")
    guidance_panel.render_task_intro(
        "See exactly why these two specific subnets conflict.",
        why="Recognizing overlap precisely - not just 'the tool says invalid' - is what lets you actually fix a broken plan.",
    )
    _mark_interacted(instance_id)

    net_a, prefix_a = "192.168.10.0", 26
    net_b, prefix_b = "192.168.10.32", 27
    overlaps = subnets_overlap(net_a, prefix_a, net_b, prefix_b)

    st.markdown(f"**Subnet A:** `{net_a}/{prefix_a}` → covers addresses 0-63")
    st.markdown(f"**Subnet B:** `{net_b}/{prefix_b}` → covers addresses 32-63")
    st.error("Overlap: addresses 32-63 belong to both subnets at once.") if overlaps else st.success("No overlap.")

    guidance_panel.render_explanation(
        "Subnet B's entire range (32-63) sits completely inside Subnet A's range (0-63) - not a "
        "coincidental boundary collision, but total containment. Any address in 32-63 would "
        "ambiguously belong to both subnets, which is exactly why this configuration is invalid."
    )
    guidance_panel.render_next_step("One more common mistake: choosing a network address that isn't actually a valid subnet boundary.")


# --- Section 6: Invalid Subnet Boundaries -----------------------------------


def _render_invalid_boundaries(instance_id: str) -> None:
    st.markdown("#### 🚫 Invalid Subnet Boundaries")
    guidance_panel.render_task_intro(
        "Decide whether 192.168.10.50/26 could be a valid network address.",
        why="Not every address can serve as a subnet's network address - only ones that align exactly with that prefix's block-size boundaries.",
    )
    _mark_interacted(instance_id)

    ip, prefix = "192.168.10.50", 26
    valid = is_valid_network_boundary(ip, prefix)
    st.markdown(f"**Can `{ip}/{prefix}` be the network address?**")
    if valid:
        st.success("Yes - this is a valid network address.")
    else:
        st.error("No - this is not a valid network address.")
        st.code(f"/{prefix} boundaries: 0, 64, 128, 192\n\n{ip.split('.')[-1]} is not one of these boundaries - it's a host address inside the 0-63 subnet, not a subnet's own network address.", language=None)

    guidance_panel.render_explanation(
        "A subnet's network address must align exactly with that prefix's block-size boundaries - "
        "50 falls between 0 and 63, making it a valid *host* address inside that subnet, but not a "
        "valid network address in its own right."
    )
    guidance_panel.render_next_step("With VLSM and boundary validation both covered, connect subnetting to the DHCP scopes you'll actually deploy inside these subnets.")


_SECTION_RENDERERS = {
    "vlsm_intro": _render_vlsm_intro,
    "vlsm_calculations": _render_vlsm_calculations,
    "largest_first_strategy": _render_largest_first_strategy,
    "allocation_workspace": _render_allocation_workspace,
    "overlap_detection": _render_overlap_detection,
    "invalid_boundaries": _render_invalid_boundaries,
}