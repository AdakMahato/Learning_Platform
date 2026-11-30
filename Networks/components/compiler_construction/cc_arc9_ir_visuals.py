"""Compiler Construction Arc 9's eleven learner-facing visual experiences.

Every function takes a REAL `IRProgram` (or an `IRUnit`) and renders a projection of it obtained through `cc_arc9_queries`. No
instruction, temporary, symbol, label, block or edge is authored here. Selections live in instance-scoped, namespaced widget
state. Every visual has a text form (graphs are paired with tables / arrows in words); meaning is never carried by colour
alone (states are spelled out: reachable / UNREACHABLE, defined / UNRESOLVED, valid / INVALID). Nothing animates continuously.

   1 pipeline_lens              Source -> AST -> semantic facts -> lowering decision -> IR
   2 expression_lowering_tree   an expression's subtree beside the instructions and temporaries it produces
   3 temporary_ledger           each temporary: definition, consumers, source construct, current value
   4 instruction_inspector      "Why this instruction?" for a selected instruction
   5 symbol_operand_lens        source identifier -> semantic symbol -> READ / WRITE operands
   6 value_provenance_map       an expression's value travelling: node -> temporary -> instruction -> consumers -> observable effect
   7 branch_lowering_view       the condition, the CJUMP, its two targets, and what actually happened when it executed
   8 label_jump_map             labels, who jumps to them, unresolved / duplicate targets
   9 basic_block_builder        the instruction stream with leaders and block boundaries
  10 cfg_explorer               blocks, edges (true / false / jump / fall), predecessors, successors, reachability
  11 trace_dossier              the real execution trace, step by step, plus source/IR reconciliation and the verification ladder
"""

from __future__ import annotations

import functools

import streamlit as st

from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_lowering as lo
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_queries as Q
from components.compiler_construction import cc_arc9_semantics as sem
from components.compiler_construction import cc_arc9_ui as ui


def _guard(fn):
    @functools.wraps(fn)
    def wrapper(inst, prog, *args, **kwargs):
        if prog is None or getattr(prog, "unit", None) is None:
            why = "; ".join(prog.view.reasons) if prog is not None and getattr(prog, "view", None) is not None and prog.view.reasons else "nothing to show"
            st.info(f"Not lowered - {why}. The compiler does not invent instructions for a program whose meaning was not established.")
            return None
        return fn(inst, prog, *args, **kwargs)
    return wrapper


def _pick(inst: str, name: str, label: str, options: list[str], index: int = 0) -> int:
    if not options:
        return -1
    choice = st.selectbox(label, options, index=min(index, len(options) - 1), key=ui.ns_key(inst, name))
    return options.index(choice)


def _table(rows: list[dict]) -> None:
    if rows:
        st.dataframe(rows, hide_index=True, width="stretch")


# --- 1. Source -> IR Pipeline Lens -----------------------------------------------------------------------------------------------


def pipeline_lens(inst: str, prog: P.IRProgram, name: str = "pipe") -> dict | None:
    st.markdown("### 🔭 Source → IR Pipeline Lens")
    ui.show_source(prog.source)
    _table(Q.pipeline_rows(prog))
    if not prog.view.ready or prog.unit is None:
        st.info("Not lowered - " + "; ".join(prog.view.reasons) + ". Lowering proceeds only from an established meaning.")
        return None
    order = [n for n in prog.view.order() if prog.view.node(n).kind not in ("Program", "StmtList")]
    if not order:
        st.caption("An empty program has no nodes to lower.")
        return None
    labels = [f"{n}  {prog.view.node(n).kind}  `{prog.view.text_of(n)[:30]}`" for n in order]
    i = _pick(inst, f"{name}_node", "Select an AST node", labels)
    nid = order[i]
    vn = prog.view.node(nid)
    st.code(chr(10).join(ln if not ln.strip().startswith(nid + " ") else ln + "    ◀ selected" for ln in Q.ast_lines(prog)), language=None)
    facts = [f"kind: {vn.kind}"]
    if prog.view.type_of(nid):
        facts.append(f"type: {prog.view.type_of(nid)}")
    sym = prog.view.symbol_of(nid)
    if sym:
        facts.append(f"bound symbol: {sym.sid} ({sym.name} : {sym.type})")
    st.markdown("**Semantic facts (from the Arc 7/8 handoff):** " + "; ".join(facts))
    rule = lo.RULE_FOR_KIND.get(vn.kind)
    st.markdown(f"**Lowering decision:** rule `{rule.rule_id}` - {rule.summary}" if rule else "**Lowering decision:** none")
    idx = Q.instructions_of_node(prog, nid)
    st.markdown("**ForgeIR produced directly by this node:** " + (", ".join(f"`{n}: {prog.unit.instructions[n].text()}`" for n in idx) if idx else "(nothing - its children carry the work)"))
    return {"node": nid, "instructions": idx}


