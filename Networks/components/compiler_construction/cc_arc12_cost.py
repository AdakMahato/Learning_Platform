"""ForgeOptimizer V1: the ONE authoritative cost model (Arc 12).

The model is ABSTRACT and educational. It counts things the course's own artifacts expose:

    static    the number of ForgeIR instructions in the program text
    dynamic   the ForgeMachine's completed steps for the program's one execution
    temps     the distinct temporaries the program defines
    kinds     how many executed steps were of each ForgeIR instruction kind

It says nothing about real hardware: fewer ForgeIR instructions is an improvement under THIS model only. Static and dynamic cost are different numbers: a rewrite can shrink the
text without changing the executed steps (a deleted instruction on an untaken path), or the other way round.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction.cc_arc11_machine import RunResult
from components.compiler_construction.cc_arc11_model import ExecutionProgram
from components.compiler_construction.cc_arc12_model import IMPROVED, UNCHANGED, WORSE, Cost


def static_cost(program: ExecutionProgram) -> int:
    return len(program.instructions)


def temp_count(program: ExecutionProgram) -> int:
    return len({i.defines().name for i in program.instructions if isinstance(i.defines(), ir.Temp)})


def dynamic_cost(run: RunResult) -> int:
    return run.final.step_count


def kind_counts(run: RunResult) -> tuple[tuple[str, int], ...]:
    n = {k: 0 for k in ir.KINDS}
    for e in run.events:
        if e.fault is None and e.kind in n:
            n[e.kind] += 1
    return tuple((k, n[k]) for k in ir.KINDS if n[k])


def cost_of(program: ExecutionProgram, run: RunResult) -> Cost:
    return Cost(static_cost(program), dynamic_cost(run), temp_count(program), kind_counts(run))


@dataclass(frozen=True)
class CostDelta:
    metric: str
    unit: str
    before: int
    after: int
    delta: int
    status: str            # IMPROVED | UNCHANGED | WORSE (lower is an improvement under this abstract model)
    sentence: str


_UNITS = {"static": ("ForgeIR static instruction count", "instructions"), "dynamic": ("ForgeMachine dynamic steps for this execution", "steps"), "temps": ("temporaries defined", "temporaries")}


def delta(before: Cost, after: Cost, metric: str = "static") -> CostDelta:
    b, a = getattr(before, metric), getattr(after, metric)
    name, unit = _UNITS[metric]
    status = IMPROVED if a < b else WORSE if a > b else UNCHANGED
    verb = {IMPROVED: "Reduced", WORSE: "Increased", UNCHANGED: "Did not change"}[status]
    sentence = f"{verb} the {name} " + (f"from {b} to {a} {unit}." if status != UNCHANGED else f"({b} {unit}).") + " This is an improvement under the course's abstract cost model only." * (status == IMPROVED)
    return CostDelta(name, unit, b, a, a - b, status, sentence)
