"""The storage-effect trace: replay the executed instruction sequence against a STORAGE MAP and a LIFETIME MODEL.

Values are stored BY LOCATION, so a faulty layout shows its real consequence (two objects in one location overwrite each other). Control flow is the
executed sequence from Arc 9's bounded interpreter; this module does not decide branches. Every access is checked against the lifetime model:

    READ  needs ACTIVE (initialized);  WRITE needs ALLOCATED or ACTIVE;  before allocation -> LIFETIME_ERROR; after exit -> INACTIVE_ACCESS.

This is not a machine: Arc 11 owns execution. Arc 10 only follows the storage effects.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_semantics as sem
from components.compiler_construction import cc_arc10_handoff as H
from components.compiler_construction import cc_arc10_resolver as R
from components.compiler_construction.cc_arc10_model import (ACTIVE, ALLOCATED_UNINITIALIZED, INACTIVE, INACTIVE_ACCESS, LIFETIME_ERROR, UNALLOCATED, UNINITIALIZED_ACCESS,
                                                             Access, Issue, LifetimeModel, StorageMap, state_at, SYMBOL_RESOLUTION_ERROR, TEMP_STORAGE_ERROR)


@dataclass(frozen=True)
class StepRecord:
    step: int
    pc: int
    text: str
    access: Access
    effect: tuple[str, object, object] | None     # (location, value before, value after) when the step stored a value
    loaded: object = None                          # value a READ delivered
    issues: tuple[Issue, ...] = ()


@dataclass(frozen=True)
class StorageTrace:
    records: tuple[StepRecord, ...]
    output: tuple[str, ...]
    final_values: tuple[tuple[str, object], ...]   # location -> value after the replay
    issues: tuple[Issue, ...]
    fault: str | None = None


def _check(state: str, role: str, owner: str, step: int, what: str) -> Issue | None:
    if state == UNALLOCATED:
        return Issue(LIFETIME_ERROR, owner, f"step {step}: {what} touches storage that has not been allocated yet", step)
    if state == INACTIVE:
        return Issue(INACTIVE_ACCESS, owner, f"step {step}: {what} touches storage whose lifetime has ended", step)
    if state == ALLOCATED_UNINITIALIZED and role == "load":
        return Issue(UNINITIALIZED_ACCESS, owner, f"step {step}: {what} reads storage that was allocated but never initialized", step)
    return None


def simulate(inp: H.RuntimeInput, smap: StorageMap, lifetimes: LifetimeModel) -> StorageTrace:
    if not inp.ready:
        return StorageTrace((), (), (), ())
    store: dict[str, object] = {}
    records: list[StepRecord] = []
    out: list[str] = []
    issues: list[Issue] = []
    seen: set[tuple[str, str]] = set()
    fault = None

    def note(issue: Issue | None, local: list) -> None:
        if issue is not None:
            local.append(issue)
            if (issue.code, issue.owner or "") not in seen:
                seen.add((issue.code, issue.owner or ""))
                issues.append(issue)

    for k, pc in enumerate(inp.pcs):
        ins = inp.unit.instructions[pc]
        acc = R.resolve(inp, smap, pc)
        local: list[Issue] = []
        effect = None
        loaded = None
        try:
            if ins.kind in (ir.READ, ir.WRITE):
                if acc.symbol_location is None:
                    note(Issue(SYMBOL_RESOLUTION_ERROR, acc.symbol, f"step {k}: `{ins.text()}` names {acc.symbol}, which has no storage object", k), local)
                    fault = fault or "SYMBOL_RESOLUTION_ERROR"
                    records.append(StepRecord(k, pc, ins.text(), acc, None, None, tuple(local)))
                    break
                role = acc.direction
                note(_check(state_at(lifetimes.of(acc.symbol), k), role, acc.symbol, k, f"`{ins.text()}`"), local)
            for name in ([u.name for u in ins.uses() if isinstance(u, ir.Temp)] + ([ins.dest.name] if ins.dest is not None else [])):
                if smap.by_owner(name) is None:
                    note(Issue(TEMP_STORAGE_ERROR, name, f"step {k}: `{ins.text()}` uses {name}, which has no temporary cell", k), local)
                    fault = fault or "TEMP_STORAGE_ERROR"
                    raise KeyError(name)

            def tval(op):
                return store.get(smap.by_owner(op.name).location.text)

            def put_temp(op, v):
                store[smap.by_owner(op.name).location.text] = v

            if ins.kind == ir.CONST:
                put_temp(ins.dest, ins.a.value)
            elif ins.kind == ir.READ:
                loaded = store.get(acc.symbol_location)
                put_temp(ins.dest, loaded)
            elif ins.kind == ir.WRITE:
                before = store.get(acc.symbol_location)
                v = tval(ins.b)
                store[acc.symbol_location] = v
                effect = (acc.symbol_location, before, v)
            elif ins.kind == ir.BIN:
                a, b = tval(ins.a), tval(ins.b)
                if a is None or b is None:
                    raise sem.RuntimeFault("UNINITIALIZED_VALUE", "an operand cell holds no value")
                put_temp(ins.dest, sem.apply_binary(ins.op, a, b))
            elif ins.kind == ir.UN:
                a = tval(ins.a)
                if a is None:
                    raise sem.RuntimeFault("UNINITIALIZED_VALUE", "an operand cell holds no value")
                put_temp(ins.dest, sem.apply_unary(ins.op, a))
            elif ins.kind == ir.PRINT:
                out.append(sem.value_text(tval(ins.a)))
        except sem.RuntimeFault as e:
            fault = fault or e.code
            records.append(StepRecord(k, pc, ins.text(), acc, effect, loaded, tuple(local)))
            break
        except KeyError:
            records.append(StepRecord(k, pc, ins.text(), acc, effect, loaded, tuple(local)))
            break
        records.append(StepRecord(k, pc, ins.text(), acc, effect, loaded, tuple(local)))
    return StorageTrace(tuple(records), tuple(out), tuple(sorted(store.items())), tuple(issues), fault)


def states_at(inp: H.RuntimeInput, smap: StorageMap, lifetimes: LifetimeModel, step: int) -> dict[str, str]:
    """owner id -> storage state while step `step` executes (for every storage object of the map)."""
    return {o.owner_id: state_at(lifetimes.of(o.owner_id), step) for o in smap.objects}


def values_before(trace: StorageTrace, step: int) -> dict[str, object]:
    """Value of every written location just BEFORE step `step` executes (replayed from the trace's effects; temporaries excluded)."""
    vals: dict[str, object] = {}
    for r in trace.records:
        if r.step >= step:
            break
        if r.effect is not None:
            vals[r.effect[0]] = r.effect[2]
    return vals
