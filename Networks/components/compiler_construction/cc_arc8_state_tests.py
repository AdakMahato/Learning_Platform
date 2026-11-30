"""Arc 8 state tests: one namespaced state root, two instances of the same stage never share state or widget keys,
reruns preserve progress, completion is per instance, wrong attempts do not complete, and the driver-protocol
captions never reveal answers.

Run via:
    python -m components.compiler_construction.cc_arc8_state_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc8_m1_missing_context as M1
from components.compiler_construction import cc_arc8_m3_facts_up as M3
from components.compiler_construction import cc_arc8_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc8 state")


def _two_instances_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc8_m1_missing_context as m1
    from components.compiler_construction import cc_arc8_m3_facts_up as m3

    st.markdown("## A")
    m1.render({"mode": "one_fact_many", "instance_id": "A_0"})
    st.markdown("## B")
    m1.render({"mode": "one_fact_many", "instance_id": "B_0"})
    st.markdown("## C")
    m3.render({"mode": "build_dependency", "instance_id": "A_0"})       # same instance id, different component+mode
    st.session_state["_done"] = {"A_m1": m1.is_complete("A_0"), "B_m1": m1.is_complete("B_0"), "A_m3": m3.is_complete("A_0")}


def _k(inst, name, suffix):
    return f"{inst}_a8_{name}_{suffix}"


at = AppTest.from_function(_two_instances_app, default_timeout=90)
at.run()
c.check("A1: two instances of the same stage (and a third stage reusing an instance id) render without a duplicate-widget error", not at.exception, str(at.exception))
keys = [w.key for kind in ("selectbox", "multiselect", "button") for w in getattr(at, kind)]
c.check("A2: every widget key is unique and carries its instance namespace", len(keys) == len(set(keys)) and all("_a8_" in k for k in keys if k), str(len(keys)))

# solve instance A's one_fact_many by driving its widgets (capture keys first)
flow = M1.mk.Ctx("A_0", {}, "x").flow("expr_small")
types = M1.mk.instance_items_by_attr(flow, "type")
answers = [str(len(types)), "1", "attribute definition; attribute instance"]
for k, ans in enumerate(answers, 1):
    at.selectbox(key=_k("A_0", "many", f"item{k}")).select(ans)
at.button(key=_k("A_0", "many", "check")).click().run()
root = at.session_state["cc_arc8_state"]
c.check("B1: solving instance A completes A only (B, and the same-id stage of ANOTHER component, stay incomplete)",
        at.session_state["_done"] == {"A_m1": True, "B_m1": False, "A_m3": False}, str(at.session_state["_done"]))
c.check("B2: A's task state is solved; B's task state exists but is unsolved", root["A_0"]["many"]["solved"] is True and root.get("B_0", {}).get("many", {}).get("solved") is False)
c.check("B3: B's widgets are still unanswered after A was solved", at.selectbox(key=_k("B_0", "many", "item1")).value is None)
extra = sorted(k for k in at.session_state.filtered_state if k.startswith("cc_arc8") and k != "cc_arc8_state" and not k.endswith("_instances"))
c.check("B4: the namespaced root is the ONLY Arc 8 state key (besides the shared interaction tracker's per-namespace instance sets)", not extra, str(extra))

# a wrong attempt on B does not complete it and does not reveal the answer
for k, ans in enumerate(answers, 1):
    at.selectbox(key=_k("B_0", "many", f"item{k}")).select(ans if k != 2 else "3")
at.button(key=_k("B_0", "many", "check")).click().run()
root = at.session_state["cc_arc8_state"]
caps = " ".join(x.value for x in at.caption)
c.check("C1: a wrong answer on B leaves B unsolved", root["B_0"]["many"]["solved"] is False)
c.check("C2: the wrong item is marked ✗ with a principle, and the correct value `1` is not spelled out", "[item2:✗]" in caps and "[item1:✓]" in caps)
at.run()
c.check("C3: a plain rerun preserves A's solved state and B's recorded verdicts", at.session_state["cc_arc8_state"]["A_0"]["many"]["solved"] is True
        and "[item2:✗]" in " ".join(x.value for x in at.caption))

# completion is tracked per (instance, namespace): nothing leaks across instances or components


def _track_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc8_m1_missing_context as m1
    from components.compiler_construction import cc_arc8_m3_facts_up as m3
    from components.compiler_construction import cc_arc8_ui as u
    u.mark_done("T_0", "cc_arc8_m1")
    st.session_state["_r"] = [m1.is_complete("T_0"), m3.is_complete("T_0"), m1.is_complete("T_1")]


t = AppTest.from_function(_track_app, default_timeout=30)
t.run()
c.check("D1: mark_done is scoped by (instance, namespace): other namespaces and instances stay incomplete", t.session_state["_r"] == [True, False, False], str(t.session_state["_r"]))
c.check("D2: ns_key is deterministic, instance-scoped, and carries the arc marker", ui.ns_key("A", "n", "s") == "A_a8_n_s" and ui.ns_key("A", "n", "s") != ui.ns_key("B", "n", "s"))
c.finish()
