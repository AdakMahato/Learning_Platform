"""ForgeOptimizer V1: the data model of Arc 12's IR optimizer.

    IR_before --(rule R, applicable only when Pre_R holds)--> IR_after      then   execute(IR_before), execute(IR_after), compare, measure.

A transformation is NOT automatically an optimization. An accepted candidate must satisfy all of:
    1. the rule's PRECONDITIONS hold                      (SAFE, not UNSAFE / NOT_APPLICABLE)
    2. the resulting IR is structurally VALID             (the frozen Arc 9 validator)
    3. observable BEHAVIOR is preserved                   (Arc 11 machine, the observation contract below)
    4. it achieves the declared OBJECTIVE                 (abstract cost strictly decreases)
Safety and benefit are independent: a candidate can be SAFE but not beneficial, or look beneficial and be UNSAFE.

RULE CONTRACT (shared by the production optimizer and the independent reference - both are written from THIS text):
    * Every rule has a PATTERN (what must be present for the rule to even apply) and SAFETY PRECONDITIONS (what must hold for applying it to preserve behavior).
      pattern absent                                -> NOT_APPLICABLE
      pattern present, a safety precondition fails  -> UNSAFE   (it may look applicable; applying it would change behavior)
      pattern present, every precondition holds     -> SAFE
    * A MATCH is identified by (rule, index, aux): `index` is the anchor instruction (the rewritten BIN / READ / CJUMP / JUMP / LABEL, or the FIRST instruction of a block for
      UNREACHABLE_BLOCK) and `aux` is the index of the supporting WRITE for the two propagation rules (else -1).
    * Knowledge is LOCAL and bounded: it is taken from a backward look inside one straight-line block - a label or the instruction after a JUMP / CJUMP ends the look.
      Nothing is carried across blocks (that is dataflow analysis, a later arc).
    * A temporary is "a compile-time constant" only when the nearest earlier definition of it in the block is a CONST.
    * Instructions a rewrite leaves with no consumer are removed only when they are CONSTs (a CONST has no effect and no fault); READ / BIN can fault and are never removed.
    * Transformed instructions carry no source provenance (they are no longer what lowering produced). The storage binding and the execution budget are never changed.

OBSERVABLE BEHAVIOR (what a transformation must preserve): final status, the ordered output, the final value of every symbol's location and, for a FAULTED run, the fault
category. NOT part of it (so they may differ): the IR text, the executed pcs, the trace, the step count, temporaries and temporary names.
A run that ended STEP_LIMIT_REACHED has not terminated, and how much output it produced depends on where the budget cut it, so for such a run only the output is compared
as a PREFIX (the shorter output must be a prefix of the longer). Its status, fault category and FINAL SYMBOL VALUES are still compared exactly: a candidate is accepted only when it leaves
identical values behind, so a rewrite that changes how many steps an iteration takes may be rejected conservatively, but a different final value is never accepted.

THREE LEVELS OF EQUALITY: exact REPRESENTATION equality (same instructions), TRACE equality (same executed events), OBSERVABLE-BEHAVIOR equality. Optimization aims at the third.

The cost model is ABSTRACT and educational: static ForgeIR instruction count, dynamic ForgeMachine steps for the run, temporaries defined, executed instruction kinds. It makes no claim
about real hardware.
"""

from __future__ import annotations

from dataclasses import dataclass

OPTIMIZER_VERSION = "ForgeOptimizer V1"
MODEL_VERSION = "ForgeOptimizer model 1.0"
COST_MODEL_VERSION = "ForgeIR abstract cost model 1.0"
OBSERVATION_VERSION = "observable behavior 1.0"

MAX_ROUNDS = 6              # a pipeline stops after this many rounds even if it has not stabilised
MAX_TRANSFORMS = 64         # and after this many accepted transformations in total
MAX_PROGRAM_SIZE = 400      # candidate programs larger than this are refused

