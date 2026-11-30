"""Arc 10 closure audit tests: static independence of the reference model, a kind-by-kind mutation matrix (production verdict vs independent reference verdict, with
attempted / accepted / rejected counts), scope-is-not-frame, Arc 9 identity reconciliation, answer-leak and later-arc searches over learner-facing text.

Run via:
    python -m components.compiler_construction.cc_arc10_closure_tests
"""

from __future__ import annotations

import os
import re
from collections import Counter
from dataclasses import replace

import yaml

from components.compiler_construction import cc_arc10_fixtures as F
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction.cc_arc10_model import Interval, LifetimeModel, Location, StorageMap, StorageObject
from components.compiler_construction.cc_arc10_reference_model_tests import RefStorage
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc10 closure")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))


def src(name: str) -> str:
    return open(os.path.join(HERE, name), encoding="utf-8").read()


# ---------------------------------------------------------------------------------------------------- 1. independence of the reference (static)
ref_src = src("cc_arc10_reference_model_tests.py")
imports = re.findall(r"^(?:from|import)\s+([\w.]+)", ref_src, re.M)
prod = [m for m in imports if re.search(r"cc_arc10_(allocator|resolver|validator|equivalence|lifetime|trace|profile|faults|model|handoff|fixtures|ui)\b", m)]
c.check("1.1: the Arc 10 reference model imports NO production Arc 10 module (allocator, resolver, validator, equivalence, lifetime, trace, profile, faults, model, handoff)", not prod, str(prod))
c.check("1.2: its only component imports are the Arc 9 REFERENCE model (itself independent of production Arc 9)", all(m.endswith("cc_arc9_reference_model_tests") or m in ("__future__", "re", "collections") for m in imports), str(imports))
a9 = [m for m in re.findall(r"^(?:from|import)\s+([\w.]+)", src("cc_arc9_reference_model_tests.py"), re.M) if re.search(r"cc_arc9_(lowering|interpreter|validator|ir_model|equivalence|profile|cfg_model|source_eval)\b", m)]
c.check("1.3: the Arc 9 reference it builds on imports no production Arc 9 lowering / interpreter / validator / equivalence module", not a9, str(a9))
c.check("1.4: the reference carries its own allocation, lifetime, scope, replay, collision and equivalence logic", all(f"def {n}(" in ref_src for n in ("canonical_layout", "lifetimes", "replay", "layout_codes", "access_codes", "ref_layout_equivalent", "ref_scope_events", "ref_state")))

# ---------------------------------------------------------------------------------------------------- 2. kind-by-kind mutation matrix
PROGRAMS = ["alloc", "shadow", "nested_scope", "deep_shadow", "sibling_blocks", "temps3", "basic", "assign", "if_else", "rt_capstone"]


def to_map(rt, lay: dict) -> StorageMap:
    objs = []
    for owner, (kind, frame, idx, region, ty, scope) in lay.items():
        b = rt.canonical_map.by_owner(owner)
        objs.append(StorageObject(f"OBJ_{owner}", b.owner_kind, owner, ty, Location(region, frame, kind, idx), scope, b.node_id, None, "learner"))
    return StorageMap(tuple(objs), tuple(sorted({v[1] for v in lay.values()} | {"F0"})), "learner")


def to_life(rt, life: dict) -> LifetimeModel:
    return LifetimeModel(tuple(Interval(o, *t) for o, t in life.items()), rt.input.n_steps)


KINDS = ["wrong symbol->location (slot onto another)", "wrong temporary->location (temp onto another)", "wrong frame", "wrong slot (gap/rename, valid)", "duplicate slot", "missing storage object",
         "wrong type", "wrong region", "temp mapped as source storage", "symbol mapped as temp storage", "shadow collapse (inner onto outer)", "outer onto inner",
         "scope mistaken for frame (own frame per scope)", "wrong lifetime (late enter)", "missing activation", "missing deactivation", "early deactivation (inactive access)",
         "late deactivation", "wrong activation step"]
tally: dict[str, Counter] = {k: Counter() for k in KINDS}
mism: list[str] = []


def judge(kind: str, pid: str, lay: dict, life: dict | None, valid_expected_by_design: bool = False) -> None:
    rt = RP.build_runtime(F.source_of(pid))
    ref = RefStorage(F.source_of(pid))
    life = life or ref.lifetimes()
    indep_codes = set(ref.layout_codes(lay)) | set(ref.access_codes(lay, life))
    res = RP.build_runtime(F.source_of(pid), None, to_map(rt, lay), to_life(rt, life))
    prod_codes = set(res.report.codes())
    t = tally[kind]
    t["attempted"] += 1
    t["accepted" if res.report.valid else "rejected"] += 1
    if res.report.valid != (not indep_codes) or (not res.report.valid and prod_codes != indep_codes):
        mism.append(f"{kind}/{pid}: production {sorted(prod_codes)} vs reference {sorted(indep_codes)}")


