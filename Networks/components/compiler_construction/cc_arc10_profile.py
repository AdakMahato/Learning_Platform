"""Arc 10's single analysis entry point (the one function missions, visuals and the Sandbox call).

    Arc 9 program --(handoff)--> RuntimeInput --(allocator)--> canonical StorageMap --(validator)--> report --(storage replay)--> trace
                                        \\--(lifetime derivation)--> canonical LifetimeModel

`build_runtime(source, unit=None, smap=None, lifetimes=None)` judges the canonical artifacts when `smap` / `lifetimes` are None, and a LEARNER's map / lifetime
model through the identical machinery when they are given. Results are pure and cached by (source, unit, map, lifetimes); every result carries a
FINGERPRINT so a stored verification can be recognised as stale when anything it depended on has changed.

The VERIFICATION LADDER is explicit and cumulative:
    INPUT_READY -> STORAGE_MAPPED -> STORAGE_VALID -> LIFETIME_VALID -> ACCESSES_RESOLVED -> STORAGE_REPLAYED -> STORAGE_RECONCILED
`runtime_storage_ready` is NOT computed here: it is what the Forge records only after the capstone review has verified a learner's own work.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import lru_cache

from components.compiler_construction import cc_arc9_semantics as sem
from components.compiler_construction import cc_arc10_allocator as A
from components.compiler_construction import cc_arc10_handoff as H
from components.compiler_construction import cc_arc10_lifetime as L
from components.compiler_construction import cc_arc10_resolver as R
from components.compiler_construction import cc_arc10_trace as T
from components.compiler_construction import cc_arc10_validator as V
from components.compiler_construction.cc_arc10_model import (FRAME_LAYOUT_ERROR, FRAME_OWNERSHIP_ERROR, INACTIVE_ACCESS, IR_STORAGE_MISMATCH, LIFETIME_ERROR, REGION_ERROR, SHADOWING_STORAGE_ERROR,
                                                             SLOT_COLLISION, STORAGE_MAPPING_ERROR, SYMBOL_RESOLUTION_ERROR, TEMP_STORAGE_ERROR, TYPE_STORAGE_ERROR, UNINITIALIZED_ACCESS,
                                                             Access, Event, LifetimeModel, Report, StorageMap)

LADDER = ("INPUT_READY", "STORAGE_MAPPED", "STORAGE_VALID", "LIFETIME_VALID", "ACCESSES_RESOLVED", "STORAGE_REPLAYED", "STORAGE_RECONCILED")
MAPPING_CODES = {STORAGE_MAPPING_ERROR, TEMP_STORAGE_ERROR, SYMBOL_RESOLUTION_ERROR}
LAYOUT_CODES = {SLOT_COLLISION, SHADOWING_STORAGE_ERROR, FRAME_LAYOUT_ERROR, FRAME_OWNERSHIP_ERROR, REGION_ERROR, TYPE_STORAGE_ERROR}
LIFETIME_CODES = {LIFETIME_ERROR, INACTIVE_ACCESS, UNINITIALIZED_ACCESS}
IDENTITY_CODES = {IR_STORAGE_MISMATCH}
STATUS_BLOCKED, STATUS_INVALID = "BLOCKED", "INVALID"
UP_TO_DATE, STALE, UNVERIFIED = "UP TO DATE", "STALE", "UNVERIFIED"


@dataclass(frozen=True)
class Reconciliation:
    comparable: bool
    output_match: bool
    symbols_match: bool
    replay_output: tuple[str, ...]
    exec_output: tuple[str, ...]
    detail: str

    @property
    def match(self) -> bool:
        return self.comparable and self.output_match and self.symbols_match

    SCOPE = "The storage replay of this program's executed instructions produced the same ordered output and the same final value of every symbol as the Arc 9 interpreter."


@dataclass(frozen=True)
class RuntimeProgram:
    input: H.RuntimeInput
    canonical_map: StorageMap
    smap: StorageMap
    canonical_lifetimes: LifetimeModel
    lifetimes: LifetimeModel
    events: tuple[Event, ...]                       # derived (canonical) scope / lifetime events
    report: Report | None
    accesses: tuple[Access, ...]
    trace: T.StorageTrace | None
    reconciliation: Reconciliation | None
    ladder: tuple[tuple[str, bool], ...]
    status: str
    fingerprint: str
    canonical: bool

    def climbed(self) -> int:
        return sum(1 for _, ok in self.ladder if ok)


def fingerprint(source: str, unit_texts: tuple[str, ...], smap: StorageMap | None, lifetimes: LifetimeModel | None) -> str:
    h = hashlib.sha1(source.encode("utf-8"))
    for t in unit_texts:
        h.update(t.encode("utf-8"))
    for o in (smap.objects if smap else ()):
        h.update(repr((o.owner_id, o.owner_kind, o.type, o.location, o.scope_id)).encode("utf-8"))
    for i in (lifetimes.intervals if lifetimes else ()):
        h.update(repr(i).encode("utf-8"))
    return h.hexdigest()[:12]


def freshness(current: str, recorded: str | None) -> str:
    """UP TO DATE when a stored verification was computed from exactly this state; STALE when state changed since; UNVERIFIED when nothing was recorded."""
    if recorded is None:
        return UNVERIFIED
    return UP_TO_DATE if recorded == current else STALE


def _reconcile(inp: H.RuntimeInput, smap: StorageMap, trace: T.StorageTrace) -> Reconciliation:
    ex = inp.prog.execution
    exec_out = tuple(sem.value_text(v) for v in ex.output)
    if ex.status != "HALTED":
        return Reconciliation(False, False, False, trace.output, exec_out, f"the Arc 9 execution ended with {ex.status}; there is nothing to compare")
    out_ok = trace.output == exec_out and trace.fault is None
    final = dict(trace.final_values)
    sym_ok = True
    for sid, val in ex.symbols:
        o = smap.by_owner(sid)
        if o is None or final.get(o.location.text) != val:
            sym_ok = False
    detail = "matches" if out_ok and sym_ok else ("the replayed output differs from the Arc 9 output" if not out_ok else "a symbol's final value differs") + (f" ({trace.fault})" if trace.fault else "")
    return Reconciliation(True, out_ok, sym_ok, trace.output, exec_out, detail)


@lru_cache(maxsize=256)
def build_runtime(source: str, unit=None, smap: StorageMap | None = None, lifetimes: LifetimeModel | None = None) -> RuntimeProgram:
    inp = H.build_input(source, unit)
    canon = A.allocate(inp)
    canon_life, events = L.derive(inp)
    judged_map = canon if smap is None else smap
    judged_life = canon_life if lifetimes is None else lifetimes
    texts = tuple(i.text() for i in inp.unit.instructions) if inp.unit is not None else ()
    fp = fingerprint(source, texts, judged_map, judged_life)
    if not inp.ready:
        ladder = tuple((n, False) for n in LADDER)
        return RuntimeProgram(inp, canon, judged_map, canon_life, judged_life, events, None, (), None, None, ladder, STATUS_BLOCKED, fp, smap is None and lifetimes is None)
    report = V.validate(inp, judged_map, judged_life)
    accesses = R.resolve_all(inp, judged_map)
    trace = T.simulate(inp, judged_map, judged_life)
    recon = _reconcile(inp, judged_map, trace)
    codes = set(report.codes())
    ladder = [("INPUT_READY", True), ("STORAGE_MAPPED", not codes & MAPPING_CODES), ("STORAGE_VALID", not codes & LAYOUT_CODES), ("LIFETIME_VALID", not codes & LIFETIME_CODES),
              ("ACCESSES_RESOLVED", not codes & IDENTITY_CODES), ("STORAGE_REPLAYED", trace.fault is None), ("STORAGE_RECONCILED", report.valid and recon.match)]
    cum, ok = [], True
    for name, v in ladder:
        ok = ok and v
        cum.append((name, ok))
    status = STATUS_INVALID if not report.valid else [n for n, v in cum if v][-1]
    return RuntimeProgram(inp, canon, judged_map, canon_life, judged_life, events, report, accesses, trace, recon, tuple(cum), status, fp, smap is None and lifetimes is None)


def compact_summary(rt: RuntimeProgram) -> dict:
    return {"status": rt.status, "fingerprint": rt.fingerprint, "symbols": len(rt.smap.symbols()), "temps": len(rt.smap.temps()), "scopes": len(rt.input.scopes),
            "frames": len(rt.smap.frames), "valid": bool(rt.report and rt.report.valid), "reconciled": bool(rt.reconciliation and rt.reconciliation.match), "ladder": rt.climbed()}
