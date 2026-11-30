"""Mission 11.2 "Read, Decode, Act": what each ForgeIR instruction kind DOES to the machine.

Stage modes (config["mode"]):

    instruction_has_job 11.2.1   const_microscope 11.2.2   read_needs_home 11.2.3    write_changes_home 11.2.4
    bin_result          11.2.5   un_transforms    11.2.6   print_observable 11.2.7    label_not_value    11.2.8
    jump_not_compute    11.2.9   cjump_condition  11.2.10  effect_classification 11.2.11   semantics_matrix 11.2.12

The machine does three things with an instruction: it FETCHES it (the one at the pc), DECODES it (which kind, which operands) and ACTS (changes state and moves the pc).
Every effect shown here is measured from a real step of the real machine.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_mission_kit as mk
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_ui as ui
from components.compiler_construction import cc_arc11_visuals as V

NAMESPACE = "cc_arc11_m2"
KINDS = ir.KINDS
YES, NO = "yes", "no"


def _event_before(run: M.RunResult, k: int) -> str:
    e = run.events[k]
    return f"**State before:** {mk.state_text(run.states[k])}  \n**Instruction about to execute (pc {e.pc_before}):** `{e.instruction}`"


def instruction_has_job(ctx: mk.Ctx) -> None:
    ctx.header("🧰", "An Instruction Has a Job", "The machine fetches the instruction at the pc, decodes its KIND, and acts. Each kind has exactly one job. Match six kinds with their jobs.")
    p = ctx.prog("calc")
    ui.show_program(p)
    kinds = (ir.CONST, ir.READ, ir.WRITE, ir.BIN, ir.PRINT, ir.LABEL)
    jobs = tuple(ir.KIND_SUMMARY[k] for k in kinds)
    items = [ui.Item(f"What is the job of `{k}`?", jobs, ir.KIND_SUMMARY[k], "Re-read what the instruction names: what it takes in and what it changes.") for k in kinds]
    solved = ui.choice_task(ctx.inst, "jobs", items)
    ctx.complete_if(solved, "Matched instruction kinds with their jobs.")


def const_microscope(ctx: mk.Ctx) -> None:
    ctx.header("🔬", "CONST Under the Microscope", "Execute the first instruction yourself and examine exactly what CONST changed.")
    p = ctx.prog("calc")
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.steps >= 1, goal_text="execute one instruction", allow_run=False, show=lambda s: mk.show_machine(ctx, s))
    if not ok or not sess.events:
        return
    run = mk.session_run(sess)
    ev = run.events[0]
    V.state_transition_lens(ctx.inst, run, name="lens", step=0)
    w = ev.writes[0]
    items = [ui.Item("Which temporary received the value?", ("t0", "t1", "t2", "F0.slot0"), w.target, "CONST names its destination temporary."),
             ui.Item("What value did it receive?", mk.numeric_options(w.after, w.after + 1, w.after - 1), str(w.after), "CONST carries its literal into the temporary."),
             ui.Item("Did any storage location change?", (YES, NO), YES if any(x.space == "storage" for x in ev.writes) else NO, "CONST works only on a temporary; storage is touched by READ and WRITE."),
             ui.Item("How did the pc move?", ("it stayed", "by 1", "to a label"), "by 1", "An ordinary instruction hands control to the next position.")]
    solved = ui.choice_task(ctx.inst, "const", items)
    ctx.complete_if(solved, "Examined what CONST does.")


def read_needs_home(ctx: mk.Ctx) -> None:
    ctx.header("📖", "READ Needs a Home", "A READ asks the storage map where a symbol lives, then copies what is held there. Step until the first READ has executed.")
    p = ctx.prog("calc")
    full = M.execute(p)
    k = next(e.step for e in full.events if e.kind == "READ")
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.steps >= k + 1, goal_text=f"step until the first READ has executed (step {k})", allow_run=False, show=lambda s: mk.show_machine(ctx, s, rail=False))
    if not ok or len(sess.events) <= k:
        return
    run = mk.session_run(sess)
    ev = run.events[k]
    V.storage_execution_binding(ctx.inst, p, run, name="bind")
    loc = ev.reads[0][0].split("@")[1]
    items = [ui.Item(f"`{ev.instruction}`: which LOCATION did the READ consult?", tuple(c for _, c in p.symbol_cells) + ("t2", "t3"), loc, "The symbol's location comes from the Arc 10 storage map."),
             ui.Item("What value did it find there?", mk.numeric_options(ev.reads[0][1], 3, 9), str(ev.reads[0][1]), "A READ copies whatever the location holds right now."),
             ui.Item("Which temporary received the copy?", tuple(sorted({i.dest.name for i in p.instructions if i.dest is not None}, key=MD.temp_key))[:5], ev.writes[0].target, "The READ names the destination temporary."),
             ui.Item("After the READ, did the symbol's location change?", (YES, NO), NO, "READ copies out of storage; it does not modify it.")]
    solved = ui.choice_task(ctx.inst, "read", items)
    ctx.complete_if(solved, "Followed a READ from symbol to location to value.")


def write_changes_home(ctx: mk.Ctx) -> None:
    ctx.header("✏️", "WRITE Changes a Home", "A WRITE replaces what a location holds. Run to the program's SECOND store, the one that overwrites a value.")
    p = ctx.prog("two_prints")
    full = M.execute(p)
    k = [e.step for e in full.events if e.kind == "WRITE"][1]
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.steps >= k + 1, goal_text=f"step until the second WRITE has executed (step {k})", allow_run=False, show=lambda s: mk.show_machine(ctx, s, rail=False))
    if not ok or len(sess.events) <= k:
        return
    run = mk.session_run(sess)
    ev = run.events[k]
    w = ev.writes[0]
    V.state_diff_matrix(ctx.inst, run, name="diff", step=k)
    items = [ui.Item("Which location did this WRITE change?", tuple(c for _, c in p.symbol_cells) + ("t3", "t4"), w.target, "WRITE names a symbol; the storage map says which location that is."),
             ui.Item("What did the location hold BEFORE?", mk.numeric_options(w.before, w.after, 1), str(w.before), "Compare the two values in the diff."),
             ui.Item("What does it hold AFTER?", mk.numeric_options(w.after, w.before, 1), str(w.after), "The WRITE stores the temporary's value."),
             ui.Item("Does a WRITE change any temporary?", (YES, NO), YES if any(x.space == "temp" for x in ev.writes) else NO, "A WRITE reads a temporary and changes storage.")]
    solved = ui.choice_task(ctx.inst, "write", items)
    ctx.complete_if(solved, "Saw a WRITE replace what a location holds.")


def bin_result(ctx: mk.Ctx) -> None:
    ctx.header("➕", "BIN Produces a Result", "A BIN reads two temporaries, combines them with its operator and defines a NEW temporary. Predict the first BIN of this program.")
    p = ctx.prog("calc")
    run = M.execute(p)
    ev = [e for e in run.events if e.kind == "BIN"][0]
    k = ev.step
    w = ev.writes[0]
    opts = tuple(dict.fromkeys([", ".join(a for a, _ in ev.reads), "t0, t1", "t3, t5", "t2, t8"]))
    items = [ui.PItem(f"After `{ev.instruction}` the temporary {w.target} will hold", mk.numeric_options(w.after, w.after + 1, w.after - 1, 3), str(w.after)),
             ui.PItem("The BIN will read these temporaries", opts, ", ".join(a for a, _ in ev.reads)),
             ui.PItem("The BIN will change storage", (YES, NO), YES if any(x.space == "storage" for x in ev.writes) else NO),
             ui.PItem("The pc will move to", mk.pc_choices(p), str(ev.pc_after))]
    st_text = _event_before(run, k)
    st.markdown(st_text)
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.state_transition_lens(ctx.inst, run, name="lens", step=k))
    ctx.complete_if(solved, "Predicted a BIN's result.")


def un_transforms(ctx: mk.Ctx) -> None:
    ctx.header("🔁", "UN Transforms a Value", "A UN reads ONE temporary and defines a new one. Predict the unary step of `print(!true);`.")
    p = ctx.prog("not")
    run = M.execute(p)
    ev = [e for e in run.events if e.kind == "UN"][0]
    k = ev.step
    w = ev.writes[0]
    src = ev.reads[0][0]
    ui.show_program(p)
    st.markdown(_event_before(run, k))
    items = [ui.PItem(f"After `{ev.instruction}` the temporary {w.target} will hold", ("true", "false", ui.UNDEFINED), mk.vt(w.after)),
             ui.PItem(f"After the step the source temporary {src} will hold", ("true", "false", ui.UNDEFINED), mk.vt(run.states[k + 1].temp_map()[src])),
             ui.PItem("How many temporaries does this step define?", mk.numeric_options(1, 0, 2), str(sum(1 for x in ev.writes if x.space == "temp"))),
             ui.PItem("The pc will move to", mk.pc_choices(p), str(ev.pc_after))]
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.state_transition_lens(ctx.inst, run, name="lens", step=k))
    ctx.complete_if(solved, "Predicted a UN transformation.")


def print_observable(ctx: mk.Ctx) -> None:
    ctx.header("🖨️", "PRINT Becomes Observable", "PRINT is how a program's result leaves the machine: it appends to the OUTPUT. Predict the first PRINT.")
    p = ctx.prog("two_prints")
    run = M.execute(p)
    ev = [e for e in run.events if e.kind == "PRINT"][0]
    k = ev.step
    st.markdown(_event_before(run, k))
    items = [ui.PItem("After the PRINT the output will be", (ui.NOTHING, "5", "6", "5, 6"), ", ".join(run.states[k + 1].output_text())),
             ui.PItem("The PRINT will change a temporary", (YES, NO), YES if any(x.space == "temp" for x in ev.writes) else NO),
             ui.PItem("The PRINT will change storage", (YES, NO), YES if any(x.space == "storage" for x in ev.writes) else NO),
             ui.PItem("The pc will move to", mk.pc_choices(p), str(ev.pc_after))]
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.state_diff_matrix(ctx.inst, run, name="diff", step=k))
    ctx.complete_if(solved, "Saw PRINT append to the output.")


def label_not_value(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "LABEL Is Not a Value", "A LABEL names a position. Executing one is not a computation. Predict the first LABEL this program executes.")
    p = ctx.prog("branch_then")
    run = M.execute(p)
    ev = [e for e in run.events if e.kind == "LABEL"][0]
    k = ev.step
    ui.show_program(p)
    st.markdown(_event_before(run, k))
    changed = [f for f in M.diff(run.states[k], run.states[k + 1]) if f not in ("pc", "step_count")]
    items = [ui.PItem("Besides the pc and the step count, how many machine fields change?", mk.numeric_options(len(changed), 1, 2, 3), str(len(changed))),
             ui.PItem("The pc will move to", mk.pc_choices(p), str(ev.pc_after)),
             ui.PItem("Executing a LABEL computes a value", (YES, NO), YES if ev.writes else NO),
             ui.PItem("Executing a LABEL appends to the output", (YES, NO), YES if ev.output else NO)]
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.state_diff_matrix(ctx.inst, run, name="diff", step=k))
    ctx.complete_if(solved, "Saw that a LABEL is a position, not a computation.")


def jump_not_compute(ctx: mk.Ctx) -> None:
    ctx.header("↪️", "JUMP Is Not a Computation", "A JUMP does not compute anything: it only changes where execution continues. Predict the JUMP this program executes.")
    p = ctx.prog("branch_then")
    run = M.execute(p)
    ev = [e for e in run.events if e.kind == "JUMP"][0]
    k = ev.step
    ui.show_program(p)
    st.markdown(_event_before(run, k))
    skipped = [n for n in range(ev.pc_before + 1, ev.pc_after) if n not in set(run.path)]
    items = [ui.PItem("After the JUMP the pc will be", mk.pc_choices(p), str(ev.pc_after)),
             ui.PItem("The JUMP will change a temporary or storage", (YES, NO), YES if ev.writes else NO),
             ui.PItem("How many of the instructions between the JUMP and its target will execute?", mk.numeric_options(0, len(skipped), 2), str(sum(1 for n in range(ev.pc_before + 1, ev.pc_after) if n in set(run.path)))),
             ui.PItem("The JUMP will name which label?", tuple(sorted({i.a.name for i in p.instructions if i.kind == ir.LABEL})), ev.instruction.split(" ")[1])]
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.pc_rail(ctx.inst, p, run.states[k + 1], run, name="rail"))
    ctx.complete_if(solved, "Saw a JUMP redirect the pc without computing.")


def cjump_condition(ctx: mk.Ctx) -> None:
    ctx.header("❓", "CJUMP Needs a Condition", "A CJUMP READS a boolean temporary and, depending on its value, continues at one of two labels. Step until the CJUMP has executed.")
    p = ctx.prog("branch_then")
    full = M.execute(p)
    k = [e.step for e in full.events if e.kind == "CJUMP"][0]
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.steps >= k + 1, goal_text=f"step until the CJUMP has executed (step {k})", allow_run=False, show=lambda s: mk.show_machine(ctx, s, rail=False, panel=False))
    if not ok or len(sess.events) <= k:
        return
    run = mk.session_run(sess)
    ev = run.events[k]
    b = ev.branch
    V.branch_decision_lens(ctx.inst, run, name="branch")
    labels = tuple(sorted({i.a.name for i in p.instructions if i.kind == ir.LABEL}))
    items = [ui.Item("Which temporary did the CJUMP read as its condition?", tuple(sorted({i.dest.name for i in p.instructions if i.dest is not None}, key=MD.temp_key))[:6], b.cond, "The CJUMP names the condition temporary."),
             ui.Item("What boolean value did the condition hold?", ("true", "false"), mk.vt(b.value), "Read the condition from the machine's temporaries."),
             ui.Item("Which label did the machine select?", labels, b.selected, "The true label is chosen for true, the false label for false."),
             ui.Item("The pc after the CJUMP is", mk.pc_choices(p), str(ev.pc_after), "The pc becomes the position of the selected label.")]
    solved = ui.choice_task(ctx.inst, "cjump", items)
    ctx.complete_if(solved, "Read a CJUMP's condition, selection and next pc.")


def effect_classification(ctx: mk.Ctx) -> None:
    ctx.header("🗂️", "Effect Classification", "From what you have seen: which instruction kinds write a temporary, write storage, or append to the output? Fill the table.")
    rows = [(k, f"`{k}`") for k in KINDS]
    cols = [("temp", "writes a temporary?", (YES, NO)), ("storage", "writes storage?", (YES, NO)), ("output", "appends output?", (YES, NO))]
    truth = {(k, c): mk.kind_effects(k)[c] for k in KINDS for c, _, _ in cols}
    solved = ui.grid_task(ctx.inst, "fx", rows, cols, truth)
    ctx.complete_if(solved, "Classified what each instruction kind writes.")


def semantics_matrix(ctx: mk.Ctx) -> None:
    ctx.header("🧮", "Instruction Semantics Matrix", "Put it all together: for every instruction kind, its effect on temporaries, storage, output and the pc, and whether it can fault.")
    rows = [(k, f"`{k}`") for k in KINDS]
    cols = [("temp", "writes a temporary?", (YES, NO)), ("storage", "writes storage?", (YES, NO)), ("output", "appends output?", (YES, NO)),
            ("pc", "how the pc moves", ("pc + 1", "pc = target", "pc = one of two targets")), ("fault", "can it fault?", (YES, NO))]
    truth = {(k, c): mk.kind_effects(k)[c] for k in KINDS for c, _, _ in cols}
    solved = ui.grid_task(ctx.inst, "matrix", rows, cols, truth)
    ctx.complete_if(solved, "Built the instruction-effect model.")
    if ui.is_done(ctx.inst, ctx.namespace):
        with st.expander("Reference: the anatomy of any instruction in a real program"):
            V.instruction_anatomy(ctx.inst, ctx.prog("branch_then"), name="anat")
    mk.save_to_forge(ctx, principles=(("INSTRUCTION_SEMANTICS", "Each ForgeIR instruction kind has exactly one set of effects on temporaries, storage, output and the pc, and a fixed set of faults."),), model=True)


MODES = {"instruction_has_job": instruction_has_job, "const_microscope": const_microscope, "read_needs_home": read_needs_home, "write_changes_home": write_changes_home, "bin_result": bin_result,
         "un_transforms": un_transforms, "print_observable": print_observable, "label_not_value": label_not_value, "jump_not_compute": jump_not_compute, "cjump_condition": cjump_condition,
         "effect_classification": effect_classification, "semantics_matrix": semantics_matrix}
render, is_complete = mk.component(NAMESPACE, MODES)
