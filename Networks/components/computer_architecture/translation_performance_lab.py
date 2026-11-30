"""Translation Performance Lab: the Arc 10 engine for Experience 10.7
(and the "Translation Performance Lab" Sandbox tool).

    scenario_a_no_fault - build the integrated effective access time
                          step by step: translation time (TLB hit/miss),
                          then data-access time (Arc 7's own AMAT),
                          then combine. No page faults yet.
    scenario_b_with_fault - add the rare page-fault contribution on top
                          of scenario A, with explicit units.
    bottleneck_challenge - three machines with different TLB/cache/
                          fault profiles; force frequency x penalty
                          reasoning, not raw percentages.
    diagnostic_mode      - a functionally correct but slow system;
                          diagnose the real dominant contributor from
                          real computed numbers, never a named label.

    Arc 10 experience 10.7 (+ Sandbox "Translation Performance Lab")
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
    tlb_hit_path_time, tlb_miss_path_time, effective_translation_access_time,
    effective_memory_access_time, page_fault_expected_cost,
)
from components.computer_architecture.cache_model import amat as cache_amat

_NAMESPACE = "translperf"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "scenario_a_no_fault")
    renderer = {
        "scenario_a_no_fault": _render_scenario_a,
        "scenario_b_with_fault": _render_scenario_b,
        "bottleneck_challenge": _render_bottleneck,
        "diagnostic_mode": _render_diagnostic,
        "free_explore": _render_free_explore,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown translation_performance_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


_DEFAULT_PARAMS = dict(tlb_hit_rate=0.98, tlb_lookup_time=1, page_table_time=50, cache_hit_rate=0.95, cache_time=1, memory_time=50)


def _render_scenario_a(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🏗️ Scenario A - The Full Path, No Page Faults Yet")
    key = f"{_NAMESPACE}_{instance_id}_a"
    p = {**_DEFAULT_PARAMS, **config.get("params", {})}

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "We will build this timing equation from the assumptions of the machine we're modeling, not from one "
            "universal formula. Work through translation time, then data-access time, then combine.",
            why="TLB hit rate, page-table cost, cache hit rate, and memory time all come from THIS machine's own model - never assumed.",
        )
    st.session_state[key] = True
    st.markdown(
        f"**Assumptions:** TLB lookup = {p['tlb_lookup_time']} ns, page-table access = {p['page_table_time']} ns, "
        f"cache access = {p['cache_time']} ns, memory on cache miss = {p['memory_time']} ns, "
        f"TLB hit rate = {p['tlb_hit_rate']:.0%}, cache hit rate = {p['cache_hit_rate']:.0%}"
    )

    st.markdown("**Step 1 - translation time (TLB hit vs. miss path, exactly as in 10.5):**")
    t1_guess = st.number_input("Predict the translation time (ns) before revealing:", min_value=0.0, step=1.0, key=f"{key}_t1_guess")
    if st.button("Reveal translation time", key=f"{key}_reveal1"):
        st.session_state[f"{key}_r1"] = True
        st.rerun()
    if st.session_state.get(f"{key}_r1"):
        hit_path = tlb_hit_path_time(p["tlb_lookup_time"], 0)
        miss_path = tlb_miss_path_time(p["tlb_lookup_time"], p["page_table_time"], 0)
        translation_time = effective_translation_access_time(p["tlb_hit_rate"], hit_path, miss_path)
        st.code(
            f"hit path = {hit_path} ns, miss path = {miss_path} ns\n"
            f"translation time = {p['tlb_hit_rate']}({hit_path}) + {1-p['tlb_hit_rate']:.2f}({miss_path}) = {translation_time:.2f} ns",
            language=None,
        )
        if abs(t1_guess - translation_time) < 0.5:
            guidance_panel.render_success(f"Correct: {translation_time:.2f} ns.")
        else:
            guidance_panel.render_think_again(f"You predicted {t1_guess}; it's {translation_time:.2f} ns.")
        st.divider()
        st.markdown("**Step 2 - data-access time, once the physical address is known (Arc 7's own AMAT):**")
        if st.button("Reveal data-access time", key=f"{key}_reveal2"):
            st.session_state[f"{key}_r2"] = True
            st.rerun()
        if st.session_state.get(f"{key}_r2"):
            data_time = cache_amat(p["cache_time"], 1 - p["cache_hit_rate"], p["memory_time"])
            st.code(f"AMAT = {p['cache_time']} + {1-p['cache_hit_rate']:.2f} x {p['memory_time']} = {data_time:.2f} ns", language=None)
            st.divider()
            st.markdown("**Step 3 - combine (sequential: translation completes, then the data access happens):**")
            guess = st.number_input("Predict the total effective access time (ns):", min_value=0.0, step=1.0, key=f"{key}_guess")
            if st.button("Reveal total", key=f"{key}_reveal3"):
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                result = effective_memory_access_time(
                    tlb_hit_rate=p["tlb_hit_rate"], tlb_lookup_time=p["tlb_lookup_time"], page_table_time=p["page_table_time"],
                    cache_hit_rate=p["cache_hit_rate"], cache_time=p["cache_time"], memory_time=p["memory_time"],
                )
                st.code(f"total = {translation_time:.2f} + {data_time:.2f} = {result['total']:.2f} ns", language=None)
                if abs(guess - result["total"]) < 0.5:
                    guidance_panel.render_success(f"Correct: {result['total']:.2f} ns.")
                else:
                    guidance_panel.render_think_again(f"You predicted {guess}; it's {result['total']:.2f} ns.")
                guidance_panel.render_explanation(
                    "Nothing here was one giant formula dropped from nowhere - it's exactly two already-derived pieces "
                    "(10.5's translation EAT, Arc 7's own AMAT) added together, because the model treats translation "
                    "and data access as happening sequentially."
                )


def _render_scenario_b(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚠️ Scenario B - Add the Rare Page Fault")
    key = f"{_NAMESPACE}_{instance_id}_b"
    p = {**_DEFAULT_PARAMS, **config.get("params", {})}
    fault_rate = config.get("page_fault_rate", 0.00001)
    fault_penalty_ms = config.get("page_fault_penalty_ms", 5)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Same machine as Scenario A, plus a page-fault rate of {fault_rate:.5%} at a penalty of {fault_penalty_ms} ms. "
            "Predict how much this adds to the effective access time before calculating.",
            why="Units matter here - the penalty is in MILLISECONDS, everything else is in nanoseconds.",
        )
    st.session_state[key] = True
    st.markdown(f"**Given:** page-fault rate = {fault_rate:.5%}, page-fault penalty = {fault_penalty_ms} ms = {fault_penalty_ms*1_000_000:,.0f} ns")

    guess = st.number_input("Predict the page-fault contribution (ns):", min_value=0.0, step=1.0, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        penalty_ns = fault_penalty_ms * 1_000_000
        contrib = page_fault_expected_cost(fault_rate, penalty_ns)
        result = effective_memory_access_time(
            tlb_hit_rate=p["tlb_hit_rate"], tlb_lookup_time=p["tlb_lookup_time"], page_table_time=p["page_table_time"],
            cache_hit_rate=p["cache_hit_rate"], cache_time=p["cache_time"], memory_time=p["memory_time"],
            page_fault_rate=fault_rate, page_fault_penalty=penalty_ns,
        )
        st.code(
            f"fault contribution = {fault_rate} x {penalty_ns:,.0f} ns = {contrib:.2f} ns\n"
            f"new total effective access time = {result['translation_time']:.2f} + {result['data_access_time']:.2f} + {contrib:.2f} = {result['total']:.2f} ns",
            language=None,
        )
        if abs(guess - contrib) < 1:
            guidance_panel.render_success(f"Correct: ≈{contrib:.2f} ns.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}; it's ≈{contrib:.2f} ns.")
        guidance_panel.render_explanation(
            f"Even at {fault_rate:.5%}, the fault's own {fault_penalty_ms} ms penalty is so large that it contributes "
            "a real, non-negligible slice of the effective access time - exactly the same rare-event reasoning from "
            "10.6, now folded into the full integrated equation."
        )


_MACHINES = {
    "A": {"tlb_hit_rate": 0.99, "cache_hit_rate": 0.95, "page_fault_rate": 0.00001},
    "B": {"tlb_hit_rate": 0.95, "cache_hit_rate": 0.99, "page_fault_rate": 0.001},
    "C": {"tlb_hit_rate": 0.99, "cache_hit_rate": 0.95, "page_fault_rate": 0.001},
}
_COMMON = dict(tlb_lookup_time=1, page_table_time=50, cache_time=1, memory_time=50, page_fault_penalty=5_000_000)


def _render_bottleneck(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚖️ Which Problem Is Most Dangerous?")
    key = f"{_NAMESPACE}_{instance_id}_bottleneck"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Three machines, three different weak spots. Predict which is most dangerous BEFORE calculating - then check whether raw percentages agreed with you.",
            why="A 0.1% page-fault rate and a 95% TLB hit rate are not directly comparable numbers - only frequency x penalty, run through the full model, is.",
        )
    st.session_state[key] = True

    rows = []
    for name, m in _MACHINES.items():
        rows.append({"Machine": name, "TLB hit": f"{m['tlb_hit_rate']:.0%}", "Cache hit": f"{m['cache_hit_rate']:.0%}", "Page-fault rate": f"{m['page_fault_rate']:.3%}"})
    st.table(rows)

    guess = st.radio("Which machine's profile is most dangerous for overall performance?", ["Machine A", "Machine B", "Machine C"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Calculate all three", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        results = {}
        for name, m in _MACHINES.items():
            r = effective_memory_access_time(
                tlb_hit_rate=m["tlb_hit_rate"], tlb_lookup_time=_COMMON["tlb_lookup_time"], page_table_time=_COMMON["page_table_time"],
                cache_hit_rate=m["cache_hit_rate"], cache_time=_COMMON["cache_time"], memory_time=_COMMON["memory_time"],
                page_fault_rate=m["page_fault_rate"], page_fault_penalty=_COMMON["page_fault_penalty"],
            )
            results[name] = r
            st.code(f"Machine {name}: translation={r['translation_time']:.2f} + data={r['data_access_time']:.2f} + fault={r['fault_contribution']:.2f} = {r['total']:.2f} ns", language=None)
        worst = max(results, key=lambda n: results[n]["total"])
        if guess == f"Machine {worst}":
            guidance_panel.render_success(f"Correct - Machine {worst} has the highest effective access time ({results[worst]['total']:.2f} ns).")
        else:
            guidance_panel.render_think_again(f"Machine {worst} is actually the most dangerous ({results[worst]['total']:.2f} ns) - its {'page-fault rate' if results[worst]['fault_contribution'] == max(r['fault_contribution'] for r in results.values()) else 'profile'} dominates.")
        guidance_panel.render_explanation(
            "Notice Machine C's page-fault rate (0.1%) LOOKS small next to Machine B's TLB miss rate (5%) - but "
            "multiplied by a multi-millisecond penalty, it can dominate the total far more than a percentage "
            "comparison alone would suggest. Frequency x penalty, not raw percentages, is what actually decides this."
        )


def _render_diagnostic(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🩺 It Works. Why Is It Slow?")
    key = f"{_NAMESPACE}_{instance_id}_diag"
    profile = config.get("profile", {"tlb_hit_rate": 0.70, "cache_hit_rate": 0.99, "page_fault_rate": 0.000001})

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "This system translates and accesses memory correctly every time - but it's slower than expected. "
            "Inspect the real evidence and diagnose the bottleneck before it's named.",
            why="Functional correctness does not imply good performance - the same lesson Arc 9's own capstone taught.",
        )
    st.session_state[key] = True

    st.markdown(f"**Evidence:** TLB hit rate = {profile['tlb_hit_rate']:.0%}, cache hit rate = {profile['cache_hit_rate']:.0%}, page-fault rate = {profile['page_fault_rate']:.4%}")
    guess = st.radio("Where is the bottleneck?", ["TLB (translation)", "Cache/memory (data access)", "Page faults"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Reveal the real breakdown", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        r = effective_memory_access_time(
            tlb_hit_rate=profile["tlb_hit_rate"], tlb_lookup_time=1, page_table_time=50,
            cache_hit_rate=profile["cache_hit_rate"], cache_time=1, memory_time=50,
            page_fault_rate=profile["page_fault_rate"], page_fault_penalty=5_000_000,
        )
        st.code(f"translation = {r['translation_time']:.2f} ns\ndata access = {r['data_access_time']:.2f} ns\npage-fault contribution = {r['fault_contribution']:.2f} ns", language=None)
        contributions = {"TLB (translation)": r["translation_time"], "Cache/memory (data access)": r["data_access_time"], "Page faults": r["fault_contribution"]}
        worst = max(contributions, key=contributions.get)
        if guess == worst:
            guidance_panel.render_success(f"Correct - {worst} dominates at {contributions[worst]:.2f} ns.")
        else:
            guidance_panel.render_think_again(f"{worst} is actually the dominant contributor ({contributions[worst]:.2f} ns), despite an excellent cache hit rate and a tiny page-fault rate.")
        guidance_panel.render_explanation(
            "Every access here eventually gets a correct physical address AND correct data - functional correctness is "
            "total. But a mediocre TLB hit rate quietly dominates the timing, invisible to any test that only checks "
            "correctness."
        )


def _render_free_explore(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧪 Translation Performance Lab")
    c1, c2 = st.columns(2)
    with c1:
        tlb_hit = st.slider("TLB hit rate", 0.0, 1.0, 0.98, 0.01, key=f"{instance_id}_tlbhit")
        tlb_time = st.number_input("TLB lookup time (ns)", min_value=0.0, value=1.0, key=f"{instance_id}_tlbtime")
        pt_time = st.number_input("Page-table access time (ns)", min_value=0.0, value=50.0, key=f"{instance_id}_pttime")
    with c2:
        cache_hit = st.slider("Cache hit rate", 0.0, 1.0, 0.95, 0.01, key=f"{instance_id}_cachehit")
        cache_time = st.number_input("Cache access time (ns)", min_value=0.0, value=1.0, key=f"{instance_id}_cachetime")
        mem_time = st.number_input("Memory access time (ns)", min_value=0.0, value=50.0, key=f"{instance_id}_memtime")
    fault_rate = st.number_input("Page-fault rate", min_value=0.0, max_value=1.0, value=0.0, format="%.6f", key=f"{instance_id}_faultrate")
    fault_penalty = st.number_input("Page-fault penalty (ns)", min_value=0.0, value=5_000_000.0, key=f"{instance_id}_faultpen")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    r = effective_memory_access_time(tlb_hit, tlb_time, pt_time, cache_hit, cache_time, mem_time, fault_rate, fault_penalty)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Translation", f"{r['translation_time']:.2f} ns")
    c2.metric("Data access", f"{r['data_access_time']:.2f} ns")
    c3.metric("Fault contribution", f"{r['fault_contribution']:.2f} ns")
    c4.metric("Total EAT", f"{r['total']:.2f} ns")