# ---- rules
CONST_FOLD, CONST_PROP, COPY_PROP = "CONST_FOLD", "CONST_PROP", "COPY_PROP"
ALG_ADD_ZERO, ALG_MUL_ONE, ALG_DIV_SELF = "ALG_ADD_ZERO", "ALG_MUL_ONE", "ALG_DIV_SELF"
BRANCH_SIMPLIFY, UNREACHABLE_BLOCK, JUMP_CLEANUP, UNUSED_LABEL = "BRANCH_SIMPLIFY", "UNREACHABLE_BLOCK", "JUMP_CLEANUP", "UNUSED_LABEL"
RULES = (CONST_FOLD, CONST_PROP, COPY_PROP, ALG_ADD_ZERO, ALG_MUL_ONE, ALG_DIV_SELF, BRANCH_SIMPLIFY, UNREACHABLE_BLOCK, JUMP_CLEANUP, UNUSED_LABEL)
# the default pass order: fold, propagate, copy, algebra, branch, reachability, jump cleanup, label cleanup (a documented choice, not a claim of optimality)
PASS_ORDER = RULES

RULE_NAMES = {CONST_FOLD: "Constant folding", CONST_PROP: "Constant propagation", COPY_PROP: "Copy propagation", ALG_ADD_ZERO: "Algebraic simplification: add / subtract zero",
              ALG_MUL_ONE: "Algebraic simplification: multiply / divide by one", ALG_DIV_SELF: "Algebraic simplification: divide a value by itself",
              BRANCH_SIMPLIFY: "Branch simplification", UNREACHABLE_BLOCK: "Unreachable-block elimination", JUMP_CLEANUP: "Redundant-jump cleanup", UNUSED_LABEL: "Unused-label cleanup"}
RULE_PATTERN = {
    CONST_FOLD: "a BIN or UN whose operand temporaries are all defined by a CONST in the same straight-line block",
    CONST_PROP: "a READ of a location that an earlier WRITE in the same block filled with a compile-time constant",
    COPY_PROP: "a READ of a location that an earlier WRITE in the same block filled with a copy (a READ) of another symbol",
    ALG_ADD_ZERO: "a BIN `x + 0`, `0 + x` or `x - 0` where the zero is a CONST in the same block",
    ALG_MUL_ONE: "a BIN `x * 1`, `1 * x` or `x / 1` where the one is a CONST in the same block",
    ALG_DIV_SELF: "a BIN `x / x` whose two operands hold the same value",
    BRANCH_SIMPLIFY: "a CJUMP whose condition temporary is defined by a CONST in the same block",
    UNREACHABLE_BLOCK: "any basic block other than the entry block",
    JUMP_CLEANUP: "a JUMP instruction",
    UNUSED_LABEL: "a LABEL instruction",
}
RULE_EFFECT = {
    CONST_FOLD: "replace the operation with a CONST holding its result; drop operand CONSTs nothing else uses",
    CONST_PROP: "replace the READ with a CONST of the known value",
    COPY_PROP: "READ the original symbol instead of the copy",
    ALG_ADD_ZERO: "delete the operation; its consumers use the other operand",
    ALG_MUL_ONE: "delete the operation; its consumers use the other operand",
    ALG_DIV_SELF: "replace the division with CONST 1",
    BRANCH_SIMPLIFY: "replace the CJUMP with a JUMP to the label the constant selects",
    UNREACHABLE_BLOCK: "delete the block's instructions",
    JUMP_CLEANUP: "delete the JUMP",
    UNUSED_LABEL: "delete the LABEL",
}
RULE_COST_EFFECT = {
    CONST_FOLD: "fewer instructions, fewer executed steps", CONST_PROP: "same instruction count; exposes folding and branch simplification",
    COPY_PROP: "no change by itself; exposes constant propagation", ALG_ADD_ZERO: "fewer instructions", ALG_MUL_ONE: "fewer instructions", ALG_DIV_SELF: "same instruction count",
    BRANCH_SIMPLIFY: "same instruction count; exposes unreachable blocks", UNREACHABLE_BLOCK: "fewer instructions; no executed step changes",
    JUMP_CLEANUP: "fewer instructions, fewer executed steps", UNUSED_LABEL: "fewer instructions, fewer executed steps",
}
RULE_SCOPE = "ForgeIR V1 over the ForgeMachine (an abstract model; not a claim about real processors)"

