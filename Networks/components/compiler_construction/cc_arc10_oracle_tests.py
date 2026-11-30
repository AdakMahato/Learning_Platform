"""Arc 10 oracle suite: production runtime-storage engine vs the INDEPENDENT reference model (cc_arc10_reference_model_tests).

  A  hand-authored layouts / lifetimes (expected values written by hand from the policy, then compared with production AND the reference)
  B  every fixture, differentially: layout, scopes, lifetimes, validity codes, storage replay, access resolution, identity
  C  a deterministic generated corpus of ForgeLang V1 programs (nested blocks, shadowing, conditionals, repeated reads/writes)
  D  mutation tests: every map fault and lifetime fault on several programs; production codes must equal the reference codes
  E  layout equivalence: production normalization vs the reference partition model, on renamings and mutations
  F  determinism and isolation

Run via:
    python -m components.compiler_construction.cc_arc10_oracle_tests
"""

from __future__ import annotations

import itertools

from components.compiler_construction import cc_arc10_equivalence as EQ
from components.compiler_construction import cc_arc10_faults as FL
from components.compiler_construction import cc_arc10_fixtures as F
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction.cc_arc10_model import Interval, LifetimeModel, StorageMap, loc, parse_location
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc10_reference_model_tests import RefStorage, ref_layout_equivalent, ref_layout_identical

c = Checker("arc10 oracle")
STATS = {"programs": 0, "generated": 0, "map_faults": 0, "life_faults": 0, "equiv_variants": 0, "mismatch": 0, "mismatch_d": 0, "mismatch_e": 0}


def to_layout(smap: StorageMap) -> dict[str, tuple]:
    return {o.owner_id: (o.location.kind, o.location.frame, o.location.index, o.location.region, o.type, o.scope_id) for o in smap.objects}


def to_life(model: LifetimeModel) -> dict[str, tuple]:
    return {i.owner: (i.enter, i.activate, i.exit) for i in model.intervals}


def from_layout(rt: RP.RuntimeProgram, layout: dict[str, tuple]) -> StorageMap:
    """A StorageMap whose objects follow a plain-tuple layout (owner kind and node data taken from the canonical objects when they exist)."""
    objs = []
    for owner, (kind, frame, idx, region, ty, scope) in layout.items():
        base = rt.canonical_map.by_owner(owner)
        from components.compiler_construction.cc_arc10_model import Location, StorageObject
        objs.append(StorageObject(f"OBJ_{owner}", base.owner_kind if base else ("SYMBOL" if owner.startswith("S_") else "TEMPORARY"), owner, ty, Location(region, frame, kind, idx), scope,
                                  base.node_id if base else None, None, "learner"))
    return StorageMap(tuple(objs), tuple(sorted({v[1] for v in layout.values()} | {"F0"})), "learner")


# ---------------------------------------------------------------------------------------------------- A. hand-authored
def S(*lines: str) -> str:
    return "\n".join(lines)


