"""Arc 13's eleven signature visuals. EVERY value shown is read from the analysis engine's real results (an AnalysisResult, a worklist Session, a Judgement), the effect tables, the Arc 9 control-flow
graph or the programs themselves; nothing is typed in and nothing is recomputed separately. Each function RETURNS the facts it displayed, so tests can compare the picture with the model.

  1  program_fact_map          the real CFG as block and edge tables with IN / OUT facts and the current block marked
  2  defuse_ledger             every instruction with the definitions it creates and the uses it makes, and the variable's identity (shadowing)
  3  reaching_flow             facts carried along each real CFG edge, and a "why is / is not this fact here" explanation generated from the result
  4  gen_kill_lens            IN -> KILL -> GEN -> OUT (or OUT -> DEF -> USE -> IN) with the actual sets of one block
  5  live_value_radar          LIVE-IN / LIVE-OUT at every instruction and where each value becomes live or dead
  6  merge_junction_view       the incoming facts of a join, the merge operator, the merged fact
  7  direction_compass         FORWARD or BACKWARD, the traversal order and which way the information flows
  8  worklist_conveyor         the pending queue, the block just processed, what changed and why a block is (re-)enqueued
  9  fixed_point_timeline      every worklist step of a real run; choose a step to see the facts as they were then, the diff, and the fixed point
  10 analysis_bridge           analysis fact -> analysis conclusion -> compiler decision -> candidate transformation; justified only when the real analysis supports it
  11 review_dossier            CFG, definitions and uses, facts, iterations, fixed point, optimization implication, verification

Status words are always written out (CURRENT / STALE, CHANGED / UNCHANGED, PENDING / PROCESSED, SAFE / UNSAFE, CONVERGED ...), never colour alone. A fact set is always shown in a deterministic sorted
order for reading; the order is not part of any answer. Facts are shown only when the caller says they may be (`reveal`), so prediction stages never leak them.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc12_model as MD12
from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_decisions as D
from components.compiler_construction import cc_arc13_defuse as DU
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction import cc_arc13_ui as ui
from components.compiler_construction.cc_arc11_model import ExecutionProgram

SCOPE_NOTE = ("These are STATIC facts about the program's possible executions, computed from the control-flow graph - not the values of any one run. A conservative fact may say 'may' where a run says "
              "'does'. They are facts about program values (definitions and uses), not about runtime storage locations.")
HIDDEN = "(predict it first)"


def _table(rows: list[dict]) -> None:
    if rows:
        st.dataframe(rows, hide_index=True, width="stretch")


def fact_labels(program: ExecutionProgram, kind: str, vars_policy: str = MD.VARS_SYMBOLS) -> dict[str, str]:
    """fact id -> reader-facing label: a definition 'D3: x ← instruction 10 (B1)', a variable 'x (S_3)'."""
    du = DU.extract(program, vars_policy)
    return {d.did: du.def_label(d.did) for d in du.defs} if kind == MD.RD else {v.vid: v.label for v in du.vars}


def _show(facts, labels, reveal: bool = True) -> str:
    return ui.fmt(facts, labels) if reveal else HIDDEN


# --- 1. Program fact map ---------------------------------------------------------------------------------------------------------
def program_fact_map(inst: str, program: ExecutionProgram, result: MD.AnalysisResult | None = None, *, current: str | None = None, facts: dict | None = None, reveal: bool = True, name: str = "map",
                     kind: str | None = None, caption: str | None = None) -> dict:
    """The real control-flow graph: one row per basic block with its edges and the IN / OUT facts. `facts` overrides the result's facts (a worklist session shows the facts as the solver has them NOW)."""
    st.markdown("### 🗺️ Program fact map")
    g = DU.graph_of(program)
    kind = result.kind if result is not None else kind
    labels = fact_labels(program, kind, result.vars if result is not None else MD.VARS_SYMBOLS) if kind is not None else {}
    fx = facts if facts is not None else (result.facts() if result is not None else {})
    rows, out = [], []
    for b in g.blocks:
        fin, fout = fx.get((b, "IN")), fx.get((b, "OUT"))
        rows.append({"": "◀ CURRENT" if b == current else "", "Block": b, "Instructions": f"{g.span(b).start}-{g.span(b).stop - 1}", "Predecessors": ", ".join(g.pred(b)) or "-", "Successors": ", ".join(g.succ(b)) or "-",
                     "Reachable": "yes" if b in g.reachable else "NO (statically unreachable)", "IN": _show(fin, labels, reveal) if fin is not None else "-", "OUT": _show(fout, labels, reveal) if fout is not None else "-"})
        out.append((b, b in g.reachable, tuple(sorted(fin)) if fin is not None and reveal else None, tuple(sorted(fout)) if fout is not None and reveal else None))
    _table(rows)
    st.caption("Edges: " + "; ".join(f"{b} → {s}" for b in g.blocks for s in g.succ(b)) + ("" if any(g.succ(b) for b in g.blocks) else "(none)"))
    if caption is not None:
        st.caption(caption)
    elif result is not None:
        st.caption(f"{MD.KIND_NAMES[kind]} · {result.direction.lower()} · {result.status}" + (" · unreachable: " + ", ".join(result.unreachable) if result.unreachable else ""))
    return {"blocks": out, "current": current, "edges": [(b, s) for b in g.blocks for s in g.succ(b)], "kind": kind, "fp": g.fp}


