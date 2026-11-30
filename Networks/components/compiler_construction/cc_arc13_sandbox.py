"""Arc 13's four Sandbox tools, all driven by the SAME analysis engine, worklist solver and Arc 11 / Arc 12 machinery the missions use (no copied semantics):

    dataflow_workbench          Dataflow Workbench: pick a program and an analysis, process the worklist one block at a time or to the fixed point, inspect every fact and WHY it is there
    use_def_explorer            Use-Def Explorer: pick an instruction and see the definitions it creates, the uses it makes and the definitions that may reach it (use-def and def-use links)
    liveness_studio             Liveness Studio: a backward-analysis environment: USE / DEF, LIVE-IN / LIVE-OUT, and hypothetical uses that make the old result STALE and recompute
    worklist_fixed_point_lab    Worklist & Fixed-Point Lab: a controlled analysis fault -> RUN -> FIND THE ERROR -> REPAIR -> REANALYZE -> VERIFY, plus facts that went stale

Sandbox state is instance-scoped (`cc_arc13_state[<instance>]`). It never touches mission progress, the Forge Project, the program-analysis contract or the Incident Log, and nothing here is graded or
saved. Hypothetical edits are edits of a PRIVATE COPY of the program, not of a Compiler Forge artifact.
"""

from __future__ import annotations

import re
from typing import Any

import streamlit as st

from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_decisions as D
from components.compiler_construction import cc_arc13_defuse as DU
from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction import cc_arc13_fixtures as F
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction import cc_arc13_ui as ui
from components.compiler_construction import cc_arc13_visuals as V

MAX_CUSTOM_CHARS = 1200
CUSTOM = "(write my own ForgeLang program)"
IR_PREFIX = "IR: "
MODES: dict = {}
BOUNDARIES = {MD.RD: (MD.BOUNDARY_EMPTY,), MD.LV: (MD.BOUNDARY_OBSERVABLE, MD.BOUNDARY_EMPTY)}


def is_complete(instance_id: str) -> bool:
    """Sandbox experimentation never completes a mission."""
    return True


def _program_picker(inst: str, default: str, *, custom: bool = True):
    labels = [f"{p.title} [{pid}]" for pid, p in F.PROGRAMS.items()] + [f"{IR_PREFIX}{F.IR_EXAMPLES[n][0]} [{n}]" for n in F.IR_EXAMPLES]
    if custom:
        labels.append(CUSTOM)
    base = [x for x in labels if x.endswith(f"[{default}]")]
    choice = st.selectbox("Program", labels, index=labels.index(base[0]) if base else 0, key=ui.ns_key(inst, "example"))
    if choice == CUSTOM:
        src = st.text_area("Your ForgeLang V1 program", value=(F.PROGRAMS[default] if default in F.PROGRAMS else F.PROGRAMS["a13_branch"]).source, height=150, max_chars=MAX_CUSTOM_CHARS, key=ui.ns_key(inst, "custom"))
        prep = PR.prepare(src)
        if not prep.ready:
            st.warning("This program is not ready to analyze: " + ("; ".join(prep.reasons) or "it does not pass the earlier stages") + ". Analysis only works on programs the compiler's earlier stages accepted.")
            return None, choice
        if not len(prep.program.instructions):
            st.warning("This program has no instructions, so there is nothing to analyze.")
            return None, choice
        if len(DU.graph_of(prep.program).blocks) > MD.MAX_BLOCKS:
            st.warning(f"This program has more than {MD.MAX_BLOCKS} basic blocks, which is more than the analysis workspace accepts. Try a smaller program.")
            return None, choice
        return prep.program, choice
    name = choice.rsplit("[", 1)[1].rstrip("]")
    if choice.startswith(IR_PREFIX):
        st.info(F.IR_NOTE)
    return F.program_of(name), choice


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:40]


def _header(title: str, blurb: str) -> None:
    st.markdown(f"#### {title}")
    st.markdown(blurb)
    st.caption("Static analysis of the course's abstract ForgeIR: the facts describe what MAY happen on some execution, not the values of one run, and they are about program values rather than runtime storage.")


def _analysis_picker(inst: str, key: str, *, allow_both: bool = False):
    kind = st.radio("Analysis", [MD.RD, MD.LV], format_func=lambda k: f"{MD.KIND_NAMES[k]} ({MD.DIRECTION[k].lower()})", horizontal=True, key=ui.ns_key(inst, key, "kind"))
    bnd = st.radio("Boundary fact", BOUNDARIES[kind], horizontal=True, key=ui.ns_key(inst, key, "bnd", kind),
                   help="Reaching definitions start from nothing defined. For liveness: is anything needed after the program ends? The observable final state says yes (the final values of variables are part of what a program does).")
    return kind, (None if bnd == MD.DEFAULT_BOUNDARY[kind] else bnd)


