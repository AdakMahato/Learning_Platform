"""Arc 12 mutation audit of the VERIFICATION: if the production optimizer, cost model, comparison or bookkeeping were wrong, would the independent oracle and the engine expectations notice?

Each mutant is a deliberately broken variant of production, installed temporarily by replacing a function (or a table entry) in a production module. A fixed BATTERY compares production
with the independent reference optimizer and with hand-stated expectations. The unmutated production must pass the battery with ZERO discrepancies; every genuine mutant must be KILLED
(at least one discrepancy). A mutant that survives is not whitelisted: it is analysed (model bug, reference bug, test gap or contract ambiguity) in the report below.

Families (the matrix of the specification):
  constant folding   wrong arithmetic result, fold a non-constant, fold a faulting division, fold a type error
  propagation        use the oldest write, conflate symbols (wrong storage binding), wrong temporary, look across a label (unknown value)
  algebraic          multiply-by-zero as an identity, subtract-from-zero as an identity, operands not rewritten, DIV_SELF without proof
  control flow       wrong branch target, wrong branch polarity, every block "unreachable", jump removed without checking its target
  PRECONDITIONS      each non-pattern precondition of each rule, one at a time, silently ignored
  cost               wrong static count, wrong dynamic count, candidate reported with the baseline's cost
  equivalence        ignore output, ignore final state, ignore fault, require equal traces, compare only output
  provenance         wrong rule id, wrong location, stale before-fingerprint, lost exposure record
  state              candidate collides with baseline, a variation mutates the baseline, optimize mutates the baseline, case contamination
  verification       invalid IR accepted, no benefit required, freshness always CURRENT, record drops the candidate fingerprint
  pipeline           candidates scanned in the wrong order

Run via:
    python -m components.compiler_construction.cc_arc12_mutation_tests
"""

from __future__ import annotations

import contextlib
from dataclasses import replace
from types import SimpleNamespace

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_fixtures as F11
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
from components.compiler_construction.cc_arc12_corpus_tests import HAND, gen_ir, gen_source
from components.compiler_construction.cc_arc12_reference_model_tests import RefOpt, ref_opt_for_source

c = Checker("arc12 mutation audit")


# ---------------------------------------------------------------------------------------------------- the corpus
def with_scopes(program, changes: dict):
    sc = list(program.scope_of_instr)
    for i, s in changes.items():
        sc[i] = s
    return replace(program, scope_of_instr=tuple(sc))


def ref_for(program) -> RefOpt:
    types = {}
    if program.source:
        from components.compiler_construction.cc_arc10_reference_model_tests import RefStorage
        types = {sid: v[1] for sid, v in RefStorage(program.source).symbols.items()}
    return RefOpt(program.texts(), dict(program.symbol_cells), types, list(program.scope_of_instr), dict(program.symbol_scopes), dict(program.scope_parents))


def build_corpus() -> list[tuple[str, object]]:
    out: list[tuple[str, object]] = []
    for name, lines, _, _ in HAND:
        out.append(("hand:" + name, PR.from_lines(lines)))
    out.append(("hand:unreachable_defines_a_temp_used_later", PR.from_lines(["JUMP L", "CONST t0, 1", "LABEL L", "PRINT t0"])))
    for pid in ("redundant_sum", "fold_chain", "fold_unsafe", "fold_mixed", "prop_write", "copy_join", "copy_changed", "alg_join", "alg_trap", "branch_const", "unreach_region", "zero_div", "cap_polarity", "shadow", "ex_capstone"):
        out.append(("fixture:" + pid, F.program_of(pid)))
    for name in ("countdown", "spin", "diamond", "jump_over"):
        out.append(("ir:" + name, F11.ir_program_with_cells(name)))
    scoped = PR.prepare("{\n    int a = 5;\n    print(a);\n}").program
    k = next(n for n, i in enumerate(scoped.instructions) if i.kind == "READ")
    out.append(("scoped:read_after_scope", with_scopes(scoped, {k: "SC0"})))
    scoped2 = PR.prepare("{\n    int a = 5;\n    int b = a;\n    print(b);\n}").program
    k2 = max(n for n, i in enumerate(scoped2.instructions) if i.kind == "READ")
    out.append(("scoped:copy_original_out_of_scope", with_scopes(scoped2, {k2: "SC0"})))
    for seed in range(1, 31):
        out.append((f"genir:{seed}", PR.from_lines(gen_ir(seed))))
    n = 0
    for seed in range(1, 80):
        p = PR.prepare(gen_source(seed))
        if p.ready:
            out.append((f"gen:{seed}", p.program))
            n += 1
        if n >= 30:
            break
    return out


CORPUS = build_corpus()
ORDER = ("CONST_FOLD", "CONST_PROP", "COPY_PROP", "ALG_ADD_ZERO", "ALG_MUL_ONE", "ALG_DIV_SELF", "BRANCH_SIMPLIFY", "UNREACHABLE_BLOCK", "JUMP_CLEANUP", "UNUSED_LABEL")


