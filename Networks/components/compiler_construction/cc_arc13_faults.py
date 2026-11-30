"""Broken analyses, on purpose (Arc 13): the injectors behind the Worklist & Fixed-Point Lab, Mission 13.5 / 13.6 repairs and the capstone.

A FAULT is a deliberate bug in the real solver: a policy (`AnalysisPolicy`) the one authoritative worklist solver follows - a block's KILL ignored, the wrong merge operator, the wrong direction, a changed
block never re-enqueuing its dependents, the wrong boundary, an edge the merge overlooks, an early stop that CLAIMS convergence, a missing USE or DEF. The analyzer is run for real with that policy, so the wrong
facts are the solver's genuine output, and a REPAIR clears the policy field and re-runs the real solver: the learner's repair acts on the actual model computation (nothing stores "repaired = true").

    effective(program, kind, fault, ...)   the first policy of that fault that really changes the result (a fault that changes nothing is not offered)
    build(...)                              the faulty result, the truth, and the first divergence between them
    repair(policy, fix)                     the policy after applying a fix (a fix for a different fault leaves the bug in place)

Also here: the six deterministic capstone CASES. Nothing in a case is typed in: the submitted analysis is the solver's output under a policy; the optimization decision is Arc 12-judged (`cc_arc13_decisions`); the
verdicts of the analysis and of the decision are derived by comparison with the faithful solver, never stored.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc12_model as MD12
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_decisions as D
from components.compiler_construction import cc_arc13_defuse as DU
from components.compiler_construction import cc_arc13_fixtures as F
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction.cc_arc11_model import ExecutionProgram

MISSING_KILL, EXTRA_KILL, MISSING_GEN, WRONG_MERGE, WRONG_DIRECTION, WRONG_BOUNDARY = "MISSING_KILL", "EXTRA_KILL", "MISSING_GEN", "WRONG_MERGE", "WRONG_DIRECTION", "WRONG_BOUNDARY"
SKIP_ENQUEUE, MISSED_EDGE, EARLY_STOP, MISSING_USE, MISSING_DEF = "SKIP_ENQUEUE", "MISSED_EDGE", "EARLY_STOP", "MISSING_USE", "MISSING_DEF"
FAULTS = (MISSING_KILL, EXTRA_KILL, MISSING_GEN, WRONG_MERGE, WRONG_DIRECTION, WRONG_BOUNDARY, SKIP_ENQUEUE, MISSED_EDGE, EARLY_STOP, MISSING_USE, MISSING_DEF)

# fault -> (menu title, analyses it applies to, incident category, what is wrong - shown only AFTER the learner has diagnosed it, the fix id that repairs it)
FAULT_META: dict[str, tuple[str, tuple[str, ...], str, str, str]] = {
    MISSING_KILL: ("A block forgets what it kills", (MD.RD,), MD.GEN_KILL_ERROR, "a block's KILL set was ignored, so definitions it overwrites keep flowing past it", "restore_kill"),
    EXTRA_KILL: ("A block kills too much", (MD.RD,), MD.GEN_KILL_ERROR, "a block killed definitions of variables it does not define, so they stop flowing", "restore_kill"),
    MISSING_GEN: ("A block forgets what it generates", (MD.RD,), MD.GEN_KILL_ERROR, "a block's GEN set was ignored, so its own definitions never leave it", "restore_gen"),
    WRONG_MERGE: ("Paths are merged by intersection", (MD.RD, MD.LV), MD.MERGE_OPERATOR_ERROR, "an intersection was used where a may-analysis needs a union, so a fact needed on only one path was lost", "use_union"),
    WRONG_DIRECTION: ("Facts travel the wrong way", (MD.RD, MD.LV), MD.ANALYSIS_DIRECTION_ERROR, "the facts were propagated in the opposite direction from the one the analysis needs", "restore_direction"),
    WRONG_BOUNDARY: ("The analysis starts from the wrong assumption", (MD.RD, MD.LV), MD.BOUNDARY_INITIALIZATION_ERROR, "the starting boundary fact was wrong, and everything downstream inherited it", "restore_boundary"),
    SKIP_ENQUEUE: ("A changed block does not wake its dependents", (MD.RD, MD.LV), MD.WORKLIST_ERROR, "when this block's fact changed, the blocks that depend on it were never put back on the worklist", "reenqueue"),
    MISSED_EDGE: ("The merge overlooks one edge", (MD.RD, MD.LV), MD.WORKLIST_ERROR, "one control-flow edge was left out when the neighbours' facts were merged", "restore_edge"),
    EARLY_STOP: ("The analysis stops early and claims it converged", (MD.RD, MD.LV), MD.FIXED_POINT_ERROR, "the loop stopped while blocks were still pending and reported convergence anyway", "run_to_empty"),
    MISSING_USE: ("A block forgets what it reads", (MD.LV,), MD.TRANSFER_FUNCTION_ERROR, "a block's USE set was ignored, so a value it needs is not live before it", "restore_use"),
    MISSING_DEF: ("A block forgets what it defines", (MD.LV,), MD.TRANSFER_FUNCTION_ERROR, "a block's DEF set was ignored, so a value it overwrites stays live through it", "restore_def"),
}
# fix id -> (learner-facing label, the policy fields it clears)
FIXES: dict[str, tuple[str, tuple[str, ...]]] = {
    "restore_kill": ("Restore the KILL sets of the blocks that lost (or gained) some", ("drop_kill", "extra_kill")),
    "restore_gen": ("Restore the GEN sets of the blocks that lost some", ("drop_gen",)),
    "use_union": ("Merge the paths with a union", ("merge",)),
    "restore_direction": ("Run the analysis in its proper direction", ("direction",)),
    "restore_boundary": ("Start from the analysis's proper boundary fact", ("boundary",)),
    "reenqueue": ("Put a block's dependents back on the worklist whenever its fact changes", ("skip_enqueue",)),
    "restore_edge": ("Merge over every edge of the graph", ("missed_edges",)),
    "run_to_empty": ("Keep going until the worklist is empty before reporting convergence", ("stop_after",)),
    "restore_use": ("Restore the USE sets of the blocks that lost some", ("drop_use",)),
    "restore_def": ("Restore the DEF sets of the blocks that lost some", ("drop_def",)),
}
FIX_OF = {f: meta[4] for f, meta in FAULT_META.items()}


def faults_for(kind: str) -> tuple[str, ...]:
    return tuple(f for f in FAULTS if kind in FAULT_META[f][1])


def _candidates(program: ExecutionProgram, kind: str, fault: str, boundary: str | None, vars_policy: str):
    g = DU.graph_of(program)
    bs = list(g.blocks)
    other = MD.BOUNDARY_EMPTY if (boundary or MD.DEFAULT_BOUNDARY[kind]) != MD.BOUNDARY_EMPTY else MD.BOUNDARY_OBSERVABLE
    if fault == MISSING_KILL:
        return [MD.AnalysisPolicy(drop_kill=(b,)) for b in bs] + [MD.AnalysisPolicy(drop_kill=tuple(bs))]
    if fault == EXTRA_KILL:
        return [MD.AnalysisPolicy(extra_kill=(b,)) for b in bs]
    if fault == MISSING_GEN:
        return [MD.AnalysisPolicy(drop_gen=(b,)) for b in bs]
    if fault == WRONG_MERGE:
        return [MD.AnalysisPolicy(merge=MD.INTERSECTION)]
    if fault == WRONG_DIRECTION:
        return [MD.AnalysisPolicy(direction=MD.BACKWARD if kind == MD.RD else MD.FORWARD)]
    if fault == WRONG_BOUNDARY:
        return [MD.AnalysisPolicy(boundary=(MD.BOUNDARY_ALL if kind == MD.RD else other))]
    if fault == SKIP_ENQUEUE:
        return [MD.AnalysisPolicy(skip_enqueue=(b,)) for b in bs] + [MD.AnalysisPolicy(skip_enqueue=("*",))]
    if fault == MISSED_EDGE:
        return [MD.AnalysisPolicy(missed_edges=((a, b),)) for a in bs for b in g.succ(a)]
    if fault == EARLY_STOP:
        full = A.solve(program, kind, vars_policy, boundary).step_count
        return [MD.AnalysisPolicy(stop_after=n) for n in range(1, max(1, full))]
    if fault == MISSING_USE:
        return [MD.AnalysisPolicy(drop_use=(b,)) for b in bs]
    if fault == MISSING_DEF:
        return [MD.AnalysisPolicy(drop_def=(b,)) for b in bs]
    return []


def effective(program: ExecutionProgram, kind: str, fault: str, boundary: str | None = None, vars_policy: str = MD.VARS_SYMBOLS, *, nth: int = 0) -> MD.AnalysisPolicy | None:
    """The `nth` policy of this fault whose result genuinely DIFFERS from the faithful analysis (a fault that changes nothing here is never offered)."""
    if kind not in FAULT_META[fault][1]:
        return None
    truth = A.solve(program, kind, vars_policy, boundary)
    found = 0
    for pol in _candidates(program, kind, fault, boundary, vars_policy):
        res = A.solve(program, kind, vars_policy, boundary, pol)
        if res.digest() != truth.digest():
            if found == nth:
                return pol
            found += 1
    return None


@dataclass(frozen=True)
class FaultBuild:
    program: ExecutionProgram
    kind: str
    fault: str
    boundary: str | None
    vars: str
    policy: MD.AnalysisPolicy
    truth: MD.AnalysisResult
    faulty: MD.AnalysisResult
    divergence: MD.Divergence | None
    category: str
    wrong: str


def build(program: ExecutionProgram, kind: str, fault: str, boundary: str | None = None, vars_policy: str = MD.VARS_SYMBOLS, *, nth: int = 0) -> FaultBuild | None:
    pol = effective(program, kind, fault, boundary, vars_policy, nth=nth)
    if pol is None:
        return None
    truth = A.solve(program, kind, vars_policy, boundary)
    bad = A.solve(program, kind, vars_policy, boundary, pol)
    return FaultBuild(program, kind, fault, boundary, vars_policy, pol, truth, bad, A.first_divergence(truth, bad), FAULT_META[fault][2], FAULT_META[fault][3])


def enumerate_faults(program: ExecutionProgram, kind: str, boundary: str | None = None, vars_policy: str = MD.VARS_SYMBOLS) -> tuple[FaultBuild, ...]:
    return tuple(fb for f in faults_for(kind) for fb in [build(program, kind, f, boundary, vars_policy)] if fb is not None)


def repair(policy: MD.AnalysisPolicy, fix: str) -> MD.AnalysisPolicy:
    """Apply a fix: the fields it clears go back to their faithful values. A fix for a DIFFERENT fault changes nothing the bug depends on."""
    cleared = FIXES[fix][1]
    blank = MD.AnalysisPolicy()
    return replace(policy, **{f: getattr(blank, f) for f in cleared})


def repaired_result(fb: FaultBuild, fixes) -> MD.AnalysisResult:
    pol = fb.policy
    for f in fixes:
        pol = repair(pol, f)
    return A.solve(fb.program, fb.kind, fb.vars, fb.boundary, pol)


def repair_complete(fb: FaultBuild, fixes) -> bool:
    """The repair is complete when the real solver, re-run with the repaired policy, gives exactly the faithful analysis."""
    return repaired_result(fb, fixes).digest() == fb.truth.digest()


# ---------------------------------------------------------------------------------------------------- capstone cases
@dataclass(frozen=True)
class Case:
    case_id: str
    title: str
    blurb: str
    program_id: str
    kind: str
    fault: str | None
    boundary: str | None
    rule: str                    # the decision under review
    symbol: str                  # the variable (source name) the decision is about
    nth: int                     # which READ (global constant) / WRITE (dead store) of it, counting from 0 (-1 = the last)
    taken: bool                  # did the submitted pipeline APPLY the decision?
    wrong_value: int | None      # the pipeline rewrote with this (wrong) constant although the analysis supports another
    reasoning: str               # the reasoning pattern the case exercises (never shown to the learner before the review)
    fault_nth: int = 0           # which effective policy of the fault the submitted analyzer ran with


CASES: tuple[Case, ...] = (
    Case("correct_rd", "Case A - The constant read after a join", "A reaching-definitions result and a propagation decision built from it were submitted.", "a13_merge_const", MD.RD, None, None, D.GLOBAL_CONST, "x", -1, True, None,
         "approving a correct analysis and the decision it supports"),
    Case("missing_kill", "Case B - Two arms that store seven", "A reaching-definitions result was submitted; the pipeline declined to propagate.", "a13_kill_const", MD.RD, MISSING_KILL, None, D.GLOBAL_CONST, "x", -1, False, None,
         "a too-weak analysis: correct-looking, conservative, and wrong"),
    Case("merge_lv", "Case C - The store before an if-else", "A liveness result was submitted; the pipeline removed a store because it said the value was not needed.", "a13_else_use", MD.LV, WRONG_MERGE, None, D.DEAD_STORE, "x", 0, True, None,
         "a wrong merge at a branch: the output of this run still matches"),
    Case("early_stop", "Case D - The counting loop", "A reaching-definitions result for a cyclic IR program was submitted; the pipeline replaced a read inside the loop by a constant.", "ir_countdown", MD.RD, EARLY_STOP, None, D.GLOBAL_CONST, "S_1", 0, True, None,
         "an analysis stopped before its fixed point, and the decision built on it", 1),
    Case("missed_edge", "Case E - Another store before an if-else", "A liveness result was submitted; the pipeline removed a store the analysis said was dead.", "a13_else_use_taken", MD.LV, MISSED_EDGE, None, D.DEAD_STORE, "x", 0, True, None,
         "an incorrect analysis that causes an unsafe optimization with a visible change"),
    Case("wrong_rewrite", "Case F - The read after two stores", "A reaching-definitions result was submitted; the pipeline propagated a constant into a read.", "a13_kill_const", MD.RD, None, None, D.GLOBAL_CONST, "x", -1, True, 0,
         "a correct analysis does not make the transformation correct"),
)
CASE_IDS = tuple(c.case_id for c in CASES)


def case_of(case_id: str) -> Case:
    return next(c for c in CASES if c.case_id == case_id)


def locate(program: ExecutionProgram, rule: str, symbol: str, nth: int) -> int:
    """The instruction index of the nth READ (global constant propagation) or WRITE (dead store) of the variable spelled `symbol`."""
    names = DU.names_of(program)
    want = "READ" if rule == D.GLOBAL_CONST else "WRITE"
    idx = [i for i, x in enumerate(program.instructions) if x.kind == want and isinstance(x.a, ir.Sym) and (names.get(x.a.sid, x.a.sid) == symbol or x.a.sid == symbol)]
    return idx[nth]


@dataclass(frozen=True)
class CaseBuild:
    case: Case
    program: ExecutionProgram
    truth: MD.AnalysisResult
    submitted: MD.AnalysisResult
    fault: FaultBuild | None
    rule: str
    index: int
    submitted_check: MD12.Check                  # the decision as the (careless) pipeline classified it from the SUBMITTED facts
    true_check: MD12.Check                       # the decision classified from the TRUE facts
    candidate: ExecutionProgram | None           # what the pipeline did to the program (None when it declined)
    judgement: D.Judgement | None                # the pipeline's candidate judged against the unchanged baseline by Arc 12's evaluation

    @property
    def analysis_correct(self) -> bool:
        return self.submitted.digest() == self.truth.digest()

    @property
    def decision_sound(self) -> bool:
        """Is the decision the pipeline took actually sound? Judged by the TRUE preconditions (the faithful analysis) AND by Arc 12's comparison of the candidate with the baseline: a decision that looks harmless on
        this run is still unsound when the true facts say the preconditions fail. A pipeline that declined to rewrite took no unsound decision."""
        if self.judgement is None:
            return True
        ev = self.judgement.evaluation
        return self.true_check.classification == MD12.SAFE and ev is not None and ev.validation_status == MD12.VALID and ev.behavior_status == MD12.EQUIVALENT


def build_case(case_id: str) -> CaseBuild:
    c = case_of(case_id)
    program = F.program_of(c.program_id)
    truth = A.solve(program, c.kind, MD.VARS_SYMBOLS, c.boundary)
    fb = build(program, c.kind, c.fault, c.boundary, nth=c.fault_nth) if c.fault else None
    submitted = fb.faulty if fb else truth
    i = locate(program, c.rule, c.symbol, c.nth)
    sub_check = D.check(program, c.rule, i, submitted, require_current=False)
    true_check = D.check(program, c.rule, i, truth)
    cand = None
    if c.taken:
        if c.wrong_value is not None:
            x = program.instructions[i]
            t = R.rewrite(program, MD12.Match(c.rule, i, -1), {i: ir.const(x.dest.name, c.wrong_value)}, set(), [], f"replace `{x.text()}` with CONST {c.wrong_value}")
            cand = R.rewritten_program(program, t)
        else:
            got = D.candidate_program(program, c.rule, i, submitted)
            cand = got[0] if got else None
    judgement = D.judge(program, c.rule, i, submitted, require_current=False, candidate=cand) if cand is not None else None
    if judgement is not None and c.wrong_value is not None:
        judgement = replace(judgement, check=true_check)                 # the analysis is right: the decision is judged by the TRUE preconditions, and the rewrite itself is what is wrong
    return CaseBuild(c, program, truth, submitted, fb, c.rule, i, sub_check, true_check, cand, judgement)


def case_final_program(cb: CaseBuild, fixes=(), optimization_action: str = "") -> ExecutionProgram:
    """The program the learner's review leaves in place: the baseline when they reject the optimization (or no safe decision exists), otherwise the candidate the REPAIRED analysis supports."""
    if optimization_action == "reject":
        return cb.program
    res = repaired_result(cb.fault, fixes) if cb.fault is not None else cb.truth
    if not res.digest() == cb.truth.digest():
        return cb.program
    j = D.judge(cb.program, cb.rule, cb.index, res)
    return j.candidate if j.sound and j.candidate is not None else cb.program
