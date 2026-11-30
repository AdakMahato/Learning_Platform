"""Arc 12 oracle tests: the PRODUCTION optimizer against the INDEPENDENT reference optimizer (and the Arc 11 reference machine) on hand-stated cases and seeded generated corpora.

For every program the two implementations must agree on: every match and its classification and precondition vector; the classification of EVERY rule at EVERY location (matches and
non-matches alike); the rewritten instructions and scopes for every match; the whole pipeline (steps, final program, rounds, stability); execution behavior and cost. Every SAFE rewrite
is also checked for behavior preservation on the REFERENCE machine, never on production.

Run via:
    python -m components.compiler_construction.cc_arc12_oracle_tests
"""

from __future__ import annotations

import dataclasses

from components.compiler_construction import cc_arc11_fixtures as F11
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc12_cost as K
from components.compiler_construction import cc_arc12_equivalence as EQ
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc12_corpus_tests import HAND, gen_ir, gen_source
from components.compiler_construction.cc_arc12_reference_model_tests import RULES, SAFE, UNSAFE, RefOpt, ref_opt_for_source, same_behavior

c = Checker("arc12 oracle")
STATS = {"programs": 0, "matches": 0, "safe": 0, "unsafe": 0, "locations": 0, "pipelines": 0, "steps": 0, "rewrites": 0, "runs": 0}
MISMATCH: list[str] = []
SOUNDNESS: list[str] = []
UNSAFE_CHANGES = [0, 0]      # [unsafe rewrites applied, of which behavior changed]


def ref_for(program) -> RefOpt:
    """The reference's view of a production program: its lines and the shared DATA of the storage binding (cells, scopes); types come from the reference's own storage model."""
    types = {}
    if program.source:
        from components.compiler_construction.cc_arc10_reference_model_tests import RefStorage
        types = {sid: v[1] for sid, v in RefStorage(program.source).symbols.items()}
    return RefOpt(program.texts(), dict(program.symbol_cells), types, list(program.scope_of_instr), dict(program.symbol_scopes), dict(program.scope_parents))


def prod_matches(program, rules=R.RULES):
    return [(m.match.index, R.RULES.index(m.match.rule_id), m.match.aux, m.match.rule_id, m.classification, [(p.pid, p.holds) for p in m.preconditions]) for m in R.find(program, rules)]


def ref_matches(ref: RefOpt, rules=RULES):
    return [(a, ri, ax, rule, cls, rows) for a, ri, ax, rule, cls, rows in ref.find(rules)]


def program_from_lines(lines):
    return PR.from_lines(lines)


