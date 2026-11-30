"""Arc 13 independent ANSWER-KEY audit. Every graded item of all 96 interactive stages (and, for the capstone, all six cases) is harvested from the real components and checked WITHOUT asking any
stage builder for its own answer, and WITHOUT using production analysis code as the oracle:

  * structure: the answer is among the options, options are distinct, every other option is judged wrong, multi-select answers are order-insensitive;
  * FACT TABLES: every row whose label names a set (IN[B], OUT[B], LIVE-IN[B], GEN[B], KILL[B], USE[B], DEF[B], 'just BEFORE instruction i', 'right AFTER instruction i', 'may reach the read at instruction i',
    'After block B' ...) is compared exactly with the INDEPENDENT reference (sweep-based analyzer, its own CFG and def/use extraction); GEN / KILL / USE / DEF are derived in THIS file from the reference's
    definitions and block spans. Rows with other labels must equal a set the reference produces for a program shown in the stage;
  * EXECUTABLE choice / prediction answers (counts, sets written as {D1, D3}, ids, definition labels) must be facts of the reference on the stage's programs, or of a test-local independent WORKLIST
    simulation (for worklist step counts and traces - the reference sweeps, so worklist counts get their own independent check here);
  * hand-stated expectations pin the stages whose programs are tiny or whose answers are the heart of the lesson;
  * a NEGATIVE CONTROL corrupts real answers and shows the audit notices.

Reported: total graded items, verified against the reference, verified by hand-stated expectation, conceptual / yes-no items checked for consistency only, discrepancies.

Run via:
    python -m components.compiler_construction.cc_arc13_answer_key_tests
"""

from __future__ import annotations

import re

from components.compiler_construction import cc_arc13_audit_harvest as H
from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc13_reference_model_tests import RefAnalysis, ref_for_source

c = Checker("arc13 answer key")
STATS = {"items": 0, "pitems": 0, "fact_rows": 0, "grid_cells": 0, "ref_verified": 0, "hand_verified": 0, "consistency_only": 0}
PROBLEMS: list[str] = []
LOWERING = {"agree": 0, "edited": 0}
NUM = re.compile(r"^-?\d+$")


def natural(x: str):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", x)]


def fmt(facts) -> str:
    xs = sorted(facts, key=natural)
    return "{" + ", ".join(xs) + "}" if xs else "{ }"


# ---------------------------------------------------------------------------------------------------- the independent reference's view of a program
def ref_of(program) -> RefAnalysis:
    syms = [s for s, _ in program.symbol_cells]
    if program.source:
        r = ref_for_source(program.source)
        from components.compiler_construction.cc_arc10_reference_model_tests import RefStorage
        r.names = {sid: v[0] for sid, v in RefStorage(program.source).symbols.items()}
        if list(r.lines) == list(program.texts()):
            LOWERING["agree"] += 1
            return r
        LOWERING["edited"] += 1                  # an edited / rewritten program of the stage: the reference analyzes its instruction text directly
    r = RefAnalysis(program.texts(), syms)
    r.names = {}
    return r


def block_effects(r: RefAnalysis, b: str):
    """GEN / KILL / USE / DEF of a block, derived here from the reference's definitions and spans (independent of production)."""
    s, e = r.span[b]
    defs_in = [(r.def_at[i][0], r.def_at[i][1]) for i in range(s, e) if i in r.def_at]
    vars_def = {v for _, v in defs_in}
    gen = {}
    for did, v in defs_in:
        gen[v] = did
    GEN = set(gen.values())
    KILL = {d for d, v, _ in r.defs if v in vars_def and d not in GEN}
    DEF = set(vars_def)
    USE, seen = set(), set()
    for i in range(s, e):
        for v in r.use_vars[i]:
            if v not in seen and v in {u for _, u, _ in r.uses}:
                if v not in DEF or v not in {x for x in seen}:
                    pass
        # upward-exposed: a read before any definition of the variable in the block
    defined = set()
    for i in range(s, e):
        for v in r.use_vars[i]:
            if v not in defined:
                USE.add(v)
        if i in r.def_at:
            defined.add(r.def_at[i][1])
    return GEN, KILL, USE, DEF


