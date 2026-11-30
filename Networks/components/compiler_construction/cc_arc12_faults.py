"""Wrong optimizations, on purpose (Arc 12): the injectors behind the Failure Lab, Mission 12.6 and the capstone.

An INJECTION is a candidate that a broken optimizer could have produced from a baseline: a rule applied although its preconditions do not hold, a rewrite with a wrong result, a branch
simplified without proof. Each one is built by the real rule machinery (a forced rewrite) or by an explicit edit of it; each carries what a CORRECT optimizer would have produced
(`correct`, or None when the rule must not apply at all) so that a learner's repair can be verified against the machine rather than against a script.

    sites(program, kind)                         where the injection can be made
    build(program, kind, index, aux)             the injection (candidate + what was wrong)
    enumerate_injections(program)                every injection every kind can make on the program
    repair_complete(injection, program)          the repair is valid ForgeIR, preserves the baseline's behavior AND is the baseline or the correct candidate (up to renaming)
    counterexamples(injection, index, values)    vary one literal of the baseline, rebuild the SAME injection and compare behaviors: where does the optimizer's change matter?

Also here: the six deterministic capstone cases (`CASES`) and `build_case`. Nothing in a case is hand-typed: candidates come from the optimizer (cases A, D, E) or the injectors (B, C, F).
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc12_equivalence as EQ
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_fixtures as F
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction.cc_arc11_model import ExecutionProgram
from components.compiler_construction.cc_arc12_model import (ALG_ADD_ZERO, ALG_DIV_SELF, ALG_MUL_ONE, BRANCH_SIMPLIFY, CONST_FOLD, CONST_PROP, COPY_PROP, EQUIVALENT, NOT_APPLICABLE, OPTIMIZATION_BEHAVIOR_MISMATCH,
                                                             OPTIMIZATION_CFG_ERROR, OPTIMIZATION_PRECONDITION_ERROR, OPTIMIZATION_TRANSFORMATION_ERROR, SAFE, UNREACHABLE_BLOCK, UNSAFE, UNSAFE_ALGEBRAIC_REWRITE,
                                                             UNSAFE_BRANCH_SIMPLIFICATION, UNSAFE_PROPAGATION, UNUSED_LABEL, VALID, Match)

STALE_PROPAGATION, UNPROVEN_BRANCH, WRONG_POLARITY, DIV_SELF_UNPROVEN = "STALE_PROPAGATION", "UNPROVEN_BRANCH", "WRONG_POLARITY", "DIV_SELF_UNPROVEN"
WRONG_FOLD_RESULT, FOLD_HIDES_FAULT, DELETE_REACHABLE_BLOCK, REMOVE_REFERENCED_LABEL, WRONG_IDENTITY_OPERAND = "WRONG_FOLD_RESULT", "FOLD_HIDES_FAULT", "DELETE_REACHABLE_BLOCK", "REMOVE_REFERENCED_LABEL", "WRONG_IDENTITY_OPERAND"
STALE_COPY = "STALE_COPY"
KINDS = (STALE_PROPAGATION, STALE_COPY, UNPROVEN_BRANCH, WRONG_POLARITY, DIV_SELF_UNPROVEN, WRONG_FOLD_RESULT, FOLD_HIDES_FAULT, DELETE_REACHABLE_BLOCK, REMOVE_REFERENCED_LABEL, WRONG_IDENTITY_OPERAND)

# kind -> (menu title, the rule it pretends to be, incident category, what went wrong in words - shown only AFTER the learner diagnosed it)
KIND_META: dict[str, tuple[str, str, str, str]] = {
    STALE_PROPAGATION: ("Propagate a value past a write", CONST_PROP, UNSAFE_PROPAGATION, "the READ was replaced by a constant from an earlier write, but a later write changed the location"),
    STALE_COPY: ("Redirect a read to an original that has changed", COPY_PROP, UNSAFE_PROPAGATION, "the READ was redirected to the original symbol, but the original was written after the copy was made"),
    UNPROVEN_BRANCH: ("Simplify a branch without proof", BRANCH_SIMPLIFY, UNSAFE_BRANCH_SIMPLIFICATION, "the CJUMP was replaced by a JUMP although its condition is not a compile-time constant"),
    WRONG_POLARITY: ("Simplify a known branch to the wrong target", BRANCH_SIMPLIFY, UNSAFE_BRANCH_SIMPLIFICATION, "the condition is a known constant but the JUMP goes to the label the OTHER outcome selects"),
    DIV_SELF_UNPROVEN: ("Replace x / x by 1 without proof", ALG_DIV_SELF, UNSAFE_ALGEBRAIC_REWRITE, "x / x is 1 only when x is a non-zero integer; nothing here proves x is not zero"),
    WRONG_FOLD_RESULT: ("Fold to the wrong constant", CONST_FOLD, OPTIMIZATION_TRANSFORMATION_ERROR, "the operation was folded, but the constant it was replaced by is not the operation's result"),
    FOLD_HIDES_FAULT: ("Fold an operation that faults", CONST_FOLD, OPTIMIZATION_PRECONDITION_ERROR, "the operation faults at run time; folding it replaced the fault with a constant"),
    DELETE_REACHABLE_BLOCK: ("Delete a block that is reachable", UNREACHABLE_BLOCK, OPTIMIZATION_CFG_ERROR, "the block is reachable along the control-flow edges, so deleting it removes code that can run"),
    REMOVE_REFERENCED_LABEL: ("Delete a label a jump still names", UNUSED_LABEL, OPTIMIZATION_CFG_ERROR, "a jump still names the label, so its target no longer exists"),
    WRONG_IDENTITY_OPERAND: ("Keep the wrong operand of an identity", ALG_ADD_ZERO, OPTIMIZATION_TRANSFORMATION_ERROR, "the operation was deleted but its uses were given the identity constant instead of the other operand"),
}


@dataclass(frozen=True)
class Injection:
    kind: str
    title: str
    rule_id: str                         # the rule the broken optimizer claims to have applied
    category: str                        # the incident category
    index: int
    aux: int
    baseline: ExecutionProgram
    candidate: ExecutionProgram
    correct: ExecutionProgram | None     # what a correct optimizer produces here (None: the rule must not be applied)
    wrong: str                           # what went wrong, in words
    bad: tuple[str, ...]                 # the instruction texts the broken rewrite introduced


def _check(program, rule, i, aux=-1):
    return R.check_at(program, rule, i, aux)


def _with(program: ExecutionProgram, t: R.Transform) -> ExecutionProgram:
    return R.rewritten_program(program, t)


def sites(program: ExecutionProgram, kind: str) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    if kind == STALE_PROPAGATION:
        out = [(c.match.index, c.match.aux) for c in R.find(program, (CONST_PROP,)) if c.classification == UNSAFE]
    elif kind == STALE_COPY:
        out = [(c.match.index, c.match.aux) for c in R.find(program, (COPY_PROP,)) if c.classification == UNSAFE]
    elif kind == UNPROVEN_BRANCH:
        out = [(i, -1) for i, x in enumerate(program.instructions) if x.kind == ir.CJUMP and _check(program, BRANCH_SIMPLIFY, i).classification == NOT_APPLICABLE]
    elif kind == WRONG_POLARITY:
        out = [(c.match.index, -1) for c in R.find(program, (BRANCH_SIMPLIFY,)) if c.classification == SAFE]
    elif kind == DIV_SELF_UNPROVEN:
        out = [(c.match.index, -1) for c in R.find(program, (ALG_DIV_SELF,)) if c.classification == UNSAFE]
    elif kind == WRONG_FOLD_RESULT:
        out = [(c.match.index, -1) for c in R.find(program, (CONST_FOLD,)) if c.classification == SAFE]
    elif kind == FOLD_HIDES_FAULT:
        out = [(c.match.index, -1) for c in R.find(program, (CONST_FOLD,)) if c.classification == UNSAFE]
    elif kind == DELETE_REACHABLE_BLOCK:
        out = [(c.match.index, -1) for c in R.find(program, (UNREACHABLE_BLOCK,)) if c.holds("STATICALLY_UNREACHABLE") is False]
    elif kind == REMOVE_REFERENCED_LABEL:
        out = [(c.match.index, -1) for c in R.find(program, (UNUSED_LABEL,)) if c.classification == UNSAFE]
    elif kind == WRONG_IDENTITY_OPERAND:
        out = [(c.match.index, -1) for c in R.find(program, (ALG_ADD_ZERO, ALG_MUL_ONE)) if c.classification == SAFE]
    return out


def _forced(program, rule, index, aux=-1):
    t = R.apply(program, Match(rule, index, aux))
    return None if t is None else (_with(program, t), t)


def build(program: ExecutionProgram, kind: str, index: int, aux: int = -1) -> Injection | None:
    title, rule, category, wrong = KIND_META[kind]
    ins = program.instructions
    cand = correct = None
    bad: tuple[str, ...] = ()
    if kind == STALE_PROPAGATION:
        got = _forced(program, CONST_PROP, index, aux)
        nearest = _check(program, CONST_PROP, index, -1).match.aux
        right = _forced(program, CONST_PROP, index, nearest)
        if got is None:
            return None
        cand, correct, bad = got[0], (right[0] if right is not None else None), got[1].after
    elif kind == STALE_COPY:
        got = _forced(program, COPY_PROP, index, aux)
        if got is None:
            return None
        cand, bad = got[0], got[1].after
    elif kind == UNPROVEN_BRANCH:
        x = ins[index]
        if x.kind != ir.CJUMP:
            return None
        t = R.rewrite(program, Match(BRANCH_SIMPLIFY, index, -1), {index: ir.jump(x.b.name)}, set(), [], f"replace the CJUMP with a JUMP to {x.b.name}")
        cand, bad = _with(program, t), t.after
    elif kind == WRONG_POLARITY:
        c = _check(program, BRANCH_SIMPLIFY, index)
        if c.classification == NOT_APPLICABLE:
            return None
        x = ins[index]
        cv = R._const_of(ins, index, x.a)
        wrong_label = x.c if cv[1].value else x.b
        t = R.rewrite(program, c.match, {index: ir.jump(wrong_label.name)}, set(), [cv[0]], f"replace the CJUMP with a JUMP to {wrong_label.name}")
        cand, bad = _with(program, t), t.after
        right = _forced(program, BRANCH_SIMPLIFY, index)
        correct = right[0] if right else None
    elif kind == DIV_SELF_UNPROVEN:
        got = _forced(program, ALG_DIV_SELF, index)
        if got is None:
            return None
        cand, bad = got[0], got[1].after
    elif kind == WRONG_FOLD_RESULT:
        got = _forced(program, CONST_FOLD, index)
        if got is None:
            return None
        dest = ins[index].dest.name
        new = list(got[0].instructions)
        k = next(n for n, x in enumerate(new) if x.kind == ir.CONST and x.dest.name == dest)
        v = new[k].a.value
        new[k] = ir.const(dest, (not v) if isinstance(v, bool) else v + 1)
        cand = replace(got[0], instructions=tuple(new))
        correct, bad = got[0], (new[k].text(),)
    elif kind == FOLD_HIDES_FAULT:
        got = _forced(program, CONST_FOLD, index)
        if got is None:
            return None
        cand, bad = got[0], got[1].after
    elif kind == DELETE_REACHABLE_BLOCK:
        got = _forced(program, UNREACHABLE_BLOCK, index)
        if got is None:
            return None
        cand, bad = got[0], got[1].before[:2]
    elif kind == REMOVE_REFERENCED_LABEL:
        got = _forced(program, UNUSED_LABEL, index)
        if got is None:
            return None
        cand, bad = got[0], got[1].before
    elif kind == WRONG_IDENTITY_OPERAND:
        c = next((c for c in R.find(program, (ALG_ADD_ZERO, ALG_MUL_ONE)) if c.match.index == index and c.classification == SAFE), None)
        if c is None:
            return None
        x = ins[index]
        ident = 0 if c.match.rule_id == ALG_ADD_ZERO else 1
        rb = R._const_of(ins, index, x.b)
        right_side = rb is not None and rb[1].ty == "int" and rb[1].value == ident
        idc_temp = x.b if right_side else x.a
        repl = {n: R._subst_use(ins[n], x.dest.name, idc_temp.name) for n in R._consumers(ins, x.dest.name)}
        t = R.rewrite(program, c.match, repl, {index}, [], f"delete the operation; its uses take {idc_temp.name}")
        cand, bad = _with(program, t), tuple(ins[n].text() for n in repl)
        correct = _with(program, R.apply(program, c.match))
    if cand is None:
        return None
    return Injection(kind, title, rule, category, index, aux, program, cand, correct, wrong, bad)


def enumerate_injections(program: ExecutionProgram, kinds=KINDS) -> tuple[Injection, ...]:
    out = []
    for kind in kinds:
        for index, aux in sites(program, kind):
            inj = build(program, kind, index, aux)
            if inj is not None:
                out.append(inj)
    return tuple(out)


def injection_result(inj: Injection, policy=O.DEFAULT_POLICY) -> O.OptimizationResult:
    """The candidate judged exactly as the optimizer judges any candidate; the claimed rule's check is attached when the pattern exists."""
    return O.evaluate(inj.baseline, inj.candidate, _check(inj.baseline, inj.rule_id, inj.index, inj.aux), policy)


