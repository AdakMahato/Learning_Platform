"""Arc 12's eleven signature visuals. EVERY value shown is read from the optimizer's real results (a Check, a Transform, an OptimizationResult, a PipelineResult), the Arc 11 machine's
runs, the Arc 9 control-flow graph or the programs themselves; nothing is typed in and nothing is recomputed separately. Each function RETURNS the facts it displayed, so tests can
compare the picture with the model.

  1  ir_diff_view               structural before / after instruction diff (unchanged / removed / added / changed)
  2  opportunity_lens           the optimizer's real matches: location, rule, pattern, (classification), precondition count
  3  transformation_animator    IR BEFORE -> RULE -> IR AFTER for one real transform; the matched region is marked
  4  cost_panel                 static, dynamic and temporaries: before, after, delta, a status word and the abstract-model scope
  5  behavior_lens              baseline versus candidate: status, output, final state, fault - and the three levels of equality
  6  trace_delta_view           the two executions aligned: shared steps, steps only the baseline does, steps only the candidate does
  7  cfg_diff_view              baseline CFG versus candidate CFG: removed / added blocks and edges, changed transfers
  8  preconditions_inspector    every precondition of a rule at a location: HOLDS / FAILS / NOT CHECKED, then the classification
  9  counterexample_explorer    vary a literal of the baseline; both versions run; where does the rewrite change the behavior?
  10 pipeline_view              MATCH -> CHECK -> TRANSFORM -> VALIDATE -> EXECUTE -> COMPARE -> MEASURE -> ACCEPT / REJECT from a real evaluation (or a pipeline's provenance)
  11 review_dossier             baseline, candidate, rule, preconditions, transformation, behavior, cost, decision, evidence and freshness

Status words are always written out (SAFE / UNSAFE / NOT APPLICABLE, EQUIVALENT / DIFFERENT, CURRENT / STALE ...), never colour alone. A SAFE / UNSAFE verdict is shown only when the
caller says it may be (`reveal`), so prediction stages never leak it.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc11_model as MD11
from components.compiler_construction import cc_arc12_cost as K
from components.compiler_construction import cc_arc12_equivalence as EQ
from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_ui as ui
from components.compiler_construction.cc_arc11_model import ExecutionProgram

SCOPE_NOTE = "These numbers are the course's ABSTRACT cost model: ForgeIR instructions and ForgeMachine steps. They say nothing about the speed of a real processor."


def _table(rows: list[dict]) -> None:
    if rows:
        st.dataframe(rows, hide_index=True, width="stretch")


# --- 1. Before / After IR diff ---------------------------------------------------------------------------------------------------
def ir_diff_view(inst: str, before: ExecutionProgram, after: ExecutionProgram, *, title: str = "Before / after IR", name: str = "diff") -> dict:
    st.markdown(f"### 🔍 {title}")
    rows = EQ.ir_diff(before.instructions, after.instructions)
    counts = EQ.diff_counts(rows)
    word = {"unchanged": "UNCHANGED", "removed": "REMOVED", "added": "ADDED", "changed": "CHANGED"}
    _table([{"Before #": "-" if r.old_index is None else str(r.old_index), "Before": r.old_text or "", "After #": "-" if r.new_index is None else str(r.new_index), "After": r.new_text or "", "Change": word[r.kind]} for r in rows])
    st.caption(f"{counts['unchanged']} unchanged · {counts['removed']} removed · {counts['added']} added · {counts['changed']} changed · {len(before)} → {len(after)} instructions")
    return {"counts": counts, "rows": [(r.kind, r.old_text, r.new_text) for r in rows], "before_fp": O.ir_fp(before), "after_fp": O.ir_fp(after), "before_len": len(before), "after_len": len(after)}


# --- 2. Optimization opportunity lens --------------------------------------------------------------------------------------------
def opportunity_lens(inst: str, program: ExecutionProgram, checks, *, reveal: bool = True, name: str = "opp") -> dict:
    st.markdown("### 🔎 Optimization opportunity lens")
    checks = tuple(checks)
    if not checks:
        st.caption("The optimizer finds no candidate in this program.")
        return {"matches": [], "count": 0, "revealed": reveal}
    rows = []
    for c in checks:
        m = c.match
        rows.append({"Instruction": m.index, "Text": program.instructions[m.index].text(), "Rule": MD.RULE_NAMES[m.rule_id], "Pattern": MD.RULE_PATTERN[m.rule_id],
                     "Classification": c.classification if reveal else "(predict it first)", "Preconditions": len(c.preconditions)})
    _table(rows)
    st.caption(f"{len(checks)} candidate(s). A candidate is a place where a rule's pattern matches; whether it is SAFE is a separate question.")
    return {"matches": [(c.match.rule_id, c.match.index, c.match.aux, c.classification if reveal else None) for c in checks], "count": len(checks), "revealed": reveal}


# --- 3. Transformation animator --------------------------------------------------------------------------------------------------
def transformation_animator(inst: str, cand: O.Candidate, *, name: str = "anim") -> dict | None:
    st.markdown("### 🎞️ Transformation animator")
    if cand is None or cand.transform is None:
        st.caption("There is no transformation to show here: the rule's pattern is absent.")
        return None
    t = cand.transform
    stage = st.select_slider("Stage", ["IR BEFORE", "THE RULE", "IR AFTER"], value="IR BEFORE", key=ui.ns_key(inst, name, "stage"))
    marks_before = {i: "matched" for i in sorted(set(t.replaced) | set(t.removed))}
    if stage == "IR BEFORE":
        ui.show_program(cand.baseline, "IR before", marks_before)
    elif stage == "THE RULE":
        st.markdown(f"**{MD.RULE_NAMES[t.match.rule_id]}** at instruction {t.match.index}")
        st.markdown(f"Pattern: {MD.RULE_PATTERN[t.match.rule_id]}  \nEffect: {MD.RULE_EFFECT[t.match.rule_id]}  \nRewrite: {t.summary}")
        ui.show_program(cand.baseline, "IR before (matched instructions marked)", marks_before)
    else:
        after_marks = {n: "new" for n, i in enumerate(cand.program.instructions) if i.text() in t.after}
        ui.show_program(cand.program, "IR after (produced by the production transformer)", after_marks)
    st.caption(f"{len(cand.baseline)} → {len(cand.program)} instructions" + ("  (forced: the rule's preconditions do not all hold)" if cand.forced else ""))
    return {"stage": stage, "rule": t.match.rule_id, "index": t.match.index, "replaced": list(t.replaced), "removed": list(t.removed), "before": list(t.before), "after": list(t.after),
            "after_len": len(cand.program), "forced": cand.forced}


# --- 4. Cost panel ---------------------------------------------------------------------------------------------------------------
def cost_panel(inst: str, before: MD.Cost, after: MD.Cost, *, objective: str = "static", name: str = "cost") -> dict:
    st.markdown("### 📏 Cost comparison")
    rows, facts = [], {}
    for metric in ("static", "dynamic", "temps"):
        d = K.delta(before, after, metric)
        rows.append({"Metric": d.metric, "Before": d.before, "After": d.after, "Change": f"{d.delta:+d} {d.unit}", "Status": d.status})
        facts[metric] = (d.before, d.after, d.delta, d.status)
    _table(rows)
    st.markdown(f"**Declared objective:** {K._UNITS[objective][0]}")
    st.caption(SCOPE_NOTE)
    st.caption("Executed instruction kinds - before: " + (", ".join(f"{k} {n}" for k, n in before.kinds) or "-") + " · after: " + (", ".join(f"{k} {n}" for k, n in after.kinds) or "-"))
    facts["objective"] = objective
    facts["kinds"] = (before.kinds, after.kinds)
    return facts


# --- 5. Behavior equivalence lens ------------------------------------------------------------------------------------------------
def behavior_lens(inst: str, eq: MD.Equivalence, *, name: str = "beh") -> dict:
    st.markdown("### ⚖️ Behavior equivalence lens")
    c1, c2 = st.columns(2)
    for col, label, ob in ((c1, "BASELINE", eq.baseline), (c2, "CANDIDATE", eq.candidate)):
        with col:
            st.markdown(f"**{label}**")
            st.code(f"status {MD11.STATUS_TEXT[ob.status]}\noutput {list(ob.output)}\nfinal symbols {list(ob.symbols)}\nfault {ob.fault or 'none'}", language=None)
    _table([{"Level of equality": "REPRESENTATION (same instructions)", "Result": "EQUAL" if eq.representation_equal else "DIFFERENT"},
            {"Level of equality": "TRACE (same executed events)", "Result": "EQUAL" if eq.trace_equal else "DIFFERENT"},
            {"Level of equality": "OBSERVABLE BEHAVIOR (status, output, final state, fault)", "Result": "EQUAL" if eq.behavior_equal else "DIFFERENT"}])
    st.markdown(f"**Verdict: {eq.status}**" + (f" - {eq.difference}" if eq.difference else ""))
    if eq.behavior_equal and not eq.trace_equal:
        st.caption("Different internal execution is allowed when the observable behavior is preserved.")
    return {"status": eq.status, "representation_equal": eq.representation_equal, "trace_equal": eq.trace_equal, "behavior_equal": eq.behavior_equal, "baseline": (eq.baseline.status, list(eq.baseline.output)),
            "candidate": (eq.candidate.status, list(eq.candidate.output)), "field": eq.first_difference_field}


# --- 6. Trace delta view ---------------------------------------------------------------------------------------------------------
def trace_delta_view(inst: str, base_run, cand_run, *, name: str = "delta", limit: int = 60) -> dict:
    st.markdown("### 🧵 Trace delta")
    rows = EQ.trace_delta(base_run, cand_run)
    shown = rows[:limit]
    _table([{"Baseline executes": r.baseline, "Candidate executes": r.candidate, "Step is": r.kind.upper()} for r in shown])
    counts = {k: sum(1 for r in rows if r.kind == k) for k in ("shared", "baseline only", "candidate only")}
    st.caption(f"{len(base_run.events)} baseline steps · {len(cand_run.events)} candidate steps · {counts['shared']} shared · {counts['baseline only']} only the baseline · {counts['candidate only']} only the candidate"
               + (f" (first {limit} rows shown)" if len(rows) > limit else ""))
    st.caption("Different internal execution is allowed when the observable behavior is preserved.")
    return {"baseline_steps": len(base_run.events), "candidate_steps": len(cand_run.events), "counts": counts}


# --- 7. Optimization CFG diff ----------------------------------------------------------------------------------------------------
def cfg_diff_view(inst: str, before: ExecutionProgram, after: ExecutionProgram, *, name: str = "cfgdiff") -> dict:
    st.markdown("### 🗺️ Control-flow diff")
    d = EQ.cfg_diff(before, after)
    st.markdown(f"**Blocks:** {d.before_blocks} → {d.after_blocks} · **Edges:** {d.before_edges} → {d.after_edges}")
    rows = ([{"Change": "REMOVED BLOCK", "What": b} for b in d.removed_blocks] + [{"Change": "ADDED BLOCK", "What": b} for b in d.added_blocks]
            + [{"Change": "REMOVED EDGE", "What": f"{s} → {t} [{k}]"} for s, t, k in d.removed_edges] + [{"Change": "ADDED EDGE", "What": f"{s} → {t} [{k}]"} for s, t, k in d.added_edges]
            + [{"Change": "CHANGED TRANSFER", "What": f"{b}: {o} → {n}"} for b, o, n in d.changed_transfers])
    _table(rows or [{"Change": "NONE", "What": "the control-flow graph is unchanged"}])
    return {"removed_blocks": list(d.removed_blocks), "added_blocks": list(d.added_blocks), "removed_edges": [list(e) for e in d.removed_edges], "added_edges": [list(e) for e in d.added_edges],
            "changed_transfers": [list(t) for t in d.changed_transfers], "blocks": (d.before_blocks, d.after_blocks), "edges": (d.before_edges, d.after_edges)}


# --- 8. Rule preconditions inspector ---------------------------------------------------------------------------------------------
def preconditions_inspector(inst: str, check: MD.Check, *, reveal: bool = True, name: str = "pre") -> dict:
    st.markdown("### 🧾 Rule preconditions")
    m = check.match
    st.markdown(f"**{MD.RULE_NAMES[m.rule_id]}** at instruction {m.index}" + (f" (supporting write at {m.aux})" if m.aux >= 0 else ""))
    word = {True: "HOLDS", False: "FAILS", None: "NOT CHECKED"}
    _table([{"Precondition": p.text, "Kind": "pattern" if p.is_pattern else "safety", "Result": word[p.holds] if reveal else "(decide first)", "Evidence": p.evidence if reveal else ""} for p in check.preconditions])
    if reveal:
        st.markdown(f"**{check.classification}** - {check.reason}")
    return {"rule": m.rule_id, "index": m.index, "aux": m.aux, "preconditions": [(p.pid, p.holds) for p in check.preconditions], "classification": check.classification if reveal else None, "revealed": reveal}


# --- 9. Counterexample explorer --------------------------------------------------------------------------------------------------
def counterexample_explorer(inst: str, inj: FL.Injection, *, name: str = "cex", values=ui.DOMAIN) -> dict:
    st.markdown("### 🧪 Counterexample explorer")
    lits = FL.varying_literals(inj.baseline)
    if not lits:
        st.caption("This baseline has no integer literal to vary.")
        return {"rows": [], "differing": []}
    labels = {f"instruction {i}: {inj.baseline.instructions[i].text()}": i for i, _ in lits}
    pick = st.selectbox("Literal to vary", list(labels), index=0, key=ui.ns_key(inst, name, "lit"))
    rows = FL.counterexamples(inj, labels[pick], values)
    _table([{"Value": r.value, "Baseline": f"{r.baseline.status} {list(r.baseline.output)}" + (f" {r.baseline.fault}" if r.baseline.fault else ""),
             "Candidate": f"{r.candidate.status} {list(r.candidate.output)}" + (f" {r.candidate.fault}" if r.candidate.fault else ""), "Behavior": "SAME" if r.equivalent else "DIFFERENT"} for r in rows])
    diff = [r.value for r in rows if not r.equivalent]
    st.caption(f"The rewrite changes the observable behavior for {len(diff)} of {len(rows)} values: {diff}" if rows else "No value could be tried.")
    return {"literal": labels[pick], "rows": [(r.value, r.equivalent) for r in rows], "differing": diff}


# --- 10. Optimization pipeline view ----------------------------------------------------------------------------------------------
def pipeline_view(inst: str, *, check: MD.Check | None = None, result: O.OptimizationResult | None = None, pipeline: O.PipelineResult | None = None, name: str = "pipe") -> dict:
    st.markdown("### 🔧 Optimization pipeline")
    facts: dict = {}
    if pipeline is not None:
        _table([{"Step": str(s.n), "Rule": s.rule_id, "Instruction": str(s.index), "Instructions": f"{s.static_before} → {s.static_after}", "Exposed by step": str(s.exposed_by) if s.exposed_by else "-",
                 "Equivalent": "YES" if s.equivalent else "NO"} for s in pipeline.steps] or [{"Step": "-", "Rule": "(no rewrite was applicable)"}])
        st.caption(f"{len(pipeline.steps)} rewrite(s) · {pipeline.rounds} round(s) · {'stable: another round would change nothing' if pipeline.stable else 'not stable'} · {len(pipeline.baseline)} → {len(pipeline.final)} instructions")
        facts.update(steps=[(s.n, s.rule_id, s.index, s.exposed_by) for s in pipeline.steps], rounds=pipeline.rounds, stable=pipeline.stable, sizes=(len(pipeline.baseline), len(pipeline.final)))
        result = result or pipeline.result
    if result is not None:
        match = check is not None and check.classification != MD.NOT_APPLICABLE
        stages = [("MATCH", "DONE" if match else ("FAILED" if check is not None else "-")),
                  ("CHECK", check.classification if check is not None else "-"),
                  ("TRANSFORM", "DONE" if result.rewrite_matches is not False else "FAILED"),
                  ("VALIDATE", result.validation_status),
                  ("EXECUTE", f"{MD11.STATUS_TEXT[result.equivalence.baseline.status]} / {MD11.STATUS_TEXT[result.equivalence.candidate.status]}"),
                  ("COMPARE", result.behavior_status),
                  ("MEASURE", result.cost_status),
                  ("ACCEPT / REJECT", result.verdict)]
        _table([{"Stage": a, "Status": b} for a, b in stages])
        facts["stages"] = stages
        facts["verdict"] = result.verdict
    return facts


# --- 11. Optimization review dossier ---------------------------------------------------------------------------------------------
def review_dossier(inst: str, *, baseline: ExecutionProgram, candidate: ExecutionProgram, result: O.OptimizationResult, check: MD.Check | None, decision: str, repair: str | None,
                   freshness: str, name: str = "dossier") -> dict:
    st.markdown("### 📁 Optimization review dossier")
    pre = [(p.pid, p.holds) for p in check.preconditions] if check is not None else []
    rows = [("Baseline fingerprint", result.baseline_ir), ("Candidate fingerprint", result.candidate_ir), ("Optimization rule", result.rule_id or "(none claimed)"),
            ("Match location", f"instruction {check.match.index}" if check is not None else "-"), ("Preconditions", ", ".join(f"{a}={'yes' if b else 'NO' if b is False else '?'}" for a, b in pre) or "-"),
            ("Baseline cost", f"{result.baseline_cost.static} instructions, {result.baseline_cost.dynamic} steps"), ("Candidate cost", f"{result.candidate_cost.static} instructions, {result.candidate_cost.dynamic} steps"),
            ("Baseline behavior", f"{result.equivalence.baseline.status} {list(result.equivalence.baseline.output)}"), ("Candidate behavior", f"{result.equivalence.candidate.status} {list(result.equivalence.candidate.output)}"),
            ("Equivalence", result.behavior_status), ("Verdict", result.verdict), ("Decision", decision), ("Repair", repair or "none"), ("Evidence", "; ".join(result.evidence)[:300]), ("Verification freshness", freshness)]
    _table([{"Field": a, "Value": b} for a, b in rows])
    st.caption(SCOPE_NOTE)
    return {"fields": dict(rows), "decision": decision, "freshness": freshness, "verdict": result.verdict}
