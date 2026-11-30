"""Arc 9's four Sandbox tools: open experimentation over EXACTLY the engine, queries and visuals the missions use.

  ir_construction_bench   build ForgeIR instruction by instruction, reorder / delete, validate, run, inspect
  expression_lowering_lab lower a program incrementally: the next AST node is named, YOU choose its instruction
  branch_label_studio     construct conditional control flow; labels, targets, validation and the real trace update as you edit
  cfg_workshop            take a real IR stream and construct leaders, blocks, edges and reachability

Isolation and bounds: state lives under `cc_arc9_state` with a `sandbox_*` instance id and is never written to the Forge Project
or the Incident Log; nothing here can mark a mission complete. Source <= 1500 characters, drafts <= 80 instructions, execution
bounded. Malformed input is handled, never executed (ForgeIR is data; there is no eval of any kind).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_faults as faults
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_ir_visuals as V
from components.compiler_construction import cc_arc9_lowering as lo
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_queries as Q
from components.compiler_construction import cc_arc9_ui as ui

MAX_CUSTOM_CHARS = P.MAX_SOURCE_CHARS
MAX_DRAFT = 80
CUSTOM = "(write my own program)"
_EXAMPLES = tuple(p for p in F.ALL_PROGRAMS)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    inst = ui.instance_of(config)
    dispatch = {"ir_construction_bench": _bench, "expression_lowering_lab": _lowering_lab, "branch_label_studio": _branch_studio, "cfg_workshop": _cfg_workshop}
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc9_sandbox mode: '{mode}'")
        return
    fn(inst)


def is_complete(instance_id: str) -> bool:
    """Sandbox experimentation never completes a mission."""
    return True


def _source_picker(inst: str, default: str) -> str:
    labels = [f"{p.title} [{p.program_id}]" for p in _EXAMPLES] + [CUSTOM]
    index = next(i for i, p in enumerate(_EXAMPLES) if p.program_id == default)
    choice = st.selectbox("Program", labels, index=index, key=ui.ns_key(inst, "example"))
    if choice == CUSTOM:
        seed = ui.state(inst).setdefault("custom_seed", F.source_of(default))
        return st.text_area("Your ForgeLang V1 program", value=seed, height=150, max_chars=MAX_CUSTOM_CHARS, key=ui.ns_key(inst, "custom"))
    return _EXAMPLES[labels.index(choice)].source


def _not_lowered(prog: P.IRProgram) -> bool:
    if prog.unit is None:
        ui.show_source(prog.source)
        st.warning("Not lowered - " + "; ".join(prog.view.reasons) + ". Lowering proceeds only from an established meaning; the compiler does not invent instructions.")
        return True
    return False


def _draft_panel(inst: str, name: str, source: str, base_opts: ui.BuildOptions, start: list[ir.Instr] | None = None) -> tuple[list[ir.Instr], P.IRProgram | None]:
    """A shared draft editor: append (built field by field), delete, move, reset. Returns the draft and the real engine's judgement of it."""
    s = ui.state(inst).setdefault(name, {"draft": list(start or []), "src": source})
    if s.get("src") != source:                                   # a different program is a different draft: nothing stale survives
        s["draft"], s["src"] = list(start or []), source
    draft: list[ir.Instr] = s["draft"]
    n = len(draft)
    built = ui.instruction_widgets(inst, name, f"_{n}", base_opts)
    if built is not None:
        st.code(built.text(), language=None)
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        if st.button("Append", key=ui.ns_key(inst, name, "append")):
            if built is None:
                st.warning("Complete every field of the instruction first.")
            elif len(draft) >= MAX_DRAFT:
                st.warning(f"Drafts are limited to {MAX_DRAFT} instructions.")
            else:
                draft.append(built)
                st.rerun()
    with c2:
        if draft and st.button("Delete last", key=ui.ns_key(inst, name, "dellast")):
            draft.pop()
            st.rerun()
    with c3:
        if len(draft) > 1 and st.button("Move last up", key=ui.ns_key(inst, name, "moveup")):
            draft[-2], draft[-1] = draft[-1], draft[-2]
            st.rerun()
    with c4:
        if draft and st.button("Reset draft", key=ui.ns_key(inst, name, "reset")):
            draft.clear()
            st.rerun()
    with c5:
        if draft:
            idx = st.number_input("Delete #", 0, max(0, len(draft) - 1), 0, key=ui.ns_key(inst, name, "delidx"))
            if st.button("Delete it", key=ui.ns_key(inst, name, "delat")):
                del draft[int(idx)]
                st.rerun()
    unit = ir.IRUnit(tuple(draft), _symbols(source))
    prog = P.build_program(source, unit) if len(draft) else None
    ui.show_ir(unit, f"Your draft - {len(draft)} instruction(s)")
    return draft, prog


def _symbols(source: str) -> tuple:
    return P.build_program(source).view.symbols if P.build_program(source).view.ready else ()


