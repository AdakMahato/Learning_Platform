"""ForgeAnalysis V1: the ONE authoritative dataflow framework (Arc 13).

Reaching definitions and liveness are two PROBLEMS posed to one framework. A problem fixes: the DIRECTION facts travel, the fact DOMAIN, the MERGE operator, the block TRANSFER function and the
BOUNDARY fact (all written down in `cc_arc13_model`). The framework supplies: the shared block-level effect tables, a deterministic WORKLIST solver (one incremental `step` and a `solve` loop that
calls it), instruction-level facts, provenance ("why is this fact here / gone?"), fingerprints, freshness, an independent fixed-point validator and a first-divergence comparison.

    solve(program, kind, vars, boundary, policy)   -> AnalysisResult            (the worklist solver; a non-default `policy` is a deliberately FAULTY analyzer a learner can repair)
    solver_session(...) / step(...)                 one block processing at a time (the worklist the learner operates)
    validate(program, result)                       fingerprints, version, convergence, structure and an independent FIXED-POINT recheck of the faithful equations
    freshness(record, program, kind, ...)           CURRENT / STALE / REQUIRES REANALYSIS / REQUIRES VERIFICATION / UNVERIFIED
    explain / why_not                               a fact's evidence path, generated from the result (never canned text)
    first_divergence / diff_results                 the earliest semantic difference between two results, and the structured difference

Everything is deterministic: blocks are processed in a fixed traversal order, sets are frozensets and only ever DISPLAYED sorted; no clock, no randomness, no global state.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from functools import lru_cache

from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction.cc_arc11_model import ExecutionProgram
from components.compiler_construction.cc_arc13_defuse import DefUse, Graph, extract, graph_of, program_fp
from components.compiler_construction.cc_arc13_model import (ANALYSIS_VERSION, BACKWARD, BOUNDARY_ALL, BOUNDARY_EMPTY, BOUNDARY_OBSERVABLE, CONVERGED, CURRENT, DEFAULT_BOUNDARY, DIRECTION, FORWARD, INTERSECTION,
                                                             LV, MAX_BLOCKS, MAX_HISTORY, MERGE, RD, REQUIRES_REANALYSIS, REQUIRES_VERIFICATION, SAFETY_FACTOR, SAFETY_LIMIT, STALE, UNION, UNVERIFIED, VARS_SYMBOLS,
                                                             AnalysisPolicy, AnalysisResult, Divergence, Explanation, StepRecord, Validation)

FAITHFUL = AnalysisPolicy()
Facts = frozenset


def _h(*parts) -> str:
    h = hashlib.sha1()
    for p in parts:
        h.update(("|" + str(p)).encode("utf-8"))
    return h.hexdigest()[:12]


@dataclass(frozen=True)
class Problem:
    analysis_id: str
    direction: str
    domain: str
    merge: str
    may_must: str
    transfer: str
    boundary: str
    convergence: str


def problem_of(kind: str, boundary: str | None = None) -> Problem:
    if kind == RD:
        return Problem(RD, FORWARD, "the program's definitions (D1, D2, ...)", UNION, "MAY", "OUT = GEN ∪ (IN − KILL)", boundary or DEFAULT_BOUNDARY[RD], "the worklist is empty")
    return Problem(LV, BACKWARD, "the program's tracked variables", UNION, "MAY", "IN = USE ∪ (OUT − DEF)", boundary or DEFAULT_BOUNDARY[LV], "the worklist is empty")


# ---------------------------------------------------------------------------------------------------- block effect tables (shared by the solver, the validator and the visuals)
@dataclass(frozen=True)
class Effects:
    """Per block: for reaching definitions GEN / KILL, for liveness USE / DEF (the other pair is empty)."""
    gen: tuple[tuple[str, Facts], ...]
    kill: tuple[tuple[str, Facts], ...]
    use: tuple[tuple[str, Facts], ...]
    defs: tuple[tuple[str, Facts], ...]

    def GEN(self, b): return dict(self.gen)[b]
    def KILL(self, b): return dict(self.kill)[b]
    def USE(self, b): return dict(self.use)[b]
    def DEF(self, b): return dict(self.defs)[b]


@lru_cache(maxsize=512)
def effects_of(program: ExecutionProgram, vars_policy: str = VARS_SYMBOLS) -> Effects:
    g, du = graph_of(program), extract(program, vars_policy)
    gen, kill, use, dfs = [], [], [], []
    all_by_var: dict[str, list[str]] = {}
    for d in du.defs:
        all_by_var.setdefault(d.var, []).append(d.did)
    for b in g.blocks:
        span = g.span(b)
        last: dict[str, str] = {}
        defvars: list[str] = []
        used_before_def: list[str] = []
        for i in span:
            for v in du.instr_use_vars[i]:
                if v not in defvars and v not in used_before_def:
                    used_before_def.append(v)
            d = du.instr_def[i]
            if d is not None:
                v = du.definition(d).var
                last[v] = d
                if v not in defvars:
                    defvars.append(v)
        gset = frozenset(last.values())
        kset = frozenset(d for v in defvars for d in all_by_var.get(v, ())) - gset
        gen.append((b, gset))
        kill.append((b, kset))
        use.append((b, frozenset(used_before_def)))
        dfs.append((b, frozenset(defvars)))
    return Effects(tuple(gen), tuple(kill), tuple(use), tuple(dfs))


def domain_of(program: ExecutionProgram, kind: str, vars_policy: str = VARS_SYMBOLS) -> Facts:
    du = extract(program, vars_policy)
    return frozenset(d.did for d in du.defs) if kind == RD else frozenset(v.vid for v in du.vars)


def boundary_fact(program: ExecutionProgram, kind: str, name: str, vars_policy: str = VARS_SYMBOLS) -> Facts:
    if name == BOUNDARY_EMPTY:
        return frozenset()
    if name == BOUNDARY_ALL:
        return domain_of(program, kind, vars_policy)
    du = extract(program, vars_policy)
    return frozenset(v.vid for v in du.vars if v.kind == "symbol")        # BOUNDARY_OBSERVABLE: every bound symbol's final value is observable


# ---------------------------------------------------------------------------------------------------- the solver context (the problem + the policy applied to the tables)
@dataclass(frozen=True)
class Ctx:
    program: ExecutionProgram
    kind: str
    vars: str
    g: Graph
    du: DefUse
    direction: str
    merge: str
    boundary_name: str
    boundary: Facts
    boundary_blocks: tuple[str, ...]
    order: tuple[str, ...]
    nbrs: tuple[tuple[str, tuple[str, ...]], ...]           # block -> the blocks its incoming fact is merged from
    deps: tuple[tuple[str, tuple[str, ...]], ...]           # block -> the blocks whose incoming fact depends on this block's outgoing fact
    transfer: tuple[tuple[str, tuple[Facts, Facts]], ...]   # block -> (generated, removed)
    skip_enqueue: tuple[str, ...]
    policy: AnalysisPolicy

    def neighbours(self, b): return dict(self.nbrs)[b]
    def dependents(self, b): return dict(self.deps)[b]

    def apply(self, b: str, s: Facts) -> Facts:
        gen, rem = dict(self.transfer)[b]
        return gen | (s - rem)


def _hit(names: tuple[str, ...], b: str) -> bool:
    return "*" in names or b in names


def make_ctx(program: ExecutionProgram, kind: str, vars_policy: str = VARS_SYMBOLS, boundary: str | None = None, policy: AnalysisPolicy = FAITHFUL) -> Ctx:
    g, du = graph_of(program), extract(program, vars_policy)
    fx = effects_of(program, vars_policy)
    declared = boundary or DEFAULT_BOUNDARY[kind]
    used = policy.boundary or declared
    direction = policy.direction or DIRECTION[kind]
    order = g.blocks if direction == FORWARD else tuple(reversed(g.blocks))
    missed = set(policy.missed_edges)
    nb, dp = {}, {}
    for b in g.blocks:
        if direction == FORWARD:
            nb[b] = tuple(p for p in g.pred(b) if (p, b) not in missed)
        else:
            nb[b] = tuple(s for s in g.succ(b) if (b, s) not in missed)
    for b in g.blocks:
        dp[b] = tuple(x for x in order if b in nb[x])
    all_defs = domain_of(program, kind, vars_policy)
    tr = {}
    for b in g.blocks:
        if kind == RD:
            gen, kill = fx.GEN(b), fx.KILL(b)
            if _hit(policy.drop_gen, b):
                gen = frozenset()
            if _hit(policy.drop_kill, b):
                kill = frozenset()
            if _hit(policy.extra_kill, b):
                kill = all_defs - gen
            tr[b] = (gen, kill)
        else:
            use, dfs = fx.USE(b), fx.DEF(b)
            if _hit(policy.drop_use, b):
                use = frozenset()
            if _hit(policy.drop_def, b):
                dfs = frozenset()
            tr[b] = (use, dfs)
    bblocks = (g.blocks[:1] if direction == FORWARD else g.exits) if g.blocks else ()
    return Ctx(program, kind, vars_policy, g, du, direction, policy.merge or MERGE[kind], used, boundary_fact(program, kind, used, vars_policy), bblocks, order,
               tuple(nb.items()), tuple(dp.items()), tuple(tr.items()), policy.skip_enqueue, policy)


# ---------------------------------------------------------------------------------------------------- the worklist stepper
@dataclass(frozen=True)
class SolverState:
    inp: tuple[tuple[str, Facts], ...]
    outp: tuple[tuple[str, Facts], ...]
    pending: tuple[str, ...]
    waves: tuple[tuple[str, int], ...]
    reasons: tuple[tuple[str, str], ...]
    steps: tuple[StepRecord, ...]
    count: int
    truncated: bool
    stopped: str | None                                     # None while running; CONVERGED / SAFETY LIMIT when the loop ended

    @property
    def done(self) -> bool:
        return self.stopped is not None


def initial_state(ctx: Ctx) -> SolverState:
    e = tuple((b, frozenset()) for b in ctx.g.blocks)
    return SolverState(e, e, ctx.order, tuple((b, 0) for b in ctx.order), tuple((b, "on the initial worklist") for b in ctx.order), (), 0, False, CONVERGED if not ctx.order else None)


def _merge(ctx: Ctx, b: str, outp: dict[str, Facts]) -> Facts:
    ns = ctx.neighbours(b)
    if ctx.merge == INTERSECTION:
        m = frozenset.intersection(*[outp[n] for n in ns]) if ns else frozenset()
    else:
        m = frozenset().union(*[outp[n] for n in ns]) if ns else frozenset()
    return m | ctx.boundary if b in ctx.boundary_blocks else m


def limit_of(ctx: Ctx) -> int:
    return ctx.policy.safety_limit if ctx.policy.safety_limit is not None else SAFETY_FACTOR * max(1, len(ctx.g.blocks))


def step(ctx: Ctx, st: SolverState) -> SolverState:
    """Process the FIRST pending block: recompute its incoming fact from its neighbours (plus the boundary), apply its transfer, and when its outgoing fact changed append every dependent that is not
    already pending (traversal order). The solver ends CONVERGED when the worklist empties and SAFETY LIMIT when the defensive bound is hit first."""
    if st.done:
        return st
    if not st.pending:
        return replace(st, stopped=CONVERGED)
    if st.count >= limit_of(ctx):
        return replace(st, stopped=SAFETY_LIMIT)
    inp, outp = dict(st.inp), dict(st.outp)
    waves, reasons = dict(st.waves), dict(st.reasons)
    b, rest = st.pending[0], list(st.pending[1:])
    reason, wave = reasons.get(b, ""), waves.get(b, 0)
    incoming = _merge(ctx, b, outp)
    outgoing = ctx.apply(b, incoming)
    prev = outp[b]
    changed = outgoing != prev
    inp[b], outp[b] = incoming, outgoing
    enq: list[str] = []
    if changed and not _hit(ctx.skip_enqueue, b):
        added, removed = sorted(outgoing - prev), sorted(prev - outgoing)
        for d in ctx.dependents(b):
            if d not in rest:
                rest.append(d)
                enq.append(d)
                waves[d] = wave + 1
                reasons[d] = f"{b}'s {'OUT' if ctx.direction == FORWARD else 'IN'} fact changed" + (f" (added {', '.join(added)})" if added else "") + (f" (removed {', '.join(removed)})" if removed else "")
    rec = StepRecord(st.count + 1, b, incoming, outgoing, prev, changed, tuple(enq), tuple(rest), reason, wave)
    keep = st.steps if len(st.steps) >= MAX_HISTORY else st.steps + (rec,)
    new = SolverState(tuple(inp.items()), tuple(outp.items()), tuple(rest), tuple(waves.items()), tuple(reasons.items()), keep, st.count + 1, st.truncated or len(st.steps) >= MAX_HISTORY, None)
    if not rest:
        new = replace(new, stopped=CONVERGED)
    elif ctx.policy.stop_after is not None and new.count >= ctx.policy.stop_after:
        new = replace(new, stopped=CONVERGED)                # the faulty analyzer CLAIMS convergence although blocks are still pending
    return new


# ---------------------------------------------------------------------------------------------------- results
def _instruction_facts(ctx: Ctx, block_in: dict[str, Facts], block_out: dict[str, Facts]) -> tuple[tuple[Facts, ...], tuple[Facts, ...]]:
    n = len(ctx.program.instructions)
    before, after = [frozenset()] * n, [frozenset()] * n
    du = ctx.du
    for b in ctx.g.blocks:
        span = ctx.g.span(b)
        if ctx.kind == RD:
            cur = block_in[b]
            for i in span:
                before[i] = cur
                d = du.def_at(i)
                if d is not None:
                    cur = (cur - frozenset(x.did for x in du.defs_of(d.var))) | {d.did}
                after[i] = cur
        else:
            cur = block_out[b]
            for i in reversed(span):
                after[i] = cur
                d = du.def_at(i)
                dvars = {d.var} if d is not None else set()
                cur = (cur - dvars) | frozenset(du.instr_use_vars[i])
                before[i] = cur
    return tuple(before), tuple(after)


def analysis_fp(program: ExecutionProgram, kind: str, vars_policy: str = VARS_SYMBOLS, boundary: str | None = None) -> str:
    return _h(ANALYSIS_VERSION, kind, vars_policy, boundary or DEFAULT_BOUNDARY[kind], DIRECTION[kind], MERGE[kind], program_fp(program), graph_of(program).fp)


def result_of(ctx: Ctx, st: SolverState, declared_boundary: str | None) -> AnalysisResult:
    fwd = ctx.direction == FORWARD
    inp, outp = dict(st.inp), dict(st.outp)
    bin_, bout = (inp, outp) if fwd else (outp, inp)
    before, after = _instruction_facts(ctx, bin_, bout)
    status = st.stopped or SAFETY_LIMIT
    return AnalysisResult(ctx.kind, ctx.direction, ctx.merge, declared_boundary or DEFAULT_BOUNDARY[ctx.kind], ctx.vars, program_fp(ctx.program), ctx.g.fp, analysis_fp(ctx.program, ctx.kind, ctx.vars, declared_boundary),
                          ANALYSIS_VERSION, tuple((b, bin_[b]) for b in ctx.g.blocks), tuple((b, bout[b]) for b in ctx.g.blocks), before, after, st.steps, st.count, st.truncated, status, ctx.policy,
                          ctx.g.unreachable, ctx.order)


def solve(program: ExecutionProgram, kind: str, vars_policy: str = VARS_SYMBOLS, boundary: str | None = None, policy: AnalysisPolicy = FAITHFUL) -> AnalysisResult:
    if len(graph_of(program).blocks) > MAX_BLOCKS:
        raise ValueError(f"the program has more than {MAX_BLOCKS} basic blocks")
    ctx = make_ctx(program, kind, vars_policy, boundary, policy)
    st = initial_state(ctx)
    while not st.done:
        st = step(ctx, st)
    return result_of(ctx, st, boundary)


@lru_cache(maxsize=512)
def solve_cached(program: ExecutionProgram, kind: str, vars_policy: str = VARS_SYMBOLS, boundary: str | None = None) -> AnalysisResult:
    """The faithful analysis, cached on its complete semantic input (the result is immutable)."""
    return solve(program, kind, vars_policy, boundary)


def facts_after(result: AnalysisResult, k: int) -> dict[tuple[str, str], Facts]:
    """The block facts (program-order IN / OUT) after the first k worklist steps (initial state when k = 0), rebuilt by replaying the recorded steps."""
    fwd = result.direction == FORWARD
    inp = {b: frozenset() for b, _ in result.block_in}
    outp = dict(inp)
    for rec in result.steps[:k]:
        inp[rec.block], outp[rec.block] = rec.incoming, rec.outgoing
    bin_, bout = (inp, outp) if fwd else (outp, inp)
    out = {(b, "IN"): bin_[b] for b in bin_}
    out.update({(b, "OUT"): bout[b] for b in bout})
    return out


# ---------------------------------------------------------------------------------------------------- freshness and validation
def record_of(result: AnalysisResult) -> dict:
    return {"program": result.program_fp, "cfg": result.cfg_fp, "analysis": result.analysis_fp, "version": result.version, "kind": result.kind, "vars": result.vars, "boundary": result.boundary,
            "digest": result.digest(), "status": result.status, "steps": result.step_count}


def freshness(record: dict | None, program: ExecutionProgram, kind: str | None = None, vars_policy: str | None = None) -> str:
    """CURRENT only for exactly this program, graph, kind, policy and version AND facts that re-derive; STALE when the program or its graph changed; REQUIRES REANALYSIS when the version or the problem
    changed; REQUIRES VERIFICATION when the inputs match but the recorded facts are not what a fresh faithful analysis produces."""
    if not record:
        return UNVERIFIED
    if record.get("program") != program_fp(program) or record.get("cfg") != graph_of(program).fp:
        return STALE
    k, vp = kind or record.get("kind"), vars_policy or record.get("vars", VARS_SYMBOLS)
    if record.get("version") != ANALYSIS_VERSION or record.get("kind") != k or record.get("vars") != vp or record.get("analysis") != analysis_fp(program, k, vp, record.get("boundary")):
        return REQUIRES_REANALYSIS
    fresh = solve_cached(program, k, vp, record.get("boundary"))
    return CURRENT if fresh.digest() == record.get("digest") and record.get("status") == CONVERGED else REQUIRES_VERIFICATION


def fixed_point_violations(program: ExecutionProgram, result: AnalysisResult) -> list[str]:
    """One more complete sweep of the FAITHFUL equations over the stored facts: every block's incoming fact must be the merge of its neighbours' outgoing facts (plus the boundary) and its outgoing fact the
    transfer of that. Returns the violations (empty = a fixed point)."""
    ctx = make_ctx(program, result.kind, result.vars, result.boundary)
    fwd = ctx.direction == FORWARD
    bin_, bout = dict(result.block_in), dict(result.block_out)
    inp, outp = (bin_, bout) if fwd else (bout, bin_)
    out = []
    for b in ctx.order:
        want_in = _merge(ctx, b, outp)
        want_out = ctx.apply(b, want_in)
        if inp[b] != want_in:
            out.append(f"{b}: its {'IN' if fwd else 'OUT'} fact is not the merge of its {'predecessors' if fwd else 'successors'}")
        elif outp[b] != want_out:
            out.append(f"{b}: its {'OUT' if fwd else 'IN'} fact is not the transfer of its {'IN' if fwd else 'OUT'} fact")
    return out


def validate(program: ExecutionProgram, result: AnalysisResult, kind: str | None = None) -> Validation:
    issues: list[tuple[str, str]] = []
    if result.program_fp != program_fp(program):
        issues.append(("PROGRAM_FINGERPRINT", "the result was computed for different instructions"))
    if result.cfg_fp != graph_of(program).fp:
        issues.append(("CFG_FINGERPRINT", "the result was computed for a different control-flow graph"))
    if result.version != ANALYSIS_VERSION:
        issues.append(("VERSION", "the result was computed by a different analysis version"))
    if kind is not None and result.kind != kind:
        issues.append(("WRONG_PROBLEM", f"the result is a {result.kind} result, not {kind}"))
    if result.status != CONVERGED:
        issues.append(("NOT_CONVERGED", "the analysis hit its safety limit: that is a guard, not convergence"))
    if not issues:
        dom = domain_of(program, result.kind, result.vars)
        blocks = graph_of(program).blocks
        if tuple(b for b, _ in result.block_in) != blocks or tuple(b for b, _ in result.block_out) != blocks:
            issues.append(("STRUCTURE", "the result does not have one IN and one OUT fact for every block"))
        elif any(not f <= dom for _, f in result.block_in + result.block_out):
            issues.append(("STRUCTURE", "a fact names something outside the analysis domain"))
        else:
            for v in fixed_point_violations(program, result):
                issues.append(("FIXED_POINT", v))
                break
    return Validation(not issues, tuple(issues))


# ---------------------------------------------------------------------------------------------------- comparison
def diff_results(a: AnalysisResult, b: AnalysisResult) -> tuple[Divergence, ...]:
    """Every (block, side) at which two results differ, in traversal order of the analysis (a forward analysis compares IN then OUT block by block from the entry; a backward one OUT then IN from the exit)."""
    fa, fb = a.facts(), b.facts()
    fwd = a.direction == FORWARD
    out = []
    for n, blk in enumerate(a.order):
        for side in (("IN", "OUT") if fwd else ("OUT", "IN")):
            x, y = fa.get((blk, side), frozenset()), fb.get((blk, side), frozenset())
            if x != y:
                out.append(Divergence(blk, side, x - y, y - x, n))
    return tuple(out)


def first_divergence(truth: AnalysisResult, submitted: AnalysisResult) -> Divergence | None:
    d = diff_results(truth, submitted)
    return d[0] if d else None


# ---------------------------------------------------------------------------------------------------- provenance (generated from the result, never canned)
def _labels(du: DefUse, kind: str, f: str) -> str:
    return du.def_label(f) if kind == RD else du.label(f)


def introduced_at(result: AnalysisResult, block: str, side: str, fact: str) -> int | None:
    """The worklist step at which `fact` first appeared at (block, side), or None (not recorded / never)."""
    fwd = result.direction == FORWARD
    inc_side = "IN" if fwd else "OUT"
    for rec in result.steps:
        if rec.block != block:
            continue
        if (side == inc_side and fact in rec.incoming) or (side != inc_side and fact in rec.outgoing):
            return rec.n
    return None


def explain(program: ExecutionProgram, result: AnalysisResult, block: str, side: str, fact: str, _seen: frozenset = frozenset()) -> Explanation:
    """WHY is `fact` at (block, side)? A chain of evidence read from the result and the effect tables: at an OUT point of reaching definitions, the block generated it or it survives the block; at an IN point,
    a predecessor's OUT fact carries it. Liveness mirrors this backward. The chain ends at the origin (a generating definition / a use) or at the boundary."""
    du = extract(program, result.vars)
    g = graph_of(program)
    fx = effects_of(program, result.vars)
    kind = result.kind
    loc = f"{block} {side}"
    present = fact in result.facts().get((block, side), frozenset())
    if not present:
        return why_not(program, result, block, side, fact)
    chain: list[tuple[str, str]] = []
    lines: list[str] = []
    cur_b, cur_s = block, side
    seen = set(_seen)
    guard = 0
    while guard < 4 * (len(g.blocks) + 2):
        guard += 1
        key = (cur_b, cur_s)
        if key in seen:
            chain.append((f"{cur_b} {cur_s}", "the chain returns to a point already visited: the fact is carried around a cycle, and it was introduced where the cycle was entered"))
            break
        seen.add(key)
        if kind == RD:
            if cur_s == "OUT":
                if fact in fx.GEN(cur_b):
                    d = du.definition(fact)
                    chain.append((f"{cur_b} OUT", f"{cur_b} GENERATES it: instruction {d.instr} defines {du.label(d.var)} and no later instruction of {cur_b} redefines it"))
                    break
                chain.append((f"{cur_b} OUT", f"it is in IN[{cur_b}] and {cur_b} does not KILL it (no instruction of {cur_b} redefines its variable)"))
                cur_s = "IN"
            else:
                srcs = [p for p in g.pred(cur_b) if fact in result.OUT(p)]
                if not srcs:
                    chain.append((f"{cur_b} IN", "no predecessor carries it (this should not happen for a present fact)"))
                    break
                chain.append((f"{cur_b} IN", f"predecessor {srcs[0]} has it in OUT" + (f" (also {', '.join(srcs[1:])})" if len(srcs) > 1 else "") + f": IN[{cur_b}] is the union of its predecessors' OUT facts"))
                cur_b, cur_s = srcs[0], "OUT"
        else:
            if cur_s == "IN":
                if fact in fx.USE(cur_b):
                    i = next(i for i in g.span(cur_b) if fact in du.instr_use_vars[i])
                    chain.append((f"{cur_b} IN", f"{cur_b} USES it: instruction {i} reads {du.label(fact)} before any instruction of {cur_b} redefines it"))
                    break
                chain.append((f"{cur_b} IN", f"it is in OUT[{cur_b}] and {cur_b} does not DEFINE it"))
                cur_s = "OUT"
            else:
                srcs = [s for s in g.succ(cur_b) if fact in result.IN(s)]
                if not srcs:
                    if cur_b in g.exits and fact in boundary_fact(program, kind, result.boundary, result.vars):
                        chain.append((f"{cur_b} OUT", f"{cur_b} is an exit block and the BOUNDARY fact ({result.boundary.lower()}) makes {du.label(fact)} live at the exit"))
                    else:
                        chain.append((f"{cur_b} OUT", "no successor needs it"))
                    break
                chain.append((f"{cur_b} OUT", f"successor {srcs[0]} has it in IN" + (f" (also {', '.join(srcs[1:])})" if len(srcs) > 1 else "") + f": OUT[{cur_b}] is the union of its successors' IN facts"))
                cur_b, cur_s = srcs[0], "IN"
    at = introduced_at(result, block, side, fact)
    lines = [f"{_labels(du, kind, fact)} is in {loc}:"] + [f"  • {w}: {how}" for w, how in chain] + ([f"It first appeared there at worklist step {at}."] if at else [])
    return Explanation(fact, loc, True, tuple(lines), tuple(chain), at)


