"""Cache Capstone Lab: the Arc 7 engine for Experience 7.7, "Keep the CPU
Fed."

    predict     - commit hit/miss predictions for a real workload before
                  any reveal.
    trace       - step through a workload one access at a time with a
                  full real lookup (address -> tag/index/offset -> set ->
                  valid/tag -> HIT/MISS -> replacement).
    diagnose    - classify every real miss (compulsory/capacity/conflict)
                  from evidence, across the four required workloads.
    optimize    - a real, validated, live-recomputing cache configurator
                  (size, block size, associativity, replacement, write
                  policy) run against a chosen workload.
    performance - hit rate, miss rate, AMAT, and CPI impact for the
                  current configuration, compared across configurations.
    debug       - two independent, evidence-first faults: valid bit
                  ignored, and a wrong replacement victim.

WORKLOADS (all real, all drive every mode above from the same data):
    A - sequential traversal (spatial locality)
    B - repeated hot addresses (temporal locality)
    C - conflicting addresses (direct-map conflict behavior)
    D - larger working set (capacity behavior)

TECHNOLOGY NOTE: reuses every rendering technique already evaluated and
proven in Experiences 7.1-7.6 (plain st.code/st.columns/st.metric) - the
capstone's real complexity is in the CONFIGURATION SPACE and the
WORKLOAD COMPARISON, not in needing a new visualization technology.

    Arc 7 experience 7.7 (capstone)
          v
    components.computer_architecture.cache_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.cache_model import (
    make_config, decompose_address, new_state, access, run_workload, amat, cpi_memory_contribution,
)
from components.computer_architecture.pipeline_model import effective_cpi

_WORKLOADS = {
    "A - Sequential traversal": [0, 4, 8, 12, 16, 20, 24, 28],
    "B - Repeated hot addresses": [0, 32, 0, 32, 0, 32, 0, 32],
    "C - Conflicting addresses": [0, 64, 0, 64, 0, 64],
    "D - Larger working set": [0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 0, 4, 8, 12],
}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "predict")
    renderer = {
        "predict": _render_predict, "trace": _render_trace, "diagnose": _render_diagnose,
        "optimize": _render_optimize, "performance": _render_performance, "debug": _render_debug,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown cache_capstone_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "cachecapstone")


def _default_cfg(**overrides) -> dict[str, Any]:
    base = dict(address_width=10, cache_capacity_bytes=32, block_size_bytes=4, associativity=1, replacement_policy="LRU", write_policy="write-through", write_miss_policy="write-allocate")
    base.update(overrides)
    return make_config(**base)


def _workload_picker(key: str, config: dict[str, Any]) -> list[int]:
    default = config.get("workload", "A - Sequential traversal")
    choice = st.selectbox("Workload", list(_WORKLOADS.keys()), index=list(_WORKLOADS.keys()).index(default), key=key)
    return _WORKLOADS[choice]


def _render_predict(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🎯 Predict Before You Run")
    key = f"cachecapstone_{instance_id}_predict"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Pick a workload and predict what happens on each of its first 4 accesses, before running anything for real.",
            why="Everything this arc built - locality, mapping, hit/miss - should now let you predict real cache behavior, not just describe it after the fact.",
        )
    st.session_state[key] = True

    addrs = _workload_picker(f"{key}_wl", config)
    cfg = _default_cfg()
    st.markdown(f"Cache: {cfg['associativity_label']}, {cfg['num_lines']} lines, {cfg['block_size_bytes']}-byte blocks")
    predictions = []
    for i, a in enumerate(addrs[:4]):
        p = st.radio(f"Access {i+1}, address {a}:", ["HIT", "MISS"], key=f"{key}_p{i}", index=None, horizontal=True)
        predictions.append(p)
    if all(p is not None for p in predictions):
        interaction_tracking.mark_interacted(instance_id, "cachecapstone")
        result = run_workload(addrs[:4], cfg)
        correct = 0
        for i, (p, r) in enumerate(zip(predictions, result["records"])):
            actual = "HIT" if r["trace"]["hit"] else "MISS"
            ok = p == actual
            correct += ok
            (st.success if ok else st.error)(f"Access {i+1} (addr {r['address']}): predicted {p}, actual {actual}" + ("" if ok else f" (block {r['trace']['decomposition']['block_number']}, set {r['trace']['decomposition']['set_index']})"))
        st.metric("Predictions correct", f"{correct}/4")


def _render_trace(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔬 Step Through Every Real Access")
    key = f"cachecapstone_{instance_id}_trace"
    if key not in st.session_state:
        guidance_panel.render_task_intro("STEP through a real workload, one access at a time, seeing the complete lookup for each.",
                                          why="This is the complete real path every request follows: address -> decomposition -> set -> valid/tag -> hit/miss -> replacement.")
    st.session_state[key] = True

    addrs = _workload_picker(f"{key}_wl", config)
    cfg = _default_cfg()
    if f"{key}_state" not in st.session_state:
        st.session_state[f"{key}_state"] = new_state(cfg)
        st.session_state[f"{key}_i"] = 0
        st.session_state[f"{key}_log"] = []
    i = st.session_state[f"{key}_i"]

    b1, b2 = st.columns(2)
    with b1:
        if st.button("▶ STEP", key=f"{key}_step", disabled=i >= len(addrs)):
            trace = access(st.session_state[f"{key}_state"], cfg, addrs[i])
            st.session_state[f"{key}_log"].append(trace)
            st.session_state[f"{key}_i"] = i + 1
            interaction_tracking.mark_interacted(instance_id, "cachecapstone")
            st.rerun()
    with b2:
        if st.button("↺ RESET", key=f"{key}_reset"):
            st.session_state[f"{key}_state"] = new_state(cfg)
            st.session_state[f"{key}_i"] = 0
            st.session_state[f"{key}_log"] = []
            st.rerun()

    log = st.session_state.get(f"{key}_log", [])
    if log:
        last = log[-1]
        d = last["decomposition"]
        st.code(
            f"Requested address: {d['address']} (binary {d['address_bin']})\n"
            f"tag={d['tag']} ({d['tag_bin']}), index={d['set_index']} ({d['index_bin']}), offset={d['offset']} ({d['offset_bin']})\n"
            f"Set {d['set_index']}: valid+tag comparison across all ways\n"
            f"Result: {'HIT way ' + str(last['way']) if last['hit'] else 'MISS'}"
            + (f" -> evict way {last['evicted']['way']} (tag {last['evicted']['tag']}, written back={last['evicted']['written_back']})" if last.get("evicted") else ""),
            language=None,
        )
        st.metric("Accesses so far", len(log))
        st.metric("Hits so far", sum(1 for t in log if t["hit"]))


def _render_diagnose(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🕵️ Classify Every Miss, Across Workloads")
    key = f"cachecapstone_{instance_id}_diagnose"
    if key not in st.session_state:
        guidance_panel.render_task_intro("Pick a workload, then diagnose each of its misses using the real evidence.",
                                          why="Different workloads are DESIGNED to trigger different miss types - seeing this across all four makes the distinction concrete.")
    st.session_state[key] = True

    addrs = _workload_picker(f"{key}_wl", config)
    cfg = _default_cfg()
    result = run_workload(addrs, cfg)
    misses = [r for r in result["records"] if not r["trace"]["hit"]]
    correct_count = 0
    for i, r in enumerate(misses):
        st.markdown(f"**Miss #{i+1}: address {r['address']} (block {r['trace']['decomposition']['block_number']}, set {r['trace']['decomposition']['set_index']})**")
        seen_before = not r["trace"]["compulsory"]
        st.code(f"Seen this exact block before? {'Yes' if seen_before else 'No'}", language=None)
        guess = st.radio(f"Diagnosis for miss #{i+1}:", ["compulsory", "capacity", "conflict"], key=f"{key}_g{i}", index=None, horizontal=True)
        if guess is not None:
            if guess == r["classification"]:
                st.success("Correct.")
                correct_count += 1
            else:
                st.error(f"Actual: {r['classification']}.")
    if misses and all(st.session_state.get(f"{key}_g{i}") is not None for i in range(len(misses))):
        interaction_tracking.mark_interacted(instance_id, "cachecapstone")
        st.metric("Diagnoses correct", f"{correct_count}/{len(misses)}")


def _render_optimize(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🛠️ Configure a Real Cache")
    key = f"cachecapstone_{instance_id}_optimize"
    if key not in st.session_state:
        guidance_panel.render_task_intro("Change any setting below - everything recomputes live from the real model, including validation.",
                                          why="Real cache design is exactly this: every choice (size, block size, associativity, policy) has a real, computable consequence.")
    st.session_state[key] = True

    c1, c2, c3 = st.columns(3)
    with c1:
        capacity = st.select_slider("Cache capacity (bytes)", options=[16, 32, 64, 128], value=32, key=f"{key}_cap")
    with c2:
        block = st.select_slider("Block size (bytes)", options=[4, 8, 16], value=4, key=f"{key}_blk")
    with c3:
        assoc = st.selectbox("Associativity", [1, 2, 4, "full"], key=f"{key}_assoc")
    c4, c5 = st.columns(2)
    with c4:
        replacement = st.selectbox("Replacement policy", ["LRU", "FIFO", "random"], key=f"{key}_rep")
    with c5:
        write_policy = st.selectbox("Write policy", ["write-through", "write-back"], key=f"{key}_wp")

    cfg = _default_cfg(cache_capacity_bytes=capacity, block_size_bytes=block, associativity=assoc, replacement_policy=replacement, write_policy=write_policy)
    if not cfg["validation"]["valid"]:
        st.error("Invalid configuration: " + "; ".join(cfg["validation"]["errors"]))
        return
    st.code(f"Lines={cfg['num_lines']}, Sets={cfg['num_sets']}, Offset bits={cfg['offset_bits']}, Index bits={cfg['index_bits']}, Tag bits={cfg['tag_bits']}", language=None)

    addrs = _workload_picker(f"{key}_wl", config)
    result = run_workload(addrs, cfg)
    c6, c7 = st.columns(2)
    c6.metric("Hits", result["hits"])
    c7.metric("Misses", result["misses"])
    interaction_tracking.mark_interacted(instance_id, "cachecapstone")


def _render_performance(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📊 Compare Two Real Configurations")
    key = f"cachecapstone_{instance_id}_performance"
    if key not in st.session_state:
        guidance_panel.render_task_intro("Config A (small, direct-mapped) vs. Config B (larger, 4-way) - run both against every workload and compare real performance.",
                                          why="There is no universally correct cache design - only a design that fits a given workload's own access pattern better or worse.")
    st.session_state[key] = True

    cfg_a = _default_cfg(cache_capacity_bytes=16, block_size_bytes=4, associativity=1)
    cfg_b = _default_cfg(cache_capacity_bytes=64, block_size_bytes=4, associativity=4)
    hit_time, miss_penalty = config.get("hit_time", 1.0), config.get("miss_penalty", 50.0)

    rows = []
    for label, addrs in _WORKLOADS.items():
        ra = run_workload(addrs, cfg_a)
        rb = run_workload(addrs, cfg_b)
        amat_a, amat_b = amat(hit_time, ra["miss_rate"], miss_penalty), amat(hit_time, rb["miss_rate"], miss_penalty)
        rows.append((label, ra["miss_rate"], amat_a, rb["miss_rate"], amat_b))

    st.markdown(f"**Config A**: {cfg_a['associativity_label']}, {cfg_a['num_lines']} lines, {cfg_a['cache_capacity_bytes']} B — **Config B**: {cfg_b['associativity_label']}, {cfg_b['num_lines']} lines, {cfg_b['cache_capacity_bytes']} B")
    lines = ["Workload | A miss rate | A AMAT | B miss rate | B AMAT"]
    for label, mra, aa, mrb, ab in rows:
        lines.append(f"{label:30s} | {mra:.0%} | {aa:.2f} ns | {mrb:.0%} | {ab:.2f} ns")
    st.code("\n".join(lines), language=None)

    choice = st.radio("Which configuration would you recommend overall?", ["Config A - smaller, simpler, cheaper", "Config B - larger, more associative, more capable", "It depends on the workload - neither wins universally"],
                       key=f"{key}_choice", index=None)
    justification = st.text_area("Justify your choice using the real numbers above:", key=f"{key}_justify", height=90)
    if choice is not None and justification.strip():
        interaction_tracking.mark_interacted(instance_id, "cachecapstone")
        guidance_panel.render_observation(
            "There is no single correct answer here - Config B's extra capacity and associativity clearly help on the conflict-heavy and "
            "larger-working-set workloads, but cost more hardware for no measurable benefit on a purely sequential workload that already fits "
            "comfortably in Config A. A real design choice depends entirely on the actual workloads the machine needs to run well."
        )


def _faulty_valid_ignored(addr: int, cfg: dict[str, Any]) -> dict[str, Any]:
    """Deliberately broken lookup: treats ANY tag match as a hit, even in
    a way whose valid bit is still 0 (uninitialized). On a fresh cache,
    every way's stored tag defaults to 0 - so an address whose real tag
    is 0 incorrectly reports HIT on the very first (compulsory) access."""
    d = decompose_address(addr, cfg)
    # every way starts with tag=None in the real model; the faulty model
    # instead treats an uninitialized tag as 0 and skips the valid check
    fake_stored_tag = 0
    return {"decomposition": d, "hit": d["tag"] == fake_stored_tag}


def _faulty_wrong_victim(blocks: list[int], cfg: dict[str, Any]) -> dict[str, Any]:
    """Deliberately broken replacement: always evicts way 0, regardless
    of recency - a genuinely different (and worse) eviction pattern than
    real LRU on a pattern designed to punish it."""
    ways = [{"valid": False, "tag": None} for _ in range(cfg["associativity"])]
    hits = 0
    log = []
    for b in blocks:
        addr = b * cfg["block_size_bytes"]
        d = decompose_address(addr, cfg)
        hit_way = next((i for i, w in enumerate(ways) if w["valid"] and w["tag"] == d["tag"]), None)
        if hit_way is not None:
            hits += 1
            log.append((b, True))
            continue
        victim = next((i for i, w in enumerate(ways) if not w["valid"]), 0)  # BUG: always way 0 once full, ignoring recency
        ways[victim] = {"valid": True, "tag": d["tag"]}
        log.append((b, False))
    return {"hits": hits, "misses": len(blocks) - hits, "log": log}


_FAULT_LABELS = {
    "valid_bit_ignored": "The valid bit is being ignored - an empty way's leftover tag is being treated as real cached data",
    "wrong_replacement_victim": "The replacement policy always evicts the same fixed way, ignoring real recency",
    "correct": "Nothing is wrong - this matches the correct cache exactly",
}


def _render_debug(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🩺 Diagnose a Broken Cache")
    key = f"cachecapstone_{instance_id}_debug"
    fault = config.get("fault", "valid_bit_ignored")
    if key not in st.session_state:
        guidance_panel.render_task_intro("A colleague's cache produced the evidence below. Compare it against the correct cache and diagnose the real fault.",
                                          why="Every mechanism this arc built (valid bit, replacement) can be implemented incorrectly - recognizing the SYMPTOM is the transferable skill.")
    st.session_state[key] = True

    cfg = _default_cfg(cache_capacity_bytes=16, block_size_bytes=4, associativity=1)
    if fault == "valid_bit_ignored":
        addr = 0
        correct_result = run_workload([addr], cfg)
        faulty_result = _faulty_valid_ignored(addr, cfg)
        st.markdown("**First-ever access to a completely fresh cache**")
        st.code(f"Address {addr}, real tag = {correct_result['records'][0]['trace']['decomposition']['tag']}", language=None)
        st.markdown("**Expected (correct cache)**")
        st.code(f"Result: {'HIT' if correct_result['hits'] else 'MISS'} (nothing has ever been loaded yet)", language=None)
        st.markdown("**Actual (colleague's cache)**")
        st.code(f"Result: {'HIT' if faulty_result['hit'] else 'MISS'}", language=None)
    else:
        blocks = [0, 4, 0, 8, 0, 12]
        cfg2 = _default_cfg(cache_capacity_bytes=8, block_size_bytes=4, associativity=2)
        correct_result = run_workload([b * 4 for b in blocks], cfg2)
        faulty_result = _faulty_wrong_victim(blocks, cfg2)
        st.markdown("**A real 2-way set, repeatedly reusing block 0 alongside new blocks**")
        st.code(f"Sequence (blocks): {blocks}", language=None)
        st.markdown("**Expected (correct LRU cache) hits**")
        st.code(f"{correct_result['hits']} hits out of {len(blocks)}", language=None)
        st.markdown("**Actual (colleague's cache) hits**")
        st.code(f"{faulty_result['hits']} hits out of {len(blocks)}", language=None)

    options = list(_FAULT_LABELS.keys())
    diagnosis = st.selectbox("What actually went wrong?", options, format_func=lambda k: _FAULT_LABELS[k], index=None, placeholder="Pick a diagnosis", key=f"{key}_pick")
    if diagnosis is not None:
        if diagnosis == fault:
            st.success(f"Correct: {_FAULT_LABELS[fault]}.")
            st.session_state[f"{key}_diagnosed"] = True
        else:
            st.error("Not quite - compare the expected vs. actual results field by field against each candidate explanation.")

    if st.session_state.get(f"{key}_diagnosed"):
        interaction_tracking.mark_interacted(instance_id, "cachecapstone")
        if fault == "valid_bit_ignored":
            st.caption("A fresh cache line's tag defaults to some value even before anything real is stored there. Without checking the valid bit, a lucky tag match on empty data is wrongly reported as a hit.")
            st.markdown("**Repair**: always require valid=1 AND tag match together - never tag match alone.")
        else:
            st.caption("Always evicting the same fixed way discards useful, recently-used data while a genuinely idle way sits untouched - a real, avoidable extra cost in misses.")
            st.markdown("**Repair**: track real recency (or insertion order, or a random choice) and evict based on the actual policy, not a fixed position.")
        st.success("✅ Diagnosis complete - the evidence, not a guess, identified the fault.")