# --- 2. Definitions & uses ledger ------------------------------------------------------------------------------------------------
def defuse_ledger(inst: str, program: ExecutionProgram, *, vars_policy: str = MD.VARS_SYMBOLS, reveal_defs: bool = True, reveal_uses: bool = True, name: str = "ledger") -> dict:
    st.markdown("### 📒 Definitions & uses ledger")
    du = DU.extract(program, vars_policy)
    g = DU.graph_of(program)
    rows = []
    for i, ins in enumerate(program.instructions):
        d = du.def_at(i)
        uses = [u for u in du.uses if u.instr == i]
        rows.append({"#": i, "Block": g.block_of(i), "Instruction": ins.text(), "Defines": ((f"{d.did}: {du.label(d.var)}") if reveal_defs else HIDDEN) if d is not None else ("-" if reveal_defs else HIDDEN),
                     "Uses": (", ".join(f"{u.uid}: {du.label(u.var)}" for u in uses) or "-") if reveal_uses else HIDDEN})
    _table(rows)
    dup = {}
    for v in du.vars:
        dup.setdefault(v.name, []).append(v.vid)
    shadow = {n: ids for n, ids in dup.items() if len(ids) > 1 and not n.startswith(("S_", "t"))}
    if shadow:
        st.caption("Identity matters: " + "; ".join(f"the name `{n}` is {len(ids)} different variables ({', '.join(ids)})" for n, ids in shadow.items()) + ". A variable is identified by its id, never by its spelling.")
    st.caption(f"{len(du.defs)} definition(s) · {len(du.uses)} use(s) · {len(du.vars)} tracked variable(s)")
    return {"defs": [(d.did, d.var, d.instr, d.block) for d in du.defs] if reveal_defs else None, "uses": [(u.uid, u.var, u.instr, u.block) for u in du.uses] if reveal_uses else None,
            "vars": [(v.vid, v.name) for v in du.vars], "shadowed": {n: list(ids) for n, ids in shadow.items()}}


# --- 3. Reaching definitions flow ------------------------------------------------------------------------------------------------
def reaching_flow(inst: str, program: ExecutionProgram, result: MD.AnalysisResult, *, name: str = "flow", explain: bool = True, key_extra: str = "") -> dict:
    """Facts along every real edge, plus an inspectable 'why' for any fact at any block boundary."""
    st.markdown("### 🌊 Facts along the edges" if result.kind == MD.RD else "### 🌊 Needs flowing backward along the edges")
    g = DU.graph_of(program)
    labels = fact_labels(program, result.kind, result.vars)
    fwd = result.direction == MD.FORWARD
    rows = []
    edges = []
    for b in g.blocks:
        for s in g.succ(b):
            carried = result.OUT(b) if fwd else result.IN(s)
            src, dst = (b, s) if fwd else (s, b)
            rows.append({"Edge": f"{b} → {s}", "Carried" + (" (OUT of " + b + ")" if fwd else " (IN of " + s + ")"): ui.fmt(carried, labels), "Arrives in": f"IN[{s}]" if fwd else f"OUT[{b}]"})
            edges.append((b, s, tuple(sorted(carried))))
    _table(rows or [{"Edge": "(no edges: a single block)"}])
    info: dict = {"edges": edges, "direction": result.direction}
    if not explain:
        return info
    facts = {(b, side): f for b in g.blocks for side, f in (("IN", result.IN(b)), ("OUT", result.OUT(b)))}
    locs = [f"{b} {side}" for b in g.blocks for side in ("IN", "OUT")]
    c1, c2 = st.columns(2)
    with c1:
        loc = st.selectbox("Choose a block boundary", locs, index=None, key=ui.ns_key(inst, name, "loc" + key_extra), placeholder="Choose a block and IN or OUT...")
    with c2:
        fact = st.selectbox("Choose a fact", sorted(labels, key=ui._natural), index=None, format_func=lambda x: labels[x], key=ui.ns_key(inst, name, "fact" + key_extra), placeholder="Choose a fact...")
    if loc is not None and fact is not None:
        b, side = loc.split(" ")
        ex = A.explain(program, result, b, side, fact) if fact in facts[(b, side)] else A.why_not(program, result, b, side, fact)
        st.markdown("**" + ("Why is it here?" if ex.present else "Why is it NOT here?") + "**")
        st.code(chr(10).join(ex.lines), language=None)
        info.update(selected=(b, side, fact), present=ex.present, chain=[w for w, _ in ex.chain], introduced_at=ex.introduced_at)
    return info