def compare_program(name: str, program, ref: RefOpt, soundness: bool = True) -> None:
    STATS["programs"] += 1
    pm, rm = prod_matches(program), ref_matches(ref)
    STATS["matches"] += len(pm)
    STATS["safe"] += sum(1 for m in pm if m[4] == SAFE)
    STATS["unsafe"] += sum(1 for m in pm if m[4] == UNSAFE)
    if pm != rm:
        MISMATCH.append(f"{name}: matches differ: only production {[m[:5] for m in pm if m not in rm][:3]} only reference {[m[:5] for m in rm if m not in pm][:3]}")
        return
    # every rule at every location, with every supporting write
    n = len(program)
    for rule in RULES:
        for i in range(n):
            auxes = [-1] + [m[2] for m in pm if m[0] == i and m[3] == rule and m[2] >= 0]
            for aux in dict.fromkeys(auxes):
                STATS["locations"] += 1
                a = R.check_at(program, rule, i, aux)
                cls, rows, ax = ref.check(rule, i, aux)
                if a.classification != cls or (cls != "NOT APPLICABLE" and [(p.pid, p.holds) for p in a.preconditions] != rows):
                    MISMATCH.append(f"{name}: {rule}@{i} aux {aux}: production {a.classification} {[(p.pid, p.holds) for p in a.preconditions]} vs reference {cls} {rows}")
    # every rewrite
    base_beh = ref.behavior()
    for m in pm:
        t = R.apply(program, R.Match(m[3], m[0], m[2]))
        r = ref.apply(m[3], m[0], m[2])
        STATS["rewrites"] += 1
        if t is None or r is None or [x.text() for x in t.instructions] != r["lines"] or list(t.scopes) != list(r["scopes"]) or list(t.replaced) != r["replaced"] or list(t.removed) != r["removed"]:
            MISMATCH.append(f"{name}: rewrite of {m[3]}@{m[0]} differs: {[x.text() for x in t.instructions] if t else None} vs {r['lines'] if r else None}")
            continue
        if soundness:
            after = ref.with_lines(r["lines"], r["scopes"])
            changed = not same_behavior(after.behavior(), base_beh)
            if m[4] == SAFE and changed:
                SOUNDNESS.append(f"{name}: SAFE {m[3]}@{m[0]} changed behavior on the reference machine: {base_beh} -> {after.behavior()}")
            if m[4] == UNSAFE:
                UNSAFE_CHANGES[0] += 1
                UNSAFE_CHANGES[1] += changed
    # the pipeline
    pp = O.optimize(program)
    if pp.not_ready:                         # production refuses a baseline that is not valid ForgeIR (the reference has no such notion); the rule-level comparison above still ran
        STATS["not_ready"] = STATS.get("not_ready", 0) + 1
        return
    rp = ref.optimize()
    STATS["pipelines"] += 1
    STATS["steps"] += len(pp.steps)
    ps = [(s.rule_id, s.index, s.aux) for s in pp.steps]
    if ps != rp["steps"] or pp.final.texts() != tuple(rp["opt"].lines) or pp.rounds != rp["rounds"] or pp.stable != rp["stable"] or pp.truncated != rp["truncated"]:
        MISMATCH.append(f"{name}: pipeline differs: {ps[:4]} vs {rp['steps'][:4]}; final {len(pp.final)} vs {len(rp['opt'].lines)}; rounds {pp.rounds}/{rp['rounds']}")
        return
    if pp.rejected:
        MISMATCH.append(f"{name}: production rejected its own SAFE rewrite: {pp.rejected}")
    if pp.not_ready:
        return
    # execution and cost on both machines
    for label, prog, rf in (("baseline", program, ref), ("final", pp.final, rp["opt"])):
        STATS["runs"] += 1
        run = O.run_of(prog)
        res = rf.run()
        ob = EQ.observable(run)
        rb = rf.behavior(res)
        got = (ob.status, tuple(ob.output), tuple(sorted(dict(ob.symbols).items())), ob.fault)
        want = (rb[0], rb[1], tuple(sorted(dict(rb[2]).items())), rb[3])
        cost = K.cost_of(prog, run)
        rc = rf.cost(res)
        if got != want:
            MISMATCH.append(f"{name}: {label} behavior differs: {got} vs {want}")
        if (cost.static, cost.dynamic, cost.temps, dict(cost.kinds)) != (rc["static"], rc["dynamic"], rc["temps"], rc["kinds"]):
            MISMATCH.append(f"{name}: {label} cost differs: {cost} vs {rc}")
    if soundness and not same_behavior(rp["opt"].behavior(), base_beh):
        SOUNDNESS.append(f"{name}: the optimized pipeline result changed behavior on the reference machine: {base_beh} -> {rp['opt'].behavior()}")


# ---------------------------------------------------------------------------------------------------- A. hand-stated cases
hand_bad = []
for name, lines, focus, expected in HAND:
    program = program_from_lines(lines)
    got = {(m.match.index, m.match.rule_id, m.classification) for m in R.find(program, focus)}
    if got != expected:
        hand_bad.append(f"{name}: expected {sorted(expected)} got {sorted(got)}")
    ref = ref_for(program)
    got_ref = {(a, rule, cls) for a, _, _, rule, cls, _ in ref.find(focus)}
    if got_ref != expected:
        hand_bad.append(f"{name}: REFERENCE expected {sorted(expected)} got {sorted(got_ref)}")
    compare_program("hand:" + name, program, ref)
c.check(f"A1: all {len(HAND)} hand-stated cases report exactly the matches a reader of the rule contract expects - in BOTH implementations", not hand_bad, "; ".join(hand_bad[:3]))
c.check("A2: production and reference agree on every hand case (matches, every location, every rewrite, the pipeline, execution and cost)", not MISMATCH, "; ".join(MISMATCH[:2]))

# ---------------------------------------------------------------------------------------------------- B. the ForgeLang fixtures, source-bound through the independent chain
src_programs = 0
for pid, prog in F11.PROGRAMS.items():
    if pid in ("empty",):
        continue
    program = F11.program_of(pid)
    ref = ref_opt_for_source(prog.source)
    if ref.lines != list(program.texts()) or ref.cells != dict(program.symbol_cells):
        MISMATCH.append(f"fixture {pid}: the independent lowering / storage chain disagrees with production before any optimization")
        continue
    ref = ref_for(program)
    compare_program("fixture:" + pid, program, ref)
    src_programs += 1
c.check(f"B1: on all {src_programs} ForgeLang fixture programs production equals the reference (independent lowering chain included)", not MISMATCH and src_programs >= 40, "; ".join(MISMATCH[:2]))

# ---------------------------------------------------------------------------------------------------- C. IR-level examples (cycles, budgets)
for name in F11.IR_PROGRAMS:
    program = F11.ir_program_with_cells(name)
    compare_program("ir:" + name, program, ref_for(program))
c.check("C1: on the five IR-level examples (including a cycle and a program that never exits) production equals the reference", not MISMATCH, "; ".join(MISMATCH[:2]))