def repair_complete(inj: Injection, program: ExecutionProgram, policy=O.DEFAULT_POLICY) -> bool:
    """A repair is complete when the repaired program is valid ForgeIR, preserves the baseline's observable behavior AND is the baseline (the candidate was rejected) or the correct
    candidate, up to renaming of temporaries and labels. Deleting the wrong instruction in some other way that happens to keep this run's behavior is not a repair."""
    if O.validate(program).status != VALID:
        return False
    if EQ.compare(inj.baseline, O.run_of(inj.baseline, policy), program, O.run_of(program, policy)).status != EQUIVALENT:
        return False
    same = lambda a, b: ir.equivalent(tuple(a.instructions), tuple(b.instructions))   # noqa: E731
    return same(program, inj.baseline) or (inj.correct is not None and same(program, inj.correct))


# ------------------------------------------------------------------------------------------------ counterexamples
def varying_literals(program: ExecutionProgram) -> tuple[tuple[int, int], ...]:
    """(instruction index, value) of every integer CONST of the baseline - the numbers the learner may vary."""
    return tuple((n, i.a.value) for n, i in enumerate(program.instructions) if i.kind == ir.CONST and i.a.ty == "int")


def vary(program: ExecutionProgram, index: int, value: int) -> ExecutionProgram:
    ins = list(program.instructions)
    ins[index] = ir.const(ins[index].dest.name, value)
    return replace(program, instructions=tuple(ins))


