"""Arc 14's eleven signature visuals. EVERY value shown is read from the real backend: the ISA tables, a ForgeCPU run, a generated listing and its provenance, the Arc 13 liveness behind the register allocator, the
pipeline artifacts and the rescue-case evidence. Nothing is typed in and nothing is recomputed separately. Each function RETURNS the facts it displayed, so tests can compare the picture with the model.

  1  forgecpu_architecture_map     the ForgeCPU-1 machine: PC, R0-R5, the three memory regions, output, status - and the contents of a real machine state
  2  translation_ladder            each ForgeIR instruction with the ForgeASM it became, and the rule that chose it
  3  target_trace                  every step of a real ForgeCPU run: instruction, reads, writes, branch, output; choose a step to see the machine as it was then
  4  storage_operand_map           where every program variable, temporary and spilled value lives (F0.slotN / F0.tempN / F0.spillN) and which instructions touch it
  5  live_range_timeline           each temporary's live range (definition to last use, live-in, live-out) from the Arc 13 liveness, as a bar over the instruction positions
  6  register_pressure_radar       the number of values live at every instruction against the number of registers, with every over-limit point marked
  7  spill_decision_board          each spill the allocator made: the resident values, how soon each is used, the victim and why
  8  control_flow_lowering_map     the IR's blocks and edges beside the target's labels and branches: what each outcome of each condition does
  9  assembly_listing_annotator    the listing with the provenance of every line: IR instruction, source span, rule, block; choose a line to read it
  10 pipeline_explorer             source -> ForgeIR -> optimized ForgeIR -> ForgeASM -> execution, each stage's fingerprint and whether it is CURRENT or STALE
  11 rescue_dossier                one rescue case from symptom to resolution: expected and observed behavior, evidence, first divergence, repair, verification, regression, incident record

Status words are always written out (CURRENT / STALE, EQUIVALENT / DIFFERENT, PASS / MISMATCH ...), never colour alone. Facts are shown only when the caller says they may be (`reveal`), so prediction stages
never leak them. ForgeCPU is a teaching architecture: nothing here describes a real processor.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_equivalence as EQ
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction import cc_arc14_regalloc as RA
from components.compiler_construction import cc_arc14_ui as ui
from components.compiler_construction.cc_arc11_model import ExecutionProgram

REALISM_NOTE = "ForgeCPU is a teaching architecture: it has the parts a backend must reason about (registers, memory, a program counter, a branch), not the parts of a real processor."
HIDDEN = "(predict it first)"


def _table(rows: list[dict]) -> None:
    if rows:
        st.dataframe([{k: str(v) for k, v in r.items()} for r in rows], hide_index=True, width="stretch")        # display only: a column that mixes numbers and '-' cannot be an Arrow column


# --- 1. ForgeCPU architecture map --------------------------------------------------------------------------------------------------
def forgecpu_architecture_map(inst: str, state: MC.State | None = None, *, name: str = "arch") -> dict:
    """The machine as a set of places: the program counter, the six registers, the three memory regions, the output and the status."""
    st.markdown("### 🧩 ForgeCPU architecture map")
    regions = (("F0.slotN", "program variables: one cell per variable, assigned by the storage map"), ("F0.tempN", "temporaries: the canonical home of a computed value"), ("F0.spillN", "spill slots: where the allocator parks a value to free a register"))
    rows = [{"Place": "PC", "Holds": "the position of the next instruction", "Now": "-" if state is None else str(state.pc)}]
    rows += [{"Place": r, "Holds": "a mathematical integer (booleans are 0 and 1)", "Now": "-" if state is None else ("(not written yet)" if state.reg(r) is None else str(state.reg(r)))} for r in ISA.REGISTERS]
    rows += [{"Place": p, "Holds": d, "Now": "-" if state is None else ", ".join(f"{k}={v}" for k, v in state.mem if k.startswith(p[:-1])) or "(empty)"} for p, d in regions]
    rows += [{"Place": "output", "Holds": "the values PRINT has produced, in order", "Now": "-" if state is None else (", ".join(state.output_text()) or ui.NOTHING_PRINTED)},
             {"Place": "status", "Holds": "RUNNING, HALTED, FAULTED or STEP LIMIT", "Now": "-" if state is None else MC.STATUS_TEXT[state.status]}]
    _table(rows)
    st.caption(REALISM_NOTE)
    return {"rows": rows, "registers": ISA.REGISTERS, "regions": tuple(p for p, _ in regions)}


# --- 2. IR -> ForgeASM translation ladder ------------------------------------------------------------------------------------------
def translation_ladder(inst: str, gen: CG.Generated, *, reveal: bool = True, name: str = "ladder") -> dict:
    """One row per ForgeIR instruction: the ForgeASM instructions it became and the rule that chose them. (Allocator-inserted loads, spills and reloads appear under the IR instruction that needed them.)"""
    st.markdown("### 🪜 IR → ForgeASM translation ladder")
    rows, by_ir = [], {}
    for p in gen.prov:
        by_ir.setdefault(p.ir_index, []).append(p)
    for k, x in enumerate(gen.program.instructions):
        ps = by_ir.get(k, [])
        rows.append({"IR": k, "ForgeIR instruction": x.text(), "ForgeASM": HIDDEN if not reveal else (" ; ".join(gen.items[p.aid].text() for p in ps) or "(a label: it names a position)" if x.kind == "LABEL" else " ; ".join(gen.items[p.aid].text() for p in ps) or "(nothing emitted)"),
                     "Rule": HIDDEN if not reveal else ", ".join(dict.fromkeys(p.rule for p in ps if p.rule != CG.R_LABEL)) or "-"})
    _table(rows)
    if reveal:
        used = sorted({p.rule for p in gen.prov})
        _table([{"Rule": r, "Meaning": CG.SELECTION_RULES.get(r, "")} for r in used])
    return {"rows": rows, "rules": tuple(sorted({p.rule for p in gen.prov})) if reveal else ()}


# --- 3. Target instruction trace ---------------------------------------------------------------------------------------------------
def target_trace(inst: str, run: MC.Run, *, name: str = "trace", selectable: bool = True, upto: int | None = None) -> dict:
    """Every executed step: the instruction, what it read, what it wrote, which way a branch went, what it printed."""
    st.markdown("### 🎞️ Target instruction trace")
    evs = run.events[: upto if upto is not None else len(run.events)]
    rows = [{"Step": e.n, "PC": e.pc, "Instruction": e.text, "Read": ", ".join(f"{p}={v}" for p, v in e.reads) or "-", "Wrote": ", ".join(f"{p}: {b if b is not None else '-'} → {a}" for p, b, a in e.writes if p != "PC") or "-",
             "Branch": e.branch or "-", "Output": MC._fmt(*e.output) if e.output else "-", "Fault": e.fault.code if e.fault else "-"} for e in evs]
    _table(rows)
    sel = None
    if selectable and evs:
        pick = st.selectbox("Show the machine after step", [str(e.n) for e in evs], index=None, key=ui.ns_key(inst, name, "step"), placeholder="Choose a step...")
        if pick is not None:
            sel = int(pick)
            prog, state, _, _ = MC.fold(run.program and _items_of(run), [("step",)] * sel, run.initial.memory() or None)
            ui.show_state(state)
    st.caption(f"Final status **{MC.STATUS_TEXT[run.final.status]}** after {run.final.steps} step(s).")
    return {"rows": rows, "selected": sel, "status": run.final.status}


def _items_of(run: MC.Run) -> list:
    """The items of a run's assembled program, for re-folding (labels are re-inserted at their positions)."""
    items, by_pos = [], {}
    for name, pos in run.program.labels:
        by_pos.setdefault(pos, []).append(name)
    for pos, ins in enumerate(run.program.instrs):
        items += [ISA.Label(n) for n in by_pos.get(pos, [])]
        items.append(ins)
    items += [ISA.Label(n) for n in by_pos.get(len(run.program.instrs), [])]
    return items


