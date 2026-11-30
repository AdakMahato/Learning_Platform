"""Progress migration for missions that gain stages after learners may already have progress in them (core.stage_layout, core.progress_schema.remap_payload).

Platform-level (course-neutral) behaviour is tested with synthetic stage lists; then every course is loaded to prove that a course without added stages serializes, loads and
restores exactly as before, and that the Cognitive Computing missions that carry `added_in` stages migrate saved progress by stage identity."""

from __future__ import annotations

import copy
import json

import pytest

from core import persistence as P
from core import progress_schema as ps
from core.course_loader import discover_courses, load_course
from core.learning_path import get_learning_path
from core.mission_loader import load_mission
from core.stage_layout import COMPLETION_ID, layout_of, layouts_for, pending_added, stage_ids


def mission(n_old=4, added_at=(2,)):
    """Original stages A,B,C,D + completion; `added_at` are positions (in the NEW list) of inserted lab stages."""
    base = [{"type": "visualization", "design_id": f"M-S{i + 1}", "title": f"S{i + 1}"} for i in range(n_old)]
    stages = list(base)
    for k, pos in enumerate(added_at):
        stages.insert(pos, {"type": "visualization", "design_id": f"M-L{k + 1}", "title": f"Lab {k + 1}", "added_in": "lab-bench"})
    stages.append({"type": "completion", "title": "Done"})
    return stages


STAGES = mission()                                    # S1 S2 L1 S3 S4 done  -> indices 0 1 2 3 4 5
LAYOUT = layout_of(STAGES)
LAYOUTS = {"M": LAYOUT}


def payload(state, with_ids=None):
    s = dict(state)
    if with_ids is not None:
        s["stage_ids"] = with_ids
    return {"schema_version": 1, "course_id": "c", "application": "C", "progress": {"activities": {"M": s}}}


def remapped(state, with_ids=None):
    return ps.remap_payload(payload(state, with_ids), LAYOUTS)["progress"]["activities"]["M"]


def test_layout_identity_and_legacy_map():
    assert stage_ids(STAGES) == ["M-S1", "M-S2", "M-L1", "M-S3", "M-S4", COMPLETION_ID]
    assert LAYOUT["added"] == [2] and LAYOUT["completion"] == 5 and LAYOUT["legacy_map"] == [0, 1, 3, 4, 5]
    assert layout_of(mission(added_at=())) is None and layouts_for({"X": mission(added_at=())}) == {}
    assert pending_added(LAYOUT, {0, 1}) == [2] and pending_added(LAYOUT, {0, 1, 2}) == [] and pending_added(None, set()) == []


def test_a_finished_legacy_learner_keeps_old_work_but_must_do_the_new_stage():
    old = {"stage_index": 4, "completed_stages": [0, 1, 2, 3, 4], "responses": {"0": "a", "3": "d"}}       # legacy: S1 S2 S3 S4 done(4)
    new = remapped(old)
    assert new["completed_stages"] == [0, 1, 3, 4]                       # S1 S2 S3 S4 kept at their NEW positions; the completion mark (new 5) is absent
    assert 2 not in new["completed_stages"] and 5 not in new["completed_stages"]
    assert new["stage_index"] == 2                                         # resumes at the first pending lab
    assert new["responses"] == {"0": "a", "4": "d"}                       # the answer to old stage 3 (S4) now lives at position 4
    assert new["stage_ids"] == stage_ids(STAGES)


def test_old_completed_positions_are_translated_not_copied():
    # legacy positions 0,1,2,3 are S1,S2,S3,S4 and 4 is the completion screen
    new = remapped({"stage_index": 4, "completed_stages": [0, 1, 2, 3, 4], "responses": {"2": "x", "3": "y"}})
    assert new["completed_stages"] == [0, 1, 3, 4]
    assert new["responses"] == {"3": "x", "4": "y"}                       # S3 moved 2 -> 3 and S4 moved 3 -> 4
    assert 5 not in new["completed_stages"]


