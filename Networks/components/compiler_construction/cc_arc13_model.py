"""ForgeAnalysis V1: the data model and the WRITTEN CONTRACT of Arc 13's static program analysis.

    CFG (Arc 9)  +  definitions and uses (this arc)  --analysis-->  facts at every block entry / exit and every instruction  --->  a compiler decision (Arc 12's evaluation judges it)

STATIC versus DYNAMIC. Arc 11 answers "what happened on this execution?". Arc 13 answers "what can we conclude about POSSIBLE executions without choosing one path?". A static fact is an
abstract statement about a program point ("definition D3 MAY reach here", "x MAY be needed later"), not a runtime value, and a CFG edge means the control-flow model PERMITS the transfer,
not that it ran.

THE CONTRACT (the production solver and the independent reference are both written from this text):

  VARIABLES   A variable is a program SYMBOL (identified by its semantic id S_k - never by spelling, so a shadowed `x` and the outer `x` are different variables) or, optionally, a TEMPORARY
              (identified by its name t_k). Policy `symbols` tracks symbols only; `all` also tracks temporaries.
  DEFINITIONS WRITE S, t defines S. CONST / READ / BIN / UN define their destination temporary. Definitions are numbered D1, D2, ... in INSTRUCTION ORDER over the tracked variables.
  USES        READ t, S uses S. WRITE S, t uses t. BIN uses both operands, UN its operand, PRINT its operand, CJUMP its condition. Uses are numbered U1, U2, ... in instruction order.
  BLOCKS      The Arc 9 control-flow graph's basic blocks (ids B0, B1, ...). Facts are kept at block ENTRY (IN) and block EXIT (OUT) and at every instruction (the point BEFORE it and the point AFTER it).
              Analysis runs over EVERY block of the graph as given, including statically unreachable ones, which are flagged: a block's reachability is a fact about the graph, not about one run.

  REACHING DEFINITIONS   FORWARD, MAY, union.  Domain: the program's finite set of definitions.
        GEN[B]  = the definitions in B that are not overwritten later in B (the last definition of each variable B defines);
        KILL[B] = every OTHER definition (anywhere in the program) of a variable that B defines;
        OUT[B] = GEN[B] u (IN[B] - KILL[B])        IN[B] = union of OUT[P] over the predecessors P        boundary: IN of the entry block B0 starts as the EMPTY set (no definition has happened yet).
        A use whose reaching set (for its variable) is empty MAY read a never-initialized variable.

  LIVENESS               BACKWARD, MAY, union.  Domain: the finite set of tracked variables.
        USE[B] = variables read in B before any definition of them in B;  DEF[B] = variables defined in B;
        IN[B] = USE[B] u (OUT[B] - DEF[B])         OUT[B] = union of IN[S] over the successors S         boundary: OUT of every block with no successor starts as the OBSERVABLE final state:
        every bound symbol is live at the exit (the program's final symbol values are part of its observable behavior, Arc 12), no temporary is. A boundary of EMPTY is the "nothing is needed after the
        program ends" assumption and gives different (weaker-needing) answers; the boundary is part of the analysis problem and of its fingerprint.
        "Live" means MAY be needed in the FUTURE; a value that was already used is not live because of that use.

  INSTRUCTION FACTS      forward: after[i] = (before[i] - the other definitions of the variable i defines) u {the definition i creates}; backward: before[i] = (after[i] - defs[i]) u uses[i].
  MAY versus MUST        MAY: the fact holds on at least one path (union at a merge). MUST: it holds on every path (intersection at a merge). Both analyses above are MAY analyses; the contrast with MUST is shown on
                         a compact example and by the wrong-merge fault, not by a second solver.
  SOLVER                 A WORKLIST iteration with a fixed deterministic order: the initial worklist holds every block in TRAVERSAL order (ascending block index for a forward analysis, descending for a backward
                         one); the first pending block is processed: its incoming fact is recomputed from its neighbours' outgoing facts (plus the boundary where it applies), its outgoing fact is recomputed by
                         the transfer function, and if its outgoing fact CHANGED every neighbour that depends on it (successors for forward, predecessors for backward) that is not already pending is appended in
                         traversal order. CONVERGED means the worklist emptied; SAFETY LIMIT means a defensive bound stopped the loop first - the guard is never reported as convergence.
  FIXED POINT            facts that satisfy the equations everywhere and the boundary: one more complete sweep of the faithful equations changes nothing. A fixed point is a fact about the ANALYSIS, not a
                         statement that the program terminates (an IR cycle can run forever while its analysis converges).
  CONSERVATIVE           an analysis may say "may" where a run would say "does" (a superset of reaching definitions, a superset of live values). That is safe, never unsafe; the unsafe error is claiming too little
                         (a missing reaching definition, a missing live variable).
  FRESHNESS              a result is CURRENT only for the exact program, control-flow graph, analysis kind, policy and version it was computed for. Edited IR or a changed graph makes it STALE.

Analysis facts are about program VALUES (symbol / temporary definitions and uses), not about runtime storage LOCATIONS; a location is where Arc 10 stores a symbol's value.
"""

