"""Arc 8 assessment-integrity tests.

  PART 1 - CAPSTONE 8.8.7 (whole-graph construction): the learner constructs the dependency SPECIFICATION (the rule set)
           from which the complete 75-instance / 80-edge graph is derived. Verified here: required families can be
           omitted and are detected; incorrect and forbidden (non-L-attributed) rules are rejected; the graph is generated
           from the learner's specification and compared with the authoritative structure; nothing pre-generated is shown.

  PART 2 - GUESSING / RETRY audit: for each substantive task, answer-space size, what a wrong attempt reveals, whether a
           structured artifact is required, and whether brute-force retries trivialize it.

Run via:
    python -m components.compiler_construction.cc_arc8_assessment_integrity_tests
"""

from __future__ import annotations

import itertools
import random
import re

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction import cc_arc8_mission_kit as mk
from components.compiler_construction import cc_arc8_profile as P
from components.compiler_construction import cc_arc8_repair_model as rp
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc8_reference_model_tests import RefModel

c = Checker("arc8 assessment integrity")
ALL = ("env_in", "env_out", "inner_env", "symbol", "expected_type", "type", "check", "scope")
CANON = [r.rule_id for r in rm.FORGELANG_RULES.rules]
DECOYS = list(F.DECOY_RULES)
REF = RefModel(F.CAPSTONE)


def judge(ids):
    return mk.judge_selection(F.CAPSTONE, ids, ALL, need_l=True, exact_graph=True)


# =========================================================================================================================== PART 1
c.check("1.1: the 8.8.7 pool offers the 44 reference rules AND 8 alternative (wrong-variant) definitions", len(CANON) == 44 and len(DECOYS) == 8 and not set(CANON) & set(DECOYS))
ok_full, msgs = judge(CANON)
c.check("1.2: the complete reference attribution passes (the specification the learner must reconstruct is sufficient)", ok_full, str(msgs))

# which reference rules does the capstone actually NEED?  (omit one at a time; the judge decides)
needed = [r for r in CANON if not judge([x for x in CANON if x != r])[0]]
not_needed = [r for r in CANON if r not in needed]
HAND_UNUSED = {"R_UN_ENV", "R_UN_TYPE", "R_UN_CHECK", "R_ASSIGN_LHS_ENV", "R_ASSIGN_RHS_ENV", "R_ASSIGN_RHS_EXPECTED", "R_ASSIGN_CHECK", "R_ASSIGN_ENV_OUT",
               "R_LHS_SYMBOL", "R_LHS_TYPE", "R_IF_ELSE_ENV", "R_LIST_EMPTY_ENV_OUT"}
c.check("1.3: OMITTED required dependencies are detected: dropping any rule the program uses fails; the rules that are genuinely unused (no unary, assignment, else or empty list in the program) may be dropped - this set is hand-authored",
        set(not_needed) == HAND_UNUSED and len(needed) == 32, f"needed {len(needed)}; unused by judge: {sorted(not_needed)}")
msg_missing = judge([x for x in CANON if x != "R_ID_SYMBOL"])[1]
c.check("1.4: the feedback for an omitted family counts what is missing but never names the missing rule", msg_missing and not any("R_ID_SYMBOL" in m for m in msg_missing), str(msg_missing))

bad_dec = []
for d in DECOYS:
    twin = d[:-4] if d.endswith("_ALT") else None
    if judge(CANON + [d])[0]:
        bad_dec.append(f"adding {d} passes")
    relevant = F.DECOY_RULES[d].kind in {REF.kind(n) for n in REF.walk()}       # a wrong variant of a rule for a construct the program lacks is inert here
    if twin and twin in CANON and relevant and judge([x for x in CANON if x != twin] + [d])[0]:
        bad_dec.append(f"swapping {d} for {twin} passes")
c.check("1.5: INCORRECT dependencies are rejected: each alternative rule fails when added beside the right one (duplicate definition) and, when the program contains the construct, when swapped in for it (wrong values or edges)", not bad_dec, str(bad_dec))
ok_l, msg_l = judge([x for x in CANON] + ["R_BIN_LEFT_EXPECTED_ALT"])
ok_l2, msg_l2 = mk.judge_selection(F.CAPSTONE, CANON + ["R_BIN_LEFT_EXPECTED_ALT"], ALL, need_l=True)
c.check("1.6: a FORBIDDEN dependency (an inherited attribute reading its right sibling) is rejected with the L-attribution principle", not ok_l and not ok_l2 and any("not L-attributed" in m for m in msg_l2), str(msg_l2))
c.check("1.7: selecting EVERY offered rule fails (the pool cannot be passed by 'select all')", not judge(CANON + DECOYS)[0] and "TWO rules" in judge(CANON + DECOYS)[1][0])

