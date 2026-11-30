"""The authoritative Arc 12 multicore model.

TEACHING-MODEL CONVENTIONS (read before modifying):

CORES / WORKLOAD
    A "core" here is a minimal dict {id, waiting}. There is no ISA
    simulation - Arc 12 reuses Arc 3/4's READ/ADD/WRITE vocabulary only
    at the granularity needed to demonstrate interleaving, never a full
    instruction pipeline.

INTERCONNECT
    Three topologies are modeled at the level of "how much of each
    requester's demand is actually achievable against a capacity",
    not physical routing. `simulate_bus` shares one capacity
    proportionally when oversubscribed (same pattern as Arc 11's bus
    arbitration bandwidth). `simulate_crossbar` gives each requester an
    independent path (no cross-requester contention) - this IS the
    teaching point about crossbars. `simulate_multistage_network` sits
    between the two: aggregate capacity scales with `stages`, but is
    still finite and shareable.

INTERLEAVING ENGINE
    A "program" is a flat list of ops per core (READ/ADD/WRITE against
    one shared variable). `run_interleaving` takes an explicit SCHEDULE
    (a list of core ids saying whose next op executes at each step) and
    genuinely executes it op by op - the final shared value is a real
    consequence of the schedule, never precomputed or hardcoded.
    `enumerate_interleavings` generates every order-preserving merge of
    the per-core op sequences (a multiset-permutation count - two
    3-op cores give C(6,3) = 20, matching the required numerical).

SYNCHRONIZATION
    Atomicity is modeled as "one function call vs. two separate calls
    that a scheduler can interleave" - not a boolean flag. `acquire_lock`
    (built on `atomic_test_and_set`) combines read+write in one
    indivisible call. The BROKEN, non-atomic path is modeled with two
    separate primitives, `read_lock_state` (pure read) and
    `write_lock_state` (pure write) - calling both across two cores
    with the reads interleaved before either write is what actually
    reproduces a double-acquisition, from real state, not a fake label.

CACHE / COHERENCE
    Each core's cache line is {value, state} with state in
    (INVALID, SHARED, OWNED). `cache_write(..., coherent=False)` models
    the Arc 12.5 problem (a write updates only the writer's own cache +
    memory, leaving other cached copies silently stale - genuinely
    stale data sitting in the dict, not a description of staleness).
    `cache_write(..., coherent=True)` (used from 12.6 onward) is the
    same write with the coherence mechanism turned on: other caches are
    invalidated (write-invalidate) as a real state transition.
    `simulate_coherence_trace` runs a sequence of read/write events and
    returns a genuine step-by-step snapshot list - this is what must
    drive the required timeline visual, never a hand-authored table.

PERFORMANCE
    Amdahl, efficiency, load imbalance, coherence traffic, interconnect
    utilization, and SIMD operation count are each a single small pure
    function - the same shape Arc 9 established (rate/fraction x cost),
    now applied to hardware parallelism. `analyze_bottleneck` picks the
    largest of several named contributions - it is what "diagnose the
    bottleneck" genuinely computes, never a hardcoded verdict.
"""

from __future__ import annotations

import itertools
import math
from typing import Any

_CACHE_STATES = ("INVALID", "SHARED", "OWNED")
_INTERCONNECT_TOPOLOGIES = ("shared_bus", "crossbar", "multistage")
_OPS = ("READ", "ADD", "WRITE")


def _require_positive(name: str, value: float) -> None:
    if value <= 0:
        raise ValueError(f"{name} must be > 0, got {value}")


def _require_nonnegative(name: str, value: float) -> None:
    if value < 0:
        raise ValueError(f"{name} must be >= 0, got {value}")


def _require_fraction(name: str, value: float) -> None:
    if not (0 <= value <= 1):
        raise ValueError(f"{name} must be in [0, 1], got {value}")


# ------------------------------------------------------------- core/work ---

def create_core(core_id: Any) -> dict[str, Any]:
    return {"id": core_id, "waiting": False}


def create_workload(name: str, total_units: float) -> dict[str, Any]:
    _require_positive("total_units", total_units)
    return {"name": name, "total_units": total_units}


