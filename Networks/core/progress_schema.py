"""The versioned progress schema: serialize/deserialize/validate for the
ONE existing logical progress model (st.session_state["mission_states"]).

This module does not invent a second progress system. It reads and
writes the exact same structure core.mission_engine already reads and
writes - {mission_id: {"stage_index": int, "responses": dict,
"completed_stages": set[int]}} - so persistence can never diverge from
what Learn/Concepts/Progress/Sandbox already display.

Deliberately NOT persisted (per-component "have I already answered this
widget this render" bookkeeping, e.g. the various *_instances dicts used
by individual visualization components): this is temporary UI state, not
learning state - re-opening an in-progress activity at its real
stage_index is what actually lets a student resume, not remembering
every quiz radio button's exact prior selection.

COURSE AWARENESS: this module holds no course identity of its own -
`course_id`/`application_name` are passed in by the caller (ultimately
core.persistence, sourced from the active CourseConfig's `id`/`title`)
rather than hidden behind a module-level constant. This is what lets a
future second course persist its own progress without colliding with
- or being silently mistaken for - Computer Networks progress. The
payload SHAPE below is unchanged from before this was parameterized;
only where course_id/application_name values come from has changed.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
from typing import Any

CURRENT_SCHEMA_VERSION = 1


def _stringify_response_key(key: Any) -> str:
    return str(key)


def _intify_response_key(key: str) -> int | str:
    try:
        return int(key)
    except (TypeError, ValueError):
        return key


def serialize_progress(
    course_id: str,
    application_name: str,
    mission_states: dict[str, Any],
    layouts: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Convert the real, in-memory mission_states dict into a clean,
    JSON-safe payload - converting `completed_stages` sets to sorted
    lists and normalizing response dict keys to strings (JSON has no
    integer object keys).

    `course_id`/`application_name` are stamped into the payload exactly
    as given by the caller - for Computer Networks these are
    "computer_networks"/"Computer Networks" (the active CourseConfig's
    id/title), producing byte-identical payloads to before this was
    parameterized.
    """
    activities: dict[str, Any] = {}
    for activity_id, state in mission_states.items():
        activities[activity_id] = {
            "stage_index": state.get("stage_index", 0),
            "completed_stages": sorted(state.get("completed_stages", set())),
            "responses": {
                _stringify_response_key(k): v
                for k, v in state.get("responses", {}).items()
            },
        }
        # Only a mission that gained stages after it first shipped records its stage identities (core.stage_layout), so every other
        # activity - and every other course - serializes exactly as before.
        if layouts and activity_id in layouts:
            activities[activity_id]["stage_ids"] = list(layouts[activity_id]["ids"])
    return {
        "schema_version": CURRENT_SCHEMA_VERSION,
        "application": application_name,
        "course_id": course_id,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "progress": {"activities": activities},
    }


def deserialize_progress(payload: dict[str, Any]) -> dict[str, Any]:
    """The inverse of serialize_progress: reconstruct a real
    mission_states-shaped dict from a validated payload. Callers must
    validate_progress() first - this function assumes the payload is
    already known-good and focuses purely on the shape conversion."""
    activities = payload.get("progress", {}).get("activities", {})
    mission_states: dict[str, Any] = {}
    for activity_id, state in activities.items():
        mission_states[activity_id] = {
            "stage_index": state.get("stage_index", 0),
            "completed_stages": set(state.get("completed_stages", [])),
            "responses": {
                _intify_response_key(k): v
                for k, v in state.get("responses", {}).items()
            },
        }
    return mission_states