# --- 4. GEN / KILL lens ----------------------------------------------------------------------------------------------------------
def gen_kill_lens(inst: str, program: ExecutionProgram, result: MD.AnalysisResult, block: str, *, reveal_out: bool = True, reveal_sets: bool = True, name: str = "lens") -> dict:
    """One block's transfer, with the actual sets. Reaching definitions: IN ↓ KILL ↓ GEN ↓ OUT. Liveness: OUT ↓ DEF ↓ USE ↓ IN."""
    st.markdown("### 🔬 GEN / KILL lens" if result.kind == MD.RD else "### 🔬 USE / DEF lens")
    fx = A.effects_of(program, result.vars)
    labels = fact_labels(program, result.kind, result.vars)
    if result.kind == MD.RD:
        a, b_, c_, d_ = result.IN(block), fx.KILL(block), fx.GEN(block), result.OUT(block)
        rows = [("IN[%s]" % block, "what reaches the start of the block", a, True), ("KILL[%s]" % block, "other definitions of the variables the block defines", b_, reveal_sets),
                ("GEN[%s]" % block, "the last definition of each variable the block defines", c_, reveal_sets), ("OUT[%s]" % block, "GEN ∪ (IN − KILL)", d_, reveal_out)]
        eq = MD.EQUATION[MD.RD][0]
    else:
        a, b_, c_, d_ = result.OUT(block), fx.DEF(block), fx.USE(block), result.IN(block)
        rows = [("OUT[%s]" % block, "what is needed after the block", a, True), ("DEF[%s]" % block, "variables the block defines", b_, reveal_sets),
                ("USE[%s]" % block, "variables the block reads before defining them", c_, reveal_sets), ("IN[%s]" % block, "USE ∪ (OUT − DEF)", d_, reveal_out)]
        eq = MD.EQUATION[MD.LV][0]
    _table([{"Set": n, "Meaning": m, "Members": _show(f, labels, rv)} for n, m, f, rv in rows])
    st.caption(f"Equation: {eq}")
    return {"block": block, "kind": result.kind, "sets": {n.split("[")[0]: sorted(f) for n, _, f, rv in rows if rv}}


# --- 5. Live value radar ---------------------------------------------------------------------------------------------------------
def live_value_radar(inst: str, program: ExecutionProgram, lv: MD.AnalysisResult, *, reveal: bool = True, name: str = "radar") -> dict:
    st.markdown("### 📡 Live value radar")
    g = DU.graph_of(program)
    labels = fact_labels(program, MD.LV, lv.vars)
    rows, facts = [], []
    for i, ins in enumerate(program.instructions):
        before, after = lv.before[i], lv.after[i]
        born, dead = sorted(before - after, key=ui._natural), sorted(after - before, key=ui._natural)
        rows.append({"#": i, "Block": g.block_of(i), "Instruction": ins.text(), "LIVE-IN (before)": _show(before, labels, reveal), "LIVE-OUT (after)": _show(after, labels, reveal),
                     "Becomes live here": (", ".join(labels[x] for x in born) or "-") if reveal else HIDDEN, "Dies here": (", ".join(labels[x] for x in dead) or "-") if reveal else HIDDEN})
        facts.append((i, tuple(sorted(before)), tuple(sorted(after))) if reveal else (i, None, None))
    _table(rows)
    st.caption(f"Boundary: {lv.boundary.lower()} · {lv.status}. 'Live' means MAY still be needed later; a value that was already used is not live because of that use.")
    return {"rows": facts, "boundary": lv.boundary}