@dataclass(frozen=True)
class CounterRow:
    value: int
    baseline: EQ.Observable
    candidate: EQ.Observable
    equivalent: bool
    difference: str


def counterexamples(inj: Injection, literal_index: int, values=(0, 1, 2, 3, 4, 5, 7, 9), policy=O.DEFAULT_POLICY) -> tuple[CounterRow, ...]:
    """Change one literal of the baseline, rebuild the SAME injection (same kind, same site) on the changed program and compare both versions on the machine."""
    rows = []
    for v in values:
        base = vary(inj.baseline, literal_index, v)
        again = build(base, inj.kind, inj.index, inj.aux)
        if again is None:
            continue
        eq = EQ.compare(base, O.run_of(base, policy), again.candidate, O.run_of(again.candidate, policy))
        rows.append(CounterRow(v, eq.baseline, eq.candidate, eq.status == EQUIVALENT, eq.difference))
    return tuple(rows)


# ------------------------------------------------------------------------------------------------ the capstone cases
@dataclass(frozen=True)
class Case:
    case_id: str
    title: str
    blurb: str
    program_id: str
    reasoning: str             # the pattern of reasoning the case exercises (shown only in the audit, never to the learner before the review)


CASES: tuple[Case, ...] = (
    Case("fold_safe", "Case A - The literal division", "The optimizer reports folding a division of two literals.", "cap_fold", "precondition reasoning: the operation is defined on its constants"),
    Case("prop_write", "Case B - The updated stock", "The optimizer reports replacing a read of the stock by a constant.", "cap_prop", "propagation reasoning: which write does the read see"),
    Case("alg_trap", "Case C - The load ratio", "The optimizer reports replacing a division by an algebraic identity.", "cap_alg", "fault-sensitive reasoning: when is x / x not 1"),
    Case("branch_fold", "Case D - The decided branch", "The optimizer reports simplifying a branch after folding its condition.", "cap_branch", "control-flow reasoning: a folded condition decides a CJUMP"),
    Case("region", "Case E - The dead region", "The optimizer reports removing a block that can never run.", "cap_region", "reachability reasoning: not executed is not unreachable"),
    Case("polarity", "Case F - The literal comparison", "The optimizer reports simplifying a branch whose condition is known.", "cap_polarity", "diagnosing an intentionally wrong transformation"),
)
CASE_IDS = tuple(c.case_id for c in CASES)


