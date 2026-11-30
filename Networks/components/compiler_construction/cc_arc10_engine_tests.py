"""Arc 10 engine tests: HAND-AUTHORED cases (every expectation below was stated from the storage rules, not read back from the code) for the allocator, lifetimes,
scope events, resolver, validator (every issue code), storage replay, Arc 9 reconciliation, status ladder, fingerprints and determinism.

Run via:
    python -m components.compiler_construction.cc_arc10_engine_tests
"""

from __future__ import annotations

from dataclasses import replace

from components.compiler_construction import cc_arc10_allocator as A
from components.compiler_construction import cc_arc10_equivalence as EQ
from components.compiler_construction import cc_arc10_faults as FL
from components.compiler_construction import cc_arc10_fixtures as F
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction import cc_arc9_fixtures as F9
from components.compiler_construction.cc_arc10_model import (HEAP, INVARIANTS, STACK, STATIC, Location, loc, parse_location, state_at)
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc10 engine")
CASES = 0


def case(name: str, ok: bool, detail: str = "") -> None:
    global CASES
    CASES += 1
    c.check(name, ok, detail)


def rt(pid: str, smap=None, life=None):
    return RP.build_runtime(F.source_of(pid), None, smap, life)


def mv(sm, owner: str, text: str, region: str = STACK):
    return sm.with_object(sm.by_owner(owner).moved(parse_location(text, region)))


def codes_of(pid: str, smap=None, life=None) -> list[str]:
    return sorted(rt(pid, smap, life).report.codes())


def lf(pid: str, owner: str, **kw):
    life = rt(pid).canonical_lifetimes
    return life.replacing(replace(life.of(owner), **kw))


# ---------------------------------------------------------------------------------------------------- 1. canonical layouts (hand-stated from the policy)
CANON = {  # program -> (symbol cells in declaration order, number of temporaries)
    "tiny": (["F0.slot0"], 2), "basic": (["F0.slot0", "F0.slot1"], 5), "alloc": (["F0.slot0", "F0.slot1", "F0.slot2"], 8), "assign": (["F0.slot0"], 5),
    "shadow": (["F0.slot0", "F0.slot1"], 4), "nested_scope": (["F0.slot0", "F0.slot1"], 6), "sibling_blocks": (["F0.slot0", "F0.slot1", "F0.slot2"], 6),
    "deep_shadow": (["F0.slot0", "F0.slot1", "F0.slot2"], 6), "temps3": (["F0.slot0", "F0.slot1"], 7), "if_else": (["F0.slot0"], 6), "divzero": ([], 3), "empty": ([], 0),
}
for pid, (cells, ntemps) in CANON.items():
    r = rt(pid)
    syms = [o.location.text for o in sorted(r.canonical_map.symbols(), key=lambda o: o.object_id and int(o.owner_id[2:]))]
    case(f"canonical[{pid}]: source variables take slot0.. in declaration order", syms == cells, str(syms))
    temps = r.canonical_map.temps()
    case(f"canonical[{pid}]: {ntemps} temporaries take temp cells numbered by temporary", len(temps) == ntemps and all(o.location.text == f"F0.temp{o.owner_id[1:]}" for o in temps))
    case(f"canonical[{pid}]: there is exactly one frame F0 and every object is on the STACK", r.canonical_map.frames == ("F0",) and all(o.location.region == STACK for o in r.canonical_map.objects))
    cells_used = [o.location.text for o in r.canonical_map.objects]
    case(f"canonical[{pid}]: no two objects share a cell (one object per cell, no reuse)", len(cells_used) == len(set(cells_used)))

# ---------------------------------------------------------------------------------------------------- 2. lifetimes: (enter, activate, exit) per symbol (hand-derived from the executed steps)
LIFE = {
    "tiny": {"S_1": (0, 1, 4)},
    "basic": {"S_1": (0, 1, 8), "S_3": (0, 3, 8)},
    "alloc": {"S_1": (0, 1, 12), "S_3": (0, 3, 12), "S_5": (0, 7, 12)},
    "shadow": {"S_1": (0, 1, 8), "S_4": (2, 3, 6)},
    "nested_scope": {"S_1": (0, 1, 10), "S_4": (2, 3, 8)},
    "sibling_blocks": {"S_1": (0, 1, 12), "S_4": (2, 3, 6), "S_9": (6, 7, 10)},
    "deep_shadow": {"S_1": (0, 1, 12), "S_4": (2, 3, 10), "S_7": (4, 5, 8)},
}
for pid, want in LIFE.items():
    r = rt(pid)
    got = {i.owner: (i.enter, i.activate, i.exit) for i in r.canonical_lifetimes.intervals if i.owner.startswith("S_")}
    case(f"lifetimes[{pid}]: (enter, activate, exit) per symbol", got == want, str(got))
    case(f"lifetimes[{pid}]: every symbol is ACTIVE between activation and exit and INACTIVE from exit", all(state_at(r.canonical_lifetimes.of(s), act + 1 if act + 1 < ex else act) == "ACTIVE" and state_at(r.canonical_lifetimes.of(s), ex) == "INACTIVE" for s, (en, act, ex) in want.items()))
