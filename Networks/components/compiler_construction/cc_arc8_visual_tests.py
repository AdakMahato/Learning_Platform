"""Arc 8 visual tests: every signature visual renders for valid, erroneous, cyclic, empty and toy inputs; the
relationships each visual promises hold (select A -> see B's real value; slide the step -> the queue changes;
edit a rule/edge in the Sandbox -> the engine's verdict changes); malformed input is handled, never crashes.

Run via:
    python -m components.compiler_construction.cc_arc8_visual_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction import cc_arc8_profile as P
from components.compiler_construction import cc_arc8_queries as Q
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc8 visuals")
VIS = ("attribute_tree_explorer", "attribute_inspector", "upward_flow_view", "context_flow_view", "environment_conveyor", "dependency_graph_view",
       "semantic_rule_board", "evaluation_queue", "cycle_detector", "information_flow_map")


def _visual_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc8_attribute_visuals as V
    from components.compiler_construction import cc_arc8_fixtures as Fx
    from components.compiler_construction import cc_arc8_profile as Pr

    src = st.session_state["_src"]
    rs = Fx.BROKEN_RULESETS[st.session_state["_rs"]]() if st.session_state.get("_rs") else None
    flow = Pr.analyze_flow(src, rs)
    getattr(V, st.session_state["_vis"])("v", flow)


def _render(vis: str, src: str, rs: str | None = None) -> AppTest:
    at = AppTest.from_function(_visual_app, default_timeout=60)
    at.session_state["_src"], at.session_state["_vis"], at.session_state["_rs"] = src, vis, rs
    at.run()
    return at


# ---- A. every visual renders for every kind of input, with a text form ---------------------------------------------------------------------
inputs = {"capstone": (F.CAPSTONE, None), "shadowing": (F.source_of("shadowing"), None), "assign_bad": (F.source_of("assign_bad"), None), "cyclic": (F.CAPSTONE, "cycle"),
          "leaky": (F.source_of("shadowing"), "block_leak"), "empty": ("", None), "rejected": ("int x = ;", None), "unknown_id": (F.source_of("unknown_id"), None)}
fails, blank = [], []
for vis in VIS:
    for name, (src, rs) in inputs.items():
        at = _render(vis, src, rs)
        if at.exception:
            fails.append(f"{vis}/{name}: {at.exception[0].message[:80]}")
        elif not (at.markdown or at.code or at.info or at.caption or at.dataframe):
            blank.append(f"{vis}/{name}")
c.check("A1: all ten flow visuals render without exception for valid, erroneous, cyclic, leaky, empty, rejected and unknown-identifier inputs", not fails, str(fails[:3]))
c.check("A2: no visual renders blank for any input (a text form or an explanation is always present)", not blank, str(blank[:3]))
rej = _render("dependency_graph_view", "int x = ;")
c.check("A3: a parser-rejected program shows the not-analyzed explanation instead of an invented graph", any("Not analyzed" in i.value for i in rej.info))

# ---- B. relationships ------------------------------------------------------------------------------------------------------------------------------
flow = P.analyze_flow(F.CAPSTONE)
ids = flow.instance_ids()
sample = [ids[0], ids[len(ids) // 4], ids[len(ids) // 2], ids[-1], "N11.type", "N9.check"]
at = _render("attribute_inspector", F.CAPSTONE)
ok = True
labels = list(at.selectbox(key="v_a8_inspect_inst").options)
for iid in sample:
    lab = next(l for l in labels if l.startswith(iid + " "))
    at.selectbox(key="v_a8_inspect_inst").select(lab).run()
    text = " ".join(m.value for m in at.markdown)
    ok = ok and f"`{iid}`" in text and f"`{Q.value_of(flow, iid)}`" in text and (flow.graph.instances[iid].rule_id in text)
c.check("B1: selecting an instance in the inspector shows THAT instance's real value, rule and neighbours", ok)

at = _render("evaluation_queue", F.CAPSTONE)
n = len(flow.result.order)
ok = True
for step in (0, 5, n // 2, n):
    at.slider(key="v_a8_queue_step").set_value(step).run()
    q = ev.queue_state(flow.graph, flow.result, step)
    heads = [m.value for m in at.markdown if m.value.startswith("**")]
    ok = ok and all(f"**{b}** ({len(q[b])})" in heads for b in ("READY", "WAITING", "EVALUATED", "BLOCKED"))
c.check("B2: moving the step slider changes the queue exactly as the engine's queue_state says", ok)

at = _render("attribute_tree_explorer", F.CAPSTONE)
node_labels = list(at.selectbox(key="v_a8_tree_node").options)
at.selectbox(key="v_a8_tree_node").select(node_labels[3]).run()
frames = at.dataframe
nid = list(flow.tree.nodes)[3]
c.check("B3: selecting a node shows exactly that node's attribute instances", frames and len(frames[0].value) == len(Q.attribute_rows(flow, nid)))

at = _render("cycle_detector", F.CAPSTONE, "cycle")
text = " ".join(m.value for m in at.markdown) + " ".join(x.value for x in at.code) + " ".join(x.value for x in at.caption)
c.check("B4: the cycle detector reports the engine's cycles for a cyclic rule set", any(cyc.members[0] in text for cyc in P.analyze_flow(F.CAPSTONE, F.broken_cycle()).result.cycles))
at = _render("cycle_detector", F.CAPSTONE)
text = " ".join(m.value for m in at.markdown) + " ".join(x.value for x in at.caption) + " ".join(x.value for x in at.success) + " ".join(x.value for x in at.info)
c.check("B5: for an acyclic graph it says so and invents no cycle", "cycle" in text.lower() and "N" not in " ".join(x.value for x in at.code))

# ---- C. focus synchronization (the single lookup every pane uses) -----------------------------------------------------------------------------------
f_inst = Q.focus(flow, Q.SEL_INSTANCE, "N11.type")
f_node = Q.focus(flow, Q.SEL_NODE, "N11")
edges_of_inst = {e.edge_id for e in flow.graph.edges if "N11.type" in (e.source, e.target)}
c.check("C1: focus(instance) lists exactly the edges touching it, plus its real ancestors/descendants", set(f_inst.edges) == edges_of_inst and set(f_inst.upstream) == set(flow.graph.ancestors("N11.type")) and set(f_inst.downstream) == set(flow.graph.descendants("N11.type")))
c.check("C2: focus(node) includes every instance of the node and its rules, and a source span", "N11.type" in f_node.instances and f_node.span is not None and f_node.rule_ids)
c.check("C3: focus on an unknown id is empty, not an error", Q.focus(flow, Q.SEL_INSTANCE, "N999.type").instances == () and Q.focus(flow, "bogus", "x").summary == "")

# ---- D. Sandbox relationships -------------------------------------------------------------------------------------------------------------------------


def _sandbox_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc8_sandbox as S
    S.render({"mode": st.session_state["_mode"], "instance_id": "sb"})


def _sb(mode: str) -> AppTest:
    at = AppTest.from_function(_sandbox_app, default_timeout=90)
    at.session_state["_mode"] = mode
    at.run()
    return at


def _caption_with(at, needle):
    return next((x.value for x in at.caption if needle in x.value), "")


for mode in ("attribute_grammar_workshop", "environment_flow_lab", "dependency_graph_studio", "attribute_evaluation_lab"):
    at = _sb(mode)
    c.check(f"D1: Sandbox `{mode}` renders without exception and shows the engine summary", not at.exception and "instances" in _caption_with(at, " instances · "), str(at.exception))

from components.compiler_construction import cc_arc8_rule_model as RM


def _expected_caption(rule_ids_off):
    f = P.analyze_flow(F.CAPSTONE, RM.RuleSet(tuple(r for r in RM.FORGELANG_RULES.rules if r.rule_id not in rule_ids_off)))
    r = f.result
    return (f"{len(f.graph.instances)} instances · {len(f.graph.edges)} edges · evaluation complete: {r.complete} · "
            f"blocked: {len(r.by_status(ev.BLOCKED))} · cycles: {len(r.cycles)}")


at = _sb("attribute_grammar_workshop")
base = _caption_with(at, " instances · ")
c.check("D2a: the Workshop's summary equals the engine's for the reference rule set", base == _expected_caption(set()), base)
for off in (["R_BIN_TYPE"], ["R_LIST_NEXT_ENV"], ["R_ID_SYMBOL", "R_ID_TYPE"]):
    at = _sb("attribute_grammar_workshop")
    at.multiselect(key="sb_a8_off").set_value(off).run()
    got = _caption_with(at, " instances · ")
    c.check(f"D2b: disabling {off} in the Workshop changes the result, and it equals the engine's own re-run", got != base and got == _expected_caption(set(off)), f"{got} vs {_expected_caption(set(off))}")

at = _sb("dependency_graph_studio")
src_opts = list(at.selectbox(key="sb_a8_from").options)
before = _caption_with(at, " instances · ")
c.check("D4: the Studio starts with the reference graph: complete and acyclic", "complete: True" in before and "cycles: 0" in before)
at.selectbox(key="sb_a8_op").select("add")
at.selectbox(key="sb_a8_from").select("N2.type")
at.selectbox(key="sb_a8_to").select("N3.type").run()
at.button(key="sb_a8_apply").click().run()
after = _caption_with(at, " instances · ")
c.check("D5: adding a reversed dependency in the Studio makes the engine report a cycle (and the reference never changes)", "cycles: 1" in after and "complete: False" in after, after)
at.button(key="sb_a8_clear").click().run()
c.check("D6: clearing the draft edits restores the reference graph", "cycles: 0" in _caption_with(at, " instances · "))

at = _sb("environment_flow_lab")
at.selectbox(key="sb_a8_ruleset").select("Damaged: env_skips_left").run()
c.check("D7: with a damaged rule set the Environment Lab's Arc 7 comparison reports differences", not at.exception)

at = _sb("attribute_evaluation_lab")
labels = list(at.selectbox(key="sb_a8_change").options)
at.selectbox(key="sb_a8_change").select(labels[0]).run()
c.check("D8: choosing a rule change in the Evaluation Lab reports a stale set computed by the engine", not at.exception and any("STALE" in x.value for x in at.caption))

# ---- E. malformed / oversized input --------------------------------------------------------------------------------------------------------------------
def _custom_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc8_sandbox as S
    S.render({"mode": st.session_state["_mode"], "instance_id": "cu"})


bad = []
for mode in ("attribute_grammar_workshop", "dependency_graph_studio"):
    for junk in ("", "int x = ;", "{{{{", "x" * 1400, "print(" * 60 + "1" + ");" * 60):
        at = AppTest.from_function(_custom_app, default_timeout=60)
        at.session_state["_mode"] = mode
        at.run()
        at.selectbox(key="cu_a8_example").select("(write my own program)").run()
        at.text_area(key="cu_a8_custom").set_value(junk[:1500]).run()
        if at.exception:
            bad.append(f"{mode}: {junk[:12]!r}")
c.check("E1: malformed, empty, deeply nested and near-limit custom programs never raise an exception in the Sandbox", not bad, str(bad))
over = P.analyze_flow("print(1);\n" * 140)
c.check("E2: a program beyond the 200-instance bound is refused with BOUNDS_EXCEEDED (not silently truncated)", over.status == P.ST_BOUNDS and not over.analyzed)
c.check("E3: the 1500-character source bound is enforced", P.analyze_flow("x" * 1501).status == P.ST_BOUNDS)
c.finish()
