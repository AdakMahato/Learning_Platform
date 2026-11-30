"""Arc 8 page-level integration tests (real AppTest page scripts - NOT a live browser): course discovery, registry
resolution, the four Sandbox tools through the GENERIC Sandbox path (including hostile custom input and two
instances side by side), course switching CC -> ToC -> CC, and the generic Missions / Concepts / Sandbox /
Progress pages for compiler_construction.

Run via:
    python -m components.compiler_construction.cc_arc8_pages_tests
"""

from __future__ import annotations

import io
import os
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from streamlit.testing.v1 import AppTest

from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc8 pages")
MISSION_IDS = [f"CC-8.{i}" for i in range(1, 9)]
TOOLS = ("cc_attribute_grammar_workshop", "cc_environment_flow_lab", "cc_dependency_graph_studio", "cc_attribute_evaluation_lab")


def _courses_and_registry() -> None:
    from core.course_loader import discover_courses, load_course
    from core.mission_loader import load_mission
    from core.concept_registry import get_concept_registry, validate_registry
    from components.visualization_registry import is_registered, SANDBOX_CATALOG

    ids = {x.id for x in discover_courses()}
    c.check("all five courses remain discoverable", {"compiler_construction", "computer_architecture", "computer_networks", "machine_learning", "theory_of_computation"} <= ids, str(ids))
    cc = load_course("compiler_construction")
    start = cc.mission_order.index("CC-8.1")
    c.check("Arc 8 missions follow Arc 7 in order; Arc 9 (CC-9.1..9.8) now follows them at the end of the course", cc.mission_order[start:start + 8] == MISSION_IDS and cc.mission_order[start - 1] == "CC-7.8"
            and cc.mission_order[start + 8:] == [f"CC-9.{i}" for i in range(1, 9)] + [f"CC-10.{i}" for i in range(1, 9)] + [f"CC-11.{i}" for i in range(1, 9)] + [f"CC-12.{i}" for i in range(1, 9)] + [f"CC-13.{i}" for i in range(1, 9)] + [f"CC-14.{i}" for i in range(1, 9)])
    c.check("every Arc 8 stage component is registered", all(is_registered(s["component"]) for m in MISSION_IDS for s in load_mission("compiler_construction", m).stages if s["type"] == "visualization"))
    res = validate_registry(cc)
    c.check("compiler_construction's concept registry validates", res["valid"] and res["issues"] == [], str(res["issues"][:3]))
    concepts, _ = get_concept_registry(cc)
    c.check("Arc 8 has 43 concepts in 5 categories", len([x for x in concepts if x["id"].startswith("cc8_")]) == 43 and len({x["category"] for x in concepts if x["id"].startswith("cc8_")}) == 5)
    c.check("the four Arc 8 Sandbox tools are cataloged for compiler_construction only", all(sum(1 for e in SANDBOX_CATALOG if e["id"] == t) == 1 and any(e["id"] == t and e["course_id"] == "compiler_construction" for e in SANDBOX_CATALOG) for t in TOOLS))
    for other in ("computer_networks", "machine_learning", "computer_architecture", "theory_of_computation"):
        oc = load_course(other)
        oconcepts, _ = get_concept_registry(oc)
        c.check(f"course isolation: {other} lists no Arc 8 concepts", not any(x["id"].startswith("cc8_") for x in oconcepts))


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
        sel = at.selectbox(key=f"sandbox_{t}_a8_example")
        sel.select("(write my own program)")
        at.run()
        for label, junk, expect_warning in (("a syntactically invalid program", "int x = ;", True), ("an empty program", "", False),
                                            ("a semantically invalid program", "int x = true;\nprint(y);", False), ("a deeply nested near-limit program", "{ " * 40 + "print(1);" + " }" * 40, False)):
            at.text_area(key=f"sandbox_{t}_a8_custom").set_value(junk)
            at.run()
            c.check(f"Sandbox '{t}' survives {label}", not at.exception and (not expect_warning or any("Not analyzed" in w.value for w in at.warning)), str(at.exception))

    def iso() -> None:
        import streamlit as st
        from core.course_context import set_active_course
        from core.course_loader import load_course as _lc
        from components.visualization_registry import render_visualization
        set_active_course(_lc("compiler_construction"))
        render_visualization("cc_arc8_sandbox", {"mode": "dependency_graph_studio", "instance_id": "iso_A"})
        render_visualization("cc_arc8_sandbox", {"mode": "dependency_graph_studio", "instance_id": "iso_B"})
        st.session_state["_t_touched"] = list(st.session_state.get("mission_states", {}).keys())

    at = AppTest.from_function(iso, default_timeout=90)
    at.run()
    c.check("two Sandbox instances render side by side without key collisions", not at.exception, str(at.exception))
    if not at.exception:
        c.check("Sandbox rendering never creates mission progress", at.session_state["_t_touched"] == [])
        at.selectbox(key="iso_A_a8_op").select("add")
        at.selectbox(key="iso_A_a8_from").select("N2.type")
        at.selectbox(key="iso_A_a8_to").select("N3.type").run()
        at.button(key="iso_A_a8_apply").click().run()
        a = [x.value for x in at.caption if " instances · " in x.value]
        c.check("a draft edit in Sandbox instance A does not leak into instance B (A reports a cycle, B still acyclic)", len(a) == 2 and "cycles: 1" in a[0] and "cycles: 0" in a[1], str(a))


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
    _rm(_lm("compiler_construction", "CC-8.1"), cc)
    st.session_state["_t_a"] = "CC-8.1" in st.session_state.get("mission_states", {})
    for other in ("theory_of_computation", "machine_learning", "computer_networks"):
        oc = _lc(other)
        set_active_course(oc)
        p.run_persistence_lifecycle(oc)
        st.session_state[f"_t_b_{other}"] = "CC-8.1" not in st.session_state.get("mission_states", {})
        set_active_course(cc)
        p.run_persistence_lifecycle(cc)
    st.session_state["_t_c"] = "CC-8.1" in st.session_state.get("mission_states", {})