# --- 4. Storage-to-operand map -----------------------------------------------------------------------------------------------------
def storage_operand_map(inst: str, gen: CG.Generated, *, reveal: bool = True, name: str = "storage") -> dict:
    """Where every program variable, temporary and spilled value lives, and which target instructions read and write it."""
    st.markdown("### 🗄️ Storage-to-operand map")
    prog = gen.program
    names = CG.names_of(prog)
    touch: dict[str, list[str]] = {}
    for k, it in enumerate(gen.items):
        if isinstance(it, ISA.Instr) and it.loc:
            touch.setdefault(it.loc, []).append(f"{'reads' if it.op == 'LOAD' else 'writes'} @ {gen.prov[k].ir_index}")
    rows = []
    for sid, cell in prog.symbol_cells:
        rows.append({"Kind": "program variable", "Name": f"{names.get(sid, sid)} ({sid})", "Location": cell if reveal else HIDDEN, "Touched by": "; ".join(touch.get(cell, [])) if reveal else HIDDEN})
    for t, cell in prog.temp_cells:
        rows.append({"Kind": "temporary", "Name": t, "Location": cell if reveal else HIDDEN, "Touched by": "; ".join(touch.get(cell, [])) if reveal else HIDDEN})
    for loc in sorted((l for l in touch if l.startswith("F0.spill")), key=ISA.loc_sort_key):
        rows.append({"Kind": "spill slot", "Name": "(a value the allocator parked)", "Location": loc, "Touched by": "; ".join(touch[loc])})
    _table(rows)
    return {"rows": rows, "symbol_cells": tuple(prog.symbol_cells), "temp_cells": tuple(prog.temp_cells)}