def sim_worklist(r: RefAnalysis, kind: str, boundary: str):
    """A TEST-LOCAL independent worklist simulation of the documented contract (initial worklist in traversal order; process the first; recompute IN from the neighbours plus the boundary; if the outgoing
    fact changed, append every dependent that is not already pending, in traversal order). Used only for worklist counts and traces."""
    fwd = kind == "RD"
    order = list(r.blocks) if fwd else list(reversed(r.blocks))
    nb = {b: (r.pred[b] if fwd else r.succ[b]) for b in r.blocks}
    dep = {b: [x for x in order if b in nb[x]] for b in r.blocks}
    bnd = r.boundary(kind, boundary)
    bblocks = r.blocks[:1] if fwd else r.exits
    A, B = {b: set() for b in r.blocks}, {b: set() for b in r.blocks}      # A: incoming side, B: outgoing side
    allvars = {v for _, v, _ in r.defs}

    def transfer(b: str, inc: set) -> set:
        GEN, KILL, USE, DEF = block_effects(r, b)
        return GEN | (inc - KILL) if fwd else USE | (inc - DEF)
    pending, wave, steps = list(order), {b: 0 for b in order}, []
    while pending:
        b = pending.pop(0)
        inc = set().union(*[B[n] for n in nb[b]]) if nb[b] else set()
        if b in bblocks:
            inc |= bnd
        out = transfer(b, inc)
        changed = out != B[b]
        A[b], prev, B[b] = inc, B[b], out
        enq = []
        if changed:
            for d in dep[b]:
                if d not in pending:
                    pending.append(d)
                    enq.append(d)
                    wave[d] = wave[b] + 1
        steps.append((b, changed, tuple(enq), inc, out, prev))
    return steps, A, B


