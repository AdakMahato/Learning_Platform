"""Arc 14 page-level integration tests (real AppTest page scripts - NOT a live browser): course discovery, registry resolution, the four Sandbox
tools through the GENERIC Sandbox path (including hostile custom input and two instances side by side), course switching CC -> other -> CC, and the
generic Missions / Concepts / Sandbox / Progress pages for compiler_construction.

Run via:
    python -m components.compiler_construction.cc_arc14_pages_tests
"""

from __future__ import annotations

import io
import os
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from streamlit.testing.v1 import AppTest

from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc14 pages")
MISSION_IDS = [f"CC-14.{i}" for i in range(1, 9)]
TOOLS = ("cc_forgecpu_instruction_lab", "cc_instruction_selection_studio", "cc_register_pressure_lab", "cc_backend_rescue_bench")
SOURCE_TOOLS = TOOLS[1:]


def _courses_and_registry() -> None:
    from core.course_loader import discover_courses, load_course
    from core.mission_loader import load_mission
    from core.concept_registry import get_concept_registry, validate_registry
    from components.visualization_registry import is_registered, SANDBOX_CATALOG

    ids = {x.id for x in discover_courses()}
    c.check("all five courses remain discoverable", {"compiler_construction", "computer_architecture", "computer_networks", "machine_learning", "theory_of_computation"} <= ids, str(ids))
    cc = load_course("compiler_construction")
    start = cc.mission_order.index("CC-14.1")
    c.check("Arc 14 missions follow Arc 13 in order, at the end of the course", cc.mission_order[start:start + 8] == MISSION_IDS and cc.mission_order[start - 1] == "CC-13.8")
    c.check("every Arc 14 stage component is registered", all(is_registered(s["component"]) for m in MISSION_IDS for s in load_mission("compiler_construction", m).stages if s["type"] == "visualization"))
    c.check("every Arc 14 mission has 12 gated interactive stages and one completion stage",
            all(len(load_mission("compiler_construction", m).stages) == 13 and all(s.get("require_completion") for s in load_mission("compiler_construction", m).stages[:12]) for m in MISSION_IDS))
    res = validate_registry(cc)
    c.check("compiler_construction's concept registry validates", res["valid"] and res["issues"] == [], str(res["issues"][:3]))
    concepts, _ = get_concept_registry(cc)
    n11 = [x for x in concepts if x["id"].startswith("cc14_")]
    c.check("Arc 14 has 54 concepts in 7 categories", len(n11) == 54 and len({x["category"] for x in n11}) == 7, str(len(n11)))
    c.check("the four Arc 14 Sandbox tools are cataloged for compiler_construction only",
            all(sum(1 for e in SANDBOX_CATALOG if e["id"] == t) == 1 and any(e["id"] == t and e["course_id"] == "compiler_construction" for e in SANDBOX_CATALOG) for t in TOOLS)
            and sum(1 for e in SANDBOX_CATALOG if e["component_id"] == "cc_arc14_sandbox") == 4)
    for other in ("computer_networks", "machine_learning", "computer_architecture", "theory_of_computation"):
        oc = load_course(other)
        oconcepts, _ = get_concept_registry(oc)
        c.check(f"course isolation: {other} lists no Arc 14 concepts", not any(x["id"].startswith("cc14_") for x in oconcepts))
        c.check(f"course isolation: {other} lists no Arc 14 Sandbox tools", not any(e["course_id"] == other and e["id"] in TOOLS for e in SANDBOX_CATALOG))
        c.check(f"course isolation: {other}'s mission order has no Arc 14 mission", not any(m.startswith("CC-14") for m in oc.mission_order))


def _sandbox_app() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course as _lc
    from components.visualization_registry import get_sandbox_entry, render_visualization
    set_active_course(_lc("compiler_construction"))
    entry = get_sandbox_entry(_lc("compiler_construction"), st.session_state["_t_tool"])
    render_visualization(entry["component_id"], {**entry.get("config", {}), "instance_id": f"sandbox_{entry['id']}"})


