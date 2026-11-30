"""Arc 11's eleven signature visuals. EVERY value shown is read from the ForgeMachine's real state or trace (a MachineState, a RunResult, the CFG, the Arc 10 storage
binding); nothing is typed in and nothing is recomputed separately. Each function RETURNS the facts it displayed, so tests can compare the picture with the model.

  1  machine_state_panel          pc, status, storage, temps, output (and the fault) of one MachineState
  2  state_transition_lens        BEFORE + INSTRUCTION + AFTER for one trace event, with the changed fields marked
  3  instruction_anatomy          opcode, operands, storage / temporary references, documented data and control effect
  4  pc_rail                      the instruction positions, labels, the current pc and the next target (a real preview step)
  5  cfg_pathfinder               the CFG with possible, executed and unexecuted edges (executed ones come from the trace)
  6  execution_timeline           the ordered machine events; selecting one shows its reads, writes, output and control transfer
  7  state_diff_matrix            before / after / changed for pc, status, every storage location, every temporary, output, step count
  8  storage_execution_binding    READ / WRITE -> symbol -> Arc 10 location -> value before / after
  9  branch_decision_lens         condition -> runtime value -> selected path -> next pc
  10 fault_evidence_inspector     the faulting step, pc, instruction, pre-fault state, category, evidence, successful prefix
  11 execution_dossier            SOURCE -> IR -> STORAGE -> TRACE -> OUTPUT -> STATUS with freshness and the verification ladder

Status words are always written out (RUNNING / HALTED / FAULTED / STEP LIMIT), never colour alone.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_paths as PA
from components.compiler_construction import cc_arc11_profile as P11
from components.compiler_construction import cc_arc11_ui as ui
from components.compiler_construction.cc_arc11_model import value_text

LONG_TRACE = 40


def _table(rows: list[dict]) -> None:
    if rows:
        st.dataframe(rows, hide_index=True, width="stretch")


def _v(x) -> str:
    return value_text(x)


def _fault_line(f) -> str:
    return f"{f.code} at step {f.step} (pc {f.pc}{', ' + f.instruction if f.instruction else ''}): {f.message}"


# --- 1. Machine State Panel -------------------------------------------------------------------------------------------------------
def machine_state_panel(inst: str, program: MD.ExecutionProgram, state: MD.MachineState, *, title: str = "Machine state", name: str = "msp") -> dict:
    st.markdown(f"### 🖥️ {title}")
    c1, c2, c3 = st.columns(3)
    c1.metric("PC", state.pc)
    c2.metric("STATUS", MD.STATUS_TEXT[state.status])
    c3.metric("COMPLETED STEPS", state.step_count)
    cur = M.current_instruction(program, state)
    cur_text = cur if cur is not None else ("(none - the pc is past the last instruction)" if state.pc == len(program) else "(the pc is outside the program)")
    st.markdown(f"**Next instruction:** `{cur_text}`")
    st.markdown("**Storage** (Arc 10 locations)")
    stm = state.storage_map()
    _table([{"Symbol": sid, "Location": cell, "Value": _v(stm.get(cell)) if cell in stm else MD.value_text(None)} for sid, cell in program.symbol_cells])
    st.markdown("**Temporaries**")
    tm = state.temp_map()
    _table([{"Temporary": k, "Value": _v(v)} for k, v in sorted(tm.items(), key=lambda kv: MD.temp_key(kv[0]))] or [{"Temporary": "(none defined yet)", "Value": ""}])
    st.markdown("**Output so far**")
    st.code(", ".join(state.output_text()) or "(nothing printed)", language=None)
    if state.fault is not None:
        st.error(f"FAULTED - {_fault_line(state.fault)}")
    return {"pc": state.pc, "status": state.status, "storage": dict(stm), "temps": dict(tm), "output": list(state.output_text()), "step_count": state.step_count, "fault": state.fault.code if state.fault else None}


# --- 2. State Transition Lens -----------------------------------------------------------------------------------------------------
def state_transition_lens(inst: str, run: M.RunResult, *, name: str = "stl", step: int | None = None) -> dict | None:
    st.markdown("### 🔀 State Transition Lens - BEFORE, INSTRUCTION, AFTER")
    if not run.events:
        st.caption("This run has no steps yet: the machine has not executed anything.")
        return None
    k = step if step is not None else (st.slider("Transition (trace step)", 0, len(run.events) - 1, 0, key=ui.ns_key(inst, name, "step")) if len(run.events) > 1 else 0)
    ev = run.events[k]
    before, after = run.states[k], run.states[k + 1]
    ch = M.diff(before, after)
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**BEFORE**")
        st.code(f"pc {before.pc}\nstatus {MD.STATUS_TEXT[before.status]}\nstorage {dict(before.storage)}\ntemps {dict(before.temps)}\noutput {list(before.output_text())}", language=None)
    with c2:
        st.markdown("**INSTRUCTION**")
        st.code(ev.instruction or "(no instruction: the pc was outside the program)", language=None)
        st.caption(f"step {ev.step} · pc {ev.pc_before} → {ev.pc_after}")
    with c3:
        st.markdown("**AFTER**")
        st.code(f"pc {after.pc}\nstatus {MD.STATUS_TEXT[after.status]}\nstorage {dict(after.storage)}\ntemps {dict(after.temps)}\noutput {list(after.output_text())}", language=None)
    st.markdown("**What changed:** " + (", ".join(f"`{f}`" for f in ch) if ch else "nothing"))
    if ev.fault is not None:
        st.error(f"This transition did not complete: {_fault_line(ev.fault)}")
    return {"step": k, "instruction": ev.instruction, "changed": list(ch), "before_pc": before.pc, "after_pc": after.pc, "faulted": ev.fault is not None}


# --- 3. Instruction Anatomy -------------------------------------------------------------------------------------------------------
def instruction_anatomy(inst: str, program: MD.ExecutionProgram, *, name: str = "anat") -> dict | None:
    st.markdown("### 🔬 Instruction Anatomy")
    if not len(program):
        st.caption("This program has no instructions.")
        return None
    opts = [f"pc {n}: {i.text()}" for n, i in enumerate(program.instructions)]
    pick = st.selectbox("Instruction", opts, index=0, key=ui.ns_key(inst, name, "pc"))
    pc = opts.index(pick)
    ins = program.instructions[pc]
    fx = MD.INSTRUCTION_EFFECTS[ins.kind]
    rows = []
    cells = dict(program.symbol_cells)
    for role, o in (("destination", ins.dest), ("operand a", ins.a), ("operand b", ins.b), ("operand c", ins.c)):
        if o is None:
            continue
        kind = type(o).__name__
        ref = f"location {cells.get(o.sid, '(unbound)')}" if kind == "Sym" else (f"temporary {o.name}" if kind == "Temp" else (f"label {o.name} at position {program.labels().get(o.name, '(missing)')}" if kind == "Lab" else "literal"))
        rows.append({"Role": role, "Operand": o.text(), "Category": kind, "Refers to": ref})
    if ins.op:
        rows.append({"Role": "operator", "Operand": ins.op, "Category": "operator", "Refers to": "applied to the operand values"})
    st.markdown(f"**Opcode:** `{ins.kind}` - {ir_summary(ins.kind)}")
    _table(rows)
    st.markdown(f"**Data effect:** {fx['data']}  \n**Storage / temporary effect:** {fx['storage']}  \n**Output effect:** {fx['output']}  \n**Control effect:** {fx['control']}  \n**Can fault with:** {fx['faults']}")
    return {"pc": pc, "kind": ins.kind, "operands": [(r["Role"], r["Operand"]) for r in rows]}


def ir_summary(kind: str) -> str:
    from components.compiler_construction import cc_arc9_ir_model as ir
    return ir.KIND_SUMMARY[kind]


# --- 4. Program Counter Rail ------------------------------------------------------------------------------------------------------
def pc_rail(inst: str, program: MD.ExecutionProgram, state: MD.MachineState, run: M.RunResult | None = None, *, name: str = "rail") -> dict:
    st.markdown("### 🚂 Program Counter Rail")
    executed = set(run.path) if run is not None else set()
    nxt = None
    if state.running:
        _, ev = M.step(program, state)
        nxt = ev.pc_after if ev is not None and ev.fault is None else None
    labels = program.labels()
    lines = []
    for n, i in enumerate(program.instructions):
        mark = "▶" if n == state.pc else " "
        tail = []
        if n == nxt:
            tail.append("next →")
        if n in executed:
            tail.append("executed")
        if i.kind == "LABEL":
            tail.append(f"label position {n}")
        if i.kind in ("JUMP", "CJUMP"):
            tail.append("→ " + ", ".join(f"{lab.name}@{labels.get(lab.name, '?')}" for lab in i.labels_referenced()))
        lines.append(f"{mark} {n:>3}  {i.text():<28} {'; '.join(tail)}")
    if state.pc == len(program):
        lines.append(f"▶ {len(program):>3}  (past the last instruction)")
    st.code(chr(10).join(lines) or "(no instructions)", language=None)
    st.caption(f"Current pc **{state.pc}** · status **{MD.STATUS_TEXT[state.status]}**" + (f" · the next transition moves the pc to **{nxt}**" if nxt is not None else ""))
    return {"pc": state.pc, "next_pc": nxt, "labels": dict(labels), "executed": sorted(executed)}


# --- 5. Live CFG Pathfinder -------------------------------------------------------------------------------------------------------
def cfg_pathfinder(inst: str, analysis: P11.ExecutionAnalysis, state: MD.MachineState | None = None, run: M.RunResult | None = None, *, name: str = "cfg") -> dict:
    st.markdown("### 🧭 Live CFG Pathfinder - possible edges versus the executed path")
    cfg = analysis.cfg
    run = run if run is not None else analysis.run
    view = PA.path_view(run, cfg)
    cur_block = PA.block_at(cfg, state.pc) if state is not None else None
    _table([{"Block": b.id, "Instructions": f"{b.start}-{b.end - 1}", "Reachable": "yes" if b.id in cfg.reachable else "NO", "Executed": "yes" if b.id in view.blocks_executed else "no",
             "Current": "◀ pc here" if b.id == cur_block else ""} for b in cfg.blocks])
    counts: dict = {}
    for e in view.executed:
        counts[e] = counts.get(e, 0) + 1
    _table([{"Edge": f"{s} → {d}", "Kind": k, "Status": f"EXECUTED {counts[(s, d, k)]}×" if (s, d, k) in counts else "possible, not executed"} for s, d, k in view.possible])
    st.caption("A CFG edge is POSSIBLE control flow. Only the edges marked EXECUTED were taken by this run; an unexecuted edge is not evidence that anything ran.")
    return {"possible": [list(e) for e in view.possible], "executed": [list(e) for e in view.executed], "unexecuted": [list(e) for e in view.unexecuted], "current_block": cur_block,
            "blocks_executed": list(view.blocks_executed), "joins": list(view.joins), "fingerprint": view.fingerprint}


# --- 6. Execution Timeline --------------------------------------------------------------------------------------------------------
def _effect_text(e: MD.TraceEvent) -> str:
    bits = [f"{w.target} ← {_v(w.after)}" for w in e.writes]
    bits += [f"output {_v(x)}" for x in e.output]
    if e.branch is not None:
        bits.append(f"{e.branch.cond}={_v(e.branch.value)} → {e.branch.selected}")
    if e.fault is not None:
        bits.append(f"FAULT {e.fault.code}")
    return "; ".join(bits) or "-"


def execution_timeline(inst: str, run: M.RunResult, *, name: str = "tl") -> dict | None:
    st.markdown("### ⏱️ Execution Timeline")
    n = len(run.events)
    if n == 0:
        st.caption("No events yet.")
        return None
    k = st.slider("Select a step", 0, n - 1, 0, key=ui.ns_key(inst, name, "step")) if n > 1 else 0
    shown = list(range(n)) if n <= LONG_TRACE else list(range(0, 10)) + list(range(n - 10, n))
    _table([{"Step": e.step, "pc": e.pc_before, "Instruction": e.instruction or "(none)", "Effect": _effect_text(e), "pc after": e.pc_after, "Status after": MD.STATUS_TEXT[e.status_after]}
            for e in (run.events[i] for i in shown)])
    if n > LONG_TRACE:
        st.caption(f"{n} events: showing the first 10 and the last 10; use the slider to inspect any step.")
    e = run.events[k]
    st.markdown(f"**Step {e.step}:** `{e.instruction or '(no instruction)'}`")
    st.markdown(f"reads {[(a, _v(b)) for a, b in e.reads]} · writes {[(w.space, w.target, _v(w.before), _v(w.after)) for w in e.writes]} · output {[_v(x) for x in e.output]} · "
                f"pc {e.pc_before} → {e.pc_after} · status {MD.STATUS_TEXT[e.status_after]}")
    return {"selected": k, "events": n, "instruction": e.instruction, "pc_before": e.pc_before, "pc_after": e.pc_after}


# --- 7. State Diff Matrix ---------------------------------------------------------------------------------------------------------
def state_diff_matrix(inst: str, run: M.RunResult, *, name: str = "diff", step: int | None = None) -> dict | None:
    st.markdown("### 🧮 State Diff Matrix")
    if not run.events:
        st.caption("No transition to compare yet.")
        return None
    k = step if step is not None else (st.slider("Transition", 0, len(run.events) - 1, 0, key=ui.ns_key(inst, name, "step")) if len(run.events) > 1 else 0)
    before, after = run.states[k], run.states[k + 1]
    ch = M.diff(before, after)
    rows = [{"Field": "pc", "Before": before.pc, "After": after.pc, "Changed": "CHANGED" if "pc" in ch else ""},
            {"Field": "status", "Before": MD.STATUS_TEXT[before.status], "After": MD.STATUS_TEXT[after.status], "Changed": "CHANGED" if "status" in ch else ""},
            {"Field": "completed steps", "Before": before.step_count, "After": after.step_count, "Changed": "CHANGED" if "step_count" in ch else ""}]
    for loc in sorted(set(before.storage_map()) | set(after.storage_map()), key=MD.loc_key):
        rows.append({"Field": f"storage {loc}", "Before": _v(before.storage_map().get(loc)), "After": _v(after.storage_map().get(loc)), "Changed": "CHANGED" if f"storage {loc}" in ch else ""})
    for t in sorted(set(before.temp_map()) | set(after.temp_map()), key=MD.temp_key):
        rows.append({"Field": f"temp {t}", "Before": _v(before.temp_map().get(t)), "After": _v(after.temp_map().get(t)), "Changed": "CHANGED" if f"temp {t}" in ch else ""})
    rows.append({"Field": "output", "Before": ", ".join(before.output_text()) or "(nothing)", "After": ", ".join(after.output_text()) or "(nothing)", "Changed": "CHANGED" if "output" in ch else ""})
    _table([{k_: str(v) for k_, v in r.items()} for r in rows])
    return {"step": k, "changed": sorted(ch), "rows": len(rows)}


# --- 8. Storage-Execution Binding Map ---------------------------------------------------------------------------------------------
def storage_execution_binding(inst: str, program: MD.ExecutionProgram, run: M.RunResult, *, name: str = "bind") -> dict | None:
    st.markdown("### 🔗 Storage–Execution Binding Map - instruction → symbol → location → value")
    mem = [e for e in run.events if e.kind in ("READ", "WRITE") and e.fault is None]
    if not mem:
        st.caption("No READ or WRITE has executed yet.")
        return None
    opts = [f"step {e.step}: {e.instruction}" for e in mem]
    pick = st.selectbox("A memory step", opts, index=0, key=ui.ns_key(inst, name, "pick"))
    e = mem[opts.index(pick)]
    ins = program.instructions[e.pc_before]
    sid = ins.a.sid
    cell = program.cell_of(sid)
    w = next((x for x in e.writes if x.space == "storage"), None)
    if e.kind == "READ":
        value_before = value_after = next(v for a, v in e.reads if a.startswith(sid + "@"))
        flow = f"{sid} → {cell} → value {_v(value_before)} → copied into temporary {ins.dest.name}"
    else:
        value_before, value_after = w.before, w.after
        flow = f"temporary {ins.b.name} (value {_v(value_after)}) → stored into {sid} → {cell}: {_v(value_before)} becomes {_v(value_after)}"
    st.markdown(f"`{e.instruction}`  \n**{flow}**")
    _table([{"Symbol": s_, "Location": c_, "Value after this step": _v(run.states[e.step + 1].storage_map().get(c_)) if c_ in run.states[e.step + 1].storage_map() else MD.value_text(None)} for s_, c_ in program.symbol_cells])
    return {"step": e.step, "kind": e.kind, "symbol": sid, "location": cell, "before": value_before, "after": value_after}


# --- 9. Branch Decision Lens ------------------------------------------------------------------------------------------------------
def branch_decision_lens(inst: str, run: M.RunResult, *, name: str = "branch") -> dict | None:
    st.markdown("### 🔱 Branch Decision Lens - condition → value → selected path → next pc")
    br = [e for e in run.events if e.branch is not None]
    if not br:
        st.caption("No conditional branch has executed in this run.")
        return None
    opts = [f"step {e.step}: {e.instruction}" for e in br]
    pick = st.selectbox("A conditional branch", opts, index=0, key=ui.ns_key(inst, name, "pick"))
    e = br[opts.index(pick)]
    b = e.branch
    not_taken = b.false_label if b.value else b.true_label
    st.markdown(f"condition `{b.cond}` holds **{_v(b.value)}** → the machine takes **{b.selected}** → next pc **{e.pc_after}**  \n(the other target, `{not_taken}`, was not taken)")
    return {"step": e.step, "cond": b.cond, "value": b.value, "selected": b.selected, "next_pc": e.pc_after, "not_taken": not_taken}


# --- 10. Fault Evidence Inspector -------------------------------------------------------------------------------------------------
def fault_evidence_inspector(inst: str, run: M.RunResult, *, name: str = "fault") -> dict | None:
    st.markdown("### 🩺 Fault Evidence Inspector")
    fin = run.final
    if fin.status == MD.STEP_LIMIT_REACHED:
        st.warning(f"STEP LIMIT: the machine completed {fin.step_count} steps and was still RUNNING when the budget ({run.policy.max_steps}) ran out. This is not a fault and it is not a halt.")
        return {"category": MD.STEP_LIMIT, "step": fin.step_count, "pc": fin.pc, "prefix": len(run.events)}
    if fin.fault is None:
        st.caption(f"No fault: the run ended {MD.STATUS_TEXT[fin.status]}.")
        return None
    f = fin.fault
    pre = run.states[-2] if len(run.states) >= 2 else run.initial
    st.error(f"FAULTED - {f.code}")
    _table([{"Evidence": "faulting step", "Value": str(f.step)}, {"Evidence": "faulting pc", "Value": str(f.pc)}, {"Evidence": "faulting instruction", "Value": f.instruction or "(none)"},
            {"Evidence": "category", "Value": f.code}, {"Evidence": "what went wrong", "Value": f.message}, {"Evidence": "the rule it broke", "Value": f.invariant},
            {"Evidence": "pre-fault pc", "Value": str(pre.pc)}, {"Evidence": "pre-fault storage", "Value": str(dict(pre.storage))}, {"Evidence": "pre-fault temporaries", "Value": str(dict(pre.temps))},
            {"Evidence": "successful trace prefix", "Value": f"{f.step} completed step(s) are preserved and can still be inspected"}, {"Evidence": "recovery status", "Value": "not recoverable: reset and replay, or repair the program"}])
    return {"category": f.code, "step": f.step, "pc": f.pc, "instruction": f.instruction, "prefix": f.step, "pre_fault_pc": pre.pc}


# --- 11. Execution Dossier --------------------------------------------------------------------------------------------------------
def execution_dossier(inst: str, analysis: P11.ExecutionAnalysis, recorded: dict | None = None, *, name: str = "dossier") -> dict:
    st.markdown("### 📜 Runtime Execution Dossier")
    fresh = P11.freshness(analysis, recorded)
    fin = analysis.run.final
    st.markdown(f"Dossier status: **{fresh}** · execution status **{analysis.status}** · fingerprint `{analysis.fingerprint}`")
    _table([{"Rung": n, "Reached": "yes" if ok else "NO"} for n, ok in analysis.ladder])
    prog = analysis.program
    _table([{"Section": "SOURCE", "Facts": f"{len((prog.source or '').splitlines())} line(s)" if prog.source else "(an IR-level program: no source)"},
            {"Section": "IR", "Facts": f"{len(prog)} instruction(s), {len(analysis.cfg.blocks)} block(s)"},
            {"Section": "STORAGE", "Facts": ", ".join(f"{s_}→{c_}" for s_, c_ in prog.symbol_cells) or "(no symbols)"},
            {"Section": "TRACE", "Facts": f"{len(analysis.run.events)} event(s), path {analysis.paths.fingerprint}, {len(analysis.paths.executed)} executed edge(s)"},
            {"Section": "OUTPUT", "Facts": ", ".join(analysis.run.output) or "(nothing printed)"},
            {"Section": "STATUS", "Facts": MD.STATUS_TEXT[fin.status] + (f" ({fin.fault.code})" if fin.fault else "")},
            {"Section": "SOURCE BEHAVIOR", "Facts": analysis.source.detail if analysis.source.comparable else analysis.source.detail}])
    st.caption(analysis.source.scope)
    return {"freshness": fresh, "status": analysis.status, "ladder": analysis.climbed(), "run_status": fin.status, "output": list(analysis.run.output)}