# --- 2. Expression Lowering Tree -------------------------------------------------------------------------------------------------


@_guard
def expression_lowering_tree(inst: str, prog: P.IRProgram, name: str = "tree") -> dict | None:
    st.markdown("### 🌳 Expression Lowering Tree")
    v = prog.view
    exprs = [n for n in v.order() if v.node(n).kind in ("Binary", "Unary", "IntegerLiteral", "BooleanLiteral", "Identifier")]
    roots = [n for n in exprs if v.node(n).parent and v.node(v.node(n).parent).kind not in ("Binary", "Unary")]
    if not roots:
        st.caption("This program has no expressions.")
        return None
    labels = [f"{n}  `{v.text_of(n)[:40]}`" for n in roots]
    i = _pick(inst, f"{name}_root", "Select an expression", labels)
    root = roots[i]
    emitted: list[tuple[str, int]] = []

    def post(nid):
        vn = v.node(nid)
        for _, c in vn.children:
            post(c)
        for k in Q.instructions_of_node(prog, nid):
            emitted.append((nid, k))

    post(root)

    def show(nid, d):
        vn = v.node(nid)
        ks = Q.instructions_of_node(prog, nid)
        out = prog.unit.instructions[ks[0]].dest.name if ks and prog.unit.instructions[ks[0]].dest is not None else "-"
        txt = {"Binary": f" {vn.operator}", "Unary": f" {vn.operator}", "Identifier": f" {vn.name}", "IntegerLiteral": f" {vn.value}", "BooleanLiteral": f" {sem.value_text(vn.value)}"}.get(vn.kind, "")
        return [f"{'  ' * d}{vn.kind}{txt}  →  {prog.unit.instructions[ks[0]].text() if ks else '(none)'}   [result: {out}]"] + [x for _, c in vn.children for x in show(c, d + 1)]

    st.code(chr(10).join(show(root, 0)), language=None)
    st.markdown("**Order the lowering rules emit these instructions (operands first, left before right):**")
    st.code(chr(10).join(f"{n + 1}. {prog.unit.instructions[k].text()}    (from {nid})" for n, (nid, k) in enumerate(emitted)), language=None)
    return {"root": root, "emitted": [k for _, k in emitted]}


# --- 3. Temporary Ledger ---------------------------------------------------------------------------------------------------------


def temporary_ledger(inst: str, prog: P.IRProgram | ir.IRUnit, name: str = "ledger") -> dict | None:
    st.markdown("### 📒 Temporary Ledger")
    unit = prog.unit if isinstance(prog, P.IRProgram) else prog
    if unit is None:
        st.info("Not lowered - there is no ledger without instructions.")
        return None
    ex = prog.execution if isinstance(prog, P.IRProgram) else None
    step = None
    if ex is not None and ex.steps:
        n = len(ex.steps)
        at = st.slider("Execution step (see each temporary's value as the program runs)", 0, n, n, key=ui.ns_key(inst, name, "step"))
        step = ex.steps[at - 1] if at else None
    source = prog.source if isinstance(prog, P.IRProgram) else None
    rows = Q.temp_ledger(unit, step, source)
    _table(rows)
    dup = [n for n, c in ((k, sum(1 for i in unit.instructions if i.defines() is not None and i.defines().name == k)) for k in unit.definitions()) if c > 1]
    undefined = sorted({u.name for i in unit.instructions for u in i.uses() if isinstance(u, ir.Temp)} - set(unit.definitions()))
    if dup:
        st.warning(f"Defined more than once (reuse): {', '.join(dup)}")
    if undefined:
        st.warning(f"Consumed but never defined: {', '.join(undefined)}")
    return {"rows": rows, "step": step.index if step else None}


# --- 4. Instruction Inspector ----------------------------------------------------------------------------------------------------