def _sandbox_checks() -> None:
    for t in TOOLS:
        at = AppTest.from_function(_sandbox_app, default_timeout=90)
        at.session_state["_t_tool"] = t
        at.run()
        c.check(f"Sandbox '{t}' renders through the generic path without exception", not at.exception, str(at.exception))
        if t in SOURCE_TOOLS:
            key = f"sandbox_{t}_a14_example"
            all_ok = True
            for opt in list(at.selectbox(key=key).options):
                at.selectbox(key=key).select(opt).run()
                all_ok = all_ok and not at.exception
            c.check(f"Sandbox '{t}' renders every example program", all_ok, str(at.exception))
            at.selectbox(key=key).select("(write my own ForgeLang program)").run()
            for label, junk in (("a syntactically invalid program", "int x = ;"), ("an empty program", ""), ("a semantically invalid program", "int x = true;\nprint(y);"),
                                ("a deeply nested near-limit program", "{ " * 40 + "print(1);" + " }" * 40), ("an over-long program", "print(1);\n" * 400),
                                ("a program with unusual characters", "print(1);\n# \u0000 ‮ \"'`${}\\"), ("a division by zero", "print(1 / 0);"),
                                ("a program with a huge literal", "print(" + "9" * 300 + ");"), ("a program with more than eighty basic blocks", chr(10).join("if (true) { print(1); }" for _ in range(60))), ("a program that shadows a name repeatedly", "int x = 1; { int x = 2; { int x = 3; print(x); } }"), ("a program with a runtime fault", "print(1 / 0);")):
                at.text_area(key=f"sandbox_{t}_a14_custom").set_value(junk)
                at.run()
                c.check(f"Sandbox '{t}' survives {label}", not at.exception, str(at.exception))
        else:
            key = f"sandbox_{t}_a14_preset"
            all_ok = True
            for opt in list(at.selectbox(key=key).options):
                at.selectbox(key=key).select(opt).run()
                all_ok = all_ok and not at.exception
            c.check(f"Sandbox '{t}' renders every preset listing", all_ok, str(at.exception))
            for label, junk in (("an invalid instruction", "ADD R0, R1"), ("an unknown opcode", "FROB R0"), ("an unknown register", "LI R9, 1"), ("an undefined label", "JMP Nowhere"), ("a listing over the line limit", "LI R0, 1\n" * 100),
                                ("unusual characters", "LI R0, 1 ; \u0000 \u202e \"'`${}"), ("an infinite loop", "L:\nJMP L"), ("a huge immediate", "LI R0, " + "9" * 300), ("only whitespace", "   \n  ")):
                at.selectbox(key=key).select("(write my own)").run()
                at.text_area(key=f"sandbox_{t}_a14_src_(write my own)").set_value(junk)
                at.run()
                c.check(f"Sandbox '{t}' survives {label}", not at.exception, str(at.exception))

    def iso() -> None:
        import streamlit as st
        from core.course_context import set_active_course
        from core.course_loader import load_course as _lc
        from components.visualization_registry import render_visualization
        set_active_course(_lc("compiler_construction"))
        render_visualization("cc_arc14_sandbox", {"mode": "instruction_selection_studio", "instance_id": "iso_A"})
        render_visualization("cc_arc14_sandbox", {"mode": "instruction_selection_studio", "instance_id": "iso_B"})
        st.session_state["_t_touched"] = list(st.session_state.get("mission_states", {}).keys())

    at = AppTest.from_function(iso, default_timeout=90)
    at.run()
    c.check("two Sandbox instances render side by side without key collisions", not at.exception, str(at.exception))
    if not at.exception:
        c.check("Sandbox rendering never creates mission progress", at.session_state["_t_touched"] == [])
        state = at.session_state["cc_arc14_state"] if "cc_arc14_state" in at.session_state else {}
        c.check("Sandbox state lives only under sandbox-style instance ids in cc_arc14_state", set(state) <= {"iso_A", "iso_B"})
        c.check("Sandbox rendering never writes to the Incident Log", "cc_incident_log" not in at.session_state or not at.session_state["cc_incident_log"].get("incidents"))


