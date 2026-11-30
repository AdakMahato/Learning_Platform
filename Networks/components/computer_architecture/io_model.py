"""The authoritative Arc 11 I/O model.

Every Arc 11 visualization, worked numerical example, Sandbox tool, and
capstone fault derives its controller state, polling behavior, interrupt
lifecycle, DMA progress, and bus-arbitration outcome from THIS module -
never re-derived independently in a mission or component file.

============================================================
TEACHING I/O MODEL (documented once, referenced everywhere)
============================================================

DEVICE vs. CONTROLLER: the CONTROLLER is the CPU-visible architectural
boundary - a small set of registers (DATA, STATUS, CONTROL) the CPU can
read/write. The DEVICE is the physical thing being controlled; the CPU
never touches it directly. `CPU -> Controller -> Device` is the fixed
teaching path.

CONTROLLER STATE: `status` is one of IDLE, BUSY, READY, DONE, ERROR.
`control` records the most recent command (NONE, START, STOP, RESET,
ENABLE, DISABLE). `data` is the data register's current value.
`interrupt_enabled` and `irq_pending` are the controller's own
interrupt-related state (see below). Issuing START while IDLE moves the
controller to BUSY and begins a deterministic tick countdown
(`ticks_required`); `device_step` advances it one tick at a time,
transitioning BUSY -> READY exactly when the countdown reaches zero -
never earlier, never by skipping ticks. STOP/RESET return the
controller to IDLE. Issuing START while NOT IDLE is a no-op on status
(the control register still records the command) - this is exactly
what a "wrong controller command" fault looks like: a real command
sitting in the control register that the device's current status does
not honor.

POLLING: `simulate_polling` repeatedly calls `device_step` and checks
the controller's status against `poll_for_status` (the condition the
polling loop is actually written to wait for). If `poll_for_status`
never matches the controller's real status sequence, polling runs to
`max_checks` and reports `completed=False` - a REAL, observable
consequence of "polling for the wrong condition", never a hardcoded
label.

INTERRUPTS: `raise_interrupt` sets `irq_pending=True` and records the
source. `interrupt_recognized` is true only when pending AND enabled
AND not masked. `acknowledge_interrupt` clears `irq_pending` - if a
handler runs but this is never called, `irq_pending` genuinely stays
True (this is exactly Fault C, built from real state, never a fake
flag). `select_handler` looks up a source in a real vector table dict;
a wrong table entry (source correctly identified, but mapped to the
wrong handler name) is exactly Fault D.

TIMING: `compute_transaction_latency` sums real, separately-given
phases (request-to-ready + acknowledge + transfer) - synchronous vs.
asynchronous communication is a TIMING/COORDINATION property, entirely
independent of whether the CPU is polling or interrupt-driven (never
conflated in this model).

DMA: a DMA controller must be `configure_dma`'d (source, destination,
direction, count - all required, count > 0) before `start_dma` will
activate it. `dma_step` decrements `count` by up to `chunk` per call
and marks `completed=True` exactly when `count` reaches 0 - the count
can never go negative. `direction` is one of "device_to_memory" or
"memory_to_device"; a real "wrong direction" fault swaps this value,
not a cosmetic label.

BUS ARBITRATION: `simulate_bus_schedule` grants EXACTLY ONE requester
per cycle among those with remaining demand, according to `policy`
("fixed_priority": always the highest-priority pending requester,
deterministically; "round_robin": rotates strictly among currently-
pending requesters, never starving a requester that keeps demanding).
Granted cycles for any requester in any single cycle can never exceed
1, and the sum of grants in a cycle never exceeds the bus's single-
owner-per-cycle capacity in this teaching model. `achievable_bandwidth`
computes what each requester's declared demand actually receives when
total demand exceeds capacity, via simple proportional sharing -
disclosed explicitly as this model's own sharing rule, not a claim
about real arbiter hardware.

PERFORMANCE: CPU cost (cycles spent on polling/interrupt/DMA-setup) and
wall-clock time (how long a transfer physically takes) are computed by
separate functions and never conflated - `polling_cpu_cost`,
`interrupt_cpu_cost`, `dma_cpu_cost` all return CYCLES; `dma_transfer_time`
returns SECONDS. Combining them into one interpretation is left to the
UI layer, which must never blur the two units.
"""

from __future__ import annotations

from typing import Any

_STATUSES = ("IDLE", "BUSY", "READY", "DONE", "ERROR")
_CONTROLS = ("NONE", "START", "STOP", "RESET", "ENABLE", "DISABLE")
_DIRECTIONS = ("device_to_memory", "memory_to_device")
_POLICIES = ("fixed_priority", "round_robin")


