"""TLB Lab: the Arc 10 engine for Experience 10.5 (and the "TLB Lab"
Sandbox tool).

    motivate_bottleneck  - "every translation needs an extra memory
                            access" - predict the consequence before
                            the TLB is even named.
    structure_comparison - the required, persistent Cache / Page Table
                            / TLB comparison, as an active matching task
                            (not just a static table).
    trace_predict        - a tiny real TLB, a real VPN trace; predict
                            hit/miss one access at a time, connected to
                            locality.
    eat_numerical        - hit path vs. miss path vs. effective access
                            time, derived step by step, then a fresh
                            transfer.
    free_explore         - Sandbox mode: configurable TLB capacity and
                            access trace, real hit/miss/refill output.

    Arc 10 experience 10.5 (+ Sandbox "TLB Lab")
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
    new_tlb, tlb_lookup, tlb_touch, tlb_refill, tlb_hit_path_time, tlb_miss_path_time,
    effective_translation_access_time,
)

_NAMESPACE = "tlblab"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "trace_predict")
    renderer = {
        "motivate_bottleneck": _render_motivate,
        "structure_comparison": _render_comparison,
        "trace_predict": _render_trace,
        "eat_numerical": _render_eat,
        "free_explore": _render_free_explore,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown tlb_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_motivate(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🐢 Every Translation Needs Its Own Memory Access?")
    key = f"{_NAMESPACE}_{instance_id}_motivate"
    mem_time = config.get("memory_time_ns", 50)
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"An ordinary memory access takes {mem_time} ns. A page-table lookup is ALSO a memory access - also "
            f"{mem_time} ns. Predict what happens to average memory-access time if every single access needs a "
            "translation step AND the actual access, before any relief mechanism is introduced.",
            why="Right now, nothing caches a translation - every access pays the full page-table cost.",
        )
    st.session_state[key] = True

    guess = st.radio(
        "If every access requires a page-table lookup first, what happens to average access time?",
        ["No change - the page-table lookup is free", f"It roughly DOUBLES - every access now pays {mem_time} ns for translation PLUS {mem_time} ns for the real access",
         "It roughly halves"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        st.code(f"Without any caching: every access = {mem_time} ns (translation) + {mem_time} ns (real access) = {2*mem_time} ns", language=None)
        if guess.startswith("It roughly DOUBLES"):
            guidance_panel.render_success(f"Correct - translation alone would roughly double every memory access, to {2*mem_time} ns.")
        else:
            guidance_panel.render_think_again(f"Every access now pays {mem_time} ns extra for translation - roughly DOUBLING average access time to {2*mem_time} ns.")
        guidance_panel.render_explanation(
            "This is genuinely too expensive to accept as-is. The fix is the same idea Arc 7 already used for data: "
            "cache the RESULT of a lookup that's likely to be reused soon - here, cache recent translations."
        )


_STRUCTURE_ROWS = [
    {"row": "Cache", "stores": "data blocks", "answers": "Do I already have this DATA nearby?"},
    {"row": "Page table", "stores": "VPN -> PFN mappings", "answers": "Where does this page map?"},
    {"row": "TLB", "stores": "RECENT VPN -> PFN mappings", "answers": "Do I already know this TRANSLATION?"},
]


def _render_comparison(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧭 Cache, Page Table, TLB - Three Different Structures")
    key = f"{_NAMESPACE}_{instance_id}_compare"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Before seeing the reference table, match each structure to what it actually stores and what question it answers.",
            why="These three are constantly confused - naming them precisely now prevents that confusion later.",
        )
    st.session_state[key] = True

    stores_options = ["data blocks", "VPN -> PFN mappings", "RECENT VPN -> PFN mappings"]
    answers_options = ["Do I already have this DATA nearby?", "Where does this page map?", "Do I already know this TRANSLATION?"]
    all_correct = True
    any_answered = False
    for row in _STRUCTURE_ROWS:
        c1, c2 = st.columns(2)
        s_guess = c1.selectbox(f"{row['row']} stores:", ["—"] + stores_options, key=f"{key}_{row['row']}_s")
        a_guess = c2.selectbox(f"{row['row']} answers:", ["—"] + answers_options, key=f"{key}_{row['row']}_a")
        if s_guess != "—" or a_guess != "—":
            any_answered = True
        if s_guess != row["stores"] or a_guess != row["answers"]:
            all_correct = False
    if any_answered:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if all_correct and all(st.session_state.get(f"{key}_{r['row']}_s", "—") != "—" for r in _STRUCTURE_ROWS):
        guidance_panel.render_success("All correct.")
        st.table(_STRUCTURE_ROWS)
        guidance_panel.render_explanation(
            "This comparison is worth memorizing precisely: a CACHE miss means the DATA wasn't nearby; a TLB miss "
            "means the TRANSLATION wasn't cached (the page might still be perfectly present); a page fault (10.6) "
            "means the PAGE itself isn't resident at all. Three different failures, three different causes."
        )


def _render_trace(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔮 Predict the TLB, One Access at a Time")
    key = f"{_NAMESPACE}_{instance_id}_trace"
    capacity = config.get("tlb_capacity", 2)
    trace = config.get("vpn_trace", [3, 3, 3, 7, 3, 8, 7, 3])

    idx = st.session_state.get(f"{key}_idx", 0)
    if f"{key}_tlb" not in st.session_state:
        st.session_state[f"{key}_tlb"] = new_tlb(capacity)
    tlb = st.session_state[f"{key}_tlb"]

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"A {capacity}-entry TLB, empty at the start. Real VPN accesses: {trace}. Predict HIT or MISS before each is revealed.",
            why="This is real locality: repeated/recent page references are exactly what a TLB is good at catching.",
        )
    st.session_state[key] = True

    if idx >= len(trace):
        st.success(f"✅ All {len(trace)} accesses stepped through.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if st.button("Restart", key=f"{key}_restart"):
            st.session_state[f"{key}_idx"] = 0
            st.session_state[f"{key}_tlb"] = new_tlb(capacity)
            st.rerun()
        return

    vpn = trace[idx]
    st.progress(idx / len(trace), text=f"Access {idx + 1} of {len(trace)}: VPN {vpn}")
    st.caption(f"Current TLB contents: {sorted(tlb['entries'].keys()) or 'empty'}")

    guess = st.radio(f"VPN {vpn} - hit or miss?", ["Hit", "Miss"], index=None, key=f"{key}_{idx}_guess")
    if guess is not None and st.button("Reveal", key=f"{key}_{idx}_reveal"):
        st.session_state[f"{key}_{idx}_revealed"] = True
        st.rerun()

    if st.session_state.get(f"{key}_{idx}_revealed"):
        cached = tlb_lookup(tlb, vpn)
        real_hit = cached is not None
        if real_hit:
            tlb_touch(tlb, vpn)
        else:
            tlb_refill(tlb, vpn, pfn=vpn * 10, permission="RW")
        real_label = "Hit" if real_hit else "Miss"
        if guess == real_label:
            guidance_panel.render_success(f"Correct - {real_label}.")
        else:
            guidance_panel.render_think_again(f"It was actually a {real_label} - VPN {vpn} {'was' if real_hit else 'was not'} in the TLB's {sorted(tlb['entries'].keys())} at that point.")
        if st.button("Next access", key=f"{key}_{idx}_next"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.session_state[f"{key}_idx"] = idx + 1
            st.rerun()
        if idx == len(trace) - 1 or trace[idx:idx + 3].count(vpn) >= 2:
            guidance_panel.render_observation(
                "Notice: pages accessed repeatedly/recently keep hitting once cached - this is translation locality, "
                "the same reason data caching works at all."
            )


def _render_eat(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Effective Translation Access Time")
    key = f"{_NAMESPACE}_{instance_id}_eat"
    tlb_time = config.get("tlb_lookup_time_ns", 1)
    mem_time = config.get("memory_time_ns", 50)
    hit_rate = config.get("tlb_hit_rate", 0.95)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"TLB lookup = {tlb_time} ns, memory access = {mem_time} ns, TLB hit rate = {hit_rate:.0%}. Work out the "
            "hit path, the miss path, and the effective access time, one step at a time.",
            why="Teaching model: TLB lookup, page-table access, and the real memory access are modeled sequentially - never overlapped.",
        )
    st.session_state[key] = True

    st.markdown("**Step 1 - the HIT path:** TLB lookup, then the real access.")
    hit_guess = st.number_input("Predict the hit-path time (ns):", min_value=0.0, step=1.0, key=f"{key}_hit_guess")
    if st.button("Reveal hit path", key=f"{key}_reveal_hit"):
        st.session_state[f"{key}_hit_revealed"] = True
        st.rerun()
    if st.session_state.get(f"{key}_hit_revealed"):
        hit_path = tlb_hit_path_time(tlb_time, mem_time)
        st.code(f"hit path = {tlb_time} + {mem_time} = {hit_path} ns", language=None)
        if abs(hit_guess - hit_path) < 0.5:
            guidance_panel.render_success(f"Correct: {hit_path} ns.")
        else:
            guidance_panel.render_think_again(f"You predicted {hit_guess}; it's {hit_path} ns.")

        st.divider()
        st.markdown("**Step 2 - the MISS path:** TLB lookup (misses), a page-table access, THEN the real access.")
        miss_guess = st.number_input("Predict the miss-path time (ns):", min_value=0.0, step=1.0, key=f"{key}_miss_guess")
        if st.button("Reveal miss path", key=f"{key}_reveal_miss"):
            st.session_state[f"{key}_miss_revealed"] = True
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        if st.session_state.get(f"{key}_miss_revealed"):
            miss_path = tlb_miss_path_time(tlb_time, mem_time, mem_time)
            st.code(f"miss path = {tlb_time} + {mem_time} + {mem_time} = {miss_path} ns", language=None)
            if abs(miss_guess - miss_path) < 0.5:
                guidance_panel.render_success(f"Correct: {miss_path} ns.")
            else:
                guidance_panel.render_think_again(f"You predicted {miss_guess}; it's {miss_path} ns.")

            st.divider()
            st.markdown(f"**Step 3 - combine with hit rate = {hit_rate:.0%}:** most accesses take the hit path, a few take the far more expensive miss path.")
            combine_guess = st.number_input("Predict the effective access time (ns) before combining:", min_value=0.0, step=1.0, key=f"{key}_combine_guess")
            if st.button("Reveal EAT", key=f"{key}_reveal_combine"):
                st.session_state[f"{key}_combine_revealed"] = True
                st.rerun()
            if st.session_state.get(f"{key}_combine_revealed"):
                eat = effective_translation_access_time(hit_rate, hit_path, miss_path)
                st.code(f"EAT = {hit_rate}({hit_path}) + {1-hit_rate:.2f}({miss_path}) = {hit_rate*hit_path:.2f} + {(1-hit_rate)*miss_path:.2f} = {eat:.2f} ns", language=None)
                if abs(combine_guess - eat) < 0.5:
                    guidance_panel.render_success(f"Correct: {eat:.2f} ns.")
                else:
                    guidance_panel.render_think_again(f"You predicted {combine_guess}; it's {eat:.2f} ns.")
                guidance_panel.render_explanation(
                    f"Even a {hit_rate:.0%} hit rate leaves EAT at {eat:.2f} ns, noticeably above the pure hit-path time "
                    f"of {hit_path} ns - the rare miss path is expensive enough to matter, echoing Arc 9's own lesson "
                    "about rare-but-costly events."
                )
                st.divider()
                st.markdown("**Transfer:** new hit rate = 90%. Recompute EAT.")
                new_rate = 0.90
                new_guess = st.number_input("Predict the new EAT (ns):", min_value=0.0, step=1.0, key=f"{key}_transfer_guess")
                if st.button("Reveal transfer result", key=f"{key}_transfer_reveal"):
                    new_eat = effective_translation_access_time(new_rate, hit_path, miss_path)
                    st.code(f"EAT = {new_rate}({hit_path}) + {1-new_rate:.2f}({miss_path}) = {new_eat:.2f} ns", language=None)
                    if abs(new_guess - new_eat) < 0.5:
                        guidance_panel.render_success(f"Correct: {new_eat:.2f} ns.")
                    else:
                        guidance_panel.render_think_again(f"You predicted {new_guess}; it's {new_eat:.2f} ns.")


def _render_free_explore(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧪 TLB Lab")
    capacity = st.slider("TLB capacity", 1, 8, config.get("tlb_capacity", 4), key=f"{instance_id}_cap")
    trace_str = st.text_input("VPN access trace (comma-separated)", value=",".join(str(v) for v in config.get("vpn_trace", [1, 2, 1, 3, 1, 2, 4])), key=f"{instance_id}_trace")
    try:
        trace = [int(x.strip()) for x in trace_str.split(",") if x.strip() != ""]
    except ValueError:
        st.error("Enter a comma-separated list of non-negative integers.")
        return
    if capacity != config.get("tlb_capacity", 4) or trace_str != ",".join(str(v) for v in config.get("vpn_trace", [1, 2, 1, 3, 1, 2, 4])):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    tlb = new_tlb(capacity)
    hits, misses, refills = 0, 0, 0
    rows = []
    for vpn in trace:
        cached = tlb_lookup(tlb, vpn)
        if cached is not None:
            tlb_touch(tlb, vpn)
            hits += 1
            rows.append({"VPN": vpn, "Result": "HIT"})
        else:
            tlb_refill(tlb, vpn, pfn=vpn * 10, permission="RW")
            misses += 1
            refills += 1
            rows.append({"VPN": vpn, "Result": "MISS (refilled)"})
    st.table(rows)
    n = len(trace)
    c1, c2, c3 = st.columns(3)
    c1.metric("Hits", hits)
    c2.metric("Misses", misses)
    c3.metric("Hit rate", f"{hits/n:.0%}" if n else "—")
