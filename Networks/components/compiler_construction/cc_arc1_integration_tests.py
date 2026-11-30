"""Integration tests for Compiler Construction Arc 1 (Part 42): course
discovery with Arc 1 present, Arc 0 remaining intact and correctly
ordered before Arc 1, mission-engine rendering for every Arc 1 mission,
a full real-interaction walkthrough of CC-1.1, registry validation, and
a Sandbox entry rendering through the exact same generic path
pages/sandbox.py uses. Mirrors cc_integration_tests.py's established
pattern exactly.

Run via:
    python -m components.compiler_construction.cc_arc1_integration_tests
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
    for mid in ("CC-1.1", "CC-1.2", "CC-1.3", "CC-1.4", "CC-1.5", "CC-1.6", "CC-1.7"):
        mission = load_mission("compiler_construction", mid)
        try:
            render_mission(mission, course)
            results[mid] = "ok"
        except Exception as e:  # pragma: no cover - failure path reported to the harness
            results[mid] = f"EXCEPTION: {e}"
    st.session_state["_t_first_stage_results"] = results


def _appest_full_cc11_walkthrough() -> None:
    """Drive real widget interactions through EVERY stage of CC-1.1."""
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

    mission = load_mission("compiler_construction", "CC-1.1")
    st.session_state["_t_cc11_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _drive_stage_to_completion(at, stage_index: int, mission_id: str = "CC-1.1") -> None:
    nav_next_key = f"{mission_id}_{stage_index}_next"
    nav_prev_key = f"{mission_id}_{stage_index}_previous"
    for _ in range(10):
        try:
            for radio in at.radio:
                if radio.value is None and radio.options:
                    radio.set_value(radio.options[0])
            for cb in at.checkbox:
                if not cb.value:
                    cb.check()
            for sb in at.selectbox:
                if sb.value in (None, sb.options[0]) and len(sb.options) > 1:
                    sb.select(sb.options[1])
            for ta in at.text_area:
                if not (ta.value or "").strip():
                    ta.set_value("A genuine test answer for this stage's prompt, covering the required reasoning.")
            for ti in at.text_input:
                if not (ti.value or "").strip():
                    ti.set_value("test answer")
        except Exception:
            pass
        at.run()
        candidates = [b for b in at.button if b.key not in (nav_next_key, nav_prev_key)]
        _priority_words = ("Check", "Submit", "Reveal", "File", "Open", "Got it", "compared", "understand",
                            "Next ➡", "Begin", "Build this", "ack", "accept")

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
    _check("Arc 1 first-stage sweep: AppTest ran without exception", not at_sweep.exception, str(at_sweep.exception))
    if not at_sweep.exception:
        results = at_sweep.session_state["_t_first_stage_results"]
        for mid, result in results.items():
            _check(f"{mid}'s first stage renders through the real Mission Engine without exception",
                   result == "ok", result)

    at_walk = AppTest.from_function(_appest_full_cc11_walkthrough, default_timeout=60)
    at_walk.run()
    _check("CC-1.1 initial render: AppTest ran without exception", not at_walk.exception, str(at_walk.exception))
    if not at_walk.exception:
        total_stages = at_walk.session_state["_t_cc11_stage_count"]
        for i in range(total_stages - 1):
            _drive_stage_to_completion(at_walk, i)
            _check(f"CC-1.1: no exception after driving stage {i} toward completion", not at_walk.exception,
                   str(at_walk.exception))
            if at_walk.exception:
                break
        else:
            header_text = " ".join(h.value for h in at_walk.header)
            _check("CC-1.1: reached the final completion screen (its header text is visible)",
                   "Language Is a Set of Rules" in header_text, header_text[:200])

    # --- Registry / course-ordering validation -----------------------------
    from core.course_loader import load_course, discover_courses
    from core.concept_registry import validate_registry

    course_ids = {c.id for c in discover_courses()}
    _check("compiler_construction is still discoverable alongside all other courses",
           {"compiler_construction", "computer_architecture", "computer_networks", "machine_learning",
            "theory_of_computation"} <= course_ids, str(course_ids))

    cc_course = load_course("compiler_construction")
    _check("Arc 0 missions remain in mission_order",
           all(m in cc_course.mission_order for m in ("CC-0.1", "CC-0.2", "CC-0.3", "CC-0.4", "CC-0.5", "CC-0.6")))
    _expected_arc0_arc1 = [
        "CC-0.1", "CC-0.2", "CC-0.3", "CC-0.4", "CC-0.5", "CC-0.6",
        "CC-1.1", "CC-1.2", "CC-1.3", "CC-1.4", "CC-1.5", "CC-1.6", "CC-1.7",
    ]
    _check("Arc 1 missions are appended after Arc 0 in mission_order "
           "(the full list may now also include later arcs - see cc_arc2_integration_tests.py)",
           [m for m in cc_course.mission_order if m in _expected_arc0_arc1] == _expected_arc0_arc1)

    errors = validate_registry(cc_course)
    _check("compiler_construction's concept registry (Arc 0 + Arc 1) validates with zero issues",
           errors["valid"] is True and errors["issues"] == [], str(errors))

    # --- Course-switch isolation: Arc 1 activity, switch away, switch back -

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
        _rm(_lm("compiler_construction", "CC-1.1"), cc)
        cc_state_key_present = "CC-1.1" in st.session_state.get("mission_states", {})

        ml = _lc("machine_learning")
        set_active_course(ml)
        p.run_persistence_lifecycle(ml)
        ml_has_no_cc_mission = "CC-1.1" not in st.session_state.get("mission_states", {})

        set_active_course(cc)
        p.run_persistence_lifecycle(cc)
        cc_mission_still_present = "CC-1.1" in st.session_state.get("mission_states", {})

        st.session_state["_t_cc_state_key_present"] = cc_state_key_present
        st.session_state["_t_ml_has_no_cc_mission"] = ml_has_no_cc_mission
        st.session_state["_t_cc_mission_still_present_after_switch_back"] = cc_mission_still_present

    at_switch = AppTest.from_function(_appest_course_switch, default_timeout=60)
    at_switch.run()
    _check("Arc 1 course-switch flow: AppTest ran without exception", not at_switch.exception, str(at_switch.exception))
    if not at_switch.exception:
        s = at_switch.session_state
        _check("Arc 1 mission state was recorded before switching", s["_t_cc_state_key_present"])
        _check("switching to machine_learning does not leak CC-1.1's mission state",
               s["_t_ml_has_no_cc_mission"])
        _check("switching back to compiler_construction restores CC-1.1's mission state",
               s["_t_cc_mission_still_present_after_switch_back"])

    # --- Sandbox entry (Arc 1 tool) renders through the real generic path --

    def _appest_sandbox_entry() -> None:
        import streamlit as st
        from core.course_context import set_active_course
        from core.course_loader import load_course as _lc
        from components.visualization_registry import get_sandbox_entry, render_visualization

        set_active_course(_lc("compiler_construction"))
        entry = get_sandbox_entry(_lc("compiler_construction"), "cc_lexeme_token_explorer")
        st.session_state["_t_entry_found"] = entry is not None
        if entry is not None:
            config = {**entry.get("config", {}), "instance_id": f"sandbox_{entry['id']}"}
            render_visualization(entry["component_id"], config)

    at_sandbox = AppTest.from_function(_appest_sandbox_entry, default_timeout=30)
    at_sandbox.run()
    _check("Arc 1 sandbox entry: AppTest ran without exception", not at_sandbox.exception, str(at_sandbox.exception))
    if not at_sandbox.exception:
        _check("cc_lexeme_token_explorer sandbox entry is found in the catalog",
               at_sandbox.session_state["_t_entry_found"])

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


_run()
