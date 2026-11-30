"""Arc 13 mutation audit of the VERIFICATION: if the production analyzer, its worklist, its fixed-point and freshness checks, its provenance or its bridge to the optimizer were wrong, would the independent
oracle and the hand-stated expectations notice?

Each mutant is a deliberately broken variant of production, installed temporarily by replacing a function, a method or a table entry in the production modules (every cache is cleared on entry and exit). A fixed
BATTERY compares production with the independent reference analyzer and with hand-stated expectations. The unmutated production must pass the battery with ZERO discrepancies; every genuine mutant must be KILLED.
A survivor is never whitelisted: it is analysed (production bug, reference bug, test gap, or contract ambiguity) and the underlying gap is closed.

Families (the matrix of the specification):
  def / use        missing / phantom definition, missing / phantom use, wrong symbol identity, wrong instruction ownership, wrong block ownership
  reaching defs    missing / extra GEN, missing / extra KILL, missed / spurious predecessor, wrong merge, nothing preserved
  liveness         missing / extra USE, missing / extra DEF, wrong successor, wrong merge, wrong backward transfer, IN / OUT swapped
  direction        forward instead of backward, backward instead of forward
  boundary         wrong entry fact, wrong exit fact
  transfer         wrong use ordering inside a block
  worklist         skip a changed neighbour, never re-enqueue, enqueue the wrong neighbour, process the wrong block
  fixed point      stop early and claim convergence, stop one block early, continue after stable, declare a safety limit converged
  stale            accept an analysis for old IR, accept an analysis for an old CFG
  validation       the validator accepts anything, freshness is always CURRENT
  bridge           every non-pattern precondition of both analysis-guided decisions ignored one at a time; a stale analysis authorises
  provenance       wrong predecessor in the "why" chain, a canned explanation, a wrong introduction step
  state / cache    the solver mutates its program, a cache that ignores the boundary, case contamination

Run via:
    python -m components.compiler_construction.cc_arc13_mutation_tests
"""

from __future__ import annotations

import contextlib
from dataclasses import replace

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc12_model as MD12
from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_decisions as D
from components.compiler_construction import cc_arc13_defuse as DU
from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction import cc_arc13_fixtures as F
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc13_corpus_tests import DIAMOND, HAND, LOOP, gen_ir, gen_source
from components.compiler_construction.cc_arc13_reference_model_tests import RefAnalysis, ref_for_source

c = Checker("arc13 mutation audit")
MODS = (DU, A, D, FL)
PRIVATE: set = set()


CACHED = (DU.extract, DU.graph_of, DU._names, A.effects_of, A.solve_cached)


def clear_caches() -> None:
    for fn in CACHED:
        fn.cache_clear()


@contextlib.contextmanager
def env():
    clear_caches()
    try:
        yield
    finally:
        clear_caches()


@contextlib.contextmanager
def patched(name: str, value, mods=MODS):
    """Replace `name` in EVERY production module that binds it (the same function is imported under one name into several modules)."""
    olds = [(m, getattr(m, name)) for m in mods if hasattr(m, name)]
    assert olds, name
    for m, _ in olds:
        setattr(m, name, value)
    try:
        yield
    finally:
        for m, old in olds:
            setattr(m, name, old)


@contextlib.contextmanager
def patched_attr(obj, name, value):
    old = getattr(obj, name)
    setattr(obj, name, value)
    try:
        yield
    finally:
        setattr(obj, name, old)


@contextlib.contextmanager
def patched_item(d, key, value):
    old = d[key]
    d[key] = value
    try:
        yield
    finally:
        d[key] = old


# ---------------------------------------------------------------------------------------------------- the corpus
def prog(lines):
    return PR.from_lines(list(lines))


def build_corpus() -> list[tuple[str, object, object]]:
    """(name, production program, reference-view builder) - the reference sees only the plain lines and the symbol ids."""
    out = []
    for name, lines, _, _ in HAND:
        out.append(("hand:" + name, prog(lines), None))
    for pid in F.PROGRAMS:
        out.append(("fx:" + pid, F.program_of(pid), F.PROGRAMS[pid].source))
    for name in F.IR_EXAMPLES:
        out.append(("ir:" + name, F.ir_program(name), None))
    for seed in range(1, 25):
        out.append((f"genir:{seed}", prog(gen_ir(seed)), None))
    n = 0
    for seed in range(1, 120):
        src = gen_source(seed)
        p = PR.prepare(src)
        if p.ready:
            out.append((f"gensrc:{seed}", p.program, src))
            n += 1
        if n >= 25:
            break
    return out


CORPUS = build_corpus()
VPS = ("symbols", "all")
SPEC = {"RD": (MD.RD, ("EMPTY", "ALL")), "LV": (MD.LV, ("EMPTY", "OBSERVABLE FINAL STATE"))}
RNAME = {"OBSERVABLE FINAL STATE": "OBSERVABLE"}


def ref_of(program, src, vp):
    return ref_for_source(src, vp) if src else RefAnalysis(program.texts(), [s for s, _ in program.symbol_cells], vp)


def precompute():
    ref = {}
    for name, program, src in CORPUS:
        r = {}
        for vp in VPS:
            ra = ref_of(program, src, vp)
            r[vp] = {"defs": ra.defs, "uses": ra.uses, "vars": ra.vars, "graph": (ra.blocks, ra.succ, ra.pred, sorted(ra.reachable)),
                     "facts": {(sh, b): ra.solve(sh, RNAME.get(b, b)) for sh, (_, bs) in SPEC.items() for b in bs}}
        ref[name] = r
    return ref


REF = precompute()


