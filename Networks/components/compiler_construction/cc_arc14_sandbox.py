"""Arc 14's four Sandbox tools, all driven by the SAME ForgeCPU machine, code generator, register allocator, audits and equivalence check the missions use (no copied semantics):

    forgecpu_instruction_lab     ForgeCPU Instruction Laboratory: write or load a ForgeASM listing, step or run it on the real machine, see registers, memory, PC, output, faults and cost
    instruction_selection_studio Instruction Selection Studio: pick a program and a backend policy, see each IR instruction beside the ForgeASM it became, with the rule and the provenance of every line
    register_pressure_lab        Register Pressure Lab: pick a program and a register count, see live ranges, the pressure at every point, every spill decision and what it costs
    backend_rescue_bench         Backend Rescue Bench: inject a deliberately wrong generator, run it against the IR, read the audits and the first divergence, then repair it and verify

Sandbox state is instance-scoped (`cc_arc14_state[<instance>]`). It never touches mission progress, the Compiler Forge, the backend contract, the release manifest or the Incident Log, and nothing here is graded
or saved. ForgeCPU is a teaching architecture; nothing here describes a real processor.
"""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Any

import streamlit as st

from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc14_audit as AU
from components.compiler_construction import cc_arc14_cases as CS
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_equivalence as EQ
from components.compiler_construction import cc_arc14_fixtures as FX
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction import cc_arc14_pipeline as PL
from components.compiler_construction import cc_arc14_regalloc as RA
from components.compiler_construction import cc_arc14_ui as ui
from components.compiler_construction import cc_arc14_visuals as V

MAX_CUSTOM_CHARS = 1200
MAX_LISTING_LINES = 60
CUSTOM = "(write my own ForgeLang program)"
MODES: dict = {}
SCOPE = "ForgeCPU is a teaching architecture: registers, memory, a program counter and a branch. Nothing here describes a real processor."


def is_complete(instance_id: str) -> bool:
    """Sandbox experimentation never completes a mission."""
    return True


def _header(title: str, blurb: str) -> None:
    st.markdown(f"#### {title}")
    st.markdown(blurb)
    st.caption(SCOPE)


def _program_picker(inst: str, default: str):
    labels = [f"{f.title} [{f.pid}]" for f in FX.FIXTURES] + [CUSTOM]
    base = [x for x in labels if x.endswith(f"[{default}]")]
    choice = st.selectbox("Program", labels, index=labels.index(base[0]) if base else 0, key=ui.ns_key(inst, "example"))
    if choice == CUSTOM:
        src = st.text_area("Your ForgeLang V1 program", value=FX.source_of(default), height=150, max_chars=MAX_CUSTOM_CHARS, key=ui.ns_key(inst, "custom"))
        prep = PR.prepare(src)
        if not prep.ready:
            st.warning("This program is not ready to translate: " + ("; ".join(prep.reasons) or "it does not pass the earlier stages") + ". The backend only works on programs the compiler's earlier stages accepted.")
            return None, None
        if not len(prep.program.instructions):
            st.warning("This program has no instructions, so there is nothing to translate.")
            return None, None
        return prep.program, None
    pid = choice.rsplit("[", 1)[1].rstrip("]")
    return FX.program_of(pid), pid


def _policy_picker(inst: str, *, registers: bool = True) -> CG.BackendPolicy:
    c = st.columns(3)
    with c[0]:
        alloc = st.radio("Where values live", [CG.REGISTERS, CG.MEMORY], format_func=lambda x: "in registers (allocator)" if x == CG.REGISTERS else "in memory (every value)", horizontal=False, key=ui.ns_key(inst, "alloc"))
    with c[1]:
        shape = st.radio("A decision is lowered as", list(CG.BRANCH_SHAPES), format_func=lambda x: "branch on false" if x == CG.BRANCH_FALSE else "branch on true", key=ui.ns_key(inst, "shape"))
    nregs = ISA.NUM_REGISTERS
    with c[2]:
        if registers and alloc == CG.REGISTERS:
            nregs = st.slider("Registers available", 3, ISA.NUM_REGISTERS, ISA.NUM_REGISTERS, key=ui.ns_key(inst, "nregs"))
    return CG.BackendPolicy(allocation=alloc, branch_shape=shape, num_registers=nregs)


def _optimize_picker(inst: str, pid: str | None) -> bool:
    return st.checkbox("Run the optimizer first (a program of constants can fold to almost nothing, which hides what the backend does)", value=False, key=ui.ns_key(inst, "opt"))


