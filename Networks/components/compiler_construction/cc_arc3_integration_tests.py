"""Integration tests for Compiler Construction Arc 3 (Part 55): course
discovery with Arc 3 present, Arc 0/1/2 remaining intact, mission-engine
rendering for every Arc 3 mission, a full real-interaction walkthrough of
CC-3.1, registry validation, course-switch isolation, and every Arc 3
Sandbox entry rendering through the exact same generic path pages/sandbox.py
uses. Mirrors cc_arc2_integration_tests.py's established pattern.

Run via:
    python -m components.compiler_construction.cc_arc3_integration_tests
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


def _appest_render_first_stage_sweep() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core.mission_loader import load_mission
    from core.mission_engine import render_mission
    from core import persistence as p

    course = load_course("compiler_construction")
    set_active_course(course)
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    p.run_persistence_lifecycle(course)

    results = {}
    for mid in ("CC-3.1", "CC-3.2", "CC-3.3", "CC-3.4", "CC-3.5", "CC-3.6", "CC-3.7", "CC-3.8"):
        mission = load_mission("compiler_construction", mid)
        try:
            render_mission(mission, course)
            results[mid] = "ok"
        except Exception as e:  # pragma: no cover
            results[mid] = f"EXCEPTION: {e}"
    st.session_state["_t_first_stage_results"] = results


def _appest_full_cc31_walkthrough() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core.mission_loader import load_mission
    from core.mission_engine import render_mission
    from core import persistence as p

    course = load_course("compiler_construction")
    set_active_course(course)
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    p.run_persistence_lifecycle(course)

    mission = load_mission("compiler_construction", "CC-3.1")
    st.session_state["_t_cc31_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _drive_stage_to_completion(at, stage_index: int, mission_id: str = "CC-3.1") -> None:
    nav_next_key = f"{mission_id}_{stage_index}_next"
    nav_prev_key = f"{mission_id}_{stage_index}_previous"
    for attempt in range(10):
        try:
            for radio in at.radio:
                if radio.value is None and radio.options:
                    radio.set_value(radio.options[0])
            for cb in at.checkbox:
                if not cb.value:
                    cb.check()
            for sb in at.selectbox:
                if len(sb.options) > 1:
                    # Cycle through non-default options across attempts, so an
                    # exact-match requirement (e.g. "2 * 3") is eventually hit.
                    idx = 1 + (attempt % (len(sb.options) - 1))
                    if sb.value != sb.options[idx]:
                        sb.select(sb.options[idx])
            for ms in at.multiselect:
                if not ms.value and ms.options:
                    ms.set_value(list(ms.options))
            for ta in at.text_area:
                if not (ta.value or "").strip():
                    ta.set_value("A genuine test answer covering the required reasoning for this stage.")
            for ti in at.text_input:
                if not (ti.value or "").strip():
                    ti.set_value("test")
        except Exception:
            pass
        at.run()
        candidates = [b for b in at.button if b.key not in (nav_next_key, nav_prev_key)]
        _priority_words = ("Continue", "Reveal", "Apply", "Check", "Save", "I see", "I understand",
                            "I can", "I know", "Begin", "ack")

        def _priority(b) -> int:
            return 0 if any(w.lower() in b.label.lower() for w in _priority_words) else 1

        candidates.sort(key=_priority)
        if candidates:
            try:
                candidates[0].click().run()
            except Exception:
                pass
    nav_next = [b for b in at.button if b.key == nav_next_key]
    if nav_next:
        nav_next[0].click().run()


def _run() -> None:
    from streamlit.testing.v1 import AppTest

    at_sweep = AppTest.from_function(_appest_render_first_stage_sweep, default_timeout=60)
    at_sweep.run()
    _check("Arc 3 first-stage sweep: AppTest ran without exception", not at_sweep.exception, str(at_sweep.exception))
    if not at_sweep.exception:
        results = at_sweep.session_state["_t_first_stage_results"]
        for mid, result in results.items():
            _check(f"{mid}'s first stage renders through the real Mission Engine without exception", result == "ok", result)

    at_walk = AppTest.from_function(_appest_full_cc31_walkthrough, default_timeout=60)
    at_walk.run()
    _check("CC-3.1 initial render: AppTest ran without exception", not at_walk.exception, str(at_walk.exception))
    if not at_walk.exception:
        total_stages = at_walk.session_state["_t_cc31_stage_count"]
        for i in range(total_stages - 1):
            _drive_stage_to_completion(at_walk, i)
            _check(f"CC-3.1: no exception after driving stage {i} toward completion", not at_walk.exception, str(at_walk.exception))
            if at_walk.exception:
                break
        else:
            header_text = " ".join(h.value for h in at_walk.header)
            _check("CC-3.1: reached the final completion screen (its header text is visible)",
                   "Token Pile" in header_text, header_text[:200])

    from core.course_loader import load_course, discover_courses
    from core.concept_registry import validate_registry

    course_ids = {c.id for c in discover_courses()}
    _check("compiler_construction is still discoverable alongside all other courses",
           {"compiler_construction", "computer_architecture", "computer_networks", "machine_learning",
            "theory_of_computation"} <= course_ids, str(course_ids))

    cc_course = load_course("compiler_construction")
    _check("Arc 0, Arc 1, and Arc 2 missions remain in mission_order",
           all(m in cc_course.mission_order for m in ("CC-0.1", "CC-1.1", "CC-1.7", "CC-2.1", "CC-2.8")))
    # Position-based (not tail-slice) so a later arc appended after Arc 3
    # (e.g. Arc 4) does not make this assertion stale.
    _arc3_ids = ["CC-3.1", "CC-3.2", "CC-3.3", "CC-3.4", "CC-3.5", "CC-3.6", "CC-3.7", "CC-3.8"]
    _arc3_start = cc_course.mission_order.index("CC-3.1")
    _check("Arc 3 missions are appended after Arc 2 in mission_order, in order",
           cc_course.mission_order[_arc3_start:_arc3_start + 8] == _arc3_ids
           and _arc3_start > cc_course.mission_order.index("CC-2.8"))

    errors = validate_registry(cc_course)
    _check("compiler_construction's concept registry (Arc 0+1+2+3) validates with zero issues",
           errors["valid"] is True and errors["issues"] == [], str(errors))

    def _appest_course_switch() -> None:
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
        _rm(_lm("compiler_construction", "CC-3.1"), cc)
        cc_state_key_present = "CC-3.1" in st.session_state.get("mission_states", {})

        toc = _lc("theory_of_computation")
        set_active_course(toc)
        p.run_persistence_lifecycle(toc)
        toc_has_no_cc_mission = "CC-3.1" not in st.session_state.get("mission_states", {})

        set_active_course(cc)
        p.run_persistence_lifecycle(cc)
        cc_mission_still_present = "CC-3.1" in st.session_state.get("mission_states", {})

        st.session_state["_t_cc_state_key_present"] = cc_state_key_present
        st.session_state["_t_toc_has_no_cc_mission"] = toc_has_no_cc_mission
        st.session_state["_t_cc_mission_still_present_after_switch_back"] = cc_mission_still_present

    at_switch = AppTest.from_function(_appest_course_switch, default_timeout=60)
    at_switch.run()
    _check("Arc 3 course-switch flow: AppTest ran without exception", not at_switch.exception, str(at_switch.exception))
    if not at_switch.exception:
        s = at_switch.session_state
        _check("Arc 3 mission state was recorded before switching", s["_t_cc_state_key_present"])
        _check("switching to theory_of_computation does not leak CC-3.1's mission state", s["_t_toc_has_no_cc_mission"])
        _check("switching back to compiler_construction restores CC-3.1's mission state", s["_t_cc_mission_still_present_after_switch_back"])

    def _appest_sandbox_entries() -> None:
        import streamlit as st
        from core.course_context import set_active_course
        from core.course_loader import load_course as _lc
        from components.visualization_registry import get_sandbox_entry, render_visualization

        set_active_course(_lc("compiler_construction"))
        results = {}
        for entry_id in ("cc_grammar_studio", "cc_derivation_parse_tree_workshop", "cc_expression_structure_lab", "cc_ast_explorer"):
            entry_data = get_sandbox_entry(_lc("compiler_construction"), entry_id)
            if entry_data is None:
                results[entry_id] = "NOT FOUND"
                continue
            try:
                config = {**entry_data.get("config", {}), "instance_id": f"sandbox_{entry_id}"}
                render_visualization(entry_data["component_id"], config)
                results[entry_id] = "ok"
            except Exception as e:
                results[entry_id] = f"EXCEPTION: {e}"
        st.session_state["_t_sandbox_results"] = results

    at_sandbox = AppTest.from_function(_appest_sandbox_entries, default_timeout=60)
    at_sandbox.run()
    _check("Arc 3 sandbox sweep: AppTest ran without exception", not at_sandbox.exception, str(at_sandbox.exception))
    if not at_sandbox.exception:
        for entry_id, result in at_sandbox.session_state["_t_sandbox_results"].items():
            _check(f"Sandbox entry '{entry_id}' renders without exception", result == "ok", result)

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


_run()