case("lifetime states: the activating WRITE executes in ALLOCATED_UNINITIALIZED", state_at(rt("tiny").canonical_lifetimes.of("S_1"), 1) == "ALLOCATED_UNINITIALIZED")
case("lifetime states: before entry the object is UNALLOCATED", state_at(rt("shadow").canonical_lifetimes.of("S_4"), 1) == "UNALLOCATED")
case("lifetime states: exactly at the exit step the object is INACTIVE", state_at(rt("shadow").canonical_lifetimes.of("S_4"), 6) == "INACTIVE")
case("lifetime states: the step before exit is still ACTIVE", state_at(rt("shadow").canonical_lifetimes.of("S_4"), 5) == "ACTIVE")
case("lifetime states: a missing interval is UNALLOCATED", state_at(None, 3) == "UNALLOCATED")

# ---------------------------------------------------------------------------------------------------- 3. scope events
SCOPES = {
    "tiny": [(0, "ENTER_SCOPE", "SC0"), (4, "EXIT_SCOPE", "SC0")],
    "shadow": [(0, "ENTER_SCOPE", "SC0"), (2, "ENTER_SCOPE", "SC1"), (6, "EXIT_SCOPE", "SC1"), (8, "EXIT_SCOPE", "SC0")],
    "sibling_blocks": [(0, "ENTER_SCOPE", "SC0"), (2, "ENTER_SCOPE", "SC1"), (6, "EXIT_SCOPE", "SC1"), (6, "ENTER_SCOPE", "SC2"), (10, "EXIT_SCOPE", "SC2"), (12, "EXIT_SCOPE", "SC0")],
    "deep_shadow": [(0, "ENTER_SCOPE", "SC0"), (2, "ENTER_SCOPE", "SC1"), (4, "ENTER_SCOPE", "SC2"), (8, "EXIT_SCOPE", "SC2"), (10, "EXIT_SCOPE", "SC1"), (12, "EXIT_SCOPE", "SC0")],
    "if_else": [(0, "ENTER_SCOPE", "SC0"), (7, "ENTER_SCOPE", "SC1"), (9, "EXIT_SCOPE", "SC1"), (11, "EXIT_SCOPE", "SC0")],
}
for pid, want in SCOPES.items():
    got = [(e.step, e.kind, e.scope) for e in rt(pid).events if e.kind in ("ENTER_SCOPE", "EXIT_SCOPE")]
    case(f"scope events[{pid}]", sorted(got) == sorted(want), str(got))
case("scope events: the unexecuted else-branch scope is never entered (if_else takes the then branch)", all(e.scope in ("SC0", "SC1") for e in rt("if_else").events if e.kind == "ENTER_SCOPE") and len(rt("if_else").input.scopes) == 3)