def why_not(program: ExecutionProgram, result: AnalysisResult, block: str, side: str, fact: str) -> Explanation:
    """WHY is `fact` NOT at (block, side)? (Equally generated from the result and the effect tables.)"""
    du = extract(program, result.vars)
    g = graph_of(program)
    fx = effects_of(program, result.vars)
    kind = result.kind
    loc = f"{block} {side}"
    chain: list[tuple[str, str]] = []
    if kind == RD:
        var = du.definition(fact).var
        if side == "IN":
            ps = g.pred(block)
            chain.append((loc, "the entry block has no predecessor and the boundary fact is empty" if not ps and block == g.blocks[0] else (f"none of its predecessors ({', '.join(ps)}) has it in OUT" if ps else "it has no predecessors")))
        else:
            if fact in result.IN(block) and fact in fx.KILL(block):
                j = next(i for i in g.span(block) if (du.def_at(i) is not None and du.def_at(i).var == var))
                chain.append((loc, f"it is in IN[{block}] but {block} KILLS it: instruction {j} redefines {du.label(var)}"))
            elif fact not in result.IN(block) and fact not in fx.GEN(block):
                chain.append((loc, f"it is not in IN[{block}] and {block} does not generate it"))
            else:
                chain.append((loc, "no rule produces it here"))
    else:
        if side == "OUT":
            ss = g.succ(block)
            chain.append((loc, f"none of its successors ({', '.join(ss)}) has it in IN" if ss else "an exit block: it is not part of the boundary fact"))
        else:
            if fact in result.OUT(block) and fact in fx.DEF(block) and fact not in fx.USE(block):
                j = next(i for i in g.span(block) if du.def_at(i) is not None and du.def_at(i).var == fact)
                chain.append((loc, f"it is in OUT[{block}] but {block} DEFINES it (instruction {j}) before any use, so the old value is not needed"))
            else:
                chain.append((loc, f"{block} does not use it before defining it, and it is not in OUT[{block}]"))
    lines = [f"{_labels(du, kind, fact)} is NOT in {loc}:"] + [f"  • {how}" for _, how in chain]
    return Explanation(fact, loc, False, tuple(lines), tuple(chain), None)