def _switch_checks() -> None:
    at = AppTest.from_function(_course_switch, default_timeout=90)
    at.run()
    c.check("course-switch flow ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        c.check("Arc 8 mission state recorded before switching (CC -> other -> CC)", s["_t_a"])
        c.check("switching to ToC / ML / CN does not carry Arc 8 mission state", all(s[f"_t_b_{o}"] for o in ("theory_of_computation", "machine_learning", "computer_networks")))
        c.check("switching back restores Arc 8 mission state", s["_t_c"])


def _page_checks() -> None:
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

    at = page("missions.py")
    keys = {b.key for b in at.button}
    c.check("Missions page catalog offers all eight Arc 8 missions", not at.exception and all(f"missions_open_CC-8.{i}" in keys for i in range(1, 9)), str(at.exception))
    at.button(key="missions_open_CC-8.3").click().run()
    c.check("Missions page: opening CC-8.3 from the catalog starts its first stage", not at.exception and "The Bottom-Up Problem" in text(at), str(at.exception))
    at = page("missions.py", viewing_mission_id="CC-8.1")
    c.check("Missions page opens CC-8.1 at its first stage through the generic engine", not at.exception and "The Fact Is Missing" in text(at), str(at.exception))
    at = page("missions.py", viewing_mission_id="CC-8.8")
    c.check("Missions page opens the capstone CC-8.8", not at.exception and "Review Briefing" in text(at), str(at.exception))

    at = page("concepts.py")
    c.check("Concepts page renders for compiler_construction", not at.exception, str(at.exception))
    try:
        at.button(key="browse_open_cc8_attribute_instance").click().run()
        t = text(at)
        labels = " | ".join(bt.label for bt in at.button)
        c.check("Concepts page: opening 'Attribute Instance' shows its linked experiences and Sandbox tools",
                not at.exception and all(x in labels for x in ("The Missing Context", "Put a Fact on the Tree", "Draw the Dependency Graph", "Attribute Grammar Workshop", "Dependency Graph Studio")), str(at.exception) + labels[:200])
    except KeyError:
        c.check("Concepts page: the Arc 8 'Attribute Instance' concept has a browse entry", False)

    at = page("sandbox.py")
    c.check("Sandbox page renders for compiler_construction", not at.exception, str(at.exception))
    at.text_input(key="sandbox_search_query").set_value("Dependency Graph Studio")
    at.run()
    try:
        at.button(key="sandbox_open_cc_dependency_graph_studio").click().run()
        c.check("Sandbox page: opening the Dependency Graph Studio renders the real tool (namespaced picker exists)",
                not at.exception and at.selectbox(key="sandbox_cc_dependency_graph_studio_a8_example") is not None, str(at.exception))
    except KeyError:
        c.check("Sandbox page: the Dependency Graph Studio card is discoverable by search", False)

    at = page("progress.py")
    c.check("Progress page renders Arc 8 in the arc list", not at.exception and "Arc 8" in text(at), str(at.exception))

    for other in ("machine_learning", "computer_networks"):
        at = AppTest.from_file(os.path.join(root, "pages", "concepts.py"), default_timeout=120)
        at.session_state["_active_course_id"] = other
        at.run()
        c.check(f"Concepts page for {other} shows no Arc 8 content", not at.exception and "Attribute Instance" not in text(at) and not any("cc8_" in (b.key or "") for b in at.button), str(at.exception))


_courses_and_registry()
_sandbox_checks()
_switch_checks()
_page_checks()
c.finish()
