"""Cache Performance Lab: the Arc 7 engine for Experience 7.6.

    amat_calc        - AMAT = hit_time + miss_rate x miss_penalty, fully
                        guided, with the "small miss rate, big cost"
                        misconception directly confronted.
    multilevel_amat  - L1/L2/memory AMAT, local miss rate explicitly
                        distinguished from a global fraction.
    cpi_connection   - cache misses folded directly into Arc 6's own
                        CPI_effective model.
    write_policy_lab - write-through vs. write-back, stepped explicitly
                        through CPU -> cache -> memory, dirty bit shown
                        only when it's actually set.

TECHNOLOGY NOTE: every calculation here is a short sequence of formulas -
plain st.code/st.metric communicates the guided substitution steps more
clearly than any richer visualization would.

    Arc 7 experience 7.6
          v
    components.computer_architecture.cache_model / pipeline_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.cache_model import amat, amat_multilevel, cpi_memory_contribution
from components.computer_architecture.pipeline_model import effective_cpi


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "amat_calc")
    renderer = {
        "amat_calc": _render_amat,
        "multilevel_amat": _render_multilevel,
        "cpi_connection": _render_cpi,
        "write_policy_lab": _render_write_policy,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown cache_performance_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "cacheperf")


def _render_amat(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⏱️ What Does a Cache Miss Really Cost, on Average?")
    key = f"cacheperf_{instance_id}_amat"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Hit time = 1 ns, miss rate = 5%, miss penalty = 50 ns. Predict the AVERAGE memory access time before revealing it.",
            why="Hit time alone understates the real cost; miss penalty alone overstates it - AMAT blends both, weighted by how often each actually happens.",
        )
    st.session_state[key] = True

    hit_time = config.get("hit_time", 1.0)
    miss_rate = config.get("miss_rate", 0.05)
    miss_penalty = config.get("miss_penalty", 50.0)
    st.markdown(f"**Givens:** hit time = {hit_time} ns, miss rate = {miss_rate:.0%}, miss penalty = {miss_penalty} ns")

    guess = st.number_input("Predict AMAT (ns)", min_value=0.0, value=0.0, step=0.1, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, "cacheperf")
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        result = amat(hit_time, miss_rate, miss_penalty)
        st.markdown("**AMAT = HitTime + MissRate × MissPenalty**")
        st.code(f"AMAT = {hit_time} + {miss_rate} × {miss_penalty} = {hit_time} + {miss_rate * miss_penalty:.2f} = {result:.2f} ns", language=None)
        if abs(guess - result) < 0.1:
            guidance_panel.render_success(f"Correct: AMAT ≈ {result:.2f} ns.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}; AMAT is actually {result:.2f} ns.")
        guidance_panel.render_explanation(
            f"A miss rate of only {miss_rate:.0%} still raised the average access time from {hit_time} ns (pure hit time) to {result:.2f} ns - "
            f"more than {result/hit_time:.1f}x higher - because each miss costs {miss_penalty} ns, {miss_penalty/hit_time:.0f} times a hit's cost. "
            "A small miss RATE multiplied by a large miss PENALTY can still dominate the average."
        )
        st.caption("Common wrong shortcut: AMAT = hit time x miss rate. That formula describes nothing real - AMAT must ADD the miss cost on top of the (always-paid) hit time, not multiply them.")


def _render_multilevel(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🏗️ Two Levels of Cache, One AMAT")
    key = f"cacheperf_{instance_id}_multilevel"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "L1 hit time = 1 ns, L1 miss rate = 5%. L2 hit time = 5 ns, L2's LOCAL miss rate = 20% (of the accesses that actually reach L2, i.e. "
            "L1's own misses). Memory access = 100 ns. Work through the full multilevel AMAT.",
            why="L2's miss rate is measured only among the requests that reach it at all - never the fraction of every CPU access.",
        )
    st.session_state[key] = True

    t_l1, mr_l1 = config.get("t_l1", 1.0), config.get("mr_l1", 0.05)
    t_l2, mr_l2_local = config.get("t_l2", 5.0), config.get("mr_l2_local", 0.20)
    t_mem = config.get("t_memory", 100.0)
    st.markdown(f"**Givens:** T_L1={t_l1} ns, MR_L1={mr_l1:.0%}, T_L2={t_l2} ns, MR_L2(local)={mr_l2_local:.0%}, T_memory={t_mem} ns")

    q = st.radio("MR_L2(local) = 20% means:", ["20% of ALL CPU memory accesses reach memory", "20% of the accesses that actually reached L2 (i.e., L1's misses) also miss in L2"],
                 key=f"{key}_localq", index=None)
    if q is not None:
        if q.startswith("20% of the"):
            guidance_panel.render_success("Correct - local miss rate is scoped to the accesses that reached this level.")
        else:
            guidance_panel.render_think_again("Local miss rate is scoped ONLY to the requests that reached L2 at all - which is already just L1's own misses, a small slice of total accesses.")

        if st.button("Work through the full AMAT", key=f"{key}_reveal"):
            st.session_state[f"{key}_revealed"] = True
            interaction_tracking.mark_interacted(instance_id, "cacheperf")
            st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        inner = t_l2 + mr_l2_local * t_mem
        result = amat_multilevel(t_l1, mr_l1, t_l2, mr_l2_local, t_mem)
        st.markdown("**AMAT = T_L1 + MR_L1 × (T_L2 + MR_L2(local) × T_memory)**")
        st.code(
            f"Inner: T_L2 + MR_L2(local) × T_memory = {t_l2} + {mr_l2_local} × {t_mem} = {t_l2} + {mr_l2_local * t_mem:.1f} = {inner:.1f} ns\n"
            f"AMAT = T_L1 + MR_L1 × (inner) = {t_l1} + {mr_l1} × {inner:.1f} = {t_l1} + {mr_l1 * inner:.2f} = {result:.2f} ns",
            language=None,
        )
        guidance_panel.render_explanation(
            f"Only {mr_l1:.0%} of accesses ever pay L2's cost at all, and only {mr_l2_local:.0%} of THOSE pay memory's full cost - the L1 hit "
            f"time ({t_l1} ns) still dominates the final AMAT ({result:.2f} ns), even though a single memory access alone would cost {t_mem} ns."
        )


def _render_cpi(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔗 From Cache Misses to Pipeline CPI")
    key = f"cacheperf_{instance_id}_cpi"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Base CPI = 1 (Arc 6's own ideal). 30% of instructions access memory. Of those, 5% miss, at a 40-cycle penalty each. Fold this "
            "directly into Arc 6's own effective-CPI model.",
            why="This is the exact same additive CPI_effective model Arc 6 built for stalls and branches - memory misses are simply one more contribution.",
        )
    st.session_state[key] = True

    base_cpi = config.get("base_cpi", 1.0)
    mem_frac = config.get("mem_instr_fraction", 0.30)
    miss_rate = config.get("miss_rate", 0.05)
    penalty_cycles = config.get("miss_penalty_cycles", 40)
    st.markdown(f"**Givens:** base CPI = {base_cpi}, {mem_frac:.0%} of instructions touch memory, {miss_rate:.0%} of those miss, penalty = {penalty_cycles} cycles")

    guess = st.number_input("Predict the resulting effective CPI", min_value=0.0, value=0.0, step=0.01, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, "cacheperf")
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        contrib = cpi_memory_contribution(mem_frac, miss_rate, penalty_cycles)
        eff = effective_cpi(base_cpi, contrib)
        st.markdown("**Memory contribution = fraction-touching-memory × miss rate × penalty**")
        st.code(f"{mem_frac} × {miss_rate} × {penalty_cycles} = {contrib:.2f} cycles/instruction", language=None)
        st.markdown("**CPI_effective = base CPI + memory contribution**")
        st.code(f"CPI_effective = {base_cpi} + {contrib:.2f} = {eff:.2f}", language=None)
        if abs(guess - eff) < 0.01:
            guidance_panel.render_success(f"Correct: CPI_effective = {eff:.2f}.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}; the real value is {eff:.2f}.")
        guidance_panel.render_explanation(
            "This is exactly Arc 6's own CPI_effective = base + stall + branch + structural model - memory misses simply add one more, "
            "independently-computed term. Cache behavior is not separate from pipeline performance; it feeds directly into it."
        )


def _render_write_policy(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ✍️ Write-Through vs. Write-Back")
    key = f"cacheperf_{instance_id}_writepolicy"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A CPU write hits the cache. Step through what happens under each policy, and watch exactly when memory actually gets updated.",
            why="Both policies keep the cache correct - they differ entirely in WHEN (and how often) memory itself gets touched.",
        )
    st.session_state[key] = True

    policy = st.radio("Which write policy?", ["write-through", "write-back"], key=f"{key}_policy",
                       on_change=interaction_tracking.make_touch_callback(f"{key}_policy"))
    if policy == "write-through":
        st.code(
            "CPU writes new value\n"
            "  -> cache line updated immediately\n"
            "  -> memory ALSO updated immediately, same step\n"
            "  -> dirty bit: never needed - memory is never out of date",
            language=None,
        )
        st.caption("Simple and always consistent, at the cost of a real memory write on every single store, even ones to the same line repeatedly.")
    else:
        st.code(
            "CPU writes new value\n"
            "  -> cache line updated\n"
            "  -> DIRTY bit set to 1 (memory now holds a STALE, older value)\n"
            "  -> ...later, when this line is evicted...\n"
            "  -> IF dirty: write the cache line's current value back to memory first\n"
            "  -> THEN load the new block in",
            language=None,
        )
        st.caption("Fewer memory writes overall (repeated writes to the same line cost nothing extra until eviction), at the cost of real complexity: memory can be stale for a while, and an eviction must check the dirty bit.")

    if interaction_tracking.was_touched(f"{key}_policy"):
        interaction_tracking.mark_interacted(instance_id, "cacheperf")

    st.divider()
    st.markdown("**A real write MISS - two more choices**")
    st.code(
        "WRITE-ALLOCATE: load the missed block into the cache first, then write into it - a later access to this same block can now hit.\n"
        "NO-WRITE-ALLOCATE: write straight through to memory, never bringing this block into the cache at all.",
        language=None,
    )
    q = st.radio("A program writes to the same new address 5 times in a row. Which write-miss policy avoids repeating the miss on writes 2-5?",
                 ["No-write-allocate - it always writes straight to memory anyway", "Write-allocate - the block is now cached after write 1, so writes 2-5 hit"],
                 key=f"{key}_wq", index=None)
    if q is not None:
        interaction_tracking.mark_interacted(instance_id, "cacheperf")
        if q.startswith("Write-allocate"):
            guidance_panel.render_success("Correct - write-allocate brings the block in on the first miss, turning every later write to it into a hit.")
        else:
            guidance_panel.render_think_again("No-write-allocate never caches the block at all - every one of the 5 writes would independently go straight to memory.")