def _require_positive(name: str, value: float) -> None:
    if value <= 0:
        raise ValueError(f"{name} must be positive; got {value}.")


def _require_nonnegative(name: str, value: float) -> None:
    if value < 0:
        raise ValueError(f"{name} must be non-negative; got {value}.")


# --- Controller / device -----------------------------------------------


def new_controller() -> dict[str, Any]:
    return {
        "status": "IDLE", "control": "NONE", "data": 0,
        "interrupt_enabled": False, "irq_pending": False,
        "ticks_required": 0, "ticks_elapsed": 0,
    }


def issue_command(controller: dict[str, Any], command: str, ticks_required: int = 0) -> None:
    """Record `command` in the control register and apply its real
    effect. START from IDLE begins a real tick countdown to READY.
    START from any other status is a genuine no-op on device state -
    the control register still shows START, but nothing progresses,
    exactly modeling a command the device isn't in a position to honor."""
    if command not in _CONTROLS:
        raise ValueError(f"command must be one of {_CONTROLS}; got {command!r}.")
    controller["control"] = command
    if command == "START" and controller["status"] == "IDLE":
        _require_nonnegative("ticks_required", ticks_required)
        controller["status"] = "BUSY"
        controller["ticks_required"] = ticks_required
        controller["ticks_elapsed"] = 0
    elif command in ("STOP", "RESET"):
        controller["status"] = "IDLE"
        controller["ticks_elapsed"] = 0
        if command == "RESET":
            controller["data"] = 0
            controller["irq_pending"] = False
    elif command == "ENABLE":
        controller["interrupt_enabled"] = True
    elif command == "DISABLE":
        controller["interrupt_enabled"] = False


def device_step(controller: dict[str, Any]) -> None:
    """Advance the device by exactly one tick. BUSY -> READY only when
    the real countdown reaches zero."""
    if controller["status"] == "BUSY":
        controller["ticks_elapsed"] += 1
        if controller["ticks_elapsed"] >= controller["ticks_required"]:
            controller["status"] = "READY"


def complete_transfer(controller: dict[str, Any]) -> None:
    """The CPU/DMA has consumed the ready data; the controller reaches
    DONE, and (if enabled) raises its own interrupt."""
    controller["status"] = "DONE"
    if controller["interrupt_enabled"]:
        controller["irq_pending"] = True


def read_status(controller: dict[str, Any]) -> str:
    return controller["status"]


def read_data(controller: dict[str, Any]) -> int:
    return controller["data"]


def write_data(controller: dict[str, Any], value: int) -> None:
    controller["data"] = value


def simulate_polling(controller: dict[str, Any], poll_for_status: str = "READY", max_checks: int = 10_000) -> dict[str, Any]:
    """Repeatedly check `controller`'s status against `poll_for_status`,
    stepping the device once per check. Returns {checks, completed,
    final_status} - `completed=False` if `poll_for_status` never
    matches within `max_checks`, a real consequence of polling for the
    wrong condition, not an asserted outcome."""
    if poll_for_status not in _STATUSES:
        raise ValueError(f"poll_for_status must be one of {_STATUSES}; got {poll_for_status!r}.")
    checks = 0
    while checks < max_checks:
        checks += 1
        if controller["status"] == poll_for_status:
            return {"checks": checks, "completed": True, "final_status": controller["status"]}
        device_step(controller)
    return {"checks": checks, "completed": False, "final_status": controller["status"]}


# --- Interrupts -----------------------------------------------------------


def new_interrupt_state() -> dict[str, Any]:
    return {"irq_pending": False, "enabled": True, "masked": False, "source": None}


def raise_interrupt(interrupt_state: dict[str, Any], source: str) -> None:
    interrupt_state["irq_pending"] = True
    interrupt_state["source"] = source


def interrupt_recognized(interrupt_state: dict[str, Any]) -> bool:
    return bool(interrupt_state["irq_pending"] and interrupt_state["enabled"] and not interrupt_state["masked"])


def acknowledge_interrupt(interrupt_state: dict[str, Any]) -> None:
    interrupt_state["irq_pending"] = False


def select_handler(vector_table: dict[str, str], source: str) -> str | None:
    return vector_table.get(source)


