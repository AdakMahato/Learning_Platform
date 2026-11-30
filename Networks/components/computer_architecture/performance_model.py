"""The authoritative Arc 9 performance model.

Every Arc 9 visualization, every worked numerical example, every Sandbox
tool, and every test derives its CPU-time, CPI, branch-predictor,
ILP-schedule, interleaving-timeline, and Amdahl numbers from THIS module -
never re-derived independently in a mission or a component file. A
parameter change anywhere (Sandbox, capstone candidate, Learn prediction)
is applied by calling these functions again, never by hand-editing a
precomputed answer.

============================================================
TEACHING PERFORMANCE MODEL (documented once, referenced everywhere)
============================================================

UNITS: clock rate is in Hz (cycles/second) - "3 GHz" means
`3e9` cycles/second, and `cycle_time_from_clock_rate` converts that to
seconds/cycle as `1 / clock_rate_hz`. CPU time is reported in seconds.
CPI ("cycles per instruction") is a plain, unitless ratio: cycles /
instructions. Frequencies, rates, and fractions (branch frequency,
misprediction rate, memory-instruction fraction, miss rate, Amdahl's
improved fraction) are always plain numbers in [0, 1], never percentages
like `20` - a caller passes `0.20`, not `20`.

CPU PERFORMANCE EQUATION: `CPU Time = Instruction Count × CPI × Cycle
Time`, derived from `Total Cycles = Instruction Count × CPI` and
`CPU Time = Total Cycles × Cycle Time`, with `Cycle Time = 1 / Clock
Rate`. This module never skips straight to the combined formula without
also exposing the intermediate `Total Cycles` value the UI layer can
show.

EFFECTIVE CPI (a teaching accounting model, explicitly NOT a claim about
how every real CPU internally accounts for CPI): `CPI_effective = Base
CPI + sum of per-instruction stall/penalty CONTRIBUTIONS`, where each
contribution has the same shape - `frequency × rate × penalty` (see
`stall_contribution` below) - whether the source is a branch
misprediction or a memory stall. This directly extends Arc 6's own
`pipeline_model.effective_cpi` (base + stall + branch + structural) by
adding new named contributions (branch-WITH-PREDICTION, memory) rather
than reinventing the addition itself.

BRANCH CPI CONTRIBUTION (prediction-aware - distinct from Arc 6's own
`pipeline_model.branch_contribution`, which models a pipeline with NO
prediction at all, where every TAKEN branch pays the full flush penalty):
once prediction exists, the penalty is paid only on a MISPREDICTION, not
on every taken branch - `contribution = branch_frequency ×
misprediction_rate × misprediction_penalty`. A correctly predicted
branch (taken or not) costs nothing extra in this teaching model.

MEMORY CPI CONTRIBUTION: unchanged in spirit from Arc 7's own
`cache_model.cpi_memory_contribution` - `contribution =
mem_instruction_fraction × miss_rate × miss_penalty_cycles`. Re-exposed
here (delegating to the Arc 7 function directly, never reimplemented) so
Arc 9's own composition functions can reach it without a caller needing
to import two different modules.

TWO-BIT SATURATING BRANCH PREDICTOR: states are plain integers 0-3 -
0 = Strongly Not Taken, 1 = Weakly Not Taken, 2 = Weakly Taken,
3 = Strongly Taken. PREDICTION: states 0-1 predict "not taken", states
2-3 predict "taken". UPDATE (after the real outcome is known): if the
branch was actually taken, state moves toward 3 by exactly one step
(saturating - state 3 stays 3); if not taken, state moves toward 0 by
exactly one step (saturating at 0). One iteration updates the state by
AT MOST one step, regardless of how "wrong" the prediction was - this is
what "two-bit SATURATING counter" means, and is checked one step at a
time, never jumped directly to an extreme.

STATIC PREDICTORS: `always_taken` and `always_not_taken` ignore the
branch's own history entirely and always predict the same way.
`backward_taken_forward_not_taken` needs to know, per branch instance,
whether the branch target is backward (typically a loop) or forward
(typically an if-skip) - supplied explicitly by the caller as a list of
booleans, never guessed.

ACCURACY vs. PERFORMANCE (the required misconception block): a
predictor's accuracy alone does not determine performance cost - the
misprediction PENALTY matters equally, since the contribution formula
multiplies both together. A 95%-accurate predictor with a 20-cycle
penalty can cost more per instruction than a 90%-accurate predictor with
a 2-cycle penalty; this module intentionally never presents accuracy
without also carrying the penalty through to a CPI contribution.

INSTRUCTION-LEVEL PARALLELISM (a deliberately simplified, IN-ORDER
multiple-issue model - not out-of-order execution): each instruction is
`{"dest": reg_or_None, "srcs": [reg, ...]}`. A TRUE (RAW) dependency
exists from producer instruction P to consumer instruction C if P is the
NEAREST EARLIER instruction (in program order) that writes a register C
reads. `analyze_ilp` schedules instructions greedily, cycle by cycle:
in a given cycle, the machine tries to issue instructions starting from
the earliest not-yet-issued one, in STRICT PROGRAM ORDER, stopping the
moment it reaches an instruction whose producer(s) have not yet
COMPLETED (an instruction "completes" at the end of the cycle it issues
in, and its result becomes usable starting the very next cycle) - up to
`issue_width` instructions per cycle. This is deliberately IN-ORDER: a
later, fully-independent instruction is NOT allowed to jump ahead of an
earlier, still-waiting one, which is exactly what makes an issue slot go
unused even though hardware capacity exists and independent work exists
elsewhere in the program (a real, if simplified, teaching point - real
out-of-order machines relax exactly this restriction, and this module
says so explicitly rather than silently teaching OoO as if it were the
only option).

MEMORY INTERLEAVING (a deliberately simplified bank-timing model):
`num_banks` banks; address `a` maps to bank `a % num_banks` (a fixed,
disclosed low-order-interleaving rule - never hidden). Each bank can
accept ("start servicing") only ONE request at a time, and remains busy
for exactly `bank_busy_time` cycles after starting one. Requests are
issued from the given address list IN ORDER, at most one CPU-side
issue attempt per cycle; if the target bank is still busy when a
request's turn comes, that request (and, since issue is in-order,
every request behind it) waits until the bank frees. This module makes
NO claim that requests can be reordered around a busy bank, and no claim
about real DRAM row-buffer/refresh timing beyond this one busy-window
rule - both simplifications are stated once, here, not re-derived
per-visualization.

AMDAHL'S LAW: starting from a normalized original time of 1, split into
an IMPROVED FRACTION `f` (of ORIGINAL EXECUTION TIME - never of
instruction count, and never of "how many instructions touch this
component") and an unchanged fraction `1 - f`. If the improved portion
becomes `s` times faster, the new total time is `(1 - f) + f / s`, so
`Overall Speedup = 1 / ((1 - f) + f / s)`. As `s -> infinity`, speedup
approaches its ceiling `1 / (1 - f)` - the unchanged fraction alone caps
how much total speedup is ever possible, no matter how much faster the
improved part gets. `s` may be passed as `math.inf` to compute that
literal limit.

SPEEDUP DEFINITION (used consistently everywhere in this module, never
inverted): `Speedup = Old Time / New Time`. A speedup greater than 1 is
an improvement; `new_time = old_time / speedup`.

COMPOSITION (`compute_workload_performance`): given ONE parameter dict
describing a whole machine+workload (instruction count, base CPI, clock
rate, branch behavior, memory behavior), this module computes the full
chain - branch contribution, memory contribution, effective CPI, cycle
time, CPU time - in one pass, from real inputs, every time. Changing any
one input and calling it again recomputes every downstream quantity;
nothing is ever cached as a precomputed "the answer for candidate B".
"""