@_guard
def instruction_inspector(inst: str, prog: P.IRProgram, name: str = "inspect", index: int | None = None) -> Q.Explanation | None:
    st.markdown("### 🔬 Instruction Inspector - why this instruction?")
    if not len(prog.unit):
        st.caption("There are no instructions.")
        return None
    if index is None:
        index = _pick(inst, f"{name}_instr", "Select an instruction", [f"{n}: {i.text()}" for n, i in enumerate(prog.unit.instructions)])
    ex = Q.explain_instruction(prog, index)
    for line in ex.sentences():
        st.markdown(f"- {line}")
    _table([{"Slot": s, "Category": c, "Value": t} for s, c, t in ex.operands])
    return ex


# --- 5. Symbol Operand Lens ------------------------------------------------------------------------------------------------------


@_guard
def symbol_operand_lens(inst: str, prog: P.IRProgram, name: str = "symbols") -> dict | None:
    st.markdown("### 🏷️ Symbol Operand Lens - the spelling may disappear, the identity must survive")
    rows = Q.symbol_occurrences(prog)
    if not rows:
        st.caption("This program declares and uses no names.")
        return None
    _table(rows)
    i = _pick(inst, f"{name}_occ", "Select a name occurrence", [f"{r['Node']}  `{r['Source']}`  line {r['Line']}, column {r['Column']}  ({r['Role']})" for r in rows])
    r = rows[i]
    st.markdown(f"**Source spelling** `{r['Source']}` → **semantic symbol** `{r['Symbol']}` ({r['Type']}, declared at {r['Declared at']}) → **IR operand** in instruction(s) {r['IR']}")
    same = [x for x in rows if x["Source"] == r["Source"]]
    symbols = sorted({x["Symbol"] for x in same})
    if len(symbols) > 1:
        st.markdown(f"⚠️ **The spelling `{r['Source']}` names {len(symbols)} different symbols here: {', '.join(symbols)}.** The IR keeps them apart.")
    return {"occurrence": r["Node"], "symbol": r["Symbol"], "spelling_symbols": symbols}


# --- 6. Value Provenance Map -----------------------------------------------------------------------------------------------------


@_guard
def value_provenance_map(inst: str, prog: P.IRProgram, name: str = "prov") -> dict | None:
    st.markdown("### 🧭 Value Provenance Map")
    unit = prog.unit
    defs = unit.definitions()
    if not defs:
        st.caption("No temporaries are defined.")
        return None
    names = sorted(defs, key=lambda n: defs[n])
    i = _pick(inst, f"{name}_temp", "Select a temporary", names)
    t = names[i]
    chain = []
    at = defs[t]
    ins = unit.instructions[at]
    node = Q.node_of_instruction(prog, at)
    src = prog.view.text_of(node) if node and prog.view.ready else ""
    chain.append(f"AST: {prog.view.node(node).kind + ' ' + node + ' `' + src + '`' if node else '(none)'}")
    chain.append(f"defining instruction {at}: {ins.text()}")
    frontier, seen = [t], set()
    effects = []
    while frontier:
        cur = frontier.pop()
        if cur in seen:
            continue
        seen.add(cur)
        for k in unit.consumers().get(cur, ()):
            c = unit.instructions[k]
            chain.append(f"consumed by instruction {k}: {c.text()}")
            if c.kind in (ir.PRINT, ir.WRITE, ir.CJUMP):
                effects.append((k, c))
            d = c.defines()
            if isinstance(d, ir.Temp):
                frontier.append(d.name)
    st.code(chr(10).join(f"{'  ' * min(n, 1)}{'→ ' if n else ''}{x}" for n, x in enumerate(chain)), language=None)
    if effects:
        st.markdown("**Observable effects this value reaches:** " + "; ".join(f"`{c.text()}` (instruction {k})" for k, c in effects))
    else:
        st.markdown("**This value reaches no observable effect** (it is never printed, stored, or used to branch).")
    return {"temp": t, "effects": [k for k, _ in effects]}


# --- 7. Branch Lowering View -----------------------------------------------------------------------------------------------------


