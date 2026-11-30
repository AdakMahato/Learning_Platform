"""Integration tests for Compiler Construction Arc 4 (Part 75): course
discovery with Arc 4 present, Arc 0/1/2/3 remaining intact, mission-engine
rendering for every Arc 4 mission, a full real-interaction walkthrough of
CC-4.1, registry validation, course-switch isolation, and every Arc 4
Sandbox entry rendering through the exact same generic path pages/sandbox.py
uses. Mirrors cc_arc3_integration_tests.py's established pattern.

Per Part 76's explicit project policy, this is real AppTest/Streamlit-
testing-v1 interaction (widgets set, reruns triggered, state verified) -
NOT a live browser walkthrough, which Arc 4 deliberately does not use as
its primary QA mechanism.

Run via:
    python -m components.compiler_construction.cc_arc4_integration_tests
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
    for mid in ("CC-4.1", "CC-4.2", "CC-4.3", "CC-4.4", "CC-4.5", "CC-4.6", "CC-4.7", "CC-4.8"):
        mission = load_mission("compiler_construction", mid)
        try:
            render_mission(mission, course)
            results[mid] = "ok"
        except Exception as e:  # pragma: no cover
            results[mid] = f"EXCEPTION: {e}"
    st.session_state["_t_first_stage_results"] = results


def _appest_full_cc41_walkthrough() -> None:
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

    mission = load_mission("compiler_construction", "CC-4.1")
    st.session_state["_t_cc41_stage_count"] = len(mission.stages)
    render_mission(mission, course)


def _drive_stage_to_completion(at, stage_index: int, mission_id: str = "CC-4.1") -> None:
    nav_next_key = f"{mission_id}_{stage_index}_next"
    nav_prev_key = f"{mission_id}_{stage_index}_previous"
    for attempt in range(18):
        try:
            # Phase 1: commit any selectbox change FIRST, in its own run.
            # Several Arc 4 stages key a dependent radio on the selectbox's
            # current value (e.g. key=f"{instance_id}_pick_{lookahead}") -
            # changing the selectbox materializes a brand-new, unset radio
            # only on the NEXT render. Setting both in one batch before a
            # single at.run() always lands the radio update on the widget's
            # PREVIOUS (now-stale) key, so the pick is silently lost. Running
            # the selectbox change alone first ensures the radio we see
            # afterward is the real, freshly-keyed one for this lookahead.
            changed_select = False
            for pos, sb in enumerate(at.selectbox):
                if len(sb.options) > 1:
                    # Offset each selectbox's cycle phase by its position in
                    # the widget list (`attempt + pos`, not just `attempt`).
                    # Several stages render multiple independent selectboxes
                    # that must simultaneously land on DIFFERENT correct
                    # answers (e.g. three selects needing indices 0, 1, 2
                    # respectively) - cycling them all on the same phase can
                    # never hit that combination, since attempt % n cannot
                    # equal 0, 1, AND 2 at once for the same attempt value.
                    cycle = attempt + pos
                    # Skip a literal "(choose)" placeholder at index 0 (real
                    # in several Arc 3/Arc 4 production-picker selectboxes),
                    # but otherwise cycle through the FULL option range
                    # including index 0, since index 0 is often a genuine,
                    # necessary answer (e.g. the first real lookahead token).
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
            # Phase 2: now set radios/checkboxes/etc. against the CURRENT
            # (possibly freshly re-keyed) widget set.
            for radio in at.radio:
                if radio.options:
                    # Cycle through EVERY option across attempts (not just
                    # "if unset, pick the first") - several Arc 4 stages
                    # have a correctness condition that depends on a
                    # freely-choosable selectbox elsewhere on the page, so
                    # blindly picking option 0 every time can never reach
                    # the correct combination.
                    idx = attempt % len(radio.options)
                    if radio.value != radio.options[idx]:
                        radio.set_value(radio.options[idx])
            for cb in at.checkbox:
                if not cb.value:
                    cb.check()
            for ms in at.multiselect:
                if ms.options:
                    # Cycle through decreasing-size prefixes across attempts,
                    # so an exact-match requirement (e.g. "select exactly
                    # the 3 correct options out of 5") is eventually hit -
                    # mirrors Arc 3's selectbox-option-cycling pattern.
                    n = len(ms.options)
                    size = max(1, n - (attempt % n))
                    candidate = list(ms.options[:size])
                    if list(ms.value or []) != candidate:
                        ms.set_value(candidate)
            for ta in at.text_area:
                if not (ta.value or "").strip():
                    ta.set_value("A genuine test answer covering the required reasoning for this stage.")
            for ti in at.text_input:
                if not (ti.value or "").strip():
                    ti.set_value("test EOF answer")
        except Exception:
            pass
        at.run()
        candidates = [b for b in at.button if b.key not in (nav_next_key, nav_prev_key)]
        _priority_words = ("Submit", "Check", "Confirm", "Apply", "Begin", "I see", "I understand",
                            "I followed", "I opened", "I traced", "Persist", "Freeze")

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
    _check("Arc 4 first-stage sweep: AppTest ran without exception", not at_sweep.exception, str(at_sweep.exception))
    if not at_sweep.exception:
        results = at_sweep.session_state["_t_first_stage_results"]
        for mid, result in results.items():
            _check(f"{mid}'s first stage renders through the real Mission Engine without exception", result == "ok", result)

    at_walk = AppTest.from_function(_appest_full_cc41_walkthrough, default_timeout=60)
    at_walk.run()
    _check("CC-4.1 initial render: AppTest ran without exception", not at_walk.exception, str(at_walk.exception))
    if not at_walk.exception:
        total_stages = at_walk.session_state["_t_cc41_stage_count"]
        for i in range(total_stages - 1):
            _drive_stage_to_completion(at_walk, i)
            _check(f"CC-4.1: no exception after driving stage {i} toward completion", not at_walk.exception, str(at_walk.exception))
            if at_walk.exception:
                break
        else:
            header_text = " ".join(h.value for h in at_walk.header)
            _check("CC-4.1: reached the final completion screen (its header text is visible)",
                   "One-Token Decision" in header_text, header_text[:200])

    from core.course_loader import load_course, discover_courses
    from core.concept_registry import validate_registry

    course_ids = {c.id for c in discover_courses()}
    _check("compiler_construction is still discoverable alongside all other courses",
           {"compiler_construction", "computer_architecture", "computer_networks", "machine_learning",
            "theory_of_computation"} <= course_ids, str(course_ids))

    cc_course = load_course("compiler_construction")
    _check("Arc 0, Arc 1, Arc 2, and Arc 3 missions remain in mission_order",
           all(m in cc_course.mission_order for m in ("CC-0.1", "CC-1.1", "CC-1.7", "CC-2.1", "CC-2.8", "CC-3.1", "CC-3.8")))
    # Position-based (not tail-slice) so a later arc appended after Arc 4
    # (e.g. Arc 5) does not make this assertion stale.
    _arc4_ids = ["CC-4.1", "CC-4.2", "CC-4.3", "CC-4.4", "CC-4.5", "CC-4.6", "CC-4.7", "CC-4.8"]
    _arc4_start = cc_course.mission_order.index("CC-4.1")
    _check("Arc 4 missions are appended after Arc 3 in mission_order, in order",
           cc_course.mission_order[_arc4_start:_arc4_start + 8] == _arc4_ids
           and _arc4_start > cc_course.mission_order.index("CC-3.8"))

    errors = validate_registry(cc_course)
    _check("compiler_construction's concept registry (Arc 0+1+2+3+4) validates with zero issues",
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
        _rm(_lm("compiler_construction", "CC-4.1"), cc)
        cc_state_key_present = "CC-4.1" in st.session_state.get("mission_states", {})

        toc = _lc("theory_of_computation")
        set_active_course(toc)
        p.run_persistence_lifecycle(toc)
        toc_has_no_cc_mission = "CC-4.1" not in st.session_state.get("mission_states", {})

        set_active_course(cc)
        p.run_persistence_lifecycle(cc)
        cc_mission_still_present = "CC-4.1" in st.session_state.get("mission_states", {})

        st.session_state["_t_cc_state_key_present"] = cc_state_key_present
        st.session_state["_t_toc_has_no_cc_mission"] = toc_has_no_cc_mission
        st.session_state["_t_cc_mission_still_present_after_switch_back"] = cc_mission_still_present

    at_switch = AppTest.from_function(_appest_course_switch, default_timeout=60)
    at_switch.run()
    _check("Arc 4 course-switch flow: AppTest ran without exception", not at_switch.exception, str(at_switch.exception))
    if not at_switch.exception:
        s = at_switch.session_state
        _check("Arc 4 mission state was recorded before switching", s["_t_cc_state_key_present"])
        _check("switching to theory_of_computation does not leak CC-4.1's mission state", s["_t_toc_has_no_cc_mission"])
        _check("switching back to compiler_construction restores CC-4.1's mission state", s["_t_cc_mission_still_present_after_switch_back"])

    def _appest_sandbox_entries() -> None:
        import streamlit as st
        from core.course_context import set_active_course
        from core.course_loader import load_course as _lc
        from components.visualization_registry import get_sandbox_entry, render_visualization

        set_active_course(_lc("compiler_construction"))
        results = {}
        for entry_id in ("cc_first_nullable_observatory", "cc_follow_explorer", "cc_ll1_grammar_workshop", "cc_predictive_table_lab"):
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
    _check("Arc 4 sandbox sweep: AppTest ran without exception", not at_sandbox.exception, str(at_sandbox.exception))
    if not at_sandbox.exception:
        for entry_id, result in at_sandbox.session_state["_t_sandbox_results"].items():
            _check(f"Sandbox entry '{entry_id}' renders without exception", result == "ok", result)

    # Focused regression: the LL(1) Grammar Workshop Sandbox tool must
    # recompute (never leave stale) FIRST/FOLLOW/table results after an
    # in-place grammar transformation (direct-left-recursion elimination).
    # Drives: grammar A (has direct left recursion, real conflicts possible)
    # -> click "Eliminate direct left recursion" -> grammar B (transformed)
    # -> the UI must show a freshly recomputed table result for B, not the
    # pre-transformation conflict summary for A.
    def _appest_ll1_workshop_recompute() -> None:
        import streamlit as st
        from core.course_context import set_active_course
        from core.course_loader import load_course as _lc
        from components.visualization_registry import get_sandbox_entry, render_visualization

        set_active_course(_lc("compiler_construction"))
        entry_data = get_sandbox_entry(_lc("compiler_construction"), "cc_ll1_grammar_workshop")
        config = {**entry_data.get("config", {}), "instance_id": "t_ll1_workshop"}
        render_visualization(entry_data["component_id"], config)

    at_recompute = AppTest.from_function(_appest_ll1_workshop_recompute, default_timeout=60)
    at_recompute.run()
    _check("LL(1) Workshop: initial render has no exception", not at_recompute.exception, str(at_recompute.exception))
    if not at_recompute.exception:
        sb = [s for s in at_recompute.selectbox if s.key == "t_ll1_workshop_choice"]
        if sb:
            sb[0].select("Direct left recursion (E → E + T | T)")
            at_recompute.run()
        elim_buttons = [b for b in at_recompute.button if b.key == "t_ll1_workshop_elim"]
        _check("LL(1) Workshop: the direct-left-recursion fixture offers an eliminate button", bool(elim_buttons))
        if elim_buttons:
            elim_buttons[0].click().run()
            _check("LL(1) Workshop: no exception after eliminating left recursion", not at_recompute.exception, str(at_recompute.exception))
            body_text = " ".join(m.value for m in at_recompute.markdown) + " ".join(getattr(a, "value", "") for a in list(at_recompute.success) + list(at_recompute.warning))
            _check("LL(1) Workshop: shows a recomputed post-transformation table result (not silently stale)",
                   "Recomputed the table for the transformed grammar" in body_text or "conflict cell(s) remain in the transformed grammar" in body_text,
                   body_text[:300])

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


_run()
