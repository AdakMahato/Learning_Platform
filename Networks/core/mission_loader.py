"""Generic mission loading utilities.

Loads a mission definition from
`courses/<course_id>/missions/<mission_id>.yaml` into a typed MissionConfig.
Like course_loader, this module must stay free of any subject-specific logic
(no Computer Networks behavior) so it works unchanged for future courses.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import streamlit as st
import yaml

from core.course_loader import COURSES_DIR

# Fields every mission.yaml must define at the top level.
REQUIRED_MISSION_FIELDS = ("id", "title", "stages")

# Minimum required keys for each supported stage type. Stages are otherwise
# passed through to the Mission Engine as raw dicts, unvalidated beyond this.
STAGE_REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "text": ("content",),
    "question": ("question",),
    # "correct" is checked separately below: a choice stage needs either a
    # static "correct" index or a "correct_from_variant_group" reference
    # (see core.mission_engine), so it isn't always required verbatim.
    "choice": ("question", "options"),
    "concept": ("title", "content"),
    "visualization": ("component",),
    "challenge": ("title", "description"),
    "completion": ("title",),
}

KNOWN_STAGE_TYPES = frozenset(STAGE_REQUIRED_FIELDS)


class MissionLoadError(Exception):
    """Base class for all mission-loading errors."""


class MissionNotFoundError(MissionLoadError):
    """Raised when a mission file cannot be found."""


class MissionConfigError(MissionLoadError):
    """Raised when a mission file exists but is invalid or incomplete."""


@dataclass(frozen=True)
class MissionConfig:
    """Typed, read-only view of a mission's metadata and stage sequence."""

    id: str
    title: str
    difficulty: str
    estimated_time: int
    objectives: list[str] = field(default_factory=list)
    concepts: list[str] = field(default_factory=list)
    modern_connections: list[str] = field(default_factory=list)
    # Each stage is a raw dict; the Mission Engine dispatches on stage["type"].
    # Stage content is intentionally left untyped here since it varies by type.
    stages: list[dict[str, Any]] = field(default_factory=list)
    # Full parsed YAML, kept for forward compatibility with fields this
    # dataclass doesn't model explicitly yet.
    raw: dict[str, Any] = field(default_factory=dict, repr=False)


@st.cache_data
def load_mission(
    course_id: str, mission_id: str, courses_dir: Path | None = None
) -> MissionConfig:
    """Load and validate a mission definition.

    Args:
        course_id: Directory name of the course under courses/.
        mission_id: File name (without extension) under
            courses/<course_id>/missions/.
        courses_dir: Override for the courses root directory. Defaults to
            core.course_loader.COURSES_DIR; mainly useful for testing.

    Returns:
        A populated MissionConfig.

    Raises:
        MissionNotFoundError: If the mission file cannot be found.
        MissionConfigError: If the mission file is invalid or incomplete.
    """
    root = courses_dir if courses_dir is not None else COURSES_DIR
    mission_path = root / course_id / "missions" / f"{mission_id}.yaml"

    if not mission_path.is_file():
        raise MissionNotFoundError(
            f"Mission '{mission_id}' not found for course '{course_id}' "
            f"at {mission_path}"
        )

    data = _read_yaml(mission_path, mission_id)
    _validate_required_fields(data, mission_id)
    _validate_stages(data["stages"], mission_id)

    if data["id"] != mission_id:
        raise MissionConfigError(
            f"Mission file id '{data['id']}' does not match mission file "
            f"name '{mission_id}'"
        )

    return MissionConfig(
        id=data["id"],
        title=data["title"],
        difficulty=data.get("difficulty", "beginner"),
        estimated_time=int(data.get("estimated_time", 0)),
        objectives=list(data.get("objectives", [])),
        concepts=list(data.get("concepts", [])),
        modern_connections=list(data.get("modern_connections", [])),
        stages=list(data["stages"]),
        raw=data,
    )


def _read_yaml(mission_path: Path, mission_id: str) -> dict[str, Any]:
    """Read and parse a mission YAML file, raising a clear error if invalid."""
    try:
        with mission_path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except yaml.YAMLError as exc:
        raise MissionConfigError(
            f"Mission '{mission_id}' has invalid YAML: {exc}"
        ) from exc

    if not isinstance(data, dict):
        raise MissionConfigError(
            f"Mission '{mission_id}' must contain a mapping of fields, "
            f"got {type(data).__name__}"
        )

    return data


def _validate_required_fields(data: dict[str, Any], mission_id: str) -> None:
    """Raise a clear error listing any missing required top-level fields."""
    missing = [name for name in REQUIRED_MISSION_FIELDS if name not in data]
    if missing:
        raise MissionConfigError(
            f"Mission '{mission_id}' is missing required field(s): "
            f"{', '.join(missing)}"
        )


def _validate_stages(stages: Any, mission_id: str) -> None:
    """Validate the stage list's shape and each stage's required fields."""
    if not isinstance(stages, list) or not stages:
        raise MissionConfigError(
            f"Mission '{mission_id}' field 'stages' must be a non-empty list"
        )

    for position, stage in enumerate(stages):
        if not isinstance(stage, dict):
            raise MissionConfigError(
                f"Mission '{mission_id}' stage {position} must be a mapping, "
                f"got {type(stage).__name__}"
            )

        stage_type = stage.get("type")
        if stage_type not in KNOWN_STAGE_TYPES:
            raise MissionConfigError(
                f"Mission '{mission_id}' stage {position} has unknown or "
                f"missing type '{stage_type}'. Known types: "
                f"{', '.join(sorted(KNOWN_STAGE_TYPES))}"
            )

        required = STAGE_REQUIRED_FIELDS[stage_type]
        missing = [name for name in required if name not in stage]
        if missing:
            raise MissionConfigError(
                f"Mission '{mission_id}' stage {position} (type "
                f"'{stage_type}') is missing required field(s): "
                f"{', '.join(missing)}"
            )

        if stage_type == "choice" and "correct" not in stage and "correct_from_variant_group" not in stage:
            raise MissionConfigError(
                f"Mission '{mission_id}' stage {position} (type 'choice') "
                f"must have either 'correct' or 'correct_from_variant_group'."
            )