# ---------------------------------------------------------------------------------------------------- the reference side, computed ONCE (production mutations cannot touch it)
def precompute():
    ref = {}
    for name, program in CORPUS:
        r = ref_for(program)
        ms = r.find()
        rewrites = {}
        for a, ri, ax, rule, cls, rows in ms:
            res = r.apply(rule, a, ax)
            rewrites[(rule, a, ax)] = (res["lines"], list(res["scopes"]))
        locs = {}
        for rule in ORDER:
            for i in range(len(program)):
                cls, rows, ax = r.check(rule, i, -1)
                locs[(rule, i)] = (cls, rows if cls != "NOT APPLICABLE" else None)
        pipe = r.optimize()
        ref[name] = {"matches": [(a, ri, ax, rule, cls, rows) for a, ri, ax, rule, cls, rows in ms], "rewrites": rewrites, "locs": locs, "pipe": pipe, "beh": r.behavior(), "cost": r.cost(),
                     "fcost": pipe["opt"].cost(), "fbeh": pipe["opt"].behavior()}
    return ref


REF = precompute()


def prod_matches(program):
    return [(m.match.index, MD.RULES.index(m.match.rule_id), m.match.aux, m.match.rule_id, m.classification, [(p.pid, p.holds) for p in m.preconditions]) for m in R.find(program, MD.RULES)]


# ---------------------------------------------------------------------------------------------------- the battery components
def battery_rules(first_only: bool = True) -> list[str]:
    bad: list[str] = []
    for name, program in CORPUS:
        ref = REF[name]
        if prod_matches(program) != ref["matches"]:
            bad.append(f"{name}: matches differ")
            if first_only:
                return bad
            continue
        for (rule, a, ax), (lines, scopes) in ref["rewrites"].items():
            t = R.apply(program, MD.Match(rule, a, ax))
            if t is None or [x.text() for x in t.instructions] != lines or list(t.scopes) != scopes:
                bad.append(f"{name}: rewrite {rule}@{a} differs")
                if first_only:
                    return bad
        for (rule, i), (cls, rows) in ref["locs"].items():
            ch = R.check_at(program, rule, i, -1)
            if ch.classification != cls or (rows is not None and [(p.pid, p.holds) for p in ch.preconditions] != rows):
                bad.append(f"{name}: {rule}@{i} classification differs")
                if first_only:
                    return bad
    return bad


def battery_pipeline() -> list[str]:
    bad: list[str] = []
    for name, program in CORPUS:
        ref = REF[name]
        pp = O.optimize(program)
        if pp.not_ready:
            continue
        rp = ref["pipe"]
        if [(s.rule_id, s.index, s.aux) for s in pp.steps] != rp["steps"] or pp.final.texts() != tuple(rp["opt"].lines) or (pp.rounds, pp.stable, pp.truncated) != (rp["rounds"], rp["stable"], rp["truncated"]):
            bad.append(f"{name}: pipeline differs")
            return bad
        if pp.rejected:
            bad.append(f"{name}: production rejected its own rewrite")
            return bad
    return bad


def battery_cost() -> list[str]:
    bad: list[str] = []
    for name, program in CORPUS[::2]:
        ref = REF[name]
        pp = O.optimize(program)
        if pp.not_ready:
            continue
        for label, prog, want in (("baseline", program, ref["cost"]), ("final", pp.final, ref["fcost"])):
            cost = K.cost_of(prog, O.run_of(prog))
            if (cost.static, cost.dynamic, cost.temps, dict(cost.kinds)) != (want["static"], want["dynamic"], want["temps"], want["kinds"]):
                bad.append(f"{name}: {label} cost differs")
                return bad
        r = O.evaluate(program, pp.final)
        if (r.baseline_cost.static, r.baseline_cost.dynamic) != (ref["cost"]["static"], ref["cost"]["dynamic"]) or (r.candidate_cost.static, r.candidate_cost.dynamic) != (ref["fcost"]["static"], ref["fcost"]["dynamic"]):
            bad.append(f"{name}: the evaluation reports the wrong cost")
            return bad
    return bad


def _prog(*lines):
    return PR.from_lines(list(lines))


