"""ForgeOptimizer V1: the ONE authoritative optimizer entry point (Arc 12).

    ForgeIR (+ the Arc 10 storage binding)  --find / check-->  candidate  --apply-->  candidate ForgeIR  --Arc 9 validator-->  --Arc 11 machine-->  behavior + cost  --> accept / reject

Missions, visuals, the Sandbox tools and the capstone all call these functions; nothing else decides what an optimization is, what it costs or whether it preserved behavior.

    opportunities(program)                      the SAFE matches (what a pipeline may apply)
    find(program)                               every match, SAFE or UNSAFE, with its preconditions
    candidate(program, rule, index, aux)        the rewrite a rule WOULD make at one location (None when the pattern is absent); `forced` when it is not SAFE
    evaluate(baseline, candidate_program, ...)  validate, run both on the real machine, compare observable behavior, measure the cost -> an OptimizationResult
    optimize(program, ...)                      a bounded, deterministic multi-pass pipeline; every accepted step is verified against the ORIGINAL baseline's behavior

The baseline is never overwritten: every record carries both fingerprints, and a result is CURRENT only for exactly the baseline and candidate IR it verified.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from functools import lru_cache

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_validator as V9
from components.compiler_construction import cc_arc11_compare as C
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc12_cost as K
from components.compiler_construction import cc_arc12_equivalence as EQ
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction.cc_arc11_model import ExecutionPolicy, ExecutionProgram
from components.compiler_construction.cc_arc12_model import (ACCEPTED, BEHAVIOR_MISMATCH, CURRENT, DIFFERENT, EQUIVALENT, IMPROVED, INVALID, INVALID_CANDIDATE, MAX_PROGRAM_SIZE, MAX_ROUNDS, MAX_TRANSFORMS,
                                                             NOT_APPLICABLE, NOT_READY, OBJECTIVES, WRONG_REWRITE, PASS_ORDER, REJECTED_NOT_APPLICABLE, REJECTED_UNSAFE, REQUIRES_REEXECUTION, REQUIRES_REVERIFICATION,
                                                             SAFE, SAFE_NOT_BENEFICIAL, STALE, UNSAFE, UNVERIFIED, VALID, Check, Cost, Equivalence, Match, ProvStep, Transform)

DEFAULT_POLICY = M.DEFAULT_POLICY
MANUAL = "MANUAL EDIT"


# ------------------------------------------------------------------------------------------------ execution and validation (cached; programs are immutable)
@lru_cache(maxsize=1024)
def run_of(program: ExecutionProgram, policy: ExecutionPolicy = DEFAULT_POLICY) -> M.RunResult:
    return M.execute(program, policy)


@lru_cache(maxsize=1024)
def validate(program: ExecutionProgram) -> V9.Report:
    """The frozen Arc 9 validator over the program's instructions (and their control-flow graph), with the symbols the storage binding / source declare."""
    from components.compiler_construction import cc_arc9_cfg_model as cfgm
    syms = ()
    if program.source:
        p = PR.prepare(program.source)
        if p.ready and p.runtime is not None:
            syms = tuple(p.runtime.input.unit.symbols)
    if not syms:
        syms = tuple(ir.SymbolInfo(sid, sid, "int", "") for sid, _ in program.symbol_cells)
    unit = ir.IRUnit(tuple(program.instructions), syms)
    return V9.validate(unit, cfgm.build_cfg(unit) if unit.instructions else None)


def ir_fp(program: ExecutionProgram) -> str:
    return PR.ir_fingerprint(program.instructions)


def trace_fp(run: M.RunResult) -> str:
    return hashlib.sha1(repr((C.trace_signature(run), run.final.status)).encode("utf-8")).hexdigest()[:12]


def baseline_ready(program: ExecutionProgram) -> tuple[bool, tuple[str, ...]]:
    """A baseline is ready when it is valid ForgeIR, small enough and every symbol it touches is bound."""
    rep = validate(program)
    reasons = list(rep.codes())
    if len(program) > MAX_PROGRAM_SIZE:
        reasons.append("TOO_LARGE")
    touched = {o.sid for i in program.instructions for o in i.symbols_touched() if isinstance(o, ir.Sym)}
    if not touched <= {s for s, _ in program.symbol_cells}:
        reasons.append("UNBOUND_SYMBOL")
    return not reasons, tuple(reasons)


