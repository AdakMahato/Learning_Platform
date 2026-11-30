"""Mission 11.1 "The First Step": the first genuine experience of machine execution.

Stage modes (config["mode"]):

    static_or_running 11.1.1    meet_machine 11.1.2          what_is_looked_at 11.1.3    predict_next_state 11.1.4
    take_first_step   11.1.5    state_difference 11.1.6      one_transition 11.1.7       watch_another_step 11.1.8
    trace_appears     11.1.9    what_is_evidence 11.1.10     new_program 11.1.11         checkpoint_explain 11.1.12

Arcs 9 and 10 produced static artifacts: instructions and a storage map. Arc 11 asks the question that makes them run: how does an abstract machine carry the
instructions out, one at a time, changing state as it goes? The machine here is an ABSTRACT model, not a real CPU.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_mission_kit as mk
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_ui as ui
from components.compiler_construction import cc_arc11_visuals as V

NAMESPACE = "cc_arc11_m1"
PID = "first"
STATIC, DYNAMIC = "static artifact (it exists before anything runs)", "dynamic event (it only exists while the machine runs)"


def _scope() -> None:
    st.caption(mk.SCOPE_NOTE)


def static_or_running(ctx: mk.Ctx) -> None:
    ctx.header("🧊", "Static or Running?", "Arcs 9 and 10 gave us artifacts you can print and keep. Execution is different: it happens over time. Decide which things exist BEFORE anything runs and which only exist WHILE the machine runs.")
    _scope()
    p = ctx.prog(PID)
    ui.show_source(p.source)
    ui.show_program(p)
    rows = [("The ForgeIR listing printed by the compiler", STATIC, "A listing exists whether or not anyone runs it."),
            ("The value held at F0.slot0 after the third step", DYNAMIC, "A value only exists once steps have changed it, and it changes as the machine runs."),
            ("The Arc 10 storage map (which symbol lives at which location)", STATIC, "The map says where things live; it does not say what they hold."),
            ("The program counter", DYNAMIC, "The pc moves as the machine executes; it has no value before the machine starts."),
            ("The control-flow graph of the program", STATIC, "The graph shows every path that could be taken, before any run."),
            ("The value printed by a PRINT instruction", DYNAMIC, "Output is an effect of executing the instruction.")]
    items = [ui.Item(f"{label}:", (STATIC, DYNAMIC), key, why) for label, key, why in rows]
    items.append(ui.Item("What is the ForgeMachine you are about to operate?", ("an abstract model that gives the instructions meaning", "a simulation of a real CPU's registers and pipeline", "a compiler stage that rewrites the IR", "a physical device"),
                         "an abstract model that gives the instructions meaning", "Arc 11's machine is an abstract execution model: it has no registers, pipeline, cache or timing, and it is not a real processor."))
    solved = ui.choice_task(ctx.inst, "sd", items)
    ctx.complete_if(solved, "Separated static artifacts from dynamic execution events.")


def meet_machine(ctx: mk.Ctx) -> None:
    ctx.header("🖥️", "Meet ForgeMachine", "Here is the machine before it has done anything: its starting configuration. Its STATUS says whether it is still RUNNING (it has instructions left to execute), has HALTED (it finished normally), has FAULTED (an instruction could not execute) or has hit its STEP LIMIT (its step budget ran out). Read the panel, then answer from what you see.")
    _scope()
    p = ctx.prog(PID)
    s0 = M.initial_state(p)
    V.machine_state_panel(ctx.inst, p, s0, title="ForgeMachine - starting configuration", name="msp")
    items = [ui.Item("What is the pc at the start?", mk.pc_choices(p), str(s0.pc), "Execution starts at the first instruction."),
             ui.Item("What is the machine's status at the start?", tuple(MD.STATUS_TEXT[x] for x in MD.STATUSES), MD.STATUS_TEXT[s0.status], "Nothing has halted or failed yet, and the machine has work to do."),
             ui.Item("How many storage locations hold a value at the start?", mk.numeric_options(0, len(p.symbol_cells), 2), str(len(s0.storage)), "No instruction has stored anything yet."),
             ui.Item("How many temporaries have a value at the start?", mk.numeric_options(0, 1, 2), str(len(s0.temps)), "Temporaries are defined by instructions that have not run."),
             ui.Item("How many values has the machine printed so far?", mk.numeric_options(0, 1, 2), str(len(s0.output)), "Output only grows when PRINT executes."),
             ui.Item("How many instructions does this program contain?", mk.numeric_options(len(p), len(p) - 1, len(p) + 2), str(len(p)), "Count the positions in the listing.")]
    solved = ui.choice_task(ctx.inst, "meet", items)
    ctx.complete_if(solved, "Read the machine's starting configuration.")


def what_is_looked_at(ctx: mk.Ctx) -> None:
    ctx.header("👀", "What Is the Machine Looking At?", "The program counter (pc) names the position of the instruction the machine will execute next. Use the rail to read it.")
    p = ctx.prog(PID)
    s0 = M.initial_state(p)
    V.pc_rail(ctx.inst, p, s0, name="rail")
    past = M.step(p, M.set_pc(s0, len(p)))
    ends = past[0].status == MD.HALTED and past[1] is None
    texts = mk.instr_choices(p)
    items = [ui.Item("The pc is 0. Which instruction will the machine execute next?", texts, p.instructions[0].text(), "The pc is a position in the listing: position 0 is the first line."),
             ui.Item("The pc is 4. Which instruction will the machine execute next?", texts, p.instructions[4].text(), "Count positions from 0 down the listing."),
             ui.Item(f"The pc is {len(p)}, one past the last instruction. What does that mean?",
                     ("the machine executes position 0 again", "there is no instruction left: the machine has finished this program" if ends else "an error", "the machine executes the last instruction twice", "a fault"),
                     "there is no instruction left: the machine has finished this program", "Past the last position there is nothing left to fetch.")]
    solved = ui.choice_task(ctx.inst, "look", items)
    ctx.complete_if(solved, "Read the program counter.")


def predict_next_state(ctx: mk.Ctx) -> None:
    ctx.header("🔮", "Predict the Next State", "Before the machine moves, predict what its FIRST step will change. The machine's real answer stays hidden until you commit.")
    p = ctx.prog(PID)
    s0 = M.initial_state(p)
    s1, ev = M.step(p, s0)
    pool = mk.numeric_options(2, 1, 3, 0)
    items = [ui.PItem("After the first step the pc will be", mk.pc_choices(p), str(s1.pc)),
             ui.PItem(f"After the first step temporary {ev.writes[0].target} will hold", pool + (ui.UNDEFINED,), mk.vt(s1.temp_map().get(ev.writes[0].target))),
             ui.PItem("After the first step F0.slot0 will hold", pool + (ui.UNDEFINED,), mk.vt(s1.storage_map().get("F0.slot0")) if "F0.slot0" in s1.storage_map() else ui.UNDEFINED),
             ui.PItem("After the first step the output will be", (ui.NOTHING, "2", "3"), ui.NOTHING if not s1.output else ", ".join(s1.output_text()))]
    st.markdown(f"**The instruction about to execute (pc 0):** `{p.instructions[0].text()}`")
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.state_transition_lens(ctx.inst, M.run(p, None, M.DEFAULT_POLICY, max_new_steps=1), name="lens"))
    ctx.complete_if(solved, "Predicted a state transition and reconciled it with the machine.")


def take_first_step(ctx: mk.Ctx) -> None:
    ctx.header("👣", "Take the First Step", "Now operate the machine yourself. Press **Step** once and watch the state change.")
    p = ctx.prog(PID)
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.steps >= 1, goal_text="take one step", allow_run=False, show=lambda s: mk.show_machine(ctx, s))
    ctx.complete_if(ok, "Took the first step on the real machine.")


def state_difference(ctx: mk.Ctx) -> None:
    ctx.header("🔍", "State Difference Lens", "Take two steps, then compare the states before and after the LAST step you took.")
    p = ctx.prog(PID)
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.steps >= 2, goal_text="take two steps", allow_run=False, show=lambda s: mk.show_machine(ctx, s, rail=False))
    if not ok or len(sess.events) < 2:
        return
    run = mk.session_run(sess)
    V.state_transition_lens(ctx.inst, run, name="lens", step=len(run.events) - 1)
    before, after = run.states[-2], run.states[-1]
    last = run.events[-1]
    items = [ui.Item("Which machine fields changed in the last step? (select all)", mk.field_options(before, after), mk.fields_changed(before, after), "Compare the BEFORE and AFTER panels field by field; a field that is equal in both did not change.", multi=True),
             ui.Item("By how much did the pc change?", ("it did not change", "by 1", "it jumped to a label", "it went back to 0"), "by 1", "An ordinary instruction moves the pc to the next position."),
             ui.Item(f"Did `{last.instruction}` print anything?", ("yes", "no"), "yes" if last.output else "no", "Output only grows when PRINT executes.")]
    solved = ui.choice_task(ctx.inst, "diff", items)
    ctx.complete_if(solved, "Read the exact difference between two machine states.")


def one_transition(ctx: mk.Ctx) -> None:
    ctx.header("➡️", "One Instruction, One Transition", "Each step takes the machine from one state to the next: **S_t → S_(t+1)**. The instruction at the pc decides which transition happens.")
    p = ctx.prog(PID)
    run = M.execute(p)
    V.state_transition_lens(ctx.inst, run, name="lens")
    items = [ui.Item("To get from S_0 to S_3 the machine applies how many instructions?", mk.numeric_options(3, 2, 4), "3", "Each transition applies exactly one instruction, so three transitions apply three."),
             ui.Item("What decides which transition happens next?", ("the instruction at the pc", "the line number in the source", "the names of the labels", "the shape of the CFG"), "the instruction at the pc", "Think about what the machine fetches before it acts: the decision comes from one specific place, and it is not the source text, the labels or the graph."),
             ui.Item("How many distinct states exist after 4 completed transitions, counting S_0?", mk.numeric_options(5, 4, 6), "5", "S_0 plus one new state per transition."),
             ui.Item("The whole run of this program has how many transitions?", mk.numeric_options(len(run.events), len(run.events) - 1, len(run.events) + 1), str(len(run.events)), "One per executed instruction, up to the halt.")]
    solved = ui.choice_task(ctx.inst, "trans", items)
    ctx.complete_if(solved, "Connected execution to S_t → S_(t+1).")


def watch_another_step(ctx: mk.Ctx) -> None:
    ctx.header("🧪", "Watch Another Step", "The second instruction stores a value. Predict what it changes, then let the machine show you.")
    p = ctx.prog(PID)
    run = M.execute(p)
    ev = run.events[1]
    before, after = run.states[1], run.states[2]
    write = ev.writes[0]
    pool = mk.numeric_options(2, 1, 3, 0)
    items = [ui.PItem("This step will change the contents of", ("F0.slot0", "t0", "t1", "nothing"), write.target if write.target in ("F0.slot0", "t0", "t1") else "nothing"),
             ui.PItem("Afterwards that location will hold", pool + (ui.UNDEFINED,), mk.vt(write.after)),
             ui.PItem("Before the step that location held", pool + (ui.UNDEFINED,), mk.vt(write.before) if write.before is not None else ui.UNDEFINED),
             ui.PItem("The pc will move to", mk.pc_choices(p), str(after.pc))]
    st.markdown(f"**State before the step:** {mk.state_text(before)}  \n**Instruction about to execute (pc {before.pc}):** `{ev.instruction}`")
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.state_diff_matrix(ctx.inst, run, name="diff", step=1))
    ctx.complete_if(solved, "Predicted and watched a storage write.")


def trace_appears(ctx: mk.Ctx) -> None:
    ctx.header("📜", "The Trace Appears", "Run the whole program. As the machine executes it leaves a record of every step: the **execution trace**. The state is what the machine IS; the trace is what it DID.")
    p = ctx.prog(PID)
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.state.status == MD.HALTED, goal_text="run the program until it halts", show=lambda s: mk.show_machine(ctx, s, rail=False, panel=False))
    if not ok or sess.state.status != MD.HALTED:
        return
    run = mk.session_run(sess)
    V.execution_timeline(ctx.inst, run, name="tl")
    prints = [e for e in run.events if e.kind == "PRINT"]
    items = [ui.Item("How many events does the finished trace contain?", mk.numeric_options(len(run.events), len(run.events) - 1, len(run.events) + 2), str(len(run.events)), "One event per executed instruction."),
             ui.Item("Which event produced the program's output?", mk.step_choices(run), mk.step_label(prints[0]), "Only a PRINT puts a value into the output."),
             ui.Item("What does the trace record that the final machine state does NOT?", ("the order in which things happened", "the final output", "the final pc", "the final storage"), "the order in which things happened", "A final state shows where the machine ended; the trace shows how it got there.")]
    solved = ui.choice_task(ctx.inst, "trace", items)
    ctx.complete_if(solved, "Established the trace as execution history.")


def what_is_evidence(ctx: mk.Ctx) -> None:
    ctx.header("🔎", "What Counts as Evidence?", "A claim about execution is only as good as the trace events that support it. Pick the events that actually prove each claim.")
    p = ctx.prog(PID)
    run = M.execute(p)
    opts = mk.step_choices(run)
    stored = {mk.step_label(e) for e in run.events if e.kind in ("WRITE",)}
    read = {mk.step_label(e) for e in run.events if e.kind == "READ"}
    adds = {mk.step_label(e) for e in run.events if e.kind in ("BIN", "PRINT")}
    items = [ui.Item("Claim 1: \"The value 2 was stored in x's location, and then read back.\" Which events prove it? (select all)", opts, tuple(sorted(stored | read)),
                     "Evidence for a store followed by a read is the WRITE that stored the value and the READ that fetched it.", multi=True),
             ui.Item("Claim 2: \"The printed 3 was computed by adding, then printed.\" Which events prove it? (select all)", opts, tuple(sorted(adds)),
                     "Evidence for a computation that reached the output is the BIN that computed it and the PRINT that emitted it.", multi=True)]
    solved = ui.choice_task(ctx.inst, "evid", items)
    ctx.complete_if(solved, "Selected real trace evidence for behavioral claims.")


def new_program(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "New Program, Same Rule", "A program you have not seen, with no hints. The machine follows the same rule: one instruction, one transition. Predict the whole run.")
    p = ctx.prog("two_prints")
    ui.show_source(p.source)
    ui.show_program(p)
    run = M.execute(p)
    fin = run.final
    items = [ui.PItem("When the machine halts, the output will be", (ui.NOTHING, "5", "6", "5, 6", "6, 5"), ", ".join(fin.output_text())),
             ui.PItem("The number of completed steps at the halt will be", mk.numeric_options(fin.step_count, fin.step_count - 1, fin.step_count + 2), str(fin.step_count)),
             ui.PItem("At the end F0.slot0 will hold", mk.numeric_options(5, 6, 1) + (ui.UNDEFINED,), mk.vt(fin.storage_map()["F0.slot0"])),
             ui.PItem("At the halt the pc will be", mk.pc_choices(p), str(fin.pc))]
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.execution_timeline(ctx.inst, run, name="tl"))
    ctx.complete_if(solved, "Predicted a whole run of an unfamiliar program.")


def checkpoint_explain(ctx: mk.Ctx) -> None:
    ctx.header("✅", "Checkpoint: Explain the Step", "Reconstruct a complete machine state. After the first 4 steps of the program below, what does EVERY part of the machine hold?")
    p = ctx.prog(PID)
    run = M.execute(p)
    target = run.states[4]
    ui.show_source(p.source)
    ui.show_program(p)
    temps = tuple(sorted({e.writes[0].target for e in run.events if e.writes and e.writes[0].space == "temp"}, key=MD.temp_key))
    pool = ui.value_choices(*(v for _, v in run.final.storage), *(v for e in run.events for w in e.writes for v in (w.after,)))
    solved = ui.snapshot_task(ctx.inst, "snap", p, target, pc_options=mk.pc_choices(p), value_pool=pool, out_options=ui.output_choices(run.final.output_text()), temp_names=temps)
    ctx.complete_if(solved, "Reconstructed one complete machine state from the instructions.")
    mk.save_to_forge(ctx, principles=(("MACHINE_STATE", "Execution is a sequence of state transitions S_t -> S_(t+1), each decided by the instruction at the pc."),), model=True)


MODES = {"static_or_running": static_or_running, "meet_machine": meet_machine, "what_is_looked_at": what_is_looked_at, "predict_next_state": predict_next_state, "take_first_step": take_first_step,
         "state_difference": state_difference, "one_transition": one_transition, "watch_another_step": watch_another_step, "trace_appears": trace_appears, "what_is_evidence": what_is_evidence,
         "new_program": new_program, "checkpoint_explain": checkpoint_explain}
render, is_complete = mk.component(NAMESPACE, MODES)