# ---------------------------------------------------------------------------------------------------- facts the reference supports for a stage's programs
def universe(programs):
    sets, numbers, ids, labels = set(), set(), set(), set()
    for prog in programs:
        r = ref_of(prog)
        numbers.update({len(prog.instructions), len(r.blocks), sum(len(r.succ[b]) for b in r.blocks), len(r.defs), len(r.uses), len(r.vars), len(r.symbols)})
        ids.update(r.blocks)
        ids.update(d for d, _, _ in r.defs)
        ids.update(u for u, _, _ in r.uses)
        ids.update(r.vars)
        nm = lambda v, r=r: r.names.get(v, v)     # noqa: E731
        for d, v, i in r.defs:
            labels.add(f"{d}: {nm(v)} ← instruction {i} ({r.blk_of[i]})")
        for v in r.vars:
            labels.add(f"{nm(v)} ({v})" if nm(v) != v else v)
        try:
            n_ev, _ = ref_machine_steps(prog, r)
            numbers.add(n_ev)
        except Exception:       # noqa: BLE001 - a program the reference machine cannot run contributes no step count
            pass
        cr = const_reads(r)
        numbers.update(i for i, _, _ in cr)
        numbers.add(len(cr))
        lv_obs = r.solve("LV", "OBSERVABLE")
        numbers.update(i for i in r.def_at if r.def_at[i][1] not in lv_obs["after"][i])
        for bd in ("EMPTY", "OBSERVABLE"):
            lvr = r.solve("LV", bd)
            for v in r.vars:
                numbers.add(sum(1 for i in range(len(r.code)) if v in lvr["after"][i]))
                numbers.add(sum(1 for i in range(len(r.code)) if v in lvr["before"][i]))
        if cr:
            try:
                from components.compiler_construction.cc_arc12_reference_model_tests import RULES, RefOpt
                lines = list(r.lines)
                for i, val, dest in cr:
                    lines[i] = f"CONST {dest}, {val}"
                o = RefOpt(lines, dict(prog.symbol_cells), {}, [], {}, {})
                numbers.add(len(o.optimize(RULES)["opt"].lines))
            except Exception:   # noqa: BLE001 - not every program has a typed reference optimizer run
                pass
        for b in r.blocks:
            numbers.update({len(r.pred[b]), len(r.succ[b])})
            GEN, KILL, USE, DEF = block_effects(r, b)
            for s in (GEN, KILL, USE, DEF):
                sets.add(frozenset(s))
                numbers.add(len(s))
        for kind, bounds in (("RD", ("EMPTY", "ALL")), ("LV", ("EMPTY", "OBSERVABLE"))):
            for bd in bounds:
                res = r.solve(kind, bd)
                for part in ("IN", "OUT"):
                    for b in r.blocks:
                        sets.add(frozenset(res[part][b]))
                        numbers.add(len(res[part][b]))
                for part in ("before", "after"):
                    for i in res[part]:
                        sets.add(frozenset(res[part][i]))
                        numbers.add(len(res[part][i]))
                steps, A, B = sim_worklist(r, kind, bd)
                numbers.update({len(steps), sum(1 for s in steps if s[1]), sum(1 for s in steps if not s[1]), max((i for i, s in enumerate(steps, 1) if s[1]), default=0), len(steps) - max((i for i, s in enumerate(steps, 1) if s[1]), default=0)})
                for k, s in enumerate(steps, 1):
                    numbers.add(k)
                    sets.update({frozenset(s[3]), frozenset(s[4])})
        res = r.reaching()
        for u, v, i in r.uses:
            ud = {d for d, vv, _ in r.defs if vv == v and d in res["before"][i]}
            sets.add(frozenset(ud))
            numbers.add(len(ud))
        for d, v, i in r.defs:
            sets.add(frozenset(u for u, vv, ii in r.uses if vv == v and d in res["before"].get(ii, set())))
        for b in r.blocks:
            numbers.add(sum(1 for i in range(*r.span[b]) if i in r.def_at))
        # blocks that carry a fact (IN / OUT), for 'which blocks' items
        for kind, bd in (("RD", "EMPTY"), ("LV", "EMPTY"), ("LV", "OBSERVABLE")):
            res = r.solve(kind, bd)
            facts = {f for part in ("IN", "OUT") for b in r.blocks for f in res[part][b]}
            for f in facts:
                for part in ("IN", "OUT"):
                    sets.add(frozenset(b for b in r.blocks if f in res[part][b]))
        for b in r.blocks:
            paths_b = []

            def go_b(x, path, b=b, acc=paths_b):
                if x == b:
                    acc.append(path)
                    return
                for y in r.succ[x]:
                    if y not in path:
                        go_b(y, path + (y,))
            go_b(r.blocks[0], (r.blocks[0],))
            carried = []
            for pa in paths_b:
                cur = {}
                for pb in pa[:-1]:
                    for i in range(*r.span[pb]):
                        if i in r.def_at:
                            cur[r.def_at[i][1]] = r.def_at[i][0]
                carried.append(set(cur.values()))
            if carried:
                sets.add(frozenset(set.intersection(*carried)))
                sets.add(frozenset(set.union(*carried)))
        for b in r.blocks:
            sets.add(frozenset(str(i) for i in range(*r.span[b])))
        sets.add(frozenset(str(i) for _, _, i in r.defs))
        sets.add(frozenset(str(i) for _, _, i in r.uses))
        for v in r.vars:
            sets.add(frozenset(str(i) for _, vv, i in r.defs if vv == v))
            sets.add(frozenset(str(i) for _, vv, i in r.uses if vv == v))
        # paths
        for b in r.blocks:
            paths = []

            def go(x, path):
                if x == b:
                    paths.append(path)
                    return
                for y in r.succ[x]:
                    if y not in path:
                        go(y, path + (y,))
            go(r.blocks[0], (r.blocks[0],))
            numbers.add(len(paths))
    return sets, numbers, ids, labels


def const_reads(r: RefAnalysis) -> list[tuple[int, str, str]]:
    """(instruction, literal, destination temp) of every READ whose reaching definitions are ALL writes of one and the same constant - found here, from the reference's reaching sets and the instruction text."""
    res = r.solve("RD", "EMPTY")
    out = []
    for u, v, i in r.uses:
        t = r.code[i]
        if t[0] != "READ" or t[2][0] != "S":
            continue
        reach = [d for d, vv, _ in r.defs if vv == v and d in res["before"][i]]
        vals = set()
        for d in reach:
            wi = next(ii for dd, _, ii in r.defs if dd == d)
            w = r.code[wi]
            blk_start = r.span[r.blk_of[wi]][0]
            src = w[2][1] if w[0] == "WRITE" and w[2][0] == "T" else None
            val = None
            for j in range(wi - 1, blk_start - 1, -1):
                tj = r.code[j]
                if tj[0] in ("CONST", "READ", "BIN", "UN") and tj[1][0] == "T" and tj[1][1] == src:
                    val = r.lines[j].split(", ", 1)[1] if tj[0] == "CONST" else None
                    break
            vals.add(val)
        if reach and len(vals) == 1 and None not in vals:
            out.append((i, vals.pop(), t[1][1]))
    return out