@_guard
def branch_lowering_view(inst: str, prog: P.IRProgram, name: str = "branch") -> dict | None:
    st.markdown("### 🔀 Branch Lowering View")
    branches = [n for n, i in enumerate(prog.unit.instructions) if i.kind == ir.CJUMP]
    if not branches:
        st.caption("This program has no conditional branch.")
        return None
    i = _pick(inst, f"{name}_cj", "Select a conditional branch", [f"{n}: {prog.unit.instructions[n].text()}" for n in branches])
    n = branches[i]
    cj = prog.unit.instructions[n]
    lab = prog.unit.label_positions()
    cfg = prog.cfg
    st.markdown("```\n        condition\n         /     \\\n   true /       \\ false\n       /         \\\n   then-path   else-path (or the end)\n       \\         /\n        \\       /\n        join (end label)\n```")
    st.markdown(f"**Condition** `{cj.a.name}` is defined by instruction {prog.unit.definitions().get(cj.a.name, '?')}: "
                f"`{prog.unit.instructions[prog.unit.definitions()[cj.a.name]].text() if cj.a.name in prog.unit.definitions() else '?'}`")
    rows = []
    for which, lb in (("TRUE", cj.b), ("FALSE", cj.c)):
        pos = lab.get(lb.name)
        rows.append({"When": which, "Target label": lb.name, "Label at instruction": "-" if pos is None else str(pos), "Block": "-" if pos is None or cfg is None else cfg.block_of[pos], "Status": "defined" if pos is not None else "UNRESOLVED"})
    _table(rows)
    executed = [s for s in (prog.execution.steps if prog.execution else ()) if s.pc == n]
    if executed:
        for s in executed:
            st.markdown(f"**When it ran** (step {s.index}): `{s.branch[0]}` was **{sem.value_text(s.branch[1])}** → took the **{'TRUE' if s.branch[1] else 'FALSE'}** path to `{s.branch[4]}` (next instruction {s.next_pc}).")
    else:
        st.caption("This branch was not executed in this run.")
    return {"branch": n, "executed": [s.index for s in executed], "selected": [s.branch[4] for s in executed if s.branch]}


# --- 8. Label & Jump Map ---------------------------------------------------------------------------------------------------------


def label_jump_map(inst: str, prog: P.IRProgram | ir.IRUnit, name: str = "labels") -> dict | None:
    st.markdown("### 🏁 Label & Jump Map")
    unit = prog.unit if isinstance(prog, P.IRProgram) else prog
    if unit is None:
        st.info("Not lowered.")
        return None
    rows = Q.label_rows(unit)
    if not rows:
        st.caption("There are no labels: control flows straight through.")
        return {"rows": []}
    _table(rows)
    bad = [r for r in rows if r["Status"] != "defined"]
    if bad:
        st.warning("Problems: " + "; ".join(f"{r['Label']}: {r['Status']}" for r in bad))
    return {"rows": rows}


# --- 9. Basic Block Builder ------------------------------------------------------------------------------------------------------


def basic_block_builder(inst: str, prog: P.IRProgram | ir.IRUnit, name: str = "blocks") -> dict | None:
    st.markdown("### 🧱 Basic Block Builder")
    unit = prog.unit if isinstance(prog, P.IRProgram) else prog
    if unit is None:
        st.info("Not lowered.")
        return None
    cfg = prog.cfg if isinstance(prog, P.IRProgram) else cfgm.build_cfg(unit)
    leaders = cfgm.find_leaders(unit)
    lines = []
    starts = {b.start: b for b in cfg.blocks}
    for n, i in enumerate(unit.instructions):
        if n in starts:
            b = starts[n]
            lines.append(f"── {b.id}  (leader: {', '.join(leaders.get(n, ())) or 'chosen'}) " + "─" * 10)
        lines.append(f"{n:>3}  {i.text()}" + ("    ◀ terminator" if i.kind in ir.TERMINATORS else ""))
    st.code(chr(10).join(lines) or "(no instructions)", language=None)
    if cfg.blocks:
        _table(Q.block_rows(cfg, unit))
    return {"leaders": sorted(leaders), "blocks": [(b.id, b.start, b.end) for b in cfg.blocks]}


# --- 10. CFG Explorer ------------------------------------------------------------------------------------------------------------


