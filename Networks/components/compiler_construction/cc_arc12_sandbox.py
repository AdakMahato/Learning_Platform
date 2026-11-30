"""Arc 12's four Sandbox tools, all driven by the SAME ForgeOptimizer, validator and ForgeMachine the missions use (no copied semantics):

    optimization_workbench   Optimization Workbench: pick a program, see the optimizer's real candidates, apply rewrites one at a time (undo / reset), run both versions, compare behavior and cost
    rule_lab                 Rule Lab: choose ONE rule and ONE location and read the pattern match, every precondition, the classification, the rewrite and its cost effect
    equivalence_cost_lab     Equivalence & Cost Lab: compare any two versions of a program - three levels of equality, both costs, the trace delta, the IR and CFG diff
    optimization_failure_lab Optimization Failure Lab: INJECT a wrong optimization -> RUN -> FIND THE DIVERGENCE -> DIAGNOSE -> REPAIR -> VERIFY on a private copy

Sandbox state is instance-scoped (`cc_arc12_state[<instance>]`). It never touches mission progress, the Forge Project or the Incident Log, and nothing here is graded or saved.
"""

from __future__ import annotations

import re
from typing import Any

import streamlit as st

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc12_equivalence as EQ
from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_fixtures as F
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction import cc_arc12_ui as ui
from components.compiler_construction import cc_arc12_visuals as V

MAX_CUSTOM_CHARS = 1200
CUSTOM = "(write my own ForgeLang program)"
IR_PREFIX = "IR: "
MODES: dict = {}


def is_complete(instance_id: str) -> bool:
    """Sandbox experimentation never completes a mission."""
    return True


def _program_picker(inst: str, default: str, *, custom: bool = False, ir_examples: bool = True):
    labels = [f"{p.title} [{pid}]" for pid, p in F.CATALOG.items()]
    if ir_examples:
        labels += [f"{IR_PREFIX}{F.IR_EXAMPLES[n][0]} [{n}]" for n in F.IR_EXAMPLES]
    if custom:
        labels.append(CUSTOM)
    base = [x for x in labels if x.endswith(f"[{default}]")]
    choice = st.selectbox("Program", labels, index=labels.index(base[0]) if base else 0, key=ui.ns_key(inst, "example"))
    if choice == CUSTOM:
        src = st.text_area("Your ForgeLang V1 program", value=F.source_of(default), height=150, max_chars=MAX_CUSTOM_CHARS, key=ui.ns_key(inst, "custom"))
        prep = PR.prepare(src)
        if not prep.ready:
            st.warning("This program is not ready to optimize: " + ("; ".join(prep.reasons) or "it does not pass the earlier stages") + ". The optimizer only works on programs the compiler's earlier stages accepted.")
            return None, choice
        return prep.program, choice
    if choice.startswith(IR_PREFIX):
        name = choice.rsplit("[", 1)[1].rstrip("]")
        st.info(F.IR_NOTE)
        return F.ir_example(name), choice
    pid = choice.rsplit("[", 1)[1].rstrip("]")
    return F.program_of(pid), choice


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:40]


def _header(title: str, blurb: str) -> None:
    st.markdown(f"#### {title}")
    st.markdown(blurb)
    st.caption("The optimizer works on the course's abstract ForgeIR and ForgeMachine. Its costs are abstract (instructions and machine steps), not the speed of a real processor, and 'behavior preserved' "
               "means preserved under the course's observable-behavior contract.")


