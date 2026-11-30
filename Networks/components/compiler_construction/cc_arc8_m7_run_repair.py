"""Mission 8.7 "Run and Repair the Flow": evaluation, scheduling, blocking, cycles, staleness.

Stage modes (config["mode"]):

    build_queue       8.7.1    first_ready        8.7.2    valid_order      8.7.3
    execute_schedule  8.7.4    inspect_trace      8.7.5    blocked          8.7.6
    diagnose_missing  8.7.7    create_cycle       8.7.8    inspect_cycle    8.7.9
    repair_cycle      8.7.10   trigger_staleness  8.7.11   engine_challenge 8.7.12

Every repair re-runs the real engine; success is decided from the result, never from a chosen string.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc8_attribute_visuals as V
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction import cc_arc8_mission_kit as mk
from components.compiler_construction import cc_arc8_repair_model as rp
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_ui as ui

NAMESPACE = "cc_arc8_m7"

CYCLE_SOURCE = "int x = 3;\nbool y = 4;\nprint(x);"
ENV_FOCUS = ["R_LIST_NEXT_ENV", "R_LIST_FIRST_ENV", "R_LIST_ENV_OUT", "R_DECL_ENV_OUT", "R_PROG_BODY_ENV"]


def build_queue(ctx: mk.Ctx) -> None:
    flow = ctx.flow("plus")
    done4 = list(flow.result.order[:4])
    ctx.header("📋", "Build the Evaluation Queue", "Suppose exactly these 4 instances of `print(3 + 4);` have been evaluated: " + ", ".join(f"`{i}`" for i in done4)
               + ". Which instances are READY now, and which are still WAITING? (The answer depends only on this set, not on any particular schedule.)")
    q = ev.queue_state(flow.graph, flow.result, 4)
    opts = tuple(sorted(flow.graph.instances))
    items = [
        ui.Item(f"With {', '.join(f'`{i}`' for i in done4)} evaluated, which instances are READY (every dependency already evaluated)?", opts, tuple(sorted(q["READY"])), "Ready = not yet evaluated, and every input already is.", multi=True),
        ui.Item(f"With {', '.join(f'`{i}`' for i in done4)} evaluated, which instances are still WAITING (some dependency not evaluated yet)?", opts, tuple(sorted(q["WAITING"])), "Waiting = at least one input still pending.", multi=True),
    ]
    solved = ui.choice_task(ctx.inst, "queue", items)
    ctx.complete_if(solved, "Partitioned the instances into evaluated, ready and waiting.")
    mk.explore(ctx, "the evaluation queue", V.evaluation_queue, flow)


def first_ready(ctx: mk.Ctx) -> None:
    ctx.header("🥇", "Find the First Ready Attribute", "Before anything has run, which instances of `int x = 3; print(x);` can already be evaluated?")
    flow = ctx.flow("decl_print")
    ready = tuple(sorted(ev.ready_now(flow.graph, frozenset())))
    items = [ui.Item("READY at the very start:", tuple(sorted(flow.graph.instances)), ready,
                     "An instance is ready at the start only if it depends on NOTHING: its rule reads only intrinsic facts, constants, or nothing from other instances.", multi=True)]
    solved = ui.choice_task(ctx.inst, "first", items)
    ctx.complete_if(solved, "Found every instance that can start immediately.")


def valid_order(ctx: mk.Ctx) -> None:
    ctx.header("🔢", "Produce a Valid Topological Order", "Schedule the instances `print(x)` needs for its type. ANY order in which every dependency comes first is correct.")
    flow = ctx.flow("decl_print")
    ident = mk.first_node(flow, "Identifier")
    universe = mk.cone(flow, mk.iid(ident.node_id, "type"))
    solved = ui.order_task(ctx.inst, "order", flow, universe)
    ctx.complete_if(solved, "Produced a valid topological order.")


def execute_schedule(ctx: mk.Ctx) -> None:
    ctx.header("▶️", "Execute the Schedule", "The engine runs the schedule. Predict three of the values it computes.")
    flow = ctx.flow("plus")
    b = mk.first_node(flow, "Binary")
    l = b.children[0][1]
    ids = [mk.iid(l.node_id, "type"), mk.iid(b.node_id, "type")]
    items = mk.type_pitems(flow, ids) + [ui.PItem(f"`{mk.iid(b.node_id, 'check')}` will be:", mk.CHECK_OPTIONS, ev.value_text(flow.value(mk.iid(b.node_id, "check"))))]
    solved = ui.prediction_task(ctx.inst, "run", items, reveal=lambda: st.code("\n".join(f"{e.index:>3} {e.kind:<9} {e.instance or ''}  {e.detail}" for e in flow.result.trace[:40]), language=None))
    ctx.complete_if(solved, "Predicted values, then watched the engine run.")


def inspect_trace(ctx: mk.Ctx) -> None:
    ctx.header("🔍", "Inspect the Evaluation Trace", "The trace records every event. Read it and answer from the evidence.")
    flow = ctx.flow("plus")
    tr = flow.result.trace
    st.code("\n".join(f"{e.index:>3} {e.kind:<9} {e.instance or ''}  {e.detail}" for e in tr[:50]), language=None)
    assigns = [e for e in tr if e.kind == ev.EV_ASSIGN]
    b = mk.first_node(flow, "Binary")
    t = mk.iid(b.node_id, "type")
    rule = flow.graph.rule_instances[t].rule_id
    anc = set(flow.graph.ancestors(t))
    decoys = [mk.iid(b.node_id, "check"), mk.iid(mk.first_node(flow, "Print").node_id, "check"), "N0.env_in"]
    opts = tuple(sorted(anc | set(decoys)))
    items = [
        ui.Item("How many values were ASSIGNED during the run?", mk.numeric_options(len(assigns)), str(len(assigns)), "Count the assignment events in the trace."),
        ui.Item(f"In ANY valid schedule, which instances must be assigned BEFORE `{t}`?", opts, tuple(sorted(anc & set(opts))),
                "Whatever order the scheduler picks, an instance can only be assigned after everything it depends on, directly or through others. The trace shows one schedule; the dependencies hold for all of them.", multi=True),
        ui.Item(f"Which rule computed `{t}`?", tuple(sorted({rule, "R_INT_TYPE", "R_PRINT_CHECK", "R_BIN_CHECK"})), rule, "Find the trace line that assigns this instance."),
    ]
    solved = ui.choice_task(ctx.inst, "trace", items)
    ctx.complete_if(solved, "Read an evaluation trace as evidence.")


def _break_edge(flow):
    b = mk.first_node(flow, "Binary")
    return mk.iid(b.children[-1][1].node_id, "type"), mk.iid(b.node_id, "type")


def blocked(ctx: mk.Ctx) -> None:
    ctx.header("⛔", "Blocked Attribute", "We break one dependency of `print(3 + 4);`. The engine runs the damaged graph. Predict the status of three instances.")
    flow0 = ctx.flow("plus")
    s, t = _break_edge(flow0)
    flow = ctx.flow("plus", draft=(("remove", s, t),))
    b = mk.first_node(flow0, "Binary")
    p = mk.first_node(flow0, "Print")
    ids = [t, mk.iid(b.node_id, "check"), mk.iid(p.node_id, "check")]
    opts = (ev.EVALUATED, ev.BLOCKED, ev.UNSET)
    items = [ui.PItem(f"`{i}` will be:", opts, flow.result.status[i]) for i in ids]
    st.caption(f"Broken dependency: `{s}` → `{t}` was removed from the graph.")
    solved = ui.prediction_task(ctx.inst, "blk", items, reveal=lambda: [st.caption(f"{i}: {flow.result.detail.get(i, 'evaluated normally')}") for i in ids])
    ctx.complete_if(solved, "Predicted which instances a broken dependency blocks.")


def diagnose_missing(ctx: mk.Ctx) -> None:
    ctx.header("🩺", "Diagnose the Missing Dependency", "A different damaged graph. From the engine's evidence, say what is blocked and which dependency is missing. Blocked is NOT cyclic.")
    flow0 = ctx.flow("decl_print")
    pr = mk.first_node(flow0, "Print")
    ident = mk.first_node(flow0, "Identifier")
    s, t = mk.iid(ident.node_id, "type"), mk.iid(pr.node_id, "check")
    flow = ctx.flow("decl_print", draft=(("remove", s, t),))
    blocked_ids = tuple(sorted(flow.result.by_status(ev.BLOCKED)))
    decoys = [i for i in flow0.graph.instances if i not in (s, t)]
    cands = tuple(sorted({f"{s} → {t}", f"{t} → {s}", f"{decoys[0]} → {t}", f"{s} → {decoys[-1]}"}))
    st.markdown(f"Engine: complete = `{flow.result.complete}`; cycles reported = `{len(flow.result.cycles)}`; blocked = `{len(blocked_ids)}`.")
    items = [
        ui.Item("Which instances are BLOCKED?", tuple(sorted(flow0.graph.instances)), blocked_ids, "Blocked = attempted, but an input was unavailable when needed.", multi=True),
        ui.Item("Is there a dependency cycle?", ("Yes", "No"), "Yes" if flow.result.cycles else "No", "A cycle is a closed loop of dependencies. A missing edge is an ABSENT dependency - the two are different failures."),
        ui.Item("Which dependency is missing?", cands, f"{s} → {t}", "Find what the blocked instance's rule reads that the graph does not connect to it."),
    ]
    solved = ui.choice_task(ctx.inst, "diag", items)
    ctx.complete_if(solved, "Diagnosed a blocked evaluation as a missing dependency, not a cycle.")
    if solved:
        mk.incident_filer(ctx, "cc8_missing_dependency", "Missing Dependency", category="MISSING_DEPENDENCY",
                          assumption="If every rule is written correctly, the evaluator will find the right order on its own.",
                          evidence=f"With the dependency {s} -> {t} absent from the graph, the engine could not use {s} as an input of {t}, so {t} and its dependents were blocked whatever the schedule; no cycle was reported.",
                          diagnosis="A dependency the rule needs was not in the graph, so the scheduler had no reason to evaluate its source first.",
                          takeaway="Blocked is not cyclic: a missing edge leaves an input unavailable, a cycle leaves a closed loop. Repair by adding the required dependency and re-running.")


def create_cycle(ctx: mk.Ctx) -> None:
    ctx.header("🔁", "Create a Cycle", "Deliberately break the graph: add a dependency so that A needs B and B needs A. The engine will show what happens.")
    flow = ctx.flow("plus")
    b = mk.first_node(flow, "Binary")
    l = b.children[0][1]
    r = b.children[-1][1]
    ids = {"lt": mk.iid(l.node_id, "type"), "rt": mk.iid(r.node_id, "type"), "bt": mk.iid(b.node_id, "type"), "bc": mk.iid(b.node_id, "check")}
    cands = [(ids["lt"], ids["rt"]), (ids["bt"], ids["rt"]), (ids["bc"], ids["lt"]), (ids["bt"], ids["bc"]), (ids["bt"], ids["lt"])]
    solved = mk.cycle_creation_task(ctx.inst, "cyc", flow.source, cands)
    ctx.complete_if(solved, "Created a dependency cycle and saw the engine detect it.")


def inspect_cycle(ctx: mk.Ctx) -> None:
    ctx.header("🔬", "Inspect the Cycle", "A rule set with a bug evaluated on the running example. Read the cycle evidence.")
    flow = ctx.flow("capstone", F.broken_cycle())
    reps = flow.result.cycles
    first = reps[0]
    st.code("\n".join(c.text() for c in reps), language=None)
    members = tuple(sorted(first.members))
    opts = tuple(sorted(set(members) | set(list(flow.graph.instances)[:6])))
    blocked = len(flow.result.by_status(ev.BLOCKED))
    items = [
        ui.Item("How many cycles does the engine report?", mk.numeric_options(len(reps)), str(len(reps)), "Count the distinct cycle reports above."),
        ui.Item("Which instances are members of the FIRST reported cycle?", opts, members, "Members are the instances that appear on the closed path of the report.", multi=True),
        ui.Item("Can the members of a cycle ever be evaluated?", ("Yes, in the right order", "No - each needs another member first"), "No - each needs another member first",
                "In a cycle every member waits for another member, so none can ever be ready."),
        ui.Item("Instances BLOCKED in total:", mk.numeric_options(blocked), str(blocked), "Cycle members AND everything that depends on them cannot be evaluated."),
    ]
    solved = ui.choice_task(ctx.inst, "cyc", items)
    ctx.complete_if(solved, "Read cycle evidence: members, path and blocked dependents.")
    mk.explore(ctx, "the cycle detector", V.cycle_detector, flow)
    if solved:
        mk.incident_filer(ctx, "cc8_attribute_dependency_cycle", "Attribute Dependency Cycle", category="ATTRIBUTE_DEPENDENCY_CYCLE",
                          assumption="A literal can take its type from its context while the context takes its type from the literal.",
                          evidence=f"The engine reported {len(reps)} cycle(s), for example: {first.text()}; {blocked} instances were blocked.",
                          diagnosis="Two rules made each other's inputs: each member waits for another member, so none can ever become ready.",
                          takeaway="Break a cycle by giving one member a source outside the loop - information must originate somewhere (syntax, a constant or an enclosing context).")


def repair_cycle(ctx: mk.Ctx) -> None:
    ctx.header("🛠️", "Repair the Cycle", "The same buggy rule set on a new program. Apply rule edits one at a time; the engine re-runs after each. Your goal: complete, acyclic evaluation that agrees with Arc 7.")
    ui.show_source(CYCLE_SOURCE)
    broken = F.broken_cycle()
    solved, _ = ui.rule_repair_task(ctx.inst, "fix", CYCLE_SOURCE, broken, ["R_DECL_INIT_EXPECTED", "R_INT_TYPE"], faulty=mk.changed_rules(broken),
                                    diag_options=("R_DECL_INIT_EXPECTED", "R_INT_TYPE", "R_DECL_CHECK", "R_DECL_SYMBOL", "R_BIN_TYPE", "R_ID_TYPE"))
    ctx.complete_if(solved, "Repaired a cyclic rule set; the real engine confirmed the result.")


def trigger_staleness(ctx: mk.Ctx) -> None:
    ctx.header("♻️", "Trigger Staleness", "Change ONE rule. Everything computed from it - directly or through other attributes - is now stale. Predict the stale set, then see the engine's answer.")
    src = F.source_of("dep_small")
    ui.show_source(src)
    edits = list(rp.enumerate_rule_edits(rm.FORGELANG_RULES, ["R_ID_TYPE", "R_BIN_TYPE"]))[:6]
    solved = ui.stale_task(ctx.inst, "stale", src, rm.FORGELANG_RULES, edits)
    ctx.complete_if(solved, "Predicted transitive invalidation and compared it with the engine.")
    if solved:
        mk.incident_filer(ctx, "cc8_stale_attribute", "Stale Attribute", category="STALE_ATTRIBUTE",
                          assumption="After changing one rule, only the attribute it defines needs to be recomputed.",
                          evidence="Changing a single rule made every instance that depends on its results - directly or through others - stale.",
                          diagnosis="Invalidation follows dependency edges transitively; a cached value is only valid for the rule set it was computed under.",
                          takeaway="Key cached results by source AND rule set, and invalidate the downstream closure of every changed rule.")


def engine_challenge(ctx: mk.Ctx) -> None:
    ctx.header("🏁", "Evaluation Engine Challenge", "An unfamiliar program with a damaged attribution. Run it, read the evidence, and repair the rule set until the engine's facts agree with Arc 7.")
    src = F.source_of("transfer_scope")
    ui.show_source(src)
    broken = F.broken_block_leak()
    solved, _ = ui.rule_repair_task(ctx.inst, "fix", src, broken, ["R_BLOCK_ENV_OUT", "R_BLOCK_BODY_ENV", "R_PROG_ENV_OUT", "R_LIST_ENV_OUT"], faulty=mk.changed_rules(broken), diag_options=mk.ENV_FAMILY)
    ctx.complete_if(solved, "Ran and repaired an unfamiliar attribution; verified by re-running the engine.")
    if solved:
        mk.incident_filer(ctx, "cc8_rule_evaluation_failure", "Rule Evaluation Failure", category="RULE_EVALUATION_FAILURE",
                          assumption="A rule set that evaluates to completion is a correct rule set.",
                          evidence="The damaged rule set evaluated every instance, yet the facts disagreed with Arc 7: declarations leaked out of their block.",
                          diagnosis="One rule read the wrong input. Evaluation completed, but the values it produced were wrong - completion is not correctness.",
                          takeaway="Judge a rule set by comparing its derived facts with an independent oracle, not by whether the engine finished.")


MODES = {
    "build_queue": build_queue, "first_ready": first_ready, "valid_order": valid_order, "execute_schedule": execute_schedule,
    "inspect_trace": inspect_trace, "blocked": blocked, "diagnose_missing": diagnose_missing, "create_cycle": create_cycle,
    "inspect_cycle": inspect_cycle, "repair_cycle": repair_cycle, "trigger_staleness": trigger_staleness, "engine_challenge": engine_challenge,
}
render, is_complete = mk.component(NAMESPACE, MODES)
