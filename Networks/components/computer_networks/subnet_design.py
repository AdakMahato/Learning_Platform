"""Bit borrowing, equal-size subnetting, the reverse host-requirement problem, and efficiency.

    Lab / Sandbox
          v
    components.computer_networks.subnet_calculator - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.subnet_calculator import (
    broadcast_address, generate_equal_subnets, minimum_host_bits_for,
    minimum_prefix_for, total_addresses, usable_hosts, usable_range,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "borrowing_bits")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown subnet_design section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("subnet_design_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("subnet_design_instances", {})[instance_id] = True


# --- Section 1: Borrowing Bits ---------------------------------------


def _render_borrowing_bits(instance_id: str) -> None:
    st.markdown("#### 🔀 Borrowing Bits")
    guidance_panel.render_task_intro(
        "Read through how borrowing 1 bit, then 2 bits, changes the number of resulting subnets.",
        why="This is the actual mechanism behind every equal-size subnetting calculation in this Lab.",
    )
    _mark_interacted(instance_id)

    st.info("To create smaller subnets, we **borrow** bits from the host portion and make them part of the network prefix.")

    col1, col2 = st.columns(2)
    with col1:
        st.code(f"/24 → /25\nBorrow: 1 bit\nSubnets: 2^1 = 2", language=None)
    with col2:
        st.code(f"/24 → /26\nBorrow: 2 bits\nSubnets: 2^2 = 4", language=None)

    guidance_panel.render_explanation(
        "Borrowed bits determine the **number of resulting equal-size subnets** (2^n for n borrowed "
        "bits). The bits left over after borrowing determine the **address capacity** of each of "
        "those subnets - both consequences of the same underlying trade-off you already saw in the "
        "network-bits-vs-host-bits section."
    )
    guidance_panel.render_next_step("Apply this directly: divide a real network into a required number of equal subnets.")


# --- Section 2: Equal-size subnetting (guided) -----------------------------


def _render_equal_size_guided(instance_id: str) -> None:
    st.markdown("#### 📚 Equal-Size Subnetting (Guided)")
    guidance_panel.render_task_intro(
        "Follow along as 192.168.50.0/24 is divided into exactly 4 equal-size subnets.",
        why="This worked example establishes the exact method you'll use independently next.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Requirement: 4 equal-size networks from `192.168.50.0/24`**")
    st.code("How many subnet bits must we borrow?\n\n2^n >= 4\n2^2 = 4\nTherefore n = 2\n\nPrefix = /24 + 2 = /26", language=None)

    subnets = generate_equal_subnets("192.168.50.0", 24, 26)
    rows = []
    for net in subnets:
        bcast = broadcast_address(net, 26)
        first, last = usable_range(net, 26)
        rows.append((f"{net}/26", bcast, f"{first} - {last}"))
    st.table({"Network": [r[0] for r in rows], "Broadcast": [r[1] for r in rows], "Usable range": [r[2] for r in rows]})

    guidance_panel.render_next_step("Now solve a similar problem yourself, without the answer given upfront.")


# --- Section 3: Equal-size subnetting (student-driven) ---------------------


def _render_equal_size_student(instance_id: str) -> None:
    st.markdown("#### ✍️ Equal-Size Subnetting (Your Turn)")
    key = f"subnet_design_{instance_id}_student_equal"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Divide 10.0.0.0/24 into 8 equal-size subnets - calculate the prefix yourself first.",
            why="This is the same method from the guided example - now without the answer given.",
            look_for="Your calculated prefix, checked before the full subnet list is revealed.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Network:** `10.0.0.0/24`  •  **Need:** 8 equal-size subnets")
    prefix_answer = st.text_input("What prefix results from this division? (e.g. /26)", key=f"{key}_prefix")

    if st.button("Check my prefix", key=f"{key}_check"):
        correct_prefix = 27  # 2^3 = 8
        given = prefix_answer.strip().lstrip("/")
        if given == str(correct_prefix):
            st.success(f"Correct - /{correct_prefix}")
        else:
            st.error(f"Not quite. 2^n >= 8 means n = 3 borrowed bits, so /24 + 3 = /{correct_prefix}.")
        st.session_state[f"{key}_revealed"] = True

    if st.session_state.get(f"{key}_revealed"):
        subnets = generate_equal_subnets("10.0.0.0", 24, 27)
        st.markdown("**Full subnet list:**")
        st.table({"Subnet": [f"{net}/27" for net in subnets]})

    guidance_panel.render_next_step("Now learn the reverse problem: given a host count, find the right subnet - rather than given a subnet count.")


# --- Section 4: Reverse problem: host requirements -------------------------


def _render_reverse_host_requirement(instance_id: str) -> None:
    st.markdown("#### 🔄 Reverse Problem: How Many Hosts Do I Need?")
    guidance_panel.render_task_intro(
        "Follow the trial process for finding the smallest subnet that fits a 75-host requirement.",
        why="Real requirements are usually phrased as 'we need N hosts,' not 'give us a /25' - this is the actual skill address planning requires.",
        look_for="Why 6 host bits isn't quite enough, but 7 is.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Department requires 75 hosts. What's the smallest subnet that supports this?**")
    st.code(
        f"Try 6 host bits: 2^6 - 2 = 64 - 2 = 62      -> 62 < 75, not enough\n"
        f"Try 7 host bits: 2^7 - 2 = 128 - 2 = 126    -> 126 >= 75, enough\n\n"
        f"Therefore: 7 host bits -> 32 - 7 = /25",
        language=None,
    )

    guidance_panel.render_explanation(
        "This trial-and-check process - not a formula you plug numbers into blindly - is exactly what "
        "minimum_prefix_for() automates elsewhere in this Lab, but you should be able to reproduce it "
        "by hand for any host count."
    )
    guidance_panel.render_next_step("Practice this exact process across a whole range of different host counts.")


# --- Section 5: Host requirement trainer -----------------------------------

_TRAINER_REQUIREMENTS = [20, 30, 50, 60, 75, 100, 120, 200, 500]


def _render_host_requirement_trainer(instance_id: str) -> None:
    st.markdown("#### 🏋️ Host Requirement Trainer")
    key = f"subnet_design_{instance_id}_trainer"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "For each host count below, determine the minimum appropriate prefix.",
            why="Repetition across many different numbers is what actually builds fluency with this trial process.",
            look_for="Your answer isn't revealed as right or wrong until you check it - work through the trial process yourself first.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    for hosts in _TRAINER_REQUIREMENTS:
        col1, col2 = st.columns([2, 1])
        with col1:
            answer = st.text_input(f"{hosts} hosts → minimum prefix?", key=f"{key}_{hosts}", placeholder="e.g. 26")
        with col2:
            if st.button("Check", key=f"{key}_check_{hosts}"):
                correct = minimum_prefix_for(hosts)
                hbits = minimum_host_bits_for(hosts)
                given = answer.strip().lstrip("/")
                if given == str(correct):
                    st.success(f"Correct: /{correct}")
                else:
                    st.error(f"/{correct} ({hbits} host bits = {usable_hosts(correct)} usable, the smallest that still covers {hosts})")

    guidance_panel.render_next_step("Learn why choosing the *smallest sufficient* subnet - not just any sufficient one - actually matters.")


# --- Section 6: Address efficiency -----------------------------------------


def _render_address_efficiency(instance_id: str) -> None:
    st.markdown("#### ♻️ Address Efficiency")
    guidance_panel.render_task_intro(
        "Compare two different subnet choices for the same 25-host requirement.",
        why="A subnet just being 'big enough' isn't the whole story - unnecessary waste has real costs at scale.",
        look_for="How much address space each option leaves unused.",
    )
    _mark_interacted(instance_id)

    requirement = 25
    for prefix in [26, 27]:
        capacity = usable_hosts(prefix)
        unused = capacity - requirement
        st.markdown(f"**/{prefix}:** {total_addresses(prefix)} addresses, {capacity} usable")
        st.code(f"Unused = {capacity} - {requirement} = {unused}", language=None)

    st.success("`/27` is much more efficient here - far less address space goes unused for the same requirement.")
    guidance_panel.render_explanation(
        "Minimizing waste isn't the *only* design objective - a little headroom for growth is often "
        "reasonable, and some environments deliberately over-allocate for simplicity. But choosing a "
        "subnet dramatically larger than needed, with no real justification, wastes address space "
        "that a large organization may not have infinite amounts of."
    )
    guidance_panel.render_next_step("With equal-size subnetting and host-requirement selection both solid, learn how to handle departments with genuinely different sizes at once: VLSM.")


_SECTION_RENDERERS = {
    "borrowing_bits": _render_borrowing_bits,
    "equal_size_guided": _render_equal_size_guided,
    "equal_size_student": _render_equal_size_student,
    "reverse_host_requirement": _render_reverse_host_requirement,
    "host_requirement_trainer": _render_host_requirement_trainer,
    "address_efficiency": _render_address_efficiency,
}