# --- 6. Merge junction view ------------------------------------------------------------------------------------------------------
def merge_junction_view(inst: str, program: ExecutionProgram, result: MD.AnalysisResult, block: str, *, reveal: bool = True, name: str = "merge") -> dict:
    """The incoming facts of one block's join (the predecessors' OUT facts for a forward analysis, the successors' IN facts for a backward one), the merge operator and the merged fact."""
    st.markdown("### 🔀 Merge junction")
    g = DU.graph_of(program)
    labels = fact_labels(program, result.kind, result.vars)
    fwd = result.direction == MD.FORWARD
    ns = g.pred(block) if fwd else g.succ(block)
    rows = [{"Incoming from": f"{n} ({'OUT' if fwd else 'IN'} of {n})", "Fact": ui.fmt(result.OUT(n) if fwd else result.IN(n), labels)} for n in ns]
    boundary = block in (g.blocks[:1] if fwd else g.exits)
    if boundary:
        rows.append({"Incoming from": f"the BOUNDARY ({result.boundary.lower()})", "Fact": ui.fmt(A.boundary_fact(program, result.kind, result.boundary, result.vars), labels)})
    _table(rows or [{"Incoming from": "(no incoming edge)", "Fact": "{ }"}])
    merged = result.IN(block) if fwd else result.OUT(block)
    st.markdown(f"**Merge operator: {result.merge}** ({'a fact holds if it holds on AT LEAST ONE incoming path' if result.merge == MD.UNION else 'a fact holds only if it holds on EVERY incoming path'})")
    st.markdown(f"**Merged fact at {'IN' if fwd else 'OUT'}[{block}]:** {_show(merged, labels, reveal)}")
    return {"block": block, "incoming": [(n, tuple(sorted(result.OUT(n) if fwd else result.IN(n)))) for n in ns], "merge": result.merge, "boundary": boundary, "merged": tuple(sorted(merged)) if reveal else None}


# --- 7. Direction compass --------------------------------------------------------------------------------------------------------
def direction_compass(inst: str, program: ExecutionProgram, kind: str, *, policy: MD.AnalysisPolicy = A.FAITHFUL, name: str = "compass") -> dict:
    st.markdown("### 🧭 Direction compass")
    ctx = A.make_ctx(program, kind, policy=policy)
    fwd = ctx.direction == MD.FORWARD
    st.markdown(f"**{ctx.direction}** analysis - information flows {'from each block toward its SUCCESSORS (→)' if fwd else 'from each block toward its PREDECESSORS (←)'}")
    st.code(("  ".join(ctx.order) if fwd else "  ".join(ctx.order)) + chr(10) + ("──▶  ──▶  ──▶" if fwd else "◀──  ◀──  ◀──"), language=None)
    st.caption(f"Blocks are visited in the order shown. A block's {'IN' if fwd else 'OUT'} fact is the {ctx.merge.lower()} of its {'predecessors' if fwd else 'successors'}' {'OUT' if fwd else 'IN'} facts.")
    return {"kind": kind, "direction": ctx.direction, "order": ctx.order, "flows_toward": "successors" if fwd else "predecessors", "merge": ctx.merge}


# --- 8. Worklist conveyor --------------------------------------------------------------------------------------------------------
def worklist_conveyor(inst: str, sess: ui.Session, *, name: str = "conveyor", history: int = 6) -> dict:
    st.markdown("### 🏭 Worklist conveyor")
    reasons = dict(sess.state.reasons)
    st.markdown(f"**Pending queue (first = next):** {' → '.join(sess.pending) if sess.pending else '(empty)'}")
    _table([{"Position": k + 1, "Block": b, "Status": "PENDING", "Why it is on the worklist": reasons.get(b, "")} for k, b in enumerate(sess.pending)])
    done_blocks = []
    for r in sess.steps:
        if r.block not in done_blocks:
            done_blocks.append(r.block)
    st.markdown(f"**Processed at least once:** {', '.join(done_blocks) if done_blocks else '(none yet)'}")
    last = sess.last
    if last is not None:
        labels = fact_labels(sess.program, sess.kind, sess.ctx.vars)
        st.markdown(f"**Last block processed: {last.block}** (step {last.n}) - {'CHANGED' if last.changed else 'UNCHANGED'}")
        _table([{"Incoming fact": ui.fmt(last.incoming, labels), "Outgoing fact": ui.fmt(last.outgoing, labels), "Previous outgoing fact": ui.fmt(last.prev_outgoing, labels),
                 "Enqueued": ", ".join(last.enqueued) or "(nothing)", "Was on the worklist because": last.reason}])
    recent = sess.steps[-history:]
    if recent:
        _table([{"Step": r.n, "Block": r.block, "Result": "CHANGED" if r.changed else "UNCHANGED", "Enqueued": ", ".join(r.enqueued) or "-", "Pending after": ", ".join(r.pending_after) or "(empty)"} for r in recent])
    st.caption(f"{sess.state.count} processing step(s) · status {sess.status}" + (" · the worklist is empty, so the analysis has CONVERGED" if sess.status == MD.CONVERGED else ""))
    return {"pending": list(sess.pending), "processed": done_blocks, "last": (last.block, last.changed, last.enqueued) if last else None, "steps": sess.state.count, "status": sess.status}