# ------------------------------------------------------------------------------------------------ candidates
@dataclass(frozen=True)
class Candidate:
    baseline: ExecutionProgram
    program: ExecutionProgram                 # the candidate program (the baseline is never modified)
    check: Check | None                       # None for a hand-written candidate
    transform: Transform | None
    forced: bool = False                      # True when the rewrite was built although the rule's preconditions do not all hold

    @property
    def rule_id(self) -> str | None:
        return self.check.match.rule_id if self.check else None


def find(program: ExecutionProgram, rules=PASS_ORDER) -> tuple[Check, ...]:
    return R.find(program, rules)


def opportunities(program: ExecutionProgram, rules=PASS_ORDER) -> tuple[Check, ...]:
    return tuple(c for c in R.find(program, rules) if c.classification == SAFE)


def check(program: ExecutionProgram, rule: str, index: int, aux: int = -1) -> Check:
    return R.check_at(program, rule, index, aux)


def candidate(program: ExecutionProgram, rule: str, index: int, aux: int = -1) -> Candidate | None:
    c = R.check_at(program, rule, index, aux)
    if c.classification == NOT_APPLICABLE:
        return None
    t = R.apply(program, c.match)
    if t is None:
        return None
    return Candidate(program, R.rewritten_program(program, t), c, t, forced=c.classification != SAFE)


# ------------------------------------------------------------------------------------------------ evaluation
@dataclass(frozen=True)
class OptimizationResult:
    candidate_status: str                     # SAFE | UNSAFE | NOT APPLICABLE | MANUAL EDIT
    validation_status: str                    # VALID | INVALID
    validation_codes: tuple[str, ...]
    behavior_status: str                      # EQUIVALENT | DIFFERENT
    cost_status: str                          # IMPROVED | UNCHANGED | WORSE on the objective
    objective: str
    verdict: str
    accepted: bool
    baseline_cost: Cost
    candidate_cost: Cost
    equivalence: Equivalence
    baseline_ir: str
    candidate_ir: str
    source_fp: str
    storage_fp: str
    baseline_trace: str
    candidate_trace: str
    policy: int
    rule_id: str | None
    evidence: tuple[str, ...]
    rewrite_matches: bool | None = None       # the candidate's instructions equal what the claimed rule really produces (None: no rule was claimed)

    @property
    def safe_but_not_beneficial(self) -> bool:
        return self.verdict == SAFE_NOT_BENEFICIAL


def evaluate(baseline: ExecutionProgram, candidate_program: ExecutionProgram, check_: Check | None = None, policy: ExecutionPolicy = DEFAULT_POLICY, objective: str = "static") -> OptimizationResult:
    """Validate the candidate, run BOTH programs on the real machine, compare observable behavior, measure cost and decide. The decision order is explicit:

    baseline not ready  >  invalid candidate IR  >  observable behavior differs  >  the claimed rule: not applicable / the rewrite is not what the rule produces / preconditions
    do not hold  >  no improvement on the objective  >  ACCEPTED.

    A candidate that CLAIMS a rule (`check_`) is also compared with what that rule really produces at the claimed location: matching behavior on this run does not make a wrong
    rewrite acceptable."""
    assert objective in OBJECTIVES, objective
    ok, reasons = baseline_ready(baseline)
    rb, rc = run_of(baseline, policy), run_of(candidate_program, policy)
    eq = EQ.compare(baseline, rb, candidate_program, rc)
    cb, cc = K.cost_of(baseline, rb), K.cost_of(candidate_program, rc)
    rep = validate(candidate_program)
    cs = check_.classification if check_ else MANUAL
    delta = K.delta(cb, cc, objective)
    ev: list[str] = []
    produced = None
    if check_ is not None and cs != NOT_APPLICABLE:
        tr = R.apply(baseline, check_.match)
        produced = tr is not None and tuple(x.text() for x in tr.instructions) == candidate_program.texts()
    if not ok:
        verdict = NOT_READY
        ev.append("the baseline is not valid ForgeIR: " + ", ".join(reasons))
    elif rep.status == INVALID:
        verdict = INVALID_CANDIDATE
        ev += [f"{i.code}: {i.message}" for i in rep.issues[:4]]
    elif eq.status == DIFFERENT:
        verdict = BEHAVIOR_MISMATCH
        ev.append(eq.difference)
    elif check_ is not None and cs == NOT_APPLICABLE:
        verdict = REJECTED_NOT_APPLICABLE
        ev.append(check_.reason)
    elif produced is False:
        verdict = WRONG_REWRITE
        ev.append(f"{check_.match.rule_id} at instruction {check_.match.index} does not produce these instructions; the behavior of this run happens to match, but the rewrite is wrong")
    elif cs == UNSAFE:
        verdict = REJECTED_UNSAFE
        ev.append(check_.reason)
        ev.append("this run's behavior happened to match, but a rule whose preconditions do not hold is not a safe optimization")
    elif delta.status == IMPROVED:
        verdict = ACCEPTED
        ev.append(delta.sentence)
    else:
        verdict = SAFE_NOT_BENEFICIAL
        ev.append(f"behavior is preserved, but the {delta.metric} does not decrease ({delta.before} -> {delta.after})")
    fp = PR.fingerprints(baseline)
    return OptimizationResult(cs, rep.status, rep.codes(), eq.status, delta.status, objective, verdict, verdict == ACCEPTED, cb, cc, eq, ir_fp(baseline), ir_fp(candidate_program), fp["source"], fp["storage"],
                              trace_fp(rb), trace_fp(rc), policy.max_steps, check_.match.rule_id if check_ else None, tuple(ev), produced)


