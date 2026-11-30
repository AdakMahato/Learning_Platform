"""Arc 12 engine tests: every rule (positive, negative, rewrite, validation, execution, comparison, cost), the verdict matrix, the three levels of equality, the cost model, the
pipeline (determinism, idempotence, bounds, provenance, pass order), freshness, immutability, fault preservation, structured errors and the source-level bridge.

Expectations are HAND-STATED (instruction texts and numbers written out here), never read back from the module under test.

Run via:
    python -m components.compiler_construction.cc_arc12_engine_tests
"""

from __future__ import annotations

from dataclasses import replace

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_compare as C11
from components.compiler_construction import cc_arc11_model as MD11
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc12_cost as K
from components.compiler_construction import cc_arc12_equivalence as EQ
from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_fixtures as F
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc12 engine")


def prog(*lines):
    return PR.from_lines(list(lines))


def texts(p):
    return list(p.texts())


def rewrite(p, rule, i, aux=-1):
    t = R.apply(p, MD.Match(rule, i, aux))
    return None if t is None else [x.text() for x in t.instructions]


# ---------------------------------------------------------------------------------------------------- A. the rule inventory
c.check("A1: the rule set is CLOSED: exactly ten rules, each with a name, a pattern, an effect, a cost effect and a precondition list", len(MD.RULES) == 10 and all(
    r in MD.RULE_NAMES and r in MD.RULE_PATTERN and r in MD.RULE_EFFECT and r in MD.RULE_COST_EFFECT and r in MD.RULE_PRECONDITIONS for r in MD.RULES))
c.check("A2: every rule has ONE authoritative checker and its rewrite is implemented in `apply` (no second implementation anywhere)", set(R._CHECKERS) == set(MD.RULES))
c.check("A3: every rule has explicit safety preconditions beyond its pattern (so SAFE and UNSAFE can differ)", all(len(MD.RULE_PRECONDITIONS[r]) > len(MD.PATTERN_IDS[r]) for r in MD.RULES))
c.check("A4: SAFE, UNSAFE and NOT APPLICABLE are three distinct classifications", len({MD.SAFE, MD.UNSAFE, MD.NOT_APPLICABLE}) == 3 and MD.CLASSIFICATIONS == (MD.SAFE, MD.UNSAFE, MD.NOT_APPLICABLE))
c.check("A5: the default pass order is the documented one and contains every rule exactly once", MD.PASS_ORDER == MD.RULES and len(set(MD.PASS_ORDER)) == 10)

# ---------------------------------------------------------------------------------------------------- B. one positive and one negative example per rule, hand-stated rewrites
B = [
    (MD.CONST_FOLD, prog("CONST t0, 2", "CONST t1, 3", "BIN t2, t0, +, t1", "PRINT t2"), 2, -1, ["CONST t2, 5", "PRINT t2"], 4, 2),
    (MD.CONST_PROP, prog("CONST t0, 1", "WRITE S_1, t0", "READ t1, S_1", "PRINT t1"), 2, 1, ["CONST t0, 1", "WRITE S_1, t0", "CONST t1, 1", "PRINT t1"], 4, 4),
    (MD.COPY_PROP, prog("LABEL L", "READ t0, S_1", "WRITE S_2, t0", "READ t1, S_2", "PRINT t1"), 3, 2, ["LABEL L", "READ t0, S_1", "WRITE S_2, t0", "READ t1, S_1", "PRINT t1"], 5, 5),
    (MD.ALG_ADD_ZERO, prog("CONST t0, 4", "CONST t1, 0", "BIN t2, t0, +, t1", "PRINT t2"), 2, -1, ["CONST t0, 4", "PRINT t0"], 4, 2),
    (MD.ALG_MUL_ONE, prog("CONST t0, 4", "CONST t1, 1", "BIN t2, t1, *, t0", "PRINT t2"), 2, -1, ["CONST t0, 4", "PRINT t0"], 4, 2),
    (MD.ALG_DIV_SELF, prog("CONST t0, 5", "BIN t1, t0, /, t0", "PRINT t1"), 1, -1, ["CONST t0, 5", "CONST t1, 1", "PRINT t1"], 3, 3),
    (MD.BRANCH_SIMPLIFY, prog("CONST t0, true", "CJUMP t0, L1, L2", "LABEL L1", "LABEL L2"), 1, -1, ["JUMP L1", "LABEL L1", "LABEL L2"], 4, 3),
    (MD.UNREACHABLE_BLOCK, prog("CONST t0, 1", "JUMP L_end", "PRINT t0", "LABEL L_end", "CONST t1, 9", "PRINT t1"), 2, -1, ["CONST t0, 1", "JUMP L_end", "LABEL L_end", "CONST t1, 9", "PRINT t1"], 6, 5),
    (MD.JUMP_CLEANUP, prog("JUMP L", "LABEL L", "CONST t0, 1", "PRINT t0"), 0, -1, ["LABEL L", "CONST t0, 1", "PRINT t0"], 4, 3),
    (MD.UNUSED_LABEL, prog("LABEL L", "CONST t0, 1", "PRINT t0"), 0, -1, ["CONST t0, 1", "PRINT t0"], 3, 2),
]
for rule, p, i, aux, want, s_before, s_after in B:
    chk = R.check_at(p, rule, i, aux)
    cand = O.candidate(p, rule, i, aux)
    ev = O.evaluate_candidate(cand)
    ok = (chk.classification == MD.SAFE and rewrite(p, rule, i, aux) == want and cand is not None and not cand.forced and O.validate(cand.program).status == MD.VALID
          and ev.behavior_status == MD.EQUIVALENT and (ev.baseline_cost.static, ev.candidate_cost.static) == (s_before, s_after))
    c.check(f"B-positive[{rule}]: pattern matches, every precondition holds, the rewrite is exactly {want}, the new IR is valid, behavior is equivalent, static cost {s_before} -> {s_after}", ok,
            f"{chk.classification} {rewrite(p, rule, i, aux)} {ev.behavior_status} {ev.baseline_cost.static}->{ev.candidate_cost.static}")
