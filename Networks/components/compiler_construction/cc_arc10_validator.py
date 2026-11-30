"""The ONE storage validator: explicit issue codes (see cc_arc10_model.INVARIANTS), never one generic "memory error".

Static checks on the map (ownership, type, kind, frame, region, collisions, shadowing identity), the IR-storage identity check (Arc 7/8 binding = Arc 9
operand = Arc 10 owner), a comparison of the supplied lifetime model with the model derived from the executed scopes, and the access checks of the
storage replay under the supplied lifetime model.

Conservative Arc 10 rule: ONE storage object per location. Two objects in one location are a collision even if their lifetimes do not overlap: sharing a
cell between non-overlapping lifetimes is slot reuse, which depends on liveness analysis and is deferred to a later arc.
"""

from __future__ import annotations

from collections import defaultdict

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc10_handoff as H
from components.compiler_construction import cc_arc10_lifetime as L
from components.compiler_construction import cc_arc10_trace as T
from components.compiler_construction.cc_arc10_model import (FRAME_LAYOUT_ERROR, FRAME_OWNERSHIP_ERROR, IR_STORAGE_MISMATCH, LIFETIME_ERROR, REGION_ERROR, ROOT_FRAME,
                                                             SHADOWING_STORAGE_ERROR, SLOT, SLOT_COLLISION, STORAGE_MAPPING_ERROR, SYMBOL, SYMBOL_RESOLUTION_ERROR, TEMP, TEMP_STORAGE_ERROR,
                                                             TEMPORARY, TYPE_STORAGE_ERROR, V1_REGIONS, Issue, LifetimeModel, Report, StorageMap)


