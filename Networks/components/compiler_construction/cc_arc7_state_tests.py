"""Arc 7 state-isolation tests (Part 45/95): two independent instances of the
same visual/tool/task must not share or overwrite each other's state, and
instance state must be namespaced under the single `cc_arc7_state` root.

Run via:
    python -m components.compiler_construction.cc_arc7_state_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

_total = 0
_failures: list[str] = []


def _check(name: str, condition: bool, detail: str = "") -> None:
    global _total
    _total += 1
    if not condition:
        _failures.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _appest_two_sandbox_instances() -> None:
    import streamlit as st
    from components.visualization_registry import render_visualization
    mode = st.session_state["_t_mode"]
    render_visualization("cc_arc7_sandbox", {"mode": mode, "instance_id": "iso_A"})
    render_visualization("cc_arc7_sandbox", {"mode": mode, "instance_id": "iso_B"})


def _appest_two_task_instances() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc7_ui as ui
    items = [ui.Item("Pick the type:", ("int", "bool"), "int", "Read the declaration.")]
    st.markdown("A")
    ui.choice_task("task_A", "t", items)
    st.markdown("B")
    ui.choice_task("task_B", "t", items)
    pitems = [ui.PItem("Predict:", ("x", "y"), "x")]
    ui.prediction_task("pred_A", "p", pitems)
    ui.prediction_task("pred_B", "p", pitems)


def _appest_two_mission_instances() -> None:
    import streamlit as st
    from components.visualization_registry import render_visualization
    render_visualization("cc_arc7_m4_types", {"mode": "arithmetic_test", "instance_id": "lab_A"})
    render_visualization("cc_arc7_m4_types", {"mode": "arithmetic_test", "instance_id": "lab_B"})
    render_visualization("cc_arc7_m8_capstone", {"mode": "run_analyzer", "instance_id": "CC-7.8_6"})
    render_visualization("cc_arc7_m8_capstone", {"mode": "run_analyzer", "instance_id": "OTHER-7.8_6"})


def _run() -> None:
    from streamlit.testing.v1 import AppTest

    for mode, select_key in (("symbol_table_workshop", "example"), ("scope_explorer", "example"), ("semantic_analyzer_lab", "example")):
        at = AppTest.from_function(_appest_two_sandbox_instances, default_timeout=60)
        at.session_state["_t_mode"] = mode
        at.run()
        _check(f"{mode}: two instances render together without exception or duplicate-key errors", not at.exception, str(at.exception))
        if at.exception:
            continue
        a_key, b_key = f"iso_A_a7_{select_key}", f"iso_B_a7_{select_key}"
        a = at.selectbox(key=a_key)
        b_before = at.selectbox(key=b_key).value
        target = next(o for o in a.options if o != a.value)
        a.select(target)
        at.run()
        _check(f"{mode}: changing instance A's source leaves instance B untouched",
               at.selectbox(key=a_key).value == target and at.selectbox(key=b_key).value == b_before)

    at = AppTest.from_function(_appest_two_sandbox_instances, default_timeout=60)
    at.session_state["_t_mode"] = "type_rule_lab"
    at.run()
    _check("type_rule_lab: two instances render together", not at.exception, str(at.exception))
    if not at.exception:
        b_before = at.selectbox(key="iso_B_a7_op").value
        at.selectbox(key="iso_A_a7_op").select("<=")
        at.run()
        _check("type_rule_lab: changing A's operator leaves B's operator unchanged",
               at.selectbox(key="iso_A_a7_op").value == "<=" and at.selectbox(key="iso_B_a7_op").value == b_before)

    at = AppTest.from_function(_appest_two_task_instances, default_timeout=60)
    at.run()
    _check("choice/prediction tasks: two instances render together", not at.exception, str(at.exception))
    if not at.exception:
        at.selectbox(key="task_A_a7_t_item1").select("int")
        at.button(key="task_A_a7_t_check").click().run()
        root = at.session_state["cc_arc7_state"]
        _check("choice_task: solving instance A does not solve instance B", root["task_A"]["t"]["solved"] is True and root.get("task_B", {}).get("t", {}).get("solved") is False)
        at.selectbox(key="pred_A_a7_p_item1").select("y")
        at.button(key="pred_A_a7_p_commit").click().run()
        root = at.session_state["cc_arc7_state"]
        _check("prediction_task: committing instance A leaves B uncommitted (and its widgets enabled)",
               root["pred_A"]["p"]["committed"] is not None and root["pred_B"]["p"]["committed"] is None and not at.selectbox(key="pred_B_a7_p_item1").disabled
               and at.selectbox(key="pred_A_a7_p_item1").disabled)
        _check("task state lives under the namespaced root `cc_arc7_state`; every other key is an instance-namespaced widget key (`<instance>_a7_...`)",
               all("_a7_" in k for k in at.session_state.filtered_state if k.startswith(("task_", "pred_"))) and "cc_arc7_state" in at.session_state.filtered_state)

    at = AppTest.from_function(_appest_two_mission_instances, default_timeout=60)
    at.run()
    _check("mission components: two instances of the same mode render together", not at.exception, str(at.exception))
    if not at.exception:
        at.selectbox(key="lab_A_a7_arith_left").select("bool")
        at.run()
        _check("type-lab stage: instance A's operand choice does not move instance B's",
               at.selectbox(key="lab_A_a7_arith_left").value == "bool" and at.selectbox(key="lab_B_a7_arith_left").value == "int")
        at.button(key="OTHER-7.8_6_a7_run").click().run()
        root = at.session_state["cc_arc7_state"]
        _check("mission-stage state is keyed by instance (run one capstone stage instance, not the other)",
               root["OTHER-7.8_6"].get("ran") is True and not root.get("CC-7.8_6", {}).get("ran"))

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


_run()