# ---------------------------------------------------------------------------------------------------- 1. Dataflow Workbench
def _workbench(inst: str) -> None:
    _header("🧭 Dataflow Workbench", "Choose a program and an analysis. Process the worklist one block at a time or run to the fixed point, then click any fact to see why it is there.")
    base, label = _program_picker(inst, "a13_branch")
    if base is None:
        return
    kind, bnd = _analysis_picker(inst, "wb")
    key = f"wb_{_slug(label)}_{kind}_{bnd}"
    s = ui.state(inst).setdefault(key, {"actions": [], "edits": [], "stale": None})
    program = ui.fold_use_edits(base, s["edits"])
    if len(program.instructions) and len(DU.graph_of(program).blocks) > MD.MAX_BLOCKS:
        st.warning(f"This program has more than {MD.MAX_BLOCKS} blocks.")
        return
    ui.show_program(program, "Program (a private copy)" if s["edits"] else "Program")
    ui.show_blocks(program)
    sess = ui.fold_solver(program, kind, s["actions"], boundary=bnd)
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("Process next block", key=ui.ns_key(inst, key, "step"), disabled=sess.done):
            s["actions"].append(("step",))
            st.rerun()
    with c2:
        if st.button("Run to the fixed point", key=ui.ns_key(inst, key, "run"), disabled=sess.done):
            s["actions"].append(("run",))
            st.rerun()
    with c3:
        if st.button("Reset", key=ui.ns_key(inst, key, "reset")):
            s["actions"].append(("reset",))
            st.rerun()
    if s["stale"] is not None:
        fr = A.freshness(s["stale"], program, kind, MD.VARS_SYMBOLS)
        st.warning(f"The analysis you computed BEFORE your edit is {fr} for the edited program - it describes a program that no longer exists. Run the analysis again for the edited copy.")
    st.markdown(f"**Iteration count: {sess.state.count} · {sess.status}**" + (" · converged: the worklist is empty" if sess.status == MD.CONVERGED else ""))
    V.direction_compass(inst, program, kind, name=f"{key}_dir")
    V.worklist_conveyor(inst, sess, name=f"{key}_conv")
    V.program_fact_map(inst, program, None, kind=kind, facts=sess.facts(), current=sess.last.block if sess.last else None, caption=f"{MD.KIND_NAMES[kind]} · {sess.status}", name=f"{key}_map")
    if sess.done:
        res = sess.result()
        v = A.validate(program, res)
        st.caption(f"Engine validation: {'VALID: the facts are a fixed point of the equations' if v.valid else 'REJECTED: ' + ', '.join(v.codes())}.")
        with st.expander("Why is this fact here? (provenance)", expanded=True):
            V.reaching_flow(inst, program, res, name=f"{key}_why")
        with st.expander("Fixed-point timeline"):
            V.fixed_point_timeline(inst, program, res, name=f"{key}_tl")
        with st.expander("Static facts versus one real run (Arc 11)"):
            _static_vs_dynamic(inst, program, res)
    else:
        st.caption("Provenance and the timeline appear once the analysis has converged; the facts above are exactly what the solver has so far.")
    with st.expander("Hypothetical edit (a Sandbox-local copy, not your Compiler Forge program)"):
        syms = tuple((v.vid, v.name) for v in DU.extract(program, MD.VARS_SYMBOLS).vars)
        if syms:
            c1, c2 = st.columns(2)
            with c1:
                pick = st.selectbox("Insert a read of", [f"{n} ({sid})" for sid, n in syms], index=None, key=ui.ns_key(inst, key, "ed_sym", str(len(s["edits"]))), placeholder="Choose a variable...")
            with c2:
                at = st.selectbox("before instruction", [str(n) for n in range(len(program) + 1)], index=None, key=ui.ns_key(inst, key, "ed_at", str(len(s["edits"]))), placeholder="Choose a position...")
            if st.button("Apply the hypothetical edit", key=ui.ns_key(inst, key, "ed_go")) and pick is not None and at is not None:
                if sess.done:
                    s["stale"] = A.record_of(sess.result())
                s["edits"].append((int(at), pick.rsplit("(", 1)[1].rstrip(")")))
                s["actions"] = []
                st.rerun()
        if s["edits"] and st.button("Undo the edits", key=ui.ns_key(inst, key, "ed_undo")):
            s["edits"], s["actions"], s["stale"] = [], [], None
            st.rerun()
    st.caption("Nothing you do here is saved or graded: it never changes mission progress, your Compiler Forge project or the Incident Log.")


