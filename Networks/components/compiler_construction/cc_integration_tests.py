"""Integration tests for Compiler Construction (Part 34): course
discovery alongside the other 3 courses, mission-engine rendering for
every Arc 0 mission, a full real-interaction walkthrough of CC-0.1,
course-switch isolation against Computer Networks, registry validation,
and a Sandbox entry rendering through the exact same generic path
pages/sandbox.py uses.

Run via:
    python -m components.compiler_construction.cc_integration_tests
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
    for mid in course.mission_order:
        mission = load_mission("compiler_construction", mid)
        try:
            render_mission(mission, course)
            results[mid] = "ok"
        except Exception as e:  # pragma: no cover - failure path reported to the harness
            results[mid] = f"EXCEPTION: {e}"
    st.session_state["_t_first_stage_results"] = results


def _appest_full_cc01_walkthrough() -> None:
    """Drive real widget interactions through EVERY stage of CC-0.1,
    exactly the way a learner would (select radios, click checks/buttons,
    then Next), confirming the mission is actually completable end to
    end - not just that each stage renders once."""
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

    mission = load_mission("compiler_construction", "CC-0.1")
    st.session_state["_t_cc01_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _drive_stage_to_completion(at, stage_index: int, mission_id: str = "CC-0.1") -> None:
    """Best-effort: interact with every widget on the current stage
    (select the first option of every radio/selectbox not yet set, check
    every unchecked checkbox, click every button) then click Next -
    generic enough to work across every Arc 0 stage's own real widgets
    without a per-mode script, since every mode's completion path is
    reachable through some combination of radio/checkbox/button clicks."""
    nav_next_key = f"{mission_id}_{stage_index}_next"
    nav_prev_key = f"{mission_id}_{stage_index}_previous"
    for _ in range(10):  # a handful of interaction rounds per stage, generous but bounded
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
        except Exception:
            pass
        at.run()
        # Component-internal action buttons only - explicitly excludes the
        # Mission Engine's own EXACT bottom nav button keys (this stage's
        # own "{mission_id}_{stage_index}_next"/"_previous"), which must
        # only be clicked once, after this interior loop, never inside it.
        # Prioritize buttons whose label suggests a completing action
        # (Check/Submit/Reveal/File/Open/Got it/compared/understand/the
        # component-internal "Next ➡" with U+27A1) - clicked one at a
        # time (stale widget refs after a rerun make the rest of any
        # single round's list unreliable), so the highest-priority
        # candidate goes first each round.
        candidates = [b for b in at.button if b.key not in (nav_next_key, nav_prev_key)]
        _priority_words = ("Check", "Submit", "Reveal", "File", "Open", "Got it", "compared", "understand", "Next ➡")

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
    _check("first-stage sweep: AppTest ran without exception", not at_sweep.exception, str(at_sweep.exception))
    if not at_sweep.exception:
        results = at_sweep.session_state["_t_first_stage_results"]
        for mid, result in results.items():
            _check(f"{mid}'s first stage renders through the real Mission Engine without exception",
                   result == "ok", result)

    at_walk = AppTest.from_function(_appest_full_cc01_walkthrough, default_timeout=60)
    at_walk.run()
    _check("CC-0.1 initial render: AppTest ran without exception", not at_walk.exception, str(at_walk.exception))
    if not at_walk.exception:
        total_stages = at_walk.session_state["_t_cc01_stage_count"]
        for i in range(total_stages - 1):  # last stage is the terminal completion screen
            _drive_stage_to_completion(at_walk, i)
            _check(f"CC-0.1: no exception after driving stage {i} toward completion", not at_walk.exception,
                   str(at_walk.exception))
            if at_walk.exception:
                break
        else:
            header_text = " ".join(h.value for h in at_walk.header)
            _check("CC-0.1: reached the final completion screen (its header text is visible)",
                   "Mystery Is Named" in header_text, header_text[:200])

    # --- Registry validation (Part 30/31) ---------------------------------
    from core.course_loader import load_course, discover_courses
    from core.concept_registry import validate_registry

    course_ids = {c.id for c in discover_courses()}
    _check("compiler_construction is discoverable alongside all 3 pre-existing courses",
           {"compiler_construction", "computer_architecture", "computer_networks", "machine_learning",
            "theory_of_computation"} <= course_ids, str(course_ids))

    cc_course = load_course("compiler_construction")
    errors = validate_registry(cc_course)
    _check("compiler_construction's concept registry validates with zero issues",
           errors["valid"] is True and errors["issues"] == [], str(errors))

    # --- Course-switch isolation against Computer Networks (Part 30) ------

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
        _rm(_lm("compiler_construction", "CC-0.1"), cc)
        cc_state_key_present = "mission_states" in st.session_state

        cn = _lc("computer_networks")
        set_active_course(cn)
        p.run_persistence_lifecycle(cn)
        cn_has_no_cc_mission = "CC-0.1" not in st.session_state.get("mission_states", {})

        set_active_course(cc)
        p.run_persistence_lifecycle(cc)
        cc_mission_still_present = "CC-0.1" in st.session_state.get("mission_states", {})

        st.session_state["_t_cc_state_key_present"] = cc_state_key_present
        st.session_state["_t_cn_has_no_cc_mission"] = cn_has_no_cc_mission
        st.session_state["_t_cc_mission_still_present_after_switch_back"] = cc_mission_still_present

    at_switch = AppTest.from_function(_appest_course_switch, default_timeout=60)
    at_switch.run()
    _check("course-switch flow: AppTest ran without exception", not at_switch.exception, str(at_switch.exception))
    if not at_switch.exception:
        s = at_switch.session_state
        _check("compiler_construction mission state was recorded before switching", s["_t_cc_state_key_present"])
        _check("switching to computer_networks does not leak compiler_construction's mission state",
               s["_t_cn_has_no_cc_mission"])
        _check("switching back to compiler_construction restores its own mission state",
               s["_t_cc_mission_still_present_after_switch_back"])

    # --- Sandbox entry renders through the real generic path ---------------

    def _appest_sandbox_entry() -> None:
        import streamlit as st
        from core.course_context import set_active_course
        from core.course_loader import load_course as _lc
        from components.visualization_registry import get_sandbox_entry, render_visualization

        set_active_course(_lc("compiler_construction"))
        entry = get_sandbox_entry(_lc("compiler_construction"), "cc_pipeline_explorer")
        st.session_state["_t_entry_found"] = entry is not None
        if entry is not None:
            config = {**entry.get("config", {}), "instance_id": f"sandbox_{entry['id']}"}
            render_visualization(entry["component_id"], config)

    at_sandbox = AppTest.from_function(_appest_sandbox_entry, default_timeout=30)
    at_sandbox.run()
    _check("sandbox entry: AppTest ran without exception", not at_sandbox.exception, str(at_sandbox.exception))
    if not at_sandbox.exception:
        _check("cc_pipeline_explorer sandbox entry is found in the catalog",
               at_sandbox.session_state["_t_entry_found"])

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


_run()