EQUIV = [  # (name, baseline, candidate, expected status, representation_equal, trace_equal, first difference field)
    ("same", _prog("CONST t0, 2", "PRINT t0"), _prog("CONST t0, 2", "PRINT t0"), "EQUIVALENT", True, True, None),
    ("fold_traces_differ", _prog("CONST t0, 2", "CONST t1, 3", "BIN t2, t0, +, t1", "PRINT t2"), _prog("CONST t2, 5", "PRINT t2"), "EQUIVALENT", False, False, None),
    ("output_differs", _prog("CONST t0, 2", "PRINT t0"), _prog("CONST t0, 3", "PRINT t0"), "DIFFERENT", False, False, "output"),
    ("final_state_differs", _prog("CONST t0, 4", "WRITE S_1, t0", "CONST t1, 4", "PRINT t1"), _prog("CONST t0, 4", "CONST t3, 5", "WRITE S_1, t3", "CONST t1, 4", "PRINT t1"), "DIFFERENT", False, False, "symbols"),
    ("fault_becomes_halt", _prog("CONST t0, 1", "CONST t1, 0", "BIN t2, t0, /, t1", "PRINT t2"), _prog("CONST t0, 1", "CONST t1, 0", "CONST t2, 0", "PRINT t2"), "DIFFERENT", False, False, "status"),
    ("fault_category_differs", _prog("CONST t0, 1", "CONST t1, 0", "BIN t2, t0, /, t1", "PRINT t2"), _prog("CONST t0, 1", "UN t1, !, t0", "PRINT t1"), "DIFFERENT", False, False, "fault"),
    ("same_fault_same_prefix", _prog("CONST t0, 1", "CONST t1, 0", "BIN t2, t0, /, t1", "PRINT t2"), _prog("CONST t0, 0", "CONST t1, 1", "BIN t2, t1, /, t0", "PRINT t2"), "EQUIVALENT", False, False, None),
    ("output_order", _prog("CONST t0, 1", "CONST t1, 2", "PRINT t0", "PRINT t1"), _prog("CONST t0, 1", "CONST t1, 2", "PRINT t1", "PRINT t0"), "DIFFERENT", False, False, "output"),
    ("non_terminating_symbols_differ", _prog("CONST t0, 5", "LABEL L", "WRITE S_1, t0", "JUMP L"), _prog("CONST t0, 7", "LABEL L", "WRITE S_1, t0", "JUMP L"), "DIFFERENT", False, False, "symbols"),
    ("non_terminating_symbols_same", _prog("CONST t0, 5", "LABEL L", "WRITE S_1, t0", "JUMP L"), _prog("CONST t0, 5", "LABEL L", "LABEL M", "WRITE S_1, t0", "JUMP L"), "EQUIVALENT", False, False, None),
    ("same_output_different_status", _prog("CONST t0, 1", "PRINT t0"), _prog("CONST t0, 1", "PRINT t0", "CONST t1, 0", "BIN t2, t0, /, t1"), "DIFFERENT", False, False, "status"),
    ("same_output_different_final_value", _prog("CONST t0, 4", "WRITE S_1, t0", "CONST t1, 4", "PRINT t1"), _prog("CONST t0, 4", "CONST t3, 5", "WRITE S_1, t3", "CONST t1, 4", "PRINT t1"), "DIFFERENT", False, False, "symbols"),
    ("non_terminating_prefix", _prog("LABEL L", "CONST t0, 1", "PRINT t0", "LABEL M", "JUMP L"), _prog("LABEL L", "CONST t0, 1", "PRINT t0", "JUMP L"), "EQUIVALENT", False, False, None),
    ("non_terminating_disagree", _prog("LABEL L", "CONST t0, 1", "PRINT t0", "JUMP L"), _prog("LABEL L", "CONST t0, 2", "PRINT t0", "JUMP L"), "DIFFERENT", False, False, "output"),
]


def battery_equivalence() -> list[str]:
    bad: list[str] = []
    for name, a, b, status, rep, tr, field in EQUIV:
        e = EQ.compare(a, O.run_of(a), b, O.run_of(b))
        if (e.status, e.representation_equal, e.trace_equal, e.first_difference_field) != (status, rep, tr, field):
            bad.append(f"{name}: {(e.status, e.representation_equal, e.trace_equal, e.first_difference_field)}")
    return bad


def battery_verdicts() -> list[str]:
    bad: list[str] = []
    p = _prog("CONST t0, 2", "CONST t1, 3", "BIN t2, t0, +, t1", "PRINT t2")
    got = {
        "accepted": O.evaluate_candidate(O.candidate(p, MD.CONST_FOLD, 2)).verdict,
        "not_beneficial": O.evaluate_candidate(O.candidate(_prog("CONST t0, 1", "WRITE S_1, t0", "READ t1, S_1", "PRINT t1"), MD.CONST_PROP, 2, 1)).verdict,
        "unsafe_equal": O.evaluate_candidate(O.candidate(_prog("CONST t9, 4", "WRITE S_1, t9", "LABEL L", "READ t0, S_1", "READ t1, S_1", "BIN t2, t0, /, t1", "PRINT t2"), MD.ALG_DIV_SELF, 5)).verdict,
        "mismatch": O.evaluate_candidate(O.candidate(_prog("CONST t0, 1", "WRITE S_1, t0", "CONST t1, 2", "WRITE S_1, t1", "READ t2, S_1", "PRINT t2"), MD.CONST_PROP, 4, 1)).verdict,
        "invalid": O.evaluate(_prog("CONST t0, 1", "PRINT t0"), _prog("CONST t0, 1", "JUMP L_x", "PRINT t0")).verdict,
        "not_ready": O.evaluate(_prog("CONST t0, 1", "PRINT t5"), _prog("CONST t0, 1", "PRINT t5")).verdict,
        "not_applicable": O.evaluate(p, p, R.check_at(p, MD.CONST_FOLD, 0)).verdict,
    }
    want = {"accepted": MD.ACCEPTED, "not_beneficial": MD.SAFE_NOT_BENEFICIAL, "unsafe_equal": MD.REJECTED_UNSAFE, "mismatch": MD.BEHAVIOR_MISMATCH, "invalid": MD.INVALID_CANDIDATE,
            "not_ready": MD.NOT_READY, "not_applicable": MD.REJECTED_NOT_APPLICABLE}
    bad += [f"{k}: {got[k]}" for k in want if got[k] != want[k]]
    inj = FL.enumerate_injections(F.program_of("redundant_sum"), (FL.WRONG_FOLD_RESULT,))
    if not inj or FL.injection_result(inj[0]).verdict not in (MD.WRONG_REWRITE, MD.BEHAVIOR_MISMATCH):
        bad.append("wrong fold result accepted")
    return bad