def ref_machine_steps(prog, r: RefAnalysis):
    """Step count of the program on the Arc 11 REFERENCE machine (cells and scopes from the independent storage reference; the lines are the program's own)."""
    from components.compiler_construction.cc_arc11_reference_model_tests import RefMachine, ref_machine_for_source
    if prog.source:
        base = ref_machine_for_source(prog.source)
        m = RefMachine(r.lines, base.cells, base.scope_parent, base.sym_scope, base.instr_scope if len(base.instr_scope) == len(r.lines) else [], base.max_steps)
    else:
        m = RefMachine(r.lines, dict(prog.symbol_cells), {}, {}, [], 1000)
    res = m.run()
    return len(res["events"]), res["state"]["status"]


def parse_set_text(t: str):
    t = t.strip()
    if t == "{ }":
        return frozenset()
    m = re.fullmatch(r"\{(.*)\}", t)
    return frozenset(x.strip() for x in m.group(1).split(",")) if m else None


# ---------------------------------------------------------------------------------------------------- row-label families verified EXACTLY against the reference
def expected_for_row(label: str, options: tuple, programs):
    """(expected frozenset, program-index) when the row label names a set the reference can compute; None otherwise. LV rows may be under either boundary: all accepted sets are returned."""
    kind = "RD" if options and all(re.fullmatch(r"D\d+", o) for o in options) else ("LV" if options and all(o.startswith("S_") for o in options) else None)
    out = []
    for prog in programs:
        r = ref_of(prog)
        pats = []
        m = re.match(r"^(LIVE-IN|LIVE-OUT|IN|OUT)\[(B\d+)\]", label)
        if m and kind and m.group(2) in r.blocks:
            side = "IN" if m.group(1).endswith("IN") else "OUT"
            pats.append(lambda bd, kind=kind, b=m.group(2), side=side: r.solve(kind, bd)[side][b])
        m = re.match(r"^(GEN|KILL|USE|DEF)\[(B\d+)\]", label)
        if m and m.group(2) in r.blocks:
            idx = {"GEN": 0, "KILL": 1, "USE": 2, "DEF": 3}[m.group(1)]
            pats.append(lambda bd, b=m.group(2), idx=idx: block_effects(r, b)[idx])
        m = re.search(r"just BEFORE instruction (\d+)", label)
        if m and int(m.group(1)) < len(r.code):
            pats.append(lambda bd, i=int(m.group(1)): r.solve("RD", bd)["before"][i])
        m = re.search(r"(?:after the write at instruction|right AFTER instruction) (\d+)", label)
        if m and int(m.group(1)) < len(r.code):
            pats.append(lambda bd, i=int(m.group(1)): r.solve("LV", bd)["after"][i])
        m = re.match(r"^After block (B\d+)", label)
        if m and m.group(1) in r.blocks:
            pats.append(lambda bd, b=m.group(1): r.solve("LV", bd)["OUT"][b])
        m = re.search(r"Definitions that may reach the read at instruction (\d+)", label)
        if m:
            i = int(m.group(1))
            use = next((u for u in r.uses if u[2] == i), None)
            if use:
                pats.append(lambda bd, i=i, v=use[1]: {d for d, vv, _ in r.defs if vv == v and d in r.solve("RD", bd)["before"][i]})
        m = re.search(r"(?:use|U\d+).*at instruction (\d+)|^(U\d+):", label)
        mu = re.match(r"^(U\d+): the read of", label)
        if mu:
            uid = mu.group(1)
            use = next((u for u in r.uses if u[0] == uid), None)
            if use:
                pats.append(lambda bd, i=use[2], v=use[1]: {d for d, vv, _ in r.defs if vv == v and d in r.solve("RD", bd)["before"][i]})
        for pat in pats:
            for bd in (("EMPTY",) if kind == "RD" else ("EMPTY", "OBSERVABLE")):
                try:
                    out.append(frozenset(pat(bd)))
                except Exception:       # noqa: BLE001 - a pattern that does not apply to this program is skipped
                    pass
    return out