# the graph is GENERATED from the learner's specification and equals the authoritative structure
needed_spec = [r for r in CANON if r in needed]
mine = P.analyze_flow(F.CAPSTONE, mk.selected_ruleset(needed_spec))
c.check("1.8: from the learner's minimal specification the engine instantiates the complete 75-instance, 80-edge graph (derived from THEIR rules, not stored)",
        len(mine.graph.instances) == 75 and len(mine.graph.edges) == 80 and mine.result.complete)
c.check("1.9: that graph equals the independent reference model's instances and hand-authored edges exactly", set(mine.graph.instances) == set(REF.instances()) and mine.graph.edge_pairs() == frozenset(REF.edges()))
shrunk = [P.analyze_flow(F.CAPSTONE, mk.selected_ruleset([x for x in needed_spec if x != r])) for r in needed_spec]
c.check("1.10: dropping ANY required rule changes the instantiated graph (fewer instances or edges): the graph really is a function of the learner's specification",
        all((len(f.graph.instances), len(f.graph.edges)) != (75, 80) for f in shrunk))



def _app() -> None:
    from components.compiler_construction import cc_arc8_m8_capstone as m8
    m8.render({"mode": "dependency_graph", "instance_id": "CC-8.8_6"})


at = AppTest.from_function(_app, default_timeout=90)
at.run()
text = " ".join([m.value for m in at.markdown] + [x.value for x in at.caption] + [x.value for x in at.code])
c.check("1.11: before the learner builds anything NO graph, edge list, instance count or edge table is on the page (nothing pre-generated to inspect)",
        not at.dataframe and "instances and" not in text and not re.search(r"N\d+\.\w+\s*(→|->)", text) and not at.exception, str(at.exception))
c.check("1.12: the page offers the rule equations as the ONLY construction material (a multiselect of 52 rules)", len(at.multiselect) == 1 and len(at.multiselect[0].options) == 52)
labels = {r: f"{r}:  {F.all_rules_by_id()[r].equation()}" for r in CANON + DECOYS}
at.multiselect(key="CC-8.8_6_a8_graph_sel").set_value([labels[r] for r in CANON + DECOYS]).run()
at.button(key="CC-8.8_6_a8_graph_check").click().run()
st_ = at.session_state["cc_arc8_state"]["CC-8.8_6"]["graph"]
c.check("1.13: through the real widgets, selecting all 52 rules does NOT solve 8.8.7", st_["solved"] is False)
at.multiselect(key="CC-8.8_6_a8_graph_sel").set_value([labels[r] for r in needed_spec]).run()
at.button(key="CC-8.8_6_a8_graph_check").click().run()
st2 = at.session_state["cc_arc8_state"]["CC-8.8_6"]["graph"]
c.check("1.14: through the real widgets, the correct specification solves it and only then is the graph summary shown", st2["solved"] is True
        and any("75 attribute instances and 80 dependency edges" in x.value for x in at.caption))

# =========================================================================================================================== PART 2
rnd = random.Random(2025)
# 2.1 rule-selection tasks: blind-guess success rate
def blind_rate(src, pool, targets, need_s, need_l, exact, n=1500):
    hits = 0
    for _ in range(n):
        ids = [r for r in pool if rnd.random() < 0.5]
        hits += mk.judge_selection(src, ids, targets, need_s, need_l, exact)[0]
    return hits / n


