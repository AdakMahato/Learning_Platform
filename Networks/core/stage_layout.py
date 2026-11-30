"""Stable stage identities and the layout of a mission that gained stages after learners may already have progress in it.

Saved progress records stage *positions* (`stage_index`, `completed_stages`, response keys). Inserting a stage shifts every later position, so a finished mission would silently
become unfinished and saved positions would point at the wrong stage. This module is the one place that describes a mission's stage layout so progress can be re-mapped by
identity instead of by position.

The convention is plain mission data, with no course identity anywhere in this module:
  * a stage inserted after the mission first shipped carries `added_in: <tag>` in its YAML;
  * the *legacy layout* of a mission is its stages without `added_in`, in order - exactly what an older save was written against;
  * a stage's identity is its `design_id` when it has one, `@completion` for the completion stage, and `#<position>` otherwise.
A mission without any `added_in` stage has no layout record, so every other mission and course is untouched byte for byte.
"""

from __future__ import annotations

from typing import Any

ADDED_KEY = "added_in"
COMPLETION_ID = "@completion"


def stage_ids(stages: list[dict[str, Any]]) -> list[str]:
    """One identity per stage, in current order (positional fallback only for stages that declare no design_id)."""
    ids: list[str] = []
    for position, stage in enumerate(stages):
        if stage.get("type") == "completion":
            ids.append(COMPLETION_ID)
        elif isinstance(stage.get("design_id"), str) and stage["design_id"]:
            ids.append(stage["design_id"])
        else:
            ids.append(f"#{position}")
    return ids


def added_indices(stages: list[dict[str, Any]]) -> list[int]:
    return [i for i, s in enumerate(stages) if s.get(ADDED_KEY)]


def layout_of(stages: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The layout record for a mission with added stages, else None.

    {"ids": current identities, "added": indices of added stages, "completion": index of the completion stage (or None),
     "legacy_map": for each legacy position, the current position of that same stage}."""
    added = added_indices(stages)
    if not added:
        return None
    completion = next((i for i, s in enumerate(stages) if s.get("type") == "completion"), None)
    legacy_map = [i for i, s in enumerate(stages) if not s.get(ADDED_KEY)]
    return {"ids": stage_ids(stages), "added": added, "completion": completion, "legacy_map": legacy_map}


def layouts_for(stage_lists: dict[str, list[dict[str, Any]]]) -> dict[str, dict[str, Any]]:
    """{mission_id: layout} for the missions that have added stages (empty for every course that has none)."""
    out: dict[str, dict[str, Any]] = {}
    for mission_id, stages in stage_lists.items():
        layout = layout_of(stages)
        if layout is not None:
            out[mission_id] = layout
    return out


def pending_added(layout: dict[str, Any] | None, completed: set[int]) -> list[int]:
    """Added stages that this learner has not completed yet (what the mission still requires of them)."""
    if not layout:
        return []
    return [i for i in layout["added"] if i not in completed]