# --- 5. Live-range timeline --------------------------------------------------------------------------------------------------------
def live_range_timeline(inst: str, program: ExecutionProgram, analysis=None, *, reveal: bool = True, name: str = "ranges") -> dict:
    """One bar per (block, temporary): from the instruction that defines it (or the block start if it comes in live) to its last use (or the block end if it is live out)."""
    st.markdown("### 📏 Live-range timeline")
    ivs = RA.live_intervals(program, analysis)
    n = len(program.instructions)
    rows = []
    for iv in ivs:
        bar = "".join("█" if iv.start <= i <= iv.end else "·" for i in range(n))
        rows.append({"Value": iv.value, "Block": iv.block, "From": iv.start if reveal else HIDDEN, "To": iv.end if reveal else HIDDEN, "Comes in live": ("yes" if iv.live_in else "no") if reveal else HIDDEN,
                     "Goes out live": ("yes" if iv.live_out else "no") if reveal else HIDDEN, "Range": bar if reveal else HIDDEN})
    _table(rows)
    st.caption("Each bar spans the IR instruction positions 0.." + str(max(n - 1, 0)) + ". A value occupies a register for as long as its bar is drawn.")
    return {"intervals": tuple(ivs), "rows": rows}


# --- 6. Register-pressure radar ----------------------------------------------------------------------------------------------------
def register_pressure_radar(inst: str, program: ExecutionProgram, analysis=None, *, registers: int = ISA.NUM_REGISTERS, reveal: bool = True, name: str = "pressure") -> dict:
    """The number of temporaries live after every instruction against the number of registers. |Live(p)| <= |Registers| fits; more forces a spill."""
    st.markdown("### 📡 Register-pressure radar")
    prof = RA.pressure_profile(program, analysis)
    rows = [{"IR": i, "Instruction": program.instructions[i].text(), "Live after it": HIDDEN if not reveal else len(v), "Which": HIDDEN if not reveal else ", ".join(v) or "-",
             "Against " + str(registers) + " registers": HIDDEN if not reveal else ("OVER the limit" if len(v) > registers else "fits")} for i, v in prof]
    _table(rows)
    mx = max((len(v) for _, v in prof), default=0)
    if reveal:
        st.caption(f"Maximum pressure **{mx}** against **{registers}** registers: " + ("every point fits - no spill is needed." if mx <= registers else f"{sum(1 for _, v in prof if len(v) > registers)} point(s) are over the limit - the allocator must spill."))
    return {"profile": tuple((i, tuple(v)) for i, v in prof), "max": mx, "registers": registers, "over": tuple(i for i, v in prof if len(v) > registers)}