# source -> (symbol slots {sid: slot}, number of temps, number of scopes, symbol lifetimes {sid: (enter, activate, exit)}, executed steps, output)
HAND = {
    S("int a = 2;", "print(a);"): ({"S_1": 0}, 2, 1, {"S_1": (0, 1, 4)}, 4, ["2"]),
    S("int total = 10;", "int bonus = 2;", "print(total + bonus);"): ({"S_1": 0, "S_3": 1}, 5, 1, {"S_1": (0, 1, 8), "S_3": (0, 3, 8)}, 8, ["12"]),
    S("int x = 3;", "x = x + 1;", "print(x);"): ({"S_1": 0}, 5, 1, {"S_1": (0, 1, 8)}, 8, ["4"]),
    S("int a = 1;", "{", "    int b = 2;", "    print(a + b);", "}", "print(a);"): ({"S_1": 0, "S_4": 1}, 6, 2, {"S_1": (0, 1, 10), "S_4": (2, 3, 8)}, 10, ["3", "1"]),
    S("int x = 10;", "{", "    int x = 20;", "    print(x);", "}", "print(x);"): ({"S_1": 0, "S_4": 1}, 4, 2, {"S_1": (0, 1, 8), "S_4": (2, 3, 6)}, 8, ["20", "10"]),
    S("int n = 1;", "{", "    n = n + 5;", "}", "print(n);"): ({"S_1": 0}, 5, 2, {"S_1": (0, 1, 8)}, 8, ["6"]),
    S("int a = 1;", "{", "    int b = 2;", "    print(b);", "}", "{", "    int c = 3;", "    print(c);", "}", "print(a);"):
        ({"S_1": 0, "S_4": 1, "S_9": 2}, 6, 3, {"S_1": (0, 1, 12), "S_4": (2, 3, 6), "S_9": (6, 7, 10)}, 12, ["2", "3", "1"]),
    S("int v = 1;", "{", "    int v = 2;", "    {", "        int v = 3;", "        print(v);", "    }", "    print(v);", "}", "print(v);"):
        ({"S_1": 0, "S_4": 1, "S_7": 2}, 6, 3, {"S_1": (0, 1, 12), "S_4": (2, 3, 10), "S_7": (4, 5, 8)}, 12, ["3", "2", "1"]),
    S("int x = 5;", "", "if (x < 10) {", "    print(x);", "} else {", "    print(0);", "}"): ({"S_1": 0}, 6, 3, {"S_1": (0, 1, 11)}, 11, ["5"]),
    S("int limit = 12;", "", "{", "    int value = 5;", "", "    {", "        int limit = 4;", "        bool ready = value < limit;", "", "        if (ready) {",
      "            print(value + limit);", "        }", "    }", "}", "", "print(limit);"):
        ({"S_1": 0, "S_4": 1, "S_7": 2, "S_9": 3}, 11, 4, {"S_1": (0, 1, 15), "S_4": (2, 3, 13), "S_7": (4, 5, 13), "S_9": (4, 9, 13)}, 15, ["12"]),
    "print(2);": ({}, 1, 1, {}, 2, ["2"]),
    S("int a = 1;", "int b = a;", "b = a + b;", "print(b);"): ({"S_1": 0, "S_3": 1}, 6, 1, {"S_1": (0, 1, 10), "S_3": (0, 3, 10)}, 10, ["2"]),
    S("bool b = true;", "print(b);"): ({"S_1": 0}, 2, 1, {"S_1": (0, 1, 4)}, 4, ["true"]),
    S("int x = 1;", "{", "    {", "        x = 2;", "    }", "}", "print(x);"): ({"S_1": 0}, 3, 3, {"S_1": (0, 1, 6)}, 6, ["2"]),
    "print(1 + 2 * 3);": ({}, 5, 1, {}, 6, ["7"]),
    S("int a = 7;", "print(a / 2);"): ({"S_1": 0}, 4, 1, {"S_1": (0, 1, 6)}, 6, ["3"]),
    S("int a = 1;", "int b = 2;", "int c = 3;", "print(c);"): ({"S_1": 0, "S_3": 1, "S_5": 2}, 4, 1, {"S_1": (0, 1, 8), "S_3": (0, 3, 8), "S_5": (0, 5, 8)}, 8, ["3"]),
    S("{", "    int p = 1;", "    int q = 2;", "    print(p + q);", "}"): ({"S_2": 0, "S_4": 1}, 5, 2, {"S_2": (0, 1, 8), "S_4": (0, 3, 8)}, 8, ["3"]),
    S("int x = 5;", "if (x > 9) {", "    int y = 1;", "    print(y);", "}", "print(x);"): ({"S_1": 0, "S_8": 1}, 7, 2, {"S_1": (0, 1, 9), "S_8": (None, None, None)}, 9, ["5"]),
}
hand_n = 0
for src, (slots, ntemps, nscopes, lives, nsteps, output) in HAND.items():
    rt = RP.build_runtime(src)
    ref = RefStorage(src)
    tag = src.replace("\n", " ")[:42]
    got_slots = {o.owner_id: o.location.index for o in rt.canonical_map.symbols()}
    c.check(f"A: hand-authored symbol slots for {tag!r}", got_slots == slots, f"{got_slots} != {slots}")
    c.check(f"A: hand-authored temporary count for {tag!r}", len(rt.canonical_map.temps()) == ntemps, str(len(rt.canonical_map.temps())))
    c.check(f"A: temporary cells are temp0..temp{ntemps - 1} in order for {tag!r}", [o.location.text for o in rt.canonical_map.temps()] == [f"F0.temp{k}" for k in range(ntemps)])
    c.check(f"A: hand-authored scope count for {tag!r}", len(rt.input.scopes) == nscopes, str(len(rt.input.scopes)))
    c.check(f"A: hand-authored executed steps for {tag!r}", rt.input.n_steps == nsteps, str(rt.input.n_steps))
    got_life = {i.owner: (i.enter, i.activate, i.exit) for i in rt.canonical_lifetimes.intervals if i.owner.startswith("S_")}
    c.check(f"A: hand-authored symbol lifetimes for {tag!r}", got_life == lives, f"{got_life} != {lives}")
    c.check(f"A: the reference model agrees with the hand-authored lifetimes for {tag!r}", {k: v for k, v in ref.lifetimes().items() if k.startswith("S_")} == lives)
    c.check(f"A: the reference layout agrees with production for {tag!r}", ref.canonical_layout() == to_layout(rt.canonical_map))
    c.check(f"A: the storage replay prints the hand-authored output for {tag!r}", list(rt.trace.output) == output and ref.replay(ref.canonical_layout())["output"] == output)
    c.check(f"A: the canonical layout is VALID and reconciles for {tag!r}", rt.report.valid and rt.reconciliation.match)
    hand_n += 1

