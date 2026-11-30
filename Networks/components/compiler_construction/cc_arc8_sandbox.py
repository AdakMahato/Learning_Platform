"""Arc 8's four Sandbox tools. They are open-experimentation surfaces over EXACTLY the engine, queries and
visuals the missions use (one domain model, many views). None re-implements attribution, none executes
learner code (rule changes are structured menu choices over a closed vocabulary), none persists, and none
marks a mission complete.

Bounds: source <= 1500 characters, rules <= 64, instances <= 200, edges <= 400, trace events <= 1000.

Modes (config["mode"]):
    attribute_grammar_workshop   - Sandbox 1
    environment_flow_lab         - Sandbox 2
    dependency_graph_studio      - Sandbox 3
    attribute_evaluation_lab     - Sandbox 4
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_attribute_visuals as V
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction import cc_arc8_invalidation_model as inv
from components.compiler_construction import cc_arc8_profile as prof
from components.compiler_construction import cc_arc8_repair_model as rp
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_semantic_crosscheck as xc
from components.compiler_construction import cc_arc8_ui as ui

MAX_CUSTOM_CHARS = prof.MAX_SOURCE_CHARS
MAX_RULES = 64
MAX_DRAFT_EDITS = 20
CUSTOM = "(write my own program)"
_EXAMPLES = tuple(p for p in F.ALL_PROGRAMS)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    inst = ui.instance_of(config)
    dispatch = {"attribute_grammar_workshop": _workshop, "environment_flow_lab": _env_lab,
                "dependency_graph_studio": _studio, "attribute_evaluation_lab": _eval_lab}
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc8_sandbox mode: '{mode}'")
        return
    fn(inst)


def is_complete(instance_id: str) -> bool:
    """Sandbox experimentation never completes a mission."""
    return True


def _source_picker(inst: str, default: str = "capstone") -> str:
    labels = [f"{p.title} [{p.program_id}]" for p in _EXAMPLES] + [CUSTOM]
    index = next(i for i, p in enumerate(_EXAMPLES) if p.program_id == default)
    choice = st.selectbox("Program", labels, index=index, key=ui.ns_key(inst, "example"))
    if choice == CUSTOM:
        seed = ui.state(inst).setdefault("custom_seed", F.source_of(default))
        return st.text_area("Your ForgeLang V1 program", value=seed, height=170, max_chars=MAX_CUSTOM_CHARS, key=ui.ns_key(inst, "custom"))
    return _EXAMPLES[labels.index(choice)].source


def _ruleset_picker(inst: str, *, allow_broken: bool = True) -> rm.RuleSet:
    opts = ["Reference ForgeLang attribution"] + ([f"Damaged: {k}" for k in F.BROKEN_RULESETS] if allow_broken else [])
    choice = st.selectbox("Rule set", opts, key=ui.ns_key(inst, "ruleset"))
    if choice.startswith("Damaged: "):
        return F.BROKEN_RULESETS[choice[len("Damaged: "):]]()
    return rm.FORGELANG_RULES


def _analyze(source: str, ruleset: rm.RuleSet, draft: tuple = ()) -> prof.FlowProgram | None:
    if len(ruleset.rules) > MAX_RULES:
        st.error(f"Rule sets are limited to {MAX_RULES} rules.")
        return None
    flow = prof.analyze_flow(source, ruleset, draft)
    if not flow.analyzed:
        ui.show_source(source)
        st.warning(f"Not analyzed ({flow.status}). {flow.note}")
        return None
    return flow


def _summary(flow: prof.FlowProgram) -> None:
    r = flow.result
    st.caption(f"{len(flow.graph.instances)} instances · {len(flow.graph.edges)} edges · evaluation complete: {r.complete} · blocked: {len(r.by_status(ev.BLOCKED))} · cycles: {len(r.cycles)}")


# --- Sandbox 1: Attribute Grammar Workshop ----------------------------------------------------------


def _workshop(inst: str) -> None:
    st.markdown("### 📎 Attribute Grammar Workshop")
    st.caption("Explore attributes, instances and rules. Switch rule sets, or disable individual rules to see which facts depend on them. Nothing here is saved.")
    source = _source_picker(inst)
    base = _ruleset_picker(inst)
    ids = [r.rule_id for r in base.rules]
    off = st.multiselect("Disable rules (structured choice - rules are data, not code)", ids, key=ui.ns_key(inst, "off"))
    rs = rm.RuleSet(tuple(r for r in base.rules if r.rule_id not in set(off)))
    flow = _analyze(source, rs)
    if flow is None:
        return
    _summary(flow)
    tabs = st.tabs(["Attribute tree", "Inspect an instance", "Rules", "S / L class"])
    with tabs[0]:
        V.attribute_tree_explorer(inst, flow)
    with tabs[1]:
        V.attribute_inspector(inst, flow)
    with tabs[2]:
        V.semantic_rule_board(inst, flow)
    with tabs[3]:
        toy = st.selectbox("Classify", ["The selected ForgeLang rule set"] + [f"Toy rule set: {k}" for k in F.TOY_RULESETS], key=ui.ns_key(inst, "classify"))
        if toy.startswith("Toy rule set: "):
            V.sl_observatory(inst, F.TOY_RULESETS[toy[len("Toy rule set: "):]], catalog=F.TOY_CATALOG, schema=F.TOY_SCHEMA)
        else:
            V.sl_observatory(inst, rs, flow=flow)


# --- Sandbox 2: Environment Flow Lab ---------------------------------------------------------------------


def _env_lab(inst: str) -> None:
    st.markdown("### 🌍 Environment Flow Lab")
    st.caption("Watch environments flow down, through declarations, into and out of blocks. Try the damaged rule sets to see what breaks.")
    source = _source_picker(inst, "shadowing")
    rs = _ruleset_picker(inst)
    flow = _analyze(source, rs)
    if flow is None:
        return
    _summary(flow)
    tabs = st.tabs(["Environment conveyor", "Context flow", "Compare with Arc 7"])
    with tabs[0]:
        V.environment_conveyor(inst, flow)
    with tabs[1]:
        V.context_flow_view(inst, flow)
    with tabs[2]:
        res = xc.cross_check(source, flow)
        st.caption(f"Compared {res.compared} normalized facts with the frozen Arc 7 analyzer - {'no differences' if res.passed else f'{len(res.diffs)} difference(s)'}.")
        for d in res.diffs[:20]:
            st.text(d.text())


# --- Sandbox 3: Dependency Graph Studio ---------------------------------------------------------------


def _studio(inst: str) -> None:
    st.markdown("### 🕸️ Dependency Graph Studio")
    st.caption("View the dependency graph and cycles. Draft edits (add or remove one edge at a time, at most "
               f"{MAX_DRAFT_EDITS}) are applied to a COPY and the real engine re-runs; the reference graph never changes.")
    source = _source_picker(inst, "plus")
    rs = _ruleset_picker(inst)
    s = ui.state(inst)
    if s.get("ops_for") != source:
        s["ops"], s["ops_for"] = [], source
    base = _analyze(source, rs)
    if base is None:
        return
    ids = sorted(base.graph.instances, key=base.graph.order_key)
    c1, c2, c3 = st.columns(3)
    with c1:
        op = st.selectbox("Edit", ["add", "remove"], key=ui.ns_key(inst, "op"))
    with c2:
        a = st.selectbox("From (source)", ids, key=ui.ns_key(inst, "from"))
    with c3:
        b = st.selectbox("To (dependent)", ids, key=ui.ns_key(inst, "to"))
    cols = st.columns(2)
    with cols[0]:
        if st.button("Apply the edit", key=ui.ns_key(inst, "apply")):
            if len(s["ops"]) >= MAX_DRAFT_EDITS:
                st.warning(f"At most {MAX_DRAFT_EDITS} draft edits.")
            elif a == b:
                st.warning("An instance cannot be connected to itself here; choose two different instances.")
            else:
                s["ops"].append((op, a, b))
                st.rerun()
    with cols[1]:
        if s["ops"] and st.button("Clear draft edits", key=ui.ns_key(inst, "clear")):
            s["ops"] = []
            st.rerun()
    flow = prof.analyze_flow(source, rs, tuple(s["ops"])) if s["ops"] else base
    if not flow.analyzed:
        st.warning(f"The drafted graph could not be analyzed ({flow.status}). {flow.note}")
        return
    if s["ops"]:
        st.caption("Draft edits: " + "; ".join(f"{o} {x}→{y}" for o, x, y in s["ops"]))
    _summary(flow)
    tabs = st.tabs(["Graph", "Cycles", "Edges"])
    with tabs[0]:
        V.dependency_graph_view(inst, flow)
    with tabs[1]:
        V.cycle_detector(inst, flow)
    with tabs[2]:
        from components.compiler_construction import cc_arc8_queries as Q
        st.dataframe(Q.edge_rows(flow), hide_index=True)


# --- Sandbox 4: Attribute Evaluation Lab -----------------------------------------------------------------


def _eval_lab(inst: str) -> None:
    st.markdown("### ⚙️ Attribute Evaluation Lab")
    st.caption("Step through the evaluation queue, read the information-flow map, and see what ONE rule change makes stale.")
    source = _source_picker(inst, "decl_print")
    rs = _ruleset_picker(inst, allow_broken=False)
    flow = _analyze(source, rs)
    if flow is None:
        return
    _summary(flow)
    tabs = st.tabs(["Evaluation queue", "Information-flow map", "Change a rule"])
    with tabs[0]:
        V.evaluation_queue(inst, flow)
    with tabs[1]:
        V.information_flow_map(inst, flow)
    with tabs[2]:
        edits = list(rp.enumerate_rule_edits(rm.FORGELANG_RULES, [r.rule_id for r in rm.FORGELANG_RULES.rules if r.kind in ("Identifier", "Binary", "Declaration")]))[:30]
        labels = [e.label for e in edits]
        choice = st.selectbox("Change one rule", labels, index=None, placeholder="Choose a rule change...", key=ui.ns_key(inst, "change"))
        if choice is not None:
            new = rp.apply_rule_edit(rm.FORGELANG_RULES, edits[labels.index(choice)])
            after = prof.analyze_flow(source, new)
            if not after.analyzed:
                st.warning("The changed rule set cannot be instantiated on this program.")
            else:
                impact = inv.rule_change_impact(flow.graph, after.graph, rs, new)
                st.caption(f"{len(impact.stale)} instance(s) become STALE: " + (", ".join(sorted(impact.stale)[:20]) or "(none)"))
                rep = prof.recompute_after_rule_change(flow, new)
                for iid, x, y in rep.value_deltas[:12]:
                    st.text(f"{iid}: {x} → {y}")
                if not rep.value_deltas:
                    st.caption("No value changed - the stale instances recompute to the same values.")