# --- 7. Spill decision board -------------------------------------------------------------------------------------------------------
def spill_decision_board(inst: str, gen: CG.Generated, *, reveal: bool = True, name: str = "spills") -> dict:
    """Every spill the allocator made: at which IR instruction, which values were resident and how soon each is used next, and the value it chose to spill (the one used farthest in the future)."""
    st.markdown("### 🧮 Spill decision board")
    evs = [e for e in gen.events if e.kind == "spill"]
    rows = []
    for e in evs:
        rows.append({"At IR": e.ir_index, "Resident values and their next use": ", ".join(f"{v}@{d if d < RA.INF else 'later'}" for v, d in e.candidates), "Chosen victim": e.value if reveal else HIDDEN,
                     "Spilled to": e.where if reveal else HIDDEN, "Why": e.why if reveal else HIDDEN})
    if rows:
        _table(rows)
    else:
        st.caption("This allocation made no spill: every live value fit in the registers.")
    return {"events": tuple(evs), "rows": rows, "spill_slots": gen.spill_slots}


# --- 8. Control-flow lowering map --------------------------------------------------------------------------------------------------
def control_flow_lowering_map(inst: str, gen: CG.Generated, *, reveal: bool = True, name: str = "cflow") -> dict:
    """The IR's blocks and edges beside the target's labels and branch instructions, and for every conditional branch what each value of the condition does."""
    st.markdown("### 🔀 Control-flow lowering map")
    prog = gen.program
    cfg = CG.cfg_of(prog)
    asm = gen.asm()
    lm = asm.label_map()
    rows = []
    for b in cfg.blocks:
        last = prog.instructions[b.end - 1] if b.end > b.start else None
        rows.append({"IR block": b.id, "Instructions": f"{b.start}-{b.end - 1}", "Ends with": last.text() if last is not None else "-", "Labels here": ", ".join(CG.labels_at(prog, b.start)) or "-"})
    _table(rows)
    br = []
    pcs = {a: pc for pc, a in enumerate(gen.instr_aids())}
    for a in gen.instr_aids():
        it = gen.items[a]
        if it.op in ("BRZ", "JMP"):
            br.append({"PC": pcs[a], "From IR": gen.prov[a].ir_index, "Target instruction": it.text() if reveal else HIDDEN,
                       "Meaning": HIDDEN if not reveal else (f"if {it.ra} is 0, continue at {it.label} (position {lm.get(it.label)}); otherwise the next instruction" if it.op == "BRZ" else f"continue at {it.label} (position {lm.get(it.label)})")})
    st.markdown("**Target branches**")
    _table(br)
    return {"blocks": rows, "branches": br, "labels": tuple(asm.labels)}


# --- 9. Assembly listing annotator -------------------------------------------------------------------------------------------------
def assembly_listing_annotator(inst: str, gen: CG.Generated, *, name: str = "annot", selectable: bool = True) -> dict:
    """The listing with the provenance of every line (IR instruction, source span, rule, block). Choose a line to read what produced it."""
    st.markdown("### 🏷️ Assembly listing annotator")
    rows, pc = [], 0
    for k, it in enumerate(gen.items):
        if isinstance(it, ISA.Label):
            continue
        p = gen.prov[k]
        rows.append({"PC": pc, "ForgeASM": it.text(), "From IR": "-" if p.ir_index is None else p.ir_index, "Source span": "-" if p.span is None else f"{p.span[0]}-{p.span[1]}", "Block": p.block or "-", "Rule": p.rule, "Note": p.note or ""})
        pc += 1
    _table(rows)
    sel = None
    if selectable and rows:
        pick = st.selectbox("Read the provenance of instruction", [str(r["PC"]) for r in rows], index=None, key=ui.ns_key(inst, name, "line"), placeholder="Choose an instruction...")
        if pick is not None:
            sel = int(pick)
            r = rows[sel]
            st.caption(f"`{r['ForgeASM']}` came from IR instruction {r['From IR']} by rule **{r['Rule']}**: {CG.SELECTION_RULES.get(r['Rule'], '')}")
    return {"rows": rows, "selected": sel}