# ---------------------------------------------------------------------------------------------------- the battery
def compare_facts(res, rr, g) -> bool:
    return all(res.IN(b) == frozenset(rr["IN"][b]) and res.OUT(b) == frozenset(rr["OUT"][b]) for b in g.blocks) and all(
        res.before[i] == frozenset(rr["before"][i]) and res.after[i] == frozenset(rr["after"][i]) for i in range(len(rr["before"])))


def battery_defuse() -> list[str]:
    bad = []
    for name, program, _ in CORPUS:
        g = DU.graph_of(program)
        ref = REF[name]["symbols"]["graph"]
        if (list(g.blocks), {b: list(g.succ(b)) for b in g.blocks}, {b: list(g.pred(b)) for b in g.blocks}, sorted(g.reachable)) != (ref[0], ref[1], ref[2], ref[3]):
            return [f"{name}: graph differs"]
        for vp in VPS:
            du = DU.extract(program, vp)
            r = REF[name][vp]
            if [(d.did, d.var, d.instr) for d in du.defs] != r["defs"] or [(u.uid, u.var, u.instr) for u in du.uses] != r["uses"] or [v.vid for v in du.vars] != r["vars"]:
                return [f"{name}[{vp}]: definitions / uses differ"]
            for d in du.defs:
                if g.block_of(d.instr) != d.block:
                    return [f"{name}: a definition's block is wrong"]
    return bad


def _facts_battery(short: str, only_default: bool = False) -> list[str]:
    kind, bounds = SPEC[short]
    for name, program, _ in CORPUS:
        g = DU.graph_of(program)
        for vp in VPS:
            for b in bounds[-1:] if only_default else bounds:
                res = A.solve(program, kind, vp, b)
                if not compare_facts(res, REF[name][vp]["facts"][(short, b)], g):
                    return [f"{name}[{vp},{short},{b}]: facts differ"]
                if not res.converged:
                    return [f"{name}[{vp},{short},{b}]: not converged"]
        # the DEFAULT boundary (none given) must be the documented one: empty entry for reaching definitions, observable final state for liveness
        dflt = A.solve(program, kind, vp)
        want = "EMPTY" if short == "RD" else "OBSERVABLE FINAL STATE"
        if dflt.boundary != want or not compare_facts(dflt, REF[name][vp]["facts"][(short, want)], g):
            return [f"{name}[{vp},{short}]: the default boundary is not {want}"]
    return []


def battery_rd() -> list[str]:
    return _facts_battery("RD")


def battery_lv() -> list[str]:
    return _facts_battery("LV")


def battery_worklist() -> list[str]:
    CNT = prog(LOOP)
    rc = A.solve(CNT, MD.RD)
    bad = []
    if [(s.n, s.block, s.changed, s.enqueued) for s in rc.steps] != [(1, "B0", True, ()), (2, "B1", True, ()), (3, "B2", True, ("B1",)), (4, "B3", True, ()), (5, "B1", True, ("B2", "B3")), (6, "B2", False, ()),
                                                                     (7, "B3", True, ())] or rc.status != MD.CONVERGED:
        bad.append("the hand-stated worklist trace differs")
    lc = A.solve(CNT, MD.LV, boundary="EMPTY")
    if [(s.block, s.changed) for s in lc.steps][0] != ("B3", False) or lc.status != MD.CONVERGED or lc.order != ("B3", "B2", "B1", "B0"):
        bad.append("the backward trace / order differs")
    if A.facts_after(rc, 3)[("B1", "IN")] != frozenset({"D1"}):
        bad.append("facts_after replay differs")
    sl = A.solve(CNT, MD.RD, policy=MD.AnalysisPolicy(safety_limit=3))
    if sl.status != MD.SAFETY_LIMIT or sl.converged:
        bad.append("the safety limit was reported as convergence")
    for name, program, _ in CORPUS[:40]:
        r = A.solve(program, MD.RD)
        if A.fixed_point_violations(program, r) or not A.validate(program, r).valid:
            bad.append(f"{name}: the converged result is not a valid fixed point")
            break
        if r.steps and r.steps[-1].pending_after:
            bad.append(f"{name}: converged with pending blocks")
            break
    return bad


def battery_validator() -> list[str]:
    bad = []
    for pid, kind, bnd in (("a13_kill_const", MD.RD, None), ("ir_countdown", MD.RD, None), ("a13_else_use", MD.LV, "EMPTY"), ("ir_loop", MD.LV, "EMPTY"), ("a13_branch", MD.RD, None)):
        program = F.program_of(pid)
        for fb in FL.enumerate_faults(program, kind, bnd):
            v = A.validate(program, fb.faulty)
            if fb.faulty.digest() != fb.truth.digest() and not v.codes():
                bad.append(f"{pid}: the validator accepted a faulty result of fault {fb.fault}")
                return bad
    p = F.program_of("a13_kill_const")
    if not A.validate(p, A.solve(p, MD.RD)).valid:
        bad.append("the validator rejected a faithful result")
    return bad


EXPL = prog(DIAMOND)
EXPL_RD, EXPL_LV = None, None


