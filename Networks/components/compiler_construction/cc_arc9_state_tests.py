"""Arc 9 state tests: one namespaced state root, two instances of the same stage never share state or widget keys, reruns preserve progress,
completion is per instance, wrong attempts do not complete, feedback captions never reveal answers, per-stage state survives a rerun, bounded
feedback escalates, and the capstone reads only ITS OWN mission's piece state.

Run via:
    python -m components.compiler_construction.cc_arc9_state_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc9_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc9 state")
CAPTURED, NOT = "Captured by the AST", "Not yet captured"
ANSWERS = [CAPTURED, CAPTURED, NOT, NOT, CAPTURED, NOT]


def _two_instances_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc9_m1_gap as m1
    from components.compiler_construction import cc_arc9_m2_expressions as m2

    st.markdown("## A")
    m1.render({"mode": "source_vs_ast", "instance_id": "A_0"})
    st.markdown("## B")
    m1.render({"mode": "source_vs_ast", "instance_id": "B_0"})
    st.markdown("## C")
    m2.render({"mode": "literal_const", "instance_id": "A_0"})       # same instance id, different component + mode
    st.session_state["_done"] = {"A_m1": m1.is_complete("A_0"), "B_m1": m1.is_complete("B_0"), "A_m2": m2.is_complete("A_0")}


def _k(inst, name, suffix):
    return f"{inst}_a9_{name}_{suffix}"


at = AppTest.from_function(_two_instances_app, default_timeout=90)
at.run()
c.check("A1: two instances of the same stage (and another stage reusing an instance id) render without a duplicate-widget error", not at.exception, str(at.exception))
keys = [w.key for kind in ("selectbox", "multiselect", "button") for w in getattr(at, kind)]
c.check("A2: every widget key is unique and carries its instance namespace", len(keys) == len(set(keys)) and all("_a9_" in k for k in keys if k), str(len(keys)))

for k, ans in enumerate(ANSWERS, 1):
    at.selectbox(key=_k("A_0", "ast", f"item{k}")).select(ans)
at.button(key=_k("A_0", "ast", "check")).click().run()
root = at.session_state["cc_arc9_state"]
c.check("B1: solving instance A completes A only (B, and the same-id stage of ANOTHER component, stay incomplete)",
        at.session_state["_done"] == {"A_m1": True, "B_m1": False, "A_m2": False}, str(at.session_state["_done"]))
c.check("B2: A's task state is solved; B's task state exists but is unsolved", root["A_0"]["ast"]["solved"] is True and root.get("B_0", {}).get("ast", {}).get("solved") is False)
c.check("B3: B's widgets are still unanswered after A was solved", at.selectbox(key=_k("B_0", "ast", "item1")).value is None)
extra = sorted(k for k in at.session_state.filtered_state if k.startswith("cc_arc9") and k != "cc_arc9_state" and not k.endswith("_instances"))
c.check("B4: the namespaced root is the ONLY Arc 9 state key (besides the shared interaction tracker's per-namespace instance sets)", not extra, str(extra))

# a wrong attempt on B does not complete it and does not reveal the answer
for k, ans in enumerate(ANSWERS, 1):
    at.selectbox(key=_k("B_0", "ast", f"item{k}")).select(ans if k != 3 else CAPTURED)
at.button(key=_k("B_0", "ast", "check")).click().run()
root = at.session_state["cc_arc9_state"]
caps = " ".join(x.value for x in at.caption)
c.check("C1: a wrong answer on B leaves B unsolved", root["B_0"]["ast"]["solved"] is False)
c.check("C2: the wrong item is marked ✗ with a principle; the right ones ✓", "[item3:✗]" in caps and "[item1:✓]" in caps)
c.check("C3: the feedback for the wrong item does not simply state the right answer", "[item3:✗] Not yet captured" not in caps)
at.run()
c.check("C4: a plain rerun preserves A's solved state and B's recorded verdicts", at.session_state["cc_arc9_state"]["A_0"]["ast"]["solved"] is True and "[item3:✗]" in " ".join(x.value for x in at.caption))

# graduated feedback: 'fails' counts DISTINCT failed drafts; repeating the same wrong draft does not burn the detail budget
for _ in range(3):
    at.button(key=_k("B_0", "ast", "check")).click().run()
c.check("D1: re-submitting the SAME wrong draft does not count as a new attempt", at.session_state["cc_arc9_state"]["B_0"]["ast"]["fails"] == 1, str(at.session_state["cc_arc9_state"]["B_0"]["ast"]["fails"]))


# completion is tracked per (instance, namespace): nothing leaks across instances or components
def _track_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc9_m1_gap as m1
    from components.compiler_construction import cc_arc9_m2_expressions as m2
    from components.compiler_construction import cc_arc9_ui as u
    u.mark_done("T_0", "cc_arc9_m1")
    st.session_state["_r"] = [m1.is_complete("T_0"), m2.is_complete("T_0"), m1.is_complete("T_1")]


t = AppTest.from_function(_track_app, default_timeout=30)
t.run()
c.check("E1: mark_done is scoped by (instance, namespace): other namespaces and instances stay incomplete", t.session_state["_r"] == [True, False, False], str(t.session_state["_r"]))
c.check("E2: ns_key is deterministic, instance-scoped, and carries the arc marker", ui.ns_key("A", "n", "s") == "A_a9_n_s" and ui.ns_key("A", "n", "s") != ui.ns_key("B", "n", "s"))


# the capstone reads only its OWN mission's piece state: another mission's identically named tasks cannot unlock it
def _capstone_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc9_audit_harvest as H
    from components.compiler_construction import cc_arc9_m8_capstone as m8
    st.session_state["cc_arc9_state"] = H.capstone_prefill(9)            # pieces for mission CC-9.8 only
    st.session_state["cc_arc9_state"]["CC-9.7_4"] = st.session_state["cc_arc9_state"].pop("CC-9.8_4")   # move stage 5's pieces under ANOTHER mission id
    m8.render({"mode": "assemble", "instance_id": "CC-9.8_8"})


t = AppTest.from_function(_capstone_app, default_timeout=60)
t.run()
c.check("F1: moving a piece's state under another mission id leaves the capstone assembly locked (it names the missing stage)", not t.exception and any("9.8.5" in i.value for i in t.info), str([i.value for i in t.info]))
c.check("F2: no arrange widget is offered while a piece is missing", not [s for s in t.selectbox if s.key and "arr_pick" in s.key])
c.finish()