def evaluate_candidate(c: Candidate, policy: ExecutionPolicy = DEFAULT_POLICY, objective: str = "static") -> OptimizationResult:
    return evaluate(c.baseline, c.program, c.check, policy, objective)


# ------------------------------------------------------------------------------------------------ the pipeline
@dataclass(frozen=True)
class PipelineResult:
    baseline: ExecutionProgram
    final: ExecutionProgram
    steps: tuple[ProvStep, ...]
    rejected: tuple[tuple[str, int, str], ...]       # (rule, index, why) - candidates that failed validation or behavior verification (empty for sound rules)
    rounds: int
    stable: bool                                     # one more round would change nothing
    truncated: bool                                  # a bound (rounds or transformations) stopped the pipeline
    order: tuple[str, ...]
    result: OptimizationResult | None                # the final program judged against the baseline
    not_ready: tuple[str, ...] = ()

    @property
    def counts(self) -> tuple[tuple[str, int], ...]:
        return tuple((r, sum(1 for s in self.steps if s.rule_id == r)) for r in dict.fromkeys(s.rule_id for s in self.steps))


def _anchor_text(program: ExecutionProgram, c: Check) -> str:
    return program.instructions[c.match.index].text()


def _keys(program: ExecutionProgram, order) -> frozenset:
    return frozenset((c.match.rule_id, _anchor_text(program, c)) for c in R.find(program, order) if c.classification == SAFE)


def optimize(program: ExecutionProgram, order=PASS_ORDER, policy: ExecutionPolicy = DEFAULT_POLICY, objective: str = "static", max_rounds: int = MAX_ROUNDS, max_transforms: int = MAX_TRANSFORMS) -> PipelineResult:
    """Run the passes in `order`, each to exhaustion, round after round until a round changes nothing (or a bound is hit). Deterministic: within a pass the first SAFE match
    (lowest anchor, then lowest supporting write) is applied and the program is re-analysed. Every step is validated and checked against the original baseline's behavior."""
    order = tuple(order)
    ok, reasons = baseline_ready(program)
    if not ok:
        return PipelineResult(program, program, (), (), 0, False, False, order, evaluate(program, program, None, policy, objective), reasons)
    base_obs = EQ.observable(run_of(program, policy))
    cur, steps, rejected, skip = program, [], [], set()
    keys_after = [_keys(program, order)]
    rounds, stable, truncated = 0, False, False
    for rounds in range(1, max_rounds + 1):
        changed = False
        for rule in order:
            while True:
                if len(steps) >= max_transforms:
                    truncated = True
                    break
                pick = next((c for c in R.find(cur, (rule,)) if c.classification == SAFE and (rule, _anchor_text(cur, c), c.match.aux) not in skip), None)
                if pick is None:
                    break
                t = R.apply(cur, pick.match)
                nxt = R.rewritten_program(cur, t)
                bad = None
                if validate(nxt).status == INVALID:
                    bad = "the rewritten IR is not valid"
                elif not EQ.same_behavior(base_obs, EQ.observable(run_of(nxt, policy))):
                    bad = "the rewritten program's observable behavior differs from the baseline's"
                if bad:
                    rejected.append((rule, pick.match.index, bad))
                    skip.add((rule, _anchor_text(cur, pick), pick.match.aux))
                    continue
                n = len(steps) + 1
                key = (rule, _anchor_text(cur, pick))
                m = n - 1
                while m >= 0 and key in keys_after[m]:
                    m -= 1
                exposed = None if m < 0 else m + 1       # keys_after[k] is the state after step k; the key first appeared after step (m + 1)
                steps.append(ProvStep(n, rule, pick.match.index, pick.match.aux, t.before, t.after, tuple((p.pid, p.holds) for p in pick.preconditions), len(cur), len(nxt), ir_fp(cur), ir_fp(nxt), True,
                                      SAFE, exposed if exposed else None))
                cur = nxt
                keys_after.append(_keys(cur, order))
                changed = True
            if truncated:
                break
        if truncated:
            break
        if not changed:
            stable = True
            break
    if not truncated and not stable:
        stable = not any(c.classification == SAFE for c in R.find(cur, order))
    return PipelineResult(program, cur, tuple(steps), tuple(rejected), rounds, stable, truncated, order, evaluate(program, cur, None, policy, objective))


