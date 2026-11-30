"""Arc 15 interaction tests: the anti-passivity audit, and a fresh-render sweep of every stage.

STATIC audit (AST): every stage function is classified by the interaction primitives it uses. A "passive" stage - one whose only interaction is a
single-choice question - is not allowed anywhere; missions 15.3, 15.5 and 15.7 (the audited ones) must also use at least five distinct kinds of
interaction. RUNTIME sweep: all 93 guided stages (as configured by their mission YAML) render in a fresh session without an exception, are NOT
complete at render time, and show at least one interactive widget.

Run via:  python -m components.theory_of_computation.toc_arc15_interaction_tests
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

from core import mission_loader

_passed = _failed = 0
COMP = Path(__file__).resolve().parent
MODULES = {1: "tm_decision_lab", 2: "tm_recognizer_behavior_lab", 3: "tm_decision_race_lab", 4: "tm_halting_oracle_lab", 5: "tm_reduction_forge", 6: "tm_pcp_domino_lab",
           "7": "tm_rice_property_microscope", 8: "tm_undecidability_case_files"}
MODULES = {1: "tm_decision_lab", 2: "tm_recognizer_behavior_lab", 3: "tm_decision_race_lab", 4: "tm_halting_oracle_lab", 5: "tm_reduction_forge", 6: "tm_pcp_domino_lab",
           7: "tm_rice_property_microscope", 8: "tm_undecidability_case_files"}

KINDS = {"choose": "choose", "choose_many": "choose_many", "numeric": "numeric", "predict": "predict", "tally": "tally", "classify_rows": "classify", "order_steps": "order",
         "rule_table_builder": "builder", "_builder": "builder"}
WIDGETS = {"button": "button", "selectbox": "select", "select_slider": "slider", "slider": "slider", "number_input": "number", "text_input": "text", "checkbox": "checkbox", "radio": "radio"}


def check(name: str, ok: bool, detail: str = "") -> None:
    global _passed, _failed
    if ok:
        _passed += 1
    else:
        _failed += 1
        print(f"FAIL: {name} {detail}")


def stage_functions(mod: str) -> dict:
    """{function name: set of interaction kinds} for every function that reads its instance id (a stage or a stage helper)."""
    tree = ast.parse((COMP / f"{mod}.py").read_text(encoding="utf-8"))
    out = {}
    for fn in [n for n in tree.body if isinstance(n, ast.FunctionDef)]:
        calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call)]
        if not any(isinstance(c.func, ast.Name) and c.func.id == "_iid" for c in calls):
            continue
        kinds = set()
        for c in calls:
            f = c.func
            name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
            if name in KINDS:
                kinds.add(KINDS[name])
            elif isinstance(f, ast.Attribute) and name in WIDGETS and isinstance(f.value, (ast.Name, ast.Attribute)) and ast.unparse(f.value) in ("st", "c1", "c2", "c3", "cols[0]", "cols[1]", "cols[2]"):
                kinds.add(WIDGETS[name])
            elif isinstance(f, ast.Attribute) and name in WIDGETS and isinstance(f.value, ast.Subscript):
                kinds.add(WIDGETS[name])
        out[fn.name] = kinds
    return out


def test_static() -> None:
    for n, mod in MODULES.items():
        funcs = stage_functions(mod)
        check(f"15.{n}: stage functions found", len(funcs) >= 8, str(len(funcs)))
        for name, kinds in funcs.items():
            doing = kinds - {"choose"}
            check(f"15.{n} {name}: not a bare single-choice stage", bool(doing), str(kinds))
            check(f"15.{n} {name}: has some interaction at all", bool(kinds))
        all_kinds = set().union(*funcs.values())
        if n in (3, 5, 7):
            check(f"15.{n} (audited): at least five distinct kinds of interaction", len(all_kinds) >= 5, str(sorted(all_kinds)))
            stages_with_action = sum(1 for k in funcs.values() if k - {"choose", "choose_many"})
            check(f"15.{n} (audited): every stage involves doing, not only choosing", stages_with_action == len(funcs), f"{stages_with_action}/{len(funcs)}")
    mixed = sum(1 for n, mod in MODULES.items() for k in stage_functions(mod).values() if "choose" in k and (k - {"choose"}))
    check("most stages combine an action with a question (not radio + Check alone)", mixed >= 40, str(mixed))


def test_runtime_sweep() -> None:
    swept = 0
    for n, mod in MODULES.items():
        m = mission_loader.load_mission("theory_of_computation", f"TOC-15.{n}")
        for s in m.stages:
            if s.get("type") == "completion":
                continue
            cfg = s["config"]
            iid, mode = cfg["instance_id"], cfg["mode"]
            src = f"from components.theory_of_computation import {mod} as lab\nlab.render({{'mode': {mode!r}, 'instance_id': {iid!r}}})\n"
            at = AppTest.from_string(src, default_timeout=120)
            at.run()
            swept += 1
            label = f"15.{n} {s['title']}"
            check(f"{label}: renders without an exception", not at.exception, str([e.value for e in at.exception][:1]))
            key = f"{mod}_instances"
            check(f"{label}: not complete at render time", not (key in at.session_state and at.session_state[key].get(iid)))
            widgets = len(at.button) + len(at.radio) + len(at.selectbox) + len(at.slider) + len(at.number_input) + len(at.text_input) + len(at.checkbox) + len(at.select_slider)
            check(f"{label}: shows an interactive widget", widgets > 0)
            check(f"{label}: no 'Unknown mode' error", not any("Unknown" in e.value for e in at.error))
    check("93 stages were swept", swept == 93, str(swept))


def main() -> int:
    test_static()
    test_runtime_sweep()
    print(f"\n{_passed}/{_passed + _failed} checks passed.")
    return 1 if _failed else 0


if __name__ == "__main__":
    sys.exit(main())