# ---------------------------------------------------------------------------------------------------- 1. Optimization Workbench
def _workbench(inst: str) -> None:
    _header("🛠️ Optimization Workbench", "Open-ended optimization. Pick a program, choose one of the optimizer's real rewrites, apply it, and see whether it is safe, valid, behavior-preserving and cheaper. The baseline is never changed.")
    program, label = _program_picker(inst, "pipe_demo", custom=True)
    if program is None:
        return
    key = f"wb_{_slug(label)}"
    ready, why = O.baseline_ready(program)
    if not ready:
        st.warning("The baseline is not valid ForgeIR (" + ", ".join(why) + "), so there is nothing to verify a candidate against.")
        return
    ui.show_program(program, "Baseline ForgeIR (never changed here)")
    s = ui.state(inst).setdefault(key, {"actions": []})
    sess = ui.fold_workbench(program, s["actions"])
    hide = st.checkbox("Hide SAFE / UNSAFE until I have decided", value=False, key=ui.ns_key(inst, key, "hide"))
    matches = list(R.find(sess.current, MD.PASS_ORDER))
    labels = {ui.match_label(sess.current, c, not hide): c for c in matches}
    if sess.steps:
        ui.show_program(sess.current, f"Current candidate ({len(sess.steps)} rewrite(s) applied)")
    pick = st.selectbox("Rewrite", list(labels), index=None, key=ui.ns_key(inst, key, "pick", str(len(s["actions"]))), placeholder="Choose a rewrite..." if matches else "(nothing left to rewrite)")
    if pick is not None:
        V.preconditions_inspector(inst, labels[pick], reveal=not hide, name=f"{key}_pre")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("Apply the rewrite", key=ui.ns_key(inst, key, "apply")) and pick is not None:
            m = labels[pick].match
            s["actions"].append(("apply", m.rule_id, m.index, m.aux))
            st.rerun()
    with c2:
        if sess.steps and st.button("Undo the last rewrite", key=ui.ns_key(inst, key, "undo")):
            s["actions"].append(("undo",))
            st.rerun()
    with c3:
        if st.button("Reset to the baseline", key=ui.ns_key(inst, key, "reset")):
            s["actions"].append(("reset",))
            st.rerun()
    for k, step in enumerate(sess.steps, 1):
        st.caption(f"[rewrite{k}:{step.verdict}] {MD.RULE_NAMES[step.rule]} at instruction {step.index}: {step.classification} - behavior {step.behavior}, {step.static_before} → {step.static_after} instructions")
    if not sess.steps:
        return
    res = sess.result
    st.markdown(f"**Verdict for the current candidate: {res.verdict}** - " + " ".join(res.evidence[:1]))
    V.pipeline_view(inst, result=res, name=f"{key}_pipe")
    with st.expander("Run both versions, compare behavior and cost", expanded=True):
        rb, rc = O.run_of(program), O.run_of(sess.current)
        V.behavior_lens(inst, res.equivalence, name=f"{key}_beh")
        V.cost_panel(inst, res.baseline_cost, res.candidate_cost, name=f"{key}_cost")
        V.trace_delta_view(inst, rb, rc, name=f"{key}_delta")
    with st.expander("Before / after IR and control flow"):
        V.ir_diff_view(inst, program, sess.current, name=f"{key}_diff")
        V.cfg_diff_view(inst, program, sess.current, name=f"{key}_cfg")
    with st.expander("Provenance of the applied rewrites"):
        st.dataframe([{"Step": k, "Rule": s_.rule, "Instruction": s_.index, "Class": s_.classification, "Verdict": s_.verdict, "Before": "; ".join(s_.text_before), "After": "; ".join(s_.text_after)}
                      for k, s_ in enumerate(sess.steps, 1)], hide_index=True, width="stretch")
    st.caption("Nothing you do here is saved or graded: it never changes mission progress, your Compiler Forge project or the Incident Log.")


