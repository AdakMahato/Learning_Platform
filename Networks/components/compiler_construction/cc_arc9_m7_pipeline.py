"""Mission 9.7 "Build the IR Pipeline": the whole source -> IR -> blocks -> CFG -> execution pipeline, end to end.

Stage modes (config["mode"]):

    predict_readiness  9.7.1    build_multi_print  9.7.2    build_assign       9.7.3
    build_deep_shadow  9.7.4    build_if_assign    9.7.5    deterministic_names 9.7.6
    provenance_map     9.7.7    run_ladder         9.7.8    step_interpreter   9.7.9
    source_vs_ir       9.7.10   name_the_failure   9.7.11   repair_pipeline    9.7.12

Everything is made EXPLICIT here; nothing is optimized.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_faults as faults
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_interpreter as interp
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_ir_visuals as V
from components.compiler_construction import cc_arc9_mission_kit as mk
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_queries as Q
from components.compiler_construction import cc_arc9_ui as ui
from components.compiler_construction import cc_arc9_validator as va

NAMESPACE = "cc_arc9_m7"


def _first_fault(pid: str, kind: str, index: int | None = None) -> faults.Fault:
    u = P.build_program(F.source_of(pid)).unit
    return next(f for f in faults.enumerate_faults(u) if f.kind == kind and (index is None or f.index == index))


def _issue_code(unit: ir.IRUnit) -> str:
    rep = va.validate(unit)
    return rep.issues[0].code if rep.issues else "NONE"


def predict_readiness(ctx: mk.Ctx) -> None:
    ctx.header("🪜", "Predict the Pipeline's Verdict", "The pipeline reports how far a program climbs a fixed ladder of checks. Predict the final status for each case before running the engine.")
    ladder_txt = " → ".join(P.LADDER)
    st.caption(f"Ladder: {ladder_txt}.  `BLOCKED`: lowering never started.  `INVALID`: IR was produced but the validator rejects it.")
    good = P.build_program(F.source_of("prec"))
    blocked = P.build_program(F.INVALID_SOURCES["undeclared"])
    broken = P.build_program(F.source_of("prec"), mk.seeded("prec", faults.Fault(faults.UNDEFINED_TEMP, 4, "b:t99")))
    cases = [("Valid program, canonical lowering", good), ("Program that uses an undeclared name", blocked), ("Valid program, but one instruction uses a temporary that was never defined", broken)]
    opts = (P.LADDER[-1], P.STATUS_BLOCKED, P.STATUS_INVALID, P.LADDER[3])
    items = [ui.PItem(title, opts, pr.status) for title, pr in cases]
    solved = ui.prediction_task(ctx.inst, "ready", items, reveal=lambda: [st.caption(f"{t}: {pr.status}") for t, pr in cases])
    ctx.complete_if(solved, "Predicted how far each case climbs the verification ladder.")


def build_multi_print(ctx: mk.Ctx) -> None:
    ctx.header("🧱", "Lower Several Statements", "Statements lower one after another, in source order. Temporaries keep counting up across statements because they are fresh for the whole unit.")
    ui.show_source(F.source_of("multi_print"))
    solved = mk.sequence(ctx, "seq", "multi_print")
    ctx.complete_if(solved, "Built the IR of a multi-statement program.")


def build_assign(ctx: mk.Ctx) -> None:
    ctx.header("✍️", "Lower a Declaration and an Assignment", "Declaration and assignment both WRITE the symbol; the right-hand side reads the OLD value first.")
    ui.show_source(F.source_of("assign"))
    solved = mk.sequence(ctx, "seq", "assign")
    ctx.complete_if(solved, "Built the IR of a declaration followed by an assignment.")


def build_deep_shadow(ctx: mk.Ctx) -> None:
    ctx.header("🪆", "Lower Three Nested Scopes", "Three variables are all called `v`. Each has its own symbol identity, and every use refers to the right one.")
    ui.show_source(F.source_of("deep_shadow"))
    solved = mk.sequence(ctx, "seq", "deep_shadow")
    ctx.complete_if(solved, "Built IR in which every use names its own symbol.")


def build_if_assign(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "Lower a Conditional That Assigns", "Branch, two regions that WRITE the same symbol, and a join.")
    ui.show_source(F.source_of("if_assign"))
    solved = mk.sequence(ctx, "seq", "if_assign")
    ctx.complete_if(solved, "Built the IR of a conditional assignment.")


def deterministic_names(ctx: mk.Ctx) -> None:
    ctx.header("🔢", "Names Are Deterministic and Instance-Scoped", "Fresh names come from counters that belong to ONE lowering run. Decide what that guarantees.")
    a = P.build_program(F.source_of("sum")).unit
    b = P.build_program(F.source_of("prec")).unit
    again = P.build_program(F.source_of("sum")).unit
    assert tuple(i.text() for i in a.instructions) == tuple(i.text() for i in again.instructions)
    first_b = next(i.dest.name for i in b.instructions if i.dest is not None)
    items = [ui.Item("Lowering the same source twice produces instruction sequences that are:", ("identical, name for name", "different, because counters keep growing", "equal only after renaming"), "identical, name for name",
                     "Fresh names come from counters owned by one lowering run, so the same input always yields the same names."),
             ui.Item("After lowering one program, lowering another starts its temporaries at:", (first_b, "t" + str(len(a)), "a random name"), first_b, "The counter belongs to the run, not to the process: there is no hidden global state carried between programs."),
             ui.Item("Why must fresh names be deterministic?", ("so that explanations, tests and provenance stay reproducible", "so the IR executes faster", "because temporaries are stored in fixed memory"), "so that explanations, tests and provenance stay reproducible",
                     "Determinism is a reproducibility guarantee, not a performance or storage statement."),
             ui.Item("If two IR sequences differ only in the names of temporaries (consistently renamed), they are:", ("the same computation", "different programs", "both invalid"), "the same computation", "Temporary names are labels for values; consistent renaming changes no operand relationship.")]
    solved = ui.choice_task(ctx.inst, "det", items)
    ctx.complete_if(solved, "Understood deterministic, instance-scoped naming.")


def provenance_map(ctx: mk.Ctx) -> None:
    ctx.header("🧷", "Follow Provenance Through the Pipeline", "For each source construct, choose the instruction(s) it produced.")
    p = ctx.prog("prec")
    ui.show_source(p.source)
    ui.show_ir(p.unit, "ForgeIR")
    items = []
    for n, vn in p.view.nodes:
        if vn.kind in ("Binary", "IntegerLiteral"):
            idx = Q.instructions_of_node(p, n)
            if not idx:
                continue
            truth = ", ".join(str(k) for k in idx)
            items.append((n, vn, truth))
    items = items[:4]
    opts = tuple(sorted({truth for _, _, truth in items} | {"0", "1", "0, 1", "3, 4", "5"}))
    chosen = [ui.Item(f"The source construct `{p.view.text_of(n)}` (node {n}) produced instruction(s):", opts, truth,
                      "Every instruction carries the node that produced it; a literal's CONST and an operator's BIN come from different nodes.") for n, _, truth in items]
    solved = ui.choice_task(ctx.inst, "prov", chosen)
    ctx.complete_if(solved, "Followed instructions back to the syntax that produced them.")
    mk.explore(ctx, "the value provenance map", V.value_provenance_map, p)


def run_ladder(ctx: mk.Ctx) -> None:
    ctx.header("🏃", "Run the Whole Pipeline", "Predict the engine's results for this program, then commit.")
    p = ctx.prog("mixed")
    ui.show_source(p.source)
    out = " | ".join(p.execution.output_text())
    wrong_out = " | ".join(reversed(p.execution.output_text()))
    items = [ui.PItem("Interpreter status", (interp.HALTED, interp.ERROR, interp.LIMIT_REACHED), p.execution.status),
             ui.PItem("Printed output (in order)", tuple(dict.fromkeys((out, wrong_out, "false | 0", "true | 6"))), out),
             ui.PItem("Does the IR result match the source-level result?", ("Yes", "No"), "Yes" if p.reconciliation and p.reconciliation.match else "No"),
             ui.PItem("How many basic blocks?", mk.numeric_options(len(p.cfg.blocks)), str(len(p.cfg.blocks)))]
    solved = ui.prediction_task(ctx.inst, "run", items, reveal=lambda: st.caption(f"Status {p.status}; {len(p.unit)} instructions; {len(p.execution.steps)} steps executed."))
    ctx.complete_if(solved, "Predicted a full pipeline run.")
    mk.explore(ctx, "the IR trace and handoff dossier", V.trace_dossier, p)


def step_interpreter(ctx: mk.Ctx) -> None:
    ctx.header("👣", "Step the Interpreter", "The bounded interpreter executes one instruction at a time. Predict what chosen steps write.")
    p = ctx.prog("two_vars")
    ui.show_source(p.source)
    ui.show_ir(p.unit, "ForgeIR")
    picks = [k for k, s in enumerate(p.execution.steps) if s.wrote is not None][-3:]
    items = []
    for k in picks:
        s = p.execution.steps[k]
        target, value = s.wrote
        opts = tuple(dict.fromkeys((f"{target} = {interp.sem.value_text(value)}", f"{target} = {interp.sem.value_text(value) + '0'}", f"{target} = 0", f"{target} = 7")))
        items.append(ui.PItem(f"Step {k} executes `{s.instr.text()}`. It writes:", opts, f"{target} = {interp.sem.value_text(value)}"))
    solved = ui.prediction_task(ctx.inst, "step", items)
    ctx.complete_if(solved, "Predicted the effect of interpreter steps.")


def source_vs_ir(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Compare Source and IR", "The pipeline runs the source through a source-level reference and the IR through the interpreter, then compares ordered output and final symbol values.")
    p = ctx.prog("mixed")
    ui.show_source(p.source)
    r = p.reconciliation
    st.code(f"source output: {r.source_output}\nIR output:     {r.ir_output}", language=None)
    claim = "Matches the source-level reference for this supported program"
    items = [ui.Item("Do source and IR agree on this program?", ("Yes", "No"), "Yes" if r.match else "No", "Compare the two ordered outputs line by line."),
             ui.Item("Which statement does this agreement support?", (claim + ": same output and same final symbol values", "Every possible ForgeLang program lowers correctly", "The IR is optimal"),
                     claim + ": same output and same final symbol values", "One matching run is evidence about THIS program only. It says nothing about other programs and nothing about efficiency."),
             ui.Item("Could a faulty IR still print the same thing on this input?", ("Yes, if the fault changes nothing this input reaches", "No, equal output always means correct IR"), "Yes, if the fault changes nothing this input reaches",
                     "An unexecuted path or a commutative swap can hide a fault: equal output on one input is evidence, not a proof.")]
    solved = ui.choice_task(ctx.inst, "cmp", items)
    ctx.complete_if(solved, "Read a source-vs-IR comparison without over-claiming.")


def name_the_failure(ctx: mk.Ctx) -> None:
    ctx.header("🩺", "Name the Validator's Finding", "Three damaged IR units. Choose the issue code the validator reports for each.")
    cases = [("if_else", faults.DUPLICATE_LABEL), ("prec", faults.UNDEFINED_TEMP), ("shadow", faults.WRONG_SYMBOL)]
    units = []
    for pid, kind in cases:
        f = _first_fault(pid, kind)
        u = mk.seeded(pid, f)
        units.append((pid, f, u))
    codes = ("UNDEFINED_TEMP", "DUPLICATE_LABEL", "PROVENANCE_MISMATCH", "DUPLICATE_TEMP_DEF", "UNRESOLVED_TARGET", "TYPE_ERROR")
    items = []
    for pid, f, u in units:
        ui.show_ir(u, f"Damaged IR of `{pid}` ({f.describe()})")
        items.append(ui.Item(f"Which code does the validator report first for the damaged `{pid}` unit?", codes, _issue_code(u), "Match the damage to the invariant it breaks: a never-defined temporary, a second label with the same name, or an operand that contradicts its provenance."))
    solved = ui.choice_task(ctx.inst, "codes", items)
    ctx.complete_if(solved, "Matched damage to validator findings.")


def _wrong_temp_fault() -> faults.Fault:
    u = P.build_program(F.source_of("two_vars")).unit
    return next(f for f in faults.enumerate_faults(u) if f.kind == faults.WRONG_TEMP and u.instructions[f.index].kind == ir.BIN)


def repair_pipeline(ctx: mk.Ctx) -> None:
    ctx.header("🩹", "Repair a Mis-Wired Operand", "One instruction consumes the wrong temporary. Diagnose it, then repair the instruction.")
    f = _wrong_temp_fault()
    broken = mk.seeded("two_vars", f)
    code = _issue_code(broken)
    invariant = va.INVARIANTS[code] if code in va.INVARIANTS else ui.SEMANTIC_DRIFT_INVARIANT
    solved = mk.repair(ctx, "fix", "two_vars", broken, f.index, invariant)
    ctx.complete_if(solved, "Repaired the mis-wired operand and verified it with the pipeline.")
    mk.incident_from_repair(ctx, "cc9_wrong_temp", "Wrong Temporary Consumed", "TEMPORARY_ERROR" if code != "NONE" else "SEMANTIC_DRIFT", "fix", source=F.source_of("two_vars"), construct="x + y",
                            invariant=invariant, assumption="An operand that names an existing temporary is correct.",
                            takeaway="A temporary that exists can still be the wrong one. Pair every use with the definition of the value it means.")
    mk.save_to_forge(ctx, example=("two_vars", F.source_of("two_vars")),
                     principles=(("PIPELINE_EXPLICIT", "The pipeline makes computation explicit and checks it at every rung; it never optimizes and never claims more than it verified."),))


MODES = {
    "predict_readiness": predict_readiness, "build_multi_print": build_multi_print, "build_assign": build_assign, "build_deep_shadow": build_deep_shadow,
    "build_if_assign": build_if_assign, "deterministic_names": deterministic_names, "provenance_map": provenance_map, "run_ladder": run_ladder,
    "step_interpreter": step_interpreter, "source_vs_ir": source_vs_ir, "name_the_failure": name_the_failure, "repair_pipeline": repair_pipeline,
}
render, is_complete = mk.component(NAMESPACE, MODES)