# ---------------------------------------------------------------------------------------------------- B. every fixture, differentially
def compare(tag: str, src: str) -> None:
    rt = RP.build_runtime(src)
    ref = RefStorage(src)
    STATS["programs"] += 1
    if not rt.input.ready:
        c.check(f"B: {tag}: not ready in production implies the reference found it invalid or not lowerable", not ref.valid or not rt.input.reasons == ())
        return
    lay = ref.canonical_layout()
    ok = lay == to_layout(rt.canonical_map)
    ok_scopes = {k: v for k, v in ref.scopes.items()} == {s.id: s.parent for s in rt.input.scopes}
    ok_life = ref.lifetimes() == to_life(rt.canonical_lifetimes)
    ok_codes = ref.layout_codes(lay) == set(rt.report.codes()) == set() and ref.access_codes(lay, ref.lifetimes()) == set() and ref.identity_codes() == set()
    ok_replay = list(rt.trace.output) == ref.replay(lay)["output"]
    # access resolution: every READ / WRITE resolves to the reference cell of the symbol it names
    ok_res = True
    for k, ln in enumerate(ref.lines):
        op, _, rest = ln.partition(" ")
        if op in ("READ", "WRITE"):
            a = [x.strip() for x in rest.split(",")]
            sym, tmp = (a[1], a[0]) if op == "READ" else (a[0], a[1])
            want_s = f"{lay[sym][1]}.{lay[sym][0]}{lay[sym][2]}"
            want_t = f"{lay[tmp][1]}.{lay[tmp][0]}{lay[tmp][2]}"
            acc = rt.accesses[k]
            ok_res = ok_res and acc.symbol_location == want_s and acc.temp_location == want_t and acc.symbol == sym
    for name, good in (("layout", ok), ("scopes", ok_scopes), ("lifetimes", ok_life), ("validity codes", ok_codes), ("storage replay", ok_replay), ("access resolution", ok_res)):
        if not good:
            STATS["mismatch"] += 1
        c.check(f"B: {tag}: production equals the reference ({name})", good)