# (id, plain text). The ids marked in PATTERN_IDS are part of the pattern; the others are safety preconditions.
RULE_PRECONDITIONS: dict[str, tuple[tuple[str, str], ...]] = {
    CONST_FOLD: (("OPERAND_A_CONSTANT", "the first operand is a compile-time constant"), ("OPERAND_B_CONSTANT", "the second operand is a compile-time constant"),
                 ("OPERATION_DEFINED", "the operation is defined on those constants (no zero divisor, operand types fit the operator)")),
    CONST_PROP: (("WRITE_IN_BLOCK", "an earlier WRITE to this location is in the same straight-line block"), ("STORED_VALUE_CONSTANT", "the value that WRITE stored is a compile-time constant"),
                 ("NO_INTERVENING_WRITE", "no other write to the location lies between that WRITE and the READ"), ("STORAGE_ACCESS_ACTIVE", "the symbol's scope is active at the READ")),
    COPY_PROP: (("WRITE_IN_BLOCK", "an earlier WRITE to this location is in the same straight-line block"), ("STORED_VALUE_IS_COPY", "the value that WRITE stored was read from another symbol"),
                ("NO_INTERVENING_WRITE", "no other write to the copy's location lies between that WRITE and the READ"),
                ("ORIGINAL_UNCHANGED", "the original symbol's location was not written between the copy and the READ"), ("ORIGINAL_ACTIVE", "the original symbol's scope is active at the READ")),
    ALG_ADD_ZERO: (("IDENTITY_OPERAND", "one operand is the constant zero in a position where it is an identity"), ("OTHER_OPERAND_INTEGER", "the other operand is known to be an integer"),
                   ("CONSUMERS_LOCAL", "every use of the result is later in the same straight-line block")),
    ALG_MUL_ONE: (("IDENTITY_OPERAND", "one operand is the constant one in a position where it is an identity"), ("OTHER_OPERAND_INTEGER", "the other operand is known to be an integer"),
                  ("CONSUMERS_LOCAL", "every use of the result is later in the same straight-line block")),
    ALG_DIV_SELF: (("OPERANDS_EQUAL", "both operands hold the same value"), ("OPERAND_INTEGER", "the operand is known to be an integer"), ("OPERAND_NONZERO", "the operand is known to be non-zero")),
    BRANCH_SIMPLIFY: (("CONDITION_CONSTANT", "the condition is a compile-time constant"), ("CONDITION_BOOLEAN", "the constant is a boolean (an integer condition faults at run time)"),
                      ("TARGETS_DEFINED", "both branch targets name exactly one label")),
    UNREACHABLE_BLOCK: (("NOT_ENTRY", "the block is not the entry block"), ("STATICALLY_UNREACHABLE", "no path of control-flow edges from the entry reaches the block"),
                        ("NO_LABEL_REFERENCES", "no instruction names a label inside the block"), ("NO_OUTSIDE_TEMP_USE", "no instruction outside the block uses a temporary defined inside it")),
    JUMP_CLEANUP: (("IS_JUMP", "the instruction is a JUMP to a label"), ("TARGET_FOLLOWS", "only LABELs lie between the JUMP and its target, so no code is skipped")),
    UNUSED_LABEL: (("IS_LABEL", "the instruction is a LABEL"), ("LABEL_UNREFERENCED", "no JUMP or CJUMP names the label")),
}
PATTERN_IDS: dict[str, tuple[str, ...]] = {
    CONST_FOLD: ("OPERAND_A_CONSTANT", "OPERAND_B_CONSTANT"), CONST_PROP: ("WRITE_IN_BLOCK", "STORED_VALUE_CONSTANT"), COPY_PROP: ("WRITE_IN_BLOCK", "STORED_VALUE_IS_COPY"),
    ALG_ADD_ZERO: ("IDENTITY_OPERAND",), ALG_MUL_ONE: ("IDENTITY_OPERAND",), ALG_DIV_SELF: ("OPERANDS_EQUAL",), BRANCH_SIMPLIFY: ("CONDITION_CONSTANT",),
    UNREACHABLE_BLOCK: ("NOT_ENTRY",), JUMP_CLEANUP: ("IS_JUMP",), UNUSED_LABEL: ("IS_LABEL",),
}

