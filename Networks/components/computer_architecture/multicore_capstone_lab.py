"""Multicore Capstone: the Arc 12 engine for Experience 12.8.

Six independent injected faults (A-F), each walked through:

    Observe -> Predict -> Diagnose -> Trace -> Repair -> Verify

followed by a workload-based Measure & Optimize phase (three workloads,
six candidates, Arc 9's explore -> quantify -> choose -> verify
discipline reused) and a whole-course-capstone doorway.

NO FAKE DIAGNOSTICS: every fault's underlying state is built with real
multicore_model calls into a genuinely wrong configuration - never a
hardcoded label. Repair calls the SAME model mutators a correct learner
action would call; Verify re-derives its confirmation from that state.

Known-bug guards followed here (same as Arc 11's capstone):
  - st.rerun() only in the success branch of a repair check; a wrong
    attempt falls through to a st.warning() that is allowed to render.
  - Every trace preview reads the real mutable state directly (or a
    copy.deepcopy() snapshot for read-only display) - never a
    None/default bypass.

    Arc 12 experience 12.8 (capstone)
          v
    components.computer_architecture.multicore_model
          v
    Streamlit rendering
"""

from __future__ import annotations

import copy
from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.multicore_model import (
    create_increment_program, step_interleaving, run_interleaving,
    new_lock, acquire_lock, release_lock, read_lock_state, write_lock_state,
    new_cache, new_memory, cache_read, coherence_write,
    compute_coherence_traffic, compute_load_imbalance, compute_parallel_time,
    compute_amdahl_speedup, compute_speedup, compute_parallel_efficiency,
    compute_total_execution_time, compute_simd_operations, simulate_bus, analyze_bottleneck,
)

_NAMESPACE = "multicorecapstone"
_FAULT_IDS = ("A", "B", "C", "D", "E", "F")
_FAULT_TITLES = {
    "A": "Fault A - Race Condition",
    "B": "Fault B - Broken Lock Acquisition",
    "C": "Fault C - Stale Cache Copy",
    "D": "Fault D - Excessive Coherence Traffic",
    "E": "Fault E - Load Imbalance",
    "F": "Fault F - Parallel Speedup Ceiling",
}

_WORKLOADS = {
    "sync_heavy": {"label": "Workload A - Synchronization-Heavy", "cores": 8, "serial_fraction": 0.05,
                   "sync_overhead": 150.0, "demand_per_core": 100.0, "capacity": 1000.0,
                   "coherence_events": 2000.0, "messages_per_event": 2.0, "message_size": 16.0,
                   "work_per_core": [100, 60, 60, 60, 60, 60, 60, 60], "simd_elements": 0, "simd_width": 1},
    "data_parallel": {"label": "Workload B - Data-Parallel", "cores": 8, "serial_fraction": 0.02,
                       "sync_overhead": 10.0, "demand_per_core": 100.0, "capacity": 1000.0,
                       "coherence_events": 100.0, "messages_per_event": 1.0, "message_size": 16.0,
                       "work_per_core": [80] * 8, "simd_elements": 8000, "simd_width": 1},
    "memory_bound": {"label": "Workload C - Memory-Bound", "cores": 8, "serial_fraction": 0.05,
                      "sync_overhead": 10.0, "demand_per_core": 200.0, "capacity": 1000.0,
                      "coherence_events": 500.0, "messages_per_event": 1.0, "message_size": 16.0,
                      "work_per_core": [80] * 8, "simd_elements": 0, "simd_width": 1},
}

_CANDIDATES = {
    "A": "Add more cores (double)",
    "B": "Reduce synchronization overhead",
    "C": "Reduce shared writes (less coherence traffic)",
    "D": "Improve load balance",
    "E": "Increase interconnect bandwidth",
    "F": "Use SIMD",
}


def _apply_candidate(params: dict[str, Any], candidate: str) -> dict[str, Any]:
    p = dict(params)
    if candidate == "A":
        p["cores"] = p["cores"] * 2
    elif candidate == "B":
        p["sync_overhead"] = p["sync_overhead"] * 0.2
    elif candidate == "C":
        p["coherence_events"] = p["coherence_events"] * 0.3
    elif candidate == "D":
        total = sum(p["work_per_core"])
        p["work_per_core"] = [total / len(p["work_per_core"])] * len(p["work_per_core"])
    elif candidate == "E":
        p["capacity"] = p["capacity"] * 2
    elif candidate == "F":
        p["simd_width"] = max(p["simd_width"], 8)
    return p