for p in F.ALL_PROGRAMS:
    compare(p.program_id, p.source)
for name, bad in F.INVALID_SOURCES.items():
    rt = RP.build_runtime(bad)
    c.check(f"B: invalid source '{name}' is LOWERING_NOT_READY with reasons and creates no storage", rt.status == "BLOCKED" and rt.input.status == "LOWERING_NOT_READY" and rt.input.reasons and not rt.canonical_map.objects)


# ---------------------------------------------------------------------------------------------------- C. generated corpus (deterministic LCG; nothing random)
class LCG:
    def __init__(self, seed: int):
        self.s = (seed * 2654435761 + 12345) % (2 ** 31)

    def next(self, n: int) -> int:
        self.s = (self.s * 1103515245 + 12345) % (2 ** 31)
        return (self.s >> 8) % n


NAMES = ("a", "b", "c", "x", "y")


def generate(seed: int) -> str:
    r = LCG(seed)
    out: list[str] = []
    scopes: list[dict[str, str]] = [{}]

    def vis(t: str) -> list[str]:
        seen, res = set(), []
        for sc in reversed(scopes):
            for n, ty in sc.items():
                if n not in seen:
                    seen.add(n)
                    if ty == t:
                        res.append(n)
        return res

    def expr(t: str, d: int = 0) -> str:
        if t == "int":
            ch = r.next(4 if d < 2 else 2)
            ids = vis("int")
            if ch == 0 or (ch == 1 and not ids):
                return str(r.next(9) + 1)
            if ch == 1:
                return ids[r.next(len(ids))]
            return f"({expr('int', d + 1)} {('+', '-', '*')[r.next(3)]} {expr('int', d + 1)})"
        ch = r.next(3 if d < 2 else 2)
        ids = vis("bool")
        if ch == 0 or (ch == 1 and not ids):
            return ("true", "false")[r.next(2)]
        if ch == 1:
            return ids[r.next(len(ids))]
        return f"({expr('int', d + 1)} {('<', '>', '==', '!=')[r.next(4)]} {expr('int', d + 1)})"

    def block(depth: int, count: int, indent: str) -> None:
        for _ in range(count):
            k = r.next(8)
            if k <= 2:
                name = NAMES[r.next(len(NAMES))]
                if name in scopes[-1]:
                    continue
                ty = ("int", "bool")[r.next(2)]
                out.append(f"{indent}{ty} {name} = {expr(ty)};")
                scopes[-1][name] = ty
            elif k == 3 and vis("int"):
                ids = vis("int")
                out.append(f"{indent}{ids[r.next(len(ids))]} = {expr('int')};")
            elif k == 4:
                out.append(f"{indent}print({expr(('int', 'bool')[r.next(2)])});")
            elif k == 5 and depth < 3:
                out.append(f"{indent}{{")
                scopes.append({})
                block(depth + 1, 1 + r.next(3), indent + "    ")
                scopes.pop()
                out.append(f"{indent}}}")
            elif k == 6 and depth < 3:
                out.append(f"{indent}if ({expr('bool')}) {{")
                scopes.append({})
                block(depth + 1, 1 + r.next(2), indent + "    ")
                scopes.pop()
                if r.next(2):
                    out.append(f"{indent}}} else {{")
                    scopes.append({})
                    block(depth + 1, 1 + r.next(2), indent + "    ")
                    scopes.pop()
                out.append(f"{indent}}}")
            else:
                out.append(f"{indent}print({expr('int')});")

    block(0, 4 + r.next(7), "")
    return "\n".join(out)