def _judgement(prog: P.IRProgram | None) -> None:
    if prog is None:
        st.caption("Append an instruction to see the engine judge your draft.")
        return
    rep = prog.report
    st.markdown(f"**Validator: {rep.status}** - {len(rep.issues)} issue(s); execution: **{prog.execution.status}**; status: **{prog.status}**")
    for i in rep.issues[:8]:
        st.caption(f"[{i.code}] {i.message}")
    if prog.execution is not None and prog.execution.output:
        st.caption("Output: " + ", ".join(prog.execution.output_text()))
    if prog.reconciliation is not None and prog.reconciliation.comparable:
        st.caption(prog.reconciliation.statement())


# --- Sandbox 1: ForgeIR Construction Bench ----------------------------------------------------------------------------------------


def _bench(inst: str) -> None:
    st.markdown("### 🛠️ ForgeIR Construction Bench")
    st.caption("Build ForgeIR one instruction at a time. The real validator, block builder and interpreter judge your draft as you go. Nothing here is saved.")
    source = _source_picker(inst, "two_vars")
    base = P.build_program(source)
    if _not_lowered(base):
        return
    opts = ui.options_for(base.unit, extra_temps=6, extra_labels=("L_a", "L_b", "L_c"))
    draft, prog = _draft_panel(inst, "bench", source, opts)
    _judgement(prog)
    tabs = st.tabs(["Inspect an instruction", "Temporaries", "Labels", "Blocks & CFG", "Trace"])
    if prog is not None and len(draft):
        with tabs[0]:
            V.instruction_inspector(inst, prog, "bench_inspect")
        with tabs[1]:
            V.temporary_ledger(inst, prog, "bench_ledger")
        with tabs[2]:
            V.label_jump_map(inst, prog, "bench_labels")
        with tabs[3]:
            V.cfg_explorer(inst, prog, "bench_cfg")
        with tabs[4]:
            V.trace_dossier(inst, prog, "bench_trace")
    else:
        for t in tabs:
            with t:
                st.caption("Build at least one instruction first.")


# --- Sandbox 2: Expression Lowering Lab -------------------------------------------------------------------------------------------


def _lowering_lab(inst: str) -> None:
    st.markdown("### ➗ Expression Lowering Lab")
    st.caption("Lower a program step by step. The lab names the next source construct; YOU choose the instruction. Nothing is shown in advance.")
    source = _source_picker(inst, "prec")
    base = P.build_program(source)
    if _not_lowered(base):
        return
    s = ui.state(inst).setdefault("lab", {"k": 0, "src": source, "log": []})
    if s["src"] != source:
        s["k"], s["src"], s["log"] = 0, source, []
    canon = base.unit.instructions
    k = s["k"]
    ui.show_source(source)
    opts = ui.options_for(base.unit)
    rows = [{"Step": n + 1, "Emitted": x.text()} for n, x in enumerate(canon[:k])]
    st.markdown(f"**Emitted so far - {k} of {len(canon)}**")
    st.code(chr(10).join(f"{r['Step']:>3}  {r['Emitted']}" for r in rows) or "(nothing yet)", language=None)
    if k >= len(canon):
        st.success("The whole program is lowered. Run it below and compare with the source.")
        ui.show_ir(ir.IRUnit(tuple(canon), base.unit.symbols), "Your lowering")
        V.trace_dossier(inst, base, "lab_trace")
        if st.button("Start over", key=ui.ns_key(inst, "lab", "restart")):
            s["k"] = 0
            st.rerun()
        return
    nxt = canon[k]
    node = nxt.prov.source_node_id if nxt.prov else None
    if node:
        vn = base.view.node(node)
        st.markdown(f"**Next construct to lower:** the {vn.kind} node `{node}` - `{base.view.text_of(node)}`. Operands are lowered before the operation that uses them; every computed value gets a fresh temporary.")
    built = ui.instruction_widgets(inst, "lab", f"_{k}", opts)
    if built is not None:
        st.code(built.text(), language=None)
    if st.button("Check and emit", key=ui.ns_key(inst, "lab", "emit")):
        if built is None:
            st.warning("Complete every field of the instruction first.")
        elif ui.judge_instruction(built, nxt)["solved"]:
            s["k"] += 1
            s["log"].append(built.text())
            st.rerun()
        else:
            st.caption("[lab:✗] That is not what the lowering rule for this construct emits at this point. Re-read the rule: what does this node compute or consume, and which temporary is next?")
    if st.checkbox("Worked-example mode (show the rule for this node kind)", key=ui.ns_key(inst, "lab", "worked")):
        rule = lo.RULE_FOR_KIND.get(base.view.node(node).kind) if node else None
        if rule:
            st.markdown(f"Rule `{rule.rule_id}`: {rule.summary}.")


# --- Sandbox 3: Branch & Label Studio ---------------------------------------------------------------------------------------------


