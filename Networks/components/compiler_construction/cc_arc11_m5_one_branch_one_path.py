"""Mission 11.5 "One Branch, One Path": dynamic branching and the path execution actually takes.

Stage modes (config["mode"]):

    machine_has_question 11.5.1    condition_value 11.5.2    predict_branch 11.5.3     execute_cjump 11.5.4
    other_path_silent    11.5.5    cfg_vs_trace    11.5.6    find_join      11.5.7     path_fingerprint 11.5.8
    change_value         11.5.9    watch_change    11.5.10   cyclic_ir      11.5.11    bounded_execution 11.5.12

The CFG lists every path that COULD run. The trace records the path that DID. A CJUMP reads a runtime value, so a different value can send the same program down a
different path. The cyclic IR examples are deliberately IR-level: they do not add loops to ForgeLang V1.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_fixtures as F
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_mission_kit as mk
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_paths as PA
from components.compiler_construction import cc_arc11_profile as P11
from components.compiler_construction import cc_arc11_ui as ui
from components.compiler_construction import cc_arc11_visuals as V

NAMESPACE = "cc_arc11_m5"
YES, NO = "yes", "no"


def _edge_text(e: tuple[str, str, str]) -> str:
    return f"{e[0]} → {e[1]} [{e[2]}]"


def _cjump(run: M.RunResult) -> MD.TraceEvent:
    return next(e for e in run.events if e.kind == "CJUMP")


def machine_has_question(ctx: mk.Ctx) -> None:
    ctx.header("❓", "The Machine Has a Question", "A CJUMP is the machine asking a yes/no question and continuing in one of two places depending on the answer. What does it need to ask?")
    p = ctx.prog("branch_then")
    run = M.execute(p)
    ev = _cjump(run)
    ui.show_program(p)
    cond = ev.branch.cond
    defining = next(e for e in run.events if e.writes and e.writes[0].target == cond)
    items = [ui.Item("What must exist before a CJUMP can execute?", ("a boolean temporary defined by an earlier step", "an integer temporary", "a storage location holding a label", "nothing at all"),
                     "a boolean temporary defined by an earlier step" if isinstance(defining.writes[0].after, bool) else "an integer temporary", "A CJUMP reads its condition temporary, which an earlier instruction had to define - and it must be a boolean."),
             ui.Item(f"Which step defined the condition temporary {cond}?", mk.step_choices(run)[:8], mk.step_label(defining), "Find the instruction whose destination is the condition temporary."),
             ui.Item("How many labels does the CJUMP name?", mk.numeric_options(2, 1, 3), "2", "One for the true case and one for the false case."),
             ui.Item("What decides which of the two labels the machine goes to?", ("the runtime value of the condition", "the line number in the source", "the order the labels appear", "chance"), "the runtime value of the condition", "The branch is decided while the machine runs, from the value the condition holds then.")]
    solved = ui.choice_task(ctx.inst, "q", items)
    ctx.complete_if(solved, "Saw what a CJUMP needs to ask its question.")


def condition_value(ctx: mk.Ctx) -> None:
    ctx.header("🧊", "The Condition Has a Runtime Value", "Set a breakpoint on the CJUMP and Run: the machine pauses BEFORE executing it. Read the condition's value from the live state.")
    p = ctx.prog("branch_then")
    full = M.execute(p)
    ev = _cjump(full)
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.state.pc == ev.pc_before and s.state.running, goal_text=f"pause the machine before the CJUMP (pc {ev.pc_before}) using a breakpoint", breakpoints=True,
                                    show=lambda s: mk.show_machine(ctx, s))
    if not ok:
        return
    before = full.states[ev.step]
    cond = ev.branch.cond
    items = [ui.Item(f"What does the condition temporary {cond} hold right now?", ("true", "false", ui.UNDEFINED), mk.vt(before.temp_map().get(cond)), "Read it from the machine's temporaries."),
             ui.Item("Has the CJUMP executed yet?", (YES, NO), NO, "The machine paused BEFORE executing the instruction at the breakpoint."),
             ui.Item("How many steps had completed when the machine paused?", mk.numeric_options(before.step_count, 3, 7), str(before.step_count), "Each step before the CJUMP has completed."),
             ui.Item("Which instruction defined the condition?", mk.instr_choices(p), next(e.instruction for e in full.events if e.writes and e.writes[0].target == cond), "Find the instruction whose destination is that temporary.")]
    solved = ui.choice_task(ctx.inst, "cv", items)
    ctx.complete_if(solved, "Read the condition's runtime value at a breakpoint.")


def predict_branch(ctx: mk.Ctx) -> None:
    ctx.header("🔮", "Predict the Branch", "Same program shape, different value. Predict where this CJUMP sends the machine.")
    p = ctx.prog("branch_else")
    run = M.execute(p)
    ev = _cjump(run)
    ui.show_source(p.source)
    ui.show_program(p)
    st.markdown(f"**State before the CJUMP:** {mk.state_text(run.states[ev.step])}")
    labels = tuple(sorted({i.a.name for i in p.instructions if i.kind == ir.LABEL}))
    then_pcs = range(p.labels()[ev.branch.true_label], p.labels()[ev.branch.false_label])
    run_then = sum(1 for e in run.events if e.pc_before in then_pcs and e.kind not in ("LABEL",))
    items = [ui.PItem("The machine will select the label", labels, ev.branch.selected),
             ui.PItem("The pc after the CJUMP will be", mk.pc_choices(p), str(ev.pc_after)),
             ui.PItem(f"Of the instructions in the then-block, how many will execute?", mk.numeric_options(run_then, 1, 2), str(run_then)),
             ui.PItem("The output at the end will be", ("1", "2", "1, 3", "2, 3", "3"), ", ".join(run.final.output_text()))]
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.branch_decision_lens(ctx.inst, run, name="branch"))
    ctx.complete_if(solved, "Predicted a branch from its runtime condition.")


def execute_cjump(ctx: mk.Ctx) -> None:
    ctx.header("⚡", "Execute the CJUMP", "Step the machine through the CJUMP yourself and watch which target it takes.")
    p = ctx.prog("branch_else")
    full = M.execute(p)
    k = _cjump(full).step
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.steps >= k + 1, goal_text=f"step until the CJUMP has executed (step {k})", allow_run=False, show=lambda s: mk.show_machine(ctx, s, panel=False))
    if not ok or len(sess.events) <= k:
        return
    run = mk.session_run(sess)
    ev = run.events[k]
    V.branch_decision_lens(ctx.inst, run, name="branch")
    labels = tuple(sorted({i.a.name for i in p.instructions if i.kind == ir.LABEL}))
    items = [ui.Item("Which target did the CJUMP take?", labels, ev.branch.selected, "True goes to the true label, false to the false label."),
             ui.Item("What value did the condition hold?", ("true", "false"), mk.vt(ev.branch.value), "Read it from the branch lens."),
             ui.Item("The pc after the CJUMP is", mk.pc_choices(p), str(ev.pc_after), "The position of the selected label."),
             ui.Item("Did the CJUMP change storage, a temporary or the output?", (YES, NO), YES if (ev.writes or ev.output) else NO, "A CJUMP only decides where to continue.")]
    solved = ui.choice_task(ctx.inst, "cj", items)
    ctx.complete_if(solved, "Executed a CJUMP and saw the selected path.")


def other_path_silent(ctx: mk.Ctx) -> None:
    ctx.header("🔇", "The Other Path Did Not Execute", "Both branches are in the program. Only one runs. Use the whole trace to say which.")
    p = ctx.prog("branch_then")
    run = M.execute(p)
    ui.show_program(p)
    V.pc_rail(ctx.inst, p, run.final, run, name="rail")
    never = tuple(p.instructions[n].text() for n in range(len(p)) if n not in set(run.path))
    printed = [e.instruction for e in run.events if e.kind == "PRINT"]
    items = [ui.Item("Which instructions are in the program but never executed? (select all)", mk.instr_choices(p), never, "Compare the listing with the executed pcs on the rail.", multi=True),
             ui.Item("Which PRINT inside the if/else executed?", tuple(i.text() for i in p.instructions if i.kind == ir.PRINT), printed[0], "Only the PRINT on the selected path ran."),
             ui.Item("Did the else-branch's PRINT execute?", (YES, NO), YES if "PRINT t5" in printed else NO, "Look at the trace."),
             ui.Item("Is the else-branch still part of the program?", (YES, NO), YES, "It is present in the listing; it is simply not on the executed path.")]
    solved = ui.choice_task(ctx.inst, "other", items)
    ctx.complete_if(solved, "Separated the executed branch from the one that is only present.")


def cfg_vs_trace(ctx: mk.Ctx) -> None:
    ctx.header("🗺️", "CFG vs Execution Trace", "The CFG shows every edge control COULD take. The trace shows the edges it DID take. Sort them.")
    p = ctx.prog("branch_then")
    an = P11.analyze_program(p)
    V.cfg_pathfinder(ctx.inst, an, name="cfg")
    allowed = tuple(_edge_text(e) for e in an.paths.possible)
    items = [ui.Item("Which edges did this run actually take? (select all)", allowed, tuple(_edge_text(e) for e in sorted(set(an.paths.executed))), "An edge was taken only if the trace moved from the first block to the second this way.", multi=True),
             ui.Item("Which edges are possible but were NOT taken? (select all)", allowed, tuple(_edge_text(e) for e in an.paths.unexecuted), "Possible edges that no trace event used.", multi=True)]
    solved = ui.choice_task(ctx.inst, "cfg", items)
    ctx.complete_if(solved, "Separated possible edges from executed edges.")


def find_join(ctx: mk.Ctx) -> None:
    ctx.header("🔗", "Find the Join Point", "Separate paths can meet again. Find where, and check that BOTH runs pass through it.")
    p = ctx.prog("branch_then")
    an = P11.analyze_program(p)
    other = P11.analyze_program(ctx.prog("branch_else"))
    V.cfg_pathfinder(ctx.inst, an, name="cfg")
    join = an.paths.joins[0]
    jb = an.cfg.block(join)
    both = join in an.paths.blocks_executed and join in other.paths.blocks_executed
    items = [ui.Item("Which block has more than one predecessor?", tuple(b.id for b in an.cfg.blocks), join, "A join has several incoming edges."),
             ui.Item("How many predecessors does it have?", mk.numeric_options(len(an.cfg.predecessors(join)), 1, 3), str(len(an.cfg.predecessors(join))), "Count the edges that end at it."),
             ui.Item("Which instruction executes first when execution reaches the join?", mk.instr_choices(p), p.instructions[jb.start].text(), "The first instruction of the join block."),
             ui.Item("Does the machine execute the join block whichever branch is taken?", (YES, NO), YES if both else NO, "Compare the then-run and the else-run.")]
    solved = ui.choice_task(ctx.inst, "join", items)
    ctx.complete_if(solved, "Found the point where two paths meet.")


def path_fingerprint(ctx: mk.Ctx) -> None:
    ctx.header("🧬", "Path Fingerprint", "Two runs of the same shape of program with different values. Compare their executed paths.")
    a, b = P11.analyze_program(ctx.prog("branch_then")), P11.analyze_program(ctx.prog("branch_else"))
    st.markdown(f"**Run A** (`n = 7`): path fingerprint `{a.paths.fingerprint}`, blocks {list(a.paths.blocks_executed)}  \n**Run B** (`n = 3`): path fingerprint `{b.paths.fingerprint}`, blocks {list(b.paths.blocks_executed)}")
    ids = tuple(x.id for x in a.cfg.blocks)
    common = tuple(x for x in a.paths.blocks_executed if x in b.paths.blocks_executed)
    onlyone = tuple(x for x in ids if (x in a.paths.blocks_executed) != (x in b.paths.blocks_executed))
    items = [ui.Item("Do the two runs have the same executed path?", (YES, NO), YES if a.paths.fingerprint == b.paths.fingerprint else NO, "Equal fingerprints mean the same sequence of executed pcs."),
             ui.Item("Which blocks do BOTH runs execute? (select all)", ids, common, "A block executed in both traces.", multi=True),
             ui.Item("Which blocks execute in only ONE of the runs? (select all)", ids, onlyone, "A block that appears in exactly one trace.", multi=True),
             ui.Item("Do the two runs print the same output?", (YES, NO), YES if a.run.output == b.run.output else NO, "Compare the outputs.")]
    solved = ui.choice_task(ctx.inst, "fp", items)
    ctx.complete_if(solved, "Compared two runs by their executed paths.")


def change_value(ctx: mk.Ctx) -> None:
    ctx.header("🎛️", "Change a Runtime Value", "Pause before the CJUMP, EDIT the condition temporary to the opposite value, then let the machine finish. You have changed no instruction and no source: only a value.")
    p = ctx.prog("branch_then")
    full = M.execute(p)
    ev = _cjump(full)
    cond = ev.branch.cond
    base_path = full.path

    def goal(s: ui.Session) -> bool:
        return bool(s.edits) and s.state.status == MD.HALTED and tuple(e.pc_before for e in s.events) != tuple(base_path)

    def show(s: ui.Session) -> None:
        mk.show_machine(ctx, s, rail=False)
        if s.state.pc == ev.pc_before and s.state.running:
            st.markdown("**Edit the condition**")
            ui.machine_state_edit(ctx.inst, "m", p, s, what="temp")

    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, goal, goal_text="pause before the CJUMP, set its condition temporary to the opposite value, and run to the halt", breakpoints=True, show=show)
    if not ok:
        return
    run = mk.session_run(sess)
    sel = _cjump(run).branch
    items = [ui.Item("Which label did the CJUMP select after your edit?", tuple(sorted({i.a.name for i in p.instructions if i.kind == ir.LABEL})), sel.selected, "The condition now holds the opposite value, so the other label is chosen."),
             ui.Item("Did you change the program's instructions?", (YES, NO), NO, "You edited a runtime VALUE, not the program."),
             ui.Item("Can changing a runtime value change the executed path?", (YES, NO), YES, "A CJUMP reads a runtime value, so yes - that is what makes branching dynamic."),
             ui.Item("What did the program print this time?", ("1, 7", "2, 7", "7", "1, 2, 7"), ", ".join(run.final.output_text()), "Read the output panel.")]
    solved = ui.choice_task(ctx.inst, "cv", items)
    ctx.complete_if(solved, "Changed a runtime value and changed the executed path.")


def watch_change(ctx: mk.Ctx) -> None:
    ctx.header("👀", "Watch the Path Change", "Now predict the same experiment on a fresh run: flip the condition at the CJUMP and let the machine finish.")
    p = ctx.prog("branch_then")
    full = M.execute(p)
    ev = _cjump(full)
    cond = ev.branch.cond
    paused = full.states[ev.step]
    flipped = M.run(p, M.set_temp(paused, cond, not ev.branch.value))
    a_then = tuple(e.pc_before for e in full.events) + ()
    full_path = tuple(full.path)
    new_path = tuple(e.pc_before for e in full.events[:ev.step]) + tuple(e.pc_before for e in flipped.events)
    items = [ui.PItem("With the condition flipped, the output will be", ("1, 7", "2, 7", "7", "1, 2, 7"), ", ".join(flipped.final.output_text())),
             ui.PItem("Will the executed path be the same as the original run's?", (YES, NO), YES if new_path == full_path else NO),
             ui.PItem("Will the machine still halt normally?", (YES, NO), YES if flipped.final.status == MD.HALTED else NO),
             ui.PItem("Which label will the CJUMP select?", tuple(sorted({i.a.name for i in p.instructions if i.kind == ir.LABEL})), flipped.events[0].branch.selected)]

    def reveal() -> None:
        st.markdown(f"**Original path:** {list(full_path)}  \n**Path with the flipped condition:** {list(new_path)}")

    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=reveal)
    ctx.complete_if(solved, "Predicted how a changed value changes the path.")


def cyclic_ir(ctx: mk.Ctx) -> None:
    ctx.header("🔄", "Cyclic IR Transfer", F.LOOP_NOTE)
    p = ctx.prog("countdown")
    ui.show_program(p)
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.state.status == MD.HALTED, goal_text="run the counting program until it halts", show=lambda s: mk.show_machine(ctx, s, panel=False))
    if not ok or sess.state.status != MD.HALTED:
        return
    run = mk.session_run(sess)
    n_body = sum(1 for e in run.events if e.pc_before == 7)
    items = [ui.Item("How many times did the machine execute the instruction at pc 7 (`LABEL L_body`)?", mk.numeric_options(n_body, 1, 2, 4), str(n_body), "Count the trace events whose pc was 7."),
             ui.Item("What sends the pc back to an earlier position?", ("the JUMP at the end of the body", "the CJUMP's false label", "Reset", "the PRINT"), "the JUMP at the end of the body", "An unconditional JUMP to a label EARLIER in the list moves the pc backwards."),
             ui.Item("What did the program print?", ("1, 2, 3", "3, 2, 1", "0, 1, 2", "3"), ", ".join(run.final.output_text()), "Read the output."),
             ui.Item("Does this example add loop syntax to ForgeLang V1?", (YES, NO), NO, "It is written at the IR level to show that the machine can revisit an instruction.")]
    solved = ui.choice_task(ctx.inst, "cyc", items)
    ctx.complete_if(solved, "Saw an execution engine revisit instructions at the IR level.")


def bounded_execution(ctx: mk.Ctx) -> None:
    ctx.header("⏳", "Bounded Execution: Halt or Keep Going?", "A program that has not halted yet is not necessarily broken, and a machine that stops because its budget ran out has NOT terminated. Predict what each budget does.")
    spin, count = ctx.prog("spin"), ctx.prog("countdown")
    n = M.execute(count).final.step_count
    r_spin = M.execute(spin, MD.ExecutionPolicy(20))
    r_ok = M.execute(count, MD.ExecutionPolicy(n))
    r_short = M.execute(count, MD.ExecutionPolicy(n - 1))
    st_ = lambda r: MD.STATUS_TEXT[r.final.status]    # noqa: E731
    opts = tuple(MD.STATUS_TEXT[x] for x in MD.STATUSES)
    items = [ui.PItem("The spinning program with a budget of 20 steps ends", opts, st_(r_spin)),
             ui.PItem("Is that a runtime FAULT?", (YES, NO), YES if r_spin.final.fault else NO),
             ui.PItem(f"The counting program with a budget of exactly {n} steps ends", opts, st_(r_ok)),
             ui.PItem(f"The counting program with a budget of {n - 1} steps ends", opts, st_(r_short)),
             ui.PItem("Does STEP LIMIT mean the program terminated?", (YES, NO), NO)]

    def reveal() -> None:
        st.dataframe([{"Program": "spin, budget 20", "Status": st_(r_spin), "Completed steps": r_spin.final.step_count},
                      {"Program": f"countdown, budget {n}", "Status": st_(r_ok), "Completed steps": r_ok.final.step_count},
                      {"Program": f"countdown, budget {n - 1}", "Status": st_(r_short), "Completed steps": r_short.final.step_count}], hide_index=True, width="stretch")
        st.caption("STEP LIMIT means the budget ran out while the machine was still RUNNING. It is not a halt and it is not a fault.")

    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=reveal)
    ctx.complete_if(solved, "Separated a halt, a fault and a budget that ran out.")
    mk.save_to_forge(ctx, principles=(("EXECUTION_BUDGET", "Execution is bounded by a step budget; STEP_LIMIT_REACHED is not termination and not a fault."),), model=True)


MODES = {"machine_has_question": machine_has_question, "condition_value": condition_value, "predict_branch": predict_branch, "execute_cjump": execute_cjump, "other_path_silent": other_path_silent,
         "cfg_vs_trace": cfg_vs_trace, "find_join": find_join, "path_fingerprint": path_fingerprint, "change_value": change_value, "watch_change": watch_change, "cyclic_ir": cyclic_ir,
         "bounded_execution": bounded_execution}
render, is_complete = mk.component(NAMESPACE, MODES)