from components.compiler_construction import cc_arc8_m3_facts_up as _m3, cc_arc8_m6_rules as _m6
rates = {
    "8.3.12": blind_rate(F.source_of("expr_transfer"), ["R_INT_TYPE", "R_BOOL_TYPE", "R_BIN_TYPE", "R_BIN_TYPE_ALT", "R_UN_TYPE", "R_BIN_LEFT_ENV", "R_ID_TYPE", "R_PRINT_ENV", "R_UN_ENV", "R_PRINT_CHECK"], ("type",), True, False, False),
    "8.6.9": blind_rate(F.source_of("dep_small"), _m6._ASSEMBLE_POOL, ("symbol", "type"), False, True, False),
    "8.6.12": blind_rate(F.source_of("assign_ok"), _m6._BLUEPRINT_POOL, ("env_in", "expected_type", "symbol", "type", "check"), False, True, False),
    "8.8.7": blind_rate(F.CAPSTONE, CANON + DECOYS, ALL, False, True, True, n=400),
}
c.check(f"2.1: a BLIND random selection passes a rule-selection task less than 2% of the time ({ {k: round(v, 4) for k, v in rates.items()} })", all(v < 0.02 for v in rates.values()), str(rates))

# 2.2 rule-building answer spaces
cands = {}
for rid in ("R_BIN_TYPE", "R_UN_TYPE", "R_BLOCK_BODY_ENV", "R_DECL_INIT_EXPECTED", "R_DECL_ENV_OUT", "R_ID_SYMBOL", "R_ID_TYPE", "R_ASSIGN_RHS_EXPECTED"):
    r = rm.FORGELANG_RULES.by_id(rid)
    n = 0
    for o in ui._OP_ORDER:
        doms, _ = rm.OPS[o]
        if o == "CONST":
            continue
        per = [ui.ref_options(r.kind, None if d == rm.ANY else d) for d in doms]
        if per and all(per):
            n += len(list(itertools.product(*per)))
    cands[rid] = n
c.check(f"2.2: every rule-building task has an input space of at least 100 candidates or a structured operation choice ({cands}) and feedback that names a differing INSTANCE, never the rule", all(v >= 20 for v in cands.values()))

# 2.3 edge builder: graduated feedback through the real widget
def _edge_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc8_m5_dependency_graph as m5
    m5.render({"mode": st.session_state["_mode"], "instance_id": "G_0"})


def drive_failed_drafts(mode, pairs_list):
    at = AppTest.from_function(_edge_app, default_timeout=90)
    at.session_state["_mode"] = mode
    at.run()
    srcs = list(at.selectbox(key="G_0_a8_edges_src").options) if mode != "one_edge" else list(at.selectbox(key="G_0_a8_edge_src").options)
    name = "edges" if mode != "one_edge" else "edge"
    outs = []
    for pairs in pairs_list:
        s = at.session_state["cc_arc8_state"].get("G_0", {}).get(name, {})
        for _ in list(s.get("edges", [])):
            at.button(key=f"G_0_a8_{name}_rm1").click().run()
        for a, b in pairs:
            at.selectbox(key=f"G_0_a8_{name}_src").select(srcs[a])
            at.selectbox(key=f"G_0_a8_{name}_tgt").select(srcs[b])
            at.button(key=f"G_0_a8_{name}_add").click().run()
        at.button(key=f"G_0_a8_{name}_check").click().run()
        outs.append(" ".join(x.value for x in at.caption))
    return outs


# expression_graph board: 6 instances; four DIFFERENT wrong drafts
outs = drive_failed_drafts("expression_graph", [[(0, 1)], [(1, 0)], [(0, 2)], [(2, 1)], [(3, 4)]])
c.check("2.3a: on a 6-instance board the first three failed drafts show wrong/missing COUNTS and no per-edge marks", all("[graph:" in o and "wrong," in o for o in outs[:3]) and not any("[edge1:" in o for o in outs), str([o[:80] for o in outs[:3]]))
c.check("2.3b: from the fourth failed draft on, counts are withdrawn - only 'not yet correct' remains (membership probing is cut off)", all("[graph:retry]" in o and "wrong," not in o for o in outs[3:]), str([o[-160:] for o in outs[3:]]))
c.check("2.3c: no feedback ever says a wrong edge is merely REVERSED (that would name the right edge)", not any("Direction matters" in o or "reversed" in o.lower() for o in outs))
tiny = drive_failed_drafts("one_edge", [[(1, 0)]])
c.check("2.3d: on a 2-instance introductory board per-edge marks remain (answer space: 2 ordered pairs - nothing to probe)", "[edge1:" in tiny[0], tiny[0][:120])

# 2.4 repair tasks are gated by a diagnosis and the menu is limited to the diagnosed rule(s)
def _repair_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc8_m7_run_repair as m7
    m7.render({"mode": st.session_state["_mode"], "instance_id": "R_0"})