def battery_provenance() -> list[str]:
    bad: list[str] = []
    for pid in ("branch_const", "redundant_sum", "ex_capstone"):
        program = F.program_of(pid)
        pp = O.optimize(program)
        r = ref_opt_for_source(program.source)
        rp = r.optimize()
        if [(s.rule_id, s.index, s.aux) for s in pp.steps] != rp["steps"]:
            bad.append(f"{pid}: provenance rule / location differs")
            return bad
        cur, fps = r, [PR.ir_fingerprint(ir.parse_unit(r.lines).instructions)]
        for rule, i, ax in rp["steps"]:
            res = cur.apply(rule, i, ax)
            cur = cur.with_lines(res["lines"], res["scopes"])
            fps.append(PR.ir_fingerprint(ir.parse_unit(cur.lines).instructions))
        if [s.ir_before for s in pp.steps] != fps[:-1] or [s.ir_after for s in pp.steps] != fps[1:]:
            bad.append(f"{pid}: the fingerprint chain differs")
            return bad
    bc = O.optimize(F.program_of("branch_const")).steps
    if bc[0].exposed_by is not None or next(s for s in bc if s.rule_id == MD.BRANCH_SIMPLIFY).exposed_by != 1:
        bad.append("exposure record differs")
    rs = O.optimize(F.program_of("redundant_sum")).steps
    if rs[1].rule_id != MD.CONST_PROP or rs[1].exposed_by != 1:
        bad.append("exposure record differs (propagation exposed by the fold)")
    return bad


def battery_freshness() -> list[str]:
    bad: list[str] = []
    base = F.program_of("redundant_sum")
    cand = O.optimize(base).final
    rec = O.record_of(O.evaluate(base, cand))
    edited_c = replace(cand, instructions=tuple(list(cand.instructions[:-1]) + [ir.print_("t0")]))
    edited_b = replace(base, instructions=tuple(list(base.instructions[:-1]) + [ir.print_("t1")]))
    got = [O.freshness(rec, base, cand), O.freshness(None, base, cand), O.freshness(rec, base, edited_c), O.freshness(rec, edited_b, cand), O.freshness(rec, base, cand, MD11.ExecutionPolicy(500)),
           O.freshness({**rec, "equivalence": MD.DIFFERENT}, base, cand), O.freshness({**rec, "static": [99, 1]}, base, cand)]
    want = [MD.CURRENT, MD.UNVERIFIED, MD.STALE, MD.STALE, MD.REQUIRES_REEXECUTION, MD.REQUIRES_REVERIFICATION, MD.REQUIRES_REVERIFICATION]
    bad += [f"freshness {k}: {g}" for k, (g, w) in enumerate(zip(got, want)) if g != w]
    if not (rec["baseline_ir"] != rec["candidate_ir"] and rec["candidate_ir"] == O.ir_fp(cand)):
        bad.append("record fingerprints")
    return bad


PRIVATE: set = set()          # ids of the private program copies the state battery hands to the in-place-mutating mutants (they never touch a shared, cached program)


def battery_state() -> list[str]:
    bad: list[str] = []
    base = replace(F.program_of("calc"))                     # a PRIVATE copy: a mutant that mutates its argument must not corrupt the shared, cached programs
    PRIVATE.add(id(base))
    before = base.texts()
    cc = O.candidate(base, MD.CONST_PROP, 4, 1)
    if cc.baseline is not base or cc.program is base or cc.program.texts() == before:
        bad.append("candidate collides with the baseline")
    O.optimize(base)
    if base.texts() != before:
        bad.append("optimize mutated the baseline")
    priv = replace(F.program_of("alg_trap"))
    PRIVATE.add(id(priv))
    inj = FL.enumerate_injections(priv, (FL.DIV_SELF_UNPROVEN,))[0]
    b0 = inj.baseline.texts()
    FL.counterexamples(inj, FL.varying_literals(inj.baseline)[0][0])
    if inj.baseline.texts() != b0:
        bad.append("a variation mutated the baseline")
    first = [FL.build_case(cid).candidate.texts() for cid in FL.CASE_IDS]
    FL.build_case(FL.CASE_IDS[3])
    second = [FL.build_case(cid).candidate.texts() for cid in reversed(FL.CASE_IDS)][::-1]
    if first != second:
        bad.append("case contamination: building the cases in a different order changed a candidate")
    if len({t for t in first}) != 6:
        bad.append("two cases share a candidate")
    return bad


COMPONENTS = {"rules": lambda: battery_rules(), "pipeline": battery_pipeline, "cost": battery_cost, "equiv": battery_equivalence, "verdicts": battery_verdicts, "prov": battery_provenance,
              "fresh": battery_freshness, "state": battery_state}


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


# ---------------------------------------------------------------------------------------------------- installing mutants
@contextlib.contextmanager
def patched(obj, name, value):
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


@contextlib.contextmanager
def many(*managers):
    with contextlib.ExitStack() as st:
        for m in managers:
            st.enter_context(m)
        yield


SEM = R.sem
IR0 = R.ir