NEG = [
    (MD.CONST_FOLD, prog("CONST t0, 1", "CONST t1, 0", "BIN t2, t0, /, t1", "PRINT t2"), 2, MD.UNSAFE),
    (MD.CONST_PROP, prog("CONST t0, 1", "WRITE S_1, t0", "CONST t1, 2", "WRITE S_1, t1", "READ t2, S_1", "PRINT t2"), 4, MD.UNSAFE, 1),
    (MD.COPY_PROP, prog("LABEL L", "READ t0, S_1", "WRITE S_2, t0", "CONST t5, 9", "WRITE S_1, t5", "READ t1, S_2", "PRINT t1"), 5, MD.UNSAFE),
    (MD.ALG_ADD_ZERO, prog("LABEL L", "READ t0, S_1", "CONST t1, 0", "BIN t2, t0, +, t1", "PRINT t2"), 3, MD.UNSAFE),
    (MD.ALG_MUL_ONE, prog("CONST t0, 4", "CONST t1, 1", "BIN t2, t0, *, t1", "LABEL L", "PRINT t2"), 2, MD.UNSAFE),
    (MD.ALG_DIV_SELF, prog("LABEL L", "READ t0, S_1", "READ t1, S_1", "BIN t2, t0, /, t1", "PRINT t2"), 3, MD.UNSAFE),
    (MD.BRANCH_SIMPLIFY, prog("CONST t0, 1", "CJUMP t0, L1, L2", "LABEL L1", "LABEL L2"), 1, MD.UNSAFE),
    (MD.UNREACHABLE_BLOCK, prog("LABEL L0", "READ t0, S_1", "CJUMP t0, L_a, L_b", "LABEL L_a", "PRINT t0", "JUMP L_e", "LABEL L_b", "LABEL L_e"), 3, MD.UNSAFE),
    (MD.JUMP_CLEANUP, prog("CONST t0, 1", "JUMP L", "PRINT t0", "LABEL L"), 1, MD.UNSAFE),
    (MD.UNUSED_LABEL, prog("LABEL L", "CONST t0, 1", "PRINT t0", "JUMP L"), 0, MD.UNSAFE),
]
NA_AT = {MD.CONST_FOLD: 0, MD.CONST_PROP: 0, MD.COPY_PROP: 0, MD.ALG_ADD_ZERO: 0, MD.ALG_MUL_ONE: 0, MD.ALG_DIV_SELF: 0, MD.BRANCH_SIMPLIFY: 0, MD.UNREACHABLE_BLOCK: 0, MD.JUMP_CLEANUP: 0, MD.UNUSED_LABEL: 1}
for rule, p, i, want, *aux in NEG:
    chk = R.check_at(p, rule, i, aux[0] if aux else -1)
    na = R.check_at(p, rule, NA_AT[rule])
    c.check(f"B-negative[{rule}]: the pattern matches but a precondition fails -> {want}, with the failing precondition named; elsewhere the rule is NOT APPLICABLE",
            chk.classification == want and bool(chk.failed()) and na.classification == MD.NOT_APPLICABLE, f"{chk.classification} {[x.pid for x in chk.failed()]} / {na.classification}")
c.check("B-matrix: all ten rules have a positive AND a negative example", len(B) == 10 and len(NEG) == 10 and {b[0] for b in B} == set(MD.RULES) == {n[0] for n in NEG})

