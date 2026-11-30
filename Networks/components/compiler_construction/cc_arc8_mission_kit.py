"""Shared scaffolding for Arc 8's eight mission components (same contract as Arc 7's).

`component(namespace, modes)` turns a `{mode: function(ctx)}` table into the
`(render, is_complete)` pair the visualization registry expects. The helpers
below derive every learner-facing option and every answer key from a REAL
evaluated `FlowProgram` - a stage never authors a value, an edge or a schedule.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import streamlit as st

from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction import cc_arc8_profile as prof
from components.compiler_construction import cc_arc8_queries as Q
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_scope_flow_model as sf
from components.compiler_construction import cc_arc8_ui as ui


@dataclass
class Ctx:
    inst: str
    config: dict[str, Any]
    namespace: str

    def flow(self, program_id: str, ruleset: rm.RuleSet | None = None, draft: tuple = ()) -> prof.FlowProgram:
        return prof.analyze_flow(F.source_of(program_id), ruleset, draft)

    def header(self, icon: str, title: str, blurb: str = "") -> None:
        st.markdown(f"#### {icon} {title}")
        if blurb:
            st.markdown(blurb)

    def complete_if(self, condition: bool, text: str) -> None:
        if condition:
            ui.mark_done(self.inst, self.namespace)
        ui.done_caption(self.inst, self.namespace, text)

    @property
    def shared(self) -> dict[str, Any]:
        return ui.state(f"{self.inst.rsplit('_', 1)[0]}_shared")

    def key(self, *parts: str) -> str:
        return ui.ns_key(self.inst, *parts)


def component(namespace: str, modes: dict[str, Callable[[Ctx], None]]):
    def render(config: dict[str, Any] | None = None) -> None:
        config = config or {}
        fn = modes.get(config.get("mode"))
        if fn is None:
            st.error(f"Unknown {namespace} mode: '{config.get('mode')}'")
            return
        fn(Ctx(ui.instance_of(config), config, namespace))

    def is_complete(instance_id: str) -> bool:
        return ui.is_done(instance_id, namespace)

    render.modes = modes  # type: ignore[attr-defined]
    return render, is_complete


# ---------------------------------------------------------------------------
# option / label helpers
# ---------------------------------------------------------------------------

TYPE_OPTIONS = ("int", "bool", "UNKNOWN (unresolved)")
CHECK_OPTIONS = ("VALID", "INVALID", "UNKNOWN")
DIRECTION_OPTIONS = ("inherited", "synthesized", "intrinsic")


def tv(v: Any) -> str:
    return "UNKNOWN (unresolved)" if v == am.UNKNOWN else str(v)


def iid(node_id: str, attr: str) -> str:
    return am.instance_id(node_id, attr)


def nodes_of(flow: prof.FlowProgram, *kinds: str) -> list[am.FlowNode]:
    return [n for n in flow.tree.walk() if n.kind in kinds]


def node_text(flow: prof.FlowProgram, node_id: str, limit: int = 34) -> str:
    t = flow.tree.text(node_id).replace("\n", " ")
    return t if len(t) <= limit else t[: limit - 1] + "…"


def val_type(flow: prof.FlowProgram, instance: str) -> str:
    return tv(flow.value(instance))


def env_text(flow: prof.FlowProgram, instance: str) -> str:
    v = flow.value(instance)
    return " | ".join(sf.env_lines(v)) if isinstance(v, sf.Env) else "(no value)"


def env_options(flow: prof.FlowProgram, instances: list[str]) -> tuple[str, ...]:
    seen: list[str] = []
    for i in instances:
        t = env_text(flow, i)
        if t not in seen:
            seen.append(t)
    if "FS:global {}" not in seen:
        seen.append("FS:global {}")
    return tuple(sorted(seen))


def instance_items_by_attr(flow: prof.FlowProgram, attr: str) -> list[str]:
    return [i for i, a in flow.graph.instances.items() if a.attr == attr]


def symbol_text(v: Any) -> str:
    return v.label() if hasattr(v, "label") else str(v)


def edge_universe(flow: prof.FlowProgram, instances: list[str]) -> list[str]:
    return [i for i in flow.graph.instances if i in set(instances)]


def expected_edges(flow: prof.FlowProgram, instances: list[str]) -> frozenset[tuple[str, str]]:
    return frozenset(p for p in flow.graph.edge_pairs() if p[0] in set(instances) and p[1] in set(instances))


def cone(flow: prof.FlowProgram, target: str, depth: int | None = None) -> list[str]:
    """`target` plus everything it transitively depends on, in default schedule order."""
    need = {target} | set(flow.graph.ancestors(target))
    return [i for i in flow.result.order if i in need]


def first_node(flow: prof.FlowProgram, kind: str, pred: Callable[[am.FlowNode], bool] | None = None) -> am.FlowNode:
    return next(n for n in flow.tree.walk() if n.kind == kind and (pred is None or pred(n)))


def direction_items(attrs: list[str], principle: str) -> list[ui.Item]:
    return [ui.Item(f"`{a}` is:", DIRECTION_OPTIONS, am.CATALOG.direction(a), principle) for a in attrs]


def type_pitems(flow: prof.FlowProgram, instances: list[str]) -> list[ui.PItem]:
    return [ui.PItem(f"`{ui.label_of(flow, i)}` will be:", TYPE_OPTIONS, val_type(flow, i)) for i in instances]


def relation_label(flow: prof.FlowProgram, s: str, t: str) -> str:
    return {"child -> parent (synthesized)": "child → parent (synthesized)", "parent -> child (inherited)": "parent → child (inherited)",
            "left sibling -> right sibling": "left sibling → right sibling", "same node": "within one node", "distant": "distant node"}[Q.relation(flow, s, t)]


FLOW_OPTIONS = ("child → parent (synthesized)", "parent → child (inherited)", "left sibling → right sibling", "within one node")


def numeric_options(*values: int) -> tuple[str, ...]:
    """Distinct numeric answer options around the given values (never fewer than four)."""
    s = {int(v) for v in values}
    base = max(s) if s else 1
    k = 0
    while len(s) < 4:
        k += 1
        s.add(max(0, base - k) if (base - k) not in s else base + k)
        if len(s) < 4:
            s.add(base + k)
    return tuple(str(v) for v in sorted(s))


# ---------------------------------------------------------------------------
# rule_selection_task: compose a rule set from the pool; judged by the real engine
# ---------------------------------------------------------------------------

from components.compiler_construction import cc_arc8_attribution_class_model as cls  # noqa: E402


def selected_ruleset(ids) -> rm.RuleSet:
    """The learner's chosen rules (reference rules AND alternative definitions), in a stable order."""
    by_id = F.all_rules_by_id()
    want = set(ids)
    return rm.RuleSet(tuple(r for r in by_id.values() if r.rule_id in want))