def battery_prov() -> list[str]:
    rd, lv = A.solve(EXPL, MD.RD), A.solve(EXPL, MD.LV, boundary="EMPTY")
    bad = []
    e1 = A.explain(EXPL, rd, "B2", "IN", "D2")
    if [w for w, _ in e1.chain] != ["B2 IN", "B1 OUT"] or "predecessor B1" not in e1.chain[0][1] or "GENERATES" not in e1.chain[1][1] or e1.introduced_at != 3:
        bad.append("explain D2 in B2 IN")
    e2 = A.explain(EXPL, rd, "B2", "IN", "D1")
    if "predecessor B0" not in e2.chain[0][1] or "B1" in e2.chain[0][1] or e1.lines == e2.lines:
        bad.append("explain D1 in B2 IN")
    e3 = A.why_not(EXPL, rd, "B1", "OUT", "D1")
    if e3.present or "KILLS" not in e3.chain[0][1] or "instruction 6" not in e3.chain[0][1]:
        bad.append("why not D1 out of B1")
    e4 = A.explain(EXPL, lv, "B0", "OUT", "S_1")
    if "successor B2" not in e4.chain[0][1] or "USES" not in e4.chain[1][1] or "instruction 8" not in e4.chain[1][1]:
        bad.append("explain S_1 live out of B0")
    e6 = A.why_not(EXPL, lv, "B1", "IN", "S_1")
    if "DEFINES" not in e6.chain[0][1] or "instruction 6" not in e6.chain[0][1]:
        bad.append("why not S_1 live into B1")
    cnt = prog(LOOP)
    rc = A.solve(cnt, MD.RD)
    if A.introduced_at(rc, "B1", "IN", "D2") != 5 or A.introduced_at(rc, "B1", "IN", "D1") != 2:
        bad.append("the introduction step of a fact on a cycle")
    return bad


def battery_fresh() -> list[str]:
    p = prog(DIAMOND)
    rd = A.solve(p, MD.RD)
    rec = A.record_of(rd)
    edited = replace(p, instructions=tuple(list(p.instructions[:6]) + [ir.const("t2", 3)] + list(p.instructions[7:])))
    cfgc = replace(p, instructions=tuple(list(p.instructions) + [ir.label("L_new")]))
    bad_rec = A.record_of(FL.build(F.program_of("a13_kill_const"), MD.RD, FL.MISSING_KILL).faulty)
    tam = {**rec, "cfg": "tampered"}
    got = [A.freshness(tam, p), A.freshness(rec, p), A.freshness(None, p), A.freshness(rec, edited), A.freshness(rec, cfgc), A.freshness({**rec, "version": "V0"}, p), A.freshness(rec, p, MD.LV),
           A.freshness(bad_rec, F.program_of("a13_kill_const")), A.validate(edited, rd).codes()[:1]]
    want = [MD.STALE, MD.CURRENT, MD.UNVERIFIED, MD.STALE, MD.STALE, MD.REQUIRES_REANALYSIS, MD.REQUIRES_REANALYSIS, MD.REQUIRES_VERIFICATION, ("PROGRAM_FINGERPRINT",)]
    return [f"freshness {k}: {g}" for k, (g, w) in enumerate(zip(got, want)) if g != w]


def battery_bridge() -> list[str]:
    bad = []
    kc = F.program_of("a13_kill_const")
    rd = A.solve(kc, MD.RD)
    ix = FL.locate(kc, D.GLOBAL_CONST, "x", -1)
    chk = D.check(kc, D.GLOBAL_CONST, ix, rd)
    tc = F.program_of("a13_two_consts")
    chk2 = D.check(tc, D.GLOBAL_CONST, FL.locate(tc, D.GLOBAL_CONST, "x", -1), A.solve(tc, MD.RD))
    ds = F.program_of("a13_dead_store")
    lv = A.solve(ds, MD.LV)
    fv = F.program_of("a13_final_value")
    got = (chk.classification, chk2.classification, chk2.failed()[0].pid if chk2.failed() else None, D.check(ds, D.DEAD_STORE, 1, lv).classification, D.check(ds, D.DEAD_STORE, 10, lv).classification,
           D.check(fv, D.DEAD_STORE, 1, A.solve(fv, MD.LV)).classification, D.check(fv, D.DEAD_STORE, 1, A.solve(fv, MD.LV, boundary="EMPTY")).classification,
           D.check(kc, D.GLOBAL_CONST, 0, rd).classification)
    want = ("SAFE", "UNSAFE", "SAME_CONSTANT", "SAFE", "UNSAFE", "UNSAFE", "UNSAFE", "NOT APPLICABLE")
    if got != want:
        bad.append(f"decision table: {got}")
    stale = replace(kc, instructions=tuple(list(kc.instructions[:2]) + [ir.const("t1", 9)] + list(kc.instructions[3:])))
    ok, why, _ = D.authorize(stale, rd)
    ck = D.check(stale, D.GLOBAL_CONST, ix, rd)
    if ok or why != MD.STALE or ck.classification != MD12.UNSAFE:
        bad.append("a stale analysis authorised a decision")
    fb = FL.build(kc, MD.RD, FL.MISSING_KILL)
    if D.authorize(kc, fb.faulty)[0]:
        bad.append("an unverified (faulty) analysis authorised a decision")
    if not D.judge(kc, D.GLOBAL_CONST, ix, rd).sound:
        bad.append("a sound decision was judged unsound")
    lc = FL.build_case("missed_edge")
    if lc.decision_sound or not lc.judgement.evaluation or lc.judgement.evaluation.behavior_status != "DIFFERENT":
        bad.append("the unsafe optimization from a wrong analysis was not caught")
    un = prog(("READ t0, S_1", "PRINT t0"))
    nc = prog(("CONST t0, 1", "WRITE S_1, t0", "READ t1, S_1", "CONST t2, 2", "BIN t3, t1, +, t2", "WRITE S_1, t3", "READ t4, S_1", "PRINT t4"))
    sh = PR.prepare(chr(10).join(("int a = 0;", "{", "    int y = 1;", "    y = 2;", "    print(y);", "}", "print(a);"))).program
    sc0 = sh.scope_of_instr[0]
    sh2 = replace(sh, scope_of_instr=tuple(sc0 for _ in sh.scope_of_instr))
    ys = [i for i, x in enumerate(sh2.instructions) if x.kind == ir.WRITE and not sh2.active_at(i, x.a.sid)]
    yr = [i for i, x in enumerate(sh2.instructions) if x.kind == ir.READ and isinstance(x.a, ir.Sym) and not sh2.active_at(i, x.a.sid)]
    if not ys or not yr:
        bad.append("the out-of-scope fixture has no inactive access")
    else:
        ca = D.check(sh2, D.GLOBAL_CONST, yr[0], A.solve(sh2, MD.RD))
        cb = D.check(sh2, D.DEAD_STORE, ys[0], A.solve(sh2, MD.LV))
        if "SYMBOL_ACTIVE" not in [x.pid for x in ca.failed()] or ca.classification != MD12.UNSAFE:
            bad.append(f"a constant read of an out-of-scope symbol: {ca.classification}")
        if "SYMBOL_ACTIVE" not in [x.pid for x in cb.failed()] or cb.classification != MD12.UNSAFE:
            bad.append(f"a dead store to an out-of-scope symbol: {cb.classification}")
    stale_lv = A.solve(ds, MD.LV)
    ds_edit = replace(ds, instructions=tuple(list(ds.instructions[:1]) + [ir.const("t77", 4)] + list(ds.instructions[1:])), scope_of_instr=tuple(list(ds.scope_of_instr[:1]) + [ds.scope_of_instr[0]] + list(ds.scope_of_instr[1:])))
    cs = D.check(ds_edit, D.DEAD_STORE, 2, stale_lv)
    if cs.classification != MD12.UNSAFE or "ANALYSIS_CURRENT" not in [x.pid for x in cs.failed()]:
        bad.append(f"a dead store judged from a stale analysis: {cs.classification}")
    cu = D.check(un, D.GLOBAL_CONST, 0, A.solve(un, MD.RD))
    cn = D.check(nc, D.GLOBAL_CONST, 6, A.solve(nc, MD.RD))
    if cu.classification != MD12.UNSAFE or [x.pid for x in cu.failed()][:1] != ["HAS_REACHING_DEFINITION"]:
        bad.append(f"a read of a never-initialised variable: {cu.classification}")
    if cn.classification != MD12.UNSAFE or "ALL_STORE_CONSTANTS" not in [x.pid for x in cn.failed()]:
        bad.append(f"a reaching definition that is not a constant store: {cn.classification}")
    return bad