def cfg_explorer(inst: str, prog: P.IRProgram | ir.IRUnit, name: str = "cfg") -> dict | None:
    st.markdown("### 🗺️ CFG Explorer")
    unit = prog.unit if isinstance(prog, P.IRProgram) else prog
    if unit is None:
        st.info("Not lowered.")
        return None
    cfg = prog.cfg if isinstance(prog, P.IRProgram) else cfgm.build_cfg(unit)
    if not cfg.blocks:
        st.caption("An empty unit has no blocks.")
        return None
    st.markdown("Legend: **true / false** come from a conditional branch, **jump** from an unconditional jump, **fall** from running into the next block. Unreachable blocks are labelled UNREACHABLE (and drawn dashed).")
    i = _pick(inst, f"{name}_blk", "Select a block", [f"{b.id}  (instructions {b.start}–{b.end - 1})" for b in cfg.blocks])
    sel = cfg.blocks[i]
    st.markdown("**Overview**")
    _table(Q.block_rows(cfg, unit))
    st.markdown(f"**{sel.id}** - instructions:")
    st.code(chr(10).join(f"{k:>3}  {unit.instructions[k].text()}" for k in sel.indices), language=None)
    succ = [e.text() for e in cfg.successors(sel.id)]
    pred = [e.text() for e in cfg.predecessors(sel.id)]
    st.markdown("**Successors:** " + ("; ".join(succ) or "none (execution leaves the unit here)"))
    st.markdown("**Predecessors:** " + ("; ".join(pred) or "none (this is the entry, or nothing reaches it)"))
    st.markdown("**Reachability:** " + ("reachable from the entry" if sel.id in cfg.reachable else "UNREACHABLE - no path from the entry leads here"))
    try:
        st.graphviz_chart(Q.cfg_dot(cfg, unit, sel.id))
    except Exception:  # noqa: BLE001 - the tables above are the authoritative text form
        pass
    return {"block": sel.id, "successors": succ, "predecessors": pred, "reachable": sel.id in cfg.reachable}


# --- 11. IR Trace & Handoff Dossier ----------------------------------------------------------------------------------------------


@_guard
def trace_dossier(inst: str, prog: P.IRProgram, name: str = "trace") -> dict | None:
    st.markdown("### 📜 IR Trace & Handoff Dossier")
    ex = prog.execution
    if ex is None:
        st.info("Not executed.")
        return None
    n = len(ex.steps)
    st.caption(f"Execution status: **{ex.status}**" + (f" ({ex.fault}: {ex.message})" if ex.fault else "") + f" - {n} step(s) - bounded at {ex.max_steps}.")
    at = 0
    if n:
        at = st.slider("Step", 1, n, 1, key=ui.ns_key(inst, name, "step"))
        s = ex.steps[at - 1]
        prev = ex.steps[at - 2] if at > 1 else None
        st.markdown(f"**STEP {s.index}** · PC {s.pc} · block {s.block or '-'}")
        st.code(f"Instruction: {s.instr.text()}", language=None)
        before = dict(prev.temps) if prev else {}
        before_s = dict(prev.symbols) if prev else {}
        st.markdown("**Read:** " + (", ".join(f"{k} = {sem.value_text(v)}" for k, v in s.reads) or "nothing"))
        if s.wrote:
            old = {**before, **before_s}.get(s.wrote[0])
            st.markdown(f"**Wrote:** {s.wrote[0]}: {sem.value_text(old) if old is not None else '(unset)'} → {sem.value_text(s.wrote[1])}")
        if s.branch:
            st.markdown(f"**Branch:** `{s.branch[0]}` = {sem.value_text(s.branch[1])}; true → {s.branch[2]}, false → {s.branch[3]}; **selected {s.branch[4]}**")
        st.markdown(f"**Next PC:** {s.next_pc if s.next_pc is not None else '(execution stopped)'} · **Output so far:** {[sem.value_text(v) for v in ex.output[:s.output_len]]}")
        st.markdown("**Temporaries now:** " + (", ".join(f"{k}={sem.value_text(v)}" for k, v in s.temps) or "none") + " · **Symbols now:** " + (", ".join(f"{k}={sem.value_text(v)}" for k, v in s.symbols) or "none"))
    else:
        st.caption("Nothing executed.")
    st.markdown("**Source / IR comparison**")
    st.markdown("- " + (prog.reconciliation.statement() if prog.reconciliation else "not comparable"))
    st.markdown("**Verification ladder**")
    _table([{"Rung": name_, "Reached": "yes" if ok else "NO"} for name_, ok in prog.ladder])
    with st.expander("Full trace table"):
        _table(Q.trace_rows(ex))
    return {"step": at, "status": ex.status, "ladder": prog.climbed()}