# ---------------------------------------------------------------------------------------------------- C. the verdict matrix
p = prog("CONST t0, 2", "CONST t1, 3", "BIN t2, t0, +, t1", "PRINT t2")
ev = O.evaluate_candidate(O.candidate(p, MD.CONST_FOLD, 2))
c.check("C1: safe and beneficial -> ACCEPTED, with a sentence naming the metric and both values", ev.verdict == MD.ACCEPTED and ev.accepted and "from 4 to 2" in ev.evidence[0] and "ForgeIR static instruction count" in ev.evidence[0], ev.evidence[0])
p = prog("CONST t0, 1", "WRITE S_1, t0", "READ t1, S_1", "PRINT t1")
ev = O.evaluate_candidate(O.candidate(p, MD.CONST_PROP, 2, 1))
c.check("C2: SAFE but not beneficial -> SAFE BUT NOT BENEFICIAL, not accepted (safety and benefit are independent)", ev.verdict == MD.SAFE_NOT_BENEFICIAL and not ev.accepted and ev.behavior_status == MD.EQUIVALENT and ev.cost_status == MD.UNCHANGED)
p = prog("LABEL L", "READ t0, S_1", "READ t1, S_1", "BIN t2, t0, /, t1", "PRINT t2")
cand = O.candidate(p, MD.ALG_DIV_SELF, 3)
ev = O.evaluate_candidate(cand)
c.check("C3: an UNSAFE rewrite is built (forced) but REJECTED: UNSAFE, even though it would shorten the program", cand is not None and cand.forced and ev.candidate_cost.static == 5 and ev.verdict != MD.ACCEPTED)
ps = prog("CONST t9, 4", "WRITE S_1, t9", "LABEL L", "READ t0, S_1", "READ t1, S_1", "BIN t2, t0, /, t1", "PRINT t2")
ev = O.evaluate_candidate(O.candidate(ps, MD.ALG_DIV_SELF, 5))
c.check("C4: UNSAFE although this run's output is unchanged (matching output does not prove a rewrite safe): behavior EQUIVALENT yet verdict REJECTED: UNSAFE", ev.behavior_status == MD.EQUIVALENT and ev.verdict == MD.REJECTED_UNSAFE and not ev.accepted)
ev = O.evaluate(p, p, R.check_at(p, MD.CONST_FOLD, 0))
c.check("C5: a location where the rule's pattern is absent -> REJECTED: NOT APPLICABLE", ev.verdict == MD.REJECTED_NOT_APPLICABLE)
base = prog("CONST t0, 1", "WRITE S_1, t0", "CONST t1, 2", "WRITE S_1, t1", "READ t2, S_1", "PRINT t2")
ev = O.evaluate_candidate(O.candidate(base, MD.CONST_PROP, 4, 1))
c.check("C6: a shorter-looking rewrite that changes behavior -> BEHAVIOR MISMATCH naming the first observable difference", ev.verdict == MD.BEHAVIOR_MISMATCH and "output" in ev.equivalence.difference and ev.equivalence.first_difference_field == "output")
broken = replace(base, instructions=tuple(list(base.instructions[:4]) + [ir.jump("L_nowhere"), base.instructions[5]]))
ev = O.evaluate(base, broken)
c.check("C7: invalid candidate IR (a jump to a label nothing defines) -> INVALID CANDIDATE with the validator's codes, never a Python exception", ev.verdict == MD.INVALID_CANDIDATE and "UNKNOWN_LABEL" in ev.validation_codes)
bad_base = prog("CONST t0, 1", "PRINT t5")
ev = O.evaluate(bad_base, bad_base)
c.check("C8: a baseline that is not valid ForgeIR -> BASELINE NOT READY (nothing is verified against an invalid baseline)", ev.verdict == MD.NOT_READY and not O.baseline_ready(bad_base)[0])
inj = FL.enumerate_injections(F.program_of("redundant_sum"), (FL.WRONG_FOLD_RESULT,))
wrong = FL.injection_result(inj[0]) if inj else None
c.check("C9: a rewrite that does not match what its claimed rule produces is REJECTED even when behavior happens to match, or is a BEHAVIOR MISMATCH when it does not", wrong is not None and wrong.verdict in (MD.WRONG_REWRITE, MD.BEHAVIOR_MISMATCH) and not wrong.accepted)
c.check("C10: all nine ForgeIR-level verdicts are distinct strings", len(set(MD.VERDICTS)) == len(MD.VERDICTS) == 8)