def optimize_once(program: ExecutionProgram, order=PASS_ORDER, policy: ExecutionPolicy = DEFAULT_POLICY) -> PipelineResult:
    """One round only (for the idempotence experience: apply the passes once, then again, and see whether anything is left)."""
    return optimize(program, order, policy, max_rounds=1)


# ------------------------------------------------------------------------------------------------ fingerprints, freshness, persistence summaries
def record_of(result: OptimizationResult) -> dict:
    """What a verification records: both IR fingerprints, source / storage fingerprints, the policy, both trace fingerprints, the equivalence and the costs. Never a trace."""
    return {"baseline_ir": result.baseline_ir, "candidate_ir": result.candidate_ir, "source": result.source_fp, "storage": result.storage_fp, "policy": result.policy,
            "baseline_trace": result.baseline_trace, "candidate_trace": result.candidate_trace, "equivalence": result.behavior_status,
            "static": [result.baseline_cost.static, result.candidate_cost.static], "dynamic": [result.baseline_cost.dynamic, result.candidate_cost.dynamic], "rule": result.rule_id}


def freshness(record: dict | None, baseline: ExecutionProgram, candidate_program: ExecutionProgram, policy: ExecutionPolicy = DEFAULT_POLICY) -> str:
    """Is a recorded verification still the verification of THESE programs?  STALE: the baseline or candidate IR (or the source) changed. REQUIRES REEXECUTION: same IR but the
    policy or either execution no longer reproduces. REQUIRES REVERIFICATION: same IR and executions but the recorded equivalence or cost no longer matches."""
    if not record:
        return UNVERIFIED
    fp = PR.fingerprints(baseline)
    if record.get("baseline_ir") != ir_fp(baseline) or record.get("candidate_ir") != ir_fp(candidate_program) or record.get("source") != fp["source"]:
        return STALE
    rb, rc = run_of(baseline, policy), run_of(candidate_program, policy)
    if record.get("policy") != policy.max_steps or record.get("storage") != fp["storage"] or record.get("baseline_trace") != trace_fp(rb) or record.get("candidate_trace") != trace_fp(rc):
        return REQUIRES_REEXECUTION
    eq = EQ.compare(baseline, rb, candidate_program, rc)
    cb, cc = K.cost_of(baseline, rb), K.cost_of(candidate_program, rc)
    if record.get("equivalence") != eq.status or record.get("static") != [cb.static, cc.static] or record.get("dynamic") != [cb.dynamic, cc.dynamic]:
        return REQUIRES_REVERIFICATION
    return CURRENT


def compact_summary(result: OptimizationResult) -> dict:
    """What persistence may store (statuses, counts, fingerprints) - never programs' traces or states."""
    return {"verdict": result.verdict, "accepted": result.accepted, "rule": result.rule_id, "behavior": result.behavior_status, "validation": result.validation_status,
            "static": [result.baseline_cost.static, result.candidate_cost.static], "dynamic": [result.baseline_cost.dynamic, result.candidate_cost.dynamic],
            "baseline_ir": result.baseline_ir, "candidate_ir": result.candidate_ir}


def pipeline_summary(p: PipelineResult) -> dict:
    return {"rules": [list(x) for x in p.counts], "steps": len(p.steps), "rounds": p.rounds, "stable": p.stable, "static": [len(p.baseline), len(p.final)],
            "accepted": bool(p.result and p.result.accepted), "baseline_ir": ir_fp(p.baseline), "candidate_ir": ir_fp(p.final)}


def with_instructions(program: ExecutionProgram, instructions, scopes=None) -> ExecutionProgram:
    """A hand-written candidate: new instructions over the SAME storage binding (scopes follow only when the length is unchanged, as for an Arc 11 edit)."""
    xs = tuple(instructions)
    sc = tuple(scopes) if scopes is not None else (program.scope_of_instr if len(xs) == len(program.instructions) else ())
    return replace(program, instructions=xs, scope_of_instr=sc)
