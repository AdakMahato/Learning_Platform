"""Mission 8.8 "The Information-Flow Review" (Arc 8 capstone).

The learner reconstructs the machinery that derives the semantic facts of an unfamiliar, syntactically
valid ForgeLang V1 program, runs it, compares it with Arc 7, breaks and repairs it, and files the result.

Stage modes (config["mode"]):

    briefing            8.8.1    attribute_inventory  8.8.2    direction_classes  8.8.3
    environment_flow    8.8.4    binding_flow         8.8.5    type_flow          8.8.6
    dependency_graph    8.8.7    evaluation_schedule  8.8.8    run_engine         8.8.9
    compare_arc7        8.8.10   break_and_repair     8.8.11   final_blueprint    8.8.12

Design note: the full 75-instance / 80-edge graph is not hand-drawn edge by edge. Stages 8.8.4-8.8.6 draw its
environment, binding and type families with the edge builder; stage 8.8.7 constructs the WHOLE graph by composing
the rule set that instantiates it, judged by the real engine against the canonical values.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_attribute_visuals as V
from components.compiler_construction import cc_arc8_attribution_class_model as ac
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction import cc_arc8_mission_kit as mk
from components.compiler_construction import cc_arc8_profile as prof
from components.compiler_construction import cc_arc8_repair_model as rp
from components.compiler_construction import cc_arc8_queries as Q
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_semantic_crosscheck as xc
from components.compiler_construction import cc_arc8_ui as ui
from components.compiler_construction import cc_forge_state as forge

NAMESPACE = "cc_arc8_m8"
FIXTURE = "capstone"
ALL_ATTRS = ("env_in", "env_out", "inner_env", "symbol", "expected_type", "type", "check", "scope")
_DERIVED = tuple(a.name for a in am.ATTRIBUTES if a.direction != "intrinsic")
ENV_FOCUS = ["R_LIST_NEXT_ENV", "R_LIST_FIRST_ENV", "R_LIST_ENV_OUT", "R_DECL_ENV_OUT", "R_PROG_BODY_ENV"]


def _flow():
    return prof.analyze_flow(F.CAPSTONE)


def _mission_prefix(ctx: mk.Ctx) -> str:
    return ctx.inst.rsplit("_", 1)[0]


def _stage_inst(ctx: mk.Ctx, k: int) -> str:
    return f"{_mission_prefix(ctx)}_{k - 1}"


def _show(flow) -> None:
    ui.show_source(flow.source, "CAPSTONE PROGRAM")


def briefing(ctx: mk.Ctx) -> None:
    ctx.header("📋", "Review Briefing", "The semantic analyzer knows the facts. Your task is to reconstruct the machinery that derives them.")
    flow = _flow()
    _show(flow)
    ui.forge_status_panel()
    items = [
        ui.Item("In this review you will reconstruct:", ("the facts only", "the machinery that derives the facts: attributes, rules, dependencies, a schedule", "a new parser"),
                "the machinery that derives the facts: attributes, rules, dependencies, a schedule", "The facts already exist (Arc 7 computed them). This arc is about HOW they are derived."),
        ui.Item("Your reconstruction is checked against:", ("a stored answer", "the engine's results and Arc 7's independent facts"), "the engine's results and Arc 7's independent facts",
                "Every stage is judged by re-running the real engine, so any valid construction is accepted."),
    ]
    solved = ui.choice_task(ctx.inst, "brief", items, check_label="Begin the review")
    ctx.complete_if(solved, "Briefing acknowledged.")


def attribute_inventory(ctx: mk.Ctx) -> None:
    ctx.header("📚", "Attribute Inventory", "Which derived attributes does this program's information-flow system need?")
    flow = _flow()
    _show(flow)
    need = tuple(sorted({a.attr for a in flow.graph.instances.values()}))
    items = [ui.Item("Select every derived attribute that has instances in this program:", _DERIVED, need, "Walk the tree: each kind of node forces the attributes its rules define.", multi=True)]
    solved = ui.choice_task(ctx.inst, "inv", items)
    ctx.complete_if(solved, "Inventoried the program's attributes.")


def direction_classes(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Direction Classification", "Classify each attribute of the inventory.")
    items = [ui.Item("Select every INHERITED attribute (its value is handed to the node by its context):", _DERIVED, tuple(sorted(n for n in _DERIVED if am.CATALOG.direction(n) == "inherited")),
                     "An inherited attribute is supplied by the parent or a left sibling; ask of each attribute who provides its value.", multi=True),
             ui.Item("Select every SYNTHESIZED attribute (the node concludes its value itself):", _DERIVED, tuple(sorted(n for n in _DERIVED if am.CATALOG.direction(n) == "synthesized")),
                     "A synthesized attribute is computed by the node from its own children or attributes; every derived attribute is one or the other.", multi=True)]
    solved = ui.choice_task(ctx.inst, "dir", items)
    ctx.complete_if(solved, "Classified every attribute as inherited or synthesized.")


def environment_flow(ctx: mk.Ctx) -> None:
    ctx.header("🌍", "Environment Flow", "Build the environment dependencies from the program root through the first declaration and into the block's first declaration.")
    flow = _flow()
    _show(flow)
    decls = [n for n in flow.tree.walk() if n.kind == "Declaration"]
    blk = mk.first_node(flow, "Block")
    d1, d2 = decls[0], next(d for d in decls if d.node_id > blk.node_id)
    universe = [mk.iid("N0", "env_in"), mk.iid("N0.body", "env_in"), mk.iid(d1.node_id, "env_in"), mk.iid(d1.node_id, "symbol"), mk.iid(d1.node_id, "env_out"),
                mk.iid(blk.node_id, "env_in"), mk.iid(blk.node_id + ".body", "env_in"), mk.iid(d2.node_id, "env_in"), mk.iid(d2.node_id, "symbol"), mk.iid(d2.node_id, "env_out")]
    universe = [u for u in universe if u in flow.graph.instances]
    solved = ui.edge_builder_task(ctx.inst, "env", flow, universe, mk.expected_edges(flow, universe))
    ctx.complete_if(solved, "Built the environment flow.")


def binding_flow(ctx: mk.Ctx) -> None:
    ctx.header("🔎", "Binding Flow", "Build the lookup dependencies of the two names in `print(total + bonus);`.")
    flow = _flow()
    prt = [n for n in flow.tree.walk() if n.kind == "Print"][0]
    b = next(c for _, c in prt.children)
    ids = [c for _, c in b.children]
    universe = [mk.iid(i.node_id, a) for i in ids for a in ("env_in", "symbol", "type")]
    solved = ui.edge_builder_task(ctx.inst, "bind", flow, universe, mk.expected_edges(flow, universe))
    ctx.complete_if(solved, "Built the binding flow.")


def type_flow(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "Type Flow", "Build the `type` dependencies of the condition `ready && bonus < total`.")
    flow = _flow()
    ifn = mk.first_node(flow, "If")
    cond = next(c for r, c in ifn.children if r == "condition")

    def sub(n):
        yield n
        for _, c in n.children:
            yield from sub(c)

    universe = [mk.iid(n.node_id, "type") for n in sub(cond)]
    solved = ui.edge_builder_task(ctx.inst, "type", flow, universe, mk.expected_edges(flow, universe))
    ctx.complete_if(solved, "Built the type flow.")


def dependency_graph(ctx: mk.Ctx) -> None:
    ctx.header("🕸️", "Dependency Graph", "Construct the WHOLE graph. The rules instantiate it, so you assemble the rule set: it must give every attribute instance of the program its correct value, and it must be L-attributed.")
    flow = _flow()
    pool = [r.rule_id for r in rm.FORGELANG_RULES.rules] + list(F.DECOY_RULES)
    solved = mk.rule_selection_task(ctx.inst, "graph", flow.source, pool, ALL_ATTRS, need_l=True, exact_graph=True)
    if solved:
        ids = ui.state(ctx.inst)["graph"]["verdict"]["chosen"]
        mine = prof.analyze_flow(flow.source, mk.selected_ruleset(ids))
        st.caption(f"Your rule set instantiates {len(mine.graph.instances)} attribute instances and {len(mine.graph.edges)} dependency edges - "
                   f"the same {len(flow.graph.instances)} / {len(flow.graph.edges)} as the reference attribution.")
    ctx.complete_if(solved, "Constructed the program's complete dependency graph through its rule set.")


def evaluation_schedule(ctx: mk.Ctx) -> None:
    ctx.header("🔢", "Evaluation Schedule", "Schedule everything needed to know the type of `total` in the condition. Any valid topological order is accepted - there are very many.")
    flow = _flow()
    cond_ids = [n for n in flow.tree.walk() if n.kind == "Identifier"]
    target = mk.iid(cond_ids[2].node_id, "type")
    universe = mk.cone(flow, target)
    solved = ui.order_task(ctx.inst, "order", flow, universe)
    ctx.complete_if(solved, "Submitted a valid evaluation schedule.")


def run_engine(ctx: mk.Ctx) -> None:
    ctx.header("▶️", "Run the Attribute Engine", "Predict, commit, then let the real engine evaluate all instances.")
    flow = _flow()
    ifn = mk.first_node(flow, "If")
    cond = next(c for r, c in ifn.children if r == "condition")
    lt = cond.children[-1][1]
    prt = [n for n in flow.tree.walk() if n.kind == "Print"][0]
    bn = prt.children[0][1]
    ids = [mk.iid(cond.node_id, "type"), mk.iid(lt.node_id, "type"), mk.iid(bn.node_id, "type")]
    items = mk.type_pitems(flow, ids) + [ui.PItem(f"`{mk.iid(ifn.node_id, 'check')}` will be:", mk.CHECK_OPTIONS, ev.value_text(flow.value(mk.iid(ifn.node_id, "check")))),
                                          ui.PItem("Instances left BLOCKED:", mk.numeric_options(0, 1, 2, 3), str(len(flow.result.by_status(ev.BLOCKED))))]
    solved = ui.prediction_task(ctx.inst, "run", items, reveal=lambda: st.code("\n".join(Q.tree_lines(flow)), language=None))
    ctx.complete_if(solved, "Ran the attribute engine on the capstone program.")
    mk.explore(ctx, "the information-flow map", V.information_flow_map, flow)


def compare_arc7(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Compare with Arc 7", "Arc 8 derived its facts on its own. Arc 7's analyzer is only an independent oracle. Compare the normalized facts.")
    flow = _flow()
    res = xc.cross_check(flow.source, flow)
    broken = prof.analyze_flow(flow.source, F.broken_env_skips_left())
    broken_status = prof.semantic_status(broken)
    st.caption(f"Compared {res.compared} normalized facts (scopes, declarations, bindings, types, operator checks, statement checks, status).")
    items = [
        ui.Item("Do Arc 8's derived facts agree with Arc 7's?", ("Yes - no differences", "No - there are differences"), "Yes - no differences" if res.passed else "No - there are differences",
                "Agreement means every compared fact is identical for every AST node."),
        ui.Item("Did Arc 8 read Arc 7's semantic result to derive its own facts?", ("Yes", "No - only to compare afterwards"), "No - only to compare afterwards",
                "If the engine copied the oracle, agreement would prove nothing."),
        ui.Item("With a damaged rule set (statements no longer receive earlier declarations), Arc 8 would report the capstone program as:", (prof.SEM_CLEAN, prof.SEM_ERRORS, prof.SEM_INCOMPLETE), broken_status,
                "Names declared earlier can no longer be found, so uses become unresolved. Decide what a program with unresolved names is, and whether evaluation itself still completes."),
        ui.Item("A difference from Arc 7 most likely means:", ("Arc 7 is wrong", "a defect in the attribution rules being tested"), "a defect in the attribution rules being tested",
                "Arc 7 is the frozen oracle; disagreement is evidence against the rules under test."),
    ]
    solved = ui.choice_task(ctx.inst, "cmp", items)
    ctx.complete_if(solved, "Compared normalized facts with Arc 7.")


def break_and_repair(ctx: mk.Ctx) -> None:
    ctx.header("🛠️", "Break and Repair", "The rule set you were given has a defect. Run it, read the evidence (differences from Arc 7), and repair it with rule edits. The engine re-runs after every edit.")
    flow = _flow()
    _show(flow)
    broken = F.broken_env_skips_left()
    solved, _ = ui.rule_repair_task(ctx.inst, "fix", flow.source, broken, ENV_FOCUS, faulty=mk.changed_rules(broken), diag_options=mk.ENV_FAMILY)
    ctx.complete_if(solved, "Repaired the damaged rule set; the re-run agrees with Arc 7.")
    if solved:
        mk.incident_filer(ctx, "cc8_flow_semantic_mismatch", "Flow Semantic Mismatch", category="FLOW_SEMANTIC_MISMATCH",
                          assumption="If the attribution evaluates without errors, the facts it derives must be right.",
                          evidence="The damaged rule set evaluated completely, but its bindings, types and statement checks disagreed with Arc 7's independent facts.",
                          diagnosis="Each statement was handed its left sibling's INPUT environment, so declarations never reached later statements.",
                          takeaway="Compare derived facts with an independent oracle after every change; repair the rule, re-run, and only then trust the result.")


def _evidence(ctx: mk.Ctx) -> dict:
    mid_states = {k: ui.is_done(_stage_inst(ctx, k), NAMESPACE) for k in range(1, 12)}
    ruleset_state = ui.state(_stage_inst(ctx, 7)).get("graph", {})
    repair = ui.state(_stage_inst(ctx, 11)).get("fix", {})
    chosen = (ruleset_state.get("verdict") or {}).get("chosen")
    versions = repair.get("versions", [])
    detail = {}
    if len(versions) >= 2:
        first, last = versions[0], versions[-1]
        changed = [r.rule_id for r in last.rules if first.by_id(r.rule_id) != r]
        b0, a0 = rp.verify_rule_repair(F.CAPSTONE, first), rp.verify_rule_repair(F.CAPSTONE, last)
        detail = {"changed": changed, "original": [first.by_id(i).equation() for i in changed], "repaired": [last.by_id(i).equation() for i in changed],
                  "before": {"diffs": b0.diffs, "blocked": b0.blocked, "cycles": b0.cycles, "verified": b0.verified},
                  "after": {"diffs": a0.diffs, "blocked": a0.blocked, "cycles": a0.cycles, "verified": a0.verified}}
    return {"stages": mid_states, "rule_ids": list(chosen) if chosen else None, "repair_log": repair.get("log", []), "repair_solved": bool(repair.get("solved")),
            "repair_steps": max(0, len(versions) - 1), "repair_detail": detail}


def final_blueprint(ctx: mk.Ctx) -> None:
    ctx.header("📐", "Final Information-Flow Blueprint", "Assemble the review: attribute catalog, rule set, dependency graph, schedule, evaluated values, repair evidence and Arc 7 compatibility.")
    flow = _flow()
    ev8 = _evidence(ctx)
    missing = [k for k, ok in ev8["stages"].items() if not ok]
    if missing:
        st.info(f"Complete stages {', '.join(f'8.8.{k}' for k in missing)} first - the blueprint is built from your own work in them.")
        return
    res = xc.cross_check(flow.source, flow)
    ruleset = mk.selected_ruleset(ev8["rule_ids"]) if ev8["rule_ids"] else rm.FORGELANG_RULES
    mine = prof.analyze_flow(flow.source, ruleset)
    fp = ruleset.fingerprint(am.CATALOG.version)
    st.markdown("**Blueprint contents (from your work)**")
    st.code("\n".join([
        f"Attribute catalog : {', '.join(_DERIVED)}",
        f"Rule set          : {len(ruleset.rules)} rules, fingerprint {fp}",
        f"Dependency graph  : {len(mine.graph.instances)} instances, {len(mine.graph.edges)} edges",
        f"Evaluation        : complete={mine.result.complete}, cycles={len(mine.result.cycles)}",
        f"Repair evidence   : {ev8['repair_steps']} edit(s), verified={ev8['repair_solved']}",
        *[f"  rule {cid}: {o}  ->  {r}" for cid, o, r in zip(ev8["repair_detail"].get("changed", []), ev8["repair_detail"].get("original", []), ev8["repair_detail"].get("repaired", []))],
        *([f"  before: {ev8['repair_detail']['before']}", f"  after : {ev8['repair_detail']['after']}"] if ev8["repair_detail"] else []),
        f"Arc 7 compatibility: {'agrees' if res.passed else 'DISAGREES'} on {res.compared} facts",
    ]), language=None)
    cls_label = ac.classify(ruleset).label
    items = [
        ui.Item("Dependency instances in the blueprint:", mk.numeric_options(len(mine.graph.instances)), str(len(mine.graph.instances)), "Read the blueprint above."),
        ui.Item("Dependency edges in the blueprint:", mk.numeric_options(len(mine.graph.edges)), str(len(mine.graph.edges)), "Read the blueprint above."),
        ui.Item("The rule set's attribution class:", ("S-attributed", "L-attributed, not S-attributed", "not L-attributed"),
                "S-attributed" if cls_label.startswith("S-") else ("L-attributed, not S-attributed" if cls_label.startswith("L-") else "not L-attributed"),
                "The rule set defines inherited attributes (context flowing down and along), so it cannot be S-attributed; its inherited rules obey the L discipline."),
        ui.Item("Arc 7 compatibility result:", ("agrees", "disagrees"), "agrees" if res.passed else "disagrees", "Read the blueprint above."),
    ]
    solved = ui.choice_task(ctx.inst, "final", items, check_label="Submit the final blueprint")
    if solved:
        if st.button("File the information-flow review in the Compiler Forge", key=ctx.key("file")):
            forge.set_attribute_flow_language(prof.LANGUAGE_VERSION)
            forge.set_attribute_catalog([[a.name, a.direction] for a in am.ATTRIBUTES if a.direction != "intrinsic"])
            forge.add_verified_rule_set(fp, len(ruleset.rules), cls_label)
            forge.set_attribute_flow_labels(supported_profile="L-attributed", evaluation_strategy="topological order (Kahn) over attribute instances")
            summary = prof.compact_summary(mine) | {"case_id": FIXTURE, "repair_steps": ev8["repair_steps"], "repair_verified": ev8["repair_solved"], "repair_rules": ev8["repair_detail"].get("changed", []),
                                                    "repair_before": ev8["repair_detail"].get("before"), "repair_after": ev8["repair_detail"].get("after"), "crosscheck": "agrees" if res.passed else "disagrees"}
            forge.add_verified_blueprint("capstone_information_flow", flow.source, summary)
            forge.set_last_verified_program({"case_id": FIXTURE, "source_fingerprint": prof.inv.source_fingerprint(flow.source), "rules_fingerprint": fp,
                                             "crosscheck": "agrees" if res.passed else "disagrees", "learner_verified": bool(ev8["repair_solved"])})
            forge.set_last_flow_summary({"instances": len(mine.graph.instances), "edges": len(mine.graph.edges), "cycles": len(mine.result.cycles), "complete": mine.result.complete})
            forge.record_incident_keyed(
                "cc8_capstone_review", "Information-Flow Review",
                initial_assumption="The analyzer's facts are all there is to know; how they are derived does not matter.",
                observed_evidence=f"{len(mine.graph.instances)} attribute instances and {len(mine.graph.edges)} dependency edges evaluated to completion; Arc 7 comparison {'agrees' if res.passed else 'disagrees'}.",
                diagnosis="The facts come from rules over attribute instances: inherited context flows down and along, synthesized facts flow up, and a schedule respecting dependencies evaluates them.",
                learning_takeaway="Derive facts declaratively, evaluate in any valid dependency order, compare with an independent oracle, and repair by editing rules and re-running.",
                details={"category": "CAPSTONE_REVIEW", "case_id": FIXTURE, "rules_fingerprint": fp, "learner_verified": bool(ev8["repair_solved"])})
            forge.set_attribute_flow_status("information_flow_ready")
            forge.set_arc_status("Arc 8 complete")
            ui.state(ctx.inst)["filed"] = True
        if ui.state(ctx.inst).get("filed"):
            if not ev8["repair_solved"]:
                st.warning("Filed as NOT learner-verified: return to 8.8.11 and repair the rule set yourself.")
            ui.forge_status_panel()
            ui.mark_done(ctx.inst, NAMESPACE)
    ui.done_caption(ctx.inst, NAMESPACE, "Filed the information-flow review: blueprint, verified rule set and a canonical incident are now in the Compiler Forge.")


MODES = {
    "briefing": briefing, "attribute_inventory": attribute_inventory, "direction_classes": direction_classes, "environment_flow": environment_flow,
    "binding_flow": binding_flow, "type_flow": type_flow, "dependency_graph": dependency_graph, "evaluation_schedule": evaluation_schedule,
    "run_engine": run_engine, "compare_arc7": compare_arc7, "break_and_repair": break_and_repair, "final_blueprint": final_blueprint,
}
render, is_complete = mk.component(NAMESPACE, MODES)