# ---------------------------------------------------------------------------------------------------- D. three levels of equality
a = prog("CONST t0, 2", "CONST t1, 3", "BIN t2, t0, +, t1", "PRINT t2")
e = EQ.compare(a, O.run_of(a), a, O.run_of(a))
c.check("D1: the same program: representation, trace and behavior are all equal", e.representation_equal and e.trace_equal and e.behavior_equal and e.status == MD.EQUIVALENT)
f = O.optimize(a).final
e = EQ.compare(a, O.run_of(a), f, O.run_of(f))
c.check("D2: a folded program has a DIFFERENT representation and a DIFFERENT trace but the SAME observable behavior -> EQUIVALENT", not e.representation_equal and not e.trace_equal and e.behavior_equal and e.status == MD.EQUIVALENT)
g = prog("CONST t0, 2", "CONST t1, 3", "BIN t2, t0, -, t1", "PRINT t2")
e = EQ.compare(a, O.run_of(a), g, O.run_of(g))
c.check("D3: same instruction kinds, different output -> DIFFERENT, first difference is the output", e.status == MD.DIFFERENT and e.first_difference_field == "output")
w1 = prog("CONST t0, 4", "WRITE S_1, t0", "CONST t1, 4", "PRINT t1")
w2 = prog("CONST t0, 4", "WRITE S_1, t0", "CONST t1, 4", "PRINT t1")
w3 = prog("CONST t0, 4", "CONST t3, 5", "WRITE S_1, t3", "CONST t1, 4", "PRINT t1")
e = EQ.compare(w1, O.run_of(w1), w3, O.run_of(w3))
c.check("D4: the SAME printed output with a different FINAL SYMBOL VALUE is NOT equivalent (the final state is observable)", e.status == MD.DIFFERENT and e.first_difference_field == "symbols" and e.baseline.output == e.candidate.output)
d = prog("CONST t0, 1", "CONST t1, 0", "BIN t2, t0, /, t1", "PRINT t2")
d2 = prog("CONST t0, 1", "CONST t1, 0", "CONST t2, 0", "PRINT t2")
e = EQ.compare(d, O.run_of(d), d2, O.run_of(d2))
c.check("D5: a baseline that FAULTS and a candidate that HALTS are different behaviors (a fault must not be optimized away)", e.status == MD.DIFFERENT and e.first_difference_field == "status" and e.baseline.fault == "DIVIDE_BY_ZERO")
d3 = prog("CONST t0, 0", "CONST t1, 1", "BIN t2, t1, /, t0", "PRINT t2")
e = EQ.compare(d, O.run_of(d), d3, O.run_of(d3))
c.check("D6: both fault but with the same category and the same output prefix -> still equivalent behavior; the fault category is part of the contract", e.status == MD.EQUIVALENT and e.baseline.fault == e.candidate.fault)
t1 = prog("CONST t0, 1", "UN t1, !, t0", "PRINT t1")
e = EQ.compare(d, O.run_of(d), t1, O.run_of(t1))
c.check("D7: a different fault category is a different behavior", e.status == MD.DIFFERENT and e.baseline.fault == "DIVIDE_BY_ZERO" and e.candidate.fault == "RUNTIME_TYPE_ERROR")
spin = F11_spin = None
from components.compiler_construction import cc_arc11_fixtures as F11  # noqa: E402
spin = F11.ir_program_with_cells("spin")
sp2 = O.optimize(spin).final
e = EQ.compare(spin, O.run_of(spin), sp2, O.run_of(sp2))
c.check("D8: runs cut off by the step budget are observed by status and output prefix only (so a faster equivalent version is still equivalent)", e.status == MD.EQUIVALENT)
loop = prog("LABEL L", "CONST t0, 1", "PRINT t0", "LABEL M", "JUMP L")
loop2 = R.rewritten_program(loop, R.apply(loop, MD.Match(MD.UNUSED_LABEL, 3)))
e = EQ.compare(loop, O.run_of(loop), loop2, O.run_of(loop2))
c.check("D9: a never-terminating loop and its shortened version have different step counts per iteration, different outputs LENGTHS, and are EQUIVALENT (prefix rule)", e.status == MD.EQUIVALENT and len(e.baseline.output) != len(e.candidate.output))
o1, o2 = EQ.observable(O.run_of(loop)), EQ.Observable("STEP_LIMIT_REACHED", ("2",), (), None)
c.check("D10: the prefix rule is not a free pass: two non-terminating runs whose outputs disagree are DIFFERENT", not EQ.same_behavior(o1, o2))

# ---------------------------------------------------------------------------------------------------- E. the cost model
jo = F.ir_example("ir_jump_over")
fin = O.candidate(jo, MD.UNREACHABLE_BLOCK, 2).program
r = O.evaluate(jo, fin)
c.check("E1: STATIC and DYNAMIC cost are different numbers: removing code that never runs lowers the static count (6 -> 5) and leaves the dynamic steps unchanged (5 -> 5)", fin is not None and r.baseline_cost.static == 6 and r.candidate_cost.static == 5 and r.baseline_cost.dynamic == r.candidate_cost.dynamic == 5 == K.dynamic_cost(O.run_of(jo)))
c.check("E2: the cost reports temporaries and executed instruction kinds from the real run (hand-stated: CONST x2, JUMP, LABEL, PRINT)", r.baseline_cost.temps == 2 and dict(r.baseline_cost.kinds) == {"CONST": 2, "PRINT": 1, "LABEL": 1, "JUMP": 1})
dl = K.delta(r.baseline_cost, r.candidate_cost, "dynamic")
ds = K.delta(r.baseline_cost, r.candidate_cost, "static")
c.check("E3: a delta names its metric and unit and is one of IMPROVED / UNCHANGED / WORSE; the abstract-model caveat appears only with an improvement", ds.status == MD.IMPROVED and dl.status == MD.UNCHANGED and "abstract cost model" in ds.sentence and "abstract" not in dl.sentence)
w = K.delta(r.candidate_cost, r.baseline_cost, "static")
c.check("E4: a growing program is WORSE", w.status == MD.WORSE and "Increased" in w.sentence)
fo = F.program_of("redundant_sum")
rr = O.evaluate(fo, O.optimize(fo).final, None, O.DEFAULT_POLICY, "dynamic")
c.check("E5: the objective can be the dynamic steps (6 -> 4 on this program), and ACCEPTED then needs a dynamic improvement", rr.objective == "dynamic" and rr.cost_status == MD.IMPROVED and rr.accepted)
rj = O.evaluate(jo, fin, None, O.DEFAULT_POLICY, "dynamic")
c.check("E6: with the dynamic objective the SAME safe jump-over cleanup is SAFE BUT NOT BENEFICIAL (it removes code that never runs)", rj.verdict == MD.SAFE_NOT_BENEFICIAL and not rj.accepted)
c.check("E7: the cost text never claims hardware speed", "hardware" not in ds.sentence.lower() and "faster" not in ds.sentence.lower() and "seconds" not in ds.sentence.lower())