from __future__ import annotations

import math
from typing import Any

from components.computer_architecture.cache_model import cpi_memory_contribution as _cache_memory_contribution
from components.computer_architecture.pipeline_model import effective_cpi as _pipeline_effective_cpi

# --- Validation -------------------------------------------------------------


def _require_positive(name: str, value: float) -> None:
    if value <= 0:
        raise ValueError(f"{name} must be positive; got {value}.")


def _require_nonnegative(name: str, value: float) -> None:
    if value < 0:
        raise ValueError(f"{name} must be non-negative; got {value}.")


def _require_unit_interval(name: str, value: float) -> None:
    if not (0.0 <= value <= 1.0):
        raise ValueError(f"{name} must be between 0 and 1 (a plain fraction, not a percentage); got {value}.")


# --- CPU performance equation ------------------------------------------------


def cycle_time_from_clock_rate(clock_rate_hz: float) -> float:
    """Cycle Time = 1 / Clock Rate. `clock_rate_hz` is in cycles/second
    (e.g. 3 GHz -> pass 3e9)."""
    _require_positive("clock_rate_hz", clock_rate_hz)
    return 1.0 / clock_rate_hz


def compute_total_cycles(instruction_count: float, cpi: float) -> float:
    """Total Cycles = Instruction Count × CPI - the first derivation step,
    exposed on its own so a UI can show it before combining with cycle
    time."""
    _require_positive("instruction_count", instruction_count)
    _require_positive("cpi", cpi)
    return instruction_count * cpi


