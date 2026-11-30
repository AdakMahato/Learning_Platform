"""Analysis-guided compiler DECISIONS (Arc 13's bridge to Arc 12).

Arc 12's closed rule set sees one straight-line block; it cannot know what a READ after a join holds or whether a store is overwritten on every path. Arc 13's analyses supply exactly that. This module is the
BRIDGE, and it is deliberately small: two EXPLICIT, analysis-guided decision kinds, each with a pattern, explicit preconditions and a classification (SAFE / UNSAFE / NOT APPLICABLE, Arc 12's vocabulary):

    GLOBAL_CONST_READ   a READ of a symbol is replaced by a CONST when EVERY definition that may reach it (reaching definitions) is a WRITE of the SAME constant.
    DEAD_STORE_WRITE    a WRITE is deleted when its symbol is NOT live after it (liveness, with the observable-final-state boundary) and the access cannot fault.

These are NOT added to Arc 12's rule set and there is no second optimizer: the rewrites are built with Arc 12's own `rewrite` helper, every candidate is judged by Arc 12's `evaluate` (the Arc 9 validator, the Arc 11
machine, the observable-behavior comparison, the abstract cost model) and the local Arc 12 pipeline then runs over the result. An analysis result may only authorise a decision while it is CURRENT for this
exact program and graph and its facts re-derive; a stale or unverified result authorises nothing. A CORRECT analysis does not make a decision correct, and a correct decision rule applied to a WRONG analysis
is how an unsafe optimization is made: both are tested separately.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc12_model as MD12
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_defuse as DU
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction.cc_arc11_model import ExecutionProgram

GLOBAL_CONST, DEAD_STORE = "GLOBAL_CONST_READ", "DEAD_STORE_WRITE"
DECISIONS = (GLOBAL_CONST, DEAD_STORE)
DECISION_NAMES = {GLOBAL_CONST: "Global constant propagation (from reaching definitions)", DEAD_STORE: "Dead-store elimination (from liveness)"}
DECISION_PATTERN = {GLOBAL_CONST: "a READ of a bound symbol", DEAD_STORE: "a WRITE to a bound symbol"}
DECISION_EFFECT = {GLOBAL_CONST: "replace the READ with a CONST of the constant every reaching definition stores", DEAD_STORE: "delete the WRITE (and the CONST that fed it, when nothing else uses it)"}
DECISION_ANALYSIS = {GLOBAL_CONST: MD.RD, DEAD_STORE: MD.LV}
DECISION_PRECONDITIONS: dict[str, tuple[tuple[str, str], ...]] = {
    GLOBAL_CONST: (("IS_READ", "the instruction is a READ of a symbol"), ("ANALYSIS_CURRENT", "the reaching-definitions result is CURRENT for this exact program and graph and its facts re-derive"),
                   ("HAS_REACHING_DEFINITION", "at least one definition may reach the READ (otherwise it may read a never-initialized variable)"),
                   ("ALL_STORE_CONSTANTS", "every definition that may reach the READ is a WRITE of a compile-time constant"), ("SAME_CONSTANT", "they all store the same constant"),
                   ("SYMBOL_ACTIVE", "the symbol's scope is active at the READ")),
    DEAD_STORE: (("IS_WRITE", "the instruction is a WRITE to a symbol"), ("ANALYSIS_CURRENT", "the liveness result is CURRENT for this exact program and graph and its facts re-derive"),
                 ("BOUNDARY_OBSERVABLE", "the analysis treated every symbol's FINAL value as observable (a program's final state is part of its behavior)"),
                 ("NOT_LIVE_AFTER", "the symbol is not live after the WRITE: no path reads this value before it is overwritten"), ("SYMBOL_ACTIVE", "the symbol's scope is active at the WRITE, so the WRITE cannot fault")),
}
PATTERN_IDS = {GLOBAL_CONST: ("IS_READ",), DEAD_STORE: ("IS_WRITE",)}


def authorize(program: ExecutionProgram, result: MD.AnalysisResult) -> tuple[bool, str, tuple[str, ...]]:
    """May this result authorise a decision? Only when it validates (fingerprints, convergence, a fixed point of the faithful equations) AND is CURRENT (its facts re-derive from a fresh analysis)."""
    v = A.validate(program, result)
    fresh = A.freshness(A.record_of(result), program, result.kind, result.vars)
    ok = v.valid and fresh == MD.CURRENT
    return ok, fresh if v.valid or fresh != MD.CURRENT else (MD.STALE if "PROGRAM_FINGERPRINT" in v.codes() or "CFG_FINGERPRINT" in v.codes() else MD.REQUIRES_VERIFICATION), v.codes()


def _const_store(program: ExecutionProgram, du: DU.DefUse, d: MD.Definition):
    """If definition d is a WRITE whose stored temporary is a CONST defined earlier in the same block: (value, type); else None."""
    ins = program.instructions
    w = ins[d.instr]
    if w.kind != ir.WRITE or not isinstance(w.b, ir.Temp):
        return None
    g = DU.graph_of(program)
    start = g.span(d.block).start
    for j in range(d.instr - 1, start - 1, -1):
        dd = ins[j].defines()
        if isinstance(dd, ir.Temp) and dd.name == w.b.name:
            return (ins[j].a.value, ins[j].a.ty) if ins[j].kind == ir.CONST and isinstance(ins[j].a, ir.Lit) else None
    return None


def _pre(rule: str, rows: list[tuple[str, bool | None, str]]) -> tuple[MD12.Precondition, ...]:
    texts = dict(DECISION_PRECONDITIONS[rule])
    got = {pid: (h, ev) for pid, h, ev in rows}
    return tuple(MD12.Precondition(pid, texts[pid], got[pid][0] if pid in got else None, got[pid][1] if pid in got else "", pid in PATTERN_IDS[rule]) for pid, _ in DECISION_PRECONDITIONS[rule])


def _check(rule: str, index: int, rows: list[tuple[str, bool | None, str]], ok_text: str) -> MD12.Check:
    pre = _pre(rule, rows)
    m = MD12.Match(rule, index, -1)
    if not all(p.holds for p in pre if p.is_pattern):
        miss = next(p for p in pre if p.is_pattern and not p.holds)
        return MD12.Check(m, MD12.NOT_APPLICABLE, pre, f"the pattern is absent: {miss.text} - {miss.evidence}")
    bad = [p for p in pre if p.holds is False]
    if bad:
        return MD12.Check(m, MD12.UNSAFE, pre, "UNSAFE - the pattern matches but " + "; ".join(f"{p.text} does not hold ({p.evidence})" if p.evidence else f"{p.text} does not hold" for p in bad))
    return MD12.Check(m, MD12.SAFE, pre, ok_text)


def check(program: ExecutionProgram, rule: str, index: int, result: MD.AnalysisResult, *, require_current: bool = True) -> MD12.Check:
    """Classify one decision at one instruction from an analysis result. `require_current=False` is the careless pipeline that trusts whatever result it is handed (a stale or wrong one)."""
    ins = program.instructions
    x = ins[index] if 0 <= index < len(ins) else None
    du = DU.extract(program, MD.VARS_SYMBOLS)
    ok_an, fresh, _ = authorize(program, result)
    cur = (ok_an or not require_current, f"the result is {fresh}" if not ok_an else "the result validates and re-derives")
    if rule == GLOBAL_CONST:
        if x is None or x.kind != ir.READ or not isinstance(x.a, ir.Sym) or program.cell_of(x.a.sid) is None:
            return _check(rule, index, [("IS_READ", False, "the instruction is not a READ of a bound symbol")], "")
        sid = x.a.sid
        reach = [d for d in du.defs_of(sid) if d.did in result.before[index]] if result.kind == MD.RD else []
        consts = [(d, _const_store(program, du, d)) for d in reach]
        vals = {c for _, c in consts if c is not None}
        rows = [("IS_READ", True, f"READ of {du.label(sid)}"), ("ANALYSIS_CURRENT", cur[0], cur[1]),
                ("HAS_REACHING_DEFINITION", bool(reach), (f"{len(reach)} definition(s) may reach: " + ", ".join(d.did for d in reach)) if reach else "no definition reaches it"),
                ("ALL_STORE_CONSTANTS", bool(reach) and all(c is not None for _, c in consts), "; ".join(f"{d.did} (instruction {d.instr}, {d.block}) stores " + (f"the constant {c[0]}" if c else "a value that is not a constant") for d, c in consts) or "-"),
                ("SAME_CONSTANT", bool(reach) and all(c is not None for _, c in consts) and len(vals) == 1, ("they all store " + str(next(iter(vals))[0])) if len(vals) == 1 else (f"they store different constants: {sorted(str(v[0]) for v in vals)}" if vals else "-")),
                ("SYMBOL_ACTIVE", program.active_at(index, sid), "the symbol's scope is active here" if program.active_at(index, sid) else "the symbol's scope is not active here")]
        return _check(rule, index, rows, f"every definition that may reach the READ stores the constant {next(iter(vals))[0] if vals else '?'}")
    if x is None or x.kind != ir.WRITE or not isinstance(x.a, ir.Sym) or program.cell_of(x.a.sid) is None:
        return _check(rule, index, [("IS_WRITE", False, "the instruction is not a WRITE to a bound symbol")], "")
    sid = x.a.sid
    live_after = result.kind == MD.LV and sid in result.after[index]
    rows = [("IS_WRITE", True, f"WRITE to {du.label(sid)}"), ("ANALYSIS_CURRENT", cur[0], cur[1]),
            ("BOUNDARY_OBSERVABLE", result.boundary == MD.BOUNDARY_OBSERVABLE, f"the analysis boundary is {result.boundary.lower()}"),
            ("NOT_LIVE_AFTER", result.kind == MD.LV and not live_after, f"{du.label(sid)} is {'live' if live_after else 'not live'} after the WRITE"),
            ("SYMBOL_ACTIVE", program.active_at(index, sid), "the symbol's scope is active here" if program.active_at(index, sid) else "the symbol's scope is not active here")]
    return _check(rule, index, rows, f"{du.label(sid)} is overwritten on every path before any read, and its final value is not this one")


def candidate_program(program: ExecutionProgram, rule: str, index: int, result: MD.AnalysisResult) -> tuple[ExecutionProgram, R.Transform] | None:
    """The rewrite the decision WOULD make (built with Arc 12's helper), whether or not it is SAFE - how a wrong optimization is built on purpose. None when the pattern is absent."""
    x = program.instructions[index]
    du = DU.extract(program, MD.VARS_SYMBOLS)
    if rule == GLOBAL_CONST:
        if x.kind != ir.READ or not isinstance(x.a, ir.Sym):
            return None
        reach = [d for d in du.defs_of(x.a.sid) if d.did in result.before[index]]
        const = next((c for d in reach for c in [_const_store(program, du, d)] if c is not None), None)
        if const is None:
            return None
        t = R.rewrite(program, MD12.Match(rule, index, -1), {index: ir.const(x.dest.name, const[0])}, set(), [], f"replace `{x.text()}` with CONST {const[0]}")
        return R.rewritten_program(program, t), t
    if x.kind != ir.WRITE or not isinstance(x.a, ir.Sym):
        return None
    g = DU.graph_of(program)
    feeder = []
    for j in range(index - 1, g.span(g.block_of(index)).start - 1, -1):
        dd = program.instructions[j].defines()
        if isinstance(dd, ir.Temp) and dd.name == x.b.name:
            feeder = [j]
            break
    t = R.rewrite(program, MD12.Match(rule, index, -1), {}, {index}, feeder, f"delete `{x.text()}`")
    return R.rewritten_program(program, t), t


@dataclass(frozen=True)
class Judgement:
    rule: str
    index: int
    check: MD12.Check
    candidate: ExecutionProgram | None
    evaluation: O.OptimizationResult | None
    sound: bool                  # SAFE by the preconditions AND valid AND behavior-preserving on the machine
    verdict: str


def judge(baseline: ExecutionProgram, rule: str, index: int, result: MD.AnalysisResult, *, require_current: bool = True, candidate: ExecutionProgram | None = None) -> Judgement:
    """Classify the decision, build its candidate (or use `candidate`), and judge it with Arc 12's evaluation against the UNCHANGED baseline. A decision whose preconditions do not hold is rejected even when this
    run's behavior happens to match."""
    ch = check(baseline, rule, index, result, require_current=require_current)
    cand = candidate
    if cand is None and ch.classification != MD12.NOT_APPLICABLE:
        got = candidate_program(baseline, rule, index, result)
        cand = got[0] if got else None
    if cand is None:
        return Judgement(rule, index, ch, None, None, False, ch.classification)
    ev = O.evaluate(baseline, cand, None)
    verdict = ev.verdict
    if ch.classification == MD12.UNSAFE and verdict in (MD12.ACCEPTED, MD12.SAFE_NOT_BENEFICIAL):
        verdict = MD12.REJECTED_UNSAFE
    sound = ch.classification == MD12.SAFE and ev.validation_status == MD12.VALID and ev.behavior_status == MD12.EQUIVALENT
    return Judgement(rule, index, ch, cand, replace(ev, verdict=verdict, accepted=verdict == MD12.ACCEPTED), sound, verdict)


def opportunities(program: ExecutionProgram, rd: MD.AnalysisResult, lv: MD.AnalysisResult, *, safe_only: bool = True) -> tuple[MD12.Check, ...]:
    out = []
    for i, x in enumerate(program.instructions):
        if x.kind == ir.READ:
            c = check(program, GLOBAL_CONST, i, rd)
            if c.classification != MD12.NOT_APPLICABLE and (c.classification == MD12.SAFE or not safe_only):
                out.append(c)
        if x.kind == ir.WRITE:
            c = check(program, DEAD_STORE, i, lv)
            if c.classification != MD12.NOT_APPLICABLE and (c.classification == MD12.SAFE or not safe_only):
                out.append(c)
    return tuple(out)


@dataclass(frozen=True)
class GuidedStep:
    n: int
    rule: str
    index: int
    evidence: str
    static_before: int
    static_after: int


@dataclass(frozen=True)
class GuidedResult:
    baseline: ExecutionProgram
    analysis_steps: tuple[GuidedStep, ...]
    after_analysis: ExecutionProgram
    local: O.PipelineResult
    final: ExecutionProgram
    evaluation: O.OptimizationResult


def guided_optimize(program: ExecutionProgram, max_rounds: int = 12) -> GuidedResult:
    """Apply every SAFE analysis-guided decision (re-analysing after each, so a decision never rests on a stale fact), then run Arc 12's local pipeline over the result, and judge the whole against the baseline."""
    cur, steps = program, []
    for _ in range(max_rounds):
        rd, lv = A.solve(cur, MD.RD), A.solve(cur, MD.LV)
        pick = next(iter(opportunities(cur, rd, lv)), None)
        if pick is None:
            break
        rule, i = pick.match.rule_id, pick.match.index
        res = rd if rule == GLOBAL_CONST else lv
        got = candidate_program(cur, rule, i, res)
        if got is None:
            break
        nxt = got[0]
        if O.validate(nxt).status != MD12.VALID or not _same(program, nxt):
            break
        steps.append(GuidedStep(len(steps) + 1, rule, i, "; ".join(p.evidence for p in pick.preconditions if p.evidence and p.pid not in ("IS_READ", "IS_WRITE"))[:240], len(cur), len(nxt)))
        cur = nxt
    local = O.optimize(cur)
    return GuidedResult(program, tuple(steps), cur, local, local.final, O.evaluate(program, local.final, None))


def _same(a: ExecutionProgram, b: ExecutionProgram) -> bool:
    from components.compiler_construction import cc_arc12_equivalence as EQ
    return EQ.same_behavior(EQ.observable(O.run_of(a)), EQ.observable(O.run_of(b)))