def test_a_mid_progress_learner_past_the_insertion_point_is_rewound_to_it():
    new = remapped({"stage_index": 2, "completed_stages": [0, 1], "responses": {}})          # legacy: at S3 with S1,S2 done
    assert new["completed_stages"] == [0, 1] and new["stage_index"] == 2                      # S3 is now position 3, but the lab at 2 is pending
    new = remapped({"stage_index": 3, "completed_stages": [0, 1, 2], "responses": {}})        # legacy: at S4 with S1..S3 done
    assert new["completed_stages"] == [0, 1, 3] and new["stage_index"] == 2                   # cannot reach the completion stage without the lab


def test_a_learner_before_the_insertion_point_is_untouched_in_position():
    new = remapped({"stage_index": 1, "completed_stages": [0], "responses": {}})
    assert new["completed_stages"] == [0] and new["stage_index"] == 1


def test_already_current_saves_are_left_alone_and_the_remap_is_idempotent():
    cur = stage_ids(STAGES)
    done = {"stage_index": 5, "completed_stages": [0, 1, 2, 3, 4, 5], "responses": {"2": "lab"}}
    assert remapped(done, cur) == {**done, "stage_ids": cur}            # a learner who did the lab keeps the completion mark
    once = remapped({"stage_index": 4, "completed_stages": [0, 1, 2, 3, 4], "responses": {}})
    twice = ps.remap_payload(payload(once), LAYOUTS)["progress"]["activities"]["M"]
    assert twice == once


def test_saved_stage_identities_beat_positions():
    # a save written against a layout where the lab sat elsewhere is matched by id
    ids = ["M-S1", "M-L1", "M-S2", "M-S3", "M-S4", COMPLETION_ID]
    new = remapped({"stage_index": 1, "completed_stages": [0, 1], "responses": {}}, ids)     # S1 and the lab done under the other layout
    assert new["completed_stages"] == [0, 2]                                                    # S1 -> 0, lab (id M-L1) -> 2
    gone = remapped({"stage_index": 1, "completed_stages": [0, 1], "responses": {}}, ["M-S1", "M-GONE", "M-S2"])
    assert gone["completed_stages"] == [0]                                                      # an unknown stage id is dropped, never invented


def test_nothing_is_marked_complete_for_a_stage_the_learner_never_did():
    for old in ({"stage_index": 0, "completed_stages": [], "responses": {}}, {"stage_index": 4, "completed_stages": [0, 1, 2, 3, 4], "responses": {}}):
        new = remapped(old)
        assert 2 not in new["completed_stages"]


def test_out_of_range_and_malformed_legacy_state_never_crashes():
    new = remapped({"stage_index": 99, "completed_stages": [0, 77, -1], "responses": {"x": 1, "99": 2}})
    assert new["completed_stages"] == [0] and new["responses"] == {"x": 1}
    assert ps.remap_payload({"progress": "nope"}, LAYOUTS) == {"progress": "nope"}
    assert ps.remap_payload(payload({"stage_index": 0}), None) == payload({"stage_index": 0})
    assert ps.remap_payload(payload({"stage_index": 0}), {"OTHER": LAYOUT}) == payload({"stage_index": 0})


def test_stage_identity_data_is_validated():
    ok = ps.validate_progress({**payload({"stage_index": 0}), "course_id": "c"}, "c", "C", {"M"}, {"M": 6})
    assert ok["valid"]
    for bad in ("x", [1], ["a"] * 501, ["x" * 81], {"a": 1}):
        res = ps.validate_progress(payload({"stage_index": 0, "stage_ids": bad}), "c", "C", {"M"}, {"M": 6})
        assert not res["valid"] and any("stage identity" in e for e in res["errors"]), bad


def test_serialization_records_identities_only_for_missions_with_added_stages():
    states = {"M": {"stage_index": 0, "completed_stages": {0}, "responses": {}}, "N": {"stage_index": 0, "completed_stages": set(), "responses": {}}}
    out = ps.serialize_progress("c", "C", states, LAYOUTS)["progress"]["activities"]
    assert out["M"]["stage_ids"] == stage_ids(STAGES) and "stage_ids" not in out["N"]
    plain = ps.serialize_progress("c", "C", states)["progress"]["activities"]
    assert all("stage_ids" not in v for v in plain.values())


