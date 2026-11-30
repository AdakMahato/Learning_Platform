"""Mission 11.7 "Run the Whole Machine": the entire pipeline, from source text to observable output.

Stage modes (config["mode"]):

    source_to_machine 11.7.1    inspect_ir 11.7.2        inspect_storage 11.7.3     initialize_machine 11.7.4
    step_first_half   11.7.5    run_to_breakpoint 11.7.6 live_snapshot   11.7.7     actual_path        11.7.8
    compare_output    11.7.9    reset_replay 11.7.10     second_program  11.7.11    execution_report   11.7.12

SOURCE -> tokens -> tree -> meaning -> information flow -> ForgeIR -> storage map -> ForgeMachine -> trace -> output. Every arrow was built in an earlier arc; this mission
runs them together. One source statement is NOT one IR instruction and NOT one machine step.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc11_compare as C
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_mission_kit as mk
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_paths as PA
from components.compiler_construction import cc_arc11_profile as P11
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc11_ui as ui
from components.compiler_construction import cc_arc11_visuals as V

NAMESPACE = "cc_arc11_m7"
PID = "flag_branch"
YES, NO = "yes", "no"
PIPELINE = (("src", "ForgeLang source text"), ("lex", "Lexer: characters become tokens"), ("parse", "Parser: tokens become a syntax tree"), ("sem", "Semantic analysis: names and types are resolved"),
            ("flow", "Attribute and flow analysis"), ("ir", "ForgeIR: instructions with temporaries and labels"), ("store", "Runtime storage map: symbols and temporaries get locations"),
            ("mach", "ForgeMachine: executes the instructions one at a time"), ("trace", "Execution trace: the record of every step"), ("out", "Observable output"))


def _line_of(source: str, pos: int) -> int:
    return source.count(chr(10), 0, pos) + 1


def _line_range(source: str, line: int) -> tuple[int, int]:
    starts = [0]
    for i, ch in enumerate(source):
        if ch == chr(10):
            starts.append(i + 1)
    end = starts[line] - 1 if line < len(starts) else len(source)
    return starts[line - 1], end


def source_to_machine(ctx: mk.Ctx) -> None:
    ctx.header("🏭", "From Source to Machine", "You have built every stage of a compiler pipeline across ten arcs. Now put them in the order a program actually travels through them, ending in execution.")
    st.caption(mk.SCOPE_NOTE)
    items = [(k, label) for k, label in reversed(PIPELINE)]
    solved = ui.arrange_task(ctx.inst, "pipe", items, [k for k, _ in PIPELINE], hint="Each stage consumes what the previous one produced: text, tokens, a tree, a meaning, instructions, locations, then execution.")
    ctx.complete_if(solved, "Ordered the whole pipeline from source to output.")


def inspect_ir(ctx: mk.Ctx) -> None:
    ctx.header("🔬", "Inspect the Generated IR", "This is the program the machine will execute. Compare the source with the instructions Arc 9 produced for it.")
    p = ctx.prog(PID)
    src = p.source
    ui.show_source(src)
    ui.show_program(p)
    line1 = _line_range(src, 1)
    n_line1 = sum(1 for i in p.instructions if i.prov and i.prov.span and line1[0] <= i.prov.span[0] and i.prov.span[1] <= line1[1])
    write_k = [i for i in p.instructions if i.kind == "WRITE"][-1]
    items = [ui.Item("How many IR instructions does this source become?", mk.numeric_options(len(p), len(p) - 2, len(p) + 3), str(len(p)), "Count the listing."),
             ui.Item("Which source line does the WRITE `" + write_k.text() + "` come from?", ("1", "2", "3", "4", "5", "6"), str(_line_of(src, write_k.prov.span[0])), "Arc 9 records provenance: each instruction knows the source span it came from."),
             ui.Item("How many IR instructions come from the single source line `bool flag = 3 > 1;`?", mk.numeric_options(n_line1, 1, 2, 8), str(n_line1), "A computation and a store become several instructions."),
             ui.Item("Is one source statement always one IR instruction?", (YES, NO), NO, "One statement can lower to several instructions; and some instructions (labels, jumps) come from structure, not a statement of their own."),
             ui.Item("Is every IR instruction the translation of one whole source statement?", (YES, NO), NO, "Some instructions are parts of a statement's computation (a CONST or a READ), and labels and jumps come from the shape of an if, not from a statement of their own.")]
    solved = ui.choice_task(ctx.inst, "ir", items)
    ctx.complete_if(solved, "Related source statements to the IR they became.")


def inspect_storage(ctx: mk.Ctx) -> None:
    ctx.header("🗺️", "Inspect the Storage Map", "Arc 10 gave every symbol and temporary a home. The machine will use exactly this binding.")
    p = ctx.prog(PID)
    rt = PR.prepare(p.source).runtime
    ui.show_source(p.source)
    st.dataframe([{"Symbol": sid, "Spelled": rt.input.symbol(sid).name, "Location": cell} for sid, cell in p.symbol_cells], hide_index=True, width="stretch")
    s5 = next(sid for sid, c in p.symbol_cells if c == "F0.slot1")
    items = [ui.Item("Where does the symbol spelled `flag` live?", tuple(c for _, c in p.symbol_cells), next(c for sid, c in p.symbol_cells if rt.input.symbol(sid).name == "flag"), "Read the storage map."),
             ui.Item("Which symbol lives at F0.slot1?", tuple(s for s, _ in p.symbol_cells), s5, "Read the storage map row for F0.slot1."),
             ui.Item("How many temporaries have their own cell?", mk.numeric_options(len(p.temp_cells), 3, 9), str(len(p.temp_cells)), "One cell per temporary the IR defines."),
             ui.Item("Does the storage map say what value a location holds?", (YES, NO), NO, "It says WHERE things live; values appear only while the machine runs.")]
    solved = ui.choice_task(ctx.inst, "map", items)
    ctx.complete_if(solved, "Read the storage binding the machine will use.")


def initialize_machine(ctx: mk.Ctx) -> None:
    ctx.header("🔌", "Initialize the Machine", "Before the first step, the machine is built from the IR and the storage map. Check what it starts with and what must already be true.")
    p = ctx.prog(PID)
    s0 = M.initial_state(p)
    V.machine_state_panel(ctx.inst, p, s0, title="Initial machine", name="msp")
    touched = {o.sid for i in p.instructions for o in i.symbols_touched()}
    bound = touched <= {s for s, _ in p.symbol_cells}
    items = [ui.Item("The initial pc is", mk.pc_choices(p), str(s0.pc), "Execution starts at the first instruction."),
             ui.Item("Which storage locations exist in the machine's binding? (select all)", tuple(f"F0.slot{i}" for i in range(4)), tuple(c for _, c in p.symbol_cells), "One location per symbol in the storage map.", multi=True),
             ui.Item("How many of those locations hold a value at the start?", mk.numeric_options(0, 1, 2), str(len(s0.storage)), "Nothing has been stored yet."),
             ui.Item("What must be true of the storage map before the machine can run these instructions?", ("it gives a location to every symbol the instructions name", "it gives a value to every symbol", "it contains the output", "it is empty"),
                     "it gives a location to every symbol the instructions name" if bound else "it is empty", "A READ or WRITE names a symbol; the machine must know where that symbol lives.")]
    solved = ui.choice_task(ctx.inst, "init", items)
    ctx.complete_if(solved, "Checked the machine's initial configuration and binding.")


def step_first_half(ctx: mk.Ctx) -> None:
    ctx.header("👣", "Step Through the First Half", "Step the machine through the first half of the program yourself, then read where it is.")
    p = ctx.prog(PID)
    full = M.execute(p)
    half = full.final.step_count // 2
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.steps >= half, goal_text=f"take {half} steps (half of the {full.final.step_count} the whole run needs)", allow_run=False, show=lambda s: mk.show_machine(ctx, s))
    if not ok or sess.steps < half:
        return
    at = full.states[half]
    items = [ui.Item(f"After {half} steps, what is the pc?", mk.pc_choices(p), str(at.pc), "Read the pc from the machine panel."),
             ui.Item("What does F0.slot0 (the symbol `flag`) hold?", ("true", "false", ui.UNDEFINED), mk.vt(at.storage_map().get("F0.slot0")) if "F0.slot0" in at.storage_map() else ui.UNDEFINED, "Read the storage table."),
             ui.Item("What has been printed so far?", (ui.NOTHING, "4", "0"), ", ".join(at.output_text()) or ui.NOTHING, "Read the output panel."),
             ui.Item("Has the machine finished?", (YES, NO), YES if at.status != MD.RUNNING else NO, "Read the status.")]
    solved = ui.choice_task(ctx.inst, "half", items)
    ctx.complete_if(solved, "Stepped through the first half of an integrated run.")


def run_to_breakpoint(ctx: mk.Ctx) -> None:
    ctx.header("⏸️", "Run to a Breakpoint", "Put a breakpoint on the PRINT instruction and press Run. The machine runs until just BEFORE it.")
    p = ctx.prog(PID)
    full = M.execute(p)
    pc_print = next(e.pc_before for e in full.events if e.kind == "PRINT")
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.state.pc == pc_print and s.state.running, goal_text=f"pause the machine before the PRINT (pc {pc_print}) with a breakpoint", breakpoints=True, show=lambda s: mk.show_machine(ctx, s))
    if not ok:
        return
    before = full.states[next(e.step for e in full.events if e.pc_before == pc_print)]
    items = [ui.Item("Why did the machine stop?", ("a breakpoint pauses it BEFORE the instruction executes", "the program finished", "a fault occurred", "the step budget ran out"), "a breakpoint pauses it BEFORE the instruction executes", "Breakpoints are execution controls, not part of the program."),
             ui.Item("What has been printed so far?", (ui.NOTHING, "4", "0"), ", ".join(before.output_text()) or ui.NOTHING, "The PRINT has not executed yet."),
             ui.Item("What is the status?", tuple(MD.STATUS_TEXT[x] for x in MD.STATUSES), MD.STATUS_TEXT[before.status], "The machine can continue."),
             ui.Item("How many steps had completed?", mk.numeric_options(before.step_count, before.step_count - 2, before.step_count + 2), str(before.step_count), "Read the completed-steps counter.")]
    solved = ui.choice_task(ctx.inst, "bp", items)
    ctx.complete_if(solved, "Ran to a breakpoint and read the paused machine.")


def live_snapshot(ctx: mk.Ctx) -> None:
    ctx.header("📸", "Inspect a Live State Snapshot", "The machine is paused just before the PRINT. Reconstruct its complete state from the program, then check it.")
    p = ctx.prog(PID)
    full = M.execute(p)
    k = next(e.step for e in full.events if e.kind == "PRINT")
    ui.show_program(p)
    target = full.states[k]
    temps = tuple(sorted({e.writes[0].target for e in full.events if e.writes and e.writes[0].space == "temp"}, key=MD.temp_key))
    pool = ui.value_choices(*(w.after for e in full.events for w in e.writes))
    solved = ui.snapshot_task(ctx.inst, "snap", p, target, pc_options=mk.pc_choices(p), value_pool=pool, out_options=ui.output_choices(full.final.output_text()), temp_names=temps)
    ctx.complete_if(solved, "Reconstructed a live machine snapshot.")


def actual_path(ctx: mk.Ctx) -> None:
    ctx.header("🛤️", "Follow the Actual Path", "List the blocks the machine actually ran through, in order, and say which control-flow edges it took.")
    p = ctx.prog(PID)
    an = P11.analyze_program(p)
    V.cfg_pathfinder(ctx.inst, an, name="cfg")
    ids = [b.id for b in an.cfg.blocks]
    sq = ui.sequence_task(ctx.inst, "blocks", ids, list(PA.block_path(an.run, an.cfg)), label="Next block executed", noun="block path")
    items = [ui.Item("Which edges did the run take? (select all)", tuple(f"{a} → {b} [{k}]" for a, b, k in an.paths.possible), tuple(f"{a} → {b} [{k}]" for a, b, k in sorted(set(an.paths.executed))), "An edge counts only if the trace moved that way.", multi=True)]
    ok2 = ui.choice_task(ctx.inst, "edges", items)
    ctx.complete_if(sq and ok2, "Followed the executed block path and its edges.")


def compare_output(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Compare Output With Source Meaning", "The source program has a meaning of its own. Predict it, then see whether the machine's execution reproduces it.")
    p = ctx.prog(PID)
    run = M.execute(p)
    cmp = C.compare_with_source(p, run)
    ui.show_source(p.source)
    items = [ui.PItem("The source program's meaning (its output) is", ("0", "4", "true", "4, 0"), ", ".join(cmp.expected_output)),
             ui.PItem("The machine's output is", ("0", "4", "true", "4, 0"), ", ".join(run.output)),
             ui.PItem("Do the machine's output and status match the source-level behavior?", (YES, NO), YES if cmp.match else NO)]

    def reveal() -> None:
        st.markdown(f"**Source-level:** {list(cmp.expected_output)} · **Machine:** {list(cmp.actual_output)} · **Result:** {'match' if cmp.match else cmp.detail}")
        st.caption(cmp.scope)

    solved = ui.prediction_task(ctx.inst, "cmp", items, reveal=reveal)
    ctx.complete_if(solved, "Compared machine behavior with source-level meaning.")


def reset_replay(ctx: mk.Ctx) -> None:
    ctx.header("🔄", "Reset and Replay", "Run to the end, then Reset and replay. Because the machine is deterministic, the replay must match the first run exactly.")
    p = ctx.prog(PID)

    def goal(s: ui.Session) -> bool:
        acts = ui.state(ctx.inst).get("m", {}).get("actions", [])
        runs = [i for i, a in enumerate(acts) if a[0] == "run"]
        return len(runs) >= 2 and any(a[0] == "reset" for a in acts[runs[0]:runs[-1]]) and s.state.status == MD.HALTED

    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, goal, goal_text="run to the end, Reset, and run again until it halts", show=lambda s: mk.show_machine(ctx, s, rail=False))
    if not ok:
        return
    first, again = M.execute(p), M.replay(p)
    items = [ui.Item("Is the replayed trace identical to the first run's?", (YES, NO), YES if C.compare_runs(first, again).trace_equal else NO, "Same program, same binding, same rules, same starting state."),
             ui.Item("Do both runs share the same path fingerprint?", (YES, NO), YES if PA.path_fingerprint(first) == PA.path_fingerprint(again) else NO, "The executed pcs are identical."),
             ui.Item("Did Reset change the program or the storage map?", (YES, NO), NO, "Reset only restores the machine's starting state."),
             ui.Item("What happens if you press Run on a HALTED machine without Reset?", ("nothing runs: a halted machine does not execute again", "it runs again from the start", "it faults", "it prints twice"), "nothing runs: a halted machine does not execute again", "A machine that is not RUNNING never executes until it is reset.")]
    solved = ui.choice_task(ctx.inst, "rr", items)
    ctx.complete_if(solved, "Reset and replayed an integrated run.")


def second_program(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "Switch to a Second Program", "A different program, no hints, same machine. Predict its whole run.")
    p = ctx.prog("calc")
    ui.show_source(p.source)
    run = M.execute(p)
    an = P11.analyze_program(p)
    items = [ui.PItem("The program will print", ("0", "16", "18", "15"), ", ".join(run.output)),
             ui.PItem("The number of completed steps will be", mk.numeric_options(run.final.step_count, run.final.step_count - 2, run.final.step_count + 3), str(run.final.step_count)),
             ui.PItem("How many conditional branches will execute?", mk.numeric_options(0, 1, 2), str(sum(1 for e in run.events if e.branch is not None))),
             ui.PItem("The machine will end", tuple(MD.STATUS_TEXT[x] for x in MD.STATUSES), MD.STATUS_TEXT[run.final.status])]
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.execution_dossier(ctx.inst, an, name="dossier"))
    ctx.complete_if(solved, "Predicted a second program's integrated run.")


def execution_report(ctx: mk.Ctx) -> None:
    ctx.header("📋", "Integrated Execution Evidence Report", "Fill in the evidence report for the whole run of the program: from the execution to the comparison with the source.")
    p = ctx.prog(PID)
    an = P11.analyze_program(p)
    V.execution_dossier(ctx.inst, an, name="dossier")
    run = an.run
    ids = tuple(b.id for b in an.cfg.blocks)
    items = [ui.Item("Final status of the run", tuple(MD.STATUS_TEXT[x] for x in MD.STATUSES), MD.STATUS_TEXT[run.final.status], "Read the status."),
             ui.Item("Output printed", ("0", "4", "true", ui.NOTHING), ", ".join(run.output) or ui.NOTHING, "Read the output."),
             ui.Item("Completed steps", mk.numeric_options(run.final.step_count, run.final.step_count - 3, run.final.step_count + 2), str(run.final.step_count), "Read the counter."),
             ui.Item("Blocks the machine executed (select all)", ids, tuple(an.paths.blocks_executed), "The blocks the executed path entered.", multi=True),
             ui.Item("Does the machine's behavior match the source-level behavior?", (YES, NO), YES if an.source.match else NO, "The comparison covers ordered output, final status and final symbol values.")]
    solved = ui.choice_task(ctx.inst, "rep", items)
    ctx.complete_if(solved, "Reconciled a whole execution with the source's expected behavior.")
    mk.save_to_forge(ctx, principles=(("SOURCE_IR_EXECUTION", "A program's behavior is checked by executing its IR on the machine over its storage map and comparing with the source-level meaning."),), model=True, verified=("cc11_flag_branch", p.source))


MODES = {"source_to_machine": source_to_machine, "inspect_ir": inspect_ir, "inspect_storage": inspect_storage, "initialize_machine": initialize_machine, "step_first_half": step_first_half,
         "run_to_breakpoint": run_to_breakpoint, "live_snapshot": live_snapshot, "actual_path": actual_path, "compare_output": compare_output, "reset_replay": reset_replay,
         "second_program": second_program, "execution_report": execution_report}
render, is_complete = mk.component(NAMESPACE, MODES)
