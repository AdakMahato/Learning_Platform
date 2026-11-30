"""Compiler Construction Arc 8's eleven signature visual systems (Part 57-68).

Every function takes a REAL `FlowProgram` (or a rule set) and renders a projection of
it obtained through `cc_arc8_queries`. No attribute value, dependency, rule, schedule
or cycle is authored here. Selections live in instance-scoped, namespaced widget state
and resolve through `Queries.focus`, so all panes that show the same entity are fed by
the same lookup. Every visual has a text form by construction (Part 99); none animates
continuously - order is explored with steppers (Part 60).

  1 attribute_tree_explorer     7 semantic_rule_board
  2 attribute_inspector         8 evaluation_queue
  3 upward_flow_view            9 cycle_detector
  4 context_flow_view          10 sl_observatory
  5 environment_conveyor       11 information_flow_map  (flagship)
  6 dependency_graph_view
"""

from __future__ import annotations

import functools

import streamlit as st

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_attribution_class_model as ac
from components.compiler_construction import cc_arc8_dependency_model as dg
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_profile as prof
from components.compiler_construction import cc_arc8_queries as Q
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_scope_flow_model as sf
from components.compiler_construction import cc_arc8_ui as ui


def _guard(fn):
    @functools.wraps(fn)
    def wrapper(inst, flow, *args, **kwargs):
        if flow is None or not getattr(flow, "analyzed", False):
            st.info("Not analyzed - the parser did not accept this source (or a bound was exceeded), so there is no attribute graph to show.")
            return None
        return fn(inst, flow, *args, **kwargs)
    return wrapper


def _pick(inst: str, name: str, label: str, options: list[str], index: int = 0) -> int:
    if not options:
        return -1
    choice = st.selectbox(label, options, index=min(index, len(options) - 1), key=ui.ns_key(inst, name))
    return options.index(choice)


def _instances_labelled(flow: prof.FlowProgram, ids: list[str]) -> list[str]:
    return [ui.label_of(flow, i) for i in ids]


def _span_source(flow: prof.FlowProgram, span) -> None:
    text = flow.source
    if span:
        text = text[:span[0]] + "⟦" + text[span[0]:span[1]] + "⟧" + text[span[1]:]
    ui.show_source(text, "SOURCE (selected span marked ⟦ ⟧)" if span else "SOURCE")


# --- 1. Attribute Tree Explorer --------------------------------------------------------------------------


@_guard
def attribute_tree_explorer(inst: str, flow: prof.FlowProgram, name: str = "tree") -> Q.Focus:
    st.markdown("### 🌳 Attribute Tree Explorer")
    st.code("\n".join(Q.tree_lines(flow)), language=None)
    ids = list(flow.tree.nodes)
    i = _pick(inst, f"{name}_node", "Select an AST node to expand its attributes", [flow.tree.label(n) for n in ids])
    f = Q.focus(flow, Q.SEL_NODE, ids[i])
    st.dataframe(Q.attribute_rows(flow, ids[i]), hide_index=True, width="stretch")
    node = flow.tree.nodes[ids[i]]
    if node.intrinsics:
        st.caption("Intrinsic information (present in the syntax, never computed): " + ", ".join(f"{k}={v}" for k, v in node.intrinsics.items() if k != "node_id"))
    return f


# --- 2. Attribute Inspector -------------------------------------------------------------------------------


@_guard
def attribute_inspector(inst: str, flow: prof.FlowProgram, name: str = "inspect", iid: str | None = None) -> Q.Focus:
    st.markdown("### 🔬 Attribute Inspector")
    ids = flow.instance_ids()
    if iid is None:
        i = _pick(inst, f"{name}_inst", "Select an attribute instance", _instances_labelled(flow, ids))
        iid = ids[i]
    a = flow.graph.instances[iid]
    f = Q.focus(flow, Q.SEL_INSTANCE, iid)
    st.markdown(f"**Attribute instance:** `{iid}`")
    st.markdown(f"- direction: **{a.direction}** - status: **{Q.status_of(flow, iid)}** - value: `{Q.value_of(flow, iid)}`")
    ri = flow.graph.rule_instances.get(iid)
    if ri:
        st.markdown(f"- rule: `{ri.rule_id}` - `{ri.equation}`")
    st.markdown("**Depends on:** " + (", ".join(f"`{p}`" for p in flow.graph.pred()[iid]) or "(nothing - a constant rule)"))
    st.markdown("**Used by:** " + (", ".join(f"`{s}`" for s in flow.graph.succ()[iid]) or "(nothing)"))
    p = flow.result.provenance.get(iid)
    if p is not None:
        st.code(p.explain(flow.result.values[iid]), language=None)
    elif iid in flow.result.detail:
        st.warning(f"Not evaluated: {flow.result.detail[iid]}")
    return f


