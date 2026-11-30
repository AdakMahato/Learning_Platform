"""Mission 9.5 "Decisions Become Jumps": making control flow explicit.

Stage modes (config["mode"]):

    identify_condition 9.5.1    introduce_labels   9.5.2    lower_if_only      9.5.3
    lower_if_else      9.5.4    predict_branch     9.5.5    build_join         9.5.6
    jump_over_else     9.5.7    nested_if          9.5.8    condition_builders 9.5.9
    swapped_targets    9.5.10   missing_join_jump  9.5.11   generalize_flow    9.5.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_faults as faults
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_ir_visuals as V
from components.compiler_construction import cc_arc9_mission_kit as mk
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_ui as ui

NAMESPACE = "cc_arc9_m5"
DIAMOND = "```\n        condition\n        /      \\\n     then      else\n        \\      /\n         join\n```"


def identify_condition(ctx: mk.Ctx) -> None:
    ctx.header("❓", "Identify the Boolean Condition", "Every `if` hangs on one Boolean expression. Find it in the tree and say what decides the branch.")
    p = ctx.prog("if_else")
    ui.show_source(p.source)
    v = p.view
    ifn = next(n for n, vn in v.nodes if vn.kind == "If")
    cond = v.kids(ifn)["condition"]
    exprs = [n for n, vn in v.nodes if vn.kind in ("Binary", "Identifier", "IntegerLiteral")]
    opts = tuple(dict.fromkeys(f"`{v.text_of(n)}`" for n in exprs))
    items = [ui.Item("Which expression is the condition?", opts, f"`{v.text_of(cond)}`", "The condition is the expression between the parentheses after `if`: it is the one whose value selects the branch."),
             ui.Item("What type must the condition have?", ("int", "bool"), v.type_of(cond), "A branch has exactly two ways to go: true and false. Only a Boolean value selects between them."),
             ui.Item("What decides which branch runs?", ("the value of the condition when the program runs", "the order of the statements in the source", "the declared type of the variable"), "the value of the condition when the program runs", "The structure only says there are two branches; which one executes depends on the condition's value at run time.")]
    solved = ui.choice_task(ctx.inst, "cond", items)
    ctx.complete_if(solved, "Found the condition and what it decides.")


def introduce_labels(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "Introduce Labels", "A label names a position execution can jump to. Build the instruction that marks where the THEN region begins (labels are named `L_then<n>`, `L_else<n>`, `L_end<n>` by the allocation policy).")
    ui.show_source(F.source_of("if_only"))
    p = ctx.prog("if_only")
    ui.show_ir(ir.IRUnit(p.unit.instructions[:6], p.unit.symbols), "Already emitted, ending with the branch")
    solved = mk.builder(ctx, "lab", "if_only", 6)
    ctx.complete_if(solved, "Built a label that marks a position.")
    mk.explore(ctx, "the label and jump map", V.label_jump_map, ctx.prog("if_else"))


def lower_if_only(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "Lower an if Without else", "Lower the condition, branch to the then-region or over it, lower the region, and mark the end.")
    ui.show_source(F.source_of("if_only"))
    st.markdown(DIAMOND.replace("else", "(end)"))
    solved = mk.sequence(ctx, "seq", "if_only")
    ctx.complete_if(solved, "Lowered an if with explicit true/false targets.")


def lower_if_else(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "Lower an if / else", "Now both regions exist, and the then-region must not run into the else-region.")
    ui.show_source(F.source_of("if_else"))
    st.markdown(DIAMOND)
    solved = mk.sequence(ctx, "seq", "if_else")
    ctx.complete_if(solved, "Lowered an if/else with an explicit join.")
    mk.explore(ctx, "the branch lowering view", V.branch_lowering_view, ctx.prog("if_else"))


def predict_branch(ctx: mk.Ctx) -> None:
    ctx.header("🎯", "Predict the Branch Target", "Run the lowered `if / else` (with `x = 5`) in your head, then let the real interpreter decide.")
    p = ctx.prog("if_else")
    ui.show_source(p.source)
    ui.show_ir(p.unit, "ForgeIR")
    step = next(s for s in p.execution.steps if s.branch)
    ran_else = any(s.instr.kind == ir.PRINT and s.pc > step.pc and "t5" in s.instr.text() for s in p.execution.steps)
    items = [ui.PItem("The value of the condition temporary when the CJUMP runs is:", ("true", "false"), "true" if step.branch[1] else "false"),
             ui.PItem("The CJUMP continues at:", (step.branch[2], step.branch[3]), step.branch[4]),
             ui.PItem("The instruction executed right after the CJUMP is:", mk.instr_options(p.unit), mk.instr_label(p.unit, step.next_pc)),
             ui.PItem("Is `print(0)` executed?", ("Yes", "No"), "Yes" if ran_else else "No")]
    solved = ui.prediction_task(ctx.inst, "br", items, reveal=lambda: V.branch_lowering_view(ctx.inst, p, "br_view"))
    ctx.complete_if(solved, "Predicted which path the branch takes.")


def build_join(ctx: mk.Ctx) -> None:
    ctx.header("🔗", "Build the Join Point", "Both paths must meet again. Identify the join in the IR and how each path reaches it.")
    p = ctx.prog("if_else")
    ui.show_ir(p.unit, "ForgeIR")
    u = p.unit
    labels = tuple(sorted(u.label_positions()))
    jump = next(n for n, i in enumerate(u.instructions) if i.kind == ir.JUMP)
    end_label = u.instructions[jump].a.name
    items = [ui.Item("Which label marks the JOIN point?", labels, end_label, "The join is the label both regions lead to: the one a jump targets and the last region falls into."),
             ui.Item("Which instruction sends the THEN path to the join?", mk.instr_options(u), mk.instr_label(u, jump), "Only an unconditional jump at the end of the then-region can skip over the else-region."),
             ui.Item("How does the ELSE path reach the join?", ("by falling through into the join label", "by a JUMP", "it never reaches the join"), "by falling through into the join label", "Nothing follows the else-region except the join label, so execution simply continues into it."),
             ui.Item("How many paths meet at the join?", mk.numeric_options(2), "2", "One path from the then-region and one from the else-region.")]
    solved = ui.choice_task(ctx.inst, "join", items)
    ctx.complete_if(solved, "Identified the join point and how each path reaches it.")


def jump_over_else(ctx: mk.Ctx) -> None:
    ctx.header("⏭️", "Why the Then-Region Jumps Over the Else", "Remove the JUMP that ends the then-region, and predict what the program prints.")
    p = ctx.prog("if_else")
    broken = mk.seeded("if_else", faults.Fault(faults.REMOVED_JOIN_JUMP, 9))
    bp = P.build_program(F.source_of("if_else"), broken)
    ui.show_source(p.source)
    ui.show_ir(broken, "ForgeIR WITHOUT the join jump")
    ran = lambda txt: any(s.instr.text() == txt for s in bp.execution.steps)
    items = [ui.PItem("Is the THEN print executed?", ("Yes", "No"), "Yes" if ran("PRINT t4") else "No"), ui.PItem("Is the ELSE print executed?", ("Yes", "No"), "Yes" if ran("PRINT t5") else "No"),
             ui.PItem("How many values does the damaged IR print?", mk.numeric_options(len(bp.execution.output)), str(len(bp.execution.output))),
             ui.PItem("How many values does the CORRECT IR print?", mk.numeric_options(len(p.execution.output)), str(len(p.execution.output)))]
    solved = ui.prediction_task(ctx.inst, "skip", items, reveal=lambda: st.caption("Without the jump, execution falls out of the then-region straight into the else-region."))
    ctx.complete_if(solved, "Saw why the then-region needs an explicit jump over the else-region.")


def nested_if(ctx: mk.Ctx) -> None:
    ctx.header("🪆", "Lower Nested Conditionals", "An `if` inside an `if` needs its own labels. The outer `if` is numbered 0, the inner 1.")
    ui.show_source(F.source_of("nested_small"))
    solved = mk.sequence(ctx, "seq", "nested_small")
    ctx.complete_if(solved, "Lowered nested conditionals with independent labels.")


def condition_builders(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "A Comparison Inside a Condition", "`x > 3` is computed into a Boolean temporary, and the CJUMP branches on that temporary. Build both instructions.")
    p = ctx.prog("if_only")
    ui.show_source(p.source)
    ui.show_ir(ir.IRUnit(p.unit.instructions[:4], p.unit.symbols), "Already emitted")
    a = mk.builder(ctx, "cmp", "if_only", 4)
    b = mk.builder(ctx, "cj", "if_only", 5)
    ctx.complete_if(a and b, "Built the comparison and the branch on its result.")


def swapped_targets(ctx: mk.Ctx) -> None:
    ctx.header("🔃", "Diagnose Swapped True/False Targets", "This IR passes the structural checks, yet prints the wrong thing. Diagnose, then repair.")
    broken = mk.seeded("if_else", faults.Fault(faults.SWAPPED_BRANCH_TARGETS, 5))
    solved = mk.repair(ctx, "fix", "if_else", broken, 5, ui.SEMANTIC_DRIFT_INVARIANT)
    ctx.complete_if(solved, "Repaired swapped branch targets; the source comparison confirms it.")
    mk.incident_from_repair(ctx, "cc9_swapped_targets", "Swapped Branch Targets", "CONTROL_FLOW_ERROR", "fix", source=F.source_of("if_else"), construct="if (x < 10) ... else ...",
                            invariant=ui.SEMANTIC_DRIFT_INVARIANT, assumption="Any CJUMP whose labels both exist is a correct lowering of the condition.",
                            takeaway="The first label of a CJUMP is where execution goes when the condition is TRUE. Swapping the targets is structurally valid and semantically wrong.")


def missing_join_jump(ctx: mk.Ctx) -> None:
    ctx.header("🩹", "Repair a Missing Join Jump", "Both branches ran. Which instruction lets the then-path run into the else-region? Diagnose, then repair.")
    broken = mk.seeded("if_else", faults.Fault(faults.REMOVED_JOIN_JUMP, 9))
    solved = mk.repair(ctx, "fix", "if_else", broken, 8, ui.SEMANTIC_DRIFT_INVARIANT)
    ctx.complete_if(solved, "Repaired a missing join jump.")
    mk.incident_from_repair(ctx, "cc9_missing_join", "Missing Join Jump", "SEMANTIC_DRIFT", "fix", source=F.source_of("if_else"), construct="if / else",
                            invariant=ui.SEMANTIC_DRIFT_INVARIANT, assumption="Falling through after the then-region is harmless because the else-region has its own label.",
                            takeaway="A label is a position, not a barrier: without an explicit JUMP to the join, execution runs straight through the next region.")


def generalize_flow(ctx: mk.Ctx) -> None:
    ctx.header("📐", "Generalize: Decision → Explicit Control Flow", "Match each part of the high-level `if / else` with the IR that implements it.")
    p = ctx.prog("if_else")
    ui.show_ir(p.unit, "ForgeIR")
    u = p.unit
    ctl = {k: u.instructions[n].text() for k, n in (("cj", next(n for n, i in enumerate(u.instructions) if i.kind == ir.CJUMP)), ("jump", next(n for n, i in enumerate(u.instructions) if i.kind == ir.JUMP)))}
    labels = sorted(u.label_positions().items(), key=lambda kv: kv[1])
    ctl["then"], ctl["else"], ctl["end"] = (f"LABEL {labels[0][0]}", f"LABEL {labels[1][0]}", f"LABEL {labels[2][0]}")
    opts = tuple(sorted(ctl.values()))
    items = [ui.Item("The CONDITION's decision is implemented by:", opts, ctl["cj"], "The only instruction that chooses between two continuations is the conditional branch."),
             ui.Item("Where the THEN region begins:", opts, ctl["then"], "The label the true target names."),
             ui.Item("Where the ELSE region begins:", opts, ctl["else"], "The label the false target names."),
             ui.Item("Skipping the else region after the then region:", opts, ctl["jump"], "An unconditional transfer to the join."),
             ui.Item("The JOIN where the two paths meet:", opts, ctl["end"], "The label after both regions.")]
    solved = ui.choice_task(ctx.inst, "gen", items)
    ctx.complete_if(solved, "Mapped a high-level decision onto labels and jumps.")
    mk.save_to_forge(ctx, policies={"control_flow_policy": "if lowers to CJUMP with explicit true and false targets, the then-region, (JUMP over the else-region), the else-region, and an explicit join label",
                                    "label_policy": "labels are L_then<n>, L_else<n>, L_end<n>, allocated deterministically per if statement in pre-order; unique within a unit"},
                     principles=(("DECISION_TO_JUMPS", "A high-level decision becomes explicit control flow: a conditional branch, labelled regions, an explicit jump over the else-region, and a join label."),))


MODES = {
    "identify_condition": identify_condition, "introduce_labels": introduce_labels, "lower_if_only": lower_if_only, "lower_if_else": lower_if_else, "predict_branch": predict_branch,
    "build_join": build_join, "jump_over_else": jump_over_else, "nested_if": nested_if, "condition_builders": condition_builders, "swapped_targets": swapped_targets,
    "missing_join_jump": missing_join_jump, "generalize_flow": generalize_flow,
}
render, is_complete = mk.component(NAMESPACE, MODES)