def compute_cpu_time(instruction_count: float, cpi: float, cycle_time_seconds: float) -> float:
    """CPU Time = Instruction Count × CPI × Cycle Time (seconds)."""
    _require_positive("cycle_time_seconds", cycle_time_seconds)
    total_cycles = compute_total_cycles(instruction_count, cpi)
    return total_cycles * cycle_time_seconds


def compute_cpu_time_from_clock_rate(instruction_count: float, cpi: float, clock_rate_hz: float) -> float:
    """Convenience wrapper: derives cycle time from clock rate first, then
    calls `compute_cpu_time` - never duplicates the division."""
    return compute_cpu_time(instruction_count, cpi, cycle_time_from_clock_rate(clock_rate_hz))


def compute_speedup(old_time: float, new_time: float) -> float:
    """Speedup = Old Time / New Time. > 1 means an improvement."""
    _require_positive("old_time", old_time)
    _require_positive("new_time", new_time)
    return old_time / new_time


# --- CPI contributions / effective CPI --------------------------------------


def stall_contribution(frequency: float, rate: float, penalty: float) -> float:
    """The one shared shape behind every per-instruction stall/penalty
    contribution in this course: frequency × rate × penalty. Branch and
    memory contributions below both call this directly, rather than each
    re-deriving the same multiplication."""
    _require_unit_interval("frequency", frequency)
    _require_unit_interval("rate", rate)
    _require_nonnegative("penalty", penalty)
    return frequency * rate * penalty


def compute_branch_cpi_contribution(branch_frequency: float, misprediction_rate: float, misprediction_penalty: float) -> float:
    """Branch CPI contribution = branch_frequency × misprediction_rate ×
    misprediction_penalty. This is the PREDICTION-AWARE model: only a
    MISPREDICTION costs cycles, not every taken branch (contrast with
    Arc 6's own `pipeline_model.branch_contribution`, which models a
    pipeline with no prediction at all)."""
    return stall_contribution(branch_frequency, misprediction_rate, misprediction_penalty)


def compute_memory_cpi_contribution(mem_instruction_fraction: float, miss_rate: float, miss_penalty_cycles: float) -> float:
    """Delegates directly to Arc 7's own `cache_model.cpi_memory_contribution`
    - never reimplemented here."""
    return _cache_memory_contribution(mem_instruction_fraction, miss_rate, miss_penalty_cycles)


def compute_effective_cpi(base_cpi: float, **contributions: float) -> dict[str, Any]:
    """CPI_effective = base_cpi + sum(contributions.values()), built on
    Arc 6's own `pipeline_model.effective_cpi` for the addition itself.
    Returns the full breakdown (never just the final number) so a CPI
    stack visualization can render each named segment from real data."""
    _require_nonnegative("base_cpi", base_cpi)
    for name, value in contributions.items():
        _require_nonnegative(name, value)
    total = _pipeline_effective_cpi(base_cpi, *contributions.values())
    return {"base_cpi": base_cpi, "contributions": dict(contributions), "effective_cpi": total}


# --- Whole-workload composition (the capstone's engine) ---------------------


def compute_workload_performance(params: dict[str, Any]) -> dict[str, Any]:
    """One real parameter dict in, one full performance breakdown out -
    the single function every Sandbox/capstone "what if I change X"
    interaction calls. Required keys: instruction_count, base_cpi,
    clock_rate_hz, branch_frequency, misprediction_rate,
    misprediction_penalty, mem_instruction_fraction, miss_rate,
    miss_penalty_cycles. Optional: other_cpi_contribution (default 0.0),
    for any additional named stall source a mission wants to add without
    modifying this function."""
    branch_contrib = compute_branch_cpi_contribution(
        params["branch_frequency"], params["misprediction_rate"], params["misprediction_penalty"],
    )
    memory_contrib = compute_memory_cpi_contribution(
        params["mem_instruction_fraction"], params["miss_rate"], params["miss_penalty_cycles"],
    )
    other_contrib = params.get("other_cpi_contribution", 0.0)
    cpi_breakdown = compute_effective_cpi(params["base_cpi"], branch=branch_contrib, memory=memory_contrib, other=other_contrib)
    cycle_time = cycle_time_from_clock_rate(params["clock_rate_hz"])
    cpu_time = compute_cpu_time(params["instruction_count"], cpi_breakdown["effective_cpi"], cycle_time)
    return {
        "params": dict(params),
        "branch_contribution": branch_contrib,
        "memory_contribution": memory_contrib,
        "other_contribution": other_contrib,
        "effective_cpi": cpi_breakdown["effective_cpi"],
        "cpi_breakdown": cpi_breakdown,
        "cycle_time": cycle_time,
        "cpu_time": cpu_time,
    }