def battery_faults() -> list[str]:
    bad = []
    for pid, kind, bnd in (("a13_kill_const", MD.RD, None), ("a13_else_use", MD.LV, "EMPTY"), ("ir_countdown", MD.RD, None)):
        program = F.program_of(pid)
        for fb in FL.enumerate_faults(program, kind, bnd):
            right = FL.FAULT_META[fb.fault][4]
            if not FL.repair_complete(fb, [right]):
                bad.append(f"{pid}: the right fix for {fb.fault} did not repair it")
                return bad
            if FL.repaired_result(fb, ["use_union"]).digest() == fb.truth.digest() and right != "use_union":
                bad.append(f"{pid}: a wrong fix repaired {fb.fault}")
                return bad
            if fb.divergence != A.first_divergence(fb.truth, fb.faulty) or fb.divergence is None:
                bad.append(f"{pid}: the first divergence of {fb.fault}")
                return bad
    return bad


def battery_state() -> list[str]:
    bad = []
    p = replace(prog(DIAMOND))
    PRIVATE.add(id(p))
    before = (p.texts(), p.scope_of_instr)
    A.solve(p, MD.RD)
    A.solve(p, MD.LV)
    if (p.texts(), p.scope_of_instr) != before:
        bad.append("solving mutated its program")
    a = A.solve_cached(F.program_of("a13_final_value"), MD.LV, "symbols", "EMPTY")
    b = A.solve_cached(F.program_of("a13_final_value"), MD.LV, "symbols", None)
    if a.digest() == b.digest() or a.boundary == b.boundary:
        bad.append("the cache ignored the boundary")
    first = [FL.build_case(cid).submitted.digest() for cid in FL.CASE_IDS]
    FL.build_case(FL.CASE_IDS[3])
    second = [FL.build_case(cid).submitted.digest() for cid in reversed(FL.CASE_IDS)][::-1]
    if first != second:
        bad.append("case contamination")
    return bad


COMPONENTS = {"defuse": battery_defuse, "rd": battery_rd, "lv": battery_lv, "worklist": battery_worklist, "validator": battery_validator, "prov": battery_prov, "fresh": battery_fresh, "bridge": battery_bridge,
              "faults": battery_faults, "state": battery_state}


def battery(components=tuple(COMPONENTS)) -> list[str]:
    out: list[str] = []
    for k in components:
        try:
            out += [f"[{k}] {x}" for x in COMPONENTS[k]()]
        except Exception as exc:  # noqa: BLE001 - a mutant that makes production crash is DETECTED, not hidden
            out.append(f"[{k}] production raised {type(exc).__name__}: {exc}")
        if out:
            return out
    return out


# ---------------------------------------------------------------------------------------------------- the mutants
ORIG = {n: getattr(DU, n) for n in ("raw_effects", "extract")}
ORIG_CTX = A.make_ctx
ORIG_FRESH = A.freshness
ORIG_STEP = A.step
ORIG_RESULT = A.result_of
ORIG_CHECK = D.check


