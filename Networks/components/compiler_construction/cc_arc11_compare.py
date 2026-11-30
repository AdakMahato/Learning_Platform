"""Comparing executions, and comparing an execution with the source program's meaning.

TRACE EQUALITY is semantic: two traces are exactly equal when every event has the same step, pc before / after, instruction, reads, data writes, output, branch,
status and fault CODE. Display labels, widget keys and explanation text never take part. BEHAVIORAL EQUIVALENCE is weaker: same final status, same output sequence,
same final value at every symbol's location, same fault code.

The source-level comparison checks only what this course's execution model can observe (ordered output, final status, final symbol values). It is NOT a proof
that the compiler is correct.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc9_profile as P9
from components.compiler_construction.cc_arc11_machine import RunResult
from components.compiler_construction.cc_arc11_model import (DIVIDE_BY_ZERO, FAULTED, HALTED, OUTPUT_MISMATCH, RUNTIME_TYPE_ERROR, STEP_LIMIT, STEP_LIMIT_REACHED, TRACE_MISMATCH, ExecutionProgram,
                                                             TraceEvent, value_text)

SCOPE_NOTE = "The comparison checks the observable behavior represented by this course's execution model (ordered output, final status, final symbol values). It does not prove the compiler correct."
_SOURCE_FAULTS = {"DIVISION_BY_ZERO": DIVIDE_BY_ZERO, "TYPE_FAULT": RUNTIME_TYPE_ERROR}


def event_signature(e: TraceEvent) -> tuple:
    return (e.step, e.pc_before, e.instruction, e.kind, e.reads, tuple((w.space, w.target, w.before, w.after) for w in e.writes), e.output,
            None if e.branch is None else (e.branch.cond, e.branch.value, e.branch.true_label, e.branch.false_label, e.branch.selected), e.pc_after, e.status_after,
            e.fault.code if e.fault else None)


def trace_signature(run: RunResult) -> tuple:
    return tuple(event_signature(e) for e in run.events)


@dataclass(frozen=True)
class Behavior:
    status: str
    output: tuple[str, ...]
    symbols: tuple[tuple[str, str], ...]      # (symbol id, final value text or "(undefined)")
    fault: str | None


def behavior(run: RunResult) -> Behavior:
    prog, fin = run.program, run.final
    st = fin.storage_map()
    return Behavior(fin.status, fin.output_text(), tuple((sid, value_text(st.get(cell))) for sid, cell in prog.symbol_cells), fin.fault.code if fin.fault else None)


@dataclass(frozen=True)
class RunComparison:
    trace_equal: bool
    behavior_equal: bool
    first_divergent_step: int | None
    category: str | None            # TRACE_MISMATCH | OUTPUT_MISMATCH | STEP_LIMIT_REACHED | a fault code | None
    detail: str


def first_divergence(a: RunResult, b: RunResult) -> int | None:
    sa, sb = trace_signature(a), trace_signature(b)
    for k in range(min(len(sa), len(sb))):
        if sa[k] != sb[k]:
            return k
    return None if len(sa) == len(sb) else min(len(sa), len(sb))


def classify_failure(actual: RunResult, expected: RunResult) -> str | None:
    """The category of how `actual` fails relative to `expected`: the fault code if the machine faulted, STEP_LIMIT_REACHED if it never finished, OUTPUT_MISMATCH if it halted
    with different output, TRACE_MISMATCH if only the executed steps differ, None if the two executions are identical."""
    if trace_signature(actual) == trace_signature(expected) and actual.final.status == expected.final.status:
        return None
    if actual.final.status == FAULTED and actual.final.fault is not None and not (expected.final.status == FAULTED and expected.final.fault and expected.final.fault.code == actual.final.fault.code):
        return actual.final.fault.code
    if actual.final.status == STEP_LIMIT_REACHED and expected.final.status != STEP_LIMIT_REACHED:
        return STEP_LIMIT
    if actual.final.output_text() != expected.final.output_text():
        return OUTPUT_MISMATCH
    return TRACE_MISMATCH


def compare_runs(a: RunResult, b: RunResult) -> RunComparison:
    eq = trace_signature(a) == trace_signature(b) and a.final.status == b.final.status
    beq = behavior(a) == behavior(b)
    if eq:
        return RunComparison(True, True, None, None, "the two executions are identical, event for event")
    cat = classify_failure(a, b)
    ba, bb = behavior(a), behavior(b)
    why = (f"output differs ({list(ba.output)} vs {list(bb.output)})" if ba.output != bb.output else f"final status differs ({ba.status} vs {bb.status})" if ba.status != bb.status
           else "the executed steps differ although the observable behavior agrees")
    return RunComparison(False, beq, first_divergence(a, b), cat, why)


@dataclass(frozen=True)
class SourceComparison:
    comparable: bool
    match: bool
    expected_status: str
    actual_status: str
    expected_output: tuple[str, ...]
    actual_output: tuple[str, ...]
    expected_symbols: tuple[tuple[str, str], ...]
    actual_symbols: tuple[tuple[str, str], ...]
    detail: str
    scope: str = SCOPE_NOTE


def compare_with_source(program: ExecutionProgram, run: RunResult) -> SourceComparison:
    """The machine's observable behavior against the Arc 9 source-level evaluator for the program's source."""
    if program.source is None:
        return SourceComparison(False, False, "", run.status, (), run.output, (), (), "this program has no source, so there is no source-level behavior to compare with")
    out = P9.build_program(program.source).source_outcome
    if out is None or out.status == "NOT_EVALUATED":
        return SourceComparison(False, False, "", run.status, (), run.output, (), (), "the source was not evaluated")
    exp_out = out.output_text()
    exp_syms = tuple((k, value_text(v)) for k, v in out.symbols)
    act = behavior(run)
    if out.status == "ERROR":
        exp_status, exp_fault = FAULTED, _SOURCE_FAULTS.get(out.fault, RUNTIME_TYPE_ERROR)
        ok = act.status == FAULTED and act.fault == exp_fault and act.output == exp_out
        return SourceComparison(True, ok, exp_status, act.status, exp_out, act.output, (), (), "both fault the same way" if ok else f"the source faults ({exp_fault}) but the machine ended {act.status}" + (f" ({act.fault})" if act.fault else ""))
    ok_status = act.status == HALTED
    ok_out = act.output == exp_out
    ok_sym = all(dict(act.symbols).get(k) == v for k, v in exp_syms)
    bits = []
    if not ok_status:
        bits.append(f"the machine ended {act.status}" + (f" ({act.fault})" if act.fault else ""))
    if not ok_out:
        bits.append(f"output differs (source {list(exp_out)} vs machine {list(act.output)})")
    if not ok_sym:
        bits.append("a final symbol value differs")
    return SourceComparison(True, ok_status and ok_out and ok_sym, HALTED, act.status, exp_out, act.output, exp_syms, tuple((k, dict(act.symbols).get(k, "(undefined)")) for k, _ in exp_syms),
                            "matches" if not bits else "; ".join(bits))