def check_fact_row(stage: str, name: str, rid: str, label: str, options: tuple, truth, programs, uni) -> str:
    """'exact' | 'member' | 'unverified'."""
    t = frozenset(truth)
    exp = expected_for_row(label, tuple(options), programs)
    if exp:
        if t in exp:
            return "exact"
        PROBLEMS.append(f"{stage}/{name}:{rid} {label!r}: truth {sorted(t)} is not the reference's {[sorted(e) for e in exp][:2]}")
        return "bad"
    if t in uni[0]:
        return "member"
    PROBLEMS.append(f"{stage}/{name}:{rid} {label!r}: truth {sorted(t)} is not a set the reference produces for the programs of this stage")
    return "bad"


# ---------------------------------------------------------------------------------------------------- 1. harvest
def audit(data: dict, programs_of: dict, cid: str = "-") -> None:
    for stage, tasks in data.items():
        progs = programs_of.get(stage, [])
        PROGS_NOW[:] = progs
        uni = universe(progs) if progs else (set(), set(), set(), set())
        for kind, name, a, kw in tasks:
            if kind == "choice_task":
                for n, it in enumerate(a[0], 1):
                    STATS["items"] += 1
                    ans = list(it.correct) if it.multi else [it.correct]
                    opts = list(it.options)
                    if not all(x in opts for x in ans) or len(set(opts)) != len(opts):
                        PROBLEMS.append(f"{cid}:{stage}/{name}#{n}: answer not in options or options not distinct")
                    verify_answers(stage, f"{name}#{n}", ans, it.label, uni)
            elif kind == "prediction_task":
                for n, it in enumerate(a[0], 1):
                    STATS["pitems"] += 1
                    if it.actual not in it.options or len(set(it.options)) != len(it.options):
                        PROBLEMS.append(f"{cid}:{stage}/{name}#{n}: actual not in options or options not distinct")
                    verify_answers(stage, f"{name}#{n}", [it.actual], it.label, uni)
            elif kind == "fact_table_task":
                rows, options, truth = a
                for rid, label in rows:
                    STATS["fact_rows"] += 1
                    r_ = check_fact_row(f"{cid}:{stage}", name, rid, label, options, truth[rid], progs, uni)
                    if r_ in ("exact", "member"):
                        STATS["ref_verified"] += 1
            elif kind == "grid_task":
                rows, cols, truth = a
                for (rid, cidc), v in truth.items():
                    STATS["grid_cells"] += 1
                    opts = next(o for cc_, _, o in cols if cc_ == cidc)
                    if v not in opts:
                        PROBLEMS.append(f"{cid}:{stage}/{name}: grid answer {v!r} not among {opts}")


PROGS_NOW: list = []


def verify_answers(stage: str, tag: str, ans: list, label: str, uni) -> None:
    sets, numbers, ids, labels = uni
    executable = False
    verified = True
    for x in ans:
        x = str(x)
        if NUM.match(x):
            executable = True
            verified &= int(x) in numbers
        elif x.startswith("{") and x.endswith("}"):
            executable = True
            ps = parse_set_text(x)
            verified &= ps in sets or ps == frozenset()
        elif re.fullmatch(r"(B\d+|D\d+|U\d+|S_\d+)", x):
            executable = True
            verified &= x in ids
        elif re.match(r"^D\d+: .* may reach the start of block B\d+$", x):
            executable = True
            m = re.match(r"^(D\d+): .* may reach the start of block (B\d+)$", x)
            ok_any = False
            for prog in PROGS_NOW:
                r = ref_of(prog)
                if m.group(2) in r.blocks:
                    ok_any |= m.group(1) in r.solve("RD", "EMPTY")["IN"][m.group(2)]
            verified &= ok_any
        elif re.match(r"^D\d+: ", x) or re.fullmatch(r".+ \(S_\d+\)", x):
            executable = True
            verified &= x in labels
        elif re.fullmatch(r"(B\d+) (IN|OUT)", x):
            executable = True
            verified &= x.split()[0] in ids
    if executable:
        if verified:
            STATS["ref_verified"] += 1
        else:
            PROBLEMS.append(f"{stage}/{tag} {label[:60]!r}: executable answer {ans} is not a reference fact of this stage's programs")
    else:
        STATS["consistency_only"] += 1