def _static_vs_dynamic(inst: str, program, res: MD.AnalysisResult) -> None:
    if res.kind == MD.RD:
        dyn = A.dynamic_reaching(program)
        if not dyn:
            st.caption("The run executed no read of a variable.")
            return
        du = DU.extract(program, MD.VARS_SYMBOLS)
        rows = []
        for i, d in sorted(dyn.items()):
            use = next((u for u in du.uses if u.instr == i), None)
            static = frozenset(x.did for x in du.defs_of(use.var) if x.did in res.before[i]) if use else frozenset()
            rows.append({"Read at instruction": i, "STATIC (may reach)": ui.fmt(static), "DYNAMIC (this one run)": ui.fmt(d), "Run's set inside the static set": "yes" if d <= static else "NO"})
        st.dataframe(rows, hide_index=True, width="stretch")
    else:
        live = A.dynamic_live_after(program)
        rows = [{"After instruction": i, "STATIC live (this analysis)": ui.fmt(res.after[i]), "needed LATER on this one run": ui.fmt(dl)} for i, dl in live[:40]]
        st.dataframe(rows, hide_index=True, width="stretch")
    st.caption("The run is one path; the analysis covers every path the graph allows. A fact that did not occur on this run is not contradicted by it.")


# ---------------------------------------------------------------------------------------------------- 2. Use-Def Explorer
def _usedef(inst: str) -> None:
    _header("🔗 Use-Def Explorer", "Click an instruction to see the definitions it creates, the variables it uses and the definitions that may reach it - with the definition-use and use-definition links of the whole program.")
    program, label = _program_picker(inst, "a13_nested")
    if program is None:
        return
    key = f"ud_{_slug(label)}"
    pol = st.radio("Variables to track", [MD.VARS_SYMBOLS, MD.VARS_ALL], format_func=lambda x: "program variables only" if x == MD.VARS_SYMBOLS else "variables AND temporaries", horizontal=True, key=ui.ns_key(inst, key, "pol"))
    du = DU.extract(program, pol)
    rd = A.solve_cached(program, MD.RD, pol, None)
    ui.show_program(program)
    V.defuse_ledger(inst, program, vars_policy=pol, name=f"{key}_ledger")
    opts = [f"{i}: {x.text()}" for i, x in enumerate(program.instructions)]
    pick = st.selectbox("Instruction", opts, index=None, key=ui.ns_key(inst, key, "ins"), placeholder="Choose an instruction...")
    ud = A.use_def_chains(program, rd)
    dudu = A.def_use_chains(program, rd)
    if pick is not None:
        i = int(pick.split(":")[0])
        d = du.def_at(i)
        uses = [u for u in du.uses if u.instr == i]
        st.markdown(f"**Instruction {i}: `{program.instructions[i].text()}`** (block {DU.graph_of(program).block_of(i)})")
        rows = [{"Defines": f"{d.did}: {du.label(d.var)}" if d else "-", "Uses": ", ".join(f"{u.uid}: {du.label(u.var)}" for u in uses) or "-",
                 "Reaching definitions of what it uses": "; ".join(f"{u.uid} ← {ui.fmt(ud[u.uid])}" for u in uses) or "-", "Uses that this definition may supply": ui.fmt(dudu[d.did]) if d else "-"}]
        st.dataframe(rows, hide_index=True, width="stretch")
        lab = {x.did: du.def_label(x.did) for x in du.defs}
        if uses:
            for u in uses:
                st.markdown(f"**Why can these definitions reach {u.uid}?**")
                for did in ud[u.uid]:
                    ex = A.explain(program, rd, DU.graph_of(program).block_of(i), "IN", did) if did in rd.IN(DU.graph_of(program).block_of(i)) else None
                    st.caption(f"{lab[did]} - " + (ex.lines[1].strip("• ") if ex is not None and len(ex.lines) > 1 else "it reaches this point inside the block, from an earlier instruction of the same block"))
    st.markdown("**Use-definition links (for every use: the definitions that may supply it)**")
    st.dataframe([{"Use": u.uid, "Variable": du.label(u.var), "Instruction": u.instr, "May be supplied by": ui.fmt(ud[u.uid])} for u in du.uses], hide_index=True, width="stretch")
    st.markdown("**Definition-use links (for every definition: the uses it may supply)**")
    st.dataframe([{"Definition": x.did, "Variable": du.label(x.var), "Instruction": x.instr, "May supply": ui.fmt(dudu[x.did])} for x in du.defs], hide_index=True, width="stretch")
    st.caption("Facts are about program values (definitions and uses), identified by variable identity - not by spelling and not by runtime storage location.")