def compute_workload_speedup(baseline: dict[str, Any], modified: dict[str, Any]) -> float:
    """Speedup of a `modified` workload result over a `baseline` one -
    both must be `compute_workload_performance(...)` outputs."""
    return compute_speedup(baseline["cpu_time"], modified["cpu_time"])


# --- Two-bit saturating branch predictor + static predictors ----------------

STATE_NAMES: dict[int, str] = {0: "Strongly Not Taken", 1: "Weakly Not Taken", 2: "Weakly Taken", 3: "Strongly Taken"}


def predict_two_bit(state: int) -> bool:
    """States 0-1 predict not-taken; states 2-3 predict taken."""
    return state >= 2


def update_two_bit(state: int, actual_taken: bool) -> int:
    """Move exactly one step toward the extreme matching the real
    outcome, saturating at 0 or 3 - never jumps directly to an extreme."""
    if actual_taken:
        return min(state + 1, 3)
    return max(state - 1, 0)


def simulate_branch_predictor(
    outcomes: list[bool],
    predictor: str = "two_bit",
    *,
    initial_state: int = 1,
    directions: list[bool] | None = None,
) -> dict[str, Any]:
    """Step a predictor through a real sequence of branch outcomes.
    `predictor` is one of "always_taken", "always_not_taken",
    "backward_taken_forward_not_taken" (needs `directions`, one bool per
    outcome: True = backward/loop-like), or "two_bit" (the default).
    Returns {trace, accuracy, mispredictions, final_state}, where each
    trace entry is {index, state_before, prediction, actual, correct,
    state_after} (state fields are None for a stateless static predictor).
    """
    if predictor not in ("always_taken", "always_not_taken", "backward_taken_forward_not_taken", "two_bit"):
        raise ValueError(f"Unknown predictor type: '{predictor}'")
    if predictor == "backward_taken_forward_not_taken" and (directions is None or len(directions) != len(outcomes)):
        raise ValueError("backward_taken_forward_not_taken requires one direction (bool) per outcome.")
    if predictor == "two_bit" and initial_state not in (0, 1, 2, 3):
        raise ValueError(f"initial_state must be 0-3; got {initial_state}.")

    state = initial_state if predictor == "two_bit" else None
    trace: list[dict[str, Any]] = []
    correct_count = 0
    for idx, actual in enumerate(outcomes):
        if predictor == "always_taken":
            prediction = True
        elif predictor == "always_not_taken":
            prediction = False
        elif predictor == "backward_taken_forward_not_taken":
            prediction = bool(directions[idx])
        else:
            prediction = predict_two_bit(state)

        correct = prediction == actual
        correct_count += int(correct)
        state_before = state
        if predictor == "two_bit":
            state = update_two_bit(state, actual)
        trace.append({
            "index": idx, "state_before": state_before, "state_before_name": STATE_NAMES.get(state_before),
            "prediction": prediction, "actual": actual, "correct": correct,
            "state_after": state, "state_after_name": STATE_NAMES.get(state),
        })

    n = len(outcomes)
    return {
        "trace": trace,
        "accuracy": correct_count / n if n else 0.0,
        "mispredictions": n - correct_count,
        "final_state": state,
    }


# --- Instruction-level parallelism (simplified in-order multiple issue) ----


def _find_producers(instructions: list[dict[str, Any]]) -> list[set[int]]:
    """For each instruction, the set of EARLIER instruction indices that
    are its true (RAW) producers - the nearest prior writer of each
    source register it reads."""
    last_writer: dict[Any, int] = {}
    producers_of: list[set[int]] = []
    for idx, instr in enumerate(instructions):
        prods = {last_writer[src] for src in instr.get("srcs", []) if src in last_writer}
        producers_of.append(prods)
        dest = instr.get("dest")
        if dest is not None:
            last_writer[dest] = idx
    return producers_of