def shim_sem(binary=None, unary=None):
    ns = SimpleNamespace(**{k: getattr(SEM, k) for k in dir(SEM) if not k.startswith("__")})
    if binary:
        ns.apply_binary = binary
    if unary:
        ns.apply_unary = unary
    return ns


def shim_ir(**over):
    ns = SimpleNamespace(**{k: getattr(IR0, k) for k in dir(IR0) if not k.startswith("__")})
    for k, v in over.items():
        setattr(ns, k, v)
    return ns


def m_wrong_arith():
    return patched(R, "sem", shim_sem(binary=lambda op, a, b: SEM.apply_binary(op, a, b) + 1 if op == "+" and not isinstance(SEM.apply_binary(op, a, b), bool) else SEM.apply_binary(op, a, b)))


def m_fold_nonconstant():
    orig = R._const_of
    def bad(ins, i, op):
        got = orig(ins, i, op)
        if got is not None or not isinstance(op, ir.Temp):
            return got
        j = R._def_in_block(ins, i, op.name)
        return None if j is None else (j, ir.Lit(0))
    return patched(R, "_const_of", bad)


def m_fold_div_zero():
    def lenient(op, a, b):
        if op == "/" and b == 0:
            return 0
        return SEM.apply_binary(op, a, b)
    return patched(R, "sem", shim_sem(binary=lenient))


def m_fold_type_error():
    def lenient(op, a, b):
        try:
            return SEM.apply_binary(op, a, b)
        except SEM.RuntimeFault as e:
            if e.code == "TYPE_FAULT":
                return 0
            raise
    return patched(R, "sem", shim_sem(binary=lenient))


def m_oldest_write():
    orig = R._writes_to
    return patched(R, "_writes_to", lambda program, ins, i, cell: list(reversed(orig(program, ins, i, cell))))


def m_conflate_symbols():
    return patched(R, "_cell", lambda program, o: (program.symbol_cells[0][1] if program.symbol_cells else None) if isinstance(o, ir.Sym) and o.sid in dict(program.symbol_cells) else None)


def m_wrong_temp():
    return patched(R, "ir", shim_ir(const=lambda dest, value, prov=None: IR0.const(dest + "9", value, prov)))


def m_across_labels():
    def back(ins, i):
        j = i - 1
        while j >= 0 and ins[j].kind not in ir.TERMINATORS:
            if ins[j].kind != ir.LABEL:
                yield j
            j -= 1
    return patched(R, "_back", back)


def m_mul_zero_identity():
    return patched_item(R._CHECKERS, MD.ALG_MUL_ONE, R._check_alg(MD.ALG_MUL_ONE, 0, ("*",), ("/",)))


def m_zero_minus_x():
    return patched_item(R._CHECKERS, MD.ALG_ADD_ZERO, R._check_alg(MD.ALG_ADD_ZERO, 0, ("+", "-"), ()))


def m_operands_not_rewritten():
    return patched(R, "_subst_use", lambda x, old, new: x)


def skipping(rule, pid):
    orig = R._CHECKERS[rule]

    def run(program, i, aux):
        ch = orig(program, i, aux)
        if ch.classification == MD.NOT_APPLICABLE:
            return ch
        pre = tuple(replace(p, holds=True) if p.pid == pid and p.holds is False else p for p in ch.preconditions)
        return replace(ch, preconditions=pre, classification=MD.SAFE if all(p.holds for p in pre) else MD.UNSAFE)
    return patched_item(R._CHECKERS, rule, run)


def m_branch(kind):
    orig = R.apply

    def bad(program, match):
        t = orig(program, match)
        if t is None or match.rule_id != MD.BRANCH_SIMPLIFY:
            return t
        x = program.instructions[match.index]
        chosen = t.after[0]
        other = x.c.name if chosen == f"JUMP {x.b.name}" else x.b.name
        new = list(t.instructions)
        k = next(n for n, i in enumerate(new) if i.text() == chosen)
        new[k] = ir.jump(other if kind == "polarity" else "L_nowhere")
        return replace(t, instructions=tuple(new))
    return patched(R, "apply", bad)


def m_all_unreachable():
    orig = R._cfg
    return patched(R, "_cfg", lambda ins: replace(orig(ins), reachable=frozenset()))


def m_static_count():
    return patched(K, "static_cost", lambda program: len(program.instructions) - 1)


def m_dynamic_count():
    return patched(K, "dynamic_cost", lambda run: run.final.step_count + 1)


def m_stale_cost():
    orig = K.cost_of
    state = {"n": 0, "first": None}

    def bad(program, run):
        state["n"] += 1
        got = orig(program, run)
        if state["n"] % 2 == 1:
            state["first"] = got
            return got
        return state["first"]
    return patched(K, "cost_of", bad)


def _wrap_first_difference(skip):
    orig = EQ._first_difference

    def bad(a, b):
        if skip == "output":
            a, b = replace(a, output=()), replace(b, output=())
        elif skip == "symbols":
            a, b = replace(a, symbols=()), replace(b, symbols=())
        elif skip == "fault":
            a, b = replace(a, fault=None), replace(b, fault=None)
        elif skip == "only_output":
            a, b = replace(a, status="X", symbols=(), fault=None), replace(b, status="X", symbols=(), fault=None)
        return orig(a, b)
    return patched(EQ, "_first_difference", bad)