# --- 3. Upward Flow View ---------------------------------------------------------------------------------


@_guard
def upward_flow_view(inst: str, flow: prof.FlowProgram, name: str = "upward") -> Q.Focus | None:
    st.markdown("### ⬆️ Upward Flow View (children → parent)")
    ids = [i for i, a in flow.graph.instances.items() if a.direction == am.SYNTHESIZED and a.attr in ("type", "check", "env_out", "symbol")]
    if not ids:
        st.caption("(no synthesized attributes in this program)")
        return None
    i = _pick(inst, f"{name}_inst", "Select a synthesized attribute", _instances_labelled(flow, ids))
    iid = ids[i]
    st.markdown(f"`{iid}` = `{Q.value_of(flow, iid)}` is computed from its CHILDREN and local information:")
    lines = []
    for s in flow.graph.pred()[iid]:
        rel = Q.relation(flow, s, iid)
        lines.append(f"{s} = {Q.value_of(flow, s)}    [{rel}]")
    st.code("\n".join(lines) or "(no inputs)", language=None)
    st.caption("Direction of DEPENDENCY, not an animation: the value on the left must exist before the value it feeds.")
    return Q.focus(flow, Q.SEL_INSTANCE, iid)


# --- 4. Context Flow View -------------------------------------------------------------------------------


@_guard
def context_flow_view(inst: str, flow: prof.FlowProgram, name: str = "context") -> Q.Focus | None:
    st.markdown("### ⬇️ Context Flow View (parent → child, left sibling → right sibling)")
    ids = [i for i, a in flow.graph.instances.items() if a.direction == am.INHERITED]
    if not ids:
        st.caption("(no inherited attributes in this program)")
        return None
    i = _pick(inst, f"{name}_inst", "Select an inherited attribute", _instances_labelled(flow, ids))
    iid = ids[i]
    st.markdown(f"`{iid}` = `{Q.value_of(flow, iid)}` receives its value from the SURROUNDING context:")
    lines = [f"{s} = {Q.value_of(flow, s)}    [{Q.relation(flow, s, iid)}]" for s in flow.graph.pred()[iid]] or ["(defined by a constant rule - the root context)"]
    st.code("\n".join(lines), language=None)
    return Q.focus(flow, Q.SEL_INSTANCE, iid)


# --- 5. Environment Conveyor -----------------------------------------------------------------------------


@_guard
def environment_conveyor(inst: str, flow: prof.FlowProgram, name: str = "conveyor") -> None:
    st.markdown("### 🚚 Environment Conveyor")
    stmts = [n for n in flow.tree.walk() if n.kind in ("Declaration", "Assignment", "Print", "If", "Block")]
    if not stmts:
        st.caption("(no statements: the environment never changes)")
        return
    i = _pick(inst, f"{name}_stmt", "Select a statement", [f"{flow.tree.label(n.node_id)} - `{flow.tree.text(n.node_id)[:40].replace(chr(10), ' ')}`" for n in stmts])
    n = stmts[i]
    env_in = flow.value(am.instance_id(n.node_id, "env_in"))
    env_out = flow.value(am.instance_id(n.node_id, "env_out"))
    st.markdown("**env_in**  (what the statement receives)")
    st.code("\n".join(sf.env_lines(env_in)) if isinstance(env_in, sf.Env) else "(unavailable)", language=None)
    st.markdown(f"↓ `{n.kind}` `{flow.tree.text(n.node_id)[:50].replace(chr(10), ' ')}`")
    if n.kind == "Block":
        inner = flow.value(am.instance_id(n.node_id, "inner_env"))
        st.markdown("inside the block: a NEW scope is entered")
        st.code("\n".join(sf.env_lines(inner)) if isinstance(inner, sf.Env) else "(unavailable)", language=None)
        st.markdown("block ends ↓ the OUTER environment is restored")
    st.markdown("**env_out**  (what the next statement receives)")
    st.code("\n".join(sf.env_lines(env_out)) if isinstance(env_out, sf.Env) else "(unavailable)", language=None)
    if isinstance(env_in, sf.Env) and isinstance(env_out, sf.Env):
        added = [s.name for s in sf.visible(env_out) if s.name not in {t.name for t in sf.visible(env_in)} or s not in sf.visible(env_in)]
        st.caption("This statement changed the environment: " + (", ".join(f"`{a}`" for a in added) + " now visible." if added else "it did not (env_out equals env_in)."))


# --- 6. Dependency Graph ---------------------------------------------------------------------------------