def validate_progress(
    payload: Any,
    expected_course_id: str,
    expected_application_name: str,
    real_activity_ids: set[str],
    real_stage_counts: dict[str, int],
) -> dict[str, Any]:
    """Genuinely validate an untrusted payload (e.g. an uploaded JSON
    backup) before it's ever deserialized into real session state.
    Returns {"valid": bool, "errors": [...], "warnings": [...],
    "unknown_activities": [...]} - errors block restoration entirely;
    warnings (like unknown/renamed activities) allow a partial, safe
    restoration of everything that IS still valid.

    `expected_course_id` is checked against the payload's own
    "course_id" - a Computer Networks backup validated with
    expected_course_id="machine_learning" (or vice versa) is rejected,
    exactly as a Computer Networks backup is rejected today when it
    isn't one. `expected_application_name` is used only to build a
    readable error message (e.g. "This file is not a Computer Networks
    progress backup.") - it plays no role in the actual check.
    """
    errors: list[str] = []
    warnings: list[str] = []
    unknown_activities: list[str] = []

    if not isinstance(payload, dict):
        return {"valid": False, "errors": ["This is not a valid progress file."], "warnings": [], "unknown_activities": []}

    schema_version = payload.get("schema_version")
    if not isinstance(schema_version, int):
        errors.append("The backup is missing a valid schema version.")
    elif schema_version > CURRENT_SCHEMA_VERSION:
        errors.append("This progress file was created by a newer version of the course.")
    elif schema_version < 1:
        errors.append("The backup contains an unsupported schema version.")

    if payload.get("course_id") != expected_course_id:
        errors.append(f"This file is not a {expected_application_name} progress backup.")

    if errors:
        return {"valid": False, "errors": errors, "warnings": warnings, "unknown_activities": unknown_activities}

    progress = payload.get("progress")
    if not isinstance(progress, dict) or not isinstance(progress.get("activities"), dict):
        return {"valid": False, "errors": ["The backup contains invalid learning-progress data."], "warnings": [], "unknown_activities": []}

    activities = progress["activities"]
    for activity_id, state in activities.items():
        if not isinstance(state, dict):
            errors.append(f"Invalid progress entry for '{activity_id}'.")
            continue
        if activity_id not in real_activity_ids:
            unknown_activities.append(activity_id)
            continue
        stage_index = state.get("stage_index", 0)
        if not isinstance(stage_index, int) or stage_index < 0:
            errors.append(f"'{activity_id}' has an invalid stage number.")
            continue
        total_stages = real_stage_counts.get(activity_id)
        if total_stages is not None and stage_index >= total_stages:
            # Clamp rather than fail outright - a stage count could
            # shrink between course versions; this is recoverable, not
            # a hard validation failure.
            warnings.append(f"'{activity_id}' progress was adjusted to fit the current version of that activity.")
        completed_stages = state.get("completed_stages", [])
        if not isinstance(completed_stages, list) or not all(isinstance(s, int) for s in completed_stages):
            errors.append(f"'{activity_id}' has invalid completed-stage data.")
        responses = state.get("responses", {})
        if not isinstance(responses, dict):
            errors.append(f"'{activity_id}' has invalid response data.")
        saved_ids = state.get("stage_ids")
        if saved_ids is not None and (not isinstance(saved_ids, list) or len(saved_ids) > 500 or not all(isinstance(s, str) and len(s) <= 80 for s in saved_ids)):
            errors.append(f"'{activity_id}' has invalid stage identity data.")

    if unknown_activities:
        warnings.append("Some saved progress referred to activities that are no longer available.")

    if errors:
        return {"valid": False, "errors": errors, "warnings": warnings, "unknown_activities": unknown_activities}

    return {"valid": True, "errors": [], "warnings": warnings, "unknown_activities": unknown_activities}


def sanitize_for_restore(payload: dict[str, Any], real_activity_ids: set[str], real_stage_counts: dict[str, int]) -> dict[str, Any]:
    """Given an already-validated payload, drop unknown activities and
    clamp any stage_index that no longer fits the current activity's
    stage count - never crash, never silently corrupt what IS valid."""
    payload = copy.deepcopy(payload)
    activities = payload.get("progress", {}).get("activities", {})
    cleaned: dict[str, Any] = {}
    for activity_id, state in activities.items():
        if activity_id not in real_activity_ids:
            continue
        total_stages = real_stage_counts.get(activity_id)
        stage_index = state.get("stage_index", 0)
        if total_stages is not None and stage_index >= total_stages:
            stage_index = max(0, total_stages - 1)
        state = dict(state)
        state["stage_index"] = stage_index
        cleaned[activity_id] = state
    payload["progress"]["activities"] = cleaned
    return payload


