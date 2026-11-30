"""Mission 9.6 "From Instructions to Flow": basic blocks and the control-flow graph.

"An instruction sequence tells us what each step does. A CFG tells us where execution can go next."

Stage modes (config["mode"]):

    identify_blocks    9.6.1    find_leaders       9.6.2    partition_stream   9.6.3
    identify_terminators 9.6.4  fall_through_edge  9.6.5    conditional_edges  9.6.6
    diamond_cfg        9.6.7    trace_path         9.6.8    unreachable_block  9.6.9
    cyclic_example     9.6.10   repair_cfg         9.6.11   verify_cfg         9.6.12

CFG here means control-FLOW graph: which block can run next. It is unrelated to the parser's context-free grammars.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_interpreter as interp
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_ir_visuals as V
from components.compiler_construction import cc_arc9_mission_kit as mk
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_ui as ui

NAMESPACE = "cc_arc9_m6"
TRANSFER_NOTE = "Transfer example: this cyclic CFG is an abstract IR example, NOT a ForgeLang V1 feature. ForgeLang V1 has no loops and Arc 9 adds none."


def _edges_truth(unit: ir.IRUnit) -> frozenset:
    return cfgm.build_cfg(unit).edge_set()


def identify_blocks(ctx: mk.Ctx) -> None:
    ctx.header("🧱", "Identify Basic Blocks", "A basic block is straight-line code: it is entered only at its first instruction and runs on until control can go somewhere else. Count them in real IR.")
    a, b, c = ctx.prog("if_only"), ctx.prog("if_else"), P.analyze_unit(F.ir_example("straight"))
    ui.show_ir(a.unit, "IR of the `if` without `else`")
    ui.show_ir(b.unit, "IR of the `if / else`")
    ui.show_ir(c.unit, "A straight-line abstract IR")
    items = [ui.Item("How many basic blocks does the `if` without `else` form?", mk.numeric_options(len(a.cfg.blocks)), str(len(a.cfg.blocks)), "A new block starts at the beginning, at every label, and after every jump or branch."),
             ui.Item("How many basic blocks does the `if / else` form?", mk.numeric_options(len(b.cfg.blocks)), str(len(b.cfg.blocks)), "Count the places a block must start: the beginning, each label, and after each jump or branch."),
             ui.Item("How many basic blocks does straight-line code form?", mk.numeric_options(len(c.cfg.blocks)), str(len(c.cfg.blocks)), "With no labels and no jumps nothing interrupts the flow.")]
    solved = ui.choice_task(ctx.inst, "count", items)
    ctx.complete_if(solved, "Counted the basic blocks of real IR.")


def find_leaders(ctx: mk.Ctx) -> None:
    ctx.header("🚩", "Find the Leaders", "A LEADER is the first instruction of a block: the first instruction, every label, and the instruction after every jump or branch. Choose them for the IR below; the blocks YOUR choice produces are derived and checked.")
    p = ctx.prog("if_only")
    ui.show_source(p.source)
    solved = ui.leaders_task(ctx.inst, "lead", p.unit, frozenset(cfgm.find_leaders(p.unit)))
    ctx.complete_if(solved, "Chose exactly the leaders.")


def partition_stream(ctx: mk.Ctx) -> None:
    ctx.header("✂️", "Partition the Instruction Stream", "Assign instructions of the `if / else` IR to their basic blocks.")
    p = ctx.prog("if_else")
    ui.show_ir(p.unit, "ForgeIR")
    blocks = tuple(b.id for b in p.cfg.blocks)
    picks = [5, 6, 9, 10, 12, 13]
    items = [ui.Item(f"Instruction {n} `{p.unit.instructions[n].text()}` belongs to:", blocks, p.cfg.block_of[n], "A block begins at each leader and runs up to the next one: find the last leader at or before this instruction.") for n in picks]
    solved = ui.choice_task(ctx.inst, "part", items)
    ctx.complete_if(solved, "Partitioned the instruction stream into blocks.")
    mk.explore(ctx, "the basic block builder", V.basic_block_builder, p)


def identify_terminators(ctx: mk.Ctx) -> None:
    ctx.header("🏁", "Identify Terminators", "How a block ENDS decides where control can go next. Classify how each block of the `if / else` IR ends.")
    p = ctx.prog("if_else")
    ui.show_ir(p.unit, "ForgeIR")
    opts = ("a conditional branch", "an unconditional jump", "falling into the next block", "leaving the unit")
    items = []
    for b in p.cfg.blocks:
        last = p.unit.instructions[b.end - 1]
        truth = opts[0] if last.kind == ir.CJUMP else opts[1] if last.kind == ir.JUMP else opts[2] if any(e.src == b.id for e in p.cfg.edges) else opts[3]
        items.append(ui.Item(f"{b.id} (instructions {b.start}–{b.end - 1}) ends by:", opts, truth, "Look at the last instruction of the block: a CJUMP branches, a JUMP jumps; otherwise control runs into the next block, or leaves the unit if there is none."))
    solved = ui.choice_task(ctx.inst, "term", items)
    ctx.complete_if(solved, "Classified how each block ends.")


def _edges_stage(ctx: mk.Ctx, unit: ir.IRUnit, name: str, *, initial: tuple = ()) -> bool:
    cfg = cfgm.build_cfg(unit)
    return ui.cfg_edges_task(ctx.inst, name, [b.id for b in cfg.blocks], cfg.edge_set(), initial=initial, unit=unit, blocks=cfg.blocks)


def fall_through_edge(ctx: mk.Ctx) -> None:
    ctx.header("⬇️", "Build a Fall-Through Edge", "When a block does not end in a jump, control simply runs into the next block. Build the CFG of this small IR (abstract example).")
    unit = F.ir_example("fall")
    ui.show_ir(unit, "ForgeIR (abstract example)")
    cfg = cfgm.build_cfg(unit)
    st.code(chr(10).join(f"{b.id}: instructions {b.start}–{b.end - 1}" for b in cfg.blocks), language=None)
    solved = _edges_stage(ctx, unit, "edges")
    ctx.complete_if(solved, "Built a fall-through edge.")


def conditional_edges(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "Build Conditional Edges", "A conditional branch gives its block TWO successors: where control goes when the condition is true, and where it goes when false. Build the CFG of the `if` without `else`.")
    p = ctx.prog("if_only")
    ui.show_ir(p.unit, "ForgeIR")
    st.code(chr(10).join(f"{b.id}: instructions {b.start}–{b.end - 1}" for b in p.cfg.blocks), language=None)
    solved = _edges_stage(ctx, p.unit, "edges")
    ctx.complete_if(solved, "Built the edges of a conditional.")


def diamond_cfg(ctx: mk.Ctx) -> None:
    ctx.header("💎", "Build the Diamond CFG", "An `if / else` makes a diamond: a branch, two regions, and a join. Build its CFG and connect it to the labels.")
    p = ctx.prog("if_else")
    ui.show_ir(p.unit, "ForgeIR")
    st.code(chr(10).join(f"{b.id}: instructions {b.start}–{b.end - 1}" for b in p.cfg.blocks), language=None)
    solved = _edges_stage(ctx, p.unit, "edges")
    ctx.complete_if(solved, "Built the diamond CFG.")
    mk.explore(ctx, "the CFG explorer", V.cfg_explorer, p)


def trace_path(ctx: mk.Ctx) -> None:
    ctx.header("🚶", "Trace One Possible Path", "With `x = 5`, which blocks does execution actually visit, in order? Choose only the blocks that run.")
    p = ctx.prog("if_else")
    ui.show_ir(p.unit, "ForgeIR")
    path = []
    for s in p.execution.steps:
        if not path or path[-1] != s.block:
            path.append(s.block)
    items = [(b.id, f"{b.id} (instructions {b.start}–{b.end - 1})") for b in p.cfg.blocks]
    solved = ui.arrange_task(ctx.inst, "path", items, path)
    ctx.complete_if(solved, "Traced the path execution takes through the CFG.")


def unreachable_block(ctx: mk.Ctx) -> None:
    ctx.header("🚫", "Identify an Unreachable Block", "Reachability is computed from the actual edges, starting at the entry. Find the block no path reaches.")
    unit = F.ir_example("unreachable")
    a = P.analyze_unit(unit)
    ui.show_ir(unit, "ForgeIR (abstract example)")
    st.code(chr(10).join(f"{b.id}: instructions {b.start}–{b.end - 1}" for b in a.cfg.blocks), language=None)
    ids = tuple(b.id for b in a.cfg.blocks)
    items = [ui.Item("Which block is UNREACHABLE?", ids, a.cfg.unreachable[0], "Follow the edges from the entry block: a block no path reaches is unreachable."),
             ui.Item("Why can no path reach it?", ("the jump before it always skips it and nothing else targets its label", "it contains no instructions", "it ends in a jump"), "the jump before it always skips it and nothing else targets its label",
                     "Reachability depends on edges into the block, not on what is inside it."),
             ui.Item("Does the validator call this IR invalid?", ("Yes", "No - an unreachable block is reported, not malformed"), "No - an unreachable block is reported, not malformed" if a.report.valid else "Yes",
                     "Nothing about the instructions or the graph is broken: the block simply never runs.")]
    solved = ui.choice_task(ctx.inst, "unr", items)
    ctx.complete_if(solved, "Identified an unreachable block from the edges.")


def cyclic_example(ctx: mk.Ctx) -> None:
    ctx.header("🔁", "A CFG With a Cycle (Transfer Example)", TRANSFER_NOTE)
    unit = F.ir_example("cycle")
    a = P.analyze_unit(unit)
    st.warning(TRANSFER_NOTE)
    ui.show_ir(unit, "ForgeIR (abstract example)")
    has_cycle = any(b.id in _descendants(a.cfg, b.id) for b in a.cfg.blocks)
    items = [ui.PItem("Does this CFG contain a cycle?", ("Yes", "No"), "Yes" if has_cycle else "No"),
             ui.PItem("What does the bounded interpreter report when it runs this IR?", (interp.HALTED, interp.ERROR, interp.LIMIT_REACHED), a.execution.status),
             ui.PItem("Is this a ForgeLang V1 program?", ("Yes", "No - ForgeLang V1 has no loops"), "No - ForgeLang V1 has no loops")]
    solved = ui.prediction_task(ctx.inst, "cyc", items, reveal=lambda: st.caption(f"Execution stopped after {len(a.execution.steps)} steps because ForgeIR execution is bounded."))
    ctx.complete_if(solved, "Saw a cyclic CFG and why execution is bounded.")


def _descendants(cfg: cfgm.CFG, bid: str) -> set[str]:
    seen, stack = set(), [e.dst for e in cfg.edges if e.src == bid]
    while stack:
        x = stack.pop()
        if x not in seen:
            seen.add(x)
            stack += [e.dst for e in cfg.edges if e.src == x]
    return seen


def repair_cfg(ctx: mk.Ctx) -> None:
    ctx.header("🩹", "Repair a Broken CFG", "This draft CFG of the `if / else` was built by someone else. Some edge is not justified by any terminator, and some justified edge is missing. Repair the draft (✕ removes an edge).")
    p = ctx.prog("if_else")
    truth = sorted(p.cfg.edge_set())
    fake = ("B0", "B3", cfgm.JUMP_EDGE)
    draft = tuple(e for e in truth if e != ("B2", "B3", cfgm.FALL)) + (fake,)
    ui.show_ir(p.unit, "ForgeIR")
    cfg = cfgm.build_cfg(p.unit)
    bad = cfgm.check_cfg(cfgm.CFG(cfg.blocks, tuple(cfgm.Edge(*e) for e in sorted(draft)), cfg.entry, cfg.block_of, cfg.reachable, ()), p.unit)
    st.markdown("**Invariant report on the draft**")
    for i in bad[:3]:
        st.caption(f"[{i.code}] {i.message}")
    solved = ui.cfg_edges_task(ctx.inst, "fix", [b.id for b in p.cfg.blocks], p.cfg.edge_set(), initial=draft, unit=p.unit, blocks=p.cfg.blocks, check_label="Re-check the repaired CFG")
    ctx.complete_if(solved, "Repaired the CFG until every edge is justified and none is missing.")
    _file_cfg_incident(ctx, draft, p)
    mk.save_to_forge(ctx)


def _file_cfg_incident(ctx: mk.Ctx, draft: tuple, p: P.IRProgram) -> None:
    """Optional keyed incident whose evidence is the learner's OWN repaired edge set (only after the repair was verified)."""
    from components.compiler_construction import cc_forge_state as forge
    s = ui.state(ctx.inst).get("fix", {})
    if not s.get("solved"):
        return
    final = sorted(tuple(e) for e in s["edges"])
    if st.button(mk.INCIDENT_LABEL, key=ctx.key("incident")):
        forge.record_incident_keyed(
            "cc9_cfg_edges", "Unjustified and Missing CFG Edges", initial_assumption="A CFG edge can be drawn wherever control might plausibly go.",
            observed_evidence=f"Draft edges {sorted(draft)}; the invariant report flagged an unjustified edge and a missing edge in `if / else`.",
            diagnosis=f"Every edge must be justified by how its source block ends, and every justified edge must be present. Repaired edges: {final}.",
            learning_takeaway="Derive edges from terminators only: a block's successors are determined by how it ends.",
            details={"category": "CFG_ERROR", "stage": ctx.mission, "source": p.source, "draft_edges": [list(e) for e in sorted(draft)], "repaired_edges": [list(e) for e in final], "verified": True})
        ui.state(ctx.inst)["incident_filed"] = True
    if ui.state(ctx.inst).get("incident_filed") or forge.incident_id_for_key("cc9_cfg_edges") is not None:
        st.caption("✓ Incident filed (CFG_ERROR) - it is in the canonical Incident Log.")