def split_work(total_units: float, num_cores: int, distribution: list[float] | None = None) -> list[float]:
    _require_positive("total_units", total_units)
    if num_cores <= 0:
        raise ValueError(f"num_cores must be > 0, got {num_cores}")
    if distribution is not None:
        if len(distribution) != num_cores:
            raise ValueError("distribution length must equal num_cores")
        if any(w < 0 for w in distribution):
            raise ValueError("distribution weights cannot be negative")
        total_weight = sum(distribution)
        if total_weight <= 0:
            raise ValueError("distribution weights must sum to > 0")
        return [total_units * w / total_weight for w in distribution]
    return [total_units / num_cores] * num_cores


def compute_parallel_time(work_per_core: list[float]) -> float:
    if not work_per_core:
        raise ValueError("work_per_core cannot be empty")
    if any(w < 0 for w in work_per_core):
        raise ValueError("work assignments cannot be negative")
    return max(work_per_core)


def compute_total_execution_time(
    ideal_parallel_time: float,
    synchronization_overhead: float = 0.0,
    communication_overhead: float = 0.0,
    contention_overhead: float = 0.0,
) -> float:
    for name, v in (
        ("ideal_parallel_time", ideal_parallel_time),
        ("synchronization_overhead", synchronization_overhead),
        ("communication_overhead", communication_overhead),
        ("contention_overhead", contention_overhead),
    ):
        _require_nonnegative(name, v)
    return ideal_parallel_time + synchronization_overhead + communication_overhead + contention_overhead


# ------------------------------------------------------------ interconnect ---

def simulate_bus(demands: dict[str, float], capacity: float) -> dict[str, Any]:
    _require_positive("capacity", capacity)
    if any(d < 0 for d in demands.values()):
        raise ValueError("demand cannot be negative")
    total_demand = sum(demands.values())
    oversubscribed = total_demand > capacity
    if not oversubscribed:
        achieved = dict(demands)
    else:
        achieved = {k: (v / total_demand) * capacity for k, v in demands.items()}
    return {"total_demand": total_demand, "capacity": capacity, "oversubscribed": oversubscribed, "achieved": achieved}


def simulate_crossbar(demands: dict[str, float], capacity_per_path: float) -> dict[str, Any]:
    _require_positive("capacity_per_path", capacity_per_path)
    if any(d < 0 for d in demands.values()):
        raise ValueError("demand cannot be negative")
    achieved = {k: min(v, capacity_per_path) for k, v in demands.items()}
    oversubscribed = any(demands[k] > capacity_per_path for k in demands)
    return {"total_demand": sum(demands.values()), "capacity_per_path": capacity_per_path,
            "oversubscribed": oversubscribed, "achieved": achieved}


def simulate_multistage_network(demands: dict[str, float], capacity: float, stages: int = 2) -> dict[str, Any]:
    _require_positive("capacity", capacity)
    if stages <= 0:
        raise ValueError(f"stages must be > 0, got {stages}")
    if any(d < 0 for d in demands.values()):
        raise ValueError("demand cannot be negative")
    effective_capacity = capacity * stages
    total_demand = sum(demands.values())
    oversubscribed = total_demand > effective_capacity
    if not oversubscribed:
        achieved = dict(demands)
    else:
        achieved = {k: (v / total_demand) * effective_capacity for k, v in demands.items()}
    return {"total_demand": total_demand, "effective_capacity": effective_capacity, "stages": stages,
            "oversubscribed": oversubscribed, "achieved": achieved}


def simulate_interconnect(topology: str, demands: dict[str, float], capacity: float, **kwargs) -> dict[str, Any]:
    if topology not in _INTERCONNECT_TOPOLOGIES:
        raise ValueError(f"Unknown topology '{topology}', expected one of {_INTERCONNECT_TOPOLOGIES}")
    if topology == "shared_bus":
        return simulate_bus(demands, capacity)
    if topology == "crossbar":
        return simulate_crossbar(demands, capacity)
    return simulate_multistage_network(demands, capacity, stages=kwargs.get("stages", 2))


def compute_interconnect_utilization(demand_total: float, capacity: float) -> dict[str, Any]:
    _require_positive("capacity", capacity)
    _require_nonnegative("demand_total", demand_total)
    achieved = min(demand_total, capacity)
    return {"achieved": achieved, "capacity": capacity, "utilization": achieved / capacity,
            "oversubscribed": demand_total > capacity}