def m_budget_cut_ignores_final_state():
    """Reinstates the former hole: a run cut off by its step budget is compared by status and output prefix only (final symbol values ignored)."""
    orig = EQ._first_difference

    def bad(a, b):
        if a.status == "STEP_LIMIT_REACHED" and b.status == "STEP_LIMIT_REACHED":
            a, b = replace(a, symbols=()), replace(b, symbols=())
        return orig(a, b)
    return patched(EQ, "_first_difference", bad)


def m_require_equal_traces():
    orig = EQ.compare

    def bad(base_prog, base_run, cand_prog, cand_run):
        e = orig(base_prog, base_run, cand_prog, cand_run)
        return replace(e, status=MD.DIFFERENT, behavior_equal=False) if not e.trace_equal else e
    return patched(EQ, "compare", bad)


def m_provstep(**mod):
    orig = O.ProvStep

    def make(*a):
        s = orig(*a)
        kw = {}
        if "rule" in mod:
            kw["rule_id"] = MD.CONST_FOLD
        if "location" in mod:
            kw["index"] = s.index + 1
        if "stale" in mod:
            kw["ir_before"] = "stale0000000"
        if "exposure" in mod:
            kw["exposed_by"] = None
        return replace(s, **kw)
    return patched(O, "ProvStep", make)


def m_candidate_collision():
    orig = O.candidate

    def bad(program, rule, index, aux=-1):
        c0 = orig(program, rule, index, aux)
        return None if c0 is None else replace(c0, baseline=c0.program)
    return patched(O, "candidate", bad)


def m_vary_mutates():
    def bad(program, index, value):
        ins = list(program.instructions)
        ins[index] = ir.const(ins[index].dest.name, value)
        if id(program) in PRIVATE:
            object.__setattr__(program, "instructions", tuple(ins))
            return program
        return replace(program, instructions=tuple(ins))
    return patched(FL, "vary", bad)


def m_optimize_mutates():
    orig = O.optimize

    def bad(program, *a, **k):
        r = orig(program, *a, **k)
        if r.steps and id(program) in PRIVATE:
            object.__setattr__(program, "instructions", r.final.instructions)
        return r
    return patched(O, "optimize", bad)


def m_case_contamination():
    orig = FL.build_case
    last = {}

    def bad(case_id):
        got = orig(case_id)
        prev = last.get("v")
        last["v"] = got
        return replace(got, candidate=prev.candidate) if prev is not None and prev.case.case_id != case_id and case_id in ("alg_trap", "branch_fold") else got
    return patched(FL, "build_case", bad)


def m_invalid_accepted():
    return patched(O, "validate", lambda program: V9_VALID)


def m_always_improved():
    orig = K.delta
    return patched(K, "delta", lambda b, a, metric="static": replace(orig(b, a, metric), status=MD.IMPROVED))


def m_always_current():
    return patched(O, "freshness", lambda record, baseline, candidate_program, policy=O.DEFAULT_POLICY: MD.CURRENT)


def m_record_drops_candidate():
    orig = O.record_of
    return patched(O, "record_of", lambda result: {**orig(result), "candidate_ir": result.baseline_ir})


def m_reverse_scan():
    orig = R.find
    return patched(R, "find", lambda program, rules=MD.RULES: tuple(reversed(orig(program, rules))))


from components.compiler_construction import cc_arc9_validator as V9  # noqa: E402

V9_VALID = V9.Report(V9.VALID, ())