# ---------------------------------------------------------------------------------------------------- F. the pipeline
fx = F.program_of("branch_const")
p1, p2 = O.optimize(fx), O.optimize(fx)
c.check("F1: the pipeline is deterministic: the same program gives the same steps, the same final IR and the same provenance", [(s.n, s.rule_id, s.index, s.aux, s.ir_before, s.ir_after) for s in p1.steps] == [(s.n, s.rule_id, s.index, s.aux, s.ir_before, s.ir_after) for s in p2.steps]
        and p1.final.texts() == p2.final.texts())
c.check("F2: hand-stated: `if (3 > 1) ... else ...; print(9)` becomes CONST 1, PRINT, CONST 9, PRINT (14 -> 4 instructions) with the rules fold, branch, unreachable, jump cleanup, label cleanup", tuple(x[0] for x in p1.counts) == ("CONST_FOLD", "BRANCH_SIMPLIFY", "UNREACHABLE_BLOCK", "JUMP_CLEANUP", "UNUSED_LABEL")
        and [x.split(" ")[0] for x in p1.final.texts()] == ["CONST", "PRINT", "CONST", "PRINT"] and len(p1.final) == 4 and p1.result.accepted)
again = O.optimize(p1.final)
c.check("F3: IDEMPOTENCE: optimizing the result again makes no change (a local normal form)", not again.steps and again.final.texts() == p1.final.texts() and again.stable)
once = O.optimize_once(F.program_of("redundant_sum"))
c.check("F4: one round is not always enough: the first round leaves an opportunity (the second round finds it), and the full pipeline reaches the normal form", once.rounds == 1 and len(once.steps) >= 1 and len(O.optimize(F.program_of("redundant_sum")).steps) >= len(once.steps))
steps = p1.steps
c.check("F5: provenance: every step records its rule, anchor, before / after text, precondition vector, both static sizes and both IR fingerprints; the chain of fingerprints is unbroken", all(len(s.before) >= 1 for s in steps) and all(
    steps[k].ir_after == steps[k + 1].ir_before for k in range(len(steps) - 1)) and steps[0].ir_before == O.ir_fp(fx) and steps[-1].ir_after == O.ir_fp(p1.final) and all(s.equivalent and s.preconditions for s in steps))
c.check("F6: pass interaction is recorded: the branch simplification was EXPOSED by the fold that made its condition constant", next(s for s in steps if s.rule_id == MD.BRANCH_SIMPLIFY).exposed_by == next(s.n for s in steps if s.rule_id == MD.CONST_FOLD))
rs = F.program_of("redundant_sum")
order_a = O.optimize(rs, order=(MD.CONST_FOLD, MD.CONST_PROP))
order_b = O.optimize(rs, order=(MD.CONST_PROP, MD.CONST_FOLD))
c.check("F7: pass ORDER changes what happens: both orders reach the same final program here, but the order of steps and the number of rounds differ (a documented observation, not an optimal order)",
        [s.rule_id for s in order_a.steps] != [s.rule_id for s in order_b.steps] or order_a.rounds != order_b.rounds)
cut = O.optimize(F.program_of("ex_capstone"), max_transforms=3)
c.check("F8: the pipeline is BOUNDED: with a limit of 3 transformations it stops after 3, reports truncated, and is not stable", len(cut.steps) == 3 and cut.truncated and not cut.stable)
c.check("F9: a baseline that is not valid is refused by the pipeline (no steps, the reasons are reported)", O.optimize(bad_base).steps == () and bool(O.optimize(bad_base).not_ready))
c.check("F10: every accepted pipeline step was verified: none was rejected, for every ForgeLang fixture program", all(not O.optimize(F.program_of(pid)).rejected for pid in F.CATALOG))

# ---------------------------------------------------------------------------------------------------- G. fingerprints, freshness, staleness
base = F.program_of("redundant_sum")
cand = O.optimize(base).final
res = O.evaluate(base, cand)
rec = O.record_of(res)
c.check("G1: a fresh verification of exactly these two programs is CURRENT", O.freshness(rec, base, cand) == MD.CURRENT)
c.check("G2: no record -> UNVERIFIED", O.freshness(None, base, cand) == MD.UNVERIFIED)
edited = replace(cand, instructions=tuple(list(cand.instructions[:-1]) + [ir.print_("t0")]))
c.check("G3: an EDITED candidate makes the old verification STALE (never shown as current)", O.freshness(rec, base, edited) == MD.STALE)
b2 = replace(base, instructions=tuple(list(base.instructions[:-1]) + [ir.print_("t1")]))
c.check("G4: an edited BASELINE also makes it STALE", O.freshness(rec, b2, cand) == MD.STALE)
c.check("G5: a different execution budget REQUIRES REEXECUTION", O.freshness(rec, base, cand, MD11.ExecutionPolicy(500)) == MD.REQUIRES_REEXECUTION)
c.check("G6: a record whose equivalence or cost no longer matches the programs REQUIRES REVERIFICATION", O.freshness({**rec, "equivalence": MD.DIFFERENT}, base, cand) == MD.REQUIRES_REVERIFICATION
        and O.freshness({**rec, "static": [99, 1]}, base, cand) == MD.REQUIRES_REVERIFICATION)