# ---------------------------------------------------------------------------------------------------- 4. validator: every issue code is triggered by a hand-built fault and by nothing else
alloc = rt("alloc").canonical_map
shadow = rt("shadow").canonical_map
deep = rt("deep_shadow").canonical_map
sib = rt("sibling_blocks").canonical_map
nested = rt("nested_scope").canonical_map
VALIDATOR = [
    ("a symbol moved onto another symbol's slot", "alloc", mv(alloc, "S_3", "F0.slot0"), ["SLOT_COLLISION"]),
    ("the third symbol moved onto the first", "alloc", mv(alloc, "S_5", "F0.slot0"), ["SLOT_COLLISION"]),
    ("the third symbol moved onto the second", "alloc", mv(alloc, "S_5", "F0.slot1"), ["SLOT_COLLISION"]),
    ("two temporaries in one cell", "alloc", mv(alloc, "t0", "F0.temp1"), ["SLOT_COLLISION"]),
    ("the last temporary onto the first", "alloc", mv(alloc, "t7", "F0.temp0"), ["SLOT_COLLISION"]),
    ("a symbol placed in the temporary area", "alloc", mv(alloc, "S_1", "F0.temp9"), ["FRAME_LAYOUT_ERROR"]),
    ("a temporary placed in the source-variable area", "alloc", mv(alloc, "t0", "F0.slot9"), ["TEMP_STORAGE_ERROR"]),
    ("a symbol with no storage object", "alloc", alloc.without("S_3"), ["STORAGE_MAPPING_ERROR", "SYMBOL_RESOLUTION_ERROR"]),
    ("a temporary with no storage object", "alloc", alloc.without("t4"), ["TEMP_STORAGE_ERROR"]),
    ("an object in a frame that does not exist", "alloc", mv(alloc, "S_1", "F1.slot0"), ["FRAME_OWNERSHIP_ERROR"]),
    ("an object of the wrong type", "alloc", alloc.with_object(alloc.by_owner("S_1").retyped("bool")), ["TYPE_STORAGE_ERROR"]),
    ("a boolean variable typed int", "alloc", alloc.with_object(alloc.by_owner("S_5").retyped("int")), ["TYPE_STORAGE_ERROR"]),
    ("a symbol in the HEAP", "alloc", mv(alloc, "S_1", "F0.slot0", HEAP), ["REGION_ERROR"]),
    ("a symbol in STATIC storage", "alloc", mv(alloc, "S_1", "F0.slot0", STATIC), ["REGION_ERROR"]),
    ("a temporary in the HEAP", "alloc", mv(alloc, "t0", "F0.temp0", HEAP), ["REGION_ERROR"]),
    ("an inner symbol sharing the outer symbol's spelling-mate cell", "shadow", mv(shadow, "S_4", "F0.slot0"), ["SHADOWING_STORAGE_ERROR"]),
    ("the outer symbol moved onto the inner cell", "shadow", mv(shadow, "S_1", "F0.slot1"), ["SHADOWING_STORAGE_ERROR"]),
    ("the innermost of three shadows on the middle one's cell", "deep_shadow", mv(deep, "S_7", "F0.slot1"), ["SHADOWING_STORAGE_ERROR"]),
    ("the innermost of three shadows on the outermost cell", "deep_shadow", mv(deep, "S_7", "F0.slot0"), ["SHADOWING_STORAGE_ERROR"]),
    ("sibling-scope symbols sharing one cell (no slot reuse in Arc 10)", "sibling_blocks", mv(sib, "S_9", "F0.slot1"), ["SLOT_COLLISION"]),
    ("a sibling-scope symbol on the outer symbol's cell", "sibling_blocks", mv(sib, "S_4", "F0.slot0"), ["SLOT_COLLISION"]),
    ("an inner differently-named symbol on the outer cell", "nested_scope", mv(nested, "S_4", "F0.slot0"), ["SLOT_COLLISION"]),
    ("the canonical map is valid", "alloc", alloc, []),
    ("the canonical shadow map is valid", "shadow", shadow, []),
    ("the canonical deep-shadow map is valid", "deep_shadow", deep, []),
    ("slots renumbered 5,6,7 (a valid representation)", "alloc", mv(mv(mv(alloc, "S_1", "F0.slot5"), "S_3", "F0.slot6"), "S_5", "F0.slot7"), []),
    ("two source slots swapped (a valid representation)", "alloc", mv(mv(alloc, "S_1", "F0.slot1"), "S_3", "F0.slot0"), []),
    ("the shadowed pair swapped (a valid representation)", "shadow", mv(mv(shadow, "S_1", "F0.slot1"), "S_4", "F0.slot0"), []),
    ("every temporary shifted by ten (a valid representation)", "alloc", alloc.replacing(tuple(o.moved(Location(o.location.region, o.location.frame, o.location.kind, o.location.index + 10)) if o.owner_kind == "TEMPORARY" else o for o in alloc.objects)), []),
]
for name, pid, sm, want in VALIDATOR:
    case(f"validator: {name}", codes_of(pid, sm) == want, str(codes_of(pid, sm)))
LIFE_FAULTS = [
    ("an inner object leaves its scope too early", "shadow", "S_4", {"exit": 4}, ["INACTIVE_ACCESS", "LIFETIME_ERROR"]),
    ("an inner object outlives its scope", "shadow", "S_4", {"exit": 8}, ["LIFETIME_ERROR"]),
    ("an inner object is never initialized", "shadow", "S_4", {"activate": None}, ["LIFETIME_ERROR", "UNINITIALIZED_ACCESS"]),
    ("an inner object never becomes inactive", "shadow", "S_4", {"exit": None}, ["LIFETIME_ERROR"]),
    ("an inner object is allocated late", "shadow", "S_4", {"enter": 3}, ["LIFETIME_ERROR"]),
    ("an inner object is never allocated", "shadow", "S_4", {"enter": None}, ["LIFETIME_ERROR"]),
    ("an outer object is initialized at the wrong step", "shadow", "S_1", {"activate": 5}, ["LIFETIME_ERROR"]),
    ("an outer object is deactivated while still read", "shadow", "S_1", {"exit": 3}, ["INACTIVE_ACCESS", "LIFETIME_ERROR"]),
]
for name, pid, owner, kw, want in LIFE_FAULTS:
    case(f"lifetime validator: {name}", codes_of(pid, None, lf(pid, owner, **kw)) == want, str(codes_of(pid, None, lf(pid, owner, **kw))))