def validate(inp: H.RuntimeInput, smap: StorageMap, lifetimes: LifetimeModel | None = None) -> Report:
    """Judge a storage map (and optionally a lifetime model) against the input program. `lifetimes=None` means the derived (canonical) model."""
    if not inp.ready:
        return Report("BLOCKED", ())
    issues: list[Issue] = []
    derived, _ = L.derive(inp)
    lifetimes = lifetimes if lifetimes is not None else derived
    sym_ids = {s.sid for s in inp.symbols}
    temp_names = {t.name for t in inp.temps}
    counts: dict[str, int] = defaultdict(int)
    for o in smap.objects:
        counts[o.owner_id] += 1
    # ---- ownership
    for s in inp.symbols:
        if counts[s.sid] == 0:
            issues.append(Issue(STORAGE_MAPPING_ERROR, s.sid, f"symbol {s.sid} (`{s.name}`) has no storage object"))
    for t in inp.temps:
        if counts[t.name] == 0:
            issues.append(Issue(TEMP_STORAGE_ERROR, t.name, f"temporary {t.name} has no temporary cell"))
    for owner, n in counts.items():
        if n > 1:
            issues.append(Issue(STORAGE_MAPPING_ERROR, owner, f"{owner} has {n} storage objects; an entity has exactly one"))
        if owner not in sym_ids and owner not in temp_names:
            issues.append(Issue(STORAGE_MAPPING_ERROR, owner, f"{owner} is neither a semantic symbol nor a temporary of this program"))
    names = {s.sid: s.name for s in inp.symbols}
    for o in smap.objects:
        sym = inp.symbol(o.owner_id)
        tmp = inp.temp(o.owner_id)
        if o.owner_kind == SYMBOL and sym is None or o.owner_kind == TEMPORARY and tmp is None:
            if o.owner_id in sym_ids | temp_names:
                issues.append(Issue(STORAGE_MAPPING_ERROR, o.owner_id, f"{o.owner_id} is recorded as a {o.owner_kind.lower()}, which it is not"))
            continue
        # ---- location well-formedness, frame, region
        lc = o.location
        if lc.kind not in (SLOT, TEMP) or not isinstance(lc.index, int) or lc.index < 0:
            issues.append(Issue(FRAME_LAYOUT_ERROR, o.owner_id, f"{o.owner_id}: {lc.text} is not a well-formed cell"))
        if o.owner_kind == SYMBOL and lc.kind != SLOT:
            issues.append(Issue(FRAME_LAYOUT_ERROR, o.owner_id, f"symbol {o.owner_id} was placed in a temporary cell ({lc.text})"))
        if o.owner_kind == TEMPORARY and lc.kind != TEMP:
            issues.append(Issue(TEMP_STORAGE_ERROR, o.owner_id, f"temporary {o.owner_id} was placed in a source-variable slot ({lc.text})"))
        if lc.frame not in smap.frames or lc.frame != ROOT_FRAME:
            issues.append(Issue(FRAME_OWNERSHIP_ERROR, o.owner_id, f"{o.owner_id} belongs to frame {lc.frame}, which does not exist in this program"))
        if lc.region not in V1_REGIONS:
            issues.append(Issue(REGION_ERROR, o.owner_id, f"{o.owner_id} was placed in the {lc.region} region; ForgeLang V1 storage lives in the program frame"))
        # ---- type and scope
        want_type = sym.type if sym is not None else tmp.type
        if o.type != want_type:
            issues.append(Issue(TYPE_STORAGE_ERROR, o.owner_id, f"{o.owner_id} is a {want_type}, but its storage object says {o.type}"))
        if sym is not None and o.scope_id != sym.scope_id:
            code = SHADOWING_STORAGE_ERROR if sum(1 for s in inp.symbols if s.name == sym.name) > 1 else STORAGE_MAPPING_ERROR
            issues.append(Issue(code, o.owner_id, f"{o.owner_id} is recorded in scope {o.scope_id}, but it was declared in {sym.scope_id}"))
    # ---- collisions
    at: dict[tuple, list] = defaultdict(list)
    for o in smap.objects:
        at[(o.location.region, o.location.frame, o.location.kind, o.location.index)].append(o)
    for key, group in at.items():
        if len(group) > 1:
            syms = [inp.symbol(o.owner_id) for o in group if inp.symbol(o.owner_id) is not None]
            same_name = any(a.name == b.name and a.sid != b.sid for a in syms for b in syms)
            who = ", ".join(o.owner_id for o in group)
            issues.append(Issue(SHADOWING_STORAGE_ERROR if same_name else SLOT_COLLISION, group[0].owner_id,
                                f"{who} share the location {group[0].location.text}" + ("; they are different symbols with the same spelling" if same_name else "")))
    # ---- IR identity: frozen Arc 7/8 binding = Arc 9 operand = Arc 10 owner
    for n, ins in enumerate(inp.unit.instructions):
        if ins.kind not in (ir.READ, ir.WRITE):
            continue
        sid = ins.a.sid
        if sid not in sym_ids:
            issues.append(Issue(SYMBOL_RESOLUTION_ERROR, sid, f"instruction {n} `{ins.text()}` names {sid}, which is not a declared symbol"))
            continue
        if ins.prov is not None:
            bound = inp.binding(ins.prov.source_node_id) if ins.prov.source_node_id else None
            if (bound is not None and bound != sid) or (ins.prov.symbol_id is not None and ins.prov.symbol_id != sid):
                issues.append(Issue(IR_STORAGE_MISMATCH, sid, f"instruction {n} `{ins.text()}` names {sid}, but the semantic analysis bound this occurrence to {bound or ins.prov.symbol_id}"))
    # ---- lifetimes: compare with the derived model, then replay the accesses under the supplied model
    for d in derived.intervals:
        got = lifetimes.of(d.owner)
        if got is None:
            issues.append(Issue(LIFETIME_ERROR, d.owner, f"{d.owner} has no lifetime"))
        elif (got.enter, got.activate, got.exit) != (d.enter, d.activate, d.exit):
            what = "ends too early" if (got.exit is not None and d.exit is not None and got.exit < d.exit) else "never ends" if got.exit is None and d.exit is not None else \
                   "ends too late" if (got.exit is not None and d.exit is not None and got.exit > d.exit) else "begins or is initialized at the wrong time"
            issues.append(Issue(LIFETIME_ERROR, d.owner, f"the lifetime of {d.owner} {what}"))
    trace = T.simulate(inp, smap, lifetimes)
    issues += list(trace.issues)
    return Report("VALID" if not issues else "INVALID", tuple(issues))