def judge_selection(source: str, ids, target_attrs: tuple[str, ...], need_s: bool = False, need_l: bool = False, exact_graph: bool = False) -> tuple[bool, list[str]]:
    """Accept ANY selection whose rule set (a) evaluates every `target_attrs` instance of `source` to the
    canonical value and (b) satisfies the requested S / L class. Never compares against one stored list."""
    msgs: list[str] = []
    if not ids:
        return False, ["Select at least one rule."]
    rs = selected_ruleset(ids)
    canon = prof.analyze_flow(source)
    dups = [p for p in rm.validate_ruleset(rs) if p.code == "DUPLICATE_TARGET"]
    if dups:
        return False, [f"{len(dups)} attribute(s) are defined by TWO rules in your set: a rule set gives each attribute exactly one definition. Read the equations and keep the one that is right."]
    flow = prof.analyze_flow(source, rs)
    if not flow.analyzed:
        return False, ["This combination of rules cannot be instantiated on the program (the rule set is not well-formed)."]
    want = [i for i, a in canon.graph.instances.items() if a.attr in target_attrs]
    absent = [i for i in want if i not in flow.graph.instances]
    if absent:
        msgs.append(f"{len(absent)} required attribute instance(s) have no defining rule in your set.")
    bad = [i for i in want if i in flow.graph.instances and (flow.result.status.get(i) != ev.EVALUATED
           or ev.value_text(flow.result.values.get(i)) != ev.value_text(canon.result.values.get(i)))]
    if bad:
        msgs.append(f"{len(bad)} required instance(s) could not be evaluated, or evaluate to the wrong value - some input they need is missing or wrong.")
    if exact_graph:
        if set(flow.graph.instances) != set(canon.graph.instances):
            msgs.append(f"Your rules instantiate {len(flow.graph.instances)} attribute instances; the program needs {len(canon.graph.instances)}.")
        elif flow.graph.edge_pairs() != canon.graph.edge_pairs():
            msgs.append(f"Your rules give {len(flow.graph.edge_pairs())} dependency edges; the program's dependency graph has {len(canon.graph.edge_pairs())} - some dependency is missing or invented.")
    c = cls.classify(rs)
    if need_s and not c.s_attributed:
        msgs.append("The set is not S-attributed: at least one rule defines an inherited attribute.")
    if need_l and not c.l_attributed:
        msgs.append("The set is not L-attributed: a rule reads information from a sibling to its right or from a synthesized parent attribute.")
    return not msgs, msgs