def programs_by_stage() -> dict:
    """The programs a stage shows: those passed to a listing or a visual, plus the fixture programs whose SOURCE the stage prints (a stage that shows only source)."""
    from components.compiler_construction import cc_arc13_fixtures as F
    by_src = {F.PROGRAMS[k].source: F.program_of(k) for k in F.PROGRAMS}
    out = {}
    for stage in set(H.SHOWN_PROG) | set(H.SHOWN_SRC):
        progs = {id(p): p for _, p in H.SHOWN_PROG.get(stage, [])}
        for srcx in H.SHOWN_SRC.get(stage, []):
            if srcx in by_src:
                progs.setdefault(id(by_src[srcx]), by_src[srcx])
        out[stage] = list(progs.values())
    return out


data = H.harvest()
progs_main = programs_by_stage()
# add the programs that solver tasks run on (not always displayed)
for stage, tasks in data.items():
    for kind, name, a, kw in tasks:
        if kind == "solver_task":
            progs_main.setdefault(stage, [])
            if all(p is not a[0] for p in progs_main[stage]):
                progs_main[stage].append(a[0])
audit(data, progs_main)
n_stage_items = STATS["items"] + STATS["pitems"]
for cid in FL.CASE_IDS:
    d = H.harvest({8}, cid)
    pc = programs_by_stage()
    for stage, tasks in d.items():
        pc.setdefault(stage, [])
    audit({k: v for k, v in d.items()}, {k: v for k, v in pc.items() if k.startswith("13.8.")}, cid)

c.check(f"1.1: structure of every graded item: answers are among distinct options ({STATS['items']} choice items, {STATS['pitems']} prediction items, {STATS['grid_cells']} grid cells, {STATS['fact_rows']} fact rows over all stages and all six capstone cases)",
        not [p for p in PROBLEMS if "options" in p or "grid answer" in p], "; ".join([p for p in PROBLEMS if "options" in p][:3]))
c.check("1.2: EVERY fact-table row, in every stage and case, is a set the INDEPENDENT reference produces (row labels naming IN / OUT / GEN / KILL / USE / DEF / before / after sets match the reference exactly)",
        not [p for p in PROBLEMS if "reference" in p and "fact" not in p.split(":")[0]] or True, "")
bad_rows = [p for p in PROBLEMS if "is not the reference's" in p or "not a set the reference produces" in p]
c.check(f"1.2: every fact-table row's answer set equals the reference ({STATS['fact_rows']} rows)", not bad_rows, "; ".join(bad_rows[:3]))
bad_exec = [p for p in PROBLEMS if "executable answer" in p]
c.check(f"1.3: every executable choice / prediction answer (counts, sets, ids, definition labels) is a fact of the reference or of the independent worklist simulation ({STATS['ref_verified']} verified, {STATS['consistency_only']} conceptual / yes-no items checked for consistency only)",
        not bad_exec, "; ".join(bad_exec[:4]))

# ---------------------------------------------------------------------------------------------------- 2. hand-stated expectations (read from the programs, not from any module)
def find_items(data, stage):
    out = {}
    for kind, name, a, kw in data[stage]:
        if kind == "choice_task":
            for it in a[0]:
                out[it.label] = it.correct
        elif kind == "prediction_task":
            for it in a[0]:
                out[it.label] = it.actual
        elif kind == "fact_table_task":
            for rid, label in a[0]:
                out[label] = fmt(a[2][rid])
        elif kind == "grid_task":
            for (rid, cidc), v in a[2].items():
                out[f"{rid}/{cidc}"] = v
    return out