# ------------------------------------------------------------------------------------------------ 1. ForgeCPU Instruction Laboratory
def forgecpu_instruction_lab(config: dict[str, Any]) -> None:
    inst = ui.instance_of(config)
    _header("ForgeCPU Instruction Laboratory", "Write or load a ForgeASM listing, then step or run it on the real ForgeCPU. Read the registers, the memory, the program counter, the output, the cost and any fault.")
    presets = {"(write my own)": "", "Add two numbers": "LI R0, 3\nLI R1, 4\nADD R2, R0, R1\nPRINT R2 ;int\nHALT", "A branch on zero": "LI R0, 0\nBRZ R0, L\nLI R1, 1\nPRINT R1 ;int\nL:\nLI R1, 2\nPRINT R1 ;int\nHALT",
               "Divide by zero": "LI R0, 5\nLI R1, 0\nDIV R2, R0, R1\nPRINT R2 ;int\nHALT", "Store and load": "LI R0, 5\nSTORE F0.slot0, R0\nLI R0, 9\nLOAD R1, F0.slot0\nPRINT R1 ;int\nHALT"}
    pick = st.selectbox("Start from", list(presets), key=ui.ns_key(inst, "preset"))
    text = st.text_area("ForgeASM (one instruction or label per line; `;int` / `;bool` after PRINT)", value=presets[pick], height=170, key=ui.ns_key(inst, "src", pick))
    lines = [ln for ln in text.split("\n") if ln.strip()]
    if not lines:
        st.info("Write or load a listing to run it.")
        return
    if len(lines) > MAX_LISTING_LINES:
        st.warning(f"A listing may have at most {MAX_LISTING_LINES} lines in the Sandbox.")
        return
    try:
        items = ISA.parse_program(text)
    except ISA.AsmSyntaxError as e:
        st.warning(f"This line is not ForgeASM: {e}")
        return
    issues = ISA.validate(items)
    for i in issues[:3]:
        st.warning(f"The listing cannot run: {i.message}")
    s = ui.state(inst).setdefault("lab", {"actions": [], "key": None})
    if s["key"] != text:
        s["actions"], s["key"] = [], text
    sess = ui.fold_machine(items, s["actions"])
    c = st.columns(3)
    with c[0]:
        if st.button("Step one instruction", key=ui.ns_key(inst, "step"), disabled=sess.done):
            s["actions"].append(("step",))
            st.rerun()
    with c[1]:
        if st.button("Run until it stops", key=ui.ns_key(inst, "run"), disabled=sess.done):
            s["actions"].append(("run",))
            st.rerun()
    with c[2]:
        if st.button("Reset the machine", key=ui.ns_key(inst, "reset")):
            s["actions"].append(("reset",))
            st.rerun()
    ui.show_asm(items, "Program", pc=sess.state.pc if not sess.done else None)
    ui.show_state(sess.state, last=sess.last)
    full = MC.execute(items)
    cost = MC.cost_of(full)
    st.caption(f"Whole-program cost: {cost.static} static instruction(s), {cost.dynamic} step(s), {cost.loads} load(s), {cost.stores} store(s) · ends {MC.STATUS_TEXT[full.final.status]}")
    if sess.events:
        V.target_trace(inst, full, selectable=False, upto=len(sess.events), name="trace")


MODES["forgecpu_instruction_lab"] = forgecpu_instruction_lab


# ------------------------------------------------------------------------------------------------ 2. Instruction Selection Studio
def instruction_selection_studio(config: dict[str, Any]) -> None:
    inst = ui.instance_of(config)
    _header("Instruction Selection Studio", "Pick a program and a backend policy. Every IR instruction is shown beside the ForgeASM it became, with the rule that chose it and the provenance of each line.")
    prog, pid = _program_picker(inst, "a14_calc")
    if prog is None:
        return
    pol = _policy_picker(inst)
    opt = _optimize_picker(inst, pid)
    try:
        art = PL.build(prog, pol, optimize=opt)
    except Exception as e:                                            # noqa: BLE001 - a program the backend cannot translate is reported, never a traceback
        st.warning(f"This program could not be translated: {e}")
        return
    ui.show_source(art.source)
    V.translation_ladder(inst, art.gen, name="ladder")
    V.assembly_listing_annotator(inst, art.gen, name="annot")
    V.storage_operand_map(inst, art.gen, name="storage")
    eq = art.equivalence
    st.caption(f"Verdict against the IR: **{eq.status}** · ForgeCPU prints {', '.join(eq.target.output) or ui.NOTHING_PRINTED} · the IR prints {', '.join(eq.source.output) or ui.NOTHING_PRINTED}")


MODES["instruction_selection_studio"] = instruction_selection_studio