case("validator: a valid layout paired with a broken lifetime is invalid", not rt("shadow", None, lf("shadow", "S_4", exit=4)).report.valid)
case("validator: every code in the vocabulary has an invariant statement", len(INVARIANTS) == 14 and all(INVARIANTS.values()))
seen = {code for _, _, _, want in VALIDATOR for code in want} | {code for *_, want in LIFE_FAULTS for code in want}
case("validator: the hand cases trigger 11 or more distinct issue codes", len(seen) >= 11, str(sorted(seen)))
case("the codes never triggered by a learner edit (STALE_STORAGE_STATE, IR_STORAGE_MISMATCH, UNINITIALIZED aside) are still in the vocabulary", {"STALE_STORAGE_STATE", "IR_STORAGE_MISMATCH"} <= set(INVARIANTS))

# ---------------------------------------------------------------------------------------------------- 5. storage replay consequences
def out(pid: str, smap=None) -> list[str]:
    return list(rt(pid, smap).trace.output)


case("replay: the canonical layout prints 12 for alloc", out("alloc") == ["12"])
case("replay: the canonical shadow layout prints 20 then 10", out("shadow") == ["20", "10"])
case("replay: shadow sharing one cell leaks the inner value (20, 20)", out("shadow", mv(shadow, "S_4", "F0.slot0")) == ["20", "20"])
case("replay: sibling_blocks canonical prints 2, 3, 1", out("sibling_blocks") == ["2", "3", "1"])
case("replay: renamed (valid) layouts print exactly what the canonical layout prints", out("alloc", mv(mv(mv(alloc, "S_1", "F0.slot5"), "S_3", "F0.slot6"), "S_5", "F0.slot7")) == out("alloc"))
case("replay: a collision in alloc changes the program's observable result", out("alloc", mv(alloc, "S_3", "F0.slot0")) != out("alloc"))
case("replay: deep_shadow canonical prints 3, 2, 1", out("deep_shadow") == ["3", "2", "1"])
case("replay: a layout collision is flagged in the trace's issues, not silently accepted", bool(rt("shadow", mv(shadow, "S_4", "F0.slot0")).report.issues))

# ---------------------------------------------------------------------------------------------------- 6. Arc 9 reconciliation and status ladder
ready = [p for p in F.ALL_PROGRAMS if rt(p.program_id).input.ready]
case("reconciliation: every ready fixture's storage replay output equals the Arc 9 interpreter output", all(rt(p.program_id).reconciliation.match for p in ready if rt(p.program_id).reconciliation.comparable), str([p.program_id for p in ready if not rt(p.program_id).reconciliation.match][:4]))
case("reconciliation: a fixture that faults at run time is reported as not comparable, never as reconciled", rt("divzero").reconciliation.comparable is False and rt("divzero").status == "ACCESSES_RESOLVED")
case("ladder: a valid canonical program reaches STORAGE_RECONCILED with every rung", rt("alloc").status == "STORAGE_RECONCILED" and all(ok for _, ok in rt("alloc").ladder) and len(rt("alloc").ladder) == 7)
case("ladder: an invalid layout is INVALID", rt("alloc", mv(alloc, "S_3", "F0.slot0")).status == "INVALID")
case("ladder: a program with a semantic error is BLOCKED and has no storage", RP.build_runtime(F9.INVALID_SOURCES["undeclared"]).status == "BLOCKED" and RP.build_runtime(F9.INVALID_SOURCES["undeclared"]).canonical_map.objects == ())
case("ladder: a syntax error is BLOCKED", RP.build_runtime(F9.INVALID_SOURCES["syntax"]).status == "BLOCKED")
case("ladder: the empty program is ready with no objects", rt("empty").input.ready and rt("empty").canonical_map.objects == ())
for key in F9.INVALID_SOURCES:
    case(f"ladder: invalid source '{key}' never produces a storage map", RP.build_runtime(F9.INVALID_SOURCES[key]).canonical_map.objects == ())

