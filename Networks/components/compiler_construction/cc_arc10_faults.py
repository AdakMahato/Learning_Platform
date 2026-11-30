"""Deterministic storage faults (for diagnosis / repair stages and mutation tests) and the learner's repair edits. Pure functions; nothing random.

Map faults change a StorageMap; lifetime faults change a LifetimeModel; edits are the closed menu a learner repairs with.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from components.compiler_construction import cc_arc10_handoff as H
from components.compiler_construction.cc_arc10_model import (HEAP, SLOT, STACK, SYMBOL, TEMP, TEMPORARY, Interval, LifetimeModel, StorageMap, loc, parse_location)

# map faults
DUPLICATE_SLOT = "DUPLICATE_SLOT"            # owner moved onto the location of `arg`
SHARED_SHADOW = "SHARED_SHADOW"              # an inner symbol moved onto the location of the same-spelled outer symbol
MISSING_OBJECT = "MISSING_OBJECT"
WRONG_FRAME = "WRONG_FRAME"
TEMP_IN_SLOT = "TEMP_IN_SLOT"
SYMBOL_IN_TEMP = "SYMBOL_IN_TEMP"
WRONG_TYPE = "WRONG_TYPE"
WRONG_REGION = "WRONG_REGION"
WRONG_SCOPE = "WRONG_SCOPE"
RETARGET_OWNER = "RETARGET_OWNER"            # the object of `owner` claims to belong to `arg`
MAP_FAULTS = (DUPLICATE_SLOT, SHARED_SHADOW, MISSING_OBJECT, WRONG_FRAME, TEMP_IN_SLOT, SYMBOL_IN_TEMP, WRONG_TYPE, WRONG_REGION, WRONG_SCOPE, RETARGET_OWNER)
# lifetime faults
SHORTEN, EXTEND, MISSING_ACTIVATE, MISSING_DEACTIVATE, LATE_ENTER = "SHORTEN", "EXTEND", "MISSING_ACTIVATE", "MISSING_DEACTIVATE", "LATE_ENTER"
LIFE_FAULTS = (SHORTEN, EXTEND, MISSING_ACTIVATE, MISSING_DEACTIVATE, LATE_ENTER)
# edits
MOVE, SET_TYPE, SET_REGION, ADD, SET_SCOPE, SET_STEP = "MOVE", "SET_TYPE", "SET_REGION", "ADD", "SET_SCOPE", "SET_STEP"
MAP_EDITS = (MOVE, SET_TYPE, SET_REGION, SET_SCOPE, ADD)


@dataclass(frozen=True)
class MapFault:
    kind: str
    owner: str
    arg: str | None = None

    def describe(self) -> str:
        return f"{self.kind} on {self.owner}" + (f" ({self.arg})" if self.arg else "")


@dataclass(frozen=True)
class LifeFault:
    kind: str
    owner: str

    def describe(self) -> str:
        return f"{self.kind} on {self.owner}"


@dataclass(frozen=True)
class Edit:
    op: str
    owner: str
    arg: str | None = None            # MOVE/ADD: location text; SET_TYPE: type; SET_REGION: region; SET_SCOPE: scope id; SET_STEP: "field:step|never"

    def describe(self) -> str:
        return f"{self.op} {self.owner}" + (f" -> {self.arg}" if self.arg else "")


def inject_map(inp: H.RuntimeInput, smap: StorageMap, f: MapFault) -> StorageMap:
    o = smap.by_owner(f.owner)
    if o is None:
        return smap
    if f.kind == MISSING_OBJECT:
        return smap.without(f.owner)
    if f.kind in (DUPLICATE_SLOT, SHARED_SHADOW):
        other = smap.by_owner(f.arg)
        return smap.with_object(o.moved(other.location)) if other is not None else smap
    if f.kind == WRONG_FRAME:
        return smap.with_object(o.moved(loc("F1", o.location.kind, o.location.index)))
    if f.kind == TEMP_IN_SLOT:
        return smap.with_object(o.moved(loc(o.location.frame, SLOT, 50 + o.location.index)))
    if f.kind == SYMBOL_IN_TEMP:
        return smap.with_object(o.moved(loc(o.location.frame, TEMP, 50 + o.location.index)))
    if f.kind == WRONG_TYPE:
        return smap.with_object(o.retyped("bool" if o.type == "int" else "int"))
    if f.kind == WRONG_REGION:
        return smap.with_object(replace(o, location=replace(o.location, region=HEAP), rule="learner"))
    if f.kind == WRONG_SCOPE:
        other = next((s.id for s in inp.scopes if s.id != o.scope_id), o.scope_id)
        return smap.with_object(replace(o, scope_id=other, rule="learner"))
    if f.kind == RETARGET_OWNER:
        return smap.replacing(tuple(replace(x, owner_id=f.arg, object_id=f"OBJ_{f.arg}", rule="learner") if x.owner_id == f.owner else x for x in smap.objects))
    return smap


def enumerate_map_faults(inp: H.RuntimeInput, smap: StorageMap) -> list[MapFault]:
    out: list[MapFault] = []
    syms = [o for o in smap.objects if o.owner_kind == SYMBOL]
    temps = [o for o in smap.objects if o.owner_kind == TEMPORARY]
    for o in smap.objects:
        out += [MapFault(MISSING_OBJECT, o.owner_id), MapFault(WRONG_FRAME, o.owner_id), MapFault(WRONG_TYPE, o.owner_id), MapFault(WRONG_REGION, o.owner_id)]
        others = [x for x in smap.objects if x.owner_id != o.owner_id and x.owner_kind == o.owner_kind]
        if others:
            out.append(MapFault(DUPLICATE_SLOT, o.owner_id, others[0].owner_id))
            out.append(MapFault(RETARGET_OWNER, o.owner_id, others[-1].owner_id))
        if o.owner_kind == TEMPORARY:
            out.append(MapFault(TEMP_IN_SLOT, o.owner_id))
        else:
            out.append(MapFault(SYMBOL_IN_TEMP, o.owner_id))
            if len(inp.scopes) > 1:
                out.append(MapFault(WRONG_SCOPE, o.owner_id))
            outer = next((x for x in syms if x.owner_id != o.owner_id and inp.symbol(x.owner_id).name == inp.symbol(o.owner_id).name), None)
            if outer is not None:
                out.append(MapFault(SHARED_SHADOW, o.owner_id, outer.owner_id))
    return out


def inject_life(model: LifetimeModel, f: LifeFault) -> LifetimeModel:
    iv = model.of(f.owner)
    if iv is None:
        return model
    if f.kind == SHORTEN:
        a = iv.activate if iv.activate is not None else iv.enter or 0
        return model.replacing(replace(iv, exit=a + 1))
    if f.kind == EXTEND:
        return model.replacing(replace(iv, exit=model.n_steps + 1))
    if f.kind == MISSING_ACTIVATE:
        return model.replacing(replace(iv, activate=None))
    if f.kind == MISSING_DEACTIVATE:
        return model.replacing(replace(iv, exit=None))
    if f.kind == LATE_ENTER:
        return model.replacing(replace(iv, enter=(iv.activate or 0) + 1))
    return model


def enumerate_life_faults(model: LifetimeModel) -> list[LifeFault]:
    return [LifeFault(k, iv.owner) for iv in model.intervals if iv.enter is not None for k in LIFE_FAULTS]


def apply_edit(inp: H.RuntimeInput, smap: StorageMap, e: Edit) -> StorageMap:
    o = smap.by_owner(e.owner)
    if e.op == ADD:
        sym, tmp = inp.symbol(e.owner), inp.temp(e.owner)
        if o is not None or (sym is None and tmp is None) or e.arg is None:
            return smap
        from components.compiler_construction.cc_arc10_model import StorageObject
        return smap.with_object(StorageObject(f"OBJ_{e.owner}", SYMBOL if sym else TEMPORARY, e.owner, (sym or tmp).type, parse_location(e.arg), sym.scope_id if sym else None, None, None, "learner"))
    if o is None:
        return smap
    if e.op == MOVE:
        return smap.with_object(o.moved(parse_location(e.arg)))
    if e.op == SET_TYPE:
        return smap.with_object(o.retyped(e.arg))
    if e.op == SET_REGION:
        return smap.with_object(replace(o, location=replace(o.location, region=e.arg), rule="learner"))
    if e.op == SET_SCOPE:
        return smap.with_object(replace(o, scope_id=e.arg, rule="learner"))
    return smap


def apply_life_edit(model: LifetimeModel, e: Edit) -> LifetimeModel:
    """SET_STEP owner 'enter|activate|exit:<step>' or '...:never'."""
    iv = model.of(e.owner)
    if iv is None or e.op != SET_STEP or e.arg is None:
        return model
    field_, _, step = e.arg.partition(":")
    value = None if step == "never" else int(step)
    return model.replacing(replace(iv, **{field_: value}))
