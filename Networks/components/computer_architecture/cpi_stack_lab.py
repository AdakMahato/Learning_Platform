"""CPI Stack Lab: the Arc 9 engine for Experience 9.3.

    cpi_stack        - a real, state-driven stacked-bar breakdown of
                        effective CPI (base + branch + memory), rebuilt
                        from components.computer_architecture.performance_model
                        every time a contribution changes - never
                        decorative fixed bars. Explicitly reconnects each
                        segment to Arc 6 (stalls/branches) and Arc 7
                        (cache misses).
    bottleneck_discovery - two machines with different CPI profiles;
                        find which one has the more ACTIONABLE problem by
                        calculating the effect of halving each
                        contribution, not by eyeballing the largest bar.

TECHNOLOGY NOTE: the stack is a small inline HTML/CSS flex bar (same
proven technique `pipeline_model.render_timeline_html` and
`living_computer.py` already use) - proportional segment widths computed
directly from real CPI contribution values, not hardcoded percentages.

    Arc 9 experience 9.3
          v
    components.computer_architecture.performance_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.performance_model import (
    compute_branch_cpi_contribution, compute_memory_cpi_contribution, compute_effective_cpi,
    compute_cpu_time_from_clock_rate,
)

_NAMESPACE = "cpistack"

_STACK_CSS = """
<style>
.cpistack-bar { display: flex; width: 100%; height: 34px; border-radius: 6px; overflow: hidden; border: 1px solid #ccc; font-size: 0.78em; font-family: monospace; }
.cpistack-seg { display: flex; align-items: center; justify-content: center; color: #fff; font-weight: 700; white-space: nowrap; overflow: hidden; }
.cpistack-base { background: #4a6fa5; }
.cpistack-branch { background: #c77c1f; }
.cpistack-memory { background: #9b3d3d; }
.cpistack-other { background: #6b6b6b; }
.cpistack-legend { display: flex; gap: 14px; font-size: 0.78em; margin-top: 6px; flex-wrap: wrap; }
.cpistack-swatch { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 4px; vertical-align: middle; }
</style>
"""


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "cpi_stack")
    renderer = {
        "cpi_stack": _render_stack,
        "bottleneck_discovery": _render_bottleneck,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown cpi_stack_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_bar_html(base: float, branch: float, memory: float, other: float, total: float) -> str:
    segs = [("base", "Base", base), ("branch", "Branch", branch), ("memory", "Memory", memory), ("other", "Other", other)]
    html = _STACK_CSS + '<div class="cpistack-bar">'
    for cls, label, value in segs:
        if value <= 0:
            continue
        pct = 100.0 * value / total if total else 0
        html += f'<div class="cpistack-seg cpistack-{cls}" style="width:{pct:.2f}%;" title="{label}: {value:.3f}">{label} {value:.2f}</div>'
    html += "</div><div class=\"cpistack-legend\">"
    for cls, label, value in segs:
        html += f'<span><span class="cpistack-swatch cpistack-{cls}"></span>{label}: {value:.3f} cyc/instr</span>'
    html += "</div>"
    return html


def _render_stack(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📊 Where Did All Those Extra Cycles Come From?")
    key = f"{_NAMESPACE}_{instance_id}_stack"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "This effective CPI is built from real, separately-computed contributions - move a slider and watch the "
            "actual stack recompute.",
            why="Arc 6 showed data-hazard stalls and branch flushes add cycles; Arc 7 showed cache misses add cycles. This stack is those SAME additive contributions, shown together.",
        )
    st.session_state[key] = True

    base_cpi = config.get("base_cpi", 1.0)
    branch_freq = st.slider("Branch frequency", 0.0, 1.0, config.get("branch_frequency", 0.20), 0.01, key=f"{key}_bf")
    mispred_rate = st.slider("Misprediction rate", 0.0, 1.0, config.get("misprediction_rate", 0.10), 0.01, key=f"{key}_mr")
    penalty = st.slider("Misprediction penalty (cycles)", 0, 30, config.get("misprediction_penalty", 6), 1, key=f"{key}_pen")
    mem_frac = st.slider("Fraction of instructions touching memory", 0.0, 1.0, config.get("mem_instruction_fraction", 0.30), 0.01, key=f"{key}_mf")
    miss_rate = st.slider("Cache miss rate", 0.0, 1.0, config.get("miss_rate", 0.05), 0.01, key=f"{key}_missr")
    miss_penalty = st.slider("Miss penalty (cycles)", 0, 100, config.get("miss_penalty_cycles", 40), 1, key=f"{key}_misspen")

    defaults = (config.get("branch_frequency", 0.20), config.get("misprediction_rate", 0.10), config.get("misprediction_penalty", 6),
                config.get("mem_instruction_fraction", 0.30), config.get("miss_rate", 0.05), config.get("miss_penalty_cycles", 40))
    current = (branch_freq, mispred_rate, penalty, mem_frac, miss_rate, miss_penalty)
    if current != defaults:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    branch_contrib = compute_branch_cpi_contribution(branch_freq, mispred_rate, penalty)
    mem_contrib = compute_memory_cpi_contribution(mem_frac, miss_rate, miss_penalty)
    result = compute_effective_cpi(base_cpi, branch=branch_contrib, memory=mem_contrib)

    st.markdown(f"**Effective CPI = {result['effective_cpi']:.3f}**")
    st.markdown(_render_bar_html(base_cpi, branch_contrib, mem_contrib, 0.0, result["effective_cpi"]), unsafe_allow_html=True)

    st.divider()
    st.markdown("**Traced back to where each cycle actually came from**")
    st.code(
        "Branch: RAW dependency in the branch's own operands is irrelevant here - what matters is\n"
        "  branch misprediction -> flush (Arc 6) -> lost work -> extra cycles -> this Branch segment\n"
        "Memory: cache miss (Arc 7) -> memory wait -> extra cycles -> this Memory segment",
        language=None,
    )
    guidance_panel.render_explanation(
        "This bar is not decorative - every pixel of width comes directly from the sliders above, recomputed through "
        "the same effective-CPI model the whole arc uses. Moving Miss Penalty grows ONLY the Memory segment; moving "
        "Misprediction Rate grows ONLY the Branch segment - each contribution really is independent and additive."
    )


def _render_bottleneck(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔎 Where Should You Actually Look First?")
    key = f"{_NAMESPACE}_{instance_id}_bottleneck"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Two machines, two different CPI profiles. Before picking one to investigate, think about what happens if "
            "you could realistically HALVE each machine's largest contribution.",
            why="The biggest bar isn't automatically the best place to spend engineering effort - how much you can realistically improve it matters just as much as its size.",
        )
    st.session_state[key] = True

    machines = config.get("machines", {
        "A": {"base": 1.0, "memory": 1.0, "branch": 0.1},
        "B": {"base": 1.0, "memory": 0.2, "branch": 0.8},
    })
    ic = config.get("instruction_count", 1_000_000)
    ghz = config.get("clock_ghz", 3.0)

    cols = st.columns(len(machines))
    infos = {}
    for (name, profile), col in zip(machines.items(), cols):
        eff = compute_effective_cpi(profile["base"], memory=profile["memory"], branch=profile["branch"])
        infos[name] = {"profile": profile, "effective_cpi": eff["effective_cpi"]}
        with col:
            st.markdown(f"**Machine {name}**")
            st.markdown(_render_bar_html(profile["base"], profile["branch"], profile["memory"], 0.0, eff["effective_cpi"]), unsafe_allow_html=True)
            st.caption(f"Effective CPI = {eff['effective_cpi']:.3f}")

    guess = st.radio(
        "Which machine has the more ACTIONABLE performance problem worth investigating first?",
        [f"Machine A - its memory contribution (1.0) is visually the largest single bar anywhere",
         f"Machine B - its branch contribution (0.8) is nearly its whole CPI beyond the base, so improving branch prediction there recovers the most",
         "Neither - you can't tell without a much more complex model"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        # Quantify: halve each machine's LARGEST contribution and compare resulting CPU-time improvement.
        rows = []
        for name, info in infos.items():
            profile = info["profile"]
            largest_key = max(("memory", "branch"), key=lambda k: profile[k])
            halved = dict(profile)
            halved[largest_key] = profile[largest_key] / 2
            new_eff = compute_effective_cpi(halved["base"], memory=halved["memory"], branch=halved["branch"])
            old_time = compute_cpu_time_from_clock_rate(ic, info["effective_cpi"], ghz * 1e9)
            new_time = compute_cpu_time_from_clock_rate(ic, new_eff["effective_cpi"], ghz * 1e9)
            improvement = (old_time - new_time) / old_time
            rows.append((name, largest_key, improvement))
        st.markdown("**Quantified: halve each machine's OWN largest contribution, measure the real CPU-time improvement**")
        for name, largest_key, improvement in rows:
            st.code(f"Machine {name}: halving its {largest_key} contribution -> {improvement:.1%} CPU-time improvement", language=None)
        best = max(rows, key=lambda r: r[2])
        if (best[0] == "B" and guess.startswith("Machine B")) or (best[0] == "A" and guess.startswith("Machine A")):
            guidance_panel.render_success(f"Correct - Machine {best[0]} offers the bigger realistic improvement ({best[2]:.1%}), from fixing its {best[1]} contribution.")
        else:
            guidance_panel.render_think_again(f"Machine {best[0]} actually offers the bigger realistic improvement ({best[2]:.1%}) - the largest visible bar wasn't the deciding factor by itself.")
        guidance_panel.render_explanation(
            "Both machines have a contribution around the same rough size - but Machine B's branch contribution makes up "
            "a much larger SHARE of its total avoidable (above-base) CPI, so the same proportional fix (halving it) buys "
            "more. 'Biggest number' and 'most worth fixing' are not automatically the same question."
        )