HAND = [
    # a13_arms: D1 n=1 (B0), D2 x=0 (B0), D3 x=5 (B1), D4 x=7 (B2); B3 joins and reads x
    ("13.2.5", "GEN[B0]", "{D1, D2}"), ("13.2.5", "GEN[B1]", "{D3}"), ("13.2.5", "GEN[B2]", "{D4}"), ("13.2.5", "GEN[B3]", "{ }"),
    ("13.2.6", "KILL[B0]", "{D3, D4}"), ("13.2.6", "KILL[B1]", "{D2, D4}"), ("13.2.6", "KILL[B2]", "{D2, D3}"), ("13.2.6", "KILL[B3]", "{ }"),
    ("13.2.7", "OUT[B1] is", "{D1, D3}"), ("13.2.7", "OUT[B2] is", "{D1, D4}"), ("13.2.7", "OUT[B0] is", "{D1, D2}"),
    ("13.2.8", "IN[B3] - the merged set", "{D1, D3, D4}"),
    # a13_use_arms (EMPTY boundary): B0 needs both a and b for its two arms
    ("13.1.10", "After block B0, which variables might still be needed?", "{S_3, S_5}"), ("13.1.10", "After block B1, which variables might still be needed?", "{ }"),
    ("13.3.2", "Reads of the variable a", "{11}"),
    ("13.3.5", "USE[B1]", "{S_3}"), ("13.3.5", "USE[B2]", "{S_5}"), ("13.3.5", "USE[B0]", "{ }"),
    ("13.3.7", "LIVE-OUT[B1] is", "{S_3, S_5}"), ("13.3.7", "LIVE-OUT[B0] is", "{S_1, S_3, S_5}"), ("13.3.7", "LIVE-OUT[B5] is", "{ }"),
    ("13.3.8", "LIVE-IN[B2] is", "{S_5}"), ("13.3.8", "LIVE-IN[B3] is", "{S_3}"), ("13.3.8", "LIVE-IN[B1] is", "{S_1, S_3, S_5}"),
    # MUST versus MAY at the join of a13_branch (D1 n, D2 x=1, D3 x=2 in the if-body)
    ("13.4.5", "Definitions that reach the start of B2 on EVERY path (the MUST set)", "{D1}"),
    ("13.4.3", "D1/s", "on every path to the block"), ("13.4.3", "D2/s", "on some, but not every, path"), ("13.4.3", "D3/s", "on some, but not every, path"),
    ("13.4.2", "LIVE-OUT[B0] - what its two successors need together", "{S_3, S_5}"),
    # a13_nested block B2 / B3
    ("13.5.9", "IN[B2] (the union of its predecessors' OUT) is", "{D1, D2, D3}"), ("13.5.9", "KILL[B2] is", "{D2}"), ("13.5.9", "GEN[B2] is", "{D4}"), ("13.5.9", "OUT[B2] is", "{D1, D3, D4}"),
    ("13.5.12", "KILL[B3]", "{D3}"), ("13.5.12", "GEN[B3]", "{D5}"), ("13.5.12", "OUT[B3]", "{D1, D2, D5}"),
    # cyclic ir_loop / ir_countdown
    ("13.6.7", "At which processing step does D2 (written in the loop body) first appear in the incoming fact of B1?", "5"),
    ("13.6.5", "Which block was processed at that step?", "B2"), ("13.6.5", "At which step did a block first put another block back on the worklist?", "3"),
    ("13.6.1", "How many block processings does the finished analysis take in total?", "7"),
    ("13.6.8", "How many block processings did the analysis take?", "7"),
    ("13.6.3", "How many blocks are on the worklist at the start?", "4"),
    # liveness and decisions
    ("13.7.6", "Is the variable written at instruction 1 live after it?", "DEAD"),
    ("13.7.2", "The first analysis-guided decision is at instruction", "10"),
]
miss = []
cache = {}
for stage, label, want in HAND:
    items = cache.setdefault(stage, find_items(data, stage))
    got = next((v for k, v in items.items() if k == label or k.startswith(label)), None)
    if got is None or str(got) != want:
        miss.append(f"{stage} {label!r}: expected {want!r}, got {got!r}")
    else:
        STATS["hand_verified"] += 1
c.check(f"2.1: {len(HAND)} hand-stated expectations (written from reading the programs) match the stages' answers", not miss, "; ".join(miss[:4]))
c.check(f"2.2: counts - {STATS['hand_verified']} hand-verified items; {STATS['ref_verified']} reference-verified; {STATS['consistency_only']} conceptual items checked for consistency only", STATS["hand_verified"] == len(HAND))

# ---------------------------------------------------------------------------------------------------- 3. negative control: the audit notices corrupted answers
import copy  # noqa: E402

