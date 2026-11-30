"""Arc 11's single analysis entry point (the one function missions, visuals and the Sandbox call).

    ExecutionProgram --(machine.run)--> RunResult --(paths)--> executed path / edges
                                            \\--(compare)--> behavior, replay check, source-level comparison

`analyze_program(program, policy)` judges any ExecutionProgram (the canonical one for a source, or a learner's edited one); `analyze(source, smap, policy)` builds the
program through Arc 9 + Arc 10 first. Results are pure and cached by (program, policy): a changed instruction or storage binding can never return a stale result.

The VERIFICATION LADDER is explicit and cumulative:
    PROGRAM_BOUND -> EXECUTION_HALTED -> REPLAY_DETERMINISTIC -> BEHAVIOR_RECONCILED
`execution_ready` is NOT computed here: it is what the Forge records only after the capstone review has verified a learner's own work.

FRESHNESS of a recorded execution is explicit: CURRENT, STALE (the source or the IR changed), REQUIRES REBUILD (only the storage binding changed),
REQUIRES REPLAY (only the execution policy changed or the recorded trace no longer reproduces), UNVERIFIED (nothing recorded).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import lru_cache

from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_compare as C
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_paths as PA
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction.cc_arc11_model import (FAULTED, HALTED, MACHINE_VERSION, SEMANTICS_VERSION, STEP_LIMIT_REACHED, ExecutionPolicy, ExecutionProgram)

LADDER = ("PROGRAM_BOUND", "EXECUTION_HALTED", "REPLAY_DETERMINISTIC", "BEHAVIOR_RECONCILED")
CURRENT, STALE, REQUIRES_REBUILD, REQUIRES_REPLAY, UNVERIFIED = "CURRENT", "STALE", "REQUIRES REBUILD", "REQUIRES REPLAY", "UNVERIFIED"
STATUS_NOT_BOUND, STATUS_FAULTED, STATUS_LIMIT, STATUS_MISMATCH, STATUS_NONDETERMINISTIC = "PROGRAM_NOT_BOUND", "EXECUTION_FAULTED", "STEP_LIMIT_REACHED", "BEHAVIOR_MISMATCH", "NONDETERMINISTIC"


@dataclass(frozen=True)
class ExecutionAnalysis:
    program: ExecutionProgram
    policy: ExecutionPolicy
    run: M.RunResult
    replay_equal: bool
    cfg: cfgm.CFG
    paths: PA.PathView
    behavior: C.Behavior
    source: C.SourceComparison
    ladder: tuple[tuple[str, bool], ...]
    status: str
    fingerprint: str
    trace_fingerprint: str

    def climbed(self) -> int:
        n = 0
        for _, ok in self.ladder:
            if not ok:
                break
            n += 1
        return n


def _bound(program: ExecutionProgram) -> bool:
    touched = {o.sid for i in program.instructions for o in i.symbols_touched() if isinstance(o, ir.Sym)}
    cells = dict(program.symbol_cells)
    return touched <= set(cells)


def execution_fingerprint(program: ExecutionProgram, policy: ExecutionPolicy) -> str:
    fp = PR.fingerprints(program)
    h = hashlib.sha1("|".join([MACHINE_VERSION, SEMANTICS_VERSION, fp["source"], fp["ir"], fp["storage"], str(policy.max_steps)]).encode("utf-8"))
    return h.hexdigest()[:12]


def trace_fingerprint(run: M.RunResult) -> str:
    return hashlib.sha1(repr((C.trace_signature(run), run.final.status)).encode("utf-8")).hexdigest()[:12]


@lru_cache(maxsize=512)
def analyze_program(program: ExecutionProgram, policy: ExecutionPolicy = M.DEFAULT_POLICY) -> ExecutionAnalysis:
    run = M.execute(program, policy)
    again = M.replay(program, policy)
    replay_equal = C.compare_runs(run, again).trace_equal
    cfg = PA.cfg_of(program)
    src = C.compare_with_source(program, run)
    ladder_raw = [("PROGRAM_BOUND", _bound(program)), ("EXECUTION_HALTED", run.status == HALTED), ("REPLAY_DETERMINISTIC", replay_equal),
                  ("BEHAVIOR_RECONCILED", (src.match if src.comparable else True))]
    cum, ok = [], True
    for name, v in ladder_raw:
        ok = ok and v
        cum.append((name, ok))
    if not _bound(program):
        status = STATUS_NOT_BOUND
    elif run.status == FAULTED:
        status = STATUS_FAULTED
    elif run.status == STEP_LIMIT_REACHED:
        status = STATUS_LIMIT
    elif not replay_equal:
        status = STATUS_NONDETERMINISTIC
    elif src.comparable and not src.match:
        status = STATUS_MISMATCH
    else:
        status = [n for n, v in cum if v][-1]
    return ExecutionAnalysis(program, policy, run, replay_equal, cfg, PA.path_view(run, cfg), C.behavior(run), src, tuple(cum), status, execution_fingerprint(program, policy), trace_fingerprint(run))


def analyze(source: str, smap=None, policy: ExecutionPolicy = M.DEFAULT_POLICY) -> ExecutionAnalysis | None:
    p = PR.prepare(source, smap)
    return analyze_program(p.program, policy) if p.ready else None


def recorded_of(analysis: ExecutionAnalysis) -> dict:
    """What a verification records: the three artifact fingerprints, the policy and the trace fingerprint."""
    fp = PR.fingerprints(analysis.program)
    return {**fp, "policy": analysis.policy.max_steps, "trace": analysis.trace_fingerprint}


def freshness(analysis: ExecutionAnalysis, recorded: dict | None) -> str:
    if not recorded:
        return UNVERIFIED
    fp = PR.fingerprints(analysis.program)
    if recorded.get("source") != fp["source"] or recorded.get("ir") != fp["ir"]:
        return STALE
    if recorded.get("storage") != fp["storage"]:
        return REQUIRES_REBUILD
    if recorded.get("policy") != analysis.policy.max_steps or recorded.get("trace") != analysis.trace_fingerprint:
        return REQUIRES_REPLAY
    return CURRENT


def compact_summary(a: ExecutionAnalysis) -> dict:
    """What persistence may store: statuses, counts and fingerprints - never the trace, the states or widget state."""
    return {"status": a.status, "run_status": a.run.status, "steps": a.run.final.step_count, "output": list(a.run.output), "fingerprint": a.fingerprint, "trace": a.trace_fingerprint,
            "replay_deterministic": a.replay_equal, "reconciled": bool(a.source.comparable and a.source.match), "ladder": a.climbed()}