# --- 9. Fixed-point timeline -----------------------------------------------------------------------------------------------------
def fixed_point_timeline(inst: str, program: ExecutionProgram, result: MD.AnalysisResult, *, name: str = "timeline", selectable: bool = True, upto: int | None = None) -> dict:
    """Every recorded worklist step of the run. Choose a step to see the facts as they were then and what that step changed. `upto` limits the steps shown (a learner has not 'reached' later steps)."""
    st.markdown("### ⏱️ Fixed-point timeline")
    steps = result.steps if upto is None else result.steps[:upto]
    labels = fact_labels(program, result.kind, result.vars)
    _table([{"Step": r.n, "Wave": r.wave, "Block": r.block, "Result": "CHANGED" if r.changed else "UNCHANGED", "Enqueued": ", ".join(r.enqueued) or "-", "Pending after": ", ".join(r.pending_after) or "(empty)"} for r in steps]
           or [{"Step": 0, "Block": "(no step yet)"}])
    last_changed = max((r.n for r in steps if r.changed), default=0)
    reached = upto is None and result.converged
    info: dict = {"steps": [(r.n, r.block, r.changed) for r in steps], "last_change": last_changed, "converged": reached}
    if reached:
        st.markdown(f"**FIXED POINT** - the last change was at step {last_changed}; the worklist emptied after step {result.step_count}. Another full pass would change nothing.")
    if result.history_truncated:
        st.caption(f"Only the first {MD.MAX_HISTORY} steps are kept in full; this run had {result.step_count}.")
    if selectable and steps:
        k = st.select_slider("Show the facts after step", options=list(range(0, len(steps) + 1)), value=len(steps), key=ui.ns_key(inst, name, "k"))
        now, prev = A.facts_after(result, k), A.facts_after(result, max(0, k - 1))
        rows = []
        for b in DU.graph_of(program).blocks:
            for side in ("IN", "OUT"):
                a, c = now[(b, side)], prev[(b, side)]
                rows.append({"Block": b, "Side": side, "Facts": ui.fmt(a, labels), "Change at this step": ("ADDED " + ", ".join(sorted(a - c, key=ui._natural)) if a - c else "") + (" REMOVED " + ", ".join(sorted(c - a, key=ui._natural)) if c - a else "") or "-"})
        _table(rows)
        info.update(selected=k, facts={key: tuple(sorted(v)) for key, v in now.items()})
    return info