def simulate_interrupt_flow(
    device_latency: float, recognition_delay: float, handler_cycles: int, clock_rate_hz: float,
    *, acknowledge: bool = True,
) -> dict[str, Any]:
    """The complete, real interrupt timeline. `device_latency` is when
    the device event occurs (request_time); `recognition_delay` is the
    extra time before the CPU actually notices/recognizes the pending
    request; `handler_cycles` converts to real handler time via
    `clock_rate_hz`. If `acknowledge=False`, the returned interrupt
    state genuinely still has `irq_pending=True` afterward - never
    simulated by a separate boolean."""
    _require_nonnegative("device_latency", device_latency)
    _require_nonnegative("recognition_delay", recognition_delay)
    _require_nonnegative("handler_cycles", handler_cycles)
    _require_positive("clock_rate_hz", clock_rate_hz)
    request_time = device_latency
    recognition_time = request_time + recognition_delay
    handler_time_seconds = handler_cycles / clock_rate_hz
    handler_start = recognition_time
    handler_end = handler_start + handler_time_seconds
    interrupt_state = new_interrupt_state()
    raise_interrupt(interrupt_state, source="device")
    if acknowledge:
        acknowledge_interrupt(interrupt_state)
    return_time = handler_end
    return {
        "request_time": request_time, "recognition_time": recognition_time,
        "handler_start": handler_start, "handler_end": handler_end,
        "interrupt_latency": recognition_time - request_time,
        "handler_time_seconds": handler_time_seconds,
        "return_time": return_time, "cpu_cycles": handler_cycles,
        "interrupt_state": interrupt_state,
    }


# --- Timing / handshaking ---------------------------------------------


def compute_transaction_latency(request_to_ready: float, acknowledge: float, transfer: float) -> float:
    for name, v in (("request_to_ready", request_to_ready), ("acknowledge", acknowledge), ("transfer", transfer)):
        _require_nonnegative(name, v)
    return request_to_ready + acknowledge + transfer


_HANDSHAKE_STATES: tuple[str, ...] = ("IDLE", "REQUEST", "READY", "ACKNOWLEDGE", "TRANSFER", "IDLE")


def handshake_states() -> tuple[str, ...]:
    return _HANDSHAKE_STATES


# --- DMA --------------------------------------------------------------


def new_dma_controller() -> dict[str, Any]:
    return {
        "source": None, "destination": None, "direction": None, "count": 0,
        "configured": False, "active": False, "completed": False, "error": None,
    }


def configure_dma(dma: dict[str, Any], source: Any, destination: Any, direction: str, count: int) -> None:
    if source is None or destination is None:
        raise ValueError("DMA source and destination must both be defined.")
    if direction not in _DIRECTIONS:
        raise ValueError(f"direction must be one of {_DIRECTIONS}; got {direction!r}.")
    if count <= 0:
        raise ValueError(f"count must be positive; got {count}.")
    dma.update(source=source, destination=destination, direction=direction, count=count,
               configured=True, active=False, completed=False, error=None)


def start_dma(dma: dict[str, Any]) -> None:
    if not dma["configured"]:
        raise ValueError("DMA must be configured before it can start.")
    dma["active"] = True


def dma_step(dma: dict[str, Any], chunk: int = 1) -> None:
    if not dma["active"] or dma["completed"]:
        return
    _require_positive("chunk", chunk)
    dma["count"] = max(0, dma["count"] - chunk)
    if dma["count"] == 0:
        dma["active"] = False
        dma["completed"] = True


def simulate_dma(dma: dict[str, Any], chunk: int = 1, max_steps: int = 1_000_000) -> dict[str, Any]:
    steps = 0
    while not dma["completed"] and steps < max_steps:
        dma_step(dma, chunk)
        steps += 1
    return {"steps": steps, "completed": dma["completed"], "remaining_count": dma["count"]}


def dma_transfer_time(size_bytes: float, rate_bytes_per_sec: float) -> float:
    _require_positive("size_bytes", size_bytes)
    _require_positive("rate_bytes_per_sec", rate_bytes_per_sec)
    return size_bytes / rate_bytes_per_sec


def dma_cpu_cost(setup_cycles: float, completion_cycles: float) -> float:
    _require_nonnegative("setup_cycles", setup_cycles)
    _require_nonnegative("completion_cycles", completion_cycles)
    return setup_cycles + completion_cycles


def cpu_driven_transfer_cost(size_bytes: float, unit_bytes: float, cycles_per_unit: float) -> dict[str, Any]:
    _require_positive("size_bytes", size_bytes)
    _require_positive("unit_bytes", unit_bytes)
    _require_nonnegative("cycles_per_unit", cycles_per_unit)
    units = size_bytes / unit_bytes
    return {"units": units, "cycles": units * cycles_per_unit}