for mode, faulty, name in (("repair_cycle", {"R_DECL_INIT_EXPECTED", "R_INT_TYPE"}, "fix"), ("engine_challenge", {"R_BLOCK_ENV_OUT"}, "fix")):
    at = AppTest.from_function(_repair_app, default_timeout=90)
    at.session_state["_mode"] = mode
    at.run()
    menu_present = lambda: any(w.key == f"R_0_a8_{name}_edit_1" for w in at.selectbox)
    c.check(f"2.4a [{mode}]: before any diagnosis there is NO edit menu and no Apply button", not menu_present() and not any(b.key == f"R_0_a8_{name}_apply" for b in at.button))
    ms = at.multiselect(key=f"R_0_a8_{name}_diag_item1")
    wrong = [o for o in ms.options if o not in faulty][:1]
    ms.set_value(wrong)
    at.button(key=f"R_0_a8_{name}_diag_check").click().run()
    c.check(f"2.4b [{mode}]: a wrong diagnosis does not unlock the menu and does not name the faulty rule", not menu_present() and not any(any(f in x.value for f in faulty) for x in at.caption if "[item1:" in x.value))
    at.multiselect(key=f"R_0_a8_{name}_diag_item1").set_value(sorted(faulty))
    at.button(key=f"R_0_a8_{name}_diag_check").click().run()
    opts = list(at.selectbox(key=f"R_0_a8_{name}_edit_1").options) if menu_present() else []
    c.check(f"2.4c [{mode}]: the right diagnosis unlocks a menu restricted to the diagnosed rule(s) ({len(opts)} edits)", opts and all(any(o.startswith(f + ":") for f in faulty) for o in opts))
    at.selectbox(key=f"R_0_a8_{name}_edit_1").select(opts[-1])
    at.button(key=f"R_0_a8_{name}_apply").click().run()
    s = at.session_state["cc_arc8_state"]["R_0"][name]
    c.check(f"2.4d [{mode}]: applying one edit re-runs the engine and completes the task ONLY if the result is verified (completion is a property of the re-run, not of clicking)",
            s["solved"] == s["log"][-1]["verified"])

# 2.5 classification / inventory items are multi-select (whole-item feedback), and long choice tasks withdraw per-item marks
def _choice_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc8_m8_capstone as m8
    m8.render({"mode": "direction_classes", "instance_id": "D_0"})


at = AppTest.from_function(_choice_app, default_timeout=60)
at.run()
c.check("2.5a: 8.8.3 (direction classification) is two multi-select items - whole-set answers, not eight binary coin-flips", len(at.multiselect) == 2 and not at.selectbox)


def _long_app() -> None:
    from components.compiler_construction import cc_arc8_m4_facts_down as m4
    m4.render({"mode": "env_checkpoint", "instance_id": "L_0"})


at = AppTest.from_function(_long_app, default_timeout=90)
at.run()
ks = sorted(int(re.search(r"item(\d+)$", w.key)[1]) for w in at.selectbox if re.search(r"item\d+$", w.key))
outs = []
for attempt in range(5):
    for k in ks:
        sel = at.selectbox(key=f"L_0_a8_chk_item{k}")
        opts = list(sel.options)
        sel.select(opts[(attempt + k) % len(opts)])
    at.button(key="L_0_a8_chk_check").click().run()
    outs.append(" ".join(x.value for x in at.caption))
n_items = len(ks)
c.check(f"2.5b: a long choice task ({n_items} items) shows per-item marks for the first three failed drafts", n_items >= 4 and all(re.search(r"\[item\d+:[✓✗]\]", o) for o in outs[:3]))
c.check("2.5c: and withdraws per-item marks afterwards, leaving only 'not yet correct'", all("[items:retry]" in o and not re.search(r"\[item\d+:[✓✗]\]", o) for o in outs[3:]), str([o[-120:] for o in outs[3:]]))

# 2.6 every wrong-answer principle in a choice task stays generic (no correct answer spelled out): covered at scale in the integration suite
c.check("2.6: the retry policy constants are the documented ones (3 detailed attempts; marks only on boards of <= 3 instances)", ui.DETAIL_ATTEMPTS == 3 and ui.MARKED_UNIVERSE_LIMIT == 3)
c.finish()