# ------------------------------------------------------------------------------------------------ 3. Register Pressure Lab
def register_pressure_lab(config: dict[str, Any]) -> None:
    inst = ui.instance_of(config)
    _header("Register Pressure Lab", "Pick a program and a register count. See each value's live range, the number of values live at every point against the registers, every spill decision and what it all costs.")
    prog, pid = _program_picker(inst, "a14_pressure7")
    if prog is None:
        return
    nregs = st.slider("Registers available", 3, ISA.NUM_REGISTERS, ISA.NUM_REGISTERS, key=ui.ns_key(inst, "regs"))
    opt = _optimize_picker(inst, pid)
    victim = st.radio("Spill victim rule", ["farthest next use (the allocator's rule)", "nearest next use (a deliberately worse rule)"], key=ui.ns_key(inst, "victim"))
    pol = CG.BackendPolicy(num_registers=nregs, defects=(CG.D_WRONG_SPILL_VICTIM,) if victim.startswith("nearest") else ())
    try:
        art = PL.build(prog, pol, optimize=opt)
    except Exception as e:                                            # noqa: BLE001
        st.warning(f"This program could not be translated: {e}")
        return
    V.live_range_timeline(inst, art.optimized, art.analysis, name="ranges")
    out = V.register_pressure_radar(inst, art.optimized, art.analysis, registers=nregs, name="pressure")
    V.spill_decision_board(inst, art.gen, name="spills")
    c = MC.cost_of(art.run)
    st.dataframe([{"Registers": nregs, "Max pressure": out["max"], "Spill slots": art.gen.spill_slots, "Loads": c.loads, "Stores": c.stores, "Steps": c.dynamic, "Verdict": art.equivalence.status}], hide_index=True, width="stretch")
    st.caption("A spill changes where a value lives, never what it is: every verdict above should be EQUIVALENT unless a generator is deliberately wrong.")


MODES["register_pressure_lab"] = register_pressure_lab


# ------------------------------------------------------------------------------------------------ 4. Backend Rescue Bench
def backend_rescue_bench(config: dict[str, Any]) -> None:
    inst = ui.instance_of(config)
    _header("Backend Rescue Bench", "Inject a deliberately wrong generator into a private copy, run it against the IR, read the audits and the first divergence, then remove the defect and verify. A repair is judged by the real equivalence check.")
    prog, pid = _program_picker(inst, "a14_calc")
    if prog is None:
        return
    names = {d: d.replace("_", " ").lower() for d in CG.DEFECTS}
    pick = st.selectbox("Defect to inject", ["(none: a faithful generator)"] + [names[d] for d in CG.DEFECTS], key=ui.ns_key(inst, "defect"))
    defects = tuple(d for d in CG.DEFECTS if names[d] == pick)
    pol = CG.BackendPolicy(defects=defects)
    opt = _optimize_picker(inst, pid)
    try:
        bad = PL.build(prog, pol, optimize=opt)
        good = PL.build(prog, CG.DEFAULT_POLICY, optimize=opt)
    except Exception as e:                                            # noqa: BLE001
        st.warning(f"This program could not be translated: {e}")
        return
    eq = bad.equivalence
    st.markdown(f"**Verdict of the build against the IR: {eq.status}**" + (f" - first difference: {eq.field}" if eq.field else ""))
    st.caption(f"The IR prints {', '.join(eq.source.output) or ui.NOTHING_PRINTED}; the build prints {', '.join(eq.target.output) or ui.NOTHING_PRINTED}.")
    if eq.divergence is not None:
        st.markdown(f"**First divergence:** {CS.first_divergence_text(eq.divergence)}")
    st.dataframe([{"Audit": AU.PROBE_TITLES[p], "Question": AU.PROBE_QUESTIONS[p], "Verdict": AU.run_probe(p, bad.gen, bad).verdict} for p in AU.PROBES if p != AU.MACHINE], hide_index=True, width="stretch")
    ui.show_asm(bad.gen.items, "The build's ForgeASM")
    if defects:
        fixed = st.checkbox("Remove the defect and rebuild", key=ui.ns_key(inst, "fix"))
        if fixed:
            st.markdown(f"**After the repair: {good.equivalence.status}** · listing {good.gen.target_fp} (was {bad.gen.target_fp})")
            st.caption("The old verification belongs to the old listing; it is not current for the new one." if good.gen.target_fp != bad.gen.target_fp else "The listing did not change: this defect does not matter for this program.")


MODES["backend_rescue_bench"] = backend_rescue_bench


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    fn = MODES.get(config.get("mode"))
    if fn is None:
        st.error(f"Unknown Arc 14 sandbox mode: '{config.get('mode')}'")
        return
    fn(config)