def m_raw(fn):
    return lambda: patched("raw_effects", fn, (DU,))


def raw_missing_def(ins):
    d, u = ORIG["raw_effects"](ins)
    return (None if ins.kind == ir.WRITE else d), u


def raw_phantom_def(ins):
    d, u = ORIG["raw_effects"](ins)
    return (("symbol", ins.a.sid) if ins.kind == ir.READ and isinstance(ins.a, ir.Sym) else d), u


def raw_missing_use(ins):
    d, u = ORIG["raw_effects"](ins)
    return d, tuple(x for x in u if not (ins.kind == ir.READ and x[0] == "symbol"))


def raw_phantom_use(ins):
    d, u = ORIG["raw_effects"](ins)
    return d, (u + (("symbol", ins.a.sid),) if ins.kind == ir.WRITE and isinstance(ins.a, ir.Sym) and ("symbol", ins.a.sid) not in u else u)


def raw_collapse(ins):
    d, u = ORIG["raw_effects"](ins)
    fix = lambda x: ("symbol", "S_1") if x is not None and x[0] == "symbol" else x      # noqa: E731
    return fix(d), tuple(dict.fromkeys(fix(x) for x in u))


def extract_shift(kind):
    def run(program, vp="symbols"):
        du = ORIG["extract"](program, vp)
        n = len(program.instructions)
        if kind == "instr":
            return replace(du, defs=tuple(replace(d, instr=min(n - 1, d.instr + 1)) for d in du.defs))
        g = DU.graph_of(program)
        return replace(du, defs=tuple(replace(d, block=g.blocks[(g.blocks.index(d.block) + 1) % len(g.blocks)]) for d in du.defs))
    return lambda: patched("extract", run, (DU, A, D, FL))


def ctx_mod(fn):
    def make(program, kind, vars_policy="symbols", boundary=None, policy=A.FAITHFUL):
        return fn(ORIG_CTX(program, kind, vars_policy, boundary, policy), kind)
    return lambda: patched("make_ctx", make, (A,))


def tweak_transfer(fn):
    def go(ctx, kind):
        return replace(ctx, transfer=tuple((b, fn(b, g_, r_, ctx, kind)) for b, (g_, r_) in ctx.transfer))
    return go


def first_var(ctx, kind):
    return sorted(A.domain_of(ctx.program, kind, ctx.vars))[:1]


def dom(ctx, kind):
    return A.domain_of(ctx.program, kind, ctx.vars)