from __future__ import annotations

from dataclasses import dataclass, field

ANALYSIS_VERSION = "ForgeAnalysis V1"
MODEL_VERSION = "ForgeAnalysis model 1.0"
SAFETY_FACTOR = 40            # the defensive bound: SAFETY_FACTOR * (number of blocks) block processings
MAX_BLOCKS = 80               # analyses larger than this are refused
MAX_HISTORY = 300             # solver steps kept in full; later steps are summarised (count only)

RD, LV = "REACHING_DEFINITIONS", "LIVENESS"
KINDS = (RD, LV)
KIND_NAMES = {RD: "Reaching definitions", LV: "Liveness"}
FORWARD, BACKWARD = "FORWARD", "BACKWARD"
DIRECTION = {RD: FORWARD, LV: BACKWARD}
MAY, MUST = "MAY", "MUST"
UNION, INTERSECTION = "UNION", "INTERSECTION"
MERGE = {RD: UNION, LV: UNION}
VARS_SYMBOLS, VARS_ALL = "symbols", "all"
BOUNDARY_EMPTY, BOUNDARY_OBSERVABLE, BOUNDARY_ALL = "EMPTY", "OBSERVABLE FINAL STATE", "ALL"
DEFAULT_BOUNDARY = {RD: BOUNDARY_EMPTY, LV: BOUNDARY_OBSERVABLE}
EQUATION = {RD: ("OUT[B] = GEN[B] ∪ (IN[B] − KILL[B])", "IN[B] = ⋃ OUT[P] over the predecessors P of B"), LV: ("IN[B] = USE[B] ∪ (OUT[B] − DEF[B])", "OUT[B] = ⋃ IN[S] over the successors S of B")}

CONVERGED, SAFETY_LIMIT, EARLY_STOP = "CONVERGED", "SAFETY LIMIT", "STOPPED EARLY"
CURRENT, STALE, REQUIRES_REANALYSIS, REQUIRES_VERIFICATION, UNVERIFIED = "CURRENT", "STALE", "REQUIRES REANALYSIS", "REQUIRES VERIFICATION", "UNVERIFIED"
FRESHNESS = (CURRENT, STALE, REQUIRES_REANALYSIS, REQUIRES_VERIFICATION, UNVERIFIED)
PENDING, PROCESSED, CHANGED, UNCHANGED = "PENDING", "PROCESSED", "CHANGED", "UNCHANGED"