# ---------------------------------------------------------------------------------------------------- 2. Rule Lab
def _rule_lab(inst: str) -> None:
    _header("🧪 Rule Lab", "Choose one rule and one location. The lab shows whether the rule's pattern matches, every precondition, the classification, the exact rewrite and what it does to the cost.")
    program, label = _program_picker(inst, "alg_join", custom=True)
    if program is None:
        return
    key = f"rule_{_slug(label)}"
    ui.show_program(program, "ForgeIR")
    rule_label = st.selectbox("Rule", [MD.RULE_NAMES[r] for r in MD.RULES], index=0, key=ui.ns_key(inst, key, "rule"))
    rule = next(r for r in MD.RULES if MD.RULE_NAMES[r] == rule_label)
    st.caption(f"Pattern: {MD.RULE_PATTERN[rule]}  ·  Effect: {MD.RULE_EFFECT[rule]}  ·  Cost effect: {MD.RULE_COST_EFFECT[rule]}")
    opts = [f"{n}: {i.text()}" for n, i in enumerate(program.instructions)]
    where = st.selectbox("Location (an instruction)", opts, index=None, key=ui.ns_key(inst, key, "where", rule), placeholder="Choose an instruction...")
    if where is None:
        st.caption("Choose a location to see what the rule says there.")
        return
    index = int(where.split(":")[0])
    aux = -1
    if rule in (MD.CONST_PROP, MD.COPY_PROP):
        cands = [c.match.aux for c in R.find(program, (rule,)) if c.match.index == index]
        if cands:
            aux = int(st.selectbox("Supporting write", [str(a) for a in cands], key=ui.ns_key(inst, key, "aux", rule, str(index))))
    chk = O.check(program, rule, index, aux)
    V.preconditions_inspector(inst, chk, name=f"{key}_pre")
    cand = O.candidate(program, rule, index, aux)
    if cand is None:
        st.info("The rule's pattern is absent here, so there is no rewrite to show.")
        return
    V.transformation_animator(inst, cand, name=f"{key}_anim")
    ev = O.evaluate_candidate(cand)
    V.ir_diff_view(inst, program, cand.program, title="The rewrite", name=f"{key}_diff")
    V.cost_panel(inst, ev.baseline_cost, ev.candidate_cost, name=f"{key}_cost")
    st.markdown(f"**Verdict: {ev.verdict}** - behavior {ev.behavior_status}, IR {ev.validation_status}, cost {ev.cost_status}.")
    if cand.forced:
        st.warning("The rule's preconditions do not all hold, so a safe optimizer would NOT apply this rewrite. It is shown so you can see what it would do.")


# ---------------------------------------------------------------------------------------------------- 3. Equivalence & Cost Lab
def _candidate_source(inst: str, key: str, program) -> tuple:
    options = ["The full optimization pipeline", "One of the optimizer's rewrites", "A wrong optimization (injected)", "Instructions I edit myself"]
    mode = st.radio("The second version", options, key=ui.ns_key(inst, key, "mode"))
    if mode == options[0]:
        pl = O.optimize(program)
        return pl.final, f"the pipeline ({len(pl.steps)} rewrites)", None
    if mode == options[1]:
        checks = list(R.find(program))
        if not checks:
            st.info("The optimizer finds no rewrite in this program.")
            return None, "", None
        labels = {ui.match_label(program, c, True): c for c in checks}
        pick = st.selectbox("Rewrite", list(labels), key=ui.ns_key(inst, key, "rw"))
        c = labels[pick]
        cand = O.candidate(program, c.match.rule_id, c.match.index, c.match.aux)
        return cand.program, pick, c
    if mode == options[2]:
        injs = FL.enumerate_injections(program)
        if not injs:
            st.info("No wrong optimization can be injected into this program.")
            return None, "", None
        labels = {f"{i.title} at instruction {i.index}": i for i in injs}
        pick = st.selectbox("Injection", list(labels), key=ui.ns_key(inst, key, "inj"))
        return labels[pick].candidate, pick, None
    text = st.text_area("Candidate ForgeIR (one instruction per line)", value="\n".join(program.texts()), height=180, max_chars=2500, key=ui.ns_key(inst, key, "edit"))
    try:
        lines = [ln for ln in text.splitlines() if ln.strip()]
        instrs = tuple(ir.parse_line(x) for x in lines)
    except (ValueError, IndexError):
        st.warning("One of the lines is not a ForgeIR instruction. Instructions look like `CONST t0, 2`, `BIN t2, t0, +, t1`, `PRINT t2`, `CJUMP t3, L_a, L_b`.")
        return None, "", None
    return O.with_instructions(program, instrs), "your edited instructions", None