def rule_selection_task(inst: str, name: str, source: str, pool: list[str], target_attrs: tuple[str, ...], *, need_s: bool = False, need_l: bool = False, exact_graph: bool = False) -> bool:
    s = ui.state(inst).setdefault(name, {"verdict": None, "solved": False, "chosen": None, "fails": 0, "last_failed": None})
    labels = {rid: f"{rid}:  {F.all_rules_by_id()[rid].equation()}" for rid in pool}
    picked = st.multiselect("Choose the rules of your attribution", [labels[r] for r in pool], key=ui.ns_key(inst, name, "sel"))
    ids = [r for r in pool if labels[r] in picked]
    v = s["verdict"]
    if v is not None and v["chosen"] == tuple(ids):
        if s.get("fails", 0) <= ui.DETAIL_ATTEMPTS:
            for m in v["messages"]:
                st.caption(f"[sel:✗] {m}")
        elif v["messages"]:
            st.caption("[sel:✗] Not yet correct. Detailed feedback is shown only for the first three attempts - from here, read each equation and decide which rules belong rather than toggling rules one at a time.")
        if v["ok"]:
            st.caption("[sel:✓] Your rule set evaluates every required instance to the correct value" + (" and is S-attributed." if need_s else "."))
    if st.button("Check my attribution (runs the engine)", key=ui.ns_key(inst, name, "check")):
        if not ids:
            st.warning("Select at least one rule.")
        else:
            ok, msgs = judge_selection(source, ids, target_attrs, need_s, need_l, exact_graph)
            s["verdict"] = {"ok": ok, "messages": msgs, "chosen": tuple(ids)}
            s["solved"] = s["solved"] or ok
            if not ok and tuple(sorted(ids)) != s.get("last_failed"):
                s["fails"] = s.get("fails", 0) + 1
                s["last_failed"] = tuple(sorted(ids))
            st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------
# cycle_creation_task: deliberately add a dependency edge and watch the engine react
# ---------------------------------------------------------------------------


def cycle_creation_task(inst: str, name: str, source: str, candidates: list[tuple[str, str]]) -> bool:
    """The learner ADDS dependency edges (from a menu) to a copy of the real graph. The engine re-runs after each edit.
    Solved once the engine reports a dependency cycle - never because a particular edge was named."""
    s = ui.state(inst).setdefault(name, {"ops": [], "log": [], "solved": False})
    labels = [f"{a} → {b}" for a, b in candidates]
    choice = st.selectbox("Add ONE dependency edge", labels, index=None, key=ui.ns_key(inst, name, "cyc_edit", str(len(s["ops"]))), placeholder="Choose an edge to add...")
    if st.button("Add the edge and re-run the engine", key=ui.ns_key(inst, name, "cyc_apply")):
        if choice is None:
            st.warning("Choose an edge first.")
        else:
            a, b = candidates[labels.index(choice)]
            s["ops"].append(("add", a, b))
            flow = prof.analyze_flow(source, draft=tuple(s["ops"]))
            n = len(flow.result.cycles) if flow.analyzed else 0
            s["log"].append({"label": choice, "cycles": n, "complete": bool(flow.analyzed and flow.result.complete)})
            s["solved"] = s["solved"] or n > 0
            st.rerun()
    if s["ops"] and st.button("Undo the last edge", key=ui.ns_key(inst, name, "cyc_undo")):
        s["ops"].pop()
        s["log"].pop()
        s["solved"] = any(r["cycles"] > 0 for r in s["log"])
        st.rerun()
    for i, rec in enumerate(s["log"], 1):
        st.caption(f"[cyc{i}:{'CYCLE' if rec['cycles'] else 'none'}] added {rec['label']} - cycles reported: {rec['cycles']}; evaluation complete: {rec['complete']}")
    return bool(s["solved"])


# ---------------------------------------------------------------------------
# Forge incident filing (canonical Incident Log, idempotent by key)
# ---------------------------------------------------------------------------

INCIDENT_LABEL = "File the incident report in the Compiler Forge"


def incident_filer(ctx: Ctx, key: str, title: str, *, category: str, assumption: str, evidence: str, diagnosis: str, takeaway: str, details: dict | None = None) -> None:
    """Optional, after the stage's task is solved: file ONE keyed incident (never duplicates; never gates completion)."""
    from components.compiler_construction import cc_forge_state as forge
    if st.button(INCIDENT_LABEL, key=ctx.key("incident")):
        forge.record_incident_keyed(key, title, initial_assumption=assumption, observed_evidence=evidence, diagnosis=diagnosis, learning_takeaway=takeaway,
                                    details={"category": category, **(details or {})})
        ui.state(ctx.inst)["incident_filed"] = True
    if ui.state(ctx.inst).get("incident_filed") or forge.incident_id_for_key(key) is not None:
        st.caption(f"✓ Incident filed ({category}) - it is in the canonical Incident Log.")


def explore(ctx: Ctx, title: str, fn, *args, **kwargs) -> None:
    """Show one of the signature visuals as an optional, NON-gating exploration once a stage is solved."""
    if ui.is_done(ctx.inst, ctx.namespace):
        with st.expander(f"🔭 Explore: {title}"):
            fn(ctx.inst, *args, **kwargs)


def changed_rules(broken: rm.RuleSet) -> tuple[str, ...]:
    """Ids of the rules in `broken` that differ from the reference attribution (the ones a learner must diagnose)."""
    return tuple(r.rule_id for r in broken.rules if rm.FORGELANG_RULES.by_id(r.rule_id) != r)


ENV_FAMILY = ("R_PROG_BODY_ENV", "R_PROG_ENV_OUT", "R_LIST_FIRST_ENV", "R_LIST_NEXT_ENV", "R_LIST_ENV_OUT", "R_DECL_ENV_OUT", "R_BLOCK_BODY_ENV", "R_BLOCK_ENV_OUT", "R_PRINT_ENV_OUT", "R_ASSIGN_ENV_OUT")