def test_round_trip_through_storage_and_export_import():
    backend = P.InMemoryStorageBackend()
    legacy = {"schema_version": 1, "application": "C", "course_id": "c", "progress": {"activities": {"M": {"stage_index": 4, "completed_stages": [0, 1, 2, 3, 4], "responses": {}}}}}
    backend.set_item(P._progress_key_for("c"), json.dumps(legacy))
    loaded = P.load_progress(backend, "c", "C", {"M"}, {"M": 6}, LAYOUTS)
    assert loaded["M"]["completed_stages"] == {0, 1, 3, 4} and loaded["M"]["stage_index"] == 2
    assert P.save_progress(backend, "c", "C", loaded, LAYOUTS)
    again = P.load_progress(backend, "c", "C", {"M"}, {"M": 6}, LAYOUTS)
    assert again == loaded
    content, _name = P.export_progress("c", "C", loaded, LAYOUTS)
    res = P.parse_uploaded_progress(content.encode("utf-8"), "c", "C", {"M"}, {"M": 6}, LAYOUTS)
    assert res["ok"] and ps.deserialize_progress(res["payload"])["M"]["completed_stages"] == {0, 1, 3, 4}
    res2 = P.parse_uploaded_progress(json.dumps(legacy).encode("utf-8"), "c", "C", {"M"}, {"M": 6}, LAYOUTS)      # an old backup file is migrated on import
    assert res2["ok"] and res2["payload"]["progress"]["activities"]["M"]["completed_stages"] == [0, 1, 3, 4]


def _all_courses():
    return discover_courses()


def test_every_course_without_added_stages_is_byte_identical():
    courses = _all_courses()
    assert len(courses) >= 6
    for course in courses:
        path = get_learning_path(course)
        stage_lists = {a.id: load_mission(course.id, a.id).stages for a in path}
        layouts = layouts_for(stage_lists)
        if course.id != "cognitive_computing":
            assert layouts == {}, course.id
        states = {aid: {"stage_index": min(1, len(st) - 1), "completed_stages": {0}, "responses": {0: "x"}} for aid, st in list(stage_lists.items())[:5]}
        if course.id != "cognitive_computing":
            assert ps.serialize_progress(course.id, course.title, states, layouts)["progress"] == ps.serialize_progress(course.id, course.title, states)["progress"]
            pl = ps.serialize_progress(course.id, course.title, states, layouts)
            assert ps.remap_payload(pl, layouts) is pl                                  # no layouts -> the very same object comes back
            backend = P.InMemoryStorageBackend()
            P.save_progress(backend, course.id, course.title, states, layouts)
            ids = {a.id for a in path}
            counts = {k: len(v) for k, v in stage_lists.items()}
            assert P.load_progress(backend, course.id, course.title, ids, counts, layouts) == P.load_progress(backend, course.id, course.title, ids, counts)


def test_cognitive_computing_added_stages_are_consistent_with_the_registry():
    course = load_course("cognitive_computing")
    path = get_learning_path(course)
    for a in path:
        stages = load_mission(course.id, a.id).stages
        lay = layout_of(stages)
        if lay is None:
            continue
        assert stages[-1]["type"] == "completion"
        assert all(stages[i].get("design_id") for i in lay["added"]), a.id             # every added stage has a stable id
        ids = stage_ids(stages)
        assert len(set(ids)) == len(ids), a.id


def test_the_mission_notice_is_shown_to_a_learner_with_prior_work_only():
    from streamlit.testing.v1 import AppTest

    def script():
        import streamlit as st

        from core.mission_engine import _render_added_stage_notice
        from types import SimpleNamespace
        _render_added_stage_notice(SimpleNamespace(stages=st.session_state["_stages"]), st.session_state["_state"])

    for state, shown in (({"completed_stages": {0, 1, 3, 4}}, True), ({"completed_stages": set()}, False), ({"completed_stages": {0, 1, 2, 3, 4, 5}}, False)):
        at = AppTest.from_function(script, default_timeout=90)
        at.session_state["_stages"] = copy.deepcopy(STAGES)
        at.session_state["_state"] = state
        at.run()
        assert not at.exception
        assert bool(at.info) is shown
        if shown:
            assert "Lab 1" in at.info[0].value and "kept" in at.info[0].value