def _evaluate(params: dict[str, Any]) -> dict[str, Any]:
    total_work = 1000.0
    amdahl = compute_amdahl_speedup(params["serial_fraction"], params["cores"])
    ideal_time = total_work / amdahl
    if params["simd_elements"] > 0 and params["simd_width"] > 1:
        ratio = compute_simd_operations(params["simd_elements"], params["simd_width"]) / params["simd_elements"]
        ideal_time = ideal_time * ratio
    demands = {f"core{i}": params["demand_per_core"] for i in range(params["cores"])}
    bus = simulate_bus(demands, params["capacity"])
    contention_overhead = max(0.0, bus["total_demand"] - params["capacity"])
    coherence_traffic = compute_coherence_traffic(params["coherence_events"], params["messages_per_event"], params["message_size"])
    communication_overhead = coherence_traffic / 1000.0
    imb = compute_load_imbalance(params["work_per_core"])
    imbalance_overhead = imb["actual_completion"] - imb["ideal_completion"]
    total_time = compute_total_execution_time(ideal_time, params["sync_overhead"], communication_overhead, contention_overhead + imbalance_overhead)
    speedup = compute_speedup(total_work, total_time)
    efficiency = compute_parallel_efficiency(speedup, params["cores"])
    bottleneck = analyze_bottleneck({
        "serial_work": total_work * params["serial_fraction"],
        "synchronization": params["sync_overhead"],
        "coherence_traffic": communication_overhead,
        "memory_contention": contention_overhead,
        "load_imbalance": imbalance_overhead,
    })
    return {"total_time": total_time, "speedup": speedup, "efficiency": efficiency, "bottleneck": bottleneck,
            "coherence_traffic_bytes": coherence_traffic, "bus": bus}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "capstone_intro")
    if mode == "capstone_intro":
        _render_intro(instance_id, config)
    elif mode == "capstone_fault":
        _render_fault(instance_id, config, config.get("fault_id", "A"))
    elif mode == "capstone_optimize":
        _render_optimize(instance_id, config)
    elif mode == "capstone_doorway":
        _render_doorway(instance_id, config)
    else:
        st.error(f"Unknown multicore_capstone_lab mode: '{mode}'")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_intro(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🛠️ Break the Multicore Machine")
    key = f"{_NAMESPACE}_{instance_id}_intro"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    guidance_panel.render_instruction("Six independent faults are hiding in the multicore machine you've built. Each is REAL, inconsistent state - never a scripted label. For each one you will Observe, Predict, Diagnose, Trace, Repair, and Verify.")
    for fid in _FAULT_IDS:
        st.markdown(f"- **{fid}**: {_FAULT_TITLES[fid].split(' - ', 1)[1]}")
    guidance_panel.render_explanation("After all six are repaired, you'll measure and optimize three different workloads - and discover the same fix does not help every workload equally.")


def _render_fault(instance_id: str, config: dict[str, Any], fault_id: str) -> None:
    st.markdown(f"### 🔧 {_FAULT_TITLES.get(fault_id, fault_id)}")
    handlers = {"A": _fault_a, "B": _fault_b, "C": _fault_c, "D": _fault_d, "E": _fault_e, "F": _fault_f}
    handler = handlers.get(fault_id)
    if handler is None:
        st.error(f"Unknown fault id: '{fault_id}'")
        return
    handler(instance_id, config)


def _phase(key: str) -> str:
    return st.session_state.get(f"{key}_phase", "observe")


def _advance(key: str, next_phase: str) -> None:
    st.session_state[f"{key}_phase"] = next_phase


# ------------------------------------------------------------- Fault A ---

def _fault_a(instance_id: str, config: dict[str, Any]) -> None:
    key = f"{_NAMESPACE}_{instance_id}_A"
    if f"{key}_prog" not in st.session_state:
        prog = create_increment_program(num_cores=2, initial_value=0)
        run_interleaving(prog, [0, 1, 0, 1, 0, 1])  # bad schedule -> 1
        st.session_state[f"{key}_prog"] = prog
    prog = st.session_state[f"{key}_prog"]
    phase = _phase(key)

    if phase == "observe":
        guidance_panel.render_observation(f"Two cores each incremented a shared counter once. Expected final value: 2. Actual: {prog['shared']['counter']}.")
        if st.button("Predict the cause", key=f"{key}_p1"):
            _advance(key, "predict"); st.rerun()
    elif phase == "predict":
        guess = st.radio("Best guess?", ["The hardware clock is broken", "Unsynchronized shared-state update let one increment get lost", "The counter variable has a type error"], index=None, key=f"{key}_g")
        if guess is not None and st.button("Diagnose from real state", key=f"{key}_p2"):
            st.session_state[f"{key}_predict"] = guess; _advance(key, "diagnose"); st.rerun()
    elif phase == "diagnose":
        st.code(f"history = {prog['history']}", language=None)
        diag = st.radio("Diagnose:", ["The hardware clock is broken", "Unsynchronized shared-state update let one increment get lost", "The counter variable has a type error"], index=None, key=f"{key}_d")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_p3"):
            if diag.startswith("Unsynchronized"):
                guidance_panel.render_success("Correct - both cores READ the counter before either WROTE it back, so one increment was overwritten.")
                _advance(key, "trace"); st.rerun()
            else:
                st.warning("Look at the READ/ADD/WRITE history above - both cores read the SAME initial value.")
    elif phase == "trace":
        st.code("\n".join(f"{h['core']}: {h['op']} -> counter={h['shared_after']['counter']}" for h in prog["history"]), language=None)
        guidance_panel.render_explanation("Core 1's READ happened before Core 0's WRITE - Core 1 never saw Core 0's update.")
        if st.button("Proceed to repair", key=f"{key}_p4"):
            _advance(key, "repair"); st.rerun()
    elif phase == "repair":
        st.markdown("Re-run the SAME workload, this time with synchronization applied (acquire -> increment -> release, per core).")
        if st.button("Apply synchronization and re-run", key=f"{key}_apply"):
            fixed = create_increment_program(num_cores=2, initial_value=0)
            lock = new_lock()
            for core_id in (0, 1):
                acquire_lock(lock, core_id)
                for _ in range(3):
                    step_interleaving(fixed, core_id)
                release_lock(lock, core_id)
            st.session_state[f"{key}_fixed"] = fixed
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            _advance(key, "verify"); st.rerun()
    elif phase == "verify":
        fixed = st.session_state[f"{key}_fixed"]
        st.markdown(f"**Post-repair final counter:** `{fixed['shared']['counter']}`")
        if fixed["shared"]["counter"] == 2:
            guidance_panel.render_success("✅ Verified - synchronization eliminated the lost update.")
        else:
            st.warning("Not yet correct - return to Repair.")


# ------------------------------------------------------------- Fault B ---

def _fault_b(instance_id: str, config: dict[str, Any]) -> None:
    key = f"{_NAMESPACE}_{instance_id}_B"
    if f"{key}_lock" not in st.session_state:
        lock = new_lock()
        r0 = read_lock_state(lock)
        r1 = read_lock_state(lock)
        write_lock_state(lock, "Core 0")
        write_lock_state(lock, "Core 1")
        st.session_state[f"{key}_lock"] = lock
        st.session_state[f"{key}_reads"] = (r0, r1)
    lock = st.session_state[f"{key}_lock"]
    phase = _phase(key)

    if phase == "observe":
        guidance_panel.render_observation(f"Both Core 0 and Core 1 report they successfully entered the critical section 'exclusively'. Lock reads before acquisition: {st.session_state[f'{key}_reads']}. Final owner: {lock['owner']}.")
        if st.button("Predict the cause", key=f"{key}_p1"):
            _advance(key, "predict"); st.rerun()
    elif phase == "predict":
        guess = st.radio("Best guess?", ["The lock variable itself is corrupted", "The acquisition sequence is not atomic - both cores read 'free' before either wrote 'held'", "There is no lock at all in this code"], index=None, key=f"{key}_g")
        if guess is not None and st.button("Diagnose from real state", key=f"{key}_p2"):
            st.session_state[f"{key}_predict"] = guess; _advance(key, "diagnose"); st.rerun()
    elif phase == "diagnose":
        st.code(f"lock = {lock}\nreads before either write = {st.session_state[f'{key}_reads']}", language=None)
        diag = st.radio("Diagnose:", ["The lock variable itself is corrupted", "The acquisition sequence is not atomic - both cores read 'free' before either wrote 'held'", "There is no lock at all in this code"], index=None, key=f"{key}_d")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_p3"):
            if diag.startswith("The acquisition sequence is not atomic"):
                guidance_panel.render_success("Correct - both reads returned False before any write occurred.")
                _advance(key, "trace"); st.rerun()
            else:
                st.warning("The lock exists and its final state is well-formed - look at WHEN each read happened relative to the writes.")
    elif phase == "trace":
        st.code(f"Core 0 reads lock -> {st.session_state[f'{key}_reads'][0]}\nCore 1 reads lock -> {st.session_state[f'{key}_reads'][1]}   (before EITHER write)\nCore 0 writes owner\nCore 1 writes owner -> final owner = {lock['owner']}", language=None)
        guidance_panel.render_explanation("This is the exact atomicity gap from 12.4 - two separate calls (read, then write) leave a window where both cores can proceed.")
        if st.button("Proceed to repair", key=f"{key}_p4"):
            _advance(key, "repair"); st.rerun()
    elif phase == "repair":
        st.markdown("Replace the broken two-step acquisition with the atomic, single-call version.")
        if st.button("Apply atomic_test_and_set for both cores", key=f"{key}_apply"):
            fixed_lock = new_lock()
            got0 = acquire_lock(fixed_lock, "Core 0")
            got1 = acquire_lock(fixed_lock, "Core 1")
            st.session_state[f"{key}_fixed"] = (fixed_lock, got0, got1)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            _advance(key, "verify"); st.rerun()
    elif phase == "verify":
        fixed_lock, got0, got1 = st.session_state[f"{key}_fixed"]
        st.code(f"Core 0 atomic acquire -> {got0}\nCore 1 atomic acquire -> {got1}\nlock = {fixed_lock}", language=None)
        if got0 != got1 and fixed_lock["owner"] in ("Core 0", "Core 1"):
            guidance_panel.render_success("✅ Verified - exactly one core acquired the lock; the other was correctly blocked.")
        else:
            st.warning("Not yet correct - return to Repair.")


# ------------------------------------------------------------- Fault C ---

def _fault_c(instance_id: str, config: dict[str, Any]) -> None:
    key = f"{_NAMESPACE}_{instance_id}_C"
    if f"{key}_state" not in st.session_state:
        mem = new_memory(2)
        c0 = new_cache(); c0["value"] = 2; c0["state"] = "SHARED"
        c1 = new_cache(); c1["value"] = 1; c1["state"] = "SHARED"  # genuinely stale
        st.session_state[f"{key}_state"] = {"mem": mem, "c0": c0, "c1": c1}
    st_ = st.session_state[f"{key}_state"]
    phase = _phase(key)

    if phase == "observe":
        guidance_panel.render_observation(f"Memory X={st_['mem']['value']}. Cache 0 X={st_['c0']['value']}. Cache 1 X={st_['c1']['value']}. Core 1 keeps computing with the wrong value.")
        if st.button("Predict the cause", key=f"{key}_p1"):
            _advance(key, "predict"); st.rerun()
    elif phase == "predict":
        guess = st.radio("Best guess?", ["Core 1's cache hardware is broken", "Core 1 is holding a stale cached copy that was never invalidated/refilled", "Memory itself has the wrong value"], index=None, key=f"{key}_g")
        if guess is not None and st.button("Diagnose from real state", key=f"{key}_p2"):
            st.session_state[f"{key}_predict"] = guess; _advance(key, "diagnose"); st.rerun()
    elif phase == "diagnose":
        st.code(f"memory = {st_['mem']}\ncache0 = {st_['c0']}\ncache1 = {st_['c1']}", language=None)
        diag = st.radio("Diagnose:", ["Core 1's cache hardware is broken", "Core 1 is holding a stale cached copy that was never invalidated/refilled", "Memory itself has the wrong value"], index=None, key=f"{key}_d")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_p3"):
            if diag.startswith("Core 1 is holding a stale"):
                guidance_panel.render_success("Correct - memory and Cache 0 agree; only Cache 1 disagrees.")
                _advance(key, "trace"); st.rerun()
            else:
                st.warning("Compare memory's value against each cache - which one disagrees with BOTH memory and the other cache?")
    elif phase == "trace":
        snap = copy.deepcopy(st_)
        st.code(f"memory (real) = {snap['mem']}\ncache1 (real, unmodified) = {snap['c1']}", language=None)
        guidance_panel.render_explanation("Cache 1's state is still SHARED, not INVALID - nothing ever told it the value changed. This is a coherence problem.")
        if st.button("Proceed to repair", key=f"{key}_p4"):
            _advance(key, "repair"); st.rerun()
    elif phase == "repair":
        st.markdown("Apply the real coherence mechanism: the current owner (Cache 0) performs a coherent write, which invalidates Cache 1; Cache 1 then refills.")
        if st.button("Apply invalidation + refill", key=f"{key}_apply"):
            coherence_write(st_["c0"], st_["mem"], [st_["c1"]], st_["mem"]["value"], mode="invalidate")
            cache_read(st_["c1"], st_["mem"])
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            _advance(key, "verify"); st.rerun()
    elif phase == "verify":
        st.code(f"memory = {st_['mem']}\ncache0 = {st_['c0']}\ncache1 = {st_['c1']}", language=None)
        if st_["c1"]["value"] == st_["mem"]["value"] == st_["c0"]["value"]:
            guidance_panel.render_success("✅ Verified - all three now agree on the current value.")
        else:
            st.warning("Not yet correct - return to Repair.")


# ------------------------------------------------------------- Fault D ---

def _fault_d(instance_id: str, config: dict[str, Any]) -> None:
    key = f"{_NAMESPACE}_{instance_id}_D"
    if f"{key}_events" not in st.session_state:
        st.session_state[f"{key}_events"] = 20000.0
        st.session_state[f"{key}_msgs"] = 2.0
    events, msgs = st.session_state[f"{key}_events"], st.session_state[f"{key}_msgs"]
    capacity = 2_000_000.0
    phase = _phase(key)
    traffic = compute_coherence_traffic(events, msgs, 32)
    utilization = min(1.0, traffic / capacity)

    if phase == "observe":
        guidance_panel.render_observation(f"4 cores, heavy shared writes. Coherence traffic = {traffic:,.0f} bytes against an interconnect capacity of {capacity:,.0f} bytes -> utilization = {utilization*100:.0f}%. The machine is functionally correct, but slow.")
        if st.button("Predict the cause", key=f"{key}_p1"):
            _advance(key, "predict"); st.rerun()
    elif phase == "predict":
        guess = st.radio("Best guess?", ["A race condition is still present", "The sharing pattern is generating excessive coherence traffic", "The cores are simply too slow"], index=None, key=f"{key}_g")
        if guess is not None and st.button("Diagnose from real state", key=f"{key}_p2"):
            st.session_state[f"{key}_predict"] = guess; _advance(key, "diagnose"); st.rerun()
    elif phase == "diagnose":
        st.code(f"events={events:,.0f}, messages_per_event={msgs}, traffic={traffic:,.0f} bytes, utilization={utilization*100:.0f}%", language=None)
        diag = st.radio("Diagnose:", ["A race condition is still present", "The sharing pattern is generating excessive coherence traffic", "The cores are simply too slow"], index=None, key=f"{key}_d")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_p3"):
            if diag.startswith("The sharing pattern"):
                guidance_panel.render_success("Correct - correctness is fine here; the bottleneck is sharing/coherence bandwidth.")
                _advance(key, "trace"); st.rerun()
            else:
                st.warning("Correctness is not in question here - the evidence is entirely about traffic and utilization.")
    elif phase == "trace":
        st.code(f"coherence_traffic = {events:,.0f} events x {msgs} messages x 32 bytes = {traffic:,.0f} bytes\nutilization = {traffic:,.0f} / {capacity:,.0f} = {utilization*100:.0f}%", language=None)
        guidance_panel.render_explanation("This isn't a hardware failure - it's a workload sharing pattern producing more coherence messages than the interconnect can comfortably carry.")
        if st.button("Proceed to repair", key=f"{key}_p4"):
            _advance(key, "repair"); st.rerun()
    elif phase == "repair":
        st.markdown("Repair options: partition the shared data, reduce unnecessary sharing, or batch updates. Choose the workload change to apply.")
        choice = st.radio("Repair action:", ["Add a faster CPU clock", "Reduce shared writes by partitioning the data (fewer coherence events)"], index=None, key=f"{key}_choice")
        if choice is not None and st.button("Apply repair", key=f"{key}_apply"):
            if choice.startswith("Reduce shared writes"):
                st.session_state[f"{key}_events"] = events * 0.2
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                _advance(key, "verify"); st.rerun()
            else:
                st.warning("A faster clock doesn't reduce how many coherence messages a sharing pattern generates - this is a software/hardware co-design problem, not a raw-speed problem.")
    elif phase == "verify":
        new_events = st.session_state[f"{key}_events"]
        new_traffic = compute_coherence_traffic(new_events, msgs, 32)
        new_util = min(1.0, new_traffic / capacity)
        st.code(f"new traffic = {new_traffic:,.0f} bytes -> utilization = {new_util*100:.0f}% (was {utilization*100:.0f}%)", language=None)
        if new_util < 0.5:
            guidance_panel.render_success(f"✅ Verified - utilization dropped from {utilization*100:.0f}% to {new_util*100:.0f}% by reducing the sharing pattern itself, not by adding hardware.")
        else:
            st.warning("Still too high - return to Repair.")


# ------------------------------------------------------------- Fault E ---

def _fault_e(instance_id: str, config: dict[str, Any]) -> None:
    key = f"{_NAMESPACE}_{instance_id}_E"
    if f"{key}_work" not in st.session_state:
        st.session_state[f"{key}_work"] = [100, 20, 20, 20]
        st.session_state[f"{key}_original_completion"] = compute_parallel_time([100, 20, 20, 20])
    work = st.session_state[f"{key}_work"]
    phase = _phase(key)
    completion = st.session_state[f"{key}_original_completion"]

    if phase == "observe":
        guidance_panel.render_observation(f"Work assigned: {work}. All cores must finish before the workload completes. Completion time = {completion} units, even though total work is only {sum(work)} units across 4 cores.")
        if st.button("Predict the cause", key=f"{key}_p1"):
            _advance(key, "predict"); st.rerun()
    elif phase == "predict":
        guess = st.radio("Best guess?", ["A race condition", "Load imbalance - one core has far more work than the others", "A coherence problem"], index=None, key=f"{key}_g")
        if guess is not None and st.button("Diagnose from real state", key=f"{key}_p2"):
            st.session_state[f"{key}_predict"] = guess; _advance(key, "diagnose"); st.rerun()
    elif phase == "diagnose":
        imb = compute_load_imbalance(work)
        st.code(f"work per core = {work}\nideal balanced completion = {imb['ideal_completion']:.1f}\nactual completion (max) = {imb['actual_completion']}", language=None)
        diag = st.radio("Diagnose:", ["A race condition", "Load imbalance - one core has far more work than the others", "A coherence problem"], index=None, key=f"{key}_d")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_p3"):
            if diag.startswith("Load imbalance"):
                guidance_panel.render_success("Correct - Core 0 alone determines the completion time.")
                _advance(key, "trace"); st.rerun()
            else:
                st.warning("There is no shared-state or cache evidence here at all - only work assignments and completion time.")
    elif phase == "trace":
        st.code(f"Core 0: {work[0]} units (busy the whole time)\nCore 1: {work[1]} units (idle for {work[0]-work[1]} units)\nCore 2: {work[2]} units (idle for {work[0]-work[2]} units)\nCore 3: {work[3]} units (idle for {work[0]-work[3]} units)", language=None)
        guidance_panel.render_explanation("Three cores sit idle while Core 0 keeps working - the total work didn't change, only how it was distributed.")
        if st.button("Proceed to repair", key=f"{key}_p4"):
            _advance(key, "repair"); st.rerun()
    elif phase == "repair":
        st.markdown("Redistribute the SAME total work evenly across the 4 cores.")
        if st.button("Redistribute work evenly", key=f"{key}_apply"):
            total = sum(work)
            st.session_state[f"{key}_work"] = [total / 4] * 4
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            _advance(key, "verify"); st.rerun()
    elif phase == "verify":
        new_work = st.session_state[f"{key}_work"]
        new_completion = compute_parallel_time(new_work)
        st.code(f"new work per core = {[round(w,1) for w in new_work]}\nnew completion time = {new_completion:.1f} (was {completion})", language=None)
        if new_completion < completion:
            guidance_panel.render_success(f"✅ Verified - completion time dropped from {completion} to {new_completion:.1f} units with the SAME total work, just redistributed.")
        else:
            st.warning("Not yet improved - return to Repair.")


# ------------------------------------------------------------- Fault F ---

def _fault_f(instance_id: str, config: dict[str, Any]) -> None:
    key = f"{_NAMESPACE}_{instance_id}_F"
    serial_fraction = 0.25
    cores = 16
    phase = _phase(key)
    speedup = compute_amdahl_speedup(serial_fraction, cores)

    if phase == "observe":
        guidance_panel.render_observation(f"Serial fraction = {serial_fraction*100:.0f}%. Cores = {cores}. Measured speedup = {speedup:.2f}x. The system is technically functioning correctly.")
        if st.button("Predict the cause", key=f"{key}_p1"):
            _advance(key, "predict"); st.rerun()
    elif phase == "predict":
        guess = st.radio("Best guess for why speedup is so far below 16x?", ["A bug in the interconnect", "The serial fraction fundamentally caps achievable speedup, regardless of core count", "Not enough cores were used"], index=None, key=f"{key}_g")
        if guess is not None and st.button("Diagnose from real state", key=f"{key}_p2"):
            st.session_state[f"{key}_predict"] = guess; _advance(key, "diagnose"); st.rerun()
    elif phase == "diagnose":
        st.code(f"amdahl_speedup(serial_fraction={serial_fraction}, cores={cores}) = {speedup:.2f}x", language=None)
        diag = st.radio("Diagnose:", ["A bug in the interconnect", "The serial fraction fundamentally caps achievable speedup, regardless of core count", "Not enough cores were used"], index=None, key=f"{key}_d")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_p3"):
            if diag.startswith("The serial fraction"):
                guidance_panel.render_success("Correct - this is a scalability limit, not a hardware defect.")
                _advance(key, "trace"); st.rerun()
            else:
                st.warning("There is no interconnect evidence here - the entire bottleneck is captured by the Amdahl calculation itself.")
    elif phase == "trace":
        more_cores_speedup = compute_amdahl_speedup(serial_fraction, cores * 2)
        st.code(f"At {cores} cores: {speedup:.2f}x\nAt {cores*2} cores (double): {more_cores_speedup:.2f}x  (barely more)", language=None)
        guidance_panel.render_explanation("Doubling the cores barely moves the needle - the serial 25% dominates regardless of how many cores attack the parallel 75%.")
        if st.button("Proceed to repair", key=f"{key}_p4"):
            _advance(key, "repair"); st.rerun()
    elif phase == "repair":
        st.markdown("Choose the repair that actually addresses the bottleneck.")
        choice = st.radio("Repair action:", ["Add more cores (32 total)", "Reduce the serial fraction (optimize the serial section itself, down to 10%)"], index=None, key=f"{key}_choice")
        if choice is not None and st.button("Apply repair", key=f"{key}_apply"):
            if choice.startswith("Reduce the serial fraction"):
                st.session_state[f"{key}_new_speedup"] = compute_amdahl_speedup(0.10, cores)
                st.session_state[f"{key}_repair"] = "reduce_serial"
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                _advance(key, "verify"); st.rerun()
            else:
                doubled = compute_amdahl_speedup(serial_fraction, cores * 2)
                st.warning(f"Adding cores only reaches {doubled:.2f}x (from {speedup:.2f}x) - the serial fraction is still the real limiter. Try the other option.")
    elif phase == "verify":
        new_speedup = st.session_state[f"{key}_new_speedup"]
        st.code(f"Original (25% serial, {cores} cores): {speedup:.2f}x\nRepaired (10% serial, {cores} cores): {new_speedup:.2f}x", language=None)
        if new_speedup > speedup * 1.3:
            guidance_panel.render_success(f"✅ Verified - reducing the serial fraction improved speedup from {speedup:.2f}x to {new_speedup:.2f}x, far more than adding cores could.")
            st.markdown("**Lesson:** not every apparent hardware problem is solved by adding hardware.")
        else:
            st.warning("Not yet improved - return to Repair.")


# --------------------------------------------------------- optimize ---

def _render_optimize(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 📊 Measure & Optimize")
    key = f"{_NAMESPACE}_{instance_id}_opt"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.session_state[f"{key}_explored"] = {}
    st.session_state[key] = True

    workload_id = st.selectbox("Choose a workload:", list(_WORKLOADS.keys()), format_func=lambda k: _WORKLOADS[k]["label"], key=f"{key}_workload")
    params = _WORKLOADS[workload_id]
    baseline = _evaluate(params)
    st.code(f"BASELINE - {params['label']}\ntime={baseline['total_time']:.1f}, speedup={baseline['speedup']:.2f}x, efficiency={baseline['efficiency']*100:.1f}%\nbottleneck = {baseline['bottleneck']['bottleneck']}", language=None)

    explored = st.session_state[f"{key}_explored"].setdefault(workload_id, {})
    st.markdown("**Explore candidates (quantify before choosing):**")
    candidate = st.selectbox("Candidate to explore:", list(_CANDIDATES.keys()), format_func=lambda c: f"{c} - {_CANDIDATES[c]}", key=f"{key}_candidate")
    if st.button("Quantify this candidate", key=f"{key}_explore"):
        new_params = _apply_candidate(params, candidate)
        result = _evaluate(new_params)
        explored[candidate] = result
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if explored:
        st.markdown("**Explored so far:**")
        for cid, r in explored.items():
            st.code(f"{cid} ({_CANDIDATES[cid]}): time={r['total_time']:.1f} (baseline {baseline['total_time']:.1f}), speedup={r['speedup']:.2f}x, efficiency={r['efficiency']*100:.1f}%", language=None)

    st.markdown("**Choose your final optimization (must already be explored above):**")
    final_choice = st.selectbox("Final candidate:", ["(none)"] + list(_CANDIDATES.keys()), format_func=lambda c: c if c == "(none)" else f"{c} - {_CANDIDATES[c]}", key=f"{key}_final")
    if final_choice != "(none)":
        if final_choice not in explored:
            st.warning(f"You must quantify candidate '{final_choice}' above before submitting it.")
        else:
            if st.button("Submit and verify", key=f"{key}_submit"):
                st.session_state[f"{key}_submitted"] = (workload_id, final_choice)
                st.rerun()

    if st.session_state.get(f"{key}_submitted"):
        wl, chosen = st.session_state[f"{key}_submitted"]
        if wl == workload_id:
            r = explored[chosen]
            st.success(f"✅ For {_WORKLOADS[wl]['label']}, candidate '{chosen}' ({_CANDIDATES[chosen]}) gives speedup {r['speedup']:.2f}x vs. baseline {baseline['speedup']:.2f}x.")
            guidance_panel.render_explanation("Try a different workload now - the same candidate rarely helps every workload equally. A sync-heavy workload benefits most from reducing synchronization; a memory-bound workload benefits most from more bandwidth; a data-parallel workload benefits most from SIMD.")


def _render_doorway(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🚪 The Complete Machine")
    key = f"{_NAMESPACE}_{instance_id}_doorway"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    st.markdown(
        "representation → logic → state → datapath → ISA → control → registers → ALU → stack/control flow → "
        "pipeline → hazards → arithmetic → cache → memory hierarchy → performance → virtual memory → TLB → "
        "page faults → I/O → interrupts → DMA → interconnect → multiple cores → synchronization → coherence → SIMD"
    )
    guidance_panel.render_explanation(
        "You've built every major subsystem of this machine separately, one arc at a time. Adding hardware is easy "
        "to describe but difficult to use efficiently - good computer architecture is not merely about adding more "
        "hardware, it's about coordinating that hardware without letting the coordination cost consume the "
        "performance gained."
    )
    st.markdown("**You've built every major subsystem separately. Can you now diagnose and optimize the entire computer?**")
    st.caption("That question belongs to the separate, whole-course capstone - not part of this arc.")