# --- 10. Source -> IR -> optimized IR -> ForgeASM -> execution explorer ------------------------------------------------------------
def pipeline_explorer(inst: str, art, *, name: str = "pipeline", selectable: bool = True, reveal: bool = True) -> dict:
    """The whole chain as one table, each stage with its fingerprint and whether it is CURRENT or STALE for the stage before it."""
    from components.compiler_construction import cc_arc14_pipeline as PL
    st.markdown("### 🔭 Source → IR → optimized IR → ForgeASM → execution")
    fps = art.fps()
    stale = {f.artifact for f in PL.check_chain(art)}
    stages = (("source", "Source", "the ForgeLang program"), ("ir", "ForgeIR", f"{len(art.baseline)} instruction(s)"), ("optimized_ir", "Optimized ForgeIR", f"{len(art.optimized)} instruction(s)"),
              ("analysis", "Liveness analysis", "the facts the allocator consumed" if art.analysis is not None else "(not used by this backend)"), ("storage", "Storage map", f"{len(art.optimized.symbol_cells)} variable(s), {len(art.optimized.temp_cells)} temporary(ies)"),
              ("backend", "Backend contract", f"{art.policy.allocation}, branches {art.policy.branch_shape}, {art.policy.num_registers} registers"), ("target", "ForgeASM", f"{len(art.gen.asm())} instruction(s)"))
    status_of = {"source": "CURRENT", "ir": "CURRENT", "optimized_ir": "STALE" if "optimized IR" in stale else "CURRENT", "analysis": "STALE" if "analysis" in stale else "CURRENT", "storage": "CURRENT",
                 "backend": "CURRENT", "target": "STALE" if "ForgeASM" in stale else "CURRENT"}
    rows = [{"Stage": label, "What": what, "Fingerprint": fps.get(key) or "-", "Status": status_of[key] if reveal else HIDDEN} for key, label, what in stages]
    rows.append({"Stage": "Execution", "What": f"ForgeCPU: {MC.STATUS_TEXT[art.run.final.status]} after {art.run.final.steps} step(s)", "Fingerprint": "-", "Status": art.equivalence.status if reveal else HIDDEN})
    _table(rows)
    sel = None
    if selectable:
        pick = st.selectbox("Show this stage", [r["Stage"] for r in rows], index=None, key=ui.ns_key(inst, name, "stage"), placeholder="Choose a stage...")
        sel = pick
        if pick == "Source":
            ui.show_source(art.source)
        elif pick == "ForgeIR":
            ui.show_ir(art.baseline)
        elif pick == "Optimized ForgeIR":
            ui.show_ir(art.optimized, "Optimized ForgeIR")
        elif pick == "ForgeASM":
            ui.show_asm(art.gen.items)
        elif pick == "Execution":
            ui.show_state(art.run.final)
    return {"rows": rows, "fingerprints": fps, "stale": tuple(sorted(stale)), "selected": sel}


# --- 11. Compiler rescue dossier ---------------------------------------------------------------------------------------------------
def rescue_dossier(inst: str, entries: dict, *, name: str = "dossier") -> dict:
    """One rescue case from symptom to resolution. `entries` maps a section name to its text; sections not yet reached are shown as pending, so the dossier fills in as the learner's investigation proceeds."""
    st.markdown("### 📂 Compiler rescue dossier")
    sections = ("Expected behavior", "Observed behavior", "Evidence gathered", "First divergence", "Repair hypothesis", "Repair applied", "Verification", "Regression", "Incident record")
    rows = [{"Section": s, "Entry": entries.get(s) or "(not reached yet)"} for s in sections]
    _table(rows)
    return {"rows": rows, "filled": tuple(s for s in sections if entries.get(s))}