# --- 10. Analysis-to-optimization bridge -----------------------------------------------------------------------------------------
def analysis_bridge(inst: str, program: ExecutionProgram, result: MD.AnalysisResult, jd: D.Judgement, *, reveal: bool = True, name: str = "bridge") -> dict:
    """analysis fact -> analysis conclusion -> compiler decision -> candidate transformation. The decision is shown as justified only when the real analysis supports it (a CURRENT, validated result AND
    every precondition holding); the candidate is then judged by Arc 12's evaluation against the unchanged baseline."""
    st.markdown("### 🌉 Analysis → optimization bridge")
    ch = jd.check
    ok, fresh, codes = D.authorize(program, result)
    rows = [{"Stage": "ANALYSIS RESULT", "What": f"{MD.KIND_NAMES[result.kind]} · {result.status} · {fresh}" + ("" if ok else f" (not accepted: {', '.join(codes) or 'not current'})")}]
    pre = [{"Precondition": p.text, "Result": ("HOLDS" if p.holds else "FAILS") if reveal and p.holds is not None else HIDDEN, "Evidence": p.evidence if reveal else ""} for p in ch.preconditions]
    rows.append({"Stage": "ANALYSIS CONCLUSION", "What": next((p.evidence for p in ch.preconditions if p.pid in ("NOT_LIVE_AFTER", "ALL_STORE_CONSTANTS", "HAS_REACHING_DEFINITION") and p.evidence), "-") if reveal else HIDDEN})
    rows.append({"Stage": "COMPILER DECISION", "What": f"{ch.match.rule_id} at instruction {ch.match.index}: " + (ch.classification if reveal else HIDDEN)})
    rows.append({"Stage": "CANDIDATE TRANSFORMATION", "What": ("; ".join(d for d in jd.candidate.texts() if d not in program.texts())[:160] or "(a removal)") if jd.candidate is not None and reveal else ("(no candidate)" if reveal else HIDDEN)})
    _table(rows)
    _table(pre)
    verdict = jd.verdict if reveal else HIDDEN
    st.markdown(f"**Justified by the analysis: {('YES' if jd.sound else 'NO') if reveal else HIDDEN}** · Arc 12's verdict on the candidate: **{verdict}**")
    return {"analysis_accepted": ok, "freshness": fresh, "classification": ch.classification if reveal else None, "preconditions": [(p.pid, p.holds) for p in ch.preconditions] if reveal else None,
            "sound": jd.sound if reveal else None, "verdict": jd.verdict if reveal else None, "candidate": jd.candidate is not None}


# --- 11. Program analysis review dossier -----------------------------------------------------------------------------------------
def review_dossier(inst: str, *, program: ExecutionProgram, submitted: MD.AnalysisResult, truth: MD.AnalysisResult, validation: MD.Validation, decision: str, optimization: str, repair: str | None,
                   freshness: str, execution: str, name: str = "dossier") -> dict:
    st.markdown("### 📁 Program analysis review dossier")
    g = DU.graph_of(program)
    du = DU.extract(program, submitted.vars)
    div = A.first_divergence(truth, submitted)
    rows = [("Analysis", f"{MD.KIND_NAMES[submitted.kind]} ({submitted.direction.lower()}, {submitted.merge.lower()}, boundary {submitted.boundary.lower()})"), ("Program fingerprint", submitted.program_fp),
            ("CFG fingerprint", submitted.cfg_fp), ("Analysis fingerprint", submitted.analysis_fp), ("Blocks · definitions · uses", f"{len(g.blocks)} · {len(du.defs)} · {len(du.uses)}"),
            ("Submitted facts", f"digest {submitted.digest()}"), ("First divergent location", f"{div.block} {div.side}" if div else "none: the submitted facts match the equations"),
            ("Validation", "valid" if validation.valid else "rejected: " + ", ".join(validation.codes())), ("Iterations", f"{submitted.step_count} block processing(s) · {submitted.status}"),
            ("Optimization implication", optimization), ("Execution / equivalence evidence", execution), ("Repair", repair or "none"), ("Decision", decision), ("Verification freshness", freshness)]
    _table([{"Field": a, "Value": b} for a, b in rows])
    st.caption(SCOPE_NOTE)
    return {"fields": dict(rows), "decision": decision, "freshness": freshness, "divergence": (div.block, div.side) if div else None}


# --- extra: structured analysis diff (specification: "before / after / ADDED D3") --------------------------------------------------
def analysis_diff_view(inst: str, program: ExecutionProgram, before: MD.AnalysisResult, after: MD.AnalysisResult, *, title: str = "Analysis diff", name: str = "diff") -> dict:
    st.markdown(f"### 🔍 {title}")
    labels = fact_labels(program, after.kind, after.vars)
    divs = A.diff_results(before, after)
    rows = [{"Location": f"{d.side}[{d.block}]", "Before": ui.fmt(dict(before.block_in if d.side == "IN" else before.block_out)[d.block], labels),
             "After": ui.fmt(dict(after.block_in if d.side == "IN" else after.block_out)[d.block], labels),
             "Difference": ("ADDED " + ", ".join(sorted(d.extra, key=ui._natural)) + " " if d.extra else "") + ("REMOVED " + ", ".join(sorted(d.missing, key=ui._natural)) if d.missing else "")} for d in divs]
    _table(rows or [{"Location": "(none)", "Difference": "the two analyses are identical"}])
    return {"differences": [(d.block, d.side, tuple(sorted(d.missing)), tuple(sorted(d.extra))) for d in divs]}