MUTANTS: list[tuple[str, str, str, tuple, object]] = [
    ("du-missing-definition", "def / use", "a WRITE defines nothing", ("defuse",), m_raw(raw_missing_def)),
    ("du-phantom-definition", "def / use", "a READ also defines its symbol", ("defuse",), m_raw(raw_phantom_def)),
    ("du-missing-use", "def / use", "a READ does not use its symbol", ("defuse",), m_raw(raw_missing_use)),
    ("du-phantom-use", "def / use", "a WRITE also uses its symbol", ("defuse",), m_raw(raw_phantom_use)),
    ("du-symbol-identity-collapsed", "def / use", "every symbol is the same variable (identity by a collapsed key, shadowing lost)", ("defuse",), m_raw(raw_collapse)),
    ("du-instruction-ownership", "def / use", "every definition is attributed to the next instruction", ("defuse",), extract_shift("instr")),
    ("du-block-ownership", "def / use", "every definition is attributed to the next block", ("defuse",), extract_shift("block")),
    ("rd-missing-gen", "reaching defs", "no block generates its definitions", ("rd",), ctx_mod(lambda x, k: replace(x, transfer=tuple((b, (frozenset(), r_)) for b, (g_, r_) in x.transfer)) if k == MD.RD else x)),
    ("rd-extra-gen", "reaching defs", "every block also generates the first definition", ("rd",), ctx_mod(lambda x, k: replace(x, transfer=tuple((b, (g_ | frozenset(sorted(dom(x, k))[:1]), r_)) for b, (g_, r_) in x.transfer)) if k == MD.RD else x)),
    ("rd-missing-kill", "reaching defs", "no block kills anything", ("rd",), ctx_mod(lambda x, k: replace(x, transfer=tuple((b, (g_, frozenset())) for b, (g_, r_) in x.transfer)) if k == MD.RD else x)),
    ("rd-extra-kill", "reaching defs", "every block kills every definition it does not generate", ("rd",), ctx_mod(lambda x, k: replace(x, transfer=tuple((b, (g_, dom(x, k) - g_)) for b, (g_, r_) in x.transfer)) if k == MD.RD else x)),
    ("rd-missed-predecessor", "reaching defs", "the merge drops the last predecessor", ("rd",), ctx_mod(lambda x, k: replace(x, nbrs=tuple((b, n[:-1]) for b, n in x.nbrs)) if k == MD.RD else x)),
    ("rd-spurious-predecessor", "reaching defs", "every block also merges from the entry block", ("rd",), ctx_mod(lambda x, k: replace(x, nbrs=tuple((b, tuple(dict.fromkeys(n + (x.g.blocks[0],)))) for b, n in x.nbrs)) if k == MD.RD else x)),
    ("rd-wrong-merge", "reaching defs", "an intersection instead of a union", ("rd",), ctx_mod(lambda x, k: replace(x, merge=MD.INTERSECTION) if k == MD.RD else x)),
    ("rd-nothing-preserved", "reaching defs", "a block passes on only what it generates", ("rd",), ctx_mod(lambda x, k: replace(x, transfer=tuple((b, (g_, dom(x, k))) for b, (g_, r_) in x.transfer)) if k == MD.RD else x)),
    ("lv-missing-use", "liveness", "no block uses anything", ("lv",), ctx_mod(lambda x, k: replace(x, transfer=tuple((b, (frozenset(), r_)) for b, (g_, r_) in x.transfer)) if k == MD.LV else x)),
    ("lv-extra-use", "liveness", "every block also uses the first variable", ("lv",), ctx_mod(lambda x, k: replace(x, transfer=tuple((b, (g_ | frozenset(sorted(dom(x, k))[:1]), r_)) for b, (g_, r_) in x.transfer)) if k == MD.LV else x)),
    ("lv-missing-def", "liveness", "no block defines anything", ("lv",), ctx_mod(lambda x, k: replace(x, transfer=tuple((b, (g_, frozenset())) for b, (g_, r_) in x.transfer)) if k == MD.LV else x)),
    ("lv-extra-def", "liveness", "every block defines every variable", ("lv",), ctx_mod(lambda x, k: replace(x, transfer=tuple((b, (g_, dom(x, k))) for b, (g_, r_) in x.transfer)) if k == MD.LV else x)),
    ("lv-wrong-successor", "liveness", "the merge uses the predecessors instead of the successors", ("lv",), ctx_mod(lambda x, k: replace(x, nbrs=tuple((b, x.g.pred(b)) for b, n in x.nbrs)) if k == MD.LV else x)),
    ("lv-wrong-merge", "liveness", "an intersection instead of a union", ("lv",), ctx_mod(lambda x, k: replace(x, merge=MD.INTERSECTION) if k == MD.LV else x)),
    ("lv-use-killed-by-def", "liveness", "the backward transfer subtracts the DEF after adding the USE ((OUT u USE) - DEF)", ("lv",), lambda: patched_attr(A.Ctx, "apply", lambda self, b, s: ((dict(self.transfer)[b][0] | s) - dict(self.transfer)[b][1]) if self.kind == MD.LV else dict(self.transfer)[b][0] | (s - dict(self.transfer)[b][1]))),
    ("lv-in-out-swapped", "liveness", "the result reports LIVE-IN as LIVE-OUT and vice versa", ("lv",), lambda: patched("result_of", lambda ctx, st, bnd: (lambda r: replace(r, block_in=r.block_out, block_out=r.block_in) if r.kind == MD.LV else r)(ORIG_RESULT(ctx, st, bnd)), (A,))),
    ("dir-forward-for-liveness", "direction", "liveness runs forward", ("lv",), lambda: patched_item(A.DIRECTION, MD.LV, MD.FORWARD)),
    ("dir-backward-for-reaching", "direction", "reaching definitions run backward", ("rd",), lambda: patched_item(A.DIRECTION, MD.RD, MD.BACKWARD)),
    ("boundary-wrong-entry", "boundary", "the entry boundary of reaching definitions is every definition", ("rd",), lambda: patched_item(A.DEFAULT_BOUNDARY, MD.RD, MD.BOUNDARY_ALL)),
    ("boundary-wrong-exit", "boundary", "the exit boundary of liveness is empty", ("lv",), lambda: patched_item(A.DEFAULT_BOUNDARY, MD.LV, MD.BOUNDARY_EMPTY)),
    ("transfer-use-ordering", "transfer", "a variable defined before its use inside a block still counts as used by the block", ("lv",), lambda: patched("effects_of", lambda program, vp="symbols": (lambda fx: replace(fx, use=tuple((b, u | dict(fx.defs)[b]) for b, u in fx.use)))(A.effects_of.__wrapped__(program, vp)), (A,))),
    ("wl-skip-changed-neighbour", "worklist", "only the first dependent is re-enqueued", ("worklist", "rd"), lambda: patched_attr(A.Ctx, "dependents", lambda self, b: dict(self.deps)[b][:1])),
    ("wl-never-reenqueue", "worklist", "a changed block never re-enqueues anyone", ("worklist", "rd"), lambda: patched_attr(A.Ctx, "dependents", lambda self, b: ())),
    ("wl-wrong-neighbour", "worklist", "the neighbours it depends on are re-enqueued instead of its dependents", ("worklist", "rd"), lambda: patched_attr(A.Ctx, "dependents", lambda self, b: dict(self.nbrs)[b])),
    ("wl-wrong-block", "worklist", "the LAST pending block is processed first", ("worklist", "rd"), lambda: patched("step", lambda ctx, st: (lambda r: replace(r, pending=tuple(reversed(r.pending))))(ORIG_STEP(ctx, replace(st, pending=tuple(reversed(st.pending))))) if not st.done else st, (A,))),
    ("fp-stop-and-claim", "fixed point", "stop after two blocks and report convergence", ("worklist", "rd"), lambda: patched("step", lambda ctx, st: replace(st, stopped=MD.CONVERGED) if (st.count >= 2 and st.pending) else ORIG_STEP(ctx, st), (A,))),
    ("fp-stop-one-early", "fixed point", "the last pending block is never processed", ("worklist", "rd"), lambda: patched("step", lambda ctx, st: replace(st, stopped=MD.CONVERGED) if (len(st.pending) == 1 and st.count > 0 and not st.done) else ORIG_STEP(ctx, st), (A,))),
    ("fp-continue-after-stable", "fixed point", "one extra block processing after the worklist is empty", ("worklist",), lambda: patched("step", lambda ctx, st: (lambda r: ORIG_STEP(ctx, replace(r, pending=(ctx.order[0],), stopped=None)) if (r.stopped == MD.CONVERGED and not st.done and r.count >= 1) else r)(ORIG_STEP(ctx, st)), (A,))),
    ("fp-safety-limit-is-convergence", "fixed point", "hitting the safety limit is reported as CONVERGED", ("worklist",), lambda: patched("SAFETY_LIMIT", MD.CONVERGED, (A,))),
    ("stale-ignores-program", "stale", "freshness and validation do not compare the program fingerprint", ("fresh",), lambda: patched("program_fp", lambda program: "const", (A, DU))),
    ("stale-ignores-cfg", "stale", "freshness does not compare the recorded control-flow graph", ("fresh",), lambda: patched("freshness", lambda record, program, kind=None, vars_policy=None: ORIG_FRESH({**record, "cfg": DU.graph_of(program).fp} if record else record, program, kind, vars_policy), (A, D))),
    ("val-accepts-anything", "validation", "the validator accepts every result", ("validator",), lambda: patched("validate", lambda program, result, kind=None: MD.Validation(True, ()), (A, D))),
    ("val-always-current", "validation", "freshness is always CURRENT", ("fresh",), lambda: patched("freshness", lambda record, program, kind=None, vars_policy=None: MD.CURRENT, (A, D))),
    ("bridge-stale-authorises", "bridge", "authorize accepts any result", ("bridge",), lambda: patched("authorize", lambda program, result: (True, MD.CURRENT, ()), (D,))),
    ("prov-wrong-predecessor", "provenance", "the chain follows the LAST predecessor that carries the fact", ("prov",), lambda: patched("explain", lambda program, result, block, side, fact, _seen=frozenset(): __import__("components.compiler_construction.cc_arc13_analysis", fromlist=["x"]).__dict__["_explain_last"](program, result, block, side, fact), (A,))),
    ("prov-wrong-introduction", "provenance", "the introduction step is off by one", ("prov",), lambda: patched("introduced_at", lambda result, block, side, fact: (lambda n: None if n is None else n + 1)(PROV_ORIG(result, block, side, fact)), (A,))),
    ("state-cache-ignores-boundary", "state", "the cache is keyed without the boundary", ("state",), lambda: patched("solve_cached", lambda program, kind, vars_policy="symbols", boundary=None: A.solve(program, kind, vars_policy, None), (A,))),
    ("state-solve-mutates-program", "state", "solving overwrites its argument's instructions", ("state",), lambda: patched("solve", lambda program, kind, vars_policy="symbols", boundary=None, policy=A.FAITHFUL: (lambda r: (object.__setattr__(program, "instructions", tuple(program.instructions[:-1] + program.instructions[-1:] + (ir.label("L_x"),))) if id(program) in PRIVATE else None, r)[1])(SOLVE_ORIG(program, kind, vars_policy, boundary, policy)), (A,))),
    ("state-case-contamination", "state", "building a case returns the previous case's submitted analysis", ("state",), lambda: patched("build_case", CONTAM, (FL,))),
]
PROV_ORIG = A.introduced_at
SOLVE_ORIG = A.solve
BUILD_ORIG = FL.build_case
_last: dict = {}