# ---- incident categories (Arc 13)
ANALYSIS_DEF_USE_ERROR, REACHING_DEFINITION_ERROR, GEN_KILL_ERROR, LIVENESS_ERROR = "ANALYSIS_DEF_USE_ERROR", "REACHING_DEFINITION_ERROR", "GEN_KILL_ERROR", "LIVENESS_ERROR"
MERGE_OPERATOR_ERROR, ANALYSIS_DIRECTION_ERROR, TRANSFER_FUNCTION_ERROR = "MERGE_OPERATOR_ERROR", "ANALYSIS_DIRECTION_ERROR", "TRANSFER_FUNCTION_ERROR"
BOUNDARY_INITIALIZATION_ERROR, WORKLIST_ERROR, FIXED_POINT_ERROR = "BOUNDARY_INITIALIZATION_ERROR", "WORKLIST_ERROR", "FIXED_POINT_ERROR"
STALE_ANALYSIS, ANALYSIS_PROVENANCE_ERROR, UNSAFE_ANALYSIS_OPTIMIZATION, ANALYSIS_CAPSTONE_REVIEW = "STALE_ANALYSIS", "ANALYSIS_PROVENANCE_ERROR", "UNSAFE_ANALYSIS_OPTIMIZATION", "ANALYSIS_CAPSTONE_REVIEW"
INCIDENT_CATEGORIES = (ANALYSIS_DEF_USE_ERROR, REACHING_DEFINITION_ERROR, GEN_KILL_ERROR, LIVENESS_ERROR, MERGE_OPERATOR_ERROR, ANALYSIS_DIRECTION_ERROR, TRANSFER_FUNCTION_ERROR,
                       BOUNDARY_INITIALIZATION_ERROR, WORKLIST_ERROR, FIXED_POINT_ERROR, STALE_ANALYSIS, ANALYSIS_PROVENANCE_ERROR, UNSAFE_ANALYSIS_OPTIMIZATION, ANALYSIS_CAPSTONE_REVIEW)
INCIDENT_MEANING = {
    ANALYSIS_DEF_USE_ERROR: "a definition or a use was missed, invented, or attributed to the wrong symbol, instruction or block",
    REACHING_DEFINITION_ERROR: "the reaching-definitions facts at some point are not the ones the equations give",
    GEN_KILL_ERROR: "a block's GEN or KILL set is wrong, so a definition survives or disappears incorrectly",
    LIVENESS_ERROR: "the liveness facts at some point are not the ones the equations give",
    MERGE_OPERATOR_ERROR: "paths were merged with the wrong operator (an intersection where a may-analysis needs a union)",
    ANALYSIS_DIRECTION_ERROR: "facts were propagated in the wrong direction for the analysis",
    TRANSFER_FUNCTION_ERROR: "a block's USE or DEF effect (or its transfer) is wrong",
    BOUNDARY_INITIALIZATION_ERROR: "the analysis started from the wrong boundary fact at the entry or the exit",
    WORKLIST_ERROR: "a block whose fact depends on a changed fact was never put back on the worklist",
    FIXED_POINT_ERROR: "the analysis stopped (or claimed to have converged) before the facts stopped changing",
    STALE_ANALYSIS: "a result was used for a program, graph or policy it was not computed for",
    ANALYSIS_PROVENANCE_ERROR: "the explanation given for a fact does not match how the analysis produced it",
    UNSAFE_ANALYSIS_OPTIMIZATION: "an optimization decision was taken from analysis facts that are wrong, stale or insufficient",
    ANALYSIS_CAPSTONE_REVIEW: "the Program Analysis Review capstone",
}


# ---------------------------------------------------------------------------------------------------- program-level records
@dataclass(frozen=True)
class Variable:
    vid: str                     # S_k for a symbol, t_k for a temporary
    kind: str                    # "symbol" | "temp"
    name: str                    # display spelling (a symbol's source name, else its id)

    @property
    def label(self) -> str:
        return f"{self.name} ({self.vid})" if self.kind == "symbol" and self.name != self.vid else self.vid


@dataclass(frozen=True)
class Definition:
    did: str                     # D1, D2 ... in instruction order
    var: str
    instr: int
    block: str


@dataclass(frozen=True)
class Use:
    uid: str                     # U1, U2 ... in instruction order
    var: str
    instr: int
    block: str