# ---------------------------------------------------------------------------------------------------- def-use relations, and the concrete (Arc 11) cross-check
def use_def_chains(program: ExecutionProgram, rd: AnalysisResult) -> dict[str, tuple[str, ...]]:
    """use id -> the definitions that MAY reach it (from the reaching-definitions facts at the use's instruction)."""
    du = extract(program, rd.vars)
    out = {}
    for u in du.uses:
        out[u.uid] = tuple(sorted((d.did for d in du.defs_of(u.var) if d.did in rd.before[u.instr]), key=lambda x: int(x[1:])))
    return out


def def_use_chains(program: ExecutionProgram, rd: AnalysisResult) -> dict[str, tuple[str, ...]]:
    ud = use_def_chains(program, rd)
    du = extract(program, rd.vars)
    out = {d.did: [] for d in du.defs}
    for uid, ds in ud.items():
        for d in ds:
            out[d].append(uid)
    return {d: tuple(sorted(us, key=lambda x: int(x[1:]))) for d, us in out.items()}


def dynamic_reaching(program: ExecutionProgram, vars_policy: str = VARS_SYMBOLS) -> dict[int, frozenset[str]]:
    """For every READ instruction that EXECUTED in the machine's run: the definitions that actually reached it on THAT run (the last WRITE of the location), from the Arc 11 trace."""
    du = extract(program, vars_policy)
    run = M.execute(program)
    last: dict[str, str] = {}
    seen: dict[int, set[str]] = {}
    for e in run.events:
        if e.fault is not None or e.instruction is None:
            continue
        if e.kind == "READ":
            cell = e.reads[-1][0].split("@")[1] if e.reads else None
            d = last.get(cell)
            if d is not None:
                seen.setdefault(e.pc_before, set()).add(d)
        for w in e.writes:
            if w.space == "storage":
                dd = du.def_at(e.pc_before)
                if dd is not None:
                    last[w.target] = dd.did
    return {i: frozenset(s) for i, s in seen.items()}


def dynamic_live_after(program: ExecutionProgram) -> tuple[tuple[int, frozenset[str]], ...]:
    """For every executed step: (instruction index, the symbols whose current value is read LATER on that run, or observable at the end). A sound static liveness fact must contain these."""
    du = extract(program, VARS_SYMBOLS)
    run = M.execute(program)
    cells = dict(program.symbol_cells)
    cell_to_sid = {c: s for s, c in cells.items()}
    live = set(cells)
    out = []
    for e in reversed([e for e in run.events if e.fault is None and e.instruction is not None]):
        out.append((e.pc_before, frozenset(live)))
        for w in e.writes:
            if w.space == "storage":
                live.discard(cell_to_sid.get(w.target))
        if e.kind == "READ" and e.reads:
            live.add(cell_to_sid.get(e.reads[-1][0].split("@")[1]))
    return tuple(reversed(out))