def CONTAM(case_id):
    got = BUILD_ORIG(case_id)
    prev = _last.get("v")
    _last["v"] = got
    return replace(got, submitted=prev.submitted) if prev is not None and prev.case.case_id != case_id and case_id in ("missed_edge", "early_stop") else got


def _explain_last(program, result, block, side, fact):
    """A wrong provenance: the chain follows the LAST carrying neighbour instead of the first (installed only by the mutant)."""
    ex = ORIG_EXPLAIN(program, result, block, side, fact)
    g = DU.graph_of(program)
    if result.kind == MD.RD and side == "IN":
        srcs = [p for p in g.pred(block) if fact in result.OUT(p)]
        if len(srcs) >= 1:
            return replace(ex, chain=((ex.chain[0][0], ex.chain[0][1].replace(srcs[0], srcs[-1] + "?")),) + ex.chain[1:], lines=ex.lines)
    return replace(ex, chain=tuple((w, "the fact is here") for w, _ in ex.chain))


ORIG_EXPLAIN = A.explain
A._explain_last = _explain_last


def skipping_decision(rule, pid):
    def run(program, rl, index, result, *, require_current=True):
        ch = ORIG_CHECK(program, rl, index, result, require_current=require_current)
        if rl != rule or ch.classification == MD12.NOT_APPLICABLE:
            return ch
        pre = tuple(replace(p, holds=True) if p.pid == pid and p.holds is False else p for p in ch.preconditions)
        return replace(ch, preconditions=pre, classification=MD12.SAFE if all(p.holds for p in pre) else MD12.UNSAFE)
    return lambda: patched("check", run, (D,))


for rule in D.DECISIONS:
    for pid, _ in D.DECISION_PRECONDITIONS[rule]:
        if pid not in D.PATTERN_IDS[rule]:
            MUTANTS.append((f"ignore-{rule}-{pid}", "bridge preconditions", f"{rule}: the precondition {pid} is never checked", ("bridge",), skipping_decision(rule, pid)))

# ---------------------------------------------------------------------------------------------------- 1. the unmutated production passes the whole battery with zero discrepancies
with env():
    clean = battery()
c.check(f"1.1: the unmutated production passes the whole battery ({len(CORPUS)} programs x 2 variable policies x every boundary, the worklist trace, the validator, provenance, freshness, the bridge, repairs, state) with ZERO discrepancies", not clean, "; ".join(clean[:3]))
c.check("1.2: the battery has all ten components", set(COMPONENTS) == {"defuse", "rd", "lv", "worklist", "validator", "prov", "fresh", "bridge", "faults", "state"})


