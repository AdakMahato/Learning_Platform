"""Arc 11's four Sandbox tools, all driven by the SAME ForgeMachine the missions use (no copied semantics):

    forge_control_room     Forge Execution Control Room: pick a program, Step / Run / Run to a breakpoint / Reset / Replay, inspect state, storage, temps, output, trace and diffs
    step_machine_lab       Step Machine Lab: PREDICT one transition, EXECUTE it, COMPARE with the machine, read the real diff
    branch_path_explorer   Branch Path Explorer: possible CFG edges versus executed edges; change a literal on a private copy and watch the path change
    runtime_fault_lab      Runtime Fault Lab: INJECT -> RUN -> OBSERVE -> DIAGNOSE -> REPAIR -> REPLAY -> VERIFY on a private copy

Sandbox state is instance-scoped (`cc_arc11_state[<instance>]`), never touches mission progress, the Forge Project or the Incident Log, and nothing here is graded or saved.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.compiler_construction import cc_arc9_faults as af
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_compare as C
from components.compiler_construction import cc_arc11_faults as FL
from components.compiler_construction import cc_arc11_fixtures as F
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_paths as PA
from components.compiler_construction import cc_arc11_profile as P11
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc11_ui as ui
from components.compiler_construction import cc_arc11_visuals as V

MAX_CUSTOM_CHARS = 1500
CUSTOM = "(write my own program)"
IR_PREFIX = "IR: "
MODES: dict = {}


def is_complete(instance_id: str) -> bool:
    """Sandbox experimentation never completes a mission."""
    return True


def _program_picker(inst: str, default: str, *, custom: bool = False, only: tuple[str, ...] | None = None, ir_examples: bool = True):
    """Return (ExecutionProgram | None, label). Source programs are prepared through Arc 9 + Arc 10; IR-level programs carry their own cells."""
    pids = [p.program_id for p in F.ALL_PROGRAMS if only is None or p.program_id in only]
    labels = [f"{F.PROGRAMS[p].title} [{p}]" for p in pids]
    if ir_examples and only is None:
        labels += [f"{IR_PREFIX}{F.IR_PROGRAMS[n][0]} [{n}]" for n in F.IR_PROGRAMS]
    if custom:
        labels.append(CUSTOM)
    base = [x for x in labels if x.endswith(f"[{default}]")]
    index = labels.index(base[0]) if base else 0
    choice = st.selectbox("Program", labels, index=index, key=ui.ns_key(inst, "example"))
    if choice == CUSTOM:
        seed = F.source_of(default)
        src = st.text_area("Your ForgeLang V1 program", value=seed, height=150, max_chars=MAX_CUSTOM_CHARS, key=ui.ns_key(inst, "custom"))
        prep = PR.prepare(src)
        if not prep.ready:
            st.warning("This program is not ready to execute: " + ("; ".join(prep.reasons) or "it does not pass the earlier stages") + ". The machine only runs programs the compiler's earlier stages accepted.")
            return None, choice
        return prep.program, choice
    if choice.startswith(IR_PREFIX):
        name = choice.rsplit("[", 1)[1].rstrip("]")
        st.info(F.LOOP_NOTE if name in ("countdown", "spin") else "This is an IR-level example: it has no source program.")
        return F.ir_program_with_cells(name), choice
    pid = choice.rsplit("[", 1)[1].rstrip("]")
    prep = PR.prepare(F.source_of(pid))
    if not prep.ready:
        st.warning("This program is not ready to execute: " + "; ".join(prep.reasons))
        return None, choice
    return prep.program, choice


def _slug(text: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:40]


def _header(title: str, blurb: str) -> None:
    st.markdown(f"#### {title}")
    st.markdown(blurb)
    st.caption("The ForgeMachine is an ABSTRACT execution model used to understand compiler-generated instructions. It is not a real CPU: no registers, no pipeline, no cache, no timing, no instruction encoding.")


# ---------------------------------------------------------------------------------------------------- 1. Forge Execution Control Room
def _control_room(inst: str) -> None:
    _header("🖥️ Forge Execution Control Room", "Operate the machine yourself: step, run, pause at a breakpoint, reset and replay. Everything below is read from the machine's real state.")
    program, label = _program_picker(inst, "branch_then", custom=True)
    if program is None:
        return
    key = f"room_{_slug(label)}"
    ui.show_program(program, "ForgeIR")
    sess = ui.machine_controls(inst, key, program, breakpoints=True, budget_control=True)
    V.machine_state_panel(inst, program, sess.state, name="room")
    V.pc_rail(inst, program, sess.state, M.RunResult(program, sess.policy, sess.states[0], sess.events, sess.states), name="room_rail")
    run = M.RunResult(program, sess.policy, sess.states[0], sess.events, sess.states)
    if sess.edits:
        st.caption("State edits in this session: " + "; ".join(f"after {n} step(s): {d}" for n, d in sess.edits))
    with st.expander("Execution timeline and state differences", expanded=bool(sess.events)):
        V.execution_timeline(inst, run, name="room_tl")
        V.state_diff_matrix(inst, run, name="room_diff")
    with st.expander("Instruction anatomy"):
        V.instruction_anatomy(inst, program, name="room_anat")
    with st.expander("Storage binding and control-flow path"):
        V.storage_execution_binding(inst, program, run, name="room_bind")
        V.cfg_pathfinder(inst, P11.analyze_program(program, sess.policy), sess.state, run, name="room_cfg")
    if sess.state.fault is not None or sess.state.status == MD.STEP_LIMIT_REACHED:
        V.fault_evidence_inspector(inst, run, name="room_fault")
    st.caption("Reset restores the starting state and clears the trace; Replay resets and runs again - the machine is deterministic, so the replay is identical.")


# ---------------------------------------------------------------------------------------------------- 2. Step Machine Lab
def _step_lab(inst: str) -> None:
    _header("🪜 Step Machine Lab", "One transition at a time: PREDICT what the next instruction will do, EXECUTE it on the real machine, COMPARE, and read the real state difference.")
    program, label = _program_picker(inst, "first", only=("first", "alloc", "calc", "branch_then", "shadow", "two_prints", "ex_capstone"), ir_examples=False)
    if program is None:
        return
    key = f"lab_{_slug(label)}"
    s = ui.state(inst).setdefault(key, {"actions": [], "breakpoints": [], "solved": False, "pred": None, "last": None})
    sess = ui.get_session(inst, key, program)
    V.machine_state_panel(inst, program, sess.state, name="lab")
    if not sess.state.running:
        st.success(f"The machine is {MD.STATUS_TEXT[sess.state.status]}.") if sess.state.status == MD.HALTED else st.warning(f"The machine is {MD.STATUS_TEXT[sess.state.status]}.")
        if st.button("Reset the machine", key=ui.ns_key(inst, key, "reset")):
            s["actions"].append(("reset",))
            s["pred"], s["last"] = None, None
            st.rerun()
        return
    cand_w = [f"storage {c}" for _, c in program.symbol_cells] + [f"temp {t.name}" for t in {i.dest for i in program.instructions if i.dest is not None}]
    pred = s["pred"]
    if pred is None:
        ins = program.instructions[sess.state.pc] if 0 <= sess.state.pc < len(program) else None
        st.markdown(f"**Next instruction (pc {sess.state.pc}):** `{ins.text() if ins else '(none)'}`")
        c1, c2, c3 = st.columns(3)
        with c1:
            p_pc = st.selectbox("The new pc will be", [str(n) for n in range(len(program) + 1)], index=None, key=ui.ns_key(inst, key, "p_pc", str(sess.state.step_count)), placeholder="Predict...")
        with c2:
            p_w = st.selectbox("The step will write to", ["(nothing)"] + sorted(cand_w), index=None, key=ui.ns_key(inst, key, "p_w", str(sess.state.step_count)), placeholder="Predict...")
        with c3:
            p_o = st.selectbox("The output will", ["not change", "grow by one value"], index=None, key=ui.ns_key(inst, key, "p_o", str(sess.state.step_count)), placeholder="Predict...")
        if st.button("Lock the prediction and execute the step", key=ui.ns_key(inst, key, "go")):
            if None in (p_pc, p_w, p_o):
                st.warning("Make all three predictions first - the machine's answer stays hidden until you commit.")
            else:
                s["pred"] = (p_pc, p_w, p_o)
                s["actions"].append(("step",))
                s["last"] = None
                st.rerun()
        return
    # compare (the step was executed through the action log; the state shown above is already AFTER it - show the real transition)
    ev = sess.events[-1] if sess.events else None
    if ev is not None:
        actual_w = next((f"storage {w.target}" if w.space == "storage" else f"temp {w.target}" for w in ev.writes), "(nothing)")
        actual = (str(ev.pc_after), actual_w, "grow by one value" if ev.output else "not change")
        names = ("new pc", "write target", "output")
        for nme, pr, ac in zip(names, pred, actual):
            st.caption(f"[{nme}:{'match' if pr == ac else 'differs'}] you predicted **{pr}**; the machine did **{ac}**")
        st.markdown(f"**Executed:** `{ev.instruction}` - reads {[(a, ui.value_text(b)) for a, b in ev.reads]}, writes {[(w.target, ui.value_text(w.after)) for w in ev.writes]}")
        V.state_diff_matrix(inst, M.RunResult(program, sess.policy, sess.states[0], sess.events, sess.states), name="lab_diff", step=len(sess.events) - 1)
    if st.button("Predict the next step", key=ui.ns_key(inst, key, "next")):
        s["pred"] = None
        st.rerun()


# ---------------------------------------------------------------------------------------------------- 3. Branch Path Explorer
def _literal_edit(program: MD.ExecutionProgram, pc: int, value: str) -> MD.ExecutionProgram:
    ins = program.instructions[pc]
    lit = ir.Lit(True) if value == "true" else ir.Lit(False) if value == "false" else ir.Lit(int(value))
    return PR.edit(program, af.Edit(af.REPLACE, pc, ir.Instr(ir.CONST, ins.dest, lit, None, None, None, ins.prov)))


def _branch_explorer(inst: str, ) -> None:
    _header("🔱 Branch Path Explorer", "The CFG shows every path that COULD run; the trace shows the path that DID. Change a literal on a private copy and watch the executed path change.")
    program, label = _program_picker(inst, "branch_then", custom=True)
    if program is None:
        return
    consts = [(n, i) for n, i in enumerate(program.instructions) if i.kind == ir.CONST]
    st.markdown("**Change a runtime value** (this edits a private copy of the program, not the original)")
    opts = ["(keep the program as it is)"] + [f"pc {n}: {i.text()}" for n, i in consts]
    pick = st.selectbox("Which CONST to change", opts, index=0, key=ui.ns_key(inst, "const"))
    edited = program
    if pick != opts[0]:
        n = int(pick.split(":")[0].split(" ")[1])
        val = st.selectbox("New literal", ["0", "1", "2", "3", "4", "5", "7", "10", "12", "true", "false"], index=None, key=ui.ns_key(inst, "lit"), placeholder="Choose a literal...")
        if val is not None:
            edited = _literal_edit(program, n, val)
    pol = MD.ExecutionPolicy(200)
    a0, a1 = P11.analyze_program(program, pol), P11.analyze_program(edited, pol)
    ui.show_program(edited, "ForgeIR being executed")
    st.markdown("**Original run**" if edited is program else "**Edited run**")
    V.cfg_pathfinder(inst, a1, name="branch_cfg")
    V.branch_decision_lens(inst, a1.run, name="branch_lens")
    st.markdown(f"Output: `{', '.join(a1.run.output) or '(nothing)'}` · status {MD.STATUS_TEXT[a1.run.final.status]} · path fingerprint `{a1.paths.fingerprint}`")
    if edited is not program:
        cmp = C.compare_runs(a1.run, a0.run)
        st.markdown("**Compared with the original run:** " + ("the executed path is the SAME." if a1.paths.fingerprint == a0.paths.fingerprint else
                                                              f"the executed path CHANGED (original {a0.paths.fingerprint}, now {a1.paths.fingerprint}); output {list(a0.run.output)} → {list(a1.run.output)}"))
        st.caption(f"Divergence category: {cmp.category or 'none'}.")


# ---------------------------------------------------------------------------------------------------- 4. Runtime Fault Lab
def _fault_lab(inst: str) -> None:
    _header("🩺 Runtime Fault Lab", "INJECT a fault into a private copy, RUN it, OBSERVE the evidence, DIAGNOSE it, REPAIR it and REPLAY to verify. Every mutation is a real change to the machine's program or state.")
    program, label = _program_picker(inst, "ex_capstone", only=("alloc", "shadow", "nested_scope", "branch_then", "calc", "ex_capstone", "two_prints"), ir_examples=False)
    if program is None:
        return
    key = f"fault_{_slug(label)}"
    s = ui.state(inst).setdefault(key, {"versions": [program], "log": [], "state_edit": None})
    cur: MD.ExecutionProgram = s["versions"][-1]
    st.markdown("**1 · Inject**")
    kinds = list(FL.applicable(program))
    kind = st.selectbox("Program fault", kinds, index=None, format_func=lambda k: FL.TITLE[k], key=ui.ns_key(inst, key, "inject"), placeholder="Choose a fault to inject...")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("Inject into the program", key=ui.ns_key(inst, key, "inject_go")):
            if kind is None:
                st.warning("Choose a fault first.")
            else:
                s["versions"].append(FL.inject(cur, kind))
                s["log"].append(("inject", kind))
                st.rerun()
    with c2:
        if st.button("Inject an out-of-range pc", key=ui.ns_key(inst, key, "inject_pc")):
            s["state_edit"] = ("set_pc", len(program) + 5)
            st.rerun()
    with c3:
        if st.button("Revert to the original", key=ui.ns_key(inst, key, "revert")):
            s["versions"], s["log"], s["state_edit"] = [program], [], None
            st.rerun()
    pol = MD.ExecutionPolicy(300)
    start = M.initial_state(cur, pol)
    if s["state_edit"] is not None:
        start = M.set_pc(start, s["state_edit"][1])
    run = M.run(cur, start, pol)
    canon_run = M.execute(program, pol)
    st.markdown("**2 · Run and observe**")
    ui.show_program(cur, "ForgeIR being executed" + (" (modified)" if cur is not program else ""))
    st.caption(f"Result: **{MD.STATUS_TEXT[run.final.status]}**" + (f" ({run.final.fault.code})" if run.final.fault else "") + f" · {run.final.step_count} completed step(s) · output {list(run.output)}")
    V.fault_evidence_inspector(inst, run, name="lab_fault")
    V.execution_timeline(inst, run, name="lab_tl")
    st.markdown("**3 · Diagnose** (not graded)")
    guess = st.selectbox("How does this execution fail?", list(MD.INCIDENT_CATEGORIES), index=None, key=ui.ns_key(inst, key, "diag"), placeholder="Your diagnosis...")
    actual_cat = C.classify_failure(run, canon_run) if s["state_edit"] is None else (run.final.fault.code if run.final.fault else None)
    if guess is not None:
        st.caption(f"[diagnosis:{'✓' if guess == actual_cat else '✗'}] " + ("This matches how the machine failed." if guess == actual_cat else "That is not the category the machine reports; compare the final status and the evidence above."))
    st.markdown("**4 · Repair**")
    op = st.selectbox("Edit", [af.REPLACE, af.INSERT, af.DELETE], index=None, key=ui.ns_key(inst, key, "op", str(len(s["versions"]))), placeholder="Choose an edit...")
    at_opts = [f"{i}: {x.text()}" for i, x in enumerate(cur.instructions)] if op != af.INSERT else [f"before {i}" for i in range(len(cur) + 1)]
    where = st.selectbox("At", at_opts, index=None, key=ui.ns_key(inst, key, "at", str(len(s["versions"]))), placeholder="Choose the position...") if op else None
    built = None
    if op in (af.REPLACE, af.INSERT):
        from components.compiler_construction import cc_arc9_ui as a9
        built = a9.instruction_widgets(inst, key, f"_v{len(s['versions'])}", ui.build_options_for(program))
    if st.button("Apply the repair", key=ui.ns_key(inst, key, "apply")):
        if op is None or where is None or (op != af.DELETE and built is None):
            st.warning("Choose the edit, the position and (for replace / insert) complete the instruction.")
        else:
            at_ = int(where.split(":")[0]) if op != af.INSERT else int(where.split(" ")[1])
            s["versions"].append(PR.edit(cur, af.Edit(op, at_, built)))
            s["log"].append(("repair", f"{op} at {at_}"))
            st.rerun()
    if s["state_edit"] is not None and st.button("Clear the injected pc", key=ui.ns_key(inst, key, "clear_pc")):
        s["state_edit"] = None
        st.rerun()
    st.markdown("**5 · Replay and verify**")
    again = M.run(cur, start, pol)
    same = C.compare_runs(run, again).trace_equal
    ok = s["state_edit"] is None and C.compare_runs(run, canon_run).trace_equal
    st.caption(f"Replay: the second run is {'IDENTICAL' if same else 'different'} to the first (the machine is deterministic). Verification against the original program: "
               f"{'the execution matches the original, event for event' if ok else 'the execution still differs from the original program'}.")


MODES.update({"forge_control_room": _control_room, "step_machine_lab": _step_lab, "branch_path_explorer": _branch_explorer, "runtime_fault_lab": _fault_lab})


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    inst = ui.instance_of(config)
    fn = MODES.get(config.get("mode"))
    if fn is None:
        st.error(f"Unknown cc_arc11_sandbox mode: '{config.get('mode')}'")
        return
    fn(inst)