@_guard
def dependency_graph_view(inst: str, flow: prof.FlowProgram, name: str = "graph") -> Q.Focus | None:
    st.markdown("### 🕸️ Dependency Graph (attribute instances)")
    g = flow.graph
    st.caption(f"{len(g.instances)} attribute instances, {len(g.edges)} dependency edges - the AST is a tree; this is a graph.")
    if not g.edges:
        st.caption("(no dependencies)")
        return None
    st.dataframe(Q.edge_rows(flow), hide_index=True, width="stretch")
    labels = [f"{e.source} → {e.target}  [{e.rule_id}]" for e in g.edges]
    i = _pick(inst, f"{name}_edge", "Select a dependency edge", labels)
    e = g.edges[i]
    f = Q.focus(flow, Q.SEL_EDGE, e.edge_id)
    st.markdown(f"**Edge** `{e.source}` → `{e.target}`  (rule `{e.rule_id}`)")
    st.markdown(f"- reason: {e.reason}")
    st.markdown(f"- {e.source} is the dependency SOURCE: it must be evaluated before {e.target}, the dependent TARGET.")
    sel = _pick(inst, f"{name}_inst", "Select an instance to see its ancestors and descendants", _instances_labelled(flow, list(g.instances)))
    iid = list(g.instances)[sel]
    st.markdown("**Ancestors:** " + (", ".join(f"`{a}`" for a in g.ancestors(iid)) or "none"))
    st.markdown("**Descendants:** " + (", ".join(f"`{d}`" for d in g.descendants(iid)) or "none"))
    st.markdown("**Readiness:** " + f"`{iid}` is {Q.status_of(flow, iid)}; it becomes READY once its {len(g.pred()[iid])} dependenc{'y is' if len(g.pred()[iid]) == 1 else 'ies are'} evaluated.")
    if flow.result.cycles:
        st.error("This graph contains a cycle - open the Cycle Detector.")
    return f


# --- 7. Semantic Rule Board ---------------------------------------------------------------------------------


@_guard
def semantic_rule_board(inst: str, flow: prof.FlowProgram, name: str = "rules") -> Q.Focus | None:
    st.markdown("### 📜 Semantic Rule Board")
    st.dataframe(Q.rule_rows(flow), hide_index=True, width="stretch")
    ids = [r.rule_id for r in flow.ruleset.rules]
    i = _pick(inst, f"{name}_rule", "Select a rule", ids)
    r = flow.ruleset.by_id(ids[i])
    f = Q.focus(flow, Q.SEL_RULE, r.rule_id)
    st.code(r.equation(), language=None)
    st.markdown(f"- {r.note}")
    st.markdown("- dependencies this rule creates: " + (", ".join(f"`{s.text()}` → `{r.target.attr}`" for s in r.sources() if s.attr not in ('name', 'operator', 'value', 'declared_type', 'node_id')) or "none (constant or intrinsic inputs only)"))
    st.caption(f"Instantiated {len(f.instances)} time(s) in this program; it creates {len(f.edges)} edge(s).")
    return f


# --- 8. Evaluation Queue -----------------------------------------------------------------------------------------


@_guard
def evaluation_queue(inst: str, flow: prof.FlowProgram, name: str = "queue", stale: frozenset = frozenset()) -> dict:
    st.markdown("### ⏳ Evaluation Queue")
    n = len(flow.result.order)
    step = st.slider("Evaluation step", 0, n, 0, key=ui.ns_key(inst, name, "step"))
    q = ev.queue_state(flow.graph, flow.result, step, set(stale))
    cols = st.columns(5)
    for col, bucket in zip(cols, ("READY", "WAITING", "EVALUATED", "BLOCKED", "STALE")):
        with col:
            st.markdown(f"**{bucket}** ({len(q[bucket])})")
            st.caption("\n".join(q[bucket][:8]) + ("\n…" if len(q[bucket]) > 8 else "") if q[bucket] else "-")
    if step:
        last = flow.result.order[step - 1]
        st.caption(f"Step {step}: {last} - {flow.result.status[last]} - {Q.value_of(flow, last)}")
    return q


# --- 9. Cycle Detector -----------------------------------------------------------------------------------------------