# ---- classification, validation, behavior, cost, verdict
SAFE, UNSAFE, NOT_APPLICABLE = "SAFE", "UNSAFE", "NOT APPLICABLE"
CLASSIFICATIONS = (SAFE, UNSAFE, NOT_APPLICABLE)
VALID, INVALID = "VALID", "INVALID"
EQUIVALENT, DIFFERENT = "EQUIVALENT", "DIFFERENT"
IMPROVED, UNCHANGED, WORSE = "IMPROVED", "UNCHANGED", "WORSE"
OBJECTIVES = ("static", "dynamic")
ACCEPTED, SAFE_NOT_BENEFICIAL, REJECTED_UNSAFE, REJECTED_NOT_APPLICABLE, BEHAVIOR_MISMATCH, INVALID_CANDIDATE, NOT_READY, WRONG_REWRITE = (
    "ACCEPTED", "SAFE BUT NOT BENEFICIAL", "REJECTED: UNSAFE", "REJECTED: NOT APPLICABLE", "BEHAVIOR MISMATCH", "INVALID CANDIDATE", "BASELINE NOT READY", "REJECTED: REWRITE DOES NOT MATCH THE RULE")
VERDICTS = (ACCEPTED, SAFE_NOT_BENEFICIAL, REJECTED_UNSAFE, REJECTED_NOT_APPLICABLE, BEHAVIOR_MISMATCH, INVALID_CANDIDATE, NOT_READY, WRONG_REWRITE)

# ---- freshness of a recorded verification
CURRENT, STALE, REQUIRES_REEXECUTION, REQUIRES_REVERIFICATION, UNVERIFIED = "CURRENT", "STALE", "REQUIRES REEXECUTION", "REQUIRES REVERIFICATION", "UNVERIFIED"
FRESHNESS = (CURRENT, STALE, REQUIRES_REEXECUTION, REQUIRES_REVERIFICATION, UNVERIFIED)

# ---- incident categories (Arc 12)
OPTIMIZATION_PRECONDITION_ERROR, OPTIMIZATION_TRANSFORMATION_ERROR, OPTIMIZATION_BEHAVIOR_MISMATCH = "OPTIMIZATION_PRECONDITION_ERROR", "OPTIMIZATION_TRANSFORMATION_ERROR", "OPTIMIZATION_BEHAVIOR_MISMATCH"
OPTIMIZATION_COST_ERROR, OPTIMIZATION_CFG_ERROR, OPTIMIZATION_PROVENANCE_ERROR = "OPTIMIZATION_COST_ERROR", "OPTIMIZATION_CFG_ERROR", "OPTIMIZATION_PROVENANCE_ERROR"
UNSAFE_ALGEBRAIC_REWRITE, UNSAFE_PROPAGATION, UNSAFE_BRANCH_SIMPLIFICATION = "UNSAFE_ALGEBRAIC_REWRITE", "UNSAFE_PROPAGATION", "UNSAFE_BRANCH_SIMPLIFICATION"
STALE_OPTIMIZATION_RESULT, OPTIMIZATION_CAPSTONE_REVIEW = "STALE_OPTIMIZATION_RESULT", "OPTIMIZATION_CAPSTONE_REVIEW"
INCIDENT_CATEGORIES = (OPTIMIZATION_PRECONDITION_ERROR, OPTIMIZATION_TRANSFORMATION_ERROR, OPTIMIZATION_BEHAVIOR_MISMATCH, OPTIMIZATION_COST_ERROR, OPTIMIZATION_CFG_ERROR,
                       OPTIMIZATION_PROVENANCE_ERROR, UNSAFE_ALGEBRAIC_REWRITE, UNSAFE_PROPAGATION, UNSAFE_BRANCH_SIMPLIFICATION, STALE_OPTIMIZATION_RESULT, OPTIMIZATION_CAPSTONE_REVIEW)
