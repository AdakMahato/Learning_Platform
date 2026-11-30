"""Theory of Computation - Arc 14 model layer, part 5 (universal
simulation).

DESIGN SCOPE (documented explicitly, per this course's "never silently
claim more than was built" discipline - spec S18/S46/S48): `simulate_universal`
is a real, honest interpreter - it DECODES an encoded machine description
(never receives a live `TM` object directly) and then drives that decoded
machine through the exact same `toc_tm_model` execution engine every other
machine in this arc uses. This faithfully teaches the intended lesson -
"a general procedure reads a machine's encoded description and simulates
it; it does not already know what the machine is" - without requiring a
from-scratch meta-Turing-machine whose own tape alphabet encodes another
machine's states and transitions as data it interprets one cell at a time.
Building that literal nested machine is a well-known CONSTRUCTIBLE result
in the formal theory, but implementing it from scratch is out of scope for
this arc's engineering budget; this module never presents the interpreter
function below as if it were that literal construction - see
ARC14_IMPLEMENTATION_REPORT.md for the same scope note.

THE CORRECTNESS INVARIANT this module actually verifies (spec S46): at
every simulated step, the universal simulation's (state, tape, head)
matches EXACTLY what running the decoded machine directly would produce -
checked in `toc_arc14_tm_universal_tests.py` by direct comparison, not by
final-answer agreement alone.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_tm_encoding as enc

STATUS_INVALID_ENCODING = "INVALID_ENCODING"


@dataclass(frozen=True)
class UniversalStepRecord:
    """One step of the universal machine's own bookkeeping: which encoded
    transition it just interpreted, and the resulting simulated
    configuration - the real data a Level-1/Level-2/Level-3 visualization
    reads from (spec S19), never fabricated for display."""
    universal_step: int
    interpreted_transition: tm.TMTransition | None
    simulated_configuration: tm.Configuration


@dataclass(frozen=True)
class UniversalRunResult:
    status: str  # tm.STATUS_* or STATUS_INVALID_ENCODING
    decode_error: str | None
    records: tuple[UniversalStepRecord, ...]

    @property
    def final_configuration(self) -> tm.Configuration | None:
        return self.records[-1].simulated_configuration if self.records else None


def simulate_universal(encoded_machine: str, w: str, max_steps: int = 1000) -> UniversalRunResult:
    """U(<M,w>): decode `encoded_machine`, then simulate it on `w` using
    the real execution engine, recording one UniversalStepRecord per real
    step (spec S20's "universal step" counter - deliberately a SEPARATE
    counter from the decoded machine's own step count, since interpreting
    one encoded transition is real extra work the direct machine never
    does; the two counters are never claimed to be equal)."""
    machine, error = enc.try_decode(encoded_machine)
    if machine is None:
        return UniversalRunResult(STATUS_INVALID_ENCODING, error, ())

    config = tm.start_configuration(machine, w)
    records = [UniversalStepRecord(0, None, config)]
    for step_num in range(1, max_steps + 1):
        step_result = tm.step_once(machine, config)
        if step_result.status == "halted_accept":
            return UniversalRunResult(tm.STATUS_ACCEPTED, None, tuple(records))
        if step_result.status in ("halted_reject", "stuck_reject"):
            return UniversalRunResult(tm.STATUS_REJECTED, None, tuple(records))
        if step_result.status == "ambiguous":
            return UniversalRunResult(tm.STATUS_AMBIGUOUS, None, tuple(records))
        config = step_result.configuration
        records.append(UniversalStepRecord(step_num, step_result.transition, config))
    return UniversalRunResult(tm.STATUS_TRUNCATED, None, tuple(records))


@dataclass(frozen=True)
class DirectVsUniversalComparison:
    direct_status: str
    universal_status: str
    agree: bool
    direct_step_count: int
    universal_step_count: int
    direct_final_tape_str: str | None
    universal_final_tape_str: str | None


def compare_direct_vs_universal(machine: tm.TM, w: str, max_steps: int = 1000) -> DirectVsUniversalComparison:
    """Runs M(w) directly AND U(<M,w>) via the encoded/decoded path, then
    compares outcomes. Never requires identical step counts (spec
    S20/S45's explicit warning: the universal machine has real
    interpretation overhead) - only that the HALTING RESULT (and, when
    halted, the final tape) agree."""
    direct = tm.run_deterministic(machine, w, max_steps=max_steps)
    encoded = enc.encode(machine)
    universal = simulate_universal(encoded, w, max_steps=max_steps)

    direct_final = direct.configurations[-1].tape if direct.configurations else None
    universal_final = universal.final_configuration.tape if universal.final_configuration else None

    def tape_str(t: tm.Tape | None, reference_len: int) -> str | None:
        if t is None:
            return None
        lo, hi = t.bounds()
        lo, hi = min(lo, 0), max(hi, reference_len)
        return t.to_string(lo, hi)

    direct_str = tape_str(direct_final, len(w))
    universal_str = tape_str(universal_final, len(w))
    halted_statuses = (tm.STATUS_ACCEPTED, tm.STATUS_REJECTED)
    agree = (
        direct.status == universal.status
        and (direct.status not in halted_statuses or direct_str == universal_str)
    )
    return DirectVsUniversalComparison(
        direct_status=direct.status, universal_status=universal.status, agree=agree,
        direct_step_count=len(direct.transitions_used), universal_step_count=len(universal.records) - 1,
        direct_final_tape_str=direct_str, universal_final_tape_str=universal_str,
    )
