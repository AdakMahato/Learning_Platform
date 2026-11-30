"""Cache Mapping Lab: the Arc 7 engine for Experience 7.4.

    direct_mapped      - more memory blocks than cache lines, so blocks
                        must share (BlockNumber mod NumLines) - shown by
                        selection, then a real A/B/A/B conflict sequence.
    cache_lookup       - a full, real lookup for a selected address:
                        address -> tag/index/offset -> set -> valid check
                        -> tag comparison -> HIT/MISS, generated from
                        cache_model, including the valid-bit case.
    set_associative    - the same conflict sequence from direct_mapped,
                        re-run on a real 2-way set-associative cache.
    fully_associative  - the same sequence again, fully associative.
    mapping_comparison - all three mappings, same sequence, side by side.

TECHNOLOGY NOTE: direct-mapping's block->line arrows and the set/way
comparison are both small, fixed-shape diagrams - rendered as plain
st.code/st.columns, the same technique already proven for MUX/decoder
diagrams in Arc 2 and the datapath diagram in Arc 3.

    Arc 7 experience 7.4
          v
    components.computer_architecture.cache_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.cache_model import make_config, decompose_address, new_state, access, run_workload

_CONFLICT_SEQ_LABEL = "A, B, A, B (A and B both map to the same cache line)"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "direct_mapped")
    renderer = {
        "direct_mapped": _render_direct,
        "cache_lookup": _render_lookup,
        "set_associative": _render_set_assoc,
        "fully_associative": _render_full_assoc,
        "mapping_comparison": _render_comparison,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown cache_mapping_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "cachemap")


def _default_cfg(assoc) -> dict[str, Any]:
    return make_config(address_width=10, cache_capacity_bytes=32, block_size_bytes=4, associativity=assoc)


def _render_direct(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🗺️ Put the Data in the Right Place")
    key = f"cachemap_{instance_id}_direct"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "This cache has only 8 lines, but memory has far more than 8 blocks. Pick a block below and see which cache line it's forced to share "
            "with other blocks.",
            why="Whenever there are more memory blocks than cache lines, some blocks MUST share a location - direct mapping is simply the rule for who shares with whom.",
        )
    st.session_state[key] = True

    cfg = _default_cfg(1)
    block = st.selectbox("Pick a memory block number", list(range(16)), index=None, placeholder="Pick a block",
                          key=f"{key}_block", on_change=interaction_tracking.make_touch_callback(f"{key}_block"))
    if block is not None:
        line = block % cfg["num_lines"]
        st.code(f"CacheLine = BlockNumber mod NumberOfLines = {block} mod {cfg['num_lines']} = {line}", language=None)
        others = [b for b in range(16) if b % cfg["num_lines"] == line and b != block]
        st.caption(f"Every other block that also maps to line {line}: {others}")

    if interaction_tracking.was_touched(f"{key}_block"):
        interaction_tracking.mark_interacted(instance_id, "cachemap")

    st.divider()
    st.markdown(f"**Now a real conflict: {_CONFLICT_SEQ_LABEL}**")
    block_a, block_b = 0, cfg["num_lines"]  # guaranteed same line
    addr_a, addr_b = block_a * cfg["block_size_bytes"], block_b * cfg["block_size_bytes"]
    result = run_workload([addr_a, addr_b, addr_a, addr_b], cfg)
    rows = [f"Access {i+1} ({'A' if i % 2 == 0 else 'B'}, block {r['trace']['decomposition']['block_number']}): {'HIT' if r['trace']['hit'] else 'MISS'}" for i, r in enumerate(result["records"])]
    st.code("\n".join(rows), language=None)
    explain = st.radio("Why does B miss on its second access, even though nothing else touched B's line in between except A?",
                        ["The cache has a hardware bug", "A and B share the same cache line, so every access to one evicts the other - this is a direct-mapped conflict, not a malfunction"],
                        key=f"{key}_explain", index=None)
    if explain is not None:
        if explain.startswith("A and B"):
            guidance_panel.render_success("Correct - this is completely normal, expected direct-mapped behavior, not a defect.")
        else:
            guidance_panel.render_think_again("Nothing is broken - A and B mapping to the same line means each one's arrival evicts the other, every time.")


def _render_lookup(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔍 A Complete, Real Cache Lookup")
    key = f"cachemap_{instance_id}_lookup"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Access a sequence of addresses and watch every real step of the lookup - decomposition, set selection, valid check, tag comparison.",
            why="This is the exact sequence a real cache follows for every single access - nothing is skipped or assumed.",
        )
    st.session_state[key] = True

    cfg = _default_cfg(1)
    if f"{key}_state" not in st.session_state:
        st.session_state[f"{key}_state"] = new_state(cfg)
        st.session_state[f"{key}_log"] = []
    addr = st.number_input("Address to access", min_value=0, max_value=(1 << cfg["address_width"]) - 1, value=0, key=f"{key}_addr")
    if st.button("Access", key=f"{key}_go"):
        trace = access(st.session_state[f"{key}_state"], cfg, int(addr))
        st.session_state[f"{key}_log"].append(trace)
        interaction_tracking.mark_interacted(instance_id, "cachemap")
        st.rerun()
    if st.button("↺ Reset cache", key=f"{key}_reset"):
        st.session_state[f"{key}_state"] = new_state(cfg)
        st.session_state[f"{key}_log"] = []
        st.rerun()

    log = st.session_state.get(f"{key}_log", [])
    if log:
        last = log[-1]
        d = last["decomposition"]
        st.markdown("**Step by step**")
        st.code(
            f"1. Address {d['address']} -> binary {d['address_bin']}\n"
            f"2. Decompose: tag={d['tag']} ({d['tag_bin']}), index/set={d['set_index']} ({d['index_bin']}), offset={d['offset']} ({d['offset_bin']})\n"
            f"3. Look inside set {d['set_index']}\n"
            f"4. Valid check + tag comparison against every way in that set\n"
            f"5. Result: {'HIT (way ' + str(last['way']) + ')' if last['hit'] else 'MISS'}"
            + (f" -> evicted way {last['evicted']['way']} (tag {last['evicted']['tag']})" if last.get("evicted") else ""),
            language=None,
        )


def _render_set_assoc(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🅱️ The Same Conflict, With a 2-Way Set")
    key = f"cachemap_{instance_id}_setassoc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Direct mapping caused a real, repeated conflict for A and B. Here's the SAME two blocks, on a 2-way set-associative cache instead.",
            why="Direct mapping forces exactly one destination per block. Set associativity gives each set MULTIPLE ways - A and B no longer have to evict each other.",
        )
    st.session_state[key] = True
    cfg = _default_cfg(2)
    block_a, block_b = 0, cfg["num_sets"]
    addr_a, addr_b = block_a * cfg["block_size_bytes"], block_b * cfg["block_size_bytes"]
    result = run_workload([addr_a, addr_b, addr_a, addr_b], cfg)
    rows = [f"Access {i+1} ({'A' if i % 2 == 0 else 'B'}): {'HIT' if r['trace']['hit'] else 'MISS'}" for i, r in enumerate(result["records"])]
    st.code("\n".join(rows), language=None)
    st.metric("Total misses", result["misses"])
    q = st.radio("Why does this 2-way cache handle A and B so much better than the direct-mapped one did?",
                 ["The cache is simply bigger overall", "The set A and B map to now has TWO ways - each can occupy its own way in that set, without evicting the other"],
                 key=f"{key}_q", index=None)
    if q is not None:
        interaction_tracking.mark_interacted(instance_id, "cachemap")
        if q.startswith("The set"):
            guidance_panel.render_success("Correct - same total capacity as the direct-mapped cache, but now each set holds 2 candidate blocks instead of 1.")
        else:
            guidance_panel.render_think_again("Total capacity is unchanged - what changed is that each SET now has 2 ways, so A and B can both stay resident.")


def _render_full_assoc(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🅰️ Fully Associative: A Block Can Go Anywhere")
    key = f"cachemap_{instance_id}_fullassoc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Run the same A/B/A/B sequence on a fully associative cache of the same total size.",
            why="A fully associative cache has exactly one set, containing every line - a block is never forced into one specific location.",
        )
    st.session_state[key] = True
    cfg = _default_cfg("full")
    block_a, block_b = 0, 1
    addr_a, addr_b = block_a * cfg["block_size_bytes"], block_b * cfg["block_size_bytes"]
    result = run_workload([addr_a, addr_b, addr_a, addr_b], cfg)
    rows = [f"Access {i+1} ({'A' if i % 2 == 0 else 'B'}): {'HIT' if r['trace']['hit'] else 'MISS'}" for i, r in enumerate(result["records"])]
    st.code("\n".join(rows), language=None)
    st.caption(f"num_sets = {cfg['num_sets']} (exactly one set, containing all {cfg['num_lines']} lines) - so there is no index field at all to force a conflict; every valid way is checked by tag alone.")
    interaction_tracking.mark_interacted(instance_id, "cachemap")


def _render_comparison(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚖️ Same Sequence, Three Mappings")
    key = f"cachemap_{instance_id}_compare"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "The exact same address sequence, run through direct-mapped, 2-way set-associative, and fully associative caches of the SAME total size.",
            why="Comparing real behavior side by side is what actually teaches the tradeoff - not memorizing three separate definitions.",
        )
    st.session_state[key] = True

    sequence_blocks = config.get("sequence_blocks", [0, 8, 0, 8, 1, 0, 8])
    results = {}
    for label, assoc in [("Direct-mapped", 1), ("2-way set associative", 2), ("Fully associative", "full")]:
        cfg = _default_cfg(assoc)
        addrs = [b * cfg["block_size_bytes"] for b in sequence_blocks]
        results[label] = (run_workload(addrs, cfg), cfg)

    cols = st.columns(3)
    for (label, (result, cfg)), col in zip(results.items(), cols):
        with col:
            st.markdown(f"**{label}**")
            st.metric("Hits", result["hits"])
            st.metric("Misses", result["misses"])
            st.caption(f"{cfg['num_sets']} set(s), {cfg['associativity']} way(s) each")

    explanation = st.text_area("In your own words: why does the SAME sequence produce different hit counts across these three mappings?",
                                key=f"{key}_explain", height=90)
    if explanation.strip():
        interaction_tracking.mark_interacted(instance_id, "cachemap")
        guidance_panel.render_observation(
            "All three caches have the exact same total capacity - the difference is entirely in how much FREEDOM each block has in choosing "
            "where to live. More associativity means fewer forced evictions from blocks that happen to share a set, at the cost of needing to "
            "compare against more tags on every single lookup."
        )