INCIDENT_MEANING = {
    OPTIMIZATION_PRECONDITION_ERROR: "a rule was applied although one of its preconditions did not hold",
    OPTIMIZATION_TRANSFORMATION_ERROR: "the rewrite itself produced the wrong instructions",
    OPTIMIZATION_BEHAVIOR_MISMATCH: "the optimized program's observable behavior differs from the baseline's",
    OPTIMIZATION_COST_ERROR: "the reported cost does not match the program or its execution",
    OPTIMIZATION_CFG_ERROR: "the control-flow structure was edited incorrectly (a reachable block removed or a target broken)",
    OPTIMIZATION_PROVENANCE_ERROR: "the recorded rule, location or before/after does not describe what happened",
    UNSAFE_ALGEBRAIC_REWRITE: "an algebraic identity was applied where the language's semantics do not allow it",
    UNSAFE_PROPAGATION: "a value was propagated past a write that changed it",
    UNSAFE_BRANCH_SIMPLIFICATION: "a branch was simplified without proof of its condition",
    STALE_OPTIMIZATION_RESULT: "a verification was shown for IR that is no longer the IR it verified",
    OPTIMIZATION_CAPSTONE_REVIEW: "the Optimization Review capstone",
}


# ---------------------------------------------------------------------------------------------------- records
@dataclass(frozen=True)
class Match:
    rule_id: str
    index: int
    aux: int = -1

    def text(self) -> str:
        return f"{self.rule_id} at instruction {self.index}" + (f" (using the write at {self.aux})" if self.aux >= 0 else "")


@dataclass(frozen=True)
class Precondition:
    pid: str
    text: str
    holds: bool | None          # None: not evaluated (the pattern was absent)
    evidence: str = ""
    is_pattern: bool = False

    @property
    def mark(self) -> str:
        return "?" if self.holds is None else "✓" if self.holds else "✗"


@dataclass(frozen=True)
class Check:
    match: Match
    classification: str
    preconditions: tuple[Precondition, ...]
    reason: str

    @property
    def safe(self) -> bool:
        return self.classification == SAFE

    def holds(self, pid: str) -> bool | None:
        return next((p.holds for p in self.preconditions if p.pid == pid), None)

    def failed(self) -> tuple[Precondition, ...]:
        return tuple(p for p in self.preconditions if p.holds is False)


@dataclass(frozen=True)
class Transform:
    """What applying a rule did: the new instruction texts and scopes, which old instructions were replaced and which were removed."""
    match: Match
    instructions: tuple                      # tuple[cc_arc9_ir_model.Instr]
    scopes: tuple[str, ...]
    replaced: tuple[int, ...]
    removed: tuple[int, ...]
    before: tuple[str, ...]                  # texts of the affected OLD instructions
    after: tuple[str, ...]                   # texts of the NEW instructions that stand in for them
    summary: str


@dataclass(frozen=True)
class Cost:
    static: int                              # ForgeIR instruction count
    dynamic: int                             # ForgeMachine completed steps for the run
    temps: int                               # distinct temporaries defined by the program
    kinds: tuple[tuple[str, int], ...]       # executed instruction kinds, in the fixed ForgeIR order
    scope: str = "ForgeIR static instruction count and ForgeMachine steps; an abstract model, not hardware time"


@dataclass(frozen=True)
class Observable:
    status: str
    output: tuple[str, ...]
    symbols: tuple[tuple[str, str], ...]
    fault: str | None


@dataclass(frozen=True)
class Equivalence:
    status: str                               # EQUIVALENT | DIFFERENT
    representation_equal: bool
    trace_equal: bool
    behavior_equal: bool
    baseline: Observable
    candidate: Observable
    difference: str                           # the first observable difference, in words ("" when equivalent)
    first_difference_field: str | None        # status | output | symbols | fault | None
    first_divergent_step: int | None          # first step at which the TRACES differ (None when identical)


@dataclass(frozen=True)
class ProvStep:
    """One accepted (or recorded) transformation of a pass pipeline."""
    n: int
    rule_id: str
    index: int
    aux: int
    before: tuple[str, ...]
    after: tuple[str, ...]
    preconditions: tuple[tuple[str, bool | None], ...]
    static_before: int
    static_after: int
    ir_before: str
    ir_after: str
    equivalent: bool
    classification: str = SAFE
    exposed_by: int | None = None             # the step number of an earlier step that made this opportunity visible (None when visible in the baseline)