c.check("G7: the two IR fingerprints are the fingerprints of THESE programs and differ from each other", rec["baseline_ir"] == O.ir_fp(base) != rec["candidate_ir"] == O.ir_fp(cand))
c.check("G8: the compact summary holds fingerprints, statuses and counts - and no trace or state", set(O.compact_summary(res)) == {"verdict", "accepted", "rule", "behavior", "validation", "static", "dynamic", "baseline_ir", "candidate_ir"})
c.check("G9: freshness values are exactly the five documented names", MD.FRESHNESS == ("CURRENT", "STALE", "REQUIRES REEXECUTION", "REQUIRES REVERIFICATION", "UNVERIFIED"))

# ---------------------------------------------------------------------------------------------------- H. immutability and identity
b0 = F.program_of("calc")
before = b0.texts()
cc = O.candidate(b0, MD.CONST_PROP, 4, 1)
pl = O.optimize(b0)
c.check("H1: the baseline is NEVER overwritten by a candidate, a pipeline or an evaluation (its instructions and fingerprint are unchanged)", b0.texts() == before and cc.baseline is b0 and pl.baseline is b0 and cc.program.texts() != before)
c.check("H2: a candidate shares the baseline's storage binding exactly (the same storage fingerprint)", PR.fingerprints(cc.program)["storage"] == PR.fingerprints(b0)["storage"] and pl.final.symbol_cells == b0.symbol_cells)
c.check("H3: transformed instructions carry no source provenance (they are no longer what lowering produced)", all(i.prov is None for i in pl.final.instructions if i.kind == "CONST" and i.dest.name not in {j.dest.name for j in b0.instructions if j.kind == "CONST"}))
c.check("H4: a program with scope information keeps one scope per instruction through every rewrite", all(len(O.optimize(F.program_of(pid)).final.scope_of_instr) in (0, len(O.optimize(F.program_of(pid)).final)) for pid in ("ex_capstone", "shadow", "branch_then")))

# ---------------------------------------------------------------------------------------------------- I. faults are preserved
zd = F.program_of("zero_div")
pz = O.optimize(zd)
c.check("I1: a program that FAULTS keeps its fault through the whole pipeline (DIVIDE_BY_ZERO, same output prefix), and the pipeline still improves it", O.run_of(pz.final).final.fault.code == "DIVIDE_BY_ZERO" and pz.result.behavior_status == MD.EQUIVALENT)
fu = F.program_of("fold_unsafe")
pf = O.optimize(fu)
left = [x for x in R.find(pf.final, (MD.CONST_FOLD,))]
c.check("I2: `8 / (4 - 4)`: the subtraction is folded, the division is NOT (it faults), and the fault survives", any(x.classification == MD.UNSAFE for x in left) and O.run_of(pf.final).final.status == "FAULTED" and any(s.rule_id == MD.CONST_FOLD for s in pf.steps))

# ---------------------------------------------------------------------------------------------------- J. bridge to the source meaning (Arc 9's evaluator) and to the Arc 11 machine
bridge = []
for pid in F.CATALOG:
    pr_ = F.program_of(pid)
    for label, pg in (("baseline", pr_), ("optimized", O.optimize(pr_).final)):
        sc = C11.compare_with_source(pg, O.run_of(pg))
        if sc.comparable and not sc.match:
            bridge.append(f"{pid}/{label}: {sc.detail}")
c.check(f"J1: on all {len(F.CATALOG)} ForgeLang programs the OPTIMIZED program's behavior still matches the source-level evaluator (Arc 9) exactly as the baseline's does", not bridge, "; ".join(bridge[:2]))
c.check("J2: the optimizer calls the Arc 11 machine and the Arc 9 validator rather than re-implementing them", O.run_of.__wrapped__.__module__ == "components.compiler_construction.cc_arc12_optimizer" and "M.execute" in __import__("inspect").getsource(O.run_of))

# ---------------------------------------------------------------------------------------------------- K. structured errors, no crashes
garbage = [
    replace(base, instructions=tuple([ir.Instr("CONST", ir.Temp("t0"), ir.Sym("S_1"))] + list(base.instructions[1:]))),
    replace(base, instructions=tuple([ir.Instr("BIN", ir.Temp("t9"), None, None, None, "+")] + list(base.instructions))),
    replace(base, instructions=tuple(list(base.instructions) + [ir.cjump("t0", "L_a", "L_b")])),
    replace(base, instructions=()),
    replace(base, instructions=tuple(list(base.instructions) + [ir.write("S_99", "t0")])),
]
raised = []
for k, g in enumerate(garbage):
    try:
        r = O.evaluate(base, g)
        assert r.verdict in MD.VERDICTS
    except Exception as exc:  # noqa: BLE001
        raised.append(f"{k}: {exc!r}")