# ---------------------------------------------------------------------------------------------------- 3. Liveness Studio
def _liveness(inst: str) -> None:
    _header("📡 Liveness Studio", "A backward-analysis environment. Inspect a block's USE and DEF, LIVE-IN and LIVE-OUT, and insert a hypothetical use to watch liveness expand - the old result becomes stale and the new one is computed.")
    base, label = _program_picker(inst, "a13_dead_store")
    if base is None:
        return
    bnd = st.radio("Boundary fact", BOUNDARIES[MD.LV], horizontal=True, key=ui.ns_key(inst, "ls", "bnd"))
    bnd = None if bnd == MD.DEFAULT_BOUNDARY[MD.LV] else bnd
    key = f"ls_{_slug(label)}_{bnd}"
    s = ui.state(inst).setdefault(key, {"edits": []})
    program = ui.fold_use_edits(base, s["edits"])
    orig = A.solve_cached(base, MD.LV, MD.VARS_SYMBOLS, bnd)
    res = A.solve_cached(program, MD.LV, MD.VARS_SYMBOLS, bnd)
    ui.show_program(program, "Program (a private copy with your hypothetical uses)" if s["edits"] else "Program")
    V.live_value_radar(inst, program, res, name=f"{key}_radar")
    V.program_fact_map(inst, program, res, name=f"{key}_map")
    g = DU.graph_of(program)
    b = st.selectbox("Block", g.blocks, index=0, key=ui.ns_key(inst, key, "blk"))
    V.gen_kill_lens(inst, program, res, b, name=f"{key}_lens")
    V.merge_junction_view(inst, program, res, b, name=f"{key}_mj")
    with st.expander("Why is this variable live (or not)?", expanded=False):
        V.reaching_flow(inst, program, res, name=f"{key}_why")
    st.markdown("**Hypothetical use**")
    d = DU.extract(base, MD.VARS_SYMBOLS)
    c1, c2 = st.columns(2)
    with c1:
        pick = st.selectbox("Insert a read of", [f"{v.name} ({v.vid})" for v in d.vars], index=None, key=ui.ns_key(inst, key, "sym", str(len(s["edits"]))), placeholder="Choose a variable...")
    with c2:
        at = st.selectbox("before instruction", [str(n) for n in range(len(program) + 1)], index=None, key=ui.ns_key(inst, key, "at", str(len(s["edits"]))), placeholder="Choose a position...")
    if st.button("Insert the hypothetical read", key=ui.ns_key(inst, key, "go")) and pick is not None and at is not None:
        s["edits"].append((int(at), pick.rsplit("(", 1)[1].rstrip(")")))
        st.rerun()
    if s["edits"] and st.button("Undo the last edit", key=ui.ns_key(inst, key, "undo")):
        s["edits"].pop()
        st.rerun()
    if s["edits"]:
        fr = A.freshness(A.record_of(orig), program, MD.LV, MD.VARS_SYMBOLS)
        st.warning(f"The analysis of the ORIGINAL program is **{fr}** for your edited program; the liveness above was recomputed.")
        V.analysis_diff_view(inst, base, orig, res, title="Liveness before versus after your hypothetical use (block facts)", name=f"{key}_diff") if len(DU.graph_of(base).blocks) == len(g.blocks) else st.caption("The edit changed the block structure, so block facts are not compared one to one.")
    st.caption("This is a hypothetical, Sandbox-local edit of a private copy. Nothing here is saved or graded.")


# ---------------------------------------------------------------------------------------------------- 4. Worklist & Fixed-Point Lab
STALE_LABEL = "Stale facts (computed before the program was edited)"


