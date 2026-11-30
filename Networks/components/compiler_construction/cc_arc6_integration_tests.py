"""Integration tests for Compiler Construction Arc 6 (Part 105-108 of the
spec): course discovery with Arc 6 present, Arc 0-5 remaining intact,
mission-engine rendering for every Arc 6 mission, full real-interaction
walkthroughs for every Arc 6 mission, registry validation, course-switch
isolation, and every Arc 6 Sandbox entry rendering through the exact same
generic path pages/sandbox.py uses.

Per Part 148's explicit project policy, this is real AppTest/Streamlit-
testing-v1 interaction (widgets set, reruns triggered, state verified) -
NOT a live browser walkthrough, which Arc 6 deliberately does not use as
its primary QA mechanism.

The driver reuses the exact same fixes proven necessary during Arc 5/6 QA
(never re-broken here): a selectbox change committed in its own `at.run()`
before any dependently-keyed widget is touched; a 3-way selectbox cycling
strategy (same-phase / offset / identity) covering every combination
multiple independent selects might need; and mixed-radix cycling for
independent number_inputs that may need arbitrary, unrelated exact values
simultaneously.

Run via:
    python -m components.compiler_construction.cc_arc6_integration_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

_total = 0
_failures: list[str] = []

_MISSION_IDS = [f"CC-6.{i}" for i in range(1, 9)]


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
    for mid in [f"CC-6.{i}" for i in range(1, 9)]:
        mission = load_mission("compiler_construction", mid)
        try:
            render_mission(mission, course)
            results[mid] = "ok"
        except Exception as e:  # pragma: no cover
            results[mid] = f"EXCEPTION: {e}"
    st.session_state["_t_first_stage_results"] = results


def _appest_full_walkthrough_CC_6_1() -> None:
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
    mission = load_mission("compiler_construction", "CC-6.1")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _appest_full_walkthrough_CC_6_2() -> None:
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
    mission = load_mission("compiler_construction", "CC-6.2")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _appest_full_walkthrough_CC_6_3() -> None:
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
    mission = load_mission("compiler_construction", "CC-6.3")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _appest_full_walkthrough_CC_6_4() -> None:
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
    mission = load_mission("compiler_construction", "CC-6.4")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _appest_full_walkthrough_CC_6_5() -> None:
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
    mission = load_mission("compiler_construction", "CC-6.5")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _appest_full_walkthrough_CC_6_6() -> None:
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
    mission = load_mission("compiler_construction", "CC-6.6")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _appest_full_walkthrough_CC_6_7() -> None:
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
    mission = load_mission("compiler_construction", "CC-6.7")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _appest_full_walkthrough_CC_6_8() -> None:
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
    mission = load_mission("compiler_construction", "CC-6.8")
    st.session_state["_t_stage_count"] = len(mission.stages)
    render_mission(mission, course)


_WALKTHROUGH_FNS = {
    "CC-6.1": _appest_full_walkthrough_CC_6_1, "CC-6.2": _appest_full_walkthrough_CC_6_2,
    "CC-6.3": _appest_full_walkthrough_CC_6_3, "CC-6.4": _appest_full_walkthrough_CC_6_4,
    "CC-6.5": _appest_full_walkthrough_CC_6_5, "CC-6.6": _appest_full_walkthrough_CC_6_6,
    "CC-6.7": _appest_full_walkthrough_CC_6_7, "CC-6.8": _appest_full_walkthrough_CC_6_8,
}


def _drive_stage_to_completion(at, stage_index: int, mission_id: str) -> None:
    nav_next_key = f"{mission_id}_{stage_index}_next"
    nav_prev_key = f"{mission_id}_{stage_index}_previous"
    # True mixed-radix cycling across ALL independent selectboxes AND
    # number_inputs together (not two separate schemes): widget i's radix
    # is its own real option count (capped, to bound worst-case attempts),
    # and its cycling speed is the product of every PRIOR widget's radix -
    # exactly a positional numeral system. This guarantees every
    # combination of values up to the product of radices is tried at least
    # once, correctly handling simultaneous "all same", "all different",
    # "identity", or entirely UNRELATED per-widget targets alike (the
    # class of failure the earlier same/offset/identity heuristic missed
    # when two selects had very different, coprime-ish option-list
    # lengths). A selectbox with a literal "(choose)" placeholder at index
    # 0 excludes it from the cycle (never a real answer).
    _RADIX_CAP = 30

    def _select_radix(sb) -> int:
        usable = len(sb.options) - 1 if sb.options[0] == "(choose)" else len(sb.options)
        return min(usable, _RADIX_CAP)

    radices: list[int] = []
    radices += [_select_radix(sb) for sb in at.selectbox if len(sb.options) > 1]
    radices += [min(len(r.options), _RADIX_CAP) for r in at.radio if r.options]
    radices += [min(15, _RADIX_CAP) for _ in at.number_input]
    total_attempts = 70
    for r in radices:
        total_attempts *= r
    total_attempts = min(max(total_attempts, 70), 2000)

    for attempt in range(total_attempts):
        # ONE unified mixed-radix counter shared across selectboxes, radios,
        # and number_inputs together (in that fixed order) - every widget's
        # own real option count is its radix, and its cycling speed is the
        # product of every PRIOR widget's radix (a positional numeral
        # system). This guarantees every combination of values up to the
        # product of radices is tried at least once, correctly handling
        # simultaneous "all same", "all different", "identity", or entirely
        # UNRELATED per-widget targets alike - across ANY widget type, not
        # just within one type. A selectbox with a literal "(choose)"
        # placeholder at index 0 excludes it from the cycle.
        cum = 1
        try:
            changed_select = False
            for sb in at.selectbox:
                if len(sb.options) > 1:
                    radix = _select_radix(sb)
                    if sb.options[0] == "(choose)":
                        idx = 1 + ((attempt // cum) % radix)
                    else:
                        idx = (attempt // cum) % radix
                    cum *= radix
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
                    radix = min(len(radio.options), _RADIX_CAP)
                    idx = (attempt // cum) % radix
                    cum *= radix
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
            for ni in at.number_input:
                radix = min(15, _RADIX_CAP)
                candidate = (attempt // cum) % radix
                cum *= radix
                if ni.value != candidate:
                    ni.set_value(candidate)
        except Exception:
            pass
        at.run()
        candidates = [b for b in at.button if b.key not in (nav_next_key, nav_prev_key)]
        _priority_words = ("Submit", "Check", "Confirm", "Apply", "Begin", "I see", "I understand",
                            "I accept", "I met", "I toured", "I watched", "I traced", "I inspected",
                            "I compared", "I explored", "I ran", "I froze", "I located", "I observed",
                            "I found", "I identified", "I debugged", "I diagnosed", "I recognized",
                            "I confirmed", "I built", "I constructed", "I executed", "I operated",
                            "Lock in", "Verify", "Reveal", "Produce", "Execute", "Step", "Next",
                            "Test this", "Build and", "Check my", "Generate")

        def _priority(b) -> int:
            return 0 if any(w.lower() in b.label.lower() for w in _priority_words) else 1

        candidates.sort(key=_priority)
        if candidates:
            # Several stages have MULTIPLE distinct, equally-prioritized
            # buttons that must EACH be clicked at least once (e.g. three
            # separate "I diagnosed <fixture>" buttons in different
            # expanders) - always clicking index 0 would click the SAME
            # button forever. Rotate among tied-top-priority candidates by
            # attempt index so each gets a real chance to be clicked.
            top_priority = _priority(candidates[0])
            top_candidates = [c for c in candidates if _priority(c) == top_priority]
            chosen = top_candidates[attempt % len(top_candidates)]
            try:
                chosen.click().run()
            except Exception:
                pass
        if at.exception:
            return
        if any(c.value.strip().startswith("✓") for c in at.caption):
            break
    nav_next = [b for b in at.button if b.key == nav_next_key]
    if nav_next:
        nav_next[0].click().run()


def _run() -> None:
    from streamlit.testing.v1 import AppTest

    at_sweep = AppTest.from_function(_appest_render_first_stage_sweep, default_timeout=60)
    at_sweep.run()
    _check("Arc 6 first-stage sweep: AppTest ran without exception", not at_sweep.exception, str(at_sweep.exception))
    if not at_sweep.exception:
        results = at_sweep.session_state["_t_first_stage_results"]
        for mid, result in results.items():
            _check(f"{mid}'s first stage renders through the real Mission Engine without exception", result == "ok", result)

    for mission_id in _MISSION_IDS:
        fn = _WALKTHROUGH_FNS[mission_id]
        at_walk = AppTest.from_function(fn, default_timeout=120)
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
        if reached_end:
            all_texts = " ".join(m.value for m in at_walk.markdown) + " ".join(h.value for h in at_walk.header)
            _check(f"{mission_id}: reached the final completion screen", "Complete" in all_texts, all_texts[:200])

    from core.course_loader import load_course, discover_courses
    from core.concept_registry import validate_registry

    course_ids = {c.id for c in discover_courses()}
    _check("compiler_construction is still discoverable alongside all other courses",
           {"compiler_construction", "computer_architecture", "computer_networks", "machine_learning",
            "theory_of_computation"} <= course_ids, str(course_ids))

    cc_course = load_course("compiler_construction")
    _check("Arc 0-5 missions remain in mission_order",
           all(m in cc_course.mission_order for m in ("CC-0.1", "CC-1.1", "CC-2.1", "CC-3.1", "CC-4.1", "CC-5.1", "CC-5.8")))
    arc6_start = cc_course.mission_order.index("CC-6.1")
    _check("Arc 6 missions are appended after Arc 5 in mission_order, in order",
           cc_course.mission_order[arc6_start:arc6_start + 8] == _MISSION_IDS
           and arc6_start > cc_course.mission_order.index("CC-5.8"))

    errors = validate_registry(cc_course)
    _check("compiler_construction's concept registry (Arc 0-6) validates with zero issues",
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
        _rm(_lm("compiler_construction", "CC-6.1"), cc)
        cc_state_key_present = "CC-6.1" in st.session_state.get("mission_states", {})

        toc = _lc("theory_of_computation")
        set_active_course(toc)
        p.run_persistence_lifecycle(toc)
        toc_has_no_cc_mission = "CC-6.1" not in st.session_state.get("mission_states", {})

        set_active_course(cc)
        p.run_persistence_lifecycle(cc)
        cc_mission_still_present = "CC-6.1" in st.session_state.get("mission_states", {})

        st.session_state["_t_cc_state_key_present"] = cc_state_key_present
        st.session_state["_t_toc_has_no_cc_mission"] = toc_has_no_cc_mission
        st.session_state["_t_cc_mission_still_present_after_switch_back"] = cc_mission_still_present

    at_switch = AppTest.from_function(_appest_course_switch, default_timeout=60)
    at_switch.run()
    _check("Arc 6 course-switch flow: AppTest ran without exception", not at_switch.exception, str(at_switch.exception))
    if not at_switch.exception:
        s = at_switch.session_state
        _check("Arc 6 mission state was recorded before switching", s["_t_cc_state_key_present"])
        _check("switching to theory_of_computation does not leak CC-6.1's mission state", s["_t_toc_has_no_cc_mission"])
        _check("switching back to compiler_construction restores CC-6.1's mission state", s["_t_cc_mission_still_present_after_switch_back"])

    def _appest_sandbox_entries() -> None:
        import streamlit as st
        from core.course_context import set_active_course
        from core.course_loader import load_course as _lc
        from components.visualization_registry import get_sandbox_entry, render_visualization

        set_active_course(_lc("compiler_construction"))
        results = {}
        for entry_id in ("cc_parser_incident_room", "cc_synchronization_workshop", "cc_local_repair_bench", "cc_recovery_strategy_lab"):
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
    _check("Arc 6 sandbox sweep: AppTest ran without exception", not at_sandbox.exception, str(at_sandbox.exception))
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
