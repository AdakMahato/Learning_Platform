"""Mission 11.3 "Watch the State Change": what machine state IS, how to read a state difference, and why replay is deterministic.

Stage modes (config["mode"]):

    one_value_one_location 11.3.1   storage_is_state 11.3.2     temps_are_state 11.3.3   output_is_state 11.3.4
    control_is_state       11.3.5   build_snapshot   11.3.6     compare_states  11.3.7   unchanged_fields 11.3.8
    read_vs_write          11.3.9   diff_detective   11.3.10    replay_steps    11.3.11  prove_determinism 11.3.12

Machine state = pc + status + storage + temporaries + output (+ the step count). Everything the machine will do next depends only on its state and the program.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_faults as af
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_compare as C
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_mission_kit as mk
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc11_ui as ui
from components.compiler_construction import cc_arc11_visuals as V

NAMESPACE = "cc_arc11_m3"
YES, NO = "yes", "no"


def _cells(p: MD.ExecutionProgram) -> tuple[str, ...]:
    return tuple(c for _, c in p.symbol_cells)


def _holding(state: MD.MachineState, value) -> str:
    return next(c for c, v in state.storage if v == value and type(v) is type(value))


def one_value_one_location(ctx: mk.Ctx) -> None:
    ctx.header("📍", "One Value, One Location", "Two variables spelled `x`. The machine does not see spellings: it sees LOCATIONS, and each location holds one value at a time.")
    p = ctx.prog("shadow")
    run = M.execute(p)
    ui.show_source(p.source)
    ui.show_program(p)
    V.machine_state_panel(ctx.inst, p, run.final, title="The machine after the run", name="msp")
    syms = PR.prepare(p.source).runtime.input.symbols
    n_x = sum(1 for s in syms if s.name == "x")
    read4 = run.events[4]
    items = [ui.Item("After the program halts, which location holds 20?", _cells(p), _holding(run.final, 20), "Find the value 20 in the storage table."),
             ui.Item("After the program halts, which location holds 10?", _cells(p), _holding(run.final, 10), "The outer x was never overwritten."),
             ui.Item("How many different locations does the machine use for variables spelled `x`?", mk.numeric_options(n_x, 1, 3), str(n_x), "Each declaration is a separate symbol with its own location."),
             ui.Item(f"Which location did `{read4.instruction}` read?", _cells(p), read4.reads[0][0].split("@")[1], "The READ names a symbol; the storage map says where it lives.")]
    solved = ui.choice_task(ctx.inst, "loc", items)
    ctx.complete_if(solved, "Separated locations from spellings and from values.")


def storage_is_state(ctx: mk.Ctx) -> None:
    ctx.header("🗄️", "Storage Is Part of State", "Storage is one part of the machine's state: the values currently held at the locations. Use the machine's states after 4 and 8 steps.")
    p = ctx.prog("alloc")
    run = M.execute(p)
    ui.show_program(p)
    V.machine_state_panel(ctx.inst, p, run.states[8], title="The machine after 8 completed steps", name="msp")
    w = next(e for e in run.events if e.kind == "WRITE")
    items = [ui.Item("Which part of the machine state does a WRITE change?", ("the output", "storage", "only the pc", "only the temporaries"), "storage" if any(x.space == "storage" for x in w.writes) else "the output", "A WRITE replaces the value held at a storage location."),
             ui.Item("After 8 completed steps, how many storage locations hold a value?", mk.numeric_options(len(run.states[8].storage), 2, 5), str(len(run.states[8].storage)), "Count the rows of the storage table that hold a value."),
             ui.Item("After 4 completed steps, which locations hold a value? (select all)", _cells(p), tuple(c for c, _ in run.states[4].storage), "Only locations a WRITE has already stored into hold a value.", multi=True),
             ui.Item("Is a storage location the same thing as the symbol that lives there?", (YES, NO), NO, "The storage map says which symbol lives at which location; the location holds a value that can change.")]
    solved = ui.choice_task(ctx.inst, "stor", items)
    ctx.complete_if(solved, "Read storage as part of the machine state.")


def temps_are_state(ctx: mk.Ctx) -> None:
    ctx.header("🧪", "Temps Are State Too", "Temporaries hold intermediate values. They are part of the state exactly like storage: they have values at some moments and not at others.")
    p = ctx.prog("alloc")
    run = M.execute(p)
    ui.show_program(p)
    V.machine_state_panel(ctx.inst, p, run.states[7], title="The machine after 7 completed steps", name="msp")
    monotone = all(len(run.states[k + 1].temps) >= len(run.states[k].temps) for k in range(len(run.events)))
    items = [ui.Item("After 6 completed steps, how many temporaries are defined?", mk.numeric_options(len(run.states[6].temps), 2, 6), str(len(run.states[6].temps)), "Each CONST, READ, BIN or UN defines one temporary."),
             ui.Item("After 7 completed steps, what does temporary t4 hold?", ("true", "false", ui.UNDEFINED), mk.vt(run.states[7].temp_map().get("t4")), "t4 is the result of the comparison executed at step 6."),
             ui.Item("When the program halts, how many temporaries are defined?", mk.numeric_options(len(run.final.temps), 6, 10), str(len(run.final.temps)), "Count every temporary some instruction defined."),
             ui.Item("Does this machine ever make a temporary undefined again once an instruction defined it?", (YES, NO), NO if monotone else YES, "Compare the temporaries table at any two steps.")]
    solved = ui.choice_task(ctx.inst, "temps", items)
    ctx.complete_if(solved, "Read temporaries as part of the machine state.")


def output_is_state(ctx: mk.Ctx) -> None:
    ctx.header("📤", "Output Is State", "What the program has printed so far is also part of the state: it only ever GROWS, and only a PRINT grows it.")
    p = ctx.prog("alloc")
    run = M.execute(p)
    ui.show_program(p)
    pe = next(e for e in run.events if e.kind == "PRINT")
    final = ", ".join(run.final.output_text())
    items = [ui.Item("What is the output after 11 completed steps?", (ui.NOTHING, final, "10", "2"), ", ".join(run.states[11].output_text()) or ui.NOTHING, "The PRINT is the last instruction; it has not executed yet."),
             ui.Item("What is the output after 12 completed steps?", (ui.NOTHING, final, "10", "2"), ", ".join(run.states[12].output_text()) or ui.NOTHING, "The PRINT has now executed."),
             ui.Item("At which step does the output first change?", tuple(f"step {k}" for k in (3, 7, 10, 11)), f"step {pe.step}", "Find the PRINT in the trace."),
             ui.Item("Could the output ever shrink while this machine runs?", (YES, NO), NO if all(len(run.states[k + 1].output) >= len(run.states[k].output) for k in range(len(run.events))) else YES, "Compare the output column at consecutive steps.")]
    solved = ui.choice_task(ctx.inst, "out", items)
    ctx.complete_if(solved, "Read output as part of the machine state.")


def control_is_state(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Control Is State", "Where the machine will look next (the pc) and whether it is still going (the status) are state too. The machine's next move depends on nothing else.")
    p = ctx.prog("alloc")
    run = M.execute(p)
    ui.show_program(p)
    V.pc_rail(ctx.inst, p, run.states[5], run, name="rail")
    items = [ui.Item("What is the pc after 5 completed steps?", mk.pc_choices(p), str(run.states[5].pc), "Each ordinary step moves the pc forward by one."),
             ui.Item("What is the status after 5 completed steps?", tuple(MD.STATUS_TEXT[x] for x in MD.STATUSES), MD.STATUS_TEXT[run.states[5].status], "The machine still has instructions left."),
             ui.Item("What is the status after the last instruction has executed?", tuple(MD.STATUS_TEXT[x] for x in MD.STATUSES), MD.STATUS_TEXT[run.final.status], "Nothing is left to fetch and nothing went wrong."),
             ui.Item("What is the pc once the machine has halted?", mk.pc_choices(p), str(run.final.pc), "It sits just past the last instruction.")]
    solved = ui.choice_task(ctx.inst, "ctl", items)
    ctx.complete_if(solved, "Read control (pc and status) as part of the machine state.")


def build_snapshot(ctx: mk.Ctx) -> None:
    ctx.header("📸", "Build a State Snapshot", "Reconstruct the machine's complete state after 8 completed steps, from the instructions alone. Replay the steps in your head, one transition at a time.")
    p = ctx.prog("alloc")
    run = M.execute(p)
    ui.show_program(p)
    target = run.states[8]
    temps = tuple(sorted({e.writes[0].target for e in run.events if e.writes and e.writes[0].space == "temp"}, key=MD.temp_key))
    pool = ui.value_choices(*(w.after for e in run.events for w in e.writes))
    solved = ui.snapshot_task(ctx.inst, "snap", p, target, pc_options=mk.pc_choices(p), value_pool=pool, out_options=ui.output_choices(run.final.output_text()), temp_names=temps)
    ctx.complete_if(solved, "Built a complete state snapshot.")


def compare_states(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Compare Two States", "Two snapshots of the same run: after 3 steps and after 8 steps. Which fields differ?")
    p = ctx.prog("alloc")
    run = M.execute(p)
    a, b = run.states[3], run.states[8]
    c1, c2 = st.columns(2)
    with c1:
        V.machine_state_panel(ctx.inst, p, a, title="After 3 steps", name="a")
    with c2:
        V.machine_state_panel(ctx.inst, p, b, title="After 8 steps", name="b")
    items = [ui.Item("Which machine fields differ between the two states? (select all)", mk.field_options(a, b), mk.fields_changed(a, b), "Compare each field of the two snapshots; list only the ones whose value differs, including temporaries that did not exist yet.", multi=True)]
    solved = ui.choice_task(ctx.inst, "cmp", items)
    ctx.complete_if(solved, "Compared two machine states field by field.")


def unchanged_fields(ctx: mk.Ctx) -> None:
    ctx.header("🪨", "Spot the Unchanged Fields", "Most of the machine is untouched by any one step. Between S_8 and S_9, which fields did NOT change?")
    p = ctx.prog("alloc")
    run = M.execute(p)
    a, b = run.states[8], run.states[9]
    V.state_diff_matrix(ctx.inst, run, name="diff", step=8)
    opts = ("pc", "status", "step_count", "output", "storage F0.slot0", "storage F0.slot1", "storage F0.slot2", "temp t4", "temp t5")
    changed = set(M.diff(a, b))
    items = [ui.Item("Which of these fields did NOT change in that step? (select all)", opts, tuple(o for o in opts if o not in changed), "A field is unchanged when its value is equal in the BEFORE and AFTER states.", multi=True)]
    solved = ui.choice_task(ctx.inst, "same", items)
    ctx.complete_if(solved, "Identified what a single step leaves alone.")


def read_vs_write(ctx: mk.Ctx) -> None:
    ctx.header("↔️", "READ vs WRITE Effects", "Both touch storage, but not in the same way. For every memory step of this run, say whether STORAGE changed and whether a TEMPORARY changed.")
    p = ctx.prog("two_prints")
    run = M.execute(p)
    ui.show_program(p)
    mem = [e for e in run.events if e.kind in ("READ", "WRITE")]
    rows = [(str(e.step), mk.step_label(e)) for e in mem]
    cols = [("storage", "changed storage?", (YES, NO)), ("temp", "changed a temporary?", (YES, NO))]
    truth = {}
    for e in mem:
        truth[(str(e.step), "storage")] = YES if any(w.space == "storage" for w in e.writes) else NO
        truth[(str(e.step), "temp")] = YES if any(w.space == "temp" for w in e.writes) else NO
    solved = ui.grid_task(ctx.inst, "rw", rows, cols, truth, principle="A READ copies a value OUT of storage into a temporary; a WRITE copies a temporary's value INTO storage.")
    ctx.complete_if(solved, "Separated what READ and WRITE change.")


def diff_detective(ctx: mk.Ctx) -> None:
    ctx.header("🕵️", "State-Diff Detective", "You are shown only what changed between two states. Name the instruction that caused each difference.")
    p = ctx.prog("alloc")
    run = M.execute(p)
    cases = [1, 6, 11]
    opts = mk.instr_choices(p)
    items = []
    for n, k in enumerate(cases, 1):
        st.markdown(f"**Difference {n}** (between S_{k} and S_{k + 1})")
        V.state_diff_matrix(ctx.inst, run, name=f"d{n}", step=k)
        items.append(ui.Item(f"Which instruction produced difference {n}?", opts, run.events[k].instruction, "Match the changed fields to what each kind of instruction can change: a CONST / READ / BIN defines a temporary, a WRITE changes a location, a PRINT grows the output."))
    solved = ui.choice_task(ctx.inst, "det", items)
    ctx.complete_if(solved, "Worked backwards from a state difference to its instruction.")


def replay_steps(ctx: mk.Ctx) -> None:
    ctx.header("🔁", "Replay the Same Steps", "Run the program to the end, press **Reset**, and run it again. Is the second run different from the first?")
    p = ctx.prog("alloc")

    def goal(s: ui.Session) -> bool:
        acts = ui.state(ctx.inst).get("m", {}).get("actions", [])
        runs = [i for i, a in enumerate(acts) if a[0] == "run"]
        return len(runs) >= 2 and any(a[0] == "reset" for a in acts[runs[0]:runs[-1]]) and s.state.status == MD.HALTED

    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, goal, goal_text="run to the end, Reset, and run again until it halts", show=lambda s: mk.show_machine(ctx, s, rail=False))
    if not ok:
        return
    first, again = M.execute(p), M.replay(p)
    eq = C.compare_runs(first, again)
    items = [ui.Item("Are the two runs' traces identical, event for event?", (YES, NO), YES if eq.trace_equal else NO, "Nothing about the starting state, the program or the rules changed between them."),
             ui.Item("Is the final output of the second run the same as the first?", (YES, NO), YES if first.output == again.output else NO, "Same starting state, same instructions, same rules."),
             ui.Item("What made the second run start from the beginning again?", ("Reset restored the starting state", "the machine remembered the first run", "the output was cleared by PRINT", "the pc wrapped around by itself"), "Reset restored the starting state", "A machine that has halted does not run again until it is reset.")]
    solved = ui.choice_task(ctx.inst, "rep", items)
    ctx.complete_if(solved, "Replayed the same steps and got the same result.")


def _experiments(p: MD.ExecutionProgram) -> list[tuple[str, bool, str]]:
    base = M.execute(p)
    lit = PR.edit(p, af.Edit(af.REPLACE, 0, ir.const("t0", 7)))
    runs = [("Replay the program unchanged", M.replay(p)),
            ("Run with a bigger step budget (5000 instead of 1000)", M.execute(p, MD.ExecutionPolicy(5000))),
            ("Run with a step budget of only 5", M.execute(p, MD.ExecutionPolicy(5))),
            ("Change the first CONST literal from 5 to 7", M.execute(lit)),
            ("Start with F0.slot0 already holding 99", M.run(p, M.set_storage(M.initial_state(p), "F0.slot0", 99))),
            ("Press Run again WITHOUT pressing Reset", M.run(p, base.final))]
    out = []
    for name, r in runs:
        cmp = C.compare_runs(r, base)
        out.append((name, cmp.trace_equal, cmp.detail))
    return out


def prove_determinism(ctx: mk.Ctx) -> None:
    ctx.header("🧬", "Prove Determinism", "The same starting state, the same instructions and the same rules always give the same execution. Predict which experiments leave the trace EXACTLY identical to the original run.")
    p = ctx.prog("two_prints")
    ui.show_program(p)
    exps = _experiments(p)
    same, diff = "identical trace", "different trace"
    items = [ui.PItem(f"Experiment: {name}", (same, diff), same if eq else diff) for name, eq, _ in exps]

    def reveal() -> None:
        st.markdown("**What the machine showed**")
        st.dataframe([{"Experiment": n, "Trace": same if e else diff, "Why": d} for n, e, d in exps], hide_index=True, width="stretch")
        st.caption("Determinism means: same program + same starting state + same rules + same budget => the same trace. Change any one of them and the trace may change.")

    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=reveal, commit_label="Commit and run the experiments")
    ctx.complete_if(solved, "Verified deterministic replay on a real execution.")
    mk.save_to_forge(ctx, principles=(("DETERMINISTIC_EXECUTION", "Same program + same starting state + same rules + same budget => the same execution trace."),), model=True)


MODES = {"one_value_one_location": one_value_one_location, "storage_is_state": storage_is_state, "temps_are_state": temps_are_state, "output_is_state": output_is_state,
         "control_is_state": control_is_state, "build_snapshot": build_snapshot, "compare_states": compare_states, "unchanged_fields": unchanged_fields, "read_vs_write": read_vs_write,
         "diff_detective": diff_detective, "replay_steps": replay_steps, "prove_determinism": prove_determinism}
render, is_complete = mk.component(NAMESPACE, MODES)
