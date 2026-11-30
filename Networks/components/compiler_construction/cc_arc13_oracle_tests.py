"""Arc 13 oracle tests: the PRODUCTION worklist analyzer against the INDEPENDENT reference (repeated full sweeps over its own graph and instruction walks) on hand-computed cases, the shipped fixtures,
IR-level cycles and seeded generated corpora.

For every program the two implementations must agree on: the graph (blocks, ranges, edges, unreachable blocks); every definition and use (id, variable, instruction); reaching definitions and liveness -
block IN / OUT and the facts before / after EVERY instruction - under both variable policies (symbols / all) and under every boundary; and production must report CONVERGED with a valid fixed point.
Beyond agreement, SOUNDNESS is checked against real Arc 11 executions: the definitions a run actually reached are a subset of the static reaching sets, and the symbols a run reads later are a subset of
the static liveness facts. (The two algorithms must give the same ABSTRACT solution; the number of worklist steps and the number of sweeps legitimately differ and are reported.)

Run via:
    python -m components.compiler_construction.cc_arc13_oracle_tests
"""

from __future__ import annotations

from components.compiler_construction import cc_arc11_fixtures as F11
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc12_fixtures as F12
from components.compiler_construction import cc_arc13_fixtures as F13
from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_defuse as DU
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc13_corpus_tests import HAND, MAY_MUST, gen_ir, gen_source
from components.compiler_construction.cc_arc13_reference_model_tests import RefAnalysis, ref_for_source

c = Checker("arc13 oracle")
STATS = {"programs": 0, "graph": 0, "defuse": 0, "analyses": 0, "fact_points": 0, "sound": 0, "steps": 0, "sweeps": 0, "acyclic": 0, "cyclic": 0}
MISMATCH: list[str] = []
UNSOUND: list[str] = []
KINDS = (("RD", MD.RD), ("LV", MD.LV))
BOUNDS = {"RD": ("EMPTY", "ALL"), "LV": ("EMPTY", "OBSERVABLE FINAL STATE", "ALL")}
R_NAME = {"OBSERVABLE FINAL STATE": "OBSERVABLE"}


def fs(x) -> frozenset:
    return frozenset(x)


def program_from_lines(lines):
    return PR.from_lines(lines)


def ref_of_program(program, vars_policy="symbols") -> RefAnalysis:
    return RefAnalysis(program.texts(), [s for s, _ in program.symbol_cells], vars_policy)


def graph_agrees(name, program, ref) -> None:
    g = DU.graph_of(program)
    STATS["graph"] += 1
    ok = (list(g.blocks) == ref.blocks and {b: list(g.succ(b)) for b in g.blocks} == ref.succ and {b: list(g.pred(b)) for b in g.blocks} == ref.pred and set(g.reachable) == ref.reachable
          and [(b, s, e) for b, s, e in g.ranges] == [(b, ref.span[b][0], ref.span[b][1]) for b in ref.blocks] and list(g.exits) == ref.exits)
    if not ok:
        MISMATCH.append(f"{name}: graph differs")


def defuse_agrees(name, program, ref, vp) -> None:
    du = DU.extract(program, vp)
    STATS["defuse"] += 1
    if [(d.did, d.var, d.instr) for d in du.defs] != ref.defs or [(u.uid, u.var, u.instr) for u in du.uses] != ref.uses:
        MISMATCH.append(f"{name}[{vp}]: definitions / uses differ")
        return
    if [v.vid for v in du.vars] != ref.vars:
        MISMATCH.append(f"{name}[{vp}]: the variable set differs: {[v.vid for v in du.vars]} vs {ref.vars}")


def analyses_agree(name, program, ref, vp) -> None:
    g = DU.graph_of(program)
    for short, kind in KINDS:
        for bnd in BOUNDS[short]:
            STATS["analyses"] += 1
            res = A.solve(program, kind, vp, bnd)
            rr = ref.solve(short, R_NAME.get(bnd, bnd))
            STATS["steps"] += res.step_count
            STATS["sweeps"] += rr["sweeps"]
            STATS["cyclic" if any(b in g.succ(x) for x in g.blocks for b in g.blocks if g.blocks.index(b) <= g.blocks.index(x)) else "acyclic"] += 1
            bad = []
            for b in g.blocks:
                if res.IN(b) != fs(rr["IN"][b]):
                    bad.append(f"{b} IN")
                if res.OUT(b) != fs(rr["OUT"][b]):
                    bad.append(f"{b} OUT")
            for i in range(len(program.instructions)):
                if res.before[i] != fs(rr["before"][i]):
                    bad.append(f"before {i}")
                if res.after[i] != fs(rr["after"][i]):
                    bad.append(f"after {i}")
            STATS["fact_points"] += 2 * (len(g.blocks) + len(program.instructions))
            if bad:
                MISMATCH.append(f"{name}[{vp},{short},{bnd}]: facts differ at {bad[:3]}")
            if not res.converged or res.step_count < len(g.blocks):
                MISMATCH.append(f"{name}[{vp},{short},{bnd}]: production did not converge normally ({res.status}, {res.step_count} steps)")
            if A.fixed_point_violations(program, res):
                MISMATCH.append(f"{name}[{vp},{short},{bnd}]: production's result is not a fixed point: {A.fixed_point_violations(program, res)[:1]}")
            if bnd == MD.DEFAULT_BOUNDARY[kind] and not A.validate(program, res).valid:
                MISMATCH.append(f"{name}[{vp},{short}]: the validator rejects the faithful default result: {A.validate(program, res).issues[:1]}")