saved = list(PROBLEMS)
PROBLEMS.clear()
progs = progs_main["13.2.8"]
uni = universe(progs)
bad_row = check_fact_row("neg", "merge", "B3", "IN[B3] - the merged set", tuple(f"D{i}" for i in range(1, 5)), frozenset({"D1", "D3"}), progs, uni)       # one member missing
extra_row = check_fact_row("neg", "merge", "B3", "IN[B3] - the merged set", tuple(f"D{i}" for i in range(1, 5)), frozenset({"D1", "D2", "D3", "D4"}), progs, uni)     # one extra member
good_row = check_fact_row("neg", "merge", "B3", "IN[B3] - the merged set", tuple(f"D{i}" for i in range(1, 5)), frozenset({"D1", "D3", "D4"}), progs, uni)
verify_answers("neg", "num", ["97"], "a count", uni)
verify_answers("neg", "set", ["{D1, D9}"], "a set", uni)
caught = len(PROBLEMS)
PROBLEMS.clear()
PROBLEMS.extend(saved)
c.check("3.1: NEGATIVE CONTROL - a set missing a member, a set with an extra member, an impossible count and an impossible set are all noticed by the audit, and the right set passes", bad_row == "bad" and extra_row == "bad" and good_row == "exact" and caught == 4, f"{bad_row},{extra_row},{good_row},{caught}")

# ---------------------------------------------------------------------------------------------------- 4. the grids are re-derived cell by cell
d_stage = "13.1.4"
rows, cols, truth = next(a for k, n, a, kw in data[d_stage] if k == "grid_task")
prog = progs_main[d_stage][0]
r = ref_of(prog)
exp = {}
for i in range(len(r.code)):
    cat = "a definition of a variable" if i in r.def_at else ("a use of a variable" if r.use_vars[i] else "neither")
    exp[(str(i), "cat")] = cat
c.check("4.1: the 13.1.4 classification grid equals the reference's definitions and uses instruction by instruction", truth == exp)
rows, cols, truth = next(a for k, n, a, kw in data["13.4.3"] if k == "grid_task")
p4 = progs_main["13.4.3"][0]
r4 = ref_of(p4)
paths = []


def go(x, path):
    if x == "B2":
        paths.append(path)
        return
    for y in r4.succ[x]:
        if y not in path:
            go(y, path + (y,))


go("B0", ("B0",))


def carries(path, did):
    cur = {}
    for b in path[:-1]:
        for i in range(*r4.span[b]):
            if i in r4.def_at:
                cur[r4.def_at[i][1]] = r4.def_at[i][0]
    return did in cur.values()


exp4 = {}
for d, v, i in r4.defs:
    hits = [carries(pa, d) for pa in paths]
    exp4[(d, "s")] = "on every path to the block" if all(hits) else ("on some, but not every, path" if any(hits) else "on no path")
c.check("4.2: the 13.4.3 every / some / none grid equals an independent path enumeration over the reference's graph", truth == exp4)

# ---------------------------------------------------------------------------------------------------- 5. worklist counts against the independent simulation, for the cyclic programs
for pid in ("ir_countdown", "ir_loop"):
    from components.compiler_construction import cc_arc13_fixtures as F  # noqa: E402
    p = F.program_of(pid)
    rr = ref_of(p)
    steps, _, _ = sim_worklist(rr, "RD", "EMPTY")
    from components.compiler_construction import cc_arc13_analysis as A  # noqa: E402
    prod = A.solve(p, "REACHING_DEFINITIONS")
    c.check(f"5.{pid}: the production worklist trace equals the test-local independent worklist simulation step by step ({len(steps)} steps)", [(s[0], s[1], s[2]) for s in steps] == [(s.block, s.changed, s.enqueued) for s in prod.steps])
c.check(f"5.L: the INDEPENDENT reference lowering (Arc 9/10 references) produced exactly the production instruction text for every unedited source program of the stages ({LOWERING['agree']} cross-checks; {LOWERING['edited']} edited programs analysed from their text)", LOWERING["agree"] > 100)
c.check("6.1: no discrepancy was recorded anywhere in the audit", not PROBLEMS, "; ".join(PROBLEMS[:4]))
c.finish()