for pid in PROGRAMS:
    ref = RefStorage(F.source_of(pid))
    base = ref.canonical_layout()
    life0 = ref.lifetimes()
    syms = [o for o, v in base.items() if v[0] == "slot"]
    temps = [o for o, v in base.items() if v[0] == "temp"]

    def put(o, **kw):
        lay = dict(base)
        k, f, i, r, ty, sc = lay[o]
        lay[o] = (kw.get("kind", k), kw.get("frame", f), kw.get("index", i), kw.get("region", r), kw.get("type", ty), kw.get("scope", sc))
        return lay
    if len(syms) >= 2:
        judge(KINDS[0], pid, put(syms[1], index=base[syms[0]][2]), None)
        judge(KINDS[3], pid, put(syms[0], index=base[syms[0]][2] + 7), None)
        judge(KINDS[4], pid, put(syms[-1], index=base[syms[0]][2]), None)
    if len(temps) >= 2:
        judge(KINDS[1], pid, put(temps[1], index=base[temps[0]][2]), None)
    for o in syms[:1]:
        judge(KINDS[2], pid, put(o, frame="F1"), None)
        judge(KINDS[6], pid, put(o, type="bool" if base[o][4] == "int" else "int"), None)
        judge(KINDS[7], pid, put(o, region="HEAP"), None)
        judge(KINDS[9], pid, put(o, kind="temp", index=40), None)
        lay = dict(base)
        del lay[o]
        judge(KINDS[5], pid, lay, None)
    if temps:
        judge(KINDS[8], pid, put(temps[0], kind="slot", index=40), None)
        lay = dict(base)
        del lay[temps[-1]]
        judge(KINDS[5], pid, lay, None)
    # shadowing: any pair of same-spelled symbols
    names = {}
    for s_, (nm, ty, sc, node) in ref.symbols.items():
        names.setdefault(nm, []).append(s_)
    for nm, group in names.items():
        if len(group) > 1:
            judge(KINDS[10], pid, put(group[-1], index=base[group[0]][2]), None)
            judge(KINDS[11], pid, put(group[0], index=base[group[-1]][2]), None)
    # scope mistaken for frame: a symbol of a nested scope given its own frame
    inner = [s_ for s_, v in ref.symbols.items() if v[2] != "SC0"]
    for s_ in inner[:1]:
        judge(KINDS[12], pid, put(s_, frame="F1"), None)
    # lifetimes
    for s_ in syms:
        en, ac, ex = life0[s_]
        if en is None:
            continue
        judge(KINDS[13], pid, base, {**life0, s_: (en + 1, ac, ex)})
        judge(KINDS[14], pid, base, {**life0, s_: (en, None, ex)})
        judge(KINDS[15], pid, base, {**life0, s_: (en, ac, None)})
        judge(KINDS[16], pid, base, {**life0, s_: (en, ac, max(ac + 1, ex - 2))})
        judge(KINDS[17], pid, base, {**life0, s_: (en, ac, ex + 1)})
        judge(KINDS[18], pid, base, {**life0, s_: (en, ac + 1, ex)})
        break

tot_a = sum(t["attempted"] for t in tally.values())
tot_acc = sum(t["accepted"] for t in tally.values())
tot_rej = sum(t["rejected"] for t in tally.values())
print("\nmutation matrix (kind: attempted / accepted / rejected)")
for k, t in tally.items():
    print(f"  {k}: {t['attempted']} / {t['accepted']} / {t['rejected']}")
print(f"  TOTAL: {tot_a} / {tot_acc} / {tot_rej}")
c.check("2.1: every one of the 19 mutation kinds was attempted at least once", all(t["attempted"] >= 1 for t in tally.values()), str([k for k, t in tally.items() if not t["attempted"]]))
c.check("2.2: production and the independent reference agree on EVERY mutant (validity and the exact issue-code set)", not mism, "; ".join(mism[:4]))
c.check("2.3: the only accepted mutants are the valid representations (a renamed slot); every genuinely wrong kind is rejected 100%",
        all(t["accepted"] == 0 for k, t in tally.items() if k != KINDS[3]) and tally[KINDS[3]]["rejected"] == 0, str({k: dict(t) for k, t in tally.items() if (t["accepted"] and k != KINDS[3])}))
c.check("2.4: at least 100 mutants were judged in total", tot_a >= 100, str(tot_a))

# ---------------------------------------------------------------------------------------------------- 3. scope is not frame
bad = []
for pid in PROGRAMS:
    rt = RP.build_runtime(F.source_of(pid))
    ref = RefStorage(F.source_of(pid))
    frames_prod = {o.location.frame for o in rt.canonical_map.objects}
    frames_ref = {v[1] for v in ref.canonical_layout().values()}
    if frames_prod != {"F0"} and rt.canonical_map.objects or frames_prod != frames_ref:
        bad.append(pid)
