"""ForgeOptimizer V1: comparing a BASELINE with a CANDIDATE (Arc 12).

Three levels of equality are kept apart:

    REPRESENTATION equality   the two programs have exactly the same instructions
    TRACE equality            the two executions have the same events, step for step (Arc 11's trace signature)
    OBSERVABLE-BEHAVIOR equality   same final status, same ordered output, same final value at every symbol's location and, when faulted, the same fault category

An optimization aims at the third. Different instructions and different traces are ALLOWED when the observable behavior is preserved; matching output alone is NOT enough, because the
final state and the fault category are observable too. The comparison never looks at display text.

Also here: the structural IR diff, the control-flow diff and the trace delta that the Arc 12 visuals draw (all derived from the programs and executions, never typed in).
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass

from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_compare as C
from components.compiler_construction.cc_arc11_machine import RunResult
from components.compiler_construction.cc_arc11_model import STEP_LIMIT_REACHED, ExecutionProgram
from components.compiler_construction.cc_arc12_model import DIFFERENT, EQUIVALENT, Equivalence, Observable


def observable(run: RunResult) -> Observable:
    b = C.behavior(run)
    return Observable(b.status, tuple(b.output), tuple(b.symbols), b.fault)


def _first_difference(a: Observable, b: Observable) -> tuple[str | None, str]:
    if a.status != b.status:
        return "status", f"the baseline ends {a.status} but the candidate ends {b.status}"
    if a.fault != b.fault:
        return "fault", f"the baseline's fault is {a.fault} but the candidate's is {b.fault}"
    if a.status == STEP_LIMIT_REACHED:
        # Neither run terminated, so how MUCH output each produced depends on where the budget cut it: the shorter output must be a prefix of the longer. The FINAL SYMBOL VALUES are
        # still part of the contract and are compared exactly: a candidate that leaves different values behind is different (it is only ever accepted when it leaves identical ones,
        # so a rewrite that changes how many steps an iteration takes may be rejected conservatively - never falsely accepted).
        n = min(len(a.output), len(b.output))
        if a.output[:n] != b.output[:n]:
            return "output", f"neither output is a prefix of the other, although neither run terminated: baseline {list(a.output)[:6]} versus candidate {list(b.output)[:6]}"
    elif a.output != b.output:
        k = next((n for n in range(min(len(a.output), len(b.output))) if a.output[n] != b.output[n]), min(len(a.output), len(b.output)))
        return "output", f"the outputs first differ at position {k}: baseline {list(a.output)} versus candidate {list(b.output)}"
    if a.symbols != b.symbols:
        d = next((x, y) for x, y in zip(a.symbols, b.symbols) if x != y) if len(a.symbols) == len(b.symbols) else (a.symbols, b.symbols)
        return "symbols", f"a final symbol value differs: baseline {d[0]} versus candidate {d[1]}"
    return None, ""


def same_behavior(a: Observable, b: Observable) -> bool:
    return _first_difference(a, b)[0] is None


def compare(base_prog: ExecutionProgram, base_run: RunResult, cand_prog: ExecutionProgram, cand_run: RunResult) -> Equivalence:
    ob, oc = observable(base_run), observable(cand_run)
    field, why = _first_difference(ob, oc)
    rep = base_prog.texts() == cand_prog.texts()
    tr = C.trace_signature(base_run) == C.trace_signature(cand_run) and base_run.final.status == cand_run.final.status
    return Equivalence(EQUIVALENT if field is None else DIFFERENT, rep, tr, field is None, ob, oc, why, field, C.first_divergence(base_run, cand_run))


# ---------------------------------------------------------------------------------------------------- structural IR diff
@dataclass(frozen=True)
class DiffRow:
    kind: str                   # unchanged | removed | added | changed
    old_index: int | None
    new_index: int | None
    old_text: str
    new_text: str


def ir_diff(before, after) -> tuple[DiffRow, ...]:
    """Align two instruction sequences by STRUCTURE (provenance and names of unchanged operands never matter). A run of replaced instructions pairs up as `changed`."""
    a, b = tuple(before), tuple(after)
    out: list[DiffRow] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            out += [DiffRow("unchanged", i1 + k, j1 + k, a[i1 + k].text(), b[j1 + k].text()) for k in range(i2 - i1)]
        elif tag == "delete":
            out += [DiffRow("removed", k, None, a[k].text(), "") for k in range(i1, i2)]
        elif tag == "insert":
            out += [DiffRow("added", None, k, "", b[k].text()) for k in range(j1, j2)]
        else:
            n = min(i2 - i1, j2 - j1)
            out += [DiffRow("changed", i1 + k, j1 + k, a[i1 + k].text(), b[j1 + k].text()) for k in range(n)]
            out += [DiffRow("removed", k, None, a[k].text(), "") for k in range(i1 + n, i2)]
            out += [DiffRow("added", None, k, "", b[k].text()) for k in range(j1 + n, j2)]
    return tuple(out)


def diff_counts(rows) -> dict[str, int]:
    return {k: sum(1 for r in rows if r.kind == k) for k in ("unchanged", "removed", "added", "changed")}


# ---------------------------------------------------------------------------------------------------- control-flow diff
@dataclass(frozen=True)
class CFGDiff:
    removed_blocks: tuple[str, ...]
    added_blocks: tuple[str, ...]
    removed_edges: tuple[tuple[str, str, str], ...]
    added_edges: tuple[tuple[str, str, str], ...]
    changed_transfers: tuple[tuple[str, str, str], ...]     # (block key, old terminator, new terminator)
    before_blocks: int
    after_blocks: int
    before_edges: int
    after_edges: int


def _block_keys(ins, cfg: cfgm.CFG) -> dict[str, str]:
    """block id -> a key that survives renumbering: the label it starts with, else the text of its first instruction (temporaries are unique, so this identifies it)."""
    out = {}
    for b in cfg.blocks:
        first = ins[b.start]
        out[b.id] = first.a.name if first.kind == ir.LABEL and isinstance(first.a, ir.Lab) else ("ENTRY" if b.start == 0 else f"@{first.text()}")
    return out


def _terminator(ins, b) -> str:
    last = ins[b.end - 1]
    return last.text() if last.kind in ir.TERMINATORS else "(falls through)"


def cfg_diff(before: ExecutionProgram, after: ExecutionProgram) -> CFGDiff:
    ia, ib = tuple(before.instructions), tuple(after.instructions)
    ca, cb = cfgm.build_cfg(ir.IRUnit(ia)), cfgm.build_cfg(ir.IRUnit(ib))
    ka, kb = _block_keys(ia, ca), _block_keys(ib, cb) if ib else {}
    ea = {(ka[s], ka[d], k) for s, d, k in ca.edge_set()}
    eb = {(kb[s], kb[d], k) for s, d, k in cb.edge_set()}
    ta = {ka[b.id]: _terminator(ia, b) for b in ca.blocks}
    tb = {kb[b.id]: _terminator(ib, b) for b in cb.blocks}
    changed = tuple((k, ta[k], tb[k]) for k in sorted(set(ta) & set(tb)) if ta[k] != tb[k])
    return CFGDiff(tuple(sorted(set(ka.values()) - set(kb.values()))), tuple(sorted(set(kb.values()) - set(ka.values()))), tuple(sorted(ea - eb)), tuple(sorted(eb - ea)), changed,
                   len(ca.blocks), len(cb.blocks), len(ea), len(eb))


# ---------------------------------------------------------------------------------------------------- trace delta
@dataclass(frozen=True)
class TraceRow:
    kind: str                   # shared | baseline only | candidate only
    baseline: str
    candidate: str


def trace_delta(base_run: RunResult, cand_run: RunResult) -> tuple[TraceRow, ...]:
    """Align the two executions by the instruction each step executed. Shared steps are the work both versions still do; the rest is work only one version does."""
    a = [e.instruction or "(fault)" for e in base_run.events]
    b = [e.instruction or "(fault)" for e in cand_run.events]
    out: list[TraceRow] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            out += [TraceRow("shared", a[i1 + k], b[j1 + k]) for k in range(i2 - i1)]
        else:
            out += [TraceRow("baseline only", a[k], "") for k in range(i1, i2)]
            out += [TraceRow("candidate only", "", b[k]) for k in range(j1, j2)]
    return tuple(out)