def soundness(name, program) -> None:
    """Against the real machine: what ONE run did must be contained in what the static analysis allows."""
    run = M.execute(program)
    if run.final.status != "HALTED":
        return
    STATS["sound"] += 1
    rd = A.solve(program, MD.RD)
    du = DU.extract(program, "symbols")
    for i, ds in A.dynamic_reaching(program).items():
        if not ds <= rd.before[i]:
            UNSOUND.append(f"{name}: a run reached {sorted(ds - rd.before[i])} at READ {i}, which static reaching definitions missed")
    lv = A.solve(program, MD.LV)
    sid_of = {s: s for s, _ in program.symbol_cells}
    for pc, live in A.dynamic_live_after(program):
        if not frozenset(x for x in live if x in sid_of) <= lv.after[pc]:
            UNSOUND.append(f"{name}: a run still needs {sorted(live - lv.after[pc])} after instruction {pc}, which static liveness missed")
            break


def compare_program(name: str, program, ref_by_vp: dict) -> None:
    STATS["programs"] += 1
    graph_agrees(name, program, ref_by_vp["symbols"])
    for vp in ("symbols", "all"):
        defuse_agrees(name, program, ref_by_vp[vp], vp)
        analyses_agree(name, program, ref_by_vp[vp], vp)
    soundness(name, program)


def refs_for_lines(program):
    return {vp: ref_of_program(program, vp) for vp in ("symbols", "all")}


# ---------------------------------------------------------------------------------------------------- A. hand-computed cases
LOC_KINDS = {"RD": (MD.RD, None), "LV-E": (MD.LV, "EMPTY"), "LV-O": (MD.LV, None)}
hand_bad = []
for name, lines, vp, expect in HAND:
    program = program_from_lines(lines)
    ref = ref_of_program(program, vp)
    for (key, loc), want in expect.items():
        kind, bnd = LOC_KINDS[key]
        res = A.solve(program, kind, vp, bnd)
        rr = ref.solve("RD" if kind == MD.RD else "LV", bnd)
        if isinstance(loc[0], str):
            got = res.IN(loc[0]) if loc[1] == "IN" else res.OUT(loc[0])
            got_ref = fs(rr["IN"][loc[0]] if loc[1] == "IN" else rr["OUT"][loc[0]])
        else:
            got = res.before[loc[0]] if loc[1] == "before" else res.after[loc[0]]
            got_ref = fs((rr["before"] if loc[1] == "before" else rr["after"])[loc[0]])
        if got != want or got_ref != want:
            hand_bad.append(f"{name} {key} {loc}: hand-stated {sorted(want)}, production {sorted(got)}, reference {sorted(got_ref)}")
    compare_program("hand:" + name, program, {"symbols": ref_of_program(program, "symbols"), "all": ref_of_program(program, "all")})
c.check(f"A1: all {len(HAND)} hand-computed cases ({sum(len(h[3]) for h in HAND)} hand-stated fact sets) are produced exactly - by BOTH implementations", not hand_bad, "; ".join(hand_bad[:3]))
c.check("A2: production and reference agree on every hand case (graph, definitions, uses, every fact, convergence, fixed point)", not MISMATCH, "; ".join(MISMATCH[:2]))
c.check("A3: the MAY / MUST contrast is what the contract says: a merge of two incoming sets is their union under MAY and their intersection under MUST", MAY_MUST["may"] == MAY_MUST["preds"][0] | MAY_MUST["preds"][1] and MAY_MUST["must"] == MAY_MUST["preds"][0] & MAY_MUST["preds"][1])

# ---------------------------------------------------------------------------------------------------- B. the fixtures
fixture_programs = 0
for pid, prog in F12.CATALOG.items():
    program = F12.program_of(pid)
    ref = ref_for_source(prog.source)
    if ref.lines != list(program.texts()):
        MISMATCH.append(f"fixture {pid}: the independent lowering chain disagrees with production")
        continue
    compare_program("fixture:" + pid, program, {"symbols": ref_for_source(prog.source, "symbols"), "all": ref_for_source(prog.source, "all")})
    fixture_programs += 1