def _equiv_lab(inst: str) -> None:
    _header("⚖️ Equivalence & Cost Lab", "Compare two versions of the same program. Different instructions and different traces are allowed; what must be the same is the observable behavior - and the cost is measured, not assumed.")
    program, label = _program_picker(inst, "redundant_sum", custom=True)
    if program is None:
        return
    key = f"eq_{_slug(label)}"
    cand_program, what, chk = _candidate_source(inst, key, program)
    if cand_program is None:
        return
    objective = st.radio("Declared objective", ["static", "dynamic"], horizontal=True, key=ui.ns_key(inst, key, "obj"))
    res = O.evaluate(program, cand_program, chk, O.DEFAULT_POLICY, objective)
    rb, rc = O.run_of(program), O.run_of(cand_program)
    c1, c2 = st.columns(2)
    with c1:
        ui.show_program(program, "Baseline")
    with c2:
        ui.show_program(cand_program, f"Candidate: {what}")
    V.behavior_lens(inst, res.equivalence, name=f"{key}_beh")
    V.cost_panel(inst, res.baseline_cost, res.candidate_cost, objective=objective, name=f"{key}_cost")
    V.trace_delta_view(inst, rb, rc, name=f"{key}_delta")
    with st.expander("Instruction and control-flow diff"):
        V.ir_diff_view(inst, program, cand_program, name=f"{key}_diff")
        V.cfg_diff_view(inst, program, cand_program, name=f"{key}_cfg")
    st.markdown(f"**Verdict: {res.verdict}** - validity {res.validation_status}, behavior {res.behavior_status}, {objective} cost {res.cost_status}.")
    for line in res.evidence[:2]:
        st.caption(line)
    V.pipeline_view(inst, check=chk, result=res, name=f"{key}_pipe")


# ---------------------------------------------------------------------------------------------------- 4. Optimization Failure Lab
def _failure_lab(inst: str) -> None:
    _header("🩻 Optimization Failure Lab", "INJECT a wrong optimization into a private copy -> RUN both versions -> FIND the divergence -> DIAGNOSE -> REPAIR -> VERIFY. The machine judges every step.")
    program, label = _program_picker(inst, "prop_write", custom=True)
    if program is None:
        return
    key = f"fail_{_slug(label)}"
    injs = FL.enumerate_injections(program)
    if not injs:
        st.info("No wrong optimization can be injected into this program: pick one with a write, a branch, a fold or an identity.")
        return
    labels = {f"{i.title} at instruction {i.index}": i for i in injs}
    pick = st.selectbox("Inject", list(labels), index=None, key=ui.ns_key(inst, key, "inj"), placeholder="Choose a wrong optimization...")
    if pick is None:
        st.caption("Choose an injection to begin.")
        return
    inj = labels[pick]
    res = FL.injection_result(inj)
    st.markdown("**1 · RUN**")
    c1, c2 = st.columns(2)
    with c1:
        ui.show_program(program, "Baseline (never changed)")
    with c2:
        ui.show_program(inj.candidate, "Candidate (the wrong optimization)")
    rb, rc = O.run_of(program), O.run_of(inj.candidate)
    V.behavior_lens(inst, res.equivalence, name=f"{key}_beh")
    V.trace_delta_view(inst, rb, rc, name=f"{key}_delta")
    st.markdown("**2 · FIND THE DIVERGENCE**")
    st.caption(f"Verdict from the real comparison: {res.verdict}. First observable difference: {res.equivalence.first_difference_field or 'none on this run'}; first differing trace step: {res.equivalence.first_divergent_step}.")
    V.counterexample_explorer(inst, inj, name=f"{key}_cex")
    st.markdown("**3 · DIAGNOSE**")
    cat = st.selectbox("Incident category", [""] + list(MD.INCIDENT_CATEGORIES), key=ui.ns_key(inst, key, "cat"))
    if cat:
        st.caption("[diagnosis:✓] That is the category of this failure." if cat == inj.category else "[diagnosis:✗] Not this category: compare the failure with each category's meaning.")
        if cat == inj.category:
            st.caption(f"What went wrong: {inj.wrong}.")
    st.markdown("**4 · REPAIR and VERIFY**")
    ok, cur = ui.edit_task(inst, f"{key}_{inj.kind}_{inj.index}", program, inj.candidate, lambda c, r: FL.repair_complete(inj, c), goal_text="repair the candidate so the check passes")
    if ok:
        st.success("Verified: the repaired program is valid, preserves the baseline's observable behavior, and is the baseline or the correct optimization.")
    st.caption("Nothing here is saved or graded: it never changes mission progress, your Compiler Forge project or the Incident Log.")


MODES.update({"optimization_workbench": _workbench, "rule_lab": _rule_lab, "equivalence_cost_lab": _equiv_lab, "optimization_failure_lab": _failure_lab})


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    inst = ui.instance_of(config)
    fn = MODES.get(config.get("mode"))
    if fn is None:
        st.error(f"Unknown cc_arc12_sandbox mode: '{config.get('mode')}'")
        return
    fn(inst)