MUTANTS: list[tuple[str, str, str, tuple, object]] = [
    ("fold-wrong-result", "constant folding", "an addition folds to the wrong constant", ("rules",), m_wrong_arith),
    ("fold-nonconstant", "constant folding", "an operand that is not a CONST is folded as if it were zero", ("rules",), m_fold_nonconstant),
    ("fold-division-by-zero", "constant folding", "a division by zero is folded (the fault disappears)", ("rules",), m_fold_div_zero),
    ("fold-type-error", "constant folding", "an operation on mismatched types is folded", ("rules",), m_fold_type_error),
    ("prop-oldest-write", "propagation", "the OLDEST write is treated as the latest (propagation across an intervening write)", ("rules",), m_oldest_write),
    ("prop-conflated-symbols", "propagation", "every symbol is treated as living in the same location", ("rules",), m_conflate_symbols),
    ("prop-wrong-temp", "propagation", "rewrites define a different temporary", ("rules",), m_wrong_temp),
    ("prop-across-labels", "propagation", "knowledge is carried across a label (an unknown value is treated as known)", ("rules",), m_across_labels),
    ("alg-mul-zero", "algebraic", "multiplication by ZERO is treated as an identity", ("rules",), m_mul_zero_identity),
    ("alg-zero-minus-x", "algebraic", "0 - x is treated as an identity", ("rules",), m_zero_minus_x),
    ("alg-operands-not-rewritten", "algebraic", "the uses of a deleted operation are not rewritten", ("rules",), m_operands_not_rewritten),
    ("branch-wrong-target", "control flow", "the simplified branch jumps to a label that does not exist", ("rules",), lambda: m_branch("target")),
    ("branch-wrong-polarity", "control flow", "the simplified branch jumps to the OTHER outcome's label", ("rules",), lambda: m_branch("polarity")),
    ("unreachable-everything", "control flow", "every non-entry block is treated as statically unreachable", ("rules",), m_all_unreachable),
    ("cost-static", "cost", "the static instruction count is one too small", ("cost",), m_static_count),
    ("cost-dynamic", "cost", "the dynamic step count is one too large", ("cost",), m_dynamic_count),
    ("cost-stale-measurement", "cost", "the candidate is reported with the baseline's cost", ("cost",), m_stale_cost),
    ("equiv-ignore-output", "equivalence", "output differences are ignored", ("equiv",), lambda: _wrap_first_difference("output")),
    ("equiv-ignore-final-state", "equivalence", "final symbol values are ignored", ("equiv",), lambda: _wrap_first_difference("symbols")),
    ("equiv-ignore-fault", "equivalence", "the fault category is ignored", ("equiv",), lambda: _wrap_first_difference("fault")),
    ("equiv-only-output", "equivalence", "only the output is compared (different behavior accepted because output matches)", ("equiv",), lambda: _wrap_first_difference("only_output")),
    ("equiv-budget-cut-ignores-final-state", "equivalence", "a run cut off by its budget is judged by status and output prefix only (the former hole)", ("equiv",), m_budget_cut_ignores_final_state),
    ("equiv-require-equal-traces", "equivalence", "equal TRACES are required (valid optimizations are rejected)", ("equiv",), m_require_equal_traces),
    ("prov-wrong-rule", "provenance", "every recorded step claims constant folding", ("prov",), lambda: m_provstep(rule=1)),
    ("prov-wrong-location", "provenance", "every recorded location is off by one", ("prov",), lambda: m_provstep(location=1)),
    ("prov-stale-before", "provenance", "the before-fingerprint of every step is stale", ("prov",), lambda: m_provstep(stale=1)),
    ("prov-lost-exposure", "provenance", "which step exposed an opportunity is not recorded", ("prov",), lambda: m_provstep(exposure=1)),
    ("state-candidate-collision", "state", "the candidate's baseline field is the candidate itself", ("state",), m_candidate_collision),
    ("state-vary-mutates-baseline", "state", "varying a literal changes the baseline in place", ("state",), m_vary_mutates),
    ("state-optimize-mutates-baseline", "state", "optimize overwrites the baseline's instructions", ("state",), m_optimize_mutates),
    ("state-case-contamination", "state", "building a case returns the previous case's candidate", ("state",), m_case_contamination),
    ("verify-invalid-accepted", "verification", "an invalid candidate IR is treated as valid", ("verdicts",), m_invalid_accepted),
    ("verify-no-benefit-needed", "verification", "every candidate counts as an improvement", ("verdicts",), m_always_improved),
    ("verify-always-current", "verification", "freshness is always CURRENT", ("fresh",), m_always_current),
    ("verify-record-drops-candidate", "verification", "the record stores the baseline's fingerprint as the candidate's", ("fresh",), m_record_drops_candidate),
    ("pipeline-reverse-scan", "pipeline", "candidates are scanned from the last instruction to the first", ("pipeline",), m_reverse_scan),
]
# one mutant per non-pattern precondition of every rule: the precondition is silently ignored
for rule in MD.RULES:
    for pid, _ in MD.RULE_PRECONDITIONS[rule]:
        if pid not in MD.PATTERN_IDS[rule]:
            MUTANTS.append((f"ignore-{rule}-{pid}", "PRECONDITIONS", f"{rule}: the precondition {pid} is never checked", ("rules",), (lambda r=rule, p=pid: skipping(r, p))))

def _snapshot() -> dict:
    """Identity, instruction texts and fingerprints of every CACHED / SHARED program the battery and the fixtures hand out, plus the reference optimizer's own lines."""
    shared = {("corpus", n): p for n, p in CORPUS}
    shared.update({("fixture", pid): F.program_of(pid) for pid in F.CATALOG})
    shared.update({("ir", n): F.ir_example(n) for n in F.IR_EXAMPLES})
    return {"progs": {k: (id(p), p.texts(), O.ir_fp(p), p.scope_of_instr, p.symbol_cells) for k, p in shared.items()}, "objs": shared, "ref": {n: tuple(REF[n]["pipe"]["opt"].lines) for n in REF},
            "ref_in": {n: tuple(ref_for(p).lines) for n, p in CORPUS}}


SNAP = _snapshot()

# ---------------------------------------------------------------------------------------------------- 1. the unmutated production passes the whole battery with zero discrepancies
clean = battery()
c.check(f"1.1: the unmutated production passes the whole battery ({len(CORPUS)} programs, {len(EQUIV)} equivalence pairs, verdicts, provenance, freshness, state) with ZERO discrepancies", not clean, "; ".join(clean[:3]))
c.check("1.2: the battery has all eight components", set(COMPONENTS) == {"rules", "pipeline", "cost", "equiv", "verdicts", "prov", "fresh", "state"})

