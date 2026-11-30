"""Arc 15 Sandbox tests: the ten Sandbox tools render from their catalog entries, handle malformed input, keep their own instance state, and never
complete a Learn stage or write to the Case File (Sandbox is experimentation, not progress).

Run via:  python -m components.theory_of_computation.toc_arc15_sandbox_tests
"""

from __future__ import annotations

import sys

from streamlit.testing.v1 import AppTest

from components import visualization_registry as vr

_passed = _failed = 0
IDS = ["toc_recognizer_behavior_lab", "toc_decision_race_lab", "toc_halting_oracle_lab", "toc_diagonal_machine_lab", "toc_reduction_forge", "toc_pcp_domino_lab",
       "toc_pcp_reduction_microscope", "toc_rice_property_microscope", "toc_computability_boundary_lab", "toc_undecidability_case_files"]
MODULES = {"tm_recognizer_behavior_lab": "tm_recognizer_behavior_lab", "tm_decision_race_lab": "tm_decision_race_lab", "tm_halting_oracle_lab": "tm_halting_oracle_lab",
           "tm_reduction_forge": "tm_reduction_forge", "tm_pcp_domino_lab": "tm_pcp_domino_lab", "tm_rice_property_microscope": "tm_rice_property_microscope",
           "tm_undecidability_case_files": "tm_undecidability_case_files"}


def check(name: str, ok: bool, detail: str = "") -> None:
    global _passed, _failed
    if ok:
        _passed += 1
    else:
        _failed += 1
        print(f"FAIL: {name} {detail}")


def entry(tool_id: str) -> dict:
    return next(e for e in vr.SANDBOX_CATALOG if e["id"] == tool_id)


def run_tool(tool_id: str, cfg_override: dict | None = None) -> AppTest:
    e = entry(tool_id)
    cfg = dict(e["config"], **(cfg_override or {}))
    src = f"from components.theory_of_computation import {e['component_id']} as lab\nlab.render({cfg!r})\n"
    at = AppTest.from_string(src, default_timeout=120)
    at.run()
    return at


def test_render_all() -> None:
    for tool in IDS:
        e = entry(tool)
        at = run_tool(tool)
        check(f"{tool}: renders from its catalog config", not at.exception, str([x.value for x in at.exception][:1]))
        check(f"{tool}: no 'Unknown' mode error", not any("Unknown" in x.value for x in at.error))
        mod = e["component_id"]
        key = f"{mod}_instances"
        check(f"{tool}: rendering marks no Learn instance", not (key in at.session_state and at.session_state[key]))
        check(f"{tool}: the sandbox instance id is the tool's own", e["config"]["instance_id"].startswith("sandbox_toc15_"))
        check(f"{tool}: registry reports it incomplete", vr.is_visualization_complete(e["component_id"], e["config"]["instance_id"]) is False)
        case = at.session_state["toc_case_file"] if "toc_case_file" in at.session_state else {}
        inv = [c.get("arc15_investigation") for c in case.values()]
        check(f"{tool}: writes nothing to the Case File", all(not x or not any(x.values()) for x in inv))


def test_inputs() -> None:
    # malformed text input is explained, never ignored and never an exception
    for tool, label in (("toc_recognizer_behavior_lab", "Input (binary; empty is allowed)"), ("toc_reduction_forge", "Input w (binary)"), ("toc_decision_race_lab", "Input (binary)"),
                        ("toc_pcp_reduction_microscope", "Input for the block-of-1s machine (binary)")):
        at = run_tool(tool)
        target = next((t for t in at.text_input if t.label == label), None)
        check(f"{tool}: has the input box", target is not None, str([t.label for t in at.text_input]))
        if target is None:
            continue
        target.set_value("1x2").run()
        check(f"{tool}: a non-binary input is explained", any("only the symbols 0 and 1" in x.value for x in at.error) and not at.exception)
        target.set_value("").run()
        check(f"{tool}: the empty input is accepted", not at.exception and not at.error)
    at = run_tool("toc_decision_race_lab")
    next(t for t in at.text_input if t.label.startswith("Schedule")).set_value("AXB").run()
    check("race lab: a bad schedule is explained", any("letters A and B" in x.value for x in at.error) and not at.exception)
    at = run_tool("toc_pcp_domino_lab")
    at.radio[0].set_value("eight-domino long instance").run()
    at.slider[0].set_value(9).run()
    check("PCP lab: the deepest bound renders", not at.exception)
    at.select_slider[0].set_value(20).run()
    check("PCP lab: the smallest budget reports a truncated search", "SEARCH_TRUNCATED" in " ".join(m.value for m in at.markdown) and not at.exception)
    at = run_tool("toc_halting_oracle_lab")
    at.radio[0].set_value("DOES NOT HALT").run()
    check("oracle lab: the other branch renders", "DOES NOT HALT" in " ".join(m.value for m in at.markdown) and not at.exception)


def test_isolation() -> None:
    # two different instance ids keep separate widget state, and a sandbox never touches a mission's instance map
    a = run_tool("toc_recognizer_behavior_lab", {"instance_id": "sandbox_toc15_A"})
    b = run_tool("toc_recognizer_behavior_lab", {"instance_id": "sandbox_toc15_B"})
    ka = {x.key for x in a.text_input}
    kb = {x.key for x in b.text_input}
    check("widget keys are scoped to the instance", ka and kb and not (ka & kb), f"{ka} {kb}")
    for tool in ("toc_decision_race_lab", "toc_reduction_forge", "toc_rice_property_microscope", "toc_pcp_domino_lab", "toc_undecidability_case_files"):
        at = run_tool(tool)
        for b in at.button:
            b.click()
        at.run()
        learn = {k: at.session_state[k] for k in at.session_state.filtered_state if k.endswith("_instances")}
        check(f"{tool}: pressing every button leaves Learn untouched", not any(learn.values()) and not at.exception, str(learn))
    src = ("from components.theory_of_computation import tm_rice_property_microscope as lab\nimport streamlit as st\n"
           "lab.render({'mode': 'sandbox_explore', 'instance_id': 'sandbox_toc15_rice'})\n")
    at = AppTest.from_string(src, default_timeout=120)
    at.run()
    at.selectbox[0].select_index(3).run() if hasattr(at.selectbox[0], "select_index") else at.selectbox[0].set_value(at.selectbox[0].options[3]).run()
    check("rice sandbox: changing the property re-renders without marking completion", not at.exception and not any(k.endswith("_instances") and at.session_state[k] for k in at.session_state.filtered_state if k.endswith("_instances")))


def test_catalog_text() -> None:
    for tool in IDS:
        e = entry(tool)
        blob = (e["description"] + " " + e["how_to_use"]).lower()
        check(f"{tool}: no preview of the final investigation", "capstone" not in blob and "arc 16" not in blob)
        check(f"{tool}: description and how-to are filled in", len(e["description"]) > 20 and len(e["how_to_use"]) > 20)


def main() -> int:
    for t in (test_render_all, test_inputs, test_isolation, test_catalog_text):
        t()
    print(f"\n{_passed}/{_passed + _failed} checks passed.")
    return 1 if _failed else 0


if __name__ == "__main__":
    sys.exit(main())