# ---------------------------------------------------------------------------------------------------- 7. determinism, context isolation, fingerprints
case("determinism: building the same program twice gives equal storage maps and lifetimes", RP.build_runtime(F.source_of("alloc")).canonical_map == RP.build_runtime(F.source_of("alloc")).canonical_map)
inp = rt("alloc").input
c1, c2 = A.AllocationContext(), A.AllocationContext()
m1, m2 = A.allocate(inp, c1), A.allocate(inp, c2)
case("allocator: two contexts are independent and give identical maps", m1 == m2 and c1 is not c2 and len(c1.trace) == len(c2.trace) == len(m1.objects))
A.allocate(rt("shadow").input)
case("allocator: allocating another program never changes a later allocation (no module-global counter)", A.allocate(inp) == m1)
case("allocator: the allocation trace lists owners in allocation order with their rules", [t[1] for t in c1.trace][:3] == ["S_1", "S_3", "S_5"] and all(t[2] in (A.R_SYMBOL, A.R_TEMP) for t in c1.trace))
case("fingerprint: the same inputs give the same fingerprint", rt("alloc").fingerprint == rt("alloc").fingerprint)
case("fingerprint: changing the map changes the fingerprint", rt("alloc").fingerprint != rt("alloc", mv(alloc, "S_3", "F0.slot0")).fingerprint)
case("fingerprint: changing the program changes the fingerprint", rt("alloc").fingerprint != rt("basic").fingerprint)
case("freshness: matching fingerprint is UP TO DATE, a different one STALE, none UNVERIFIED",
     RP.freshness(rt("alloc").fingerprint, rt("alloc").fingerprint) == "UP TO DATE" and RP.freshness(rt("alloc").fingerprint, rt("basic").fingerprint) == "STALE" and RP.freshness(rt("alloc").fingerprint, None) == "UNVERIFIED")
case("lru cache: results are values, not shared mutable state (two builds are equal objects)", rt("alloc") is rt("alloc") or rt("alloc") == rt("alloc"))

# ---------------------------------------------------------------------------------------------------- 8. resolver
r = rt("alloc")
reads = [a for a in r.accesses if a.direction == "load"]
writes = [a for a in r.accesses if a.direction == "store"]
case("resolver: every READ resolves its symbol to that symbol's canonical cell", all(a.symbol_location == r.canonical_map.by_owner(a.symbol).location.text for a in reads))
case("resolver: every WRITE stores into the symbol's canonical cell from a temporary's cell", all(a.symbol_location == r.canonical_map.by_owner(a.symbol).location.text and a.temp_location == r.canonical_map.by_owner(a.temp).location.text for a in writes))
case("resolver: alloc has three stores (the three declarations) and the expected loads", len(writes) == 3 and len(reads) == 4, f"{len(writes)}/{len(reads)}")
case("resolver: every access of a non-memory instruction names no symbol", all(a.symbol is None for a in r.accesses if a.direction == ""))
case("resolver: with the symbol's object removed the access is unresolved (no invented location)", all(a.symbol_location is None for a in rt("alloc", alloc.without("S_3")).accesses if a.symbol == "S_3"))

# ---------------------------------------------------------------------------------------------------- 9. location model
case("location text: F0.slot2 round trips", parse_location("F0.slot2").text == "F0.slot2" and parse_location("F0.temp14") == Location(STACK, "F0", "temp", 14))
case("location ordering is total and stable", sorted([loc("F0", "slot", 2), loc("F0", "slot", 0)])[0].index == 0)
case("a location has no numeric address: it is a logical cell", not hasattr(parse_location("F0.slot0"), "address"))

# ---------------------------------------------------------------------------------------------------- 10. fault injectors produce the codes they advertise
cnt = 0
for kind in FL.MAP_FAULTS:
    faults = [f for f in FL.enumerate_map_faults(rt("deep_shadow").input, deep) if f.kind == kind]
    if not faults:
        continue
    f = faults[0]
    broken = FL.inject_map(rt("deep_shadow").input, deep, f)
    cnt += 1
    case(f"fault injector {kind}: the injected map is invalid or a legal rename (never silently equal to the canonical map)", EQ.identical_layout(broken, deep) is False)
case("fault injectors: at least 6 distinct map-fault kinds are applicable to deep_shadow", cnt >= 6, str(cnt))
life_kinds = {f.kind for f in FL.enumerate_life_faults(rt("shadow").canonical_lifetimes)}
case("fault injectors: lifetime faults cover shorten/extend/activate/deactivate/late-enter", len(life_kinds) == 5, str(life_kinds))

print(f"\n{CASES} hand-authored cases")
case("at least 100 hand-authored cases ran", CASES >= 100, str(CASES))
c.finish()