def _lab(inst: str) -> None:
    _header("🧪 Worklist & Fixed-Point Lab", "Pick a controlled analysis fault, RUN the analysis, FIND the error, REPAIR it, REANALYZE and VERIFY - the real solver and validator judge every step.")
    program, label = _program_picker(inst, "ir_countdown")
    if program is None:
        return
    kind, bnd = _analysis_picker(inst, "lab")
    key = f"lab_{_slug(label)}_{kind}_{bnd}"
    truth = A.solve_cached(program, kind, MD.VARS_SYMBOLS, bnd)
    faults = {FL.FAULT_META[fb.fault][0]: fb for fb in FL.enumerate_faults(program, kind, bnd)}
    pick = st.selectbox("Controlled fault", list(faults) + [STALE_LABEL], index=None, key=ui.ns_key(inst, key, "fault"), placeholder="Choose a fault to inject...")
    ui.show_program(program)
    if pick is None:
        st.caption("Choose a fault to begin. The faults are real changes to how the solver works; nothing here is a canned answer.")
        return
    if pick == STALE_LABEL:
        _stale_lab(inst, key, program, kind, bnd, truth)
        return
    fb = faults[pick]
    st.markdown("**1 · RUN**")
    ok, sess = ui.solver_task(inst, f"{key}_{fb.fault}_run", program, kind, lambda x: x.done, goal_text="run the faulty analysis until its worklist is empty", boundary=bnd, policy=fb.policy, show=lambda x: (V.worklist_conveyor(inst, x, name=f"{key}_conv")))
    if not ok:
        return
    sub = fb.faulty
    V.program_fact_map(inst, program, sub, name=f"{key}_sub")
    st.caption(f"Status the faulty analysis reports: {sub.status} after {sub.step_count} processings.")
    st.markdown("**2 · FIND THE ERROR**")
    c = st.selectbox("Where do the submitted facts first differ from the correct ones?", ["(choose)"] + [f"{b} {s_}" for b in truth.order for s_ in (("IN", "OUT") if truth.direction == MD.FORWARD else ("OUT", "IN"))] + ["nowhere"], key=ui.ns_key(inst, key, "where"))
    if c != "(choose)":
        right = f"{fb.divergence.block} {fb.divergence.side}" if fb.divergence else "nowhere"
        st.caption("[error:✓] That is the first block boundary where the facts differ." if c == right else "[error:✗] Not the first place. Compare each boundary, in the order the analysis visits the blocks, with the equations.")
    v = A.validate(program, sub)
    st.caption("Engine validation of the submitted facts: " + ("VALID" if v.valid else "REJECTED - " + ", ".join(v.codes())) + ".")
    st.markdown("**3 · REPAIR  ·  4 · REANALYZE  ·  5 · VERIFY**")
    ok2, fixes = ui.repair_task(inst, f"{key}_{fb.fault}_fix", fb, show=lambda r, vv: V.program_fact_map(inst, program, r, name=f"{key}_re"))
    if ok2:
        st.success("Verified: the re-run analysis equals the faithful analysis and passes the engine's validation (a fixed point of the equations).")
        st.caption(f"What went wrong: {fb.wrong}.")
    st.caption("Nothing here is saved or graded: it never changes mission progress, your Compiler Forge project or the Incident Log.")


def _stale_lab(inst: str, key: str, program, kind: str, bnd, truth: MD.AnalysisResult) -> None:
    ed = ui.fold_use_edits(program, [(0, DU.extract(program, MD.VARS_SYMBOLS).vars[0].vid)]) if DU.extract(program, MD.VARS_SYMBOLS).vars else program
    st.markdown("**The facts below were computed for an EARLIER version of this program; the program has since been edited (a read was inserted at the start).**")
    ui.show_program(ed, "The program now")
    old = A.record_of(truth)
    fr = A.freshness(old, ed, kind, MD.VARS_SYMBOLS)
    items = {"The result is": fr}
    st.markdown(f"**1 · RUN** - freshness of the old result for the current program: **{fr}**")
    ok, why, codes = D.authorize(ed, truth)
    st.markdown("**2 · FIND THE ERROR** - the engine's validation of the old result against the current program: " + ("VALID" if ok else "REJECTED - " + ", ".join(codes) + f" ({why})"))
    if st.button("Recompute the analysis for the current program", key=ui.ns_key(inst, key, "recompute")):
        ui.state(inst)[f"{key}_re"] = True
    if ui.state(inst).get(f"{key}_re"):
        new = A.solve(ed, kind, MD.VARS_SYMBOLS, bnd)
        fr2 = A.freshness(A.record_of(new), ed, kind, MD.VARS_SYMBOLS)
        st.markdown(f"**3 · REPAIR / 4 · REANALYZE / 5 · VERIFY** - recomputed: freshness **{fr2}**, validation " + ("VALID" if A.validate(ed, new).valid else "REJECTED") + ".")
        V.program_fact_map(inst, ed, new, name=f"{key}_new")
    del items


MODES.update({"dataflow_workbench": _workbench, "use_def_explorer": _usedef, "liveness_studio": _liveness, "worklist_fixed_point_lab": _lab})


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    inst = ui.instance_of(config)
    fn = MODES.get(config.get("mode"))
    if fn is None:
        st.error(f"Unknown cc_arc13_sandbox mode: '{config.get('mode')}'")
        return
    fn(inst)