def case_of(case_id: str) -> Case:
    return next(c for c in CASES if c.case_id == case_id)


@dataclass(frozen=True)
class CaseBuild:
    case: Case
    baseline: ExecutionProgram
    candidate: ExecutionProgram
    claimed_rule: str                      # the rule the optimizer's log claims
    claimed_index: int                     # the instruction it claims to have rewritten, in `pre_state`
    pipeline_steps: tuple                  # ProvStep records when the candidate came from the optimizer, else ()
    injection: Injection | None            # set when the candidate came from a broken optimizer
    pre_state: ExecutionProgram | None = None   # the program the claimed rewrite was applied to (the baseline unless earlier rewrites came first)
    claimed_aux: int = -1                  # the supporting write of a propagation claim


def _first_safe(program, rule):
    return next(c for c in R.find(program, (rule,)) if c.classification == SAFE)


def build_case(case_id: str) -> CaseBuild:
    case = case_of(case_id)
    base = F.program_of(case.program_id)
    if case_id == "fold_safe":
        c = _first_safe(base, CONST_FOLD)
        cand = O.candidate(base, CONST_FOLD, c.match.index)
        return CaseBuild(case, base, cand.program, CONST_FOLD, c.match.index, (), None, base)
    if case_id == "prop_write":
        inj = enumerate_injections(base, (STALE_PROPAGATION,))[0]
        return CaseBuild(case, base, inj.candidate, inj.rule_id, inj.index, (), inj, base, inj.aux)
    if case_id == "alg_trap":
        inj = enumerate_injections(base, (DIV_SELF_UNPROVEN,))[0]
        return CaseBuild(case, base, inj.candidate, inj.rule_id, inj.index, (), inj, base)
    if case_id == "branch_fold":
        order = (CONST_FOLD, BRANCH_SIMPLIFY)
        p = O.optimize(base, order=order)
        pre = O.optimize(base, order=order, max_transforms=len(p.steps) - 1).final
        return CaseBuild(case, base, p.final, BRANCH_SIMPLIFY, p.steps[-1].index, p.steps, None, pre)
    if case_id == "region":
        order = (BRANCH_SIMPLIFY, UNREACHABLE_BLOCK, "JUMP_CLEANUP", UNUSED_LABEL)
        p = O.optimize(base, order=order)
        k = next(n for n, s in enumerate(p.steps) if s.rule_id == UNREACHABLE_BLOCK)
        pre = O.optimize(base, order=order, max_transforms=k).final
        return CaseBuild(case, base, p.final, UNREACHABLE_BLOCK, p.steps[k].index, p.steps, None, pre)
    folded = O.optimize(base, order=(CONST_FOLD,))
    inj = enumerate_injections(folded.final, (WRONG_POLARITY,))[0]
    return CaseBuild(case, base, inj.candidate, inj.rule_id, inj.index, folded.steps, replace(inj, baseline=base), folded.final)


def case_claim(b: CaseBuild) -> MD.Check:
    """The optimizer's own claim, checked against the program it says it rewrote."""
    return R.check_at(b.pre_state or b.baseline, b.claimed_rule, b.claimed_index, b.claimed_aux)


def case_result(b: CaseBuild, policy=O.DEFAULT_POLICY) -> O.OptimizationResult:
    """The candidate of a capstone case judged against the ORIGINAL baseline. Behavior, validity, cost and the verdict come from the real comparison; a candidate whose claimed rule's
    preconditions did not hold is REJECTED: UNSAFE even when this run's behavior happens to match (the preconditions, not one run, decide)."""
    res = O.evaluate(b.baseline, b.candidate, None, policy)
    if res.verdict in (MD.ACCEPTED, MD.SAFE_NOT_BENEFICIAL) and case_claim(b).classification == UNSAFE:
        return replace(res, verdict=MD.REJECTED_UNSAFE, accepted=False, candidate_status=UNSAFE, rule_id=b.claimed_rule, evidence=("the claimed rule's preconditions did not hold: " + case_claim(b).reason,) + res.evidence[:1])
    return replace(res, rule_id=b.claimed_rule, candidate_status=case_claim(b).classification)
