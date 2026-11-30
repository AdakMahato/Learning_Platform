"""Integration tests for Compiler Construction Arc 5 (Part 47-49 of the
spec): course discovery with Arc 5 present, Arc 0-4 remaining intact,
mission-engine rendering for every Arc 5 mission, full real-interaction
walkthroughs for every Arc 5 mission, registry validation, course-switch
isolation, and every Arc 5 Sandbox entry rendering through the exact same
generic path pages/sandbox.py uses.

Per Part 68's explicit project policy, this is real AppTest/Streamlit-
testing-v1 interaction (widgets set, reruns triggered, state verified) -
NOT a live browser walkthrough, which Arc 5 deliberately does not use as
its primary QA mechanism.

Run via:
    python -m components.compiler_construction.cc_arc5_integration_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

_total = 0
_failures: list[str] = []

_MISSION_IDS = [f"CC-5.{i}" for i in range(1, 9)]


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
    for mid in [f"CC-5.{i}" for i in range(1, 9)]:
        mission = load_mission("compiler_construction", mid)
        try:
            render_mission(mission, course)
            results[mid] = "ok"
        except Exception as e:  # pragma: no cover
            results[mid] = f"EXCEPTION: {e}"
    st.session_state["_t_first_stage_results"] = results


def _appest_full_walkthrough_CC_5_1() -> None:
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
    mission = load_mission("compiler_construction", "CC-5.1")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _appest_full_walkthrough_CC_5_2() -> None:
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
    mission = load_mission("compiler_construction", "CC-5.2")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _appest_full_walkthrough_CC_5_3() -> None:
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
    mission = load_mission("compiler_construction", "CC-5.3")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _appest_full_walkthrough_CC_5_4() -> None:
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
    mission = load_mission("compiler_construction", "CC-5.4")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _appest_full_walkthrough_CC_5_5() -> None:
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
    mission = load_mission("compiler_construction", "CC-5.5")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _appest_full_walkthrough_CC_5_6() -> None:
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
    mission = load_mission("compiler_construction", "CC-5.6")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _appest_full_walkthrough_CC_5_7() -> None:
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
    mission = load_mission("compiler_construction", "CC-5.7")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _appest_full_walkthrough_CC_5_8() -> None:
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
    mission = load_mission("compiler_construction", "CC-5.8")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


_WALKTHROUGH_FNS = {
    "CC-5.1": _appest_full_walkthrough_CC_5_1, "CC-5.2": _appest_full_walkthrough_CC_5_2,
    "CC-5.3": _appest_full_walkthrough_CC_5_3, "CC-5.4": _appest_full_walkthrough_CC_5_4,
    "CC-5.5": _appest_full_walkthrough_CC_5_5, "CC-5.6": _appest_full_walkthrough_CC_5_6,
    "CC-5.7": _appest_full_walkthrough_CC_5_7, "CC-5.8": _appest_full_walkthrough_CC_5_8,
}


def _drive_stage_to_completion(at, stage_index: int, mission_id: str) -> None:
    """Generic stage-completion driver, incorporating the two real fixes
    discovered during Arc 4 QA (never re-broken here):
      1. A selectbox change is committed in its OWN `at.run()` BEFORE any
         dependently-keyed widget (e.g. a radio keyed on the selectbox's
         current value) is touched, so the freshly re-keyed widget is the
         one actually set.
      2. Independent selectboxes that must simultaneously hold DIFFERENT
         correct values are cycled with a phase offset by their position
         in the widget list, not all on the same `attempt % n` index.
    """
    nav_next_key = f"{mission_id}_{stage_index}_next"
    nav_prev_key = f"{mission_id}_{stage_index}_previous"
    # Several independent number_inputs on one stage may each need an
    # arbitrary, UNRELATED exact value (e.g. a real MATCH count of 9 and a
    # real EPSILON count of 4 simultaneously) - no additive/offset scheme
    # can hit an arbitrary pair like that. A mixed-radix counter guarantees
    # every combination of small values is tried at least once: widget at
    # position `pos` gets value `(attempt // BASE**pos) % BASE`, so widget 0
    # cycles fastest and each subsequent widget cycles BASE times slower -
    # every (v0, v1, ...) combination with each vi < BASE appears exactly
    # once as attempt ranges over BASE**num_widgets.
    _NUMBER_INPUT_BASE = 15
    num_number_inputs = len(at.number_input)
    total_attempts = 70 if num_number_inputs == 0 else min(_NUMBER_INPUT_BASE ** num_number_inputs, 500)
    for attempt in range(total_attempts):
        strategy = attempt % 3
        round_num = attempt // 3
        try:
            changed_select = False
            # Rotate through THREE cycling strategies across attempts, since
            # no single scheme covers every combination multiple
            # independent selectboxes might need to simultaneously hold:
            #   strategy 0: same phase for every selectbox (handles several
            #     selects that must all hold the SAME value, e.g. three
            #     positions that are each really EXPAND)
            #   strategy 1: phase offset by position (handles several
            #     selects that must hold DIFFERENT, sequentially-increasing
            #     values, e.g. Arc 4's L/L/1 matching exercise)
            #   strategy 2: identity (index == position), for the case
            #     where the Nth selectbox's correct answer is literally
            #     option index N regardless of attempt count
            for pos, sb in enumerate(at.selectbox):
                if len(sb.options) > 1:
                    if strategy == 0:
                        cycle = round_num
                    elif strategy == 1:
                        cycle = round_num + pos
                    else:
                        cycle = pos
                    if sb.options[0] == "(choose)":
                        idx = 1 + (cycle % (len(sb.options) - 1))
                    else:
                        idx = cycle % len(sb.options)
                    if sb.value != sb.options[idx]:
                        sb.select(sb.options[idx])
                        changed_select = True
            if changed_select:
                at.run()
        except Exception:
            pass
        try:
            for radio in at.radio:
                if radio.options:
                    idx = attempt % len(radio.options)
                    if radio.value != radio.options[idx]:
                        radio.set_value(radio.options[idx])
            for cb in at.checkbox:
                if not cb.value:
                    cb.check()
            for ms in at.multiselect:
                if ms.options:
                    n = len(ms.options)
                    size = max(1, n - (attempt % n))
                    candidate = list(ms.options[:size])
                    if list(ms.value or []) != candidate:
                        ms.set_value(candidate)
            for ta in at.text_area:
                if not (ta.value or "").strip():
                    ta.set_value("A genuine test explanation covering the required reasoning for this stage in full detail.")
            for ti in at.text_input:
                if not (ti.value or "").strip():
                    ti.set_value("EOF")
            for pos, ni in enumerate(at.number_input):
                # Mixed-radix cycling (see the comment above the attempt
                # loop) - guarantees every combination of small values is
                # tried, since two independent number_inputs may need
                # entirely unrelated exact values simultaneously.
                candidate = (attempt // (_NUMBER_INPUT_BASE ** pos)) % _NUMBER_INPUT_BASE
                if ni.value != candidate:
                    ni.set_value(candidate)
        except Exception:
            pass
        at.run()
        candidates = [b for b in at.button if b.key not in (nav_next_key, nav_prev_key)]
        _priority_words = ("Submit", "Check", "Confirm", "Apply", "Begin", "I see", "I understand",
                            "I accept", "I met", "I toured", "I watched", "I traced", "I inspected",
                            "I compared", "I explored", "I ran", "Lock in", "Verify", "Reveal",
                            "Produce", "Execute", "Step", "Next")

        def _priority(b) -> int:
            return 0 if any(w.lower() in b.label.lower() for w in _priority_words) else 1

        candidates.sort(key=_priority)
        if candidates:
            try:
                candidates[0].click().run()
            except Exception:
                pass
        if at.exception:
            # Stop immediately on a real exception rather than continuing
            # to hammer a broken page for the remaining attempt budget.
            return
        # Stop as soon as the stage reports genuine completion evidence
        # (every gated component's own "✓ ..." caption) - continuing to
        # re-click an already-satisfied button for the rest of the attempt
        # budget serves no purpose and only risks disturbing widget state.
        if any(c.value.strip().startswith("✓") for c in at.caption):
            break
    nav_next = [b for b in at.button if b.key == nav_next_key]
    if nav_next:
        nav_next[0].click().run()


def _run() -> None:
    from streamlit.testing.v1 import AppTest

    at_sweep = AppTest.from_function(_appest_render_first_stage_sweep, default_timeout=60)
    at_sweep.run()
    _check("Arc 5 first-stage sweep: AppTest ran without exception", not at_sweep.exception, str(at_sweep.exception))
    if not at_sweep.exception:
        results = at_sweep.session_state["_t_first_stage_results"]
        for mid, result in results.items():
            _check(f"{mid}'s first stage renders through the real Mission Engine without exception", result == "ok", result)

    for mission_id in _MISSION_IDS:
        fn = _WALKTHROUGH_FNS[mission_id]
        at_walk = AppTest.from_function(fn, default_timeout=90)
        at_walk.run()
        _check(f"{mission_id} initial render: AppTest ran without exception", not at_walk.exception, str(at_walk.exception))
        if at_walk.exception:
            continue
        total_stages = at_walk.session_state["_t_stage_count"]
        reached_end = True
        for i in range(total_stages - 1):
            _drive_stage_to_completion(at_walk, i, mission_id)
            _check(f"{mission_id}: no exception after driving stage {i} toward completion", not at_walk.exception, str(at_walk.exception))
            if at_walk.exception:
                reached_end = False
                break
            header_texts = " ".join(h.value for h in at_walk.header) + " ".join(m.value for m in at_walk.markdown if m.value.startswith("####"))
        if reached_end:
            # The completion stage's title renders via st.header (Part
            # mission_ui.render_completion), not st.markdown.
            all_texts = " ".join(m.value for m in at_walk.markdown) + " ".join(h.value for h in at_walk.header)
            _check(f"{mission_id}: reached the final completion screen", "Complete" in all_texts, all_texts[:200])

    from core.course_loader import load_course, discover_courses
    from core.concept_registry import validate_registry

    course_ids = {c.id for c in discover_courses()}
    _check("compiler_construction is still discoverable alongside all other courses",
           {"compiler_construction", "computer_architecture", "computer_networks", "machine_learning",
            "theory_of_computation"} <= course_ids, str(course_ids))

    cc_course = load_course("compiler_construction")
    _check("Arc 0-4 missions remain in mission_order",
           all(m in cc_course.mission_order for m in ("CC-0.1", "CC-1.1", "CC-2.1", "CC-3.1", "CC-4.1", "CC-4.8")))
    arc5_start = cc_course.mission_order.index("CC-5.1")
    _check("Arc 5 missions are appended after Arc 4 in mission_order, in order",
           cc_course.mission_order[arc5_start:arc5_start + 8] == _MISSION_IDS
           and arc5_start > cc_course.mission_order.index("CC-4.8"))

    errors = validate_registry(cc_course)
    _check("compiler_construction's concept registry (Arc 0-5) validates with zero issues",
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
        _rm(_lm("compiler_construction", "CC-5.1"), cc)
        cc_state_key_present = "CC-5.1" in st.session_state.get("mission_states", {})

        toc = _lc("theory_of_computation")
        set_active_course(toc)
        p.run_persistence_lifecycle(toc)
        toc_has_no_cc_mission = "CC-5.1" not in st.session_state.get("mission_states", {})

        set_active_course(cc)
        p.run_persistence_lifecycle(cc)
        cc_mission_still_present = "CC-5.1" in st.session_state.get("mission_states", {})

        st.session_state["_t_cc_state_key_present"] = cc_state_key_present
        st.session_state["_t_toc_has_no_cc_mission"] = toc_has_no_cc_mission
        st.session_state["_t_cc_mission_still_present_after_switch_back"] = cc_mission_still_present

    at_switch = AppTest.from_function(_appest_course_switch, default_timeout=60)
    at_switch.run()
    _check("Arc 5 course-switch flow: AppTest ran without exception", not at_switch.exception, str(at_switch.exception))
    if not at_switch.exception:
        s = at_switch.session_state
        _check("Arc 5 mission state was recorded before switching", s["_t_cc_state_key_present"])
        _check("switching to theory_of_computation does not leak CC-5.1's mission state", s["_t_toc_has_no_cc_mission"])
        _check("switching back to compiler_construction restores CC-5.1's mission state", s["_t_cc_mission_still_present_after_switch_back"])

    def _appest_sandbox_entries() -> None:
        import streamlit as st
        from core.course_context import set_active_course
        from core.course_loader import load_course as _lc
        from components.visualization_registry import get_sandbox_entry, render_visualization

        set_active_course(_lc("compiler_construction"))
        results = {}
        for entry_id in ("cc_parser_control_room", "cc_stack_surgery_lab", "cc_prediction_to_action_studio", "cc_parser_faces_observatory"):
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
    _check("Arc 5 sandbox sweep: AppTest ran without exception", not at_sandbox.exception, str(at_sandbox.exception))
    if not at_sandbox.exception:
        for entry_id, result in at_sandbox.session_state["_t_sandbox_results"].items():
            _check(f"Sandbox entry '{entry_id}' renders without exception", result == "ok", result)

    # Part 66's explicit widget-stability test: a widget whose OPTIONS are
    # backed by trace-step identity (the Parser Control Room's
    # Configuration Timeline `st.select_slider`) must keep a previously
    # selected value stable across an unrelated rerun - the exact class of
    # bug the real Arc 3 node-id counter caused (a value selected before a
    # rerun silently no longer matching any current option label).
    def _appest_timeline_widget_stability() -> None:
        import streamlit as st
        from core.course_context import set_active_course
        from core.course_loader import load_course as _lc
        from components.visualization_registry import get_sandbox_entry, render_visualization

        set_active_course(_lc("compiler_construction"))
        entry_data = get_sandbox_entry(_lc("compiler_construction"), "cc_parser_control_room")
        config = {**entry_data.get("config", {}), "instance_id": "t_stability"}
        render_visualization(entry_data["component_id"], config)

    at_stab = AppTest.from_function(_appest_timeline_widget_stability, default_timeout=60)
    at_stab.run()
    _check("Widget-stability AppTest ran without exception", not at_stab.exception, str(at_stab.exception))
    if not at_stab.exception:
        sliders = [w for w in at_stab.select_slider if w.key and w.key.endswith("_timeline")]
        _check("Parser Control Room exposes a real Configuration Timeline select_slider", bool(sliders))
        if sliders:
            slider = sliders[0]
            options = list(slider.options)
            _check("Timeline has more than one real checkpoint to select", len(options) > 1, str(len(options)))
            if len(options) > 1:
                chosen = options[len(options) // 2]
                slider.set_value(chosen)
                at_stab.run()
                _check("Selected timeline checkpoint survives an unrelated rerun (no exception, not reset to first option)",
                       not at_stab.exception, str(at_stab.exception))
                sliders_after = [w for w in at_stab.select_slider if w.key and w.key.endswith("_timeline")]
                if sliders_after:
                    _check("Selected checkpoint value is EXACTLY preserved across the rerun (stable widget identity)",
                           sliders_after[0].value == chosen, f"expected {chosen!r}, got {sliders_after[0].value!r}")

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


_run()