def _branch_studio(inst: str) -> None:
    st.markdown("### 🔀 Branch & Label Studio")
    st.caption("Construct conditional control flow. Labels, targets, validation and the real trace update with every edit. Nothing is saved.")
    source = _source_picker(inst, "if_else")
    base = P.build_program(source)
    if _not_lowered(base):
        return
    opts = ui.options_for(base.unit, extra_temps=4, extra_labels=("L_a", "L_b", "L_c"))
    draft, prog = _draft_panel(inst, "studio", source, opts)
    _judgement(prog)
    tabs = st.tabs(["Labels & jumps", "Branches", "Blocks & CFG", "Trace"])
    if prog is not None and prog.unit is not None and len(draft):
        with tabs[0]:
            V.label_jump_map(inst, prog, "studio_labels")
        with tabs[1]:
            V.branch_lowering_view(inst, prog, "studio_branch")
        with tabs[2]:
            V.cfg_explorer(inst, prog, "studio_cfg")
        with tabs[3]:
            V.trace_dossier(inst, prog, "studio_trace")
    else:
        for t in tabs:
            with t:
                st.caption("Build some control flow first.")


# --- Sandbox 4: CFG Workshop ------------------------------------------------------------------------------------------------------


def _cfg_workshop(inst: str) -> None:
    st.markdown("### 🗺️ CFG Workshop")
    st.caption("Take a real instruction stream and construct its leaders, blocks, edges and reachability. You may check against the engine at any time; nothing is graded or saved.")
    labels = [f"{p.title} [{p.program_id}]" for p in _EXAMPLES if p.program_id in ("if_else", "if_only", "nested_if", "integrated", "capstone")] + [f"{v[0]} [abstract: {k}]" for k, v in F.IR_EXAMPLES.items()]
    choice = st.selectbox("Instruction stream", labels, key=ui.ns_key(inst, "stream"))
    if "[abstract:" in choice:
        unit = F.ir_example(choice.split("[abstract: ")[1].rstrip("]"))
        source = None
        if "cycle" in choice:
            st.info("Transfer example: this cyclic CFG is an abstract IR example, NOT a ForgeLang feature (ForgeLang V1 has no loops).")
    else:
        pid = choice.split("[")[-1].rstrip("]")
        base = P.build_program(F.source_of(pid))
        unit, source = base.unit, F.source_of(pid)
    if unit is None or not len(unit):
        st.caption("Nothing to partition.")
        return
    ui.show_ir(unit, "The instruction stream")
    truth = cfgm.build_cfg(unit)
    s = ui.state(inst).setdefault("cfgw", {"stream": choice})
    if s.get("stream") != choice:
        for k in list(s):
            s.pop(k)
        s["stream"] = choice
    labels_i = {n: f"{n}: {i.text()}" for n, i in enumerate(unit.instructions)}
    picked = st.multiselect("1. Choose the leaders", list(labels_i.values()), key=ui.ns_key(inst, "leaders"))
    leaders = sorted(n for n, lab in labels_i.items() if lab in picked)
    if not leaders:
        st.caption("Choose at least one leader to see the blocks they produce.")
        return
    blocks = cfgm.build_blocks(unit, set(leaders))
    st.code(chr(10).join(f"{b.id}: instructions {b.start}–{b.end - 1}" for b in blocks), language=None)
    kinds = st.multiselect("2. Choose the edges (block → block [kind])", [f"{a} -> {b} [{k}]" for a in [x.id for x in blocks] for b in [x.id for x in blocks] for k in cfgm.EDGE_KINDS],
                           key=ui.ns_key(inst, "edges"))
    mine = frozenset((e.split(" -> ")[0], e.split(" -> ")[1].split(" [")[0], e.split("[")[1].rstrip("]")) for e in kinds)
    reach = st.multiselect("3. Which blocks are reachable from the entry?", [b.id for b in blocks], key=ui.ns_key(inst, "reach"))
    if st.button("Check against the engine", key=ui.ns_key(inst, "check")):
        mine_cfg = cfgm.build_cfg(unit, blocks)
        st.markdown(f"- Leaders: **{'canonical' if set(leaders) == set(cfgm.find_leaders(unit)) else 'different from canonical'}**")
        st.markdown(f"- Edges justified by your blocks' terminators: **{'all and only yours' if mine == mine_cfg.edge_set() else f'{len(mine - mine_cfg.edge_set())} unjustified, {len(mine_cfg.edge_set() - mine)} missing'}**")
        st.markdown(f"- Reachable set: **{'correct' if set(reach) == set(mine_cfg.reachable) else 'different'}** for your blocks and edges")
        for issue in cfgm.check_cfg(mine_cfg, unit)[:4]:
            st.caption(f"[{issue.code}] {issue.message}")
    if st.checkbox("Show what the engine derives (sandbox only)", key=ui.ns_key(inst, "reveal")):
        V.cfg_explorer(inst, unit, "cfgw_cfg")