# -------------------------------------------------------------- interleaving ---

def create_increment_program(num_cores: int = 2, initial_value: float = 0, delta: float = 1, variable: str = "counter") -> dict[str, Any]:
    if num_cores <= 0:
        raise ValueError(f"num_cores must be > 0, got {num_cores}")
    return {
        "shared": {variable: initial_value},
        "variable": variable,
        "cores": {i: {"ops": [("READ", variable), ("ADD", delta), ("WRITE", variable)], "pc": 0, "reg": None} for i in range(num_cores)},
        "history": [],
    }


def create_program(core_ops: dict[Any, list[tuple[str, Any]]], initial_shared: dict[str, float]) -> dict[str, Any]:
    for ops in core_ops.values():
        for op, _ in ops:
            if op not in _OPS:
                raise ValueError(f"Unknown op '{op}', expected one of {_OPS}")
    return {
        "shared": dict(initial_shared),
        "variable": None,
        "cores": {cid: {"ops": list(ops), "pc": 0, "reg": None} for cid, ops in core_ops.items()},
        "history": [],
    }


def step_interleaving(state: dict[str, Any], core_id: Any) -> dict[str, Any]:
    core = state["cores"].get(core_id)
    if core is None:
        raise ValueError(f"Unknown core_id '{core_id}'")
    if core["pc"] >= len(core["ops"]):
        raise ValueError(f"Core {core_id} has no more operations to execute")
    op, arg = core["ops"][core["pc"]]
    if op == "READ":
        core["reg"] = state["shared"][arg]
    elif op == "ADD":
        core["reg"] = core["reg"] + arg
    elif op == "WRITE":
        state["shared"][arg] = core["reg"]
    core["pc"] += 1
    event = {"core": core_id, "op": op, "arg": arg, "reg_after": core["reg"], "shared_after": dict(state["shared"])}
    state["history"].append(event)
    return event


def run_interleaving(state: dict[str, Any], schedule: list[Any]) -> dict[str, Any]:
    total_ops = sum(len(c["ops"]) for c in state["cores"].values())
    if len(schedule) != total_ops:
        raise ValueError(f"Schedule length {len(schedule)} does not match total op count {total_ops}")
    for core_id in schedule:
        step_interleaving(state, core_id)
    remaining = sum(len(c["ops"]) - c["pc"] for c in state["cores"].values())
    if remaining != 0:
        raise ValueError("Schedule did not exhaust every core's program - invalid interleaving")
    return {"final_shared": dict(state["shared"]), "history": list(state["history"])}


def enumerate_interleavings(op_counts: list[int], max_results: int = 5000) -> list[list[int]]:
    if any(c < 0 for c in op_counts):
        raise ValueError("op_counts cannot contain negative values")
    core_ids = list(range(len(op_counts)))
    total = sum(op_counts)
    results: list[list[int]] = []

    def recurse(remaining: list[int], schedule: list[int]) -> None:
        if len(results) >= max_results:
            return
        if len(schedule) == total:
            results.append(list(schedule))
            return
        for idx, core_id in enumerate(core_ids):
            if remaining[idx] > 0:
                remaining[idx] -= 1
                schedule.append(core_id)
                recurse(remaining, schedule)
                schedule.pop()
                remaining[idx] += 1
                if len(results) >= max_results:
                    return

    recurse(list(op_counts), [])
    return results


def count_interleavings(op_counts: list[int]) -> int:
    total = sum(op_counts)
    result = math.factorial(total)
    for c in op_counts:
        result //= math.factorial(c)
    return result


# ------------------------------------------------------------ synchronization ---

def new_lock() -> dict[str, Any]:
    return {"held": False, "owner": None}


def atomic_test_and_set(lock: dict[str, Any], core_id: Any) -> bool:
    """Atomic read-modify-write in ONE call: returns True iff this call acquired the lock."""
    old = lock["held"]
    lock["held"] = True
    if not old:
        lock["owner"] = core_id
    return not old