# ---------------------------------------------------------------------------------------------------- 2. every mutant is killed
# Analysis of a suspected equivalent mutant: `ignore ALG_DIV_SELF.OPERAND_INTEGER` looked redundant (OPERAND_NONZERO already requires a known non-zero integer constant). It is NOT equivalent:
# the precondition VECTOR still differs on a source-less program whose operand type is unknown, so the battery (which compares vectors, not only classifications) kills it.
EQUIVALENT_MUTANTS: dict[str, str] = {}
survivors, killed, by_family, equiv_check = [], 0, {}, []
for mid, family, desc, comps, make in MUTANTS:
    with make():
        found = battery(comps)
    fam = by_family.setdefault(family, [0, 0])
    fam[1] += 1
    if mid in EQUIVALENT_MUTANTS:
        equiv_check.append((mid, found))
        fam[0] += 1
        killed += 1
    elif found:
        killed += 1
        fam[0] += 1
    elif False:
        fam[0] += 1
        killed += 1
    else:
        survivors.append(f"{mid} ({desc})")
total = len(MUTANTS)
c.check(f"2.1: all {total} mutants in {len(by_family)} families are KILLED by the battery (a suspected equivalent mutant was analysed: it is killed, see the comment above EQUIVALENT_MUTANTS)", not survivors, "; ".join(survivors[:4]))
print("mutants per family (killed / total):", {k: tuple(v) for k, v in by_family.items()})
print("documented equivalent mutants:", EQUIVALENT_MUTANTS)
c.check("2.1b: each documented equivalent mutant genuinely SURVIVES (no input in the battery distinguishes it) - the claim is checked, not assumed", all(not found for _, found in equiv_check) and len(equiv_check) == len(EQUIVALENT_MUTANTS), str(equiv_check))
c.check("2.2: the PRECONDITION family contains one mutant for every non-pattern precondition of every rule", sum(1 for m in MUTANTS if m[1] == "PRECONDITIONS") == sum(len(MD.RULE_PRECONDITIONS[r]) - len(MD.PATTERN_IDS[r]) for r in MD.RULES))
c.check("2.3: the matrix covers every family the specification names (folding, propagation, algebraic, control flow, cost, equivalence, provenance, state)", {"constant folding", "propagation", "algebraic", "control flow", "cost", "equivalence", "provenance", "state"} <= set(by_family))

# ---------------------------------------------------------------------------------------------------- 3. the battery is restored after every mutant
after = battery()
# ---------------------------------------------------------------------------------------------------- 3b. MUTATION ISOLATION: no mutation candidate can alter a cached baseline / reference program object
now = _snapshot()
changed_progs = [k for k, v in SNAP["progs"].items() if (now["progs"][k][1:] != v[1:]) or (k[0] != "ir" and now["objs"][k] is not SNAP["objs"][k])]    # IR examples are built fresh on each call: compared by content only
c.check(f"3.2: after all {total} mutants, every one of the {len(SNAP['progs'])} cached / shared program objects has the same instructions (and, for cached ones, is the SAME object), fingerprint, scopes and bindings (nothing mutated a cached baseline)", not changed_progs, str(changed_progs[:3]))
c.check("3.3: the reference optimizer's precomputed programs and the reference views of the corpus are unchanged (no mutant reached the reference side)", now["ref"] == SNAP["ref"] and now["ref_in"] == SNAP["ref_in"])
shared_prog = F.program_of("calc")
before_texts, before_fp = shared_prog.texts(), O.ir_fp(shared_prog)
with many(m_optimize_mutates(), m_vary_mutates()):
    O.optimize(shared_prog)
    FL.vary(shared_prog, next(i for i, x in enumerate(shared_prog.instructions) if x.kind == "CONST"), 99)
c.check("3.4: the two IN-PLACE mutants (optimize overwrites its argument, a variation edits its argument), run directly on a SHARED cached program, leave it untouched: they only act on registered private copies", shared_prog.texts() == before_texts and O.ir_fp(shared_prog) == before_fp)
private = replace(F.program_of("calc"))
PRIVATE.add(id(private))
pre = private.texts()
with many(m_optimize_mutates(), m_vary_mutates()):
    O.optimize(private)
    FL.vary(private, next(i for i, x in enumerate(private.instructions) if x.kind == "CONST"), 99)
c.check("3.5: ... and the same mutants DO corrupt a registered private copy (so the isolation result is meaningful, not a mutant that does nothing), while the shared original stays intact", private.texts() != pre and shared_prog.texts() == before_texts)
PRIVATE.discard(id(private))
c.check("3.6: the private-copy registry is empty outside the state battery's own copies, so no shared object can ever be registered by accident", id(shared_prog) not in PRIVATE and all(id(p) not in PRIVATE for p in SNAP["objs"].values()))
c.check("3.1: after all mutants the production modules are exactly as before (the battery passes again)", not after, "; ".join(after[:3]))

# ---------------------------------------------------------------------------------------------------- 4. defense in depth: the PIPELINE's own verification catches an unsound rule
with m_oldest_write():
    prog_ = F.program_of("prop_write")
    pr = O.optimize(prog_)
    c.check("4.1: with an unsound propagation rule installed, the pipeline's per-step verification against the ORIGINAL baseline rejects the bad rewrite and the final program still preserves behavior",
            bool(pr.rejected) and pr.result.behavior_status == MD.EQUIVALENT and O.run_of(pr.final).output == O.run_of(prog_).output, str(pr.rejected))
c.check("4.2: and with the rule restored the same pipeline rejects nothing", not O.optimize(F.program_of("prop_write")).rejected)
c.finish()
