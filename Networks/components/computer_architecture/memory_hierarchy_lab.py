"""Memory Hierarchy Lab: the Arc 7 engine for Experience 7.2.

    hierarchy_levels   - an interactive Registers -> Cache -> Main Memory
                        -> Storage ladder. Selecting a level shows its
                        relative size/speed/purpose - qualitative
                        teaching-model values, never claimed universal.
    hit_miss_discovery - a tiny real cache; the learner controls the
                        access sequence and sees genuine HIT/MISS
                        results from cache_model, before either term is
                        formally defined.
    block_size_experiment - vary block size (1/2/4/8 words) on a fixed
                        access sequence and watch real hits/misses and
                        transfer size change.

TECHNOLOGY NOTE: the hierarchy ladder uses plain st.columns/st.metric -
four fixed, ordered levels need no layout engine. The tiny-cache and
block-size activities reuse cache_model.run_workload directly.

    Arc 7 experience 7.2
          v
    components.computer_architecture.cache_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.cache_model import make_config, run_workload

_LEVELS = [
    {"name": "Registers", "size": "A few dozen words", "speed": "Fastest - part of the datapath itself", "purpose": "Values the ALU is using RIGHT NOW (Arc 3)"},
    {"name": "Cache", "size": "Kilobytes to a few megabytes", "speed": "Very fast - built from the same kind of fast, small, expensive storage as registers, just more of it", "purpose": "Recently/frequently used memory blocks, kept close to the CPU"},
    {"name": "Main Memory", "size": "Gigabytes", "speed": "Much slower than cache - farther from the CPU, built from denser, cheaper storage", "purpose": "The program's full working data and code"},
    {"name": "Storage", "size": "Far larger than main memory", "speed": "Slowest by far", "purpose": "Everything that must persist after power is removed"},
]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "hierarchy_levels")
    renderer = {
        "hierarchy_levels": _render_hierarchy,
        "hit_miss_discovery": _render_hitmiss,
        "block_size_experiment": _render_blocksize,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown memory_hierarchy_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "memhier")


def _render_hierarchy(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🏛️ Build a Memory Hierarchy")
    key = f"memhier_{instance_id}_levels"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Select each level below to see its role. Then answer: why not just make ALL memory as fast as a register?",
            why="Every level exists because of a real, unavoidable tradeoff between speed, size, and cost - not because engineers didn't think to make everything fast.",
        )
    st.session_state[key] = True

    cols = st.columns(4)
    for i, (level, col) in enumerate(zip(_LEVELS, cols)):
        with col:
            st.metric(level["name"], "↓" if i < 3 else "")
    picked = st.selectbox("Inspect a level", [l["name"] for l in _LEVELS], index=None, placeholder="Pick a level",
                           key=f"{key}_pick", on_change=interaction_tracking.make_touch_callback(f"{key}_pick"))
    if picked is not None:
        level = next(l for l in _LEVELS if l["name"] == picked)
        st.code(f"Relative size: {level['size']}\nRelative speed: {level['speed']}\nTypical role: {level['purpose']}", language=None)

    st.divider()
    q = st.radio(
        "Why not just make ALL memory as fast (and as physically close to the CPU) as a register?",
        ["It's simply never been tried", "Fast, close-to-the-CPU storage is far more expensive and physically larger per bit - building an entire program's memory that way is not practical",
         "Slower memory is a marketing choice, not a real engineering constraint"],
        key=f"{key}_why", index=None,
    )
    if q is not None and interaction_tracking.was_touched(f"{key}_pick"):
        interaction_tracking.mark_interacted(instance_id, "memhier")
        if q.startswith("Fast"):
            guidance_panel.render_success(
                "Correct. Register-speed storage costs far more silicon area and power per bit than the storage further down the hierarchy - "
                "a real, physical tradeoff between speed, capacity, and cost/complexity, not an arbitrary design choice."
            )
        else:
            guidance_panel.render_think_again(
                "The real reason is physical and economic: the fastest, most expensive storage technology can only be built in small "
                "quantities close to the CPU. A whole program's memory built that way would be enormously expensive and power-hungry."
            )
        st.caption(
            "This course's teaching hierarchy uses Registers -> Cache -> Main Memory -> Storage. Real processors often split cache itself "
            "into L1/L2/L3 levels with their own size/speed tradeoffs - the number of levels and their exact organization varies across "
            "real designs; nothing here claims one universal structure."
        )


def _render_hitmiss(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🎯 Hit or Miss? Control the Access Sequence")
    key = f"memhier_{instance_id}_hitmiss"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A tiny real cache below. Pick addresses to access, one at a time, and watch what actually happens on each one.",
            why="Before 'hit' and 'miss' are named, watch the real pattern: the FIRST time an address is touched, and every time after.",
        )
    st.session_state[key] = True

    cfg = make_config(address_width=8, cache_capacity_bytes=16, block_size_bytes=4, associativity="full")
    if f"{key}_history" not in st.session_state:
        st.session_state[f"{key}_history"] = []
    addr = st.selectbox("Pick an address to access", [0, 4, 8, 12, 16, 20], key=f"{key}_addr")
    if st.button("Access this address", key=f"{key}_go"):
        st.session_state[f"{key}_history"].append(addr)
        interaction_tracking.mark_interacted(instance_id, "memhier")
        st.rerun()
    if st.button("↺ Reset cache", key=f"{key}_reset_cache"):
        st.session_state[f"{key}_history"] = []
        st.rerun()

    history = st.session_state[f"{key}_history"]
    if history:
        result = run_workload(history, cfg)
        rows = [f"Access {i+1}: address {r['address']:>3} -> {'HIT' if r['trace']['hit'] else 'MISS'}" for i, r in enumerate(result["records"])]
        st.code("\n".join(rows), language=None)
        st.metric("Hits so far", result["hits"])
        st.metric("Misses so far", result["misses"])
        if result["misses"] and result["hits"]:
            guidance_panel.render_observation(
                "The FIRST access to any address always misses - nothing has been fetched yet. Access that SAME address again, and it hits - "
                "the data is already here, closer to the CPU, no trip to main memory needed."
            )


def _render_blocksize(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📦 Fetched as a Block, Not One Byte at a Time")
    key = f"memhier_{instance_id}_blocksize"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Addresses 100-103 are about to be accessed. This cache doesn't fetch them one at a time - it fetches one whole BLOCK containing "
            "them. Vary the block size and see what actually gets pulled in, and what that costs.",
            why="Spatial locality (Sequence 1 from the last activity) is exactly why fetching a whole neighborhood of bytes at once, instead of one byte per miss, pays off.",
        )
    st.session_state[key] = True

    sequence = config.get("sequence", [100, 101, 102, 103, 104, 108, 112])
    block_size = st.select_slider("Block size (bytes)", options=[4, 8, 16, 32], value=4, key=f"{key}_blocksize",
                                   on_change=interaction_tracking.make_touch_callback(f"{key}_blocksize"))
    cfg = make_config(address_width=10, cache_capacity_bytes=64, block_size_bytes=block_size, associativity="full")
    if not cfg["validation"]["valid"]:
        st.error("Invalid configuration: " + "; ".join(cfg["validation"]["errors"]))
        return
    result = run_workload(sequence, cfg)

    st.markdown(f"**Block size = {block_size} bytes -> {cfg['num_lines']} lines, {cfg['offset_bits']} offset bits**")
    rows = [f"Address {r['address']:>3}: block {r['trace']['decomposition']['block_number']:>2} -> {'HIT' if r['trace']['hit'] else 'MISS (fetches ' + str(block_size) + ' bytes)'}" for r in result["records"]]
    st.code("\n".join(rows), language=None)
    c1, c2, c3 = st.columns(3)
    c1.metric("Hits", result["hits"])
    c2.metric("Misses", result["misses"])
    c3.metric("Total bytes transferred", result["misses"] * block_size)

    if interaction_tracking.was_touched(f"{key}_blocksize"):
        interaction_tracking.mark_interacted(instance_id, "memhier")
        guidance_panel.render_explanation(
            "A larger block captures more of a sequential access pattern's spatial locality in one fetch, turning later nearby accesses into "
            "hits - but each miss now costs more bytes transferred, and some of those bytes may never actually be used if the program jumps "
            "away before reaching them. Larger blocks are not automatically better - they trade fewer misses against a higher cost per miss "
            "and a real risk of fetching data nothing ends up using."
        )