def acquire_lock(lock: dict[str, Any], core_id: Any) -> bool:
    return atomic_test_and_set(lock, core_id)


def release_lock(lock: dict[str, Any], core_id: Any) -> None:
    if lock["owner"] != core_id:
        raise ValueError(f"Core {core_id} cannot release a lock it does not own (owner={lock['owner']})")
    lock["held"] = False
    lock["owner"] = None


def compare_and_swap(cell: dict[str, Any], key: str, expected: Any, new_value: Any) -> bool:
    if cell.get(key) == expected:
        cell[key] = new_value
        return True
    return False


def read_lock_state(lock: dict[str, Any]) -> bool:
    """Non-atomic READ half of a broken acquire sequence - does not mutate."""
    return lock["held"]


def write_lock_state(lock: dict[str, Any], core_id: Any) -> None:
    """Non-atomic WRITE half of a broken acquire sequence - mutates unconditionally."""
    lock["held"] = True
    lock["owner"] = core_id


def simulate_synchronized_update(program_state: dict[str, Any], lock: dict[str, Any], schedule: list[tuple[Any, str]]) -> dict[str, Any]:
    """Runs a schedule of (core_id, phase) events where phase in
    ('acquire','step','release'). 'step' executes ONE interleaving op for
    that core. Returns final shared state, history, and any detected
    mutual-exclusion violation (two owners active without a release between)."""
    active_owner: Any = None
    violations: list[str] = []
    for core_id, phase in schedule:
        if phase == "acquire":
            got = acquire_lock(lock, core_id)
            if got:
                if active_owner is not None:
                    violations.append(f"core {core_id} acquired while core {active_owner} still active")
                active_owner = core_id
        elif phase == "step":
            step_interleaving(program_state, core_id)
        elif phase == "release":
            release_lock(lock, core_id)
            if active_owner == core_id:
                active_owner = None
        else:
            raise ValueError(f"Unknown phase '{phase}'")
    return {"final_shared": dict(program_state["shared"]), "history": list(program_state["history"]), "violations": violations}


# ------------------------------------------------------------ cache/coherence ---

def new_cache() -> dict[str, Any]:
    return {"value": None, "state": "INVALID"}


def new_memory(value: float) -> dict[str, Any]:
    return {"value": value}


def cache_read(cache: dict[str, Any], memory: dict[str, Any]) -> float:
    if cache["state"] == "INVALID":
        cache["value"] = memory["value"]
        cache["state"] = "SHARED"
    return cache["value"]