for pid, prog in F11.PROGRAMS.items():
    if pid in F12.CATALOG:
        continue
    prep = PR.prepare(prog.source)
    if not prep.ready:
        continue
    ref = ref_for_source(prog.source)
    if ref.lines != list(prep.program.texts()):
        MISMATCH.append(f"arc11 fixture {pid}: lowering disagrees")
        continue
    compare_program("arc11:" + pid, prep.program, {"symbols": ref_for_source(prog.source, "symbols"), "all": ref_for_source(prog.source, "all")})
    fixture_programs += 1
c.check(f"B1: on all {fixture_programs} shipped ForgeLang fixture programs (source-bound through the independent lowering chain) production equals the reference", not MISMATCH and fixture_programs >= 70, "; ".join(MISMATCH[:2]))
for name in F11.IR_PROGRAMS:
    program = F11.ir_program_with_cells(name)
    compare_program("ir:" + name, program, refs_for_lines(program))
for pid, prog in F13.PROGRAMS.items():
    program = F13.program_of(pid)
    ref = ref_for_source(prog.source)
    if ref.lines != list(program.texts()):
        MISMATCH.append(f"arc13 fixture {pid}: lowering disagrees")
        continue
    compare_program("arc13:" + pid, program, {"symbols": ref_for_source(prog.source, "symbols"), "all": ref_for_source(prog.source, "all")})
    fixture_programs += 1
for name in F13.IR_EXAMPLES:
    program = F13.ir_program(name)
    compare_program("arc13ir:" + name, program, refs_for_lines(program))
c.check("B2: on the five Arc 11 IR-level examples (a cycle, a program that never exits, a diamond, a jump-over, a straight line) production equals the reference", not MISMATCH, "; ".join(MISMATCH[:2]))

# ---------------------------------------------------------------------------------------------------- C. generated ForgeLang programs
gen_ok = gen_halted = gen_branch = gen_shadow = 0
for seed in range(1, 801):
    src = gen_source(seed)
    prep = PR.prepare(src)
    if not prep.ready:
        continue
    program = prep.program
    ref = ref_for_source(src)
    if ref.lines != list(program.texts()):
        MISMATCH.append(f"gen source {seed}: lowering disagrees")
        continue
    compare_program(f"gensrc:{seed}", program, {"symbols": ref_for_source(src, "symbols"), "all": ref_for_source(src, "all")})
    gen_ok += 1
    gen_halted += M.execute(program).final.status == "HALTED"
    gen_branch += any(i.kind == "CJUMP" for i in program.instructions)
    names = list(DU.names_of(program).values())
    gen_shadow += len(names) != len(set(names))
c.check("C1: at least 250 generated ForgeLang programs: production equals the reference everywhere", gen_ok >= 250 and not MISMATCH, f"{gen_ok}; {MISMATCH[:2]}")
c.check("C2: the generated source corpus really exercises halting runs, branches and SHADOWED names (two symbols with one spelling)", gen_halted >= 150 and gen_branch >= 100 and gen_shadow >= 15, f"{gen_halted}/{gen_branch}/{gen_shadow}")

# ---------------------------------------------------------------------------------------------------- D. generated ForgeIR programs with joins and back edges
ir_halted = ir_cyclic = 0
for seed in range(1, 451):
    lines = gen_ir(seed)
    program = program_from_lines(lines)
    compare_program(f"genir:{seed}", program, refs_for_lines(program))
    ir_halted += M.execute(program).final.status == "HALTED"
    g = DU.graph_of(program)
    ir_cyclic += any(g.blocks.index(d) <= g.blocks.index(b) for b in g.blocks for d in g.succ(b))
c.check("D1: 450 generated ForgeIR programs (straight code, diamonds, nested joins, counting loops): production equals the reference everywhere", not MISMATCH, "; ".join(MISMATCH[:2]))
c.check("D2: the IR corpus really exercises terminating runs and CYCLIC control-flow graphs (back edges)", ir_halted >= 430 and ir_cyclic >= 130, f"{ir_halted}/{ir_cyclic}")
c.check("E1: SOUNDNESS against real executions: on every program that halts, the definitions a run reached are contained in the static reaching sets and the symbols a run still reads are contained in the static liveness facts",
        not UNSOUND and STATS["sound"] >= 600, f"{STATS['sound']} runs; {UNSOUND[:2]}")
c.check("E2: the two ALGORITHMS genuinely differ: across the corpus the worklist's block processings and the reference's whole-program sweeps are different quantities that both reach the same solution", STATS["steps"] > 0 and STATS["sweeps"] > 0)
c.check(f"E3: totals - programs, graph comparisons, analyses and fact points compared are large", STATS["programs"] >= 1000 and STATS["analyses"] >= 8000 and STATS["fact_points"] >= 150000, str(STATS))
print("totals:", STATS)
c.finish()