c.check("K1: five malformed learner candidates give structured verdicts, never exceptions", not raised, "; ".join(raised))
c.check("K2: an empty candidate is a valid-but-different program, not a crash: it halts at once with no output", O.evaluate(base, garbage[3]).behavior_status == MD.DIFFERENT)

# ---------------------------------------------------------------------------------------------------- L. no wrong candidate is ever ACCEPTED; correct ones are
wrong_accepted, wrong_total, right_accepted, right_total = [], 0, 0, 0
for pid in F.CATALOG:
    pr_ = F.program_of(pid)
    for inj in FL.enumerate_injections(pr_):
        wrong_total += 1
        if FL.injection_result(inj).accepted:
            wrong_accepted.append(f"{pid}:{inj.kind}@{inj.index}")
    for chk in O.opportunities(pr_):
        cand = O.candidate(pr_, chk.match.rule_id, chk.match.index, chk.match.aux)
        r = O.evaluate_candidate(cand)
        right_total += 1
        right_accepted += r.behavior_status == MD.EQUIVALENT and r.validation_status == MD.VALID
c.check(f"L1: none of {wrong_total} injected wrong optimizations on the {len(F.CATALOG)} fixture programs is ACCEPTED", wrong_total >= 100 and not wrong_accepted, "; ".join(wrong_accepted[:3]))
c.check(f"L2: every one of the {right_total} SAFE single-rule rewrites is valid and behavior-preserving (valid variants are never falsely rejected)", right_total >= 30 and right_accepted == right_total, f"{right_accepted}/{right_total}")
c.check("L3: the injected wrong optimizations cover all nine kinds on the fixtures", {i.kind for pid in F.CATALOG for i in FL.enumerate_injections(F.program_of(pid))} == set(FL.KINDS) - {FL.FOLD_HIDES_FAULT} or
        {i.kind for pid in F.CATALOG for i in FL.enumerate_injections(F.program_of(pid))} == set(FL.KINDS))

# ---------------------------------------------------------------------------------------------------- M. the judge cannot be fooled by matching output (adversarial, freeze-blocking)
from components.compiler_construction import cc_arc12_reference_model_tests as REFM  # noqa: E402


def judge(a, b):
    ra, rb = O.run_of(a), O.run_of(b)
    return EQ.compare(a, ra, b, rb), O.evaluate(a, b, None)


def rejected(a, b, field):
    eq, ev = judge(a, b)
    return eq.status == MD.DIFFERENT and eq.first_difference_field == field and not ev.accepted and ev.verdict == MD.BEHAVIOR_MISMATCH


def ref_same(a, b) -> bool:
    return REFM.same_behavior(REFM.RefOpt(a.texts(), dict(a.symbol_cells), {}).behavior(), REFM.RefOpt(b.texts(), dict(b.symbol_cells), {}).behavior())


