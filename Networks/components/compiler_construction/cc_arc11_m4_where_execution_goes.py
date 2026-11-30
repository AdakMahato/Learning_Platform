"""Mission 11.4 "Where Does Execution Go?": the program counter and control transfer.

Stage modes (config["mode"]):

    pc_pointer        11.4.1    next_is_plus_one 11.4.2     label_position  11.4.3    follow_fallthrough 11.4.4
    take_a_jump       11.4.5    predict_destination 11.4.6  jump_over_code  11.4.7    label_vs_position  11.4.8
    off_by_one        11.4.9    control_trace    11.4.10    presence_vs_execution 11.4.11   repair_pc_story 11.4.12

The pc names a POSITION in the instruction list. Ordinary instructions hand control to the next position (fall-through); JUMP and CJUMP hand it to the position of a
label. A label is a NAME; the pc only ever holds a NUMBER.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_faults as FL
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_mission_kit as mk
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_ui as ui
from components.compiler_construction import cc_arc11_visuals as V

NAMESPACE = "cc_arc11_m4"
YES, NO = "yes", "no"
EXEC, NEVER = "executed", "present but never executed"


def pc_pointer(ctx: mk.Ctx) -> None:
    ctx.header("👉", "The PC Is a Pointer to Work", "The program counter is not a value the program computes and not a source line: it is the POSITION of the next instruction in the list.")
    p = ctx.prog("branch_then")
    run = M.execute(p)
    ui.show_source(p.source)
    V.pc_rail(ctx.inst, p, run.states[4], run, name="rail")
    cj = [e for e in run.events if e.pc_before == 5]
    items = [ui.Item("What is the pc after 4 completed steps?", mk.pc_choices(p), str(run.states[4].pc), "Each ordinary step moves the pc forward by one."),
             ui.Item("The pc is 3. Which instruction will the machine execute next?", mk.instr_choices(p), p.instructions[3].text(), "Position 3 in the listing."),
             ui.Item("How many times does the machine execute the instruction at position 5 in this run?", mk.numeric_options(len(cj), 0, 2), str(len(cj)), "Count the trace events whose pc was 5."),
             ui.Item("Is the pc the number of the SOURCE line being run?", (YES, NO), NO, "One source statement becomes several instructions, so the pc and the source line number are different things.")]
    solved = ui.choice_task(ctx.inst, "ptr", items)
    ctx.complete_if(solved, "Read the pc as a position in the instruction list.")


def next_is_plus_one(ctx: mk.Ctx) -> None:
    ctx.header("➕", "Next Means +1... Usually", "Most instructions simply hand control to the next position. Which ones always do?")
    p = ctx.prog("branch_then")
    run = M.execute(p)
    ui.show_program(p)
    always = tuple(k for k in ir.KINDS if mk.kind_effects(k)["pc"] == "pc + 1")
    firstfive = sum(1 for e in run.events[:5] if e.pc_after == e.pc_before + 1)
    items = [ui.Item("Which instruction kinds ALWAYS move the pc to the next position? (select all)", ir.KINDS, always, "A kind moves the pc by one unless its job is to transfer control.", multi=True),
             ui.Item("Of the first 5 steps of this run, how many moved the pc by exactly 1?", mk.numeric_options(firstfive, 3, 4), str(firstfive), "Look at pc before and pc after for each of the first five events."),
             ui.Item("Starting at pc 3, an ordinary instruction leaves the pc at", mk.pc_choices(p), "4", "pc + 1."),
             ui.Item("Does every instruction increment the pc?", (YES, NO), NO if any(e.pc_after != e.pc_before + 1 for e in run.events) else YES, "Compare pc before and pc after across the whole trace.")]
    solved = ui.choice_task(ctx.inst, "plus", items)
    ctx.complete_if(solved, "Separated fall-through from control transfer.")


def label_position(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "Label to Position", "A jump names a LABEL, but the machine moves the pc to a POSITION. The machine resolves each label name to the position of the LABEL instruction that declares it.")
    p = ctx.prog("branch_then")
    labels = p.labels()
    V.pc_rail(ctx.inst, p, M.initial_state(p), name="rail")
    names = tuple(sorted(labels))
    items = [ui.Item(f"At which position is the LABEL instruction named {n}?", mk.pc_choices(p), str(labels[n]), "Find the LABEL line in the listing and read its position.") for n in names]
    items.append(ui.Item("A label's position is the position of", ("the LABEL instruction that names it", "the first instruction of the program", "the instruction that jumps to it", "the value of a temporary"), "the LABEL instruction that names it", "The machine builds its label table from the LABEL instructions."))
    solved = ui.choice_task(ctx.inst, "lab", items)
    ctx.complete_if(solved, "Resolved labels to positions.")


def follow_fallthrough(ctx: mk.Ctx) -> None:
    ctx.header("⬇️", "Follow the Fall-Through", "Until a control instruction intervenes, execution falls through one position at a time. List the pcs the machine executes, in order, from the start up to and including the CJUMP.")
    p = ctx.prog("branch_then")
    run = M.execute(p)
    ui.show_program(p)
    k = next(e.step for e in run.events if e.kind == "CJUMP")
    expected = [str(e.pc_before) for e in run.events[:k + 1]]
    solved = ui.sequence_task(ctx.inst, "seq", list(mk.pc_choices(p, 0)), expected, label="Next pc executed", noun="pc sequence")
    ctx.complete_if(solved, "Followed fall-through up to a control instruction.")


def take_a_jump(ctx: mk.Ctx) -> None:
    ctx.header("🦘", "Take a JUMP", "This IR-level program has an unconditional JUMP. Step through it and watch the pc move somewhere other than the next position.")
    p = ctx.prog("jump_over")
    ui.show_program(p)
    full = M.execute(p)
    k = next(e.step for e in full.events if e.kind == "JUMP")
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.steps >= k + 1, goal_text=f"step until the JUMP has executed (step {k})", allow_run=False, show=lambda s: mk.show_machine(ctx, s, panel=False))
    if not ok or len(sess.events) <= k:
        return
    run = mk.session_run(sess)
    ev = run.events[k]
    skipped = tuple(str(n) for n in range(ev.pc_before + 1, ev.pc_after))
    items = [ui.Item("Where did the pc go after the JUMP?", mk.pc_choices(p), str(ev.pc_after), "The pc became the position of the target label."),
             ui.Item("Which positions did the machine skip over? (select all)", mk.pc_choices(p, 0), skipped, "Positions strictly between the JUMP and its target were not executed.", multi=True),
             ui.Item("Did the JUMP compute or change any value?", (YES, NO), YES if ev.writes else NO, "A JUMP only redirects control.")]
    solved = ui.choice_task(ctx.inst, "jump", items)
    ctx.complete_if(solved, "Took a JUMP on the real machine.")


def predict_destination(ctx: mk.Ctx) -> None:
    ctx.header("🎯", "Predict the Destination", "Before the machine moves, predict where this JUMP will send it.")
    p = ctx.prog("diamond")
    run = M.execute(p)
    ev = [e for e in run.events if e.kind == "JUMP"][0]
    k = ev.step
    ui.show_program(p)
    st.markdown(f"**State before:** {mk.state_text(run.states[k])}  \n**Instruction about to execute (pc {ev.pc_before}):** `{ev.instruction}`")
    between = ev.pc_after - ev.pc_before - 1
    items = [ui.PItem("After the JUMP the pc will be", mk.pc_choices(p), str(ev.pc_after)),
             ui.PItem("The next instruction the machine executes will be", mk.instr_choices(p), p.instructions[ev.pc_after].text()),
             ui.PItem("How many instructions lie between the JUMP and its target (and so are passed over)?", mk.numeric_options(between, 1, 5), str(between)),
             ui.PItem("Will the machine execute the instruction directly after the JUMP?", (YES, NO), YES if run.events[k + 1].pc_before == ev.pc_before + 1 else NO)]
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.pc_rail(ctx.inst, p, run.states[k + 1], run, name="rail"))
    ctx.complete_if(solved, "Predicted a control transfer's destination.")


def jump_over_code(ctx: mk.Ctx) -> None:
    ctx.header("🛤️", "Jump Over Code", "Code can be PRESENT in the program and still never run. Use this IR-level program to see the difference.")
    p = ctx.prog("jump_over")
    run = M.execute(p)
    V.pc_rail(ctx.inst, p, run.final, run, name="rail")
    never = tuple(str(n) for n in range(len(p)) if n not in set(run.path))
    never_instr = tuple(p.instructions[int(n)].text() for n in never)
    items = [ui.Item("Which instructions are in the program but never execute? (select all)", mk.instr_choices(p), never_instr, "Compare the listing with the executed pcs on the rail.", multi=True),
             ui.Item("How many instructions does the program contain?", mk.numeric_options(len(p), len(run.events), 7), str(len(p)), "Count the listing."),
             ui.Item("How many instructions did the machine execute?", mk.numeric_options(len(run.events), len(p), 3), str(len(run.events)), "Count the trace events."),
             ui.Item("Does a printed value in the listing prove that value was printed?", (YES, NO), NO, "Presence in the listing is static; only the trace shows what ran.")]
    solved = ui.choice_task(ctx.inst, "over", items)
    ctx.complete_if(solved, "Separated code that is present from code that runs.")


def label_vs_position(ctx: mk.Ctx) -> None:
    ctx.header("🔤", "A Label Is a Name, a Position Is a Number", "The JUMP names a label. What does the pc actually hold afterwards, and what does the machine execute when it gets there?")
    p = ctx.prog("jump_over")
    run = M.execute(p)
    ev = [e for e in run.events if e.kind == "JUMP"][0]
    arrive = run.events[ev.step + 1]
    target = ev.instruction.split(" ")[1]
    items = [ui.Item(f"The JUMP names the label {target}. After the JUMP the pc holds:", (f"the text {target}", f"the position of the LABEL instruction named {target}", "the value of a temporary", "position 0"),
                     f"the position of the LABEL instruction named {target}" if ev.pc_after == p.labels()[target] else "position 0", "A pc is always a number: a position in the instruction list."),
             ui.Item("When the pc arrives at that position, what does the machine execute there?", ("a LABEL instruction (it only advances the pc)", "the instruction after the label, skipping the label", "nothing", "a fault"),
                     "a LABEL instruction (it only advances the pc)" if arrive.kind == "LABEL" and arrive.pc_before == ev.pc_after else "nothing", "The target position holds the LABEL instruction itself; executing it is a step like any other."),
             ui.Item("Which of these is a NUMBER the machine stores?", ("the pc", "the label name", "the source line", "the label text in the JUMP"), "the pc", "The pc holds a position; label names are text in the instructions.")]
    solved = ui.choice_task(ctx.inst, "lv", items)
    ctx.complete_if(solved, "Separated a label's name from its position.")


def off_by_one(ctx: mk.Ctx) -> None:
    ctx.header("🔧", "Find the Off-by-One Fault", "Someone wrote down what they CLAIM this run did. One step's pc-after is wrong by one. Compare the claim with the program and find it.")
    p = ctx.prog("branch_then")
    run = M.execute(p)
    ui.show_program(p)
    bad = [e for e in run.events if e.kind == "JUMP"][0]
    rows = [{"Step": e.step, "pc": e.pc_before, "Instruction": e.instruction, "Claimed pc after": (e.pc_after + 1) if e.step == bad.step else e.pc_after} for e in run.events]
    st.markdown("**The claimed trace**")
    st.dataframe(rows, hide_index=True, width="stretch")
    items = [ui.Item("Which step's 'pc after' is wrong?", tuple(f"step {e.step}" for e in run.events), f"step {bad.step}", "Re-derive each pc-after from the instruction: ordinary steps add one; a JUMP goes to its label's position."),
             ui.Item("What should that pc-after be?", mk.pc_choices(p), str(bad.pc_after), "Find the target label's position in the listing."),
             ui.Item("The wrong claim lands the pc on", ("the LABEL instruction itself", "the instruction after the LABEL", "an unrelated position", "the JUMP again"), "the instruction after the LABEL", "One too many: it skips past the label's own position.")]
    solved = ui.choice_task(ctx.inst, "off", items)
    ctx.complete_if(solved, "Found an off-by-one in a claimed control transfer.")


def control_trace(ctx: mk.Ctx) -> None:
    ctx.header("🗺️", "Construct a Control-Flow Trace", "Execute this program in your head and list EVERY pc it executes, in order. Remember which branch the condition selects.")
    p = ctx.prog("join_only")
    run = M.execute(p)
    ui.show_source(p.source)
    ui.show_program(p)
    solved = ui.sequence_task(ctx.inst, "ctl", list(mk.pc_choices(p, 0)), [str(x) for x in run.path], label="Next pc executed", noun="pc sequence")
    ctx.complete_if(solved, "Constructed a control-flow trace.")


def presence_vs_execution(ctx: mk.Ctx) -> None:
    ctx.header("👻", "Reachability vs Presence", "Present in the program is not the same as executed. Classify every instruction of this IR-level program for the run the machine actually performed.")
    p = ctx.prog("jump_over")
    run = M.execute(p)
    ui.show_program(p)
    rows = [(str(n), f"pc {n}: {i.text()}") for n, i in enumerate(p.instructions)]
    truth = {(str(n), "ran"): EXEC if n in set(run.path) else NEVER for n in range(len(p))}
    solved = ui.grid_task(ctx.inst, "ran", rows, [("ran", "in this run", (EXEC, NEVER))], truth, principle="Only an instruction whose position appears in the executed path ran.")
    ctx.complete_if(solved, "Classified present versus executed.")


def repair_pc_story(ctx: mk.Ctx) -> None:
    ctx.header("🛠️", "Repair the Broken PC Story", "This program's JUMP now goes to the wrong place, so the machine runs code it should skip. Diagnose where the broken execution first differs from the expected one, then repair it with ONE instruction edit and let the real machine re-run it.")
    canon = ctx.prog("branch_then")
    broken = FL.inject(canon, FL.WRONG_JUMP_TARGET)
    ui.show_source(canon.source, "SOURCE (the intended meaning)")
    solved, _ = ui.machine_repair_task(ctx.inst, "fix", canon, broken)
    ctx.complete_if(solved, "Repaired a broken control transfer and verified it on the machine.")
    mk.incident_from_log(ctx, "cc11_wrong_target", "A Jump Landed in the Wrong Place", "OUTPUT_MISMATCH", "fix", source=canon.source, construct="JUMP L_end0",
                         invariant=MD.FAULT_INVARIANT[MD.EXECUTION_LABEL_ERROR], assumption="The JUMP target was fine because the program still halted.",
                         takeaway="A program can halt normally and still be wrong: compare the executed path with the intended one.")


MODES = {"pc_pointer": pc_pointer, "next_is_plus_one": next_is_plus_one, "label_position": label_position, "follow_fallthrough": follow_fallthrough, "take_a_jump": take_a_jump,
         "predict_destination": predict_destination, "jump_over_code": jump_over_code, "label_vs_position": label_vs_position, "off_by_one": off_by_one, "control_trace": control_trace,
         "presence_vs_execution": presence_vs_execution, "repair_pc_story": repair_pc_story}
render, is_complete = mk.component(NAMESPACE, MODES)