@_guard
def cycle_detector(inst: str, flow: prof.FlowProgram, name: str = "cycle") -> Q.Focus | None:
    st.markdown("### 🔁 Cycle Detector")
    cycles = flow.result.cycles
    if not cycles:
        st.success("No cycle: a topological schedule exists for every instance.")
        return None
    st.error(f"{len(cycles)} cyclic component(s): no topological schedule exists for them.")
    i = _pick(inst, f"{name}_cycle", "Select a cycle", [f"cycle {k + 1}: {c.text()}" for k, c in enumerate(cycles)])
    c = cycles[i]
    f = Q.focus(flow, Q.SEL_CYCLE, str(i))
    st.code("\n".join(f"{a}\n   ↓ ({flow.graph.instances[b].rule_id})" for a, b in zip(c.path, c.path[1:])) + f"\n{c.path[-1]}  (back to the start)", language=None)
    st.markdown(f"- members: {', '.join(f'`{m}`' for m in c.members)}")
    st.markdown(f"- rules responsible: {', '.join(f'`{r}`' for r in c.rule_ids)}")
    st.markdown("- why scheduling fails: each member waits for another member, so none can ever be READY.")
    return f


# --- 10. S/L Attribution Observatory --------------------------------------------------------------------------------


def sl_observatory(inst: str, ruleset: rm.RuleSet, name: str = "sl", catalog=None, schema=None, flow: prof.FlowProgram | None = None) -> ac.Classification:
    st.markdown("### 🔭 S/L Attribution Observatory")
    kw = {}
    if catalog is not None:
        kw = {"catalog": catalog, "schema": schema}
    cl = ac.classify(ruleset, **kw)
    cat = catalog or am.CATALOG
    st.markdown("**Attributes the rule set defines**")
    st.code("\n".join([f"{a} - inherited" for a in cl.inherited_defined] + [f"{a} - synthesized" for a in cl.synthesized_defined]) or "(none)", language=None)
    if cl.evidence:
        st.dataframe([{"Rule": e.rule_id, "Inherited target": e.target, "Depends on": e.source, "Verdict": e.verdict, "Origin": e.origin} for e in cl.evidence], hide_index=True, width="stretch")
    st.markdown(f"**Classification:** {cl.label}")
    for v in cl.violations:
        st.warning(f"INVALID L-ATTRIBUTED DEPENDENCY - {v.message}")
    if flow is not None and flow.analyzed:
        st.caption(f"Instantiated graph for this program: {'CYCLIC' if flow.result.cycles else 'acyclic'} - a separate question from the class above.")
    return cl


# --- 11. Information Flow Map (flagship) ------------------------------------------------------------------------------


@_guard
def information_flow_map(inst: str, flow: prof.FlowProgram, name: str = "map") -> Q.Focus | None:
    st.markdown("### 🗺️ Information Flow Map")
    kinds = ["Attribute instance", "AST node", "Rule", "Dependency edge"]
    kind = st.radio("Start from", kinds, horizontal=True, key=ui.ns_key(inst, name, "kind"))
    g = flow.graph
    f: Q.Focus | None = None
    if kind == kinds[0]:
        ids = list(g.instances)
        i = _pick(inst, f"{name}_inst", "Attribute instance", _instances_labelled(flow, ids))
        f = Q.focus(flow, Q.SEL_INSTANCE, ids[i])
    elif kind == kinds[1]:
        ids = list(flow.tree.nodes)
        i = _pick(inst, f"{name}_node", "AST node", [flow.tree.label(n) for n in ids])
        f = Q.focus(flow, Q.SEL_NODE, ids[i])
    elif kind == kinds[2]:
        ids = [r.rule_id for r in flow.ruleset.rules]
        i = _pick(inst, f"{name}_rule", "Rule", ids)
        f = Q.focus(flow, Q.SEL_RULE, ids[i])
    elif g.edges:
        i = _pick(inst, f"{name}_edge", "Dependency edge", [f"{e.source} → {e.target}" for e in g.edges])
        f = Q.focus(flow, Q.SEL_EDGE, g.edges[i].edge_id)
    if f is None:
        st.caption("(nothing of this kind exists in this program)")
        return None
    c1, c2 = st.columns([3, 2])
    with c1:
        _span_source(flow, f.span)
    with c2:
        st.markdown("**UPSTREAM** (what it is derived from)")
        st.code("\n".join(f"{u} = {Q.value_of(flow, u)}" for u in f.upstream[:14]) or "(nothing upstream)", language=None)
        st.markdown("**DOWNSTREAM** (what depends on it)")
        st.code("\n".join(f"{d} = {Q.value_of(flow, d)}" for d in f.downstream[:14]) or "(nothing downstream)", language=None)
    st.markdown(f"**Summary:** {f.summary}")
    if f.instances:
        pos = {i: n for n, i in enumerate(flow.result.order)}
        first = f.instances[0]
        if first in pos:
            st.caption(f"In the engine's default schedule `{first}` is evaluated at position {pos[first] + 1} of {len(flow.result.order)} (another valid order could differ).")
    if f.rule_ids:
        st.caption("Rule(s): " + ", ".join(f.rule_ids))
    return f