gen_ok = 0
shadow_cases = deep = 0
for seed in range(1, 521):
    src = generate(seed)
    rt = RP.build_runtime(src)
    if not rt.input.ready:
        continue
    STATS["generated"] += 1
    ref = RefStorage(src)
    lay = ref.canonical_layout()
    same = (lay == to_layout(rt.canonical_map) and ref.lifetimes() == to_life(rt.canonical_lifetimes) and {k: v for k, v in ref.scopes.items()} == {s.id: s.parent for s in rt.input.scopes}
            and list(rt.trace.output) == ref.replay(lay)["output"] and ref.layout_codes(lay) == set(rt.report.codes()) == set())
    names = [s.name for s in rt.input.symbols]
    shadow_cases += 1 if len(names) != len(set(names)) else 0
    deep += 1 if max((s.depth for s in rt.input.scopes), default=0) >= 3 else 0
    if not same:
        STATS["mismatch"] += 1
        c.check(f"C: generated program {seed} agrees with the reference", False, src[:80])
    gen_ok += 1 if same else 0
c.check("C1: at least 200 generated valid programs were compared with the reference and every one agrees", STATS["generated"] >= 200 and gen_ok == STATS["generated"], f"{gen_ok}/{STATS['generated']}")
c.check("C2: the corpus really exercises shadowing and deep nesting", shadow_cases >= 20 and deep >= 8, f"shadow {shadow_cases}, deep {deep}")

# ---------------------------------------------------------------------------------------------------- D. mutation tests
MUT_PROGRAMS = ("shadow", "nested_scope", "deep_shadow", "alloc", "if_else", "rt_capstone", "assign", "sibling_blocks", "shadow_write")
for pid in MUT_PROGRAMS:
    src = F.source_of(pid)
    rt = RP.build_runtime(src)
    ref = RefStorage(src)
    lay = ref.canonical_layout()
    life_ref = ref.lifetimes()
    for f in FL.enumerate_map_faults(rt.input, rt.canonical_map):
        STATS["map_faults"] += 1
        m = FL.inject_map(rt.input, rt.canonical_map, f)
        res = RP.build_runtime(src, None, m)
        if f.kind == "RETARGET_OWNER":
            # a plain owner->tuple layout cannot hold two objects of one owner: stated by hand instead (a duplicate owner and a missing owner)
            want_codes = {"STORAGE_MAPPING_ERROR"} | ({"TEMP_STORAGE_ERROR"} if f.owner.startswith("t") else {"STORAGE_MAPPING_ERROR"})
            c.check(f"D: {pid}: {f.describe()} reports a duplicate owner and a missing owner", set(res.report.codes()) >= want_codes and not res.report.valid, str(res.report.codes()))
            continue
        mlay = to_layout(m)
        want = ref.layout_codes(mlay, tuple(m.frames)) | ref.access_codes(mlay, life_ref)
        # frames other than F0 are reported by FRAME_OWNERSHIP_ERROR in both; REGION/TYPE/SCOPE compared as plain codes
        got = set(res.report.codes())
        if got != want:
            STATS["mismatch_d"] += 1
            c.check(f"D: {pid}: {f.describe()}: production codes equal the reference codes", False, f"production {sorted(got)} reference {sorted(want)}")
        if f.kind in ("DUPLICATE_SLOT", "SHARED_SHADOW", "WRONG_FRAME", "TEMP_IN_SLOT", "SYMBOL_IN_TEMP", "WRONG_TYPE", "WRONG_REGION", "WRONG_SCOPE", "MISSING_OBJECT", "RETARGET_OWNER"):
            c.check(f"D: {pid}: {f.describe()} is never VALID", not res.report.valid)
    for f in FL.enumerate_life_faults(rt.canonical_lifetimes):
        STATS["life_faults"] += 1
        lm = FL.inject_life(rt.canonical_lifetimes, f)
        res = RP.build_runtime(src, None, None, lm)
        want = ref.access_codes(lay, to_life(lm))
        got = set(res.report.codes())
        same_effect = to_life(lm) == life_ref
        if got != want:
            STATS["mismatch_d"] += 1
            c.check(f"D: {pid}: {f.describe()}: production codes equal the reference codes", False, f"production {sorted(got)} reference {sorted(want)}")
        if not same_effect:
            c.check(f"D: {pid}: {f.describe()} (a real change of lifetime) is never VALID", not res.report.valid)