@dataclass(frozen=True)
class AnalysisPolicy:
    """What a (deliberately) faulty analyzer does differently. The default policy is the faithful analysis; every other field is a bug a learner can find and repair."""
    direction: str | None = None                   # a WRONG propagation direction
    merge: str | None = None                       # INTERSECTION where a may-analysis needs UNION
    boundary: str | None = None                    # a WRONG boundary (EMPTY / ALL / OBSERVABLE)
    drop_kill: tuple[str, ...] = ()                # blocks whose KILL set is ignored ("*" = every block)
    extra_kill: tuple[str, ...] = ()               # blocks that kill everything they could
    drop_gen: tuple[str, ...] = ()
    drop_use: tuple[str, ...] = ()
    drop_def: tuple[str, ...] = ()
    skip_enqueue: tuple[str, ...] = ()             # blocks whose change never re-enqueues their dependents ("*" = every block)
    missed_edges: tuple[tuple[str, str], ...] = ()  # edges the merge ignores
    stop_after: int | None = None                  # stop after N block processings and CLAIM convergence
    safety_limit: int | None = None                # an honest defensive bound (reported as SAFETY LIMIT)

    @property
    def faithful(self) -> bool:
        return self == AnalysisPolicy()

    def faults(self) -> tuple[str, ...]:
        out = []
        for name in ("direction", "merge", "boundary", "drop_kill", "extra_kill", "drop_gen", "drop_use", "drop_def", "skip_enqueue", "missed_edges", "stop_after"):
            if getattr(self, name) not in (None, ()):
                out.append(name)
        return tuple(out)


@dataclass(frozen=True)
class StepRecord:
    n: int                                          # 1-based step (one block processing)
    block: str
    incoming: frozenset[str]                        # the recomputed incoming fact (traversal side)
    outgoing: frozenset[str]                        # the recomputed outgoing fact
    prev_outgoing: frozenset[str]
    changed: bool
    enqueued: tuple[str, ...]
    pending_after: tuple[str, ...]
    reason: str                                     # why this block was on the worklist (the enqueue evidence)
    wave: int                                       # 0 = initial worklist, k = enqueued by a block of wave k - 1


@dataclass(frozen=True)
class AnalysisResult:
    kind: str
    direction: str
    merge: str
    boundary: str
    vars: str
    program_fp: str
    cfg_fp: str
    analysis_fp: str
    version: str
    block_in: tuple[tuple[str, frozenset[str]], ...]
    block_out: tuple[tuple[str, frozenset[str]], ...]
    before: tuple[frozenset[str], ...]
    after: tuple[frozenset[str], ...]
    steps: tuple[StepRecord, ...]
    step_count: int
    history_truncated: bool
    status: str
    policy: AnalysisPolicy
    unreachable: tuple[str, ...]
    order: tuple[str, ...]                          # the traversal order used

    def IN(self, b: str) -> frozenset[str]:
        return dict(self.block_in)[b]

    def OUT(self, b: str) -> frozenset[str]:
        return dict(self.block_out)[b]

    @property
    def converged(self) -> bool:
        return self.status == CONVERGED

    def facts(self) -> dict[tuple[str, str], frozenset[str]]:
        out = {(b, "IN"): f for b, f in self.block_in}
        out.update({(b, "OUT"): f for b, f in self.block_out})
        return out

    def digest(self) -> str:
        import hashlib
        text = "|".join(f"{b}:{'IN' if k == 0 else 'OUT'}:{','.join(sorted(f))}" for k, rows in ((0, self.block_in), (1, self.block_out)) for b, f in rows)
        return hashlib.sha1((self.kind + "|" + text).encode("utf-8")).hexdigest()[:12]


@dataclass(frozen=True)
class Validation:
    valid: bool
    issues: tuple[tuple[str, str], ...]             # (code, message)

    def codes(self) -> tuple[str, ...]:
        return tuple(c for c, _ in self.issues)


@dataclass(frozen=True)
class Explanation:
    fact: str
    location: str
    present: bool
    lines: tuple[str, ...]
    chain: tuple[tuple[str, str], ...]              # (location, how the fact got there), origin last
    introduced_at: int | None


@dataclass(frozen=True)
class Divergence:
    block: str
    side: str                                       # "IN" | "OUT"
    missing: frozenset[str]                         # in the correct result, absent from the submitted one
    extra: frozenset[str]                           # in the submitted one, absent from the correct result
    index: int                                      # position in the traversal order (0 = first place the two can differ)