def dma_breakeven_units(dma_overhead_cycles: float, cycles_per_unit: float) -> float:
    """The smallest (fractional) number of per-unit transfers at which
    DMA's fixed overhead is repaid: dma_overhead_cycles / cycles_per_unit.
    Callers needing a whole-unit answer should round UP."""
    _require_nonnegative("dma_overhead_cycles", dma_overhead_cycles)
    _require_positive("cycles_per_unit", cycles_per_unit)
    return dma_overhead_cycles / cycles_per_unit


# --- Bus arbitration -----------------------------------------------------


def simulate_bus_schedule(demand_cycles: dict[str, int], policy: str, priority_order: list[str] | None = None) -> dict[str, Any]:
    """Simulate `policy` ("fixed_priority" or "round_robin") granting
    exactly one requester per cycle among those with remaining demand,
    until all demand is satisfied. `priority_order` (highest first) is
    required for fixed_priority; round_robin rotates deterministically
    through requesters in dict-insertion order, always advancing past
    whoever was just granted, skipping anyone with no remaining demand.
    Returns {timeline: [{"cycle","owner"}...], grants: {name: count},
    wait_cycles: {name: total cycles that name had demand but wasn't
    granted}, total_cycles}."""
    if policy not in _POLICIES:
        raise ValueError(f"policy must be one of {_POLICIES}; got {policy!r}.")
    remaining = dict(demand_cycles)
    for name, v in remaining.items():
        _require_nonnegative(f"demand_cycles[{name}]", v)
    names = list(remaining.keys())
    if policy == "fixed_priority":
        if not priority_order:
            raise ValueError("fixed_priority requires a priority_order.")
        order = [n for n in priority_order if n in remaining]
    else:
        order = names

    timeline: list[dict[str, Any]] = []
    grants = {n: 0 for n in names}
    wait_cycles = {n: 0 for n in names}
    rr_pointer = 0
    cycle = 0
    total_demand = sum(remaining.values())
    while sum(remaining.values()) > 0 and cycle < total_demand + 10_000:
        cycle += 1
        pending = [n for n in names if remaining[n] > 0]
        if not pending:
            break
        if policy == "fixed_priority":
            owner = next(n for n in order if remaining[n] > 0)
        else:
            n = len(order)
            for i in range(n):
                candidate = order[(rr_pointer + i) % n]
                if remaining[candidate] > 0:
                    owner = candidate
                    rr_pointer = (rr_pointer + i + 1) % n
                    break
        remaining[owner] -= 1
        grants[owner] += 1
        for n in pending:
            if n != owner:
                wait_cycles[n] += 1
        timeline.append({"cycle": cycle, "owner": owner})
    return {"timeline": timeline, "grants": grants, "wait_cycles": wait_cycles, "total_cycles": cycle}


def achievable_bandwidth(capacity: float, demands: dict[str, float]) -> dict[str, Any]:
    """Simple, disclosed proportional-sharing model: if total demand
    fits within capacity, everyone gets their full demand; otherwise
    each requester's share is scaled down proportionally to its own
    share of total demand. Not a claim about any real arbiter's exact
    bandwidth-sharing algorithm."""
    _require_positive("capacity", capacity)
    for n, v in demands.items():
        _require_nonnegative(f"demands[{n}]", v)
    total_demand = sum(demands.values())
    oversubscribed = total_demand > capacity
    if not oversubscribed or total_demand == 0:
        achieved = dict(demands)
    else:
        achieved = {n: capacity * (v / total_demand) for n, v in demands.items()}
    return {"total_demand": total_demand, "capacity": capacity, "oversubscribed": oversubscribed, "achieved": achieved}


# --- Strategy performance -------------------------------------------------


def polling_cpu_cost(checks: int, cycles_per_check: float) -> float:
    _require_nonnegative("checks", checks)
    _require_nonnegative("cycles_per_check", cycles_per_check)
    return checks * cycles_per_check


def interrupt_cpu_cost(interrupt_rate_per_sec: float, handler_cycles: float) -> float:
    """Cycles/second consumed by handling interrupts at this rate."""
    _require_nonnegative("interrupt_rate_per_sec", interrupt_rate_per_sec)
    _require_nonnegative("handler_cycles", handler_cycles)
    return interrupt_rate_per_sec * handler_cycles


def cpu_utilization_fraction(cpu_cycles_per_sec_used: float, clock_rate_hz: float) -> float:
    _require_nonnegative("cpu_cycles_per_sec_used", cpu_cycles_per_sec_used)
    _require_positive("clock_rate_hz", clock_rate_hz)
    return cpu_cycles_per_sec_used / clock_rate_hz
