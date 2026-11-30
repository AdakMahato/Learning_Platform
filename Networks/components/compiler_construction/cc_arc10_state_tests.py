"""Arc 10 state tests: one namespaced state root, two instances of the same stage never share state or widget keys, reruns preserve progress, completion is per
instance, wrong attempts do not complete, feedback captions never reveal answers, bounded feedback escalates, stale placement drafts cannot leak across instances,
and the capstone reads only ITS OWN mission's piece state.

Run via:
    python -m components.compiler_construction.cc_arc10_state_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc10_audit_harvest as H
from components.compiler_construction import cc_arc10_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc10 state")
LAYERS = ("source name", "semantic symbol", "storage object", "location", "value")
TRUTH = list(LAYERS)


def _two_instances_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc10_m1_home as m1
    from components.compiler_construction import cc_arc10_m2_values as m2

    st.markdown("## A")
    m1.render({"mode": "four_things", "instance_id": "A_0"})
    st.markdown("## B")
    m1.render({"mode": "four_things", "instance_id": "B_0"})
    st.markdown("## C")
    m2.render({"mode": "loc_or_value", "instance_id": "A_0"})       # same instance id, different component + mode
    st.session_state["_done"] = {"A_m1": m1.is_complete("A_0"), "B_m1": m1.is_complete("B_0"), "A_m2": m2.is_complete("A_0")}


def _k(inst, name, suffix):
    return f"{inst}_a10_{name}_{suffix}"


at = AppTest.from_function(_two_instances_app, default_timeout=90)
at.run()
c.check("A1: two instances of the same stage (and another stage reusing an instance id) render without a duplicate-widget error", not at.exception, str(at.exception))
keys = [w.key for kind in ("selectbox", "multiselect", "button") for w in getattr(at, kind)]
c.check("A2: every widget key is unique and carries its instance namespace", len(keys) == len(set(keys)) and all("_a10_" in k for k in keys if k), str(len(keys)))

for k, ans in enumerate(TRUTH, 1):
    at.selectbox(key=_k("A_0", "four", f"item{k}")).select(ans)
at.button(key=_k("A_0", "four", "check")).click().run()
root = at.session_state["cc_arc10_state"]
c.check("B1: solving instance A completes A only (B, and the same-id stage of ANOTHER component, stay incomplete)", at.session_state["_done"] == {"A_m1": True, "B_m1": False, "A_m2": False}, str(at.session_state["_done"]))
c.check("B2: A's task state is solved; B's task state exists but is unsolved", root["A_0"]["four"]["solved"] is True and root.get("B_0", {}).get("four", {}).get("solved") is False)
c.check("B3: B's widgets are still unanswered after A was solved", at.selectbox(key=_k("B_0", "four", "item1")).value is None)
extra = sorted(k for k in at.session_state.filtered_state if k.startswith("cc_arc10") and k != "cc_arc10_state" and not k.endswith("_instances"))
c.check("B4: the namespaced root is the ONLY Arc 10 state key (besides the shared interaction tracker's per-namespace instance sets)", not extra, str(extra))

for k, ans in enumerate(TRUTH, 1):
    at.selectbox(key=_k("B_0", "four", f"item{k}")).select(ans if k != 3 else "location")
at.button(key=_k("B_0", "four", "check")).click().run()
root = at.session_state["cc_arc10_state"]
caps = " ".join(x.value for x in at.caption)
c.check("C1: a wrong answer on B leaves B unsolved", root["B_0"]["four"]["solved"] is False)
c.check("C2: the wrong item is marked ✗ with a principle; the right ones ✓", "[item3:✗]" in caps and "[item1:✓]" in caps)
c.check("C3: the feedback for the wrong item does not simply state the right answer", "[item3:✗] storage object" not in caps)
at.run()
c.check("C4: a plain rerun preserves A's solved state and B's recorded verdicts", at.session_state["cc_arc10_state"]["A_0"]["four"]["solved"] is True and "[item3:✗]" in " ".join(x.value for x in at.caption))

for _ in range(3):
    at.button(key=_k("B_0", "four", "check")).click().run()
c.check("D1: re-submitting the SAME wrong draft does not count as a new attempt", at.session_state["cc_arc10_state"]["B_0"]["four"]["fails"] == 1, str(at.session_state["cc_arc10_state"]["B_0"]["four"]["fails"]))


def _track_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc10_m1_home as m1
    from components.compiler_construction import cc_arc10_m2_values as m2
    from components.compiler_construction import cc_arc10_ui as u
    u.mark_done("T_0", "cc_arc10_m1")
    st.session_state["_r"] = [m1.is_complete("T_0"), m2.is_complete("T_0"), m1.is_complete("T_1")]


t = AppTest.from_function(_track_app, default_timeout=30)
t.run()
c.check("E1: mark_done is scoped by (instance, namespace): other namespaces and instances stay incomplete", t.session_state["_r"] == [True, False, False], str(t.session_state["_r"]))
c.check("E2: ns_key is deterministic, instance-scoped, and carries the arc marker", ui.ns_key("A", "n", "s") == "A_a10_n_s" and ui.ns_key("A", "n", "s") != ui.ns_key("B", "n", "s"))


# placement drafts in one instance never appear in another instance of the same stage
def _map_two_app() -> None:
    from components.compiler_construction import cc_arc10_m3_map as m3
    m3.render({"mode": "allocate_symbols", "instance_id": "X_0"})
    m3.render({"mode": "allocate_symbols", "instance_id": "Y_0"})


mt = AppTest.from_function(_map_two_app, default_timeout=90)
mt.run()
c.check("F1: two placement tasks on one page render without key collisions", not mt.exception, str(mt.exception))
first = [s for s in mt.selectbox if (s.key or "").startswith("X_0_a10_sym_frame_")][0]
first.select("F0")
mt.run()
c.check("F2: choosing in X leaves the same widget in Y unset", [s for s in mt.selectbox if (s.key or "").startswith("Y_0_a10_sym_frame_")][0].value is None)
c.check("F3: a draft selection commits nothing (no placed result, no solved flag) until Check", mt.session_state["cc_arc10_state"].get("X_0", {}).get("sym", {}).get("placed") is None)


# the capstone reads only ITS OWN mission's piece state
def _capstone_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc10_audit_harvest as Hh
    from components.compiler_construction import cc_arc10_m8_capstone as m8
    root = Hh.capstone_prefill(6)
    root["CC-10.7_2"] = root.pop("CC-10.8_2")           # move stage 3's pieces under ANOTHER mission id
    st.session_state["cc_arc10_state"] = root
    m8.render({"mode": "frame_blueprint", "instance_id": "CC-10.8_4"})


t = AppTest.from_function(_capstone_app, default_timeout=60)
t.run()
c.check("G1: moving a piece's state under another mission id leaves the dependent capstone stage locked (it names the missing stage)", not t.exception and any("10.8.3" in i.value for i in t.info), str([i.value for i in t.info]))
c.check("G2: no frame blueprint rows are shown while a piece is missing", not t.dataframe)
c.finish()
