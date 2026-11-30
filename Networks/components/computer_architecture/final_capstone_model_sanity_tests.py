"""Numerical sanity tests for the Arc 13 (ATLAS) performance model.

Run standalone: `python components/computer_architecture/final_capstone_model_sanity_tests.py`

CA-AUD-401 and CA-AUD-402 (see the Sept 2026 final course audit) were both
functions that ran without exceptions, returned the right dict keys, and
behaved deterministically - every prior test suite in this project checked
exactly those things and passed. Neither bug was a crash; both were a
function silently returning a NUMBER THAT WAS PEDAGOGICALLY WRONG - a
155x "boss workload" slowdown instead of a believable one, and bandwidth
upgrades that were completely inert everywhere they could be applied.
This module exists specifically to close that gap: it asserts on the
PLAUSIBILITY of what learners actually see, not just on structure.

These are NOT arbitrary limits invented to make a test pass - each bound
is derived from what the underlying teaching model is supposed to
represent (see the comments on each assertion).
"""

from __future__ import annotations

import sys

from components.computer_architecture import final_capstone_model as fc

_failures: list[str] = []


def _check(name: str, condition: bool, detail: str = "") -> None:
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" - {detail}" if detail and not condition else ""))
    if not condition:
        _failures.append(name)


def run() -> bool:
    # ---- Boss workload: believable slowdown, not a crash-proof but
    # pedagogically meaningless number. The investigation's own guidance
    # text promises "two or three plausible suspects" - that promise only
    # holds if the ratio is in a range a learner could plausibly attribute
    # to 2-3 comparable real-world overheads, not one term dwarfing all
    # others by 40-150x (the pre-fix behavior).
    boss = fc.final_mixed_workload_metrics()
    _check(
        "boss workload ratio is within a believable range (1.5x-10x)",
        1.5 <= boss["ratio"] <= 10.0,
        f"ratio={boss['ratio']:.2f}",
    )
    contributions = boss["contributions"]
    total = boss["total_observed"]
    dominant_share = max(v / total for v in contributions.values())
    _check(
        "no single boss-workload contribution exceeds 80% of the total "
        "(at least one other term must be genuinely competitive)",
        dominant_share < 0.80,
        f"dominant_share={dominant_share:.2%}",
    )
    second_largest_share = sorted((v / total for v in contributions.values()), reverse=True)[1]
    _check(
        "at least two contributions are within the same order of magnitude "
        "(the investigation requires computing, not eyeballing, the winner)",
        second_largest_share > 0.10,
        f"second_largest_share={second_largest_share:.2%}",
    )

    # ---- Candidate exploration: no candidate may produce an absurd
    # regression on any standard workload. "Absurd" is defined generously
    # (10x) - real architectural tradeoffs (e.g. more cores under high
    # serial fraction) can genuinely cost some overhead, but nothing in
    # this course's candidate set represents a scenario that should ever
    # make a workload an order of magnitude worse.
    for wl_name, wl_params in fc.WORKLOADS.items():
        baseline = fc.evaluate_workload(wl_params)
        for cand_id in fc.CANDIDATES:
            new_params = fc._apply_candidate_to_workload(wl_params, cand_id)
            result = fc.evaluate_workload(new_params)
            regression_factor = result["total_time"] / baseline["total_time"] if baseline["total_time"] > 0 else 1.0
            _check(
                f"candidate '{cand_id}' on '{wl_name}' does not regress >10x",
                regression_factor < 10.0,
                f"regression_factor={regression_factor:.2f}x",
            )

    # ---- Bandwidth monotonicity: more capacity must never increase
    # contention overhead; less capacity must never decrease it. This is
    # the direct, mechanical check that CA-AUD-402's dimensional fix
    # actually behaves like bandwidth, not like an arbitrary penalty.
    saturated_params = fc._apply_candidate_to_workload(fc.WORKLOADS["shared_parallel"], "more_cores")
    low_bw = fc.evaluate_workload(saturated_params, interconnect_capacity=500.0)
    mid_bw = fc.evaluate_workload(saturated_params, interconnect_capacity=1000.0)
    high_bw = fc.evaluate_workload(saturated_params, interconnect_capacity=4000.0)
    _check(
        "increasing interconnect capacity never increases contention overhead",
        low_bw["contention_overhead"] >= mid_bw["contention_overhead"] >= high_bw["contention_overhead"],
        f"low={low_bw['contention_overhead']:.6f} mid={mid_bw['contention_overhead']:.6f} high={high_bw['contention_overhead']:.6f}",
    )
    _check(
        "a bandwidth-saturated workload's contention overhead is fully "
        "relieved once capacity comfortably exceeds demand",
        high_bw["contention_overhead"] == 0.0,
        f"high_bw contention_overhead={high_bw['contention_overhead']:.6f}",
    )
    _check(
        "'more_bandwidth' has a measurable (non-inert) effect on an "
        "actually-oversubscribed workload",
        fc._apply_candidate_to_workload(saturated_params, "more_bandwidth") != saturated_params
        and fc.evaluate_workload(fc._apply_candidate_to_workload(saturated_params, "more_bandwidth"))["total_time"]
        < fc.evaluate_workload(saturated_params)["total_time"],
    )

    # ---- No workload with baseline demand <= capacity should show any
    # contention overhead at all (a workload that was never oversubscribed
    # has nothing to relieve - this is the "no phantom penalty" check).
    for wl_name, wl_params in fc.WORKLOADS.items():
        baseline = fc.evaluate_workload(wl_params)
        _check(
            f"'{wl_name}' baseline contention_overhead is exactly 0 when not oversubscribed",
            baseline["contention_overhead"] == 0.0,
            f"contention_overhead={baseline['contention_overhead']}",
        )

    # ---- Unit-compatible magnitudes: every standard workload's total
    # time should land in a plausible millisecond-scale range for a
    # multi-hundred-thousand-instruction program on a GHz-class core -
    # not microseconds (missing a term) and not whole seconds (a
    # dimensional error, exactly what CA-AUD-402 produced).
    for wl_name, wl_params in fc.WORKLOADS.items():
        result = fc.evaluate_workload(wl_params)
        ms = result["total_time"] * 1000
        _check(
            f"'{wl_name}' total_time is in a plausible ms-scale range (0.01ms-100ms)",
            0.01 <= ms <= 100.0,
            f"total_time={ms:.4f} ms",
        )

    # ---- Design studio: an oversubscribing upgrade (more cores) should
    # be relievable by a bandwidth upgrade in the same design (the
    # "explore -> quantify -> choose -> verify" loop must have a design
    # that demonstrates this real interaction, not two candidates that
    # are each individually inert or individually catastrophic).
    cores_only = fc.evaluate_design(["extra_core"], "shared_parallel")
    cores_plus_bw = fc.evaluate_design(["extra_core", "interconnect_upgrade"], "shared_parallel")
    _check(
        "adding a bandwidth upgrade alongside an extra-core upgrade "
        "never makes the design slower than the extra-core upgrade alone",
        cores_plus_bw["designed_time"] <= cores_only["designed_time"],
        f"cores_only={cores_only['designed_time']*1000:.4f}ms cores_plus_bw={cores_plus_bw['designed_time']*1000:.4f}ms",
    )

    print()
    if _failures:
        print(f"{len(_failures)} FAILED:")
        for f in _failures:
            print(" -", f)
        return False
    print("ALL NUMERICAL SANITY CHECKS PASSED")
    return True


if __name__ == "__main__":
    ok = run()
    sys.exit(0 if ok else 1)
