"""Basic blocks and the control-flow graph (CFG) of a ForgeIR unit.

Here "CFG" means control-FLOW graph: which block execution can reach next. (It is unrelated to the parser's context-free
grammars from Arcs 3-5.)

  * LEADERS (canonical): the first instruction; every LABEL; every instruction that follows a JUMP or CJUMP.
  * A BASIC BLOCK runs from one leader up to (not including) the next: straight-line code entered only at its first
    instruction. A block ends either in a terminator (JUMP / CJUMP), by falling into the next block, or by leaving the unit.
  * EDGES come only from terminators and fall-through: JUMP -> one `jump` edge; CJUMP -> a `true` and a `false` edge;
    any other block end -> a `fall` edge into the next block.
  * Reachability is computed from the actual edges starting at the entry block.

`build_blocks` accepts an optional set of learner-chosen leaders so the learner's own partition can be derived and judged;
with no argument it uses the canonical leaders. Everything is derived from the instructions - nothing is drawn by hand.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc9_ir_model as ir

FALL, JUMP_EDGE, TRUE_EDGE, FALSE_EDGE = "fall", "jump", "true", "false"
EDGE_KINDS = (FALL, JUMP_EDGE, TRUE_EDGE, FALSE_EDGE)


@dataclass(frozen=True)
class Block:
    id: str
    start: int                     # first instruction index
    end: int                       # one past the last instruction index
    reasons: tuple[str, ...] = ()  # why the first instruction is a leader

    @property
    def indices(self) -> range:
        return range(self.start, self.end)


@dataclass(frozen=True)
class Edge:
    src: str
    dst: str
    kind: str

    def text(self) -> str:
        return f"{self.src} -[{self.kind}]-> {self.dst}"


@dataclass(frozen=True)
class CFG:
    blocks: tuple[Block, ...]
    edges: tuple[Edge, ...]
    entry: str | None
    block_of: tuple[str, ...]                          # instruction index -> block id
    reachable: frozenset[str]
    unresolved: tuple[tuple[str, str], ...] = ()       # (block id, label) jump targets that name no block

    def block(self, bid: str) -> Block | None:
        return next((b for b in self.blocks if b.id == bid), None)

    def successors(self, bid: str) -> tuple[Edge, ...]:
        return tuple(e for e in self.edges if e.src == bid)

    def predecessors(self, bid: str) -> tuple[Edge, ...]:
        return tuple(e for e in self.edges if e.dst == bid)

    def edge_set(self) -> frozenset[tuple[str, str, str]]:
        return frozenset((e.src, e.dst, e.kind) for e in self.edges)

    @property
    def unreachable(self) -> tuple[str, ...]:
        return tuple(b.id for b in self.blocks if b.id not in self.reachable)


def find_leaders(unit: ir.IRUnit) -> dict[int, tuple[str, ...]]:
    """instruction index -> reasons it is a leader (canonical definition)."""
    out: dict[int, list[str]] = {}
    ins = unit.instructions
    if ins:
        out.setdefault(0, []).append("first instruction")
    for n, i in enumerate(ins):
        if i.kind == ir.LABEL:
            out.setdefault(n, []).append("label")
        if i.kind in ir.TERMINATORS and n + 1 < len(ins):
            out.setdefault(n + 1, []).append("follows a jump" if i.kind == ir.JUMP else "follows a branch")
    return {k: tuple(v) for k, v in sorted(out.items())}


def build_blocks(unit: ir.IRUnit, leaders: dict[int, tuple[str, ...]] | set[int] | frozenset[int] | None = None) -> tuple[Block, ...]:
    ins = unit.instructions
    if not ins:
        return ()
    if leaders is None:
        leaders = find_leaders(unit)
    reasons = leaders if isinstance(leaders, dict) else {k: () for k in leaders}
    starts = sorted({0} | {k for k in reasons if 0 <= k < len(ins)})
    blocks = []
    for n, s in enumerate(starts):
        e = starts[n + 1] if n + 1 < len(starts) else len(ins)
        blocks.append(Block(f"B{n}", s, e, tuple(reasons.get(s, ()))))
    return tuple(blocks)


def build_cfg(unit: ir.IRUnit, blocks: tuple[Block, ...] | None = None) -> CFG:
    blocks = build_blocks(unit) if blocks is None else blocks
    ins = unit.instructions
    block_of: list[str] = [""] * len(ins)
    for b in blocks:
        for i in b.indices:
            block_of[i] = b.id
    label_block: dict[str, str] = {}
    for n, i in enumerate(ins):
        if i.kind == ir.LABEL and isinstance(i.a, ir.Lab):
            label_block.setdefault(i.a.name, block_of[n])
    edges: list[Edge] = []
    unresolved: list[tuple[str, str]] = []
    for bi, b in enumerate(blocks):
        last = ins[b.end - 1] if b.end > b.start else None
        nxt = blocks[bi + 1].id if bi + 1 < len(blocks) else None

        def to(label_operand, kind):
            name = getattr(label_operand, "name", None)
            if name in label_block:
                edges.append(Edge(b.id, label_block[name], kind))
            else:
                unresolved.append((b.id, str(name)))

        if last is not None and last.kind == ir.JUMP:
            to(last.a, JUMP_EDGE)
        elif last is not None and last.kind == ir.CJUMP:
            to(last.b, TRUE_EDGE)
            to(last.c, FALSE_EDGE)
        elif nxt is not None:
            edges.append(Edge(b.id, nxt, FALL))
    entry = blocks[0].id if blocks else None
    reach: set[str] = set()
    if entry is not None:
        stack = [entry]
        while stack:
            x = stack.pop()
            if x in reach:
                continue
            reach.add(x)
            stack += [e.dst for e in edges if e.src == x]
    return CFG(tuple(blocks), tuple(edges), entry, tuple(block_of), frozenset(reach), tuple(unresolved))


@dataclass(frozen=True)
class CFGIssue:
    code: str
    message: str
    block: str | None = None


def check_cfg(cfg: CFG, unit: ir.IRUnit) -> list[CFGIssue]:
    """Explicit CFG invariants. `cfg` may come from a learner's partition or edges; every violation is reported."""
    issues: list[CFGIssue] = []
    ins = unit.instructions
    n = len(ins)
    covered = [0] * n
    for b in cfg.blocks:
        if not (0 <= b.start < b.end <= n):
            issues.append(CFGIssue("BLOCK_RANGE", f"{b.id} covers an invalid instruction range", b.id))
            continue
        for i in b.indices:
            covered[i] += 1
    if any(c == 0 for c in covered):
        issues.append(CFGIssue("UNCOVERED_INSTRUCTION", "an instruction belongs to no block"))
    if any(c > 1 for c in covered):
        issues.append(CFGIssue("OVERLAPPING_BLOCKS", "an instruction belongs to more than one block"))
    if n and (cfg.entry is None or cfg.block_of[0] != cfg.entry):
        issues.append(CFGIssue("NO_ENTRY", "the entry block must contain the first instruction"))
    if [b.start for b in cfg.blocks] != sorted(b.start for b in cfg.blocks):
        issues.append(CFGIssue("BLOCK_ORDER", "blocks are not in instruction order"))
    for b in cfg.blocks:
        if not (0 <= b.start < b.end <= n):
            continue                                   # already reported as BLOCK_RANGE
        for i in b.indices:
            k = ins[i].kind
            if k in ir.TERMINATORS and i != b.end - 1:
                issues.append(CFGIssue("TERMINATOR_NOT_LAST", f"{b.id} continues after a jump or branch at instruction {i}", b.id))
            if k == ir.LABEL and i != b.start:
                issues.append(CFGIssue("LABEL_MID_BLOCK", f"{b.id} contains a label in the middle (instruction {i}): execution can enter there", b.id))
    for bid, lab in cfg.unresolved:
        issues.append(CFGIssue("UNRESOLVED_TARGET", f"{bid} jumps to {lab}, which no block starts with", bid))
    # successor relationships must agree with the terminators (recomputed here from the instructions alone)
    if not any(i.code in ("BLOCK_RANGE", "UNCOVERED_INSTRUCTION", "OVERLAPPING_BLOCKS") for i in issues):
        expected = build_cfg(unit, cfg.blocks).edge_set()
        have = cfg.edge_set()
        for e in sorted(have - expected):
            issues.append(CFGIssue("UNJUSTIFIED_EDGE", f"edge {e[0]} -[{e[2]}]-> {e[1]} is not justified by the terminator of {e[0]}", e[0]))
        for e in sorted(expected - have):
            issues.append(CFGIssue("MISSING_EDGE", f"the terminator of {e[0]} sends control to {e[1]} ({e[2]}) but the graph has no such edge", e[0]))
    ids = {b.id for b in cfg.blocks}
    for e in cfg.edges:
        if e.src not in ids or e.dst not in ids:
            issues.append(CFGIssue("DANGLING_EDGE", f"edge {e.text()} names a block that does not exist", e.src))
    return issues


def edges_from_terminators(unit: ir.IRUnit, blocks: tuple[Block, ...] | None = None) -> frozenset[tuple[str, str, str]]:
    return build_cfg(unit, blocks).edge_set()