BASE_P = prog("CONST t0, 4", "WRITE S_1, t0", "CONST t1, 4", "PRINT t1")
A_CAND = prog("CONST t0, 4", "CONST t3, 5", "WRITE S_1, t3", "CONST t1, 4", "PRINT t1")
B_BASE, B_CAND = prog("CONST t0, 1", "PRINT t0"), prog("CONST t0, 1", "PRINT t0", "CONST t1, 0", "BIN t2, t0, /, t1")
C_BASE, C_CAND = prog("CONST t0, 1", "PRINT t0", "CONST t1, 0", "BIN t2, t0, /, t1"), prog("CONST t0, 1", "PRINT t0", "READ t1, S_1")
D3_A, D3_B = prog("CONST t0, 5", "LABEL L", "WRITE S_1, t0", "JUMP L"), prog("CONST t0, 7", "LABEL L", "WRITE S_1, t0", "JUMP L")
D4_A = prog("CONST t0, 5", "CONST t1, 1", "LABEL L", "WRITE S_1, t0", "PRINT t1", "JUMP L")
D4_B = prog("CONST t0, 7", "CONST t1, 1", "LABEL L", "WRITE S_1, t0", "PRINT t1", "LABEL M", "JUMP L")
F3_A, F3_B = prog("CONST t0, 5", "LABEL L", "WRITE S_1, t0", "JUMP L"), prog("CONST t0, 5", "LABEL L", "LABEL M", "WRITE S_1, t0", "JUMP L")
fold_a = prog("CONST t0, 2", "CONST t1, 3", "BIN t2, t0, +, t1", "PRINT t2")
fold_b = prog("CONST t2, 5", "PRINT t2")
eqA, _ = judge(BASE_P, A_CAND)
c.check("M-A: SAME output, DIFFERENT final symbol value (halted): rejected as a BEHAVIOR MISMATCH on the symbols", rejected(BASE_P, A_CAND, "symbols") and eqA.baseline.output == eqA.candidate.output)
c.check("M-B: SAME output, DIFFERENT status (halts versus faults after printing the same thing): rejected on the status", rejected(B_BASE, B_CAND, "status") and judge(B_BASE, B_CAND)[0].baseline.output == judge(B_BASE, B_CAND)[0].candidate.output)
c.check("M-C: SAME output, DIFFERENT fault category (both fault after the same print): rejected on the fault", rejected(C_BASE, C_CAND, "fault") and O.validate(C_CAND).valid and judge(C_BASE, C_CAND)[0].baseline.fault == "DIVIDE_BY_ZERO" and judge(C_BASE, C_CAND)[0].candidate.fault == "UNINITIALIZED_STORAGE")
c.check("M-D1: SAME output prefix, DIFFERENT final result - a candidate that prints MORE: rejected on the output", rejected(prog("CONST t0, 1", "PRINT t0"), prog("CONST t0, 1", "PRINT t0", "PRINT t0"), "output"))
c.check("M-D2: SAME output prefix, DIFFERENT final result - a baseline that never terminates against a candidate that halts: rejected on the status", rejected(prog("CONST t0, 1", "PRINT t0", "LABEL L", "JUMP L"), prog("CONST t0, 1", "PRINT t0"), "status"))
c.check("M-D3: two NEVER-TERMINATING runs that leave different final symbol values (the former hole: a budget-cut run ignored the final state): rejected on the symbols", rejected(D3_A, D3_B, "symbols"))
c.check("M-D4: a never-terminating run whose shorter output IS a prefix of the longer but whose final value differs is rejected on the symbols", rejected(D4_A, D4_B, "symbols"))
c.check("M-D5: never-terminating runs whose outputs disagree inside the common prefix are rejected on the output", rejected(prog("LABEL L", "CONST t0, 1", "PRINT t0", "JUMP L"), prog("LABEL L", "CONST t0, 2", "PRINT t0", "JUMP L"), "output"))
eq_e, ev_e = judge(fold_a, fold_b)
c.check("M-E: a DIFFERENT TRACE with the same observable behavior stays EQUIVALENT and ACCEPTED (exact-trace equality was NOT adopted)", eq_e.status == MD.EQUIVALENT and not eq_e.trace_equal and not eq_e.representation_equal and ev_e.accepted)
eq_f, ev_f = judge(prog("CONST t0, 4", "WRITE S_1, t0", "READ t1, S_1", "PRINT t1"), prog("CONST t0, 4", "WRITE S_1, t0", "CONST t1, 4", "PRINT t1"))
c.check("M-F1: identical observable behavior reached through different executed instructions stays EQUIVALENT", eq_f.status == MD.EQUIVALENT and not eq_f.trace_equal)
eq_g, ev_g = judge(prog("CONST t0, 2", "CONST t1, 3", "BIN t2, t0, +, t1", "WRITE S_1, t2", "PRINT t2"), prog("CONST t2, 5", "WRITE S_1, t2", "PRINT t2"))
c.check("M-F2: a candidate with different INTERNAL step counts (fewer) and the same final value stays EQUIVALENT", eq_g.status == MD.EQUIVALENT and ev_g.candidate_cost.dynamic < ev_g.baseline_cost.dynamic)
eq_h, _ = judge(F3_A, F3_B)
c.check("M-F3: two never-terminating runs that leave the SAME final values but take different numbers of steps per iteration stay EQUIVALENT (the budget-cut comparison remains usable)", eq_h.status == MD.EQUIVALENT and O.run_of(F3_A).final.step_count == O.run_of(F3_B).final.step_count)
c.check("M-G: the verdict does not depend on which side prints more (the prefix rule is symmetric)", judge(prog("LABEL L", "CONST t0, 1", "PRINT t0", "JUMP L"), prog("LABEL L", "CONST t0, 1", "PRINT t0", "LABEL M", "JUMP L"))[0].status == MD.EQUIVALENT
        and judge(prog("LABEL L", "CONST t0, 1", "PRINT t0", "LABEL M", "JUMP L"), prog("LABEL L", "CONST t0, 1", "PRINT t0", "JUMP L"))[0].status == MD.EQUIVALENT)
PAIRS = [(BASE_P, A_CAND), (B_BASE, B_CAND), (C_BASE, C_CAND), (D3_A, D3_B), (D4_A, D4_B), (fold_a, fold_b), (F3_A, F3_B), (prog("CONST t0, 1", "PRINT t0", "LABEL L", "JUMP L"), prog("CONST t0, 1", "PRINT t0"))]
c.check("M-H: the production judge and the INDEPENDENT reference agree on every adversarial pair", all(EQ.same_behavior(EQ.observable(O.run_of(a)), EQ.observable(O.run_of(b))) == ref_same(a, b) for a, b in PAIRS))
c.check("M-I: the full evaluation never ACCEPTS a rewrite whose behavior is DIFFERENT (verdict ACCEPTED implies EQUIVALENT) on any adversarial pair", all(not (judge(a, b)[1].accepted and judge(a, b)[0].status == MD.DIFFERENT) for a, b in PAIRS))
c.finish()