def cache_write(cache: dict[str, Any], memory: dict[str, Any], value: float, *, coherent: bool = False, other_caches: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    invalidated = 0
    if coherent and other_caches:
        for oc in other_caches:
            if oc["state"] != "INVALID":
                oc["state"] = "INVALID"
                invalidated += 1
    cache["value"] = value
    cache["state"] = "OWNED"
    memory["value"] = value
    return {"invalidated_count": invalidated, "coherent": coherent}


def invalidate_line(cache: dict[str, Any]) -> None:
    cache["state"] = "INVALID"


def update_line(cache: dict[str, Any], value: float) -> None:
    """Write-update variant: propagate the new value instead of invalidating."""
    cache["value"] = value
    cache["state"] = "SHARED"


def coherence_read(cache: dict[str, Any], memory: dict[str, Any]) -> float:
    return cache_read(cache, memory)


def coherence_write(writer_cache: dict[str, Any], memory: dict[str, Any], other_caches: list[dict[str, Any]], value: float, *, mode: str = "invalidate") -> dict[str, Any]:
    if mode == "invalidate":
        return cache_write(writer_cache, memory, value, coherent=True, other_caches=other_caches)
    if mode == "update":
        for oc in other_caches:
            if oc["state"] != "INVALID":
                update_line(oc, value)
        writer_cache["value"] = value
        writer_cache["state"] = "OWNED"
        memory["value"] = value
        return {"invalidated_count": 0, "updated_count": len(other_caches), "coherent": True}
    raise ValueError(f"Unknown coherence mode '{mode}'")


def simulate_coherence_trace(caches: dict[Any, dict[str, Any]], memory: dict[str, Any], events: list[tuple[str, Any, float | None]]) -> list[dict[str, Any]]:
    trace = []
    for step, (kind, core_id, value) in enumerate(events, start=1):
        writer = caches[core_id]
        others = [c for cid, c in caches.items() if cid != core_id]
        if kind == "read":
            result = coherence_read(writer, memory)
            message = f"core {core_id} read -> {result}"
        elif kind == "write":
            r = coherence_write(writer, memory, others, value)
            message = f"core {core_id} write {value} -> invalidated {r['invalidated_count']} other cache(s)"
        else:
            raise ValueError(f"Unknown event kind '{kind}'")
        trace.append({
            "step": step, "event": f"{kind} core {core_id}", "message": message,
            "caches": {cid: dict(c) for cid, c in caches.items()},
            "memory": dict(memory),
        })
    return trace


def compute_coherence_traffic(num_events: float, messages_per_event: float, message_size_bytes: float) -> float:
    for name, v in (("num_events", num_events), ("messages_per_event", messages_per_event), ("message_size_bytes", message_size_bytes)):
        _require_nonnegative(name, v)
    return num_events * messages_per_event * message_size_bytes


# ---------------------------------------------------------------- performance ---

def compute_speedup(serial_time: float, parallel_time: float) -> float:
    _require_positive("serial_time", serial_time)
    _require_positive("parallel_time", parallel_time)
    return serial_time / parallel_time


def compute_amdahl_speedup(serial_fraction: float, cores: int) -> float:
    """Same law as `performance_model.compute_amdahl_speedup` (CA-AUD-506),
    deliberately kept as a separate function: Arc 9 frames Amdahl in terms
    of "speed up one component by a factor" (improved_fraction/
    improvement_factor), while this arc frames it in terms of "parallelize
    across N cores" (serial_fraction/cores) - the same formula under the
    framing each arc's own teaching narrative actually uses, not an
    accidental reimplementation."""
    _require_fraction("serial_fraction", serial_fraction)
    if cores <= 0:
        raise ValueError(f"cores must be > 0, got {cores}")
    parallel_fraction = 1 - serial_fraction
    return 1 / (serial_fraction + parallel_fraction / cores)


def compute_parallel_efficiency(speedup: float, cores: int) -> float:
    if cores <= 0:
        raise ValueError(f"cores must be > 0, got {cores}")
    _require_positive("speedup", speedup)
    return speedup / cores


def compute_load_imbalance(work_per_core: list[float]) -> dict[str, Any]:
    if not work_per_core:
        raise ValueError("work_per_core cannot be empty")
    if any(w < 0 for w in work_per_core):
        raise ValueError("work cannot be negative")
    total = sum(work_per_core)
    n = len(work_per_core)
    ideal = total / n
    actual_completion = max(work_per_core)
    return {"ideal_completion": ideal, "actual_completion": actual_completion,
            "imbalance_ratio": (actual_completion / ideal) if ideal > 0 else 1.0, "total_work": total}


def compute_simd_operations(num_elements: int, simd_width: int) -> int:
    if num_elements <= 0:
        raise ValueError(f"num_elements must be > 0, got {num_elements}")
    if simd_width <= 0:
        raise ValueError(f"simd_width must be > 0, got {simd_width}")
    return math.ceil(num_elements / simd_width)


def compute_breakeven_units(overhead: float, savings_per_unit: float) -> float:
    _require_nonnegative("overhead", overhead)
    _require_positive("savings_per_unit", savings_per_unit)
    return overhead / savings_per_unit


def analyze_scalability(serial_fraction: float, core_counts: list[int]) -> list[dict[str, Any]]:
    return [{"cores": c, "speedup": compute_amdahl_speedup(serial_fraction, c)} for c in core_counts]


def analyze_bottleneck(contributions: dict[str, float]) -> dict[str, Any]:
    if not contributions:
        raise ValueError("contributions cannot be empty")
    if any(v < 0 for v in contributions.values()):
        raise ValueError("contributions cannot be negative")
    total = sum(contributions.values())
    bottleneck = max(contributions, key=lambda k: contributions[k])
    share = (contributions[bottleneck] / total) if total > 0 else 0.0
    return {"bottleneck": bottleneck, "share": share, "contributions": dict(contributions), "total": total}