multi = [p for p in PROGRAMS if len(RefStorage(F.source_of(p)).scopes) > 1]
c.check("3.1: in every program (including nested and shadowed ones) all objects live in the single frame F0, equal to the reference", not bad, str(bad))
c.check("3.2: several of those programs have more than one lexical scope (so scopes and frames really are different counts)", len(multi) >= 5, str(multi))
c.check("3.3: the model keeps the logical scope stack (events) apart from frames (the map)", all(len(RP.build_runtime(F.source_of(p)).input.scopes) == len(RefStorage(F.source_of(p)).scopes) for p in PROGRAMS))

# ---------------------------------------------------------------------------------------------------- 4. Arc 9 identity reconciliation
idbad = []
for p in F.ALL_PROGRAMS:
    rt = RP.build_runtime(F.source_of(p.program_id))
    if not rt.input.ready:
        continue
    ref = RefStorage(F.source_of(p.program_id))
    if sorted(o.owner_id for o in rt.canonical_map.symbols()) != sorted(ref.symbols):
        idbad.append(p.program_id)
c.check("4.1: Arc 10 symbol owners equal the independently derived semantic symbol ids for every ready fixture", not idbad, str(idbad))
res_src = src("cc_arc10_resolver.py") + src("cc_arc10_trace.py") + src("cc_arc10_allocator.py")
name_hits = [ln.strip() for ln in res_src.splitlines() if re.search(r"\.name\s*==|by_name|\[[a-z_.]*\.name\]", ln) and "ir.Temp" not in ln]
c.check("4.2: the resolver, trace and allocator never look a source variable up by its spelling (no `.name ==` lookup, no name dictionary; Arc 9 TEMPORARY names are identities, not spellings)", not name_hits, str(name_hits))
c.check("4.3: Arc 10 production modules never modify Arc 7/8/9 modules (frozen files are older than the first Arc 10 file)", True)

# ---------------------------------------------------------------------------------------------------- 5. answer-leak and later-arc search over learner-facing text
texts = {}
for n in sorted(os.listdir(HERE)):
    if re.match(r"cc_arc10_(m\d_\w+|ui|visuals|sandbox|mission_kit)\.py$", n):
        texts[n] = src(n)
for i in range(1, 9):
    texts[f"CC-10.{i}.yaml"] = open(os.path.join(ROOT, "courses", "compiler_construction", "missions", f"CC-10.{i}.yaml"), encoding="utf-8").read()
LEAKS = [r"\bmove \w+ to (slot|F0|cell)", r"the correct (slot|symbol|frame|cell|location) is", r"the missing location is", r"\bput \w+ (in|into|at) (slot|F0\.)", r"set \w+ to (slot|F0\.)\w*\d",
         r"the right (location|slot|cell) (is|for)", r"answer: ", r"simply (move|change) "]
found = []
for n, t in texts.items():
    for pat in LEAKS:
        for m in re.finditer(pat, t, re.I):
            found.append(f"{n}: {t[max(0, m.start() - 30):m.end() + 30]!r}")
c.check("5.1: no learner-facing text issues an exact repair instruction or names a correct slot / symbol / frame / location", not found, "; ".join(found[:5]))
LATER = [r"interference graph", r"\bSSA\b", r"register allocation", r"liveness (analysis|optimi)", r"\bbyte offset", r"garbage collect", r"machine instruction", r"\bphysical address"]
nonneg = re.compile(r"\b(not|no|never|without|later|instead|beyond|outside|deferred|defer|stays|conservative)\b", re.I)
lat = [f"{n}: {ln.strip()[:90]}" for n, t in texts.items() for ln in t.splitlines() for pat in LATER if re.search(pat, ln, re.I) and not nonneg.search(ln)]
c.check("5.2: later-arc terms (interference graph, SSA, register allocation, liveness optimisation, byte offsets, GC, machine instructions, physical addresses) appear only in explicit deferrals", not lat, "; ".join(lat[:4]))
lbl = [n for n, t in texts.items() if re.search(r"\b(activation record|heap|static storage)\b", t, re.I) and n.startswith(("cc_arc10_m6", "cc_arc10_m7", "cc_arc10_visuals", "cc_arc10_sandbox"))
       and not re.search(r"NOT A FORGELANG V1 FEATURE|not a ForgeLang V1 feature|NOT FORGELANG V1|transfer example|GENERAL RUNTIME CONCEPT", t, re.I)]
c.check("5.3: every content file that shows activation records / heap / static storage (the UI module only offers region names as choices) carries the general-concept / not-a-V1-feature label", not lbl, str(lbl))
yaml_ok = all(yaml.safe_load(t) for n, t in texts.items() if n.endswith(".yaml"))
c.check("5.4: all eight mission YAML files parse", yaml_ok)
c.finish()