def _course_switch() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course as _lc
    from core.mission_loader import load_mission as _lm
    from core.mission_engine import render_mission as _rm
    from core import persistence as p
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    cc = _lc("compiler_construction")
    set_active_course(cc)
    p.run_persistence_lifecycle(cc)
    _rm(_lm("compiler_construction", "CC-14.1"), cc)
    st.session_state["_t_a"] = "CC-14.1" in st.session_state.get("mission_states", {})
    for other in ("theory_of_computation", "machine_learning", "computer_networks", "computer_architecture"):
        oc = _lc(other)
        set_active_course(oc)
        p.run_persistence_lifecycle(oc)
        st.session_state[f"_t_b_{other}"] = "CC-14.1" not in st.session_state.get("mission_states", {})
        set_active_course(cc)
        p.run_persistence_lifecycle(cc)
    st.session_state["_t_c"] = "CC-14.1" in st.session_state.get("mission_states", {})


def _switch_checks() -> None:
    at = AppTest.from_function(_course_switch, default_timeout=90)
    at.run()
    c.check("course-switch flow ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        c.check("Arc 14 mission state recorded before switching (CC -> other -> CC)", s["_t_a"])
        c.check("switching to ToC / ML / CN / CA does not carry Arc 14 mission state", all(s[f"_t_b_{o}"] for o in ("theory_of_computation", "machine_learning", "computer_networks", "computer_architecture")))
        c.check("switching back restores Arc 14 mission state", s["_t_c"])


def _page_checks() -> None:
    from core.mission_loader import load_mission
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

    def page(name: str, **state):
        at = AppTest.from_file(os.path.join(root, "pages", name), default_timeout=120)
        at.session_state["_active_course_id"] = "compiler_construction"
        for k, v in state.items():
            at.session_state[k] = v
        at.run()
        return at

    def text(at) -> str:
        return " ".join([m.value for m in at.markdown] + [x.value for x in at.caption] + [h.value for h in at.header] + [s.value for s in at.subheader])

    first = {m: load_mission("compiler_construction", m).stages[0]["title"] for m in MISSION_IDS}
    at = page("missions.py")
    keys = {b.key for b in at.button}
    c.check("Missions page catalog offers all eight Arc 14 missions", not at.exception and all(f"missions_open_CC-14.{i}" in keys for i in range(1, 9)), str(at.exception))
    at.button(key="missions_open_CC-14.3").click().run()
    c.check("Missions page: opening CC-14.3 from the catalog starts its first stage", not at.exception and first["CC-14.3"] in text(at), str(at.exception))
    for m in ("CC-14.1", "CC-14.8"):
        at = page("missions.py", viewing_mission_id=m)
        c.check(f"Missions page opens {m} at its first stage through the generic engine", not at.exception and first[m] in text(at), str(at.exception))

    at = page("concepts.py")
    c.check("Concepts page renders for compiler_construction", not at.exception, str(at.exception))
    try:
        at.button(key="browse_open_cc14_spill").click().run()
        labels = " | ".join(bt.label for bt in at.button)
        c.check("Concepts page: opening 'Spill' shows its linked experiences and Sandbox tools", not at.exception and "Register Pressure Lab" in labels and "Survive Register Pressure" in labels, str(at.exception))
    except KeyError:
        c.check("Concepts page: the Arc 14 'Spill' concept has a browse entry", False)

    at = page("sandbox.py")
    c.check("Sandbox page renders for compiler_construction", not at.exception, str(at.exception))
    at.text_input(key="sandbox_search_query").set_value("Register Pressure Lab")
    at.run()
    try:
        at.button(key="sandbox_open_cc_register_pressure_lab").click().run()
        c.check("Sandbox page: opening the Register Pressure Lab renders the real tool (namespaced picker exists)", not at.exception and at.selectbox(key="sandbox_cc_register_pressure_lab_a14_example") is not None, str(at.exception))
    except KeyError:
        c.check("Sandbox page: the Register Pressure Lab card is discoverable by search", False)

    at = page("progress.py")
    c.check("Progress page renders Arc 14 in the arc list", not at.exception and "Arc 14" in text(at), str(at.exception))

    for other in ("machine_learning", "computer_networks"):
        at = AppTest.from_file(os.path.join(root, "pages", "concepts.py"), default_timeout=120)
        at.session_state["_active_course_id"] = other
        at.run()
        c.check(f"Concepts page for {other} shows no Arc 14 content", not at.exception and "Compiler Rescue Operation" not in text(at) and not any("cc14_" in (b.key or "") for b in at.button), str(at.exception))


_courses_and_registry()
_sandbox_checks()
_switch_checks()
_page_checks()
c.finish()
