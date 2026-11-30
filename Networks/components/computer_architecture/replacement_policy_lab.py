"""Replacement Policy Lab: the Arc 7 engine for Experience 7.5.

    lru_discovery       - A, B, A, C on a 2-way set - the learner
                        predicts which block gets evicted BEFORE "LRU" is
                        named, then sees the real eviction.
    policy_compare      - the same access pattern run under LRU, FIFO,
                        and random, real evictions compared side by side.
    miss_type_diagnosis - a real access sequence's misses, each
                        classified compulsory/capacity/conflict by the
                        real 3Cs shadow-simulation in cache_model, with
                        the learner diagnosing BEFORE the classification
                        is revealed.

TECHNOLOGY NOTE: replacement state (valid/tag/recency or insertion
order) for 2-4 ways is a small, fixed table - plain st.columns/st.code,
the same technique the register-file table already used in Arc 5.

    Arc 7 experience 7.5
          v
    components.computer_architecture.cache_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.cache_model import make_config, new_state, access, run_workload


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "lru_discovery")
    renderer = {
        "lru_discovery": _render_lru_discovery,
        "policy_compare": _render_policy_compare,
        "miss_type_diagnosis": _render_miss_diagnosis,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown replacement_policy_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "replacelab")


def _run_seq(blocks: list[int], assoc: int, policy: str, block_size: int = 4) -> dict[str, Any]:
    cfg = make_config(address_width=10, cache_capacity_bytes=block_size * assoc, block_size_bytes=block_size, associativity=assoc, replacement_policy=policy)
    addrs = [b * block_size for b in blocks]
    return run_workload(addrs, cfg)


def _render_lru_discovery(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🪑 The Set Is Full - Which Block Leaves?")
    key = f"replacelab_{instance_id}_lru"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A 2-way set. Access blocks A, then B (the set is now full), then A again, then C (a third block, needing space). "
            "Predict which block gets evicted to make room for C.",
            why="The set only has 2 ways - by the time C arrives, something genuinely has to leave.",
        )
    st.session_state[key] = True

    prediction = st.radio("When C arrives, which block gets evicted - A or B?",
                           ["A - it was accessed first, so it should leave first", "B - it hasn't been touched since A was re-accessed, making it the LEAST RECENTLY used"],
                           key=f"{key}_predict", index=None)
    if prediction is not None:
        interaction_tracking.mark_interacted(instance_id, "replacelab")
        result = _run_seq([0, 1, 0, 2], assoc=2, policy="LRU")
        last = result["records"][-1]
        evicted_tag = last["trace"]["evicted"]["tag"] if last["trace"].get("evicted") else None
        rows = [f"Access {['A','B','A','C'][i]} (block {r['address']//4}): {'HIT' if r['trace']['hit'] else 'MISS'}" + (f", evicts tag {r['trace']['evicted']['tag']}" if r['trace'].get('evicted') else "") for i, r in enumerate(result["records"])]
        st.code("\n".join(rows), language=None)
        if prediction.startswith("B"):
            guidance_panel.render_success("Correct - B was evicted. A was re-touched right before C arrived, making B the least recently used of the two.")
        else:
            guidance_panel.render_think_again("Look at the trace - B was evicted, not A. A's SECOND access reset its own recency, leaving B as the one nobody has touched in the longest time.")
        st.markdown("**Naming it**")
        st.info("**LRU (Least Recently Used)**: when a set is full, evict whichever resident block was accessed longest ago. This is exactly the reasoning you just did by hand.")


def _render_policy_compare(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔄 LRU vs. FIFO vs. Random, Same Sequence")
    key = f"replacelab_{instance_id}_compare"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "The exact same access pattern, evicted three different ways. Compare the real outcomes.",
            why="Different replacement policies can genuinely disagree about which block should leave - neither is universally correct.",
        )
    st.session_state[key] = True

    blocks = config.get("blocks", [0, 1, 0, 2, 1, 3])
    results = {}
    for policy in ["LRU", "FIFO", "random"]:
        results[policy] = _run_seq(blocks, assoc=2, policy=policy)
    cols = st.columns(3)
    for (policy, result), col in zip(results.items(), cols):
        with col:
            st.markdown(f"**{policy}**")
            st.metric("Hits", result["hits"])
            st.metric("Misses", result["misses"])
    q = st.radio("Is one of these three policies always the best choice for every workload?",
                 ["Yes - LRU is always optimal", "No - each makes a different, real tradeoff (tracking cost vs. hit rate); which wins depends on the actual access pattern"],
                 key=f"{key}_q", index=None)
    if q is not None:
        interaction_tracking.mark_interacted(instance_id, "replacelab")
        if q.startswith("No"):
            guidance_panel.render_success("Correct - LRU often performs well, but it requires tracking real recency information every access; FIFO and random cost less to implement, and can win on some patterns.")
        else:
            guidance_panel.render_think_again("LRU is a strong, common default - but it is not universally optimal for every access pattern, and it costs real hardware to track recency precisely.")


def _render_miss_diagnosis(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🕵️ Why Did This Miss Happen?")
    key = f"replacelab_{instance_id}_misstype"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Below is a real access sequence and its misses. For each miss, diagnose WHY it happened, using the evidence, before the real "
            "classification is revealed.",
            why="Not every miss has the same cause - telling them apart is what actually guides a real fix (a bigger cache helps one kind, more associativity helps a different kind, and nothing helps the third).",
        )
    st.session_state[key] = True

    blocks = config.get("blocks", [0, 8, 16, 0, 8, 16])
    cfg = make_config(address_width=10, cache_capacity_bytes=16, block_size_bytes=4, associativity=1)  # 4 lines direct-mapped, blocks 0,8,16 all map to line 0
    addrs = [b * 4 for b in blocks]
    result = run_workload(addrs, cfg)

    miss_records = [r for r in result["records"] if not r["trace"]["hit"]]
    for i, r in enumerate(miss_records):
        st.markdown(f"**Miss #{i+1}: address {r['address']} (block {r['trace']['decomposition']['block_number']})**")
        st.code(f"Was this exact block ever seen before this access? {'No' if r['trace']['compulsory'] else 'Yes'}", language=None)
        guess = st.radio(f"Diagnose miss #{i+1}:", ["compulsory", "capacity", "conflict"], key=f"{key}_guess_{i}", index=None,
                          format_func=lambda x: {"compulsory": "Compulsory - first time this block has ever been referenced",
                                                  "capacity": "Capacity - the cache genuinely doesn't have room for the whole working set, regardless of mapping",
                                                  "conflict": "Conflict - this block collides with another one in the same line/set, even though the cache overall has room"}[x])
        if guess is not None:
            correct = r["classification"]
            if guess == correct:
                st.success(f"Correct: {correct}.")
            else:
                st.error(f"Not quite - the real classification is **{correct}** (verified against a same-capacity fully-associative shadow cache).")

    if all(st.session_state.get(f"{key}_guess_{i}") is not None for i in range(len(miss_records))):
        interaction_tracking.mark_interacted(instance_id, "replacelab")
        guidance_panel.render_explanation(
            "Compulsory misses are unavoidable the first time any block is touched. Capacity misses mean the working set genuinely doesn't fit, "
            "no matter how the cache is organized. Conflict misses mean the DATA WOULD HAVE FIT in a same-size, fully associative cache - only "
            "this cache's limited associativity forced the eviction. Telling them apart tells you what would actually help: more capacity, more "
            "associativity, or neither."
        )