def verify_cfg(ctx: mk.Ctx) -> None:
    ctx.header("✅", "Verify the CFG Invariants", "Decide which statements hold for the CFG of the `if / else` IR.")
    p = ctx.prog("if_else")
    cfg, u = p.cfg, p.unit
    covered = sorted(i for b in cfg.blocks for i in b.indices) == list(range(len(u)))
    every_jump = all(u.instructions[b.end - 1].kind in ir.TERMINATORS for b in cfg.blocks)
    targets_ok = all(lab.name in u.label_positions() and cfg.block_of[u.label_positions()[lab.name]] and u.label_positions()[lab.name] in [bb.start for bb in cfg.blocks] for i in u.instructions for lab in i.labels_referenced())
    two_out = all(len(cfg.successors(b.id)) == 2 for b in cfg.blocks if u.instructions[b.end - 1].kind == ir.CJUMP)
    all_reach = not cfg.unreachable
    mid_label = any(u.instructions[k].kind == ir.LABEL for b in cfg.blocks for k in list(b.indices)[1:])
    stmts = [("Every instruction belongs to exactly one block", covered), ("Every block ends in a jump", every_jump), ("Every jump target is the first instruction of a block", targets_ok),
             ("A block that ends in a conditional branch has exactly two outgoing edges", two_out), ("Every block is reachable from the entry", all_reach),
             ("A label may appear in the middle of a block", mid_label), ("A block's successors are determined by how it ends", True)]
    st.code(chr(10).join(f"{b.id}: {b.start}–{b.end - 1}   successors: {', '.join(f'{e.dst}({e.kind})' for e in cfg.successors(b.id)) or 'none'}" for b in cfg.blocks), language=None)
    items = [ui.Item("Select every statement that HOLDS for this CFG:", tuple(t for t, _ in stmts), tuple(sorted(t for t, v in stmts if v)),
                     "Check each statement against the blocks and edges shown: test it on every block, not just the first.", multi=True)]
    solved = ui.choice_task(ctx.inst, "inv", items)
    ctx.complete_if(solved, "Verified the CFG invariants.")
    mk.save_to_forge(ctx, policies={"cfg_conventions": "leaders: first instruction, every label, every instruction after a jump/branch; edges: jump, true, false, fall; reachability from the entry block"},
                     principles=(("CFG_FROM_TERMINATORS", "A CFG is derived from control transfers: a block's successors come only from how it ends; reachability is computed from the edges."),))


MODES = {
    "identify_blocks": identify_blocks, "find_leaders": find_leaders, "partition_stream": partition_stream, "identify_terminators": identify_terminators,
    "fall_through_edge": fall_through_edge, "conditional_edges": conditional_edges, "diamond_cfg": diamond_cfg, "trace_path": trace_path, "unreachable_block": unreachable_block,
    "cyclic_example": cyclic_example, "repair_cfg": repair_cfg, "verify_cfg": verify_cfg,
}
render, is_complete = mk.component(NAMESPACE, MODES)