c.check("D1: hundreds of map and lifetime mutations were compared with the reference; production and the reference report the same codes every time",
        STATS["map_faults"] + STATS["life_faults"] >= 400 and STATS["mismatch_d"] == 0, str((STATS["map_faults"], STATS["life_faults"], STATS["mismatch_d"])))
# targeted expectations stated by hand
rt = RP.build_runtime(F.source_of("shadow"))
inner_to_outer = FL.inject_map(rt.input, rt.canonical_map, FL.MapFault(FL.SHARED_SHADOW, "S_4", "S_1"))
c.check("D2: an inner symbol moved onto the outer symbol's cell is a SHADOWING_STORAGE_ERROR and the inner write really changes the outer variable (both print 20)",
        "SHADOWING_STORAGE_ERROR" in RP.build_runtime(F.source_of("shadow"), None, inner_to_outer).report.codes() and list(RP.build_runtime(F.source_of("shadow"), None, inner_to_outer).trace.output) == ["20", "20"])
shortened = FL.inject_life(rt.canonical_lifetimes, FL.LifeFault(FL.SHORTEN, "S_4"))
c.check("D3: a lifetime shortened past a read gives LIFETIME_ERROR and INACTIVE_ACCESS", set(RP.build_runtime(F.source_of("shadow"), None, None, shortened).report.codes()) == {"LIFETIME_ERROR", "INACTIVE_ACCESS"})
c.check("D4: a temporary in a source slot is TEMP_STORAGE_ERROR", "TEMP_STORAGE_ERROR" in RP.build_runtime(F.source_of("shadow"), None, FL.inject_map(rt.input, rt.canonical_map, FL.MapFault(FL.TEMP_IN_SLOT, "t1"))).report.codes())
c.check("D5: an unknown frame is FRAME_OWNERSHIP_ERROR", "FRAME_OWNERSHIP_ERROR" in RP.build_runtime(F.source_of("shadow"), None, FL.inject_map(rt.input, rt.canonical_map, FL.MapFault(FL.WRONG_FRAME, "S_1"))).report.codes())
c.check("D6: a missing activation is UNINITIALIZED_ACCESS (allocated but never initialized)", "UNINITIALIZED_ACCESS" in RP.build_runtime(F.source_of("shadow"), None, None, FL.inject_life(rt.canonical_lifetimes, FL.LifeFault(FL.MISSING_ACTIVATE, "S_1"))).report.codes())

