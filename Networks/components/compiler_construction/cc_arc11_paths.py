"""The static CFG versus the executed path.

The CFG (Arc 9) lists every control transfer that COULD happen. The trace lists the transfers that DID happen. This module derives the executed blocks and
executed edges from the machine's real trace events: nothing here is typed in, and an unexecuted edge is never reported as executed.

An executed edge is recorded when a trace event moves the pc into a different block, or back to the start of a block already entered (a back edge). Its kind comes
from the event itself: CJUMP -> `true` / `false` (the branch the machine actually took), JUMP -> `jump`, anything else -> `fall`.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction.cc_arc11_machine import RunResult
from components.compiler_construction.cc_arc11_model import ExecutionProgram


def cfg_of(program: ExecutionProgram) -> cfgm.CFG:
    return cfgm.build_cfg(ir.IRUnit(tuple(program.instructions)))


def block_at(cfg: cfgm.CFG, pc: int) -> str | None:
    return cfg.block_of[pc] if 0 <= pc < len(cfg.block_of) else None


def executed_edges(run: RunResult, cfg: cfgm.CFG) -> tuple[tuple[str, str, str], ...]:
    """The CFG edges the run actually traversed, in order (an edge traversed twice appears twice)."""
    out = []
    for e in run.events:
        if e.fault is not None or e.instruction is None:
            continue
        src, dst = block_at(cfg, e.pc_before), block_at(cfg, e.pc_after)
        if src is None or dst is None:
            continue
        if src != dst or e.pc_after <= e.pc_before:
            if e.kind == ir.CJUMP and e.branch is not None:
                kind = cfgm.TRUE_EDGE if e.branch.value else cfgm.FALSE_EDGE
            elif e.kind == ir.JUMP:
                kind = cfgm.JUMP_EDGE
            else:
                kind = cfgm.FALL
            out.append((src, dst, kind))
    return tuple(out)


def executed_edge_set(run: RunResult, cfg: cfgm.CFG) -> frozenset[tuple[str, str, str]]:
    return frozenset(executed_edges(run, cfg))


def unexecuted_edges(run: RunResult, cfg: cfgm.CFG) -> tuple[tuple[str, str, str], ...]:
    done = executed_edge_set(run, cfg)
    return tuple(sorted(e for e in cfg.edge_set() if e not in done))


def executed_blocks(run: RunResult, cfg: cfgm.CFG) -> tuple[str, ...]:
    """The blocks visited, in order of first entry (a block entered again is not repeated here; see block_path for the full sequence)."""
    seen: list[str] = []
    for e in run.events:
        b = block_at(cfg, e.pc_before)
        if b is not None and b not in seen:
            seen.append(b)
    return tuple(seen)


def block_path(run: RunResult, cfg: cfgm.CFG) -> tuple[str, ...]:
    """The block of every executed step with consecutive repeats collapsed (a loop shows the block sequence repeating)."""
    out: list[str] = []
    for e in run.events:
        b = block_at(cfg, e.pc_before)
        if b is not None and (not out or out[-1] != b):
            out.append(b)
    return tuple(out)


def unexecuted_blocks(run: RunResult, cfg: cfgm.CFG) -> tuple[str, ...]:
    seen = set(executed_blocks(run, cfg))
    return tuple(b.id for b in cfg.blocks if b.id not in seen)


def join_blocks(cfg: cfgm.CFG) -> tuple[str, ...]:
    """Blocks with more than one predecessor (where separate paths meet again)."""
    return tuple(b.id for b in cfg.blocks if len(cfg.predecessors(b.id)) > 1)


def path_fingerprint(run: RunResult) -> str:
    """A short identifier of the executed pc sequence: equal fingerprints mean the same path."""
    return hashlib.sha1(",".join(str(p) for p in run.path).encode("utf-8")).hexdigest()[:8]


@dataclass(frozen=True)
class PathView:
    possible: tuple[tuple[str, str, str], ...]
    executed: tuple[tuple[str, str, str], ...]
    unexecuted: tuple[tuple[str, str, str], ...]
    blocks_executed: tuple[str, ...]
    blocks_unexecuted: tuple[str, ...]
    joins: tuple[str, ...]
    fingerprint: str


def path_view(run: RunResult, cfg: cfgm.CFG) -> PathView:
    return PathView(tuple(sorted(cfg.edge_set())), executed_edges(run, cfg), unexecuted_edges(run, cfg), executed_blocks(run, cfg), unexecuted_blocks(run, cfg), join_blocks(cfg), path_fingerprint(run))