def snapshot() -> dict:
    shared = {("corpus", n): p for n, p, _ in CORPUS}
    shared.update({("fixture", pid): F.program_of(pid) for pid in F.PROGRAMS})
    return {"progs": {k: (p.texts(), O_fp(p), p.scope_of_instr, p.symbol_cells) for k, p in shared.items()}, "objs": shared, "ref": {n: REF[n]["symbols"]["defs"] for n in REF}}


def O_fp(p):
    return DU.program_fp(p)


SNAP = snapshot()

# ---------------------------------------------------------------------------------------------------- 2. every mutant is killed
survivors, killed, by_family = [], 0, {}
for mid, family, desc, comps, make in MUTANTS:
    with env():
        with make():
            clear_caches()
            found = battery(comps + tuple(k for k in COMPONENTS if k not in comps))
    fam = by_family.setdefault(family, [0, 0])
    fam[1] += 1
    if found:
        killed += 1
        fam[0] += 1
    else:
        survivors.append(f"{mid} ({desc})")
total = len(MUTANTS)
c.check(f"2.1: all {total} mutants in {len(by_family)} families are KILLED by the battery", not survivors, "; ".join(survivors[:5]))
print("mutants per family (killed / total):", {k: tuple(v) for k, v in by_family.items()})
c.check("2.2: the PRECONDITION family has one mutant for every non-pattern precondition of both analysis-guided decisions", sum(1 for m in MUTANTS if m[1] == "bridge preconditions") == sum(len(D.DECISION_PRECONDITIONS[r]) - len(D.PATTERN_IDS[r]) for r in D.DECISIONS))
c.check("2.3: the matrix covers every family the specification names (def/use, reaching definitions, liveness, direction, boundary, transfer, worklist, fixed point, stale, optimization hand-off)",
        {"def / use", "reaching defs", "liveness", "direction", "boundary", "transfer", "worklist", "fixed point", "stale", "bridge", "bridge preconditions"} <= set(by_family))

# ---------------------------------------------------------------------------------------------------- 3. the harness is restored, and mutation candidates cannot alter cached / shared program objects
with env():
    after = battery()
c.check("3.1: after all mutants the production modules are exactly as before (the battery passes again)", not after, "; ".join(after[:3]))
now = snapshot()
changed_progs = [k for k, v in SNAP["progs"].items() if now["progs"][k] != v or now["objs"][k] is not SNAP["objs"][k]]
c.check(f"3.2: after all {total} mutants every one of the {len(SNAP['progs'])} cached / shared program objects is the SAME object with the same instructions, fingerprint, scopes and bindings", not changed_progs, str(changed_progs[:3]))
c.check("3.3: the reference's precomputed facts are unchanged (no mutant reached the reference side)", now["ref"] == SNAP["ref"] and all(REF[n]["symbols"]["defs"] == SNAP["ref"][n] for n in REF))
shared = F.program_of("a13_kill_const")
bt, bf = shared.texts(), DU.program_fp(shared)
with env(), patched("solve", lambda program, kind, vars_policy="symbols", boundary=None, policy=A.FAITHFUL: (lambda r: (object.__setattr__(program, "instructions", program.instructions + (ir.label("L_x"),)) if id(program) in PRIVATE else None, r)[1])(SOLVE_ORIG(program, kind, vars_policy, boundary, policy)), (A,)):
    A.solve(shared, MD.RD)
c.check("3.4: the in-place mutant, run directly on a SHARED cached program, leaves it untouched: it acts only on registered private copies", shared.texts() == bt and DU.program_fp(shared) == bf)
private = replace(F.program_of("a13_kill_const"))
PRIVATE.add(id(private))
pre = private.texts()
with env(), patched("solve", lambda program, kind, vars_policy="symbols", boundary=None, policy=A.FAITHFUL: (lambda r: (object.__setattr__(program, "instructions", program.instructions + (ir.label("L_x"),)) if id(program) in PRIVATE else None, r)[1])(SOLVE_ORIG(program, kind, vars_policy, boundary, policy)), (A,)):
    A.solve(private, MD.RD)
c.check("3.5: ... and the same mutant DOES corrupt a registered private copy (so the isolation result is meaningful), while the shared original stays intact", private.texts() != pre and shared.texts() == bt)
PRIVATE.discard(id(private))
c.check("3.6: the private-copy registry holds no shared object", all(id(p) not in PRIVATE for p in SNAP["objs"].values()))

# ---------------------------------------------------------------------------------------------------- 4. defence in depth: the layers catch what a single broken layer lets through
fb = FL.build(F.program_of("ir_countdown"), MD.RD, FL.EARLY_STOP, nth=1)
p_ = fb.program
ix = FL.locate(p_, D.GLOBAL_CONST, "S_1", 0)
with env(), patched("freshness", lambda record, program, kind=None, vars_policy=None: MD.CURRENT, (A, D)):
    ok1 = D.authorize(p_, fb.faulty)[0]
with env(), patched("validate", lambda program, result, kind=None: MD.Validation(True, ()), (A, D)):
    ok2 = D.authorize(p_, fb.faulty)[0]
with env(), patched("freshness", lambda record, program, kind=None, vars_policy=None: MD.CURRENT, (A, D)), patched("validate", lambda program, result, kind=None: MD.Validation(True, ()), (A, D)):
    ok3 = D.authorize(p_, fb.faulty)[0]
c.check("4.1: an INCOMPLETE (early-stopped) analysis is refused by validation alone and by freshness alone; only a pipeline with BOTH layers broken would let it authorise a decision (and the bridge tests would catch that)", not ok1 and not ok2 and ok3)
c.finish()