def analyze_ilp(instructions: list[dict[str, Any]], issue_width: int = 1) -> dict[str, Any]:
    """Schedule `instructions` (each `{"dest": reg_or_None, "srcs":
    [reg, ...]}`) through the simplified in-order multiple-issue model
    documented at the top of this module. Returns:
      producers: list[set[int]] - true-dependency producers per instruction
      schedule: list[{"cycle": int, "issued": [index, ...]}]
      cycles: total cycles taken
      achieved_issue_rate: len(instructions) / cycles
      theoretical_max_issue_rate: min(issue_width, len(instructions)) if
        every instruction were independent (an upper bound, not a claim
        this program actually achieves it)
      ideal_cycles: ceil(n / issue_width) - the best possible cycle count
        with zero dependencies, for direct comparison
    """
    if issue_width < 1:
        raise ValueError(f"issue_width must be >= 1; got {issue_width}.")
    n = len(instructions)
    if n == 0:
        return {"producers": [], "schedule": [], "cycles": 0, "achieved_issue_rate": 0.0,
                "theoretical_max_issue_rate": 0.0, "ideal_cycles": 0}

    producers_of = _find_producers(instructions)
    completed_at: dict[int, int] = {}
    schedule: list[dict[str, Any]] = []
    cycle = 0
    i = 0
    while i < n:
        group: list[int] = []
        j = i
        while j < n and len(group) < issue_width:
            ready = all(p in completed_at and completed_at[p] < cycle for p in producers_of[j])
            if not ready:
                break
            group.append(j)
            j += 1
        if not group:
            cycle += 1
            continue
        for idx in group:
            completed_at[idx] = cycle
        schedule.append({"cycle": cycle, "issued": list(group)})
        i = j
        cycle += 1

    total_cycles = schedule[-1]["cycle"] + 1 if schedule else 0
    ideal_cycles = math.ceil(n / issue_width)
    return {
        "producers": producers_of,
        "schedule": schedule,
        "cycles": total_cycles,
        "achieved_issue_rate": n / total_cycles if total_cycles else 0.0,
        "theoretical_max_issue_rate": min(issue_width, n),
        "ideal_cycles": ideal_cycles,
    }


# --- Memory interleaving (simplified bank-timing model) ---------------------


def simulate_memory_interleaving(addresses: list[int], num_banks: int, bank_busy_time: int = 1) -> dict[str, Any]:
    """Simulate `addresses` (in order, at most one issue attempt per
    cycle) against `num_banks` banks under the low-order interleaving
    rule `bank = address % num_banks`, each bank busy for exactly
    `bank_busy_time` cycles after accepting a request. Returns
    {records, total_time, throughput, conflicts}, where each record is
    {address, bank, start_cycle, completion_cycle, conflict} and
    `conflict` is True exactly when this request had to wait for its
    bank to free."""
    if num_banks < 1:
        raise ValueError(f"num_banks must be >= 1; got {num_banks}.")
    if bank_busy_time < 1:
        raise ValueError(f"bank_busy_time must be >= 1; got {bank_busy_time}.")

    bank_free_at = [0] * num_banks
    records: list[dict[str, Any]] = []
    next_attempt_cycle = 0
    conflicts = 0
    for addr in addresses:
        bank = addr % num_banks
        start = max(next_attempt_cycle, bank_free_at[bank])
        conflict = start > next_attempt_cycle
        conflicts += int(conflict)
        completion = start + bank_busy_time
        bank_free_at[bank] = completion
        records.append({"address": addr, "bank": bank, "start_cycle": start, "completion_cycle": completion, "conflict": conflict})
        next_attempt_cycle = start + 1

    total_time = max((r["completion_cycle"] for r in records), default=0)
    n = len(addresses)
    return {
        "records": records,
        "total_time": total_time,
        "throughput": n / total_time if total_time else 0.0,
        "conflicts": conflicts,
    }


# --- Amdahl's Law -------------------------------------------------------


def compute_amdahl_speedup(improved_fraction: float, improvement_factor: float) -> float:
    """Overall Speedup = 1 / ((1 - f) + f / s). `improvement_factor` may
    be `math.inf` to compute the limiting case directly."""
    _require_unit_interval("improved_fraction", improved_fraction)
    if improvement_factor <= 0:
        raise ValueError(f"improvement_factor must be positive; got {improvement_factor}.")
    improved_new_time = 0.0 if improvement_factor == math.inf else improved_fraction / improvement_factor
    new_time = (1.0 - improved_fraction) + improved_new_time
    if new_time == 0.0:
        return math.inf
    return 1.0 / new_time


def compute_amdahl_max_speedup(improved_fraction: float) -> float:
    """The speedup ceiling as improvement_factor -> infinity: 1 / (1 - f)."""
    _require_unit_interval("improved_fraction", improved_fraction)
    if improved_fraction >= 1.0:
        return math.inf
    return 1.0 / (1.0 - improved_fraction)