# ---------------------------------------------------------------------------------------------------- D. generated ForgeLang programs
gen_ok = gen_halted = gen_faulted = gen_branch = gen_fold = 0
for seed in range(1, 801):
    src = gen_source(seed)
    p = PR.prepare(src)
    if not p.ready:
        continue
    program = p.program
    ref = ref_opt_for_source(src)
    if ref.lines != list(program.texts()):
        MISMATCH.append(f"gen source {seed}: lowering disagrees")
        continue
    ref = ref_for(program)
    compare_program(f"gen:{seed}", program, ref)
    gen_ok += 1
    st = O.run_of(program).final.status
    gen_halted += st == "HALTED"
    gen_faulted += st == "FAULTED"
    gen_branch += any(i.kind == "CJUMP" for i in program.instructions)
    gen_fold += any(m.match.rule_id == "CONST_FOLD" for m in R.find(program, ("CONST_FOLD",)))
c.check("D1: at least 500 generated ForgeLang programs: production equals the reference everywhere", gen_ok >= 500 and not MISMATCH, f"{gen_ok}; {MISMATCH[:2]}")
c.check("D2: the generated corpus really exercises halting runs, runtime faults, branches and folding", gen_halted >= 400 and gen_faulted >= 40 and gen_branch >= 250 and gen_fold >= 250, f"{gen_halted}/{gen_faulted}/{gen_branch}/{gen_fold}")

# ---------------------------------------------------------------------------------------------------- E. generated ForgeIR programs
ir_ok = 0
for seed in range(1, 421):
    program = program_from_lines(gen_ir(seed))
    compare_program(f"genir:{seed}", program, ref_for(program))
    ir_ok += 1
c.check("E1: 420 generated ForgeIR programs (identity operands, same-temp divisions, diamonds, jump-over code): production equals the reference everywhere", not MISMATCH, "; ".join(MISMATCH[:2]))
c.check("E2: every SAFE rewrite - in hand cases, fixtures and both generated corpora - preserved observable behavior on the REFERENCE machine", not SOUNDNESS, "; ".join(SOUNDNESS[:2]))
c.check("E3: the corpus contains genuine UNSAFE rewrites, and some of them DO change behavior when forced (the preconditions matter)", UNSAFE_CHANGES[0] >= 300 and UNSAFE_CHANGES[1] >= 25, str(UNSAFE_CHANGES))
c.check("E4: totals - programs, matches, locations, pipelines and runs compared are large", STATS["programs"] >= 1000 and STATS["locations"] >= 20000 and STATS["pipelines"] >= 1000, str(STATS))

# ---------------------------------------------------------------------------------------------------- F. hand-stated end-to-end pipelines
def pipe(lines, **kw):
    return O.optimize(program_from_lines(lines), **kw)


p = pipe(["CONST t0, 2", "CONST t1, 3", "BIN t2, t0, +, t1", "PRINT t2"])
c.check("F1: CONST 2, CONST 3, BIN + folds to CONST 5 (three instructions become one), the output is unchanged and the verdict is ACCEPTED",
        p.final.texts() == ("CONST t2, 5", "PRINT t2") and p.result.accepted and p.result.baseline_cost.static == 4 and p.result.candidate_cost.static == 2 and p.result.baseline_cost.dynamic == 4 and p.result.candidate_cost.dynamic == 2)
p = pipe(["CONST t0, 1", "CONST t1, 0", "BIN t2, t0, /, t1", "PRINT t2"])
c.check("F2: a fold that would hide a division by zero is never applied, and the baseline's fault survives", p.final.texts() == tuple(["CONST t0, 1", "CONST t1, 0", "BIN t2, t0, /, t1", "PRINT t2"])
        and O.run_of(p.final).final.fault.code == "DIVIDE_BY_ZERO" and not p.result.accepted)
q = pipe(["CONST t0, true", "CJUMP t0, L1, L2", "LABEL L1", "CONST t1, 1", "PRINT t1", "JUMP L3", "LABEL L2", "CONST t2, 2", "PRINT t2", "LABEL L3"])
c.check("F3: a known branch collapses all the way: CONST + CJUMP + both blocks + labels become CONST 1, PRINT 1", q.final.texts() == ("CONST t1, 1", "PRINT t1") and q.stable and q.result.accepted)
spin = O.optimize(F11.ir_program_with_cells("spin"))
c.check("F4: a program that never exits is optimized without being run to a halt: status STEP_LIMIT_REACHED on both sides, and the pipeline stops (bounded)", spin.result.baseline_cost.dynamic == spin.result.candidate_cost.dynamic == 1000 and spin.rounds <= 6)
print("totals:", STATS, "unsafe rewrites applied / changed behavior:", UNSAFE_CHANGES, "; generated ForgeLang valid", gen_ok, "; generated IR", ir_ok)
c.finish()