def _remap_activity(state: dict[str, Any], layout: dict[str, Any]) -> dict[str, Any]:
    """Re-express one saved mission state against the mission's current stage layout (see core.stage_layout).

    Prior work is carried over by stage identity: a saved list of `stage_ids` is matched to the current ids; a save without ids was written against the legacy layout (the
    stages that do not carry `added_in`). Nothing is added to `completed_stages` for a stage the learner never did. If stages were added and the learner had reached the
    completion stage, the completion mark is withdrawn until the added stages are done, and the learner resumes at the first pending added stage."""
    current = layout["ids"]
    saved_ids = state.get("stage_ids")
    if isinstance(saved_ids, list):
        if saved_ids == current:
            return state
        position = {sid: i for i, sid in enumerate(current)}
        mapping: list[int | None] = [position.get(sid) for sid in saved_ids]
    else:
        legacy = layout["legacy_map"]
        mapping = [legacy[j] if j < len(legacy) else None for j in range(len(legacy))]

    def to_new(j: Any) -> int | None:
        return mapping[j] if isinstance(j, int) and 0 <= j < len(mapping) else None

    completed = {to_new(j) for j in state.get("completed_stages", [])} - {None}
    responses: dict[Any, Any] = {}
    for key, value in state.get("responses", {}).items():
        try:
            new_index = to_new(int(key))
        except (TypeError, ValueError):
            responses[key] = value                                   # a non-positional key is not a stage reference
            continue
        if new_index is not None:
            responses[str(new_index)] = value
    stage_index = to_new(state.get("stage_index", 0))
    if stage_index is None:
        stage_index = 0

    pending = [i for i in layout["added"] if i not in completed]
    completion = layout["completion"]
    if pending:
        if completion is not None:
            completed.discard(completion)
        stage_index = min(stage_index, min(pending))                  # resume at the first stage the learner has not yet done

    out = dict(state)
    out["stage_index"] = stage_index
    out["completed_stages"] = sorted(completed)
    out["responses"] = responses
    out["stage_ids"] = list(current)
    return out


def remap_payload(payload: dict[str, Any], layouts: dict[str, dict[str, Any]] | None) -> dict[str, Any]:
    """Return a copy of a (shape-valid) payload whose missions with added stages are expressed against the current layout. A no-op when no mission has added stages."""
    if not layouts:
        return payload
    progress = payload.get("progress")
    activities = progress.get("activities") if isinstance(progress, dict) else None
    if not isinstance(activities, dict):
        return payload
    payload = copy.deepcopy(payload)
    for activity_id, layout in layouts.items():
        state = payload["progress"]["activities"].get(activity_id)
        if isinstance(state, dict):
            payload["progress"]["activities"][activity_id] = _remap_activity(state, layout)
    return payload


def migrate_progress(payload: dict[str, Any]) -> dict[str, Any]:
    """Upgrade an older (but supported) schema version to the current
    one. Currently a no-op since only schema_version 1 has ever existed
    - kept as an explicit seam so future schema changes have one place
    to add real migration steps, rather than scattering version checks
    through the UI."""
    version = payload.get("schema_version")
    if version == CURRENT_SCHEMA_VERSION:
        return payload
    # No migrations defined yet; validate_progress() already rejects
    # anything other than the current version before this is reached.
    return payload


def build_progress_summary(payload: dict[str, Any], real_activity_titles: dict[str, str]) -> dict[str, Any]:
    """A compact, human-readable summary for the restore-preview UI -
    never internal IDs, never raw schema details."""
    activities = payload.get("progress", {}).get("activities", {})
    completed = [aid for aid, s in activities.items() if aid in real_activity_titles and _is_activity_complete(s)]
    exported_at = payload.get("exported_at", "")
    exported_date = exported_at.split("T")[0] if "T" in exported_at else exported_at
    return {
        "exported_date": exported_date,
        "total_known_activities": len(real_activity_titles),
        "completed_count": len(completed),
        "activity_count_in_backup": len([a for a in activities if a in real_activity_titles]),
    }


def _is_activity_complete(state: dict[str, Any]) -> bool:
    # A lightweight, schema-only heuristic for the preview summary - the
    # authoritative "completed" determination still lives in
    # core.learning_path.get_activity_status once the state is actually
    # restored into session_state.
    return bool(state.get("completed_stages"))