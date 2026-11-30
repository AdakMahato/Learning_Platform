"""Page Fault Lab: the Arc 10 engine for Experience 10.6.

    tlb_miss_vs_fault    - TLB=MISS is shown FIRST, then the PTE is
                            present=0; predict whether this is "merely"
                            a TLB miss or something more serious, before
                            page fault is named.
    recovery_walkthrough - the real recovery path, stepped: fault ->
                            resolve (page becomes resident) -> retry
                            (the SAME access, now succeeding) - real
                            model state changes, not a static list.
    comparison_table     - the required TLB / page-table / result
                            comparison, as an active classification task.
    fault_cost_numerical - rate x penalty, at real page-fault scale
                            (ms, not ns) - "how can such a tiny rate
                            still matter?"

    Arc 10 experience 10.6
          v
    components.computer_architecture.virtual_memory_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.virtual_memory_model import (
    new_page_table, set_pte, new_tlb, translate_virtual_address, resolve_page_fault,
    page_fault_expected_cost,
)

_NAMESPACE = "pagefault"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "tlb_miss_vs_fault")
    renderer = {
        "tlb_miss_vs_fault": _render_tlb_vs_fault,
        "recovery_walkthrough": _render_recovery,
        "comparison_table": _render_comparison,
        "fault_cost_numerical": _render_cost,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown page_fault_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_tlb_vs_fault(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🕵️ Is This Just a TLB Miss?")
    key = f"{_NAMESPACE}_{instance_id}_vsfault"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "The TLB just missed. Predict what happens next BEFORE the page table's own state is revealed.",
            why="A TLB miss alone never tells you whether the page is actually present.",
        )
    st.session_state[key] = True

    st.code("TLB lookup -> MISS", language=None)
    guess1 = st.radio("What happens next?", ["The access has already failed", "A page-table walk happens next - the outcome depends on whether the page is present"], index=None, key=f"{key}_g1")
    if guess1 is not None and st.button("Reveal the page table's state", key=f"{key}_reveal1"):
        st.session_state[f"{key}_r1"] = True
        st.rerun()

    if st.session_state.get(f"{key}_r1"):
        if guess1.startswith("A page-table walk"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("A TLB miss only means the translation cache didn't have the answer - a page-table walk happens next, and its outcome isn't decided yet.")
        st.code("Page table: VPN 9 -> present = 0", language=None)
        guess2 = st.radio(
            "Is this merely a TLB miss, or has something more serious happened?",
            ["Just a TLB miss - a refill will fix it", "Something more serious: the page ITSELF is not present - this is a PAGE FAULT, not something a TLB refill can fix"],
            index=None, key=f"{key}_g2",
        )
        if guess2 is not None and st.button("Reveal", key=f"{key}_reveal2"):
            st.session_state[f"{key}_r2"] = True
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()

        if st.session_state.get(f"{key}_r2"):
            if guess2.startswith("Something more serious"):
                guidance_panel.render_success("Correct - this is a genuine PAGE FAULT.")
            else:
                guidance_panel.render_think_again("A TLB refill only helps when the page table HAS a present mapping to cache - here it doesn't, so this is a page fault.")
            st.markdown("**Page Fault** - the requested virtual page is not currently resident through a present physical mapping, so the access cannot proceed normally and a recovery path is required.")
            guidance_panel.render_explanation(
                "TLB miss and page fault are genuinely different events: a TLB miss just means 'not in the fast "
                "translation cache' - the page table might still say the page is present (10.5's own TLB-miss trace "
                "showed exactly that). A page fault specifically means the PAGE ITSELF isn't resident."
            )


def _render_recovery(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔧 Fault, Recover, Retry - With Real State")
    key = f"{_NAMESPACE}_{instance_id}_recovery"
    va_bits, page_size = 8, 16
    if f"{key}_pt" not in st.session_state:
        pt = new_page_table()
        set_pte(pt, 3, pfn=None, present=False)
        st.session_state[f"{key}_pt"] = pt
        st.session_state[f"{key}_tlb"] = new_tlb(4)
    pt, tlb = st.session_state[f"{key}_pt"], st.session_state[f"{key}_tlb"]
    va = (3 << 4) | 5

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Watch a real page fault get resolved and the SAME access retried against real, changing state - not a static list.",
            why="The point is that recovery actually leaves the system able to complete the original access, not merely 'handle an error.'",
        )
    st.session_state[key] = True

    result = translate_virtual_address(va, va_bits, page_size, pt, tlb, operation="READ")
    st.markdown(f"**Step 1 - the original access (VA = {va}):**")
    st.code(f"TLB: {'HIT' if result['tlb_hit'] else 'MISS'}\nPage table: present = {result['present']}\nResult: {result['fault_type']}", language=None)

    if result["fault_type"] == "page_fault":
        st.error("❌ Page fault - the access cannot complete yet.")
        if st.button("Resolve: bring the page into a free frame (PFN 12)", key=f"{key}_resolve"):
            resolve_page_fault(pt, 3, pfn=12, permission="RW")
            st.session_state[f"{key}_resolved"] = True
            st.rerun()
    elif st.session_state.get(f"{key}_resolved") and result["fault_type"] is None:
        st.success(f"✅ Retry succeeded - physical address = {result['physical_address']} (PFN {result['pfn']} | offset {result['offset']}).")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        guidance_panel.render_explanation(
            "The PTE was updated (present=True, PFN=12) and the SAME virtual address was retried - it now succeeds. "
            "This is the real recovery sequence: obtain a frame, make the page resident, update the mapping, retry the "
            "original access. Where the page's actual bytes come from (backing storage) is a black box here - that "
            "transfer mechanism becomes the focus once we reach I/O."
        )
        if st.button("Restart this walkthrough", key=f"{key}_restart"):
            for k in (f"{key}_pt", f"{key}_tlb", f"{key}_resolved"):
                st.session_state.pop(k, None)
            st.rerun()


_COMPARISON_ROWS = [
    {"situation": "TLB hit", "tlb": "Hit", "page_table": "not consulted", "result": "Continue"},
    {"situation": "TLB miss, page present", "tlb": "Miss", "page_table": "Present", "result": "Walk, refill, continue"},
    {"situation": "TLB miss, page absent", "tlb": "Miss", "page_table": "Not present", "result": "Page fault"},
    {"situation": "Present, wrong permission", "tlb": "Hit or Miss", "page_table": "Present", "result": "Protection violation"},
]


def _render_comparison(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧭 Classify the Situation")
    key = f"{_NAMESPACE}_{instance_id}_comparison"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "For each situation, predict the real result before checking the reference table.",
            why="Not every permission failure is a page fault - and not every TLB miss is either.",
        )
    st.session_state[key] = True

    options = ["Continue", "Walk, refill, continue", "Page fault", "Protection violation"]
    any_answered = False
    all_correct = True
    for row in _COMPARISON_ROWS:
        g = st.radio(f"TLB: {row['tlb']}, Page table: {row['page_table']} -> result?", options, index=None, key=f"{key}_{row['situation']}")
        if g is not None:
            any_answered = True
            if g == row["result"]:
                st.success(f"✓ {row['result']}")
            else:
                st.warning(f"✗ Actually: {row['result']}")
                all_correct = False
    if any_answered:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if all_correct and all(st.session_state.get(f"{key}_{r['situation']}") for r in _COMPARISON_ROWS):
        guidance_panel.render_explanation("Do not force every permission failure through the page-fault path, and do not assume every TLB miss needs recovery - each row here has a genuinely different cause and response.")


def _render_cost(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 How Can Such a Tiny Rate Matter?")
    key = f"{_NAMESPACE}_{instance_id}_cost"
    ordinary_ns = config.get("ordinary_access_ns", 100)
    penalty_ms = config.get("page_fault_penalty_ms", 5)
    rate = config.get("page_fault_rate", 0.0001)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Ordinary memory access = {ordinary_ns} ns. Page-fault penalty = {penalty_ms} ms. Page-fault rate = "
            f"{rate:.4%}. Predict the EXPECTED extra cost per access from page faults before calculating.",
            why="Arc 9 taught this exact reasoning: impact depends on frequency AND penalty together, never either alone.",
        )
    st.session_state[key] = True

    guess = st.number_input("Predict the expected page-fault contribution (ns)", min_value=0.0, step=10.0, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        penalty_ns = penalty_ms * 1_000_000
        contribution = page_fault_expected_cost(rate, penalty_ns)
        st.code(
            f"page-fault penalty = {penalty_ms} ms = {penalty_ns:,.0f} ns\n"
            f"expected contribution = rate x penalty = {rate} x {penalty_ns:,.0f} ns = {contribution:,.0f} ns",
            language=None,
        )
        if abs(guess - contribution) < 5:
            guidance_panel.render_success(f"Correct: ≈{contribution:,.0f} ns.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess:,.0f} ns; it's actually ≈{contribution:,.0f} ns.")
        st.metric("For comparison, one ordinary access costs", f"{ordinary_ns} ns")
        guidance_panel.render_explanation(
            f"A page-fault rate of only {rate:.4%} still adds ≈{contribution:,.0f} ns of EXPECTED cost per access - "
            f"comparable to, or larger than, the {ordinary_ns} ns ordinary access itself. The impact of an event "
            "depends on both how OFTEN it happens and how EXPENSIVE it is when it does - the same performance-"
            "engineering reasoning Arc 9 built, now applied to page faults."
        )