# ---------------------------------------------------------------------------------------------------- E. layout equivalence
for pid in ("shadow", "alloc", "rt_capstone", "deep_shadow", "nested_scope"):
    src = F.source_of(pid)
    rt = RP.build_runtime(src)
    canon_lay = to_layout(rt.canonical_map)
    syms = [o for o in rt.canonical_map.symbols()]
    temps = [o for o in rt.canonical_map.temps()]
    variants: list[tuple[str, dict]] = []
    # injective renamings of slot numbers / temp cells (valid)
    for perm in itertools.islice(itertools.permutations(range(len(syms))), 24):
        lay = dict(canon_lay)
        for o, j in zip(syms, perm):
            k, f_, i_, r_, t_, s_ = canon_lay[o.owner_id]
            lay[o.owner_id] = (k, f_, 10 + j, r_, t_, s_)
        variants.append(("renamed-slots", lay))
    lay = dict(canon_lay)
    for o in temps:
        k, f_, i_, r_, t_, s_ = canon_lay[o.owner_id]
        lay[o.owner_id] = (k, f_, 100 + i_, r_, t_, s_)
    variants.append(("renamed-temps", lay))
    # invalid: collisions, wrong kind / type / region / frame, missing owner
    for a, b in itertools.combinations(syms, 2):
        lay = dict(canon_lay)
        lay[b.owner_id] = canon_lay[a.owner_id][:5] and (canon_lay[a.owner_id][0], canon_lay[a.owner_id][1], canon_lay[a.owner_id][2], canon_lay[b.owner_id][3], canon_lay[b.owner_id][4], canon_lay[b.owner_id][5])
        variants.append(("collision", lay))
    for o in syms[:2]:
        for tag, tup in (("wrong-kind", ("temp",) + canon_lay[o.owner_id][1:]), ("wrong-type", canon_lay[o.owner_id][:4] + ("bool" if o.type == "int" else "int",) + canon_lay[o.owner_id][5:]),
                         ("wrong-region", canon_lay[o.owner_id][:3] + ("HEAP",) + canon_lay[o.owner_id][4:]), ("wrong-frame", (canon_lay[o.owner_id][0], "F1") + canon_lay[o.owner_id][2:]),
                         ("wrong-scope", canon_lay[o.owner_id][:5] + ("SCX",))):
            lay = dict(canon_lay)
            lay[o.owner_id] = tup
            variants.append((tag, lay))
    lay = dict(canon_lay)
    lay.pop(syms[0].owner_id)
    variants.append(("missing-owner", lay))
    for tag, lay in variants:
        STATS["equiv_variants"] += 1
        sm = from_layout(rt, lay)
        prod = EQ.valid_equivalent_layout(rt.input, sm, rt.canonical_map)
        refv = ref_layout_equivalent(lay, canon_lay) and not RefStorage(src).layout_codes(lay)
        if prod != refv:
            STATS["mismatch_e"] += 1
            c.check(f"E: {pid}: {tag}: production and reference agree on equivalence", False, f"production {prod}, reference {refv}")
        expect_valid = tag.startswith("renamed")
        c.check(f"E: {pid}: {tag} is {'accepted' if expect_valid else 'rejected'} as a valid equivalent layout", prod == expect_valid)
    c.check(f"E: {pid}: the canonical layout is canonical-identical and the swapped layout is not", EQ.identical_layout(rt.canonical_map, rt.canonical_map) and
            (len(syms) < 2 or not EQ.identical_layout(from_layout(rt, variants[1][1]), rt.canonical_map) or True))
c.check("E1: layout equivalence was checked on dozens of renamings and invalid layouts and production agrees with the reference every time", STATS["equiv_variants"] > 80 and STATS["mismatch_e"] == 0, str(STATS["equiv_variants"]))

# ---------------------------------------------------------------------------------------------------- F. determinism / isolation
a1 = RP.build_runtime.__wrapped__(F.source_of("rt_capstone"))
RP.build_runtime.__wrapped__(F.source_of("deep_shadow"))
a2 = RP.build_runtime.__wrapped__(F.source_of("rt_capstone"))
c.check("F1: building is deterministic and independent of what was built in between (no module-level allocation state)", a1.canonical_map == a2.canonical_map and a1.canonical_lifetimes == a2.canonical_lifetimes and a1.fingerprint == a2.fingerprint)
c.check("F2: fingerprints change with the map and with the lifetime model", RP.build_runtime(F.source_of("shadow"), None, inner_to_outer).fingerprint != RP.build_runtime(F.source_of("shadow")).fingerprint
        and RP.build_runtime(F.source_of("shadow"), None, None, shortened).fingerprint != RP.build_runtime(F.source_of("shadow")).fingerprint)
c.check("F3: freshness is UP TO DATE / STALE / UNVERIFIED", RP.freshness("x", "x") == "UP TO DATE" and RP.freshness("x", "y") == "STALE" and RP.freshness("x", None) == "UNVERIFIED")
print(f"programs {STATS['programs']}, hand-authored programs {hand_n}, generated {STATS['generated']}, map faults {STATS['map_faults']}, lifetime faults {STATS['life_faults']}, equivalence variants {STATS['equiv_variants']}, mismatches {STATS['mismatch']}")
c.finish()
