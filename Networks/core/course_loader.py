"""Generic course loading utilities.

Loads a course's `course.yaml` definition from `courses/<course_id>/course.yaml`
into a typed CourseConfig. This module must stay free of any Computer
Networks-specific logic so the same loader works for future courses such as
Operating Systems or DBMS.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import streamlit as st
import yaml

# Root directory containing one subdirectory per course.
COURSES_DIR = Path(__file__).resolve().parent.parent / "courses"
_PLATFORM_ROOT = Path(__file__).resolve().parent.parent.parent
_COURSE_FOLDER_MAP = {
    "computer_networks": "cn_story_lab",
    "computer_architecture": "ca_story_lab",
    "compiler_construction": "cc_story_lab",
    "cognitive_computing": "cog_story_lab",
    "machine_learning": "ml_story_lab",
    "quantum_computing": "qc_story_lab",
    "theory_of_computation": "toc_story_lab",
}

# Fields every course.yaml must define.
REQUIRED_FIELDS = ("id", "title", "description", "features", "mission_order")


class CourseLoadError(Exception):
    """Base class for all course-loading errors."""


class CourseNotFoundError(CourseLoadError):
    """Raised when a course directory or its course.yaml cannot be found."""


class CourseConfigError(CourseLoadError):
    """Raised when course.yaml exists but is invalid or incomplete."""


@dataclass(frozen=True)
class CourseConfig:
    """Typed, read-only view of a course's metadata."""

    id: str
    title: str
    short_title: str
    description: str
    icon: str
    level: str
    version: str
    features: dict[str, bool] = field(default_factory=dict)
    mission_order: list[str] = field(default_factory=list)
    # Full parsed YAML, kept for forward compatibility with fields this
    # dataclass doesn't model explicitly yet.
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    def has_feature(self, name: str) -> bool:
        """Return whether a named feature is enabled for this course."""
        return bool(self.features.get(name, False))


@st.cache_data
def load_course(course_id: str, courses_dir: Path | None = None) -> CourseConfig:
    """Load and validate a course definition by its directory name.

    Args:
        course_id: Directory name under courses/, e.g. "computer_networks".
        courses_dir: Override for the courses root directory. Defaults to
            COURSES_DIR; mainly useful for testing.

    Returns:
        A populated CourseConfig.

    Raises:
        CourseNotFoundError: If the course directory or course.yaml is missing.
        CourseConfigError: If course.yaml is invalid or missing required fields.
    """
    if courses_dir is not None:
        course_dir = courses_dir / course_id
    elif course_id in _COURSE_FOLDER_MAP and (_PLATFORM_ROOT / _COURSE_FOLDER_MAP[course_id]).is_dir():
        course_dir = _PLATFORM_ROOT / _COURSE_FOLDER_MAP[course_id]
    else:
        course_dir = COURSES_DIR / course_id

    if not course_dir.is_dir():
        raise CourseNotFoundError(
            f"Course '{course_id}' not found: no directory at {course_dir}"
        )

    config_path = course_dir / "course.yaml"
    if not config_path.is_file():
        raise CourseNotFoundError(
            f"Course '{course_id}' is missing its course.yaml at {config_path}"
        )

    data = _read_yaml(config_path, course_id)
    _validate_required_fields(data, course_id)
    _validate_field_types(data, course_id)

    if data["id"] != course_id:
        raise CourseConfigError(
            f"course.yaml id '{data['id']}' does not match course directory "
            f"'{course_id}'"
        )

    return CourseConfig(
        id=data["id"],
        title=data["title"],
        short_title=data.get("short_title", data["title"]),
        description=str(data["description"]).strip(),
        icon=data.get("icon", "📘"),
        level=data.get("level", "undergraduate"),
        version=data.get("version", "0.1.0"),
        features=dict(data["features"]),
        mission_order=list(data["mission_order"]),
        raw=data,
    )


def discover_courses(courses_dir: Path | None = None) -> list[CourseConfig]:
    """Discover every valid course under `courses_dir` (default COURSES_DIR).

    A subdirectory is treated as a course candidate only if it contains
    a course.yaml file - anything else (stray files, directories with
    no course.yaml, __pycache__, etc.) is silently skipped, since it
    simply isn't a course. A candidate that DOES have a course.yaml but
    fails to load (missing required fields, invalid YAML, id mismatch)
    is NOT silently hidden: load_course()'s own CourseNotFoundError/
    CourseConfigError propagates, naming the broken course clearly,
    exactly as a direct load_course() call would - a malformed course
    definition is a real problem worth surfacing, not something to
    quietly omit from the list.

    Returns courses sorted by id, for a stable, predictable order that
    needs no separate configuration to keep in sync with courses/.
    """
    root = courses_dir if courses_dir is not None else COURSES_DIR
    if not root.is_dir():
        return []
    course_ids = sorted(
        entry.name for entry in root.iterdir()
        if entry.is_dir() and (entry / "course.yaml").is_file()
    )
    return [load_course(course_id, courses_dir=root) for course_id in course_ids]


def _read_yaml(config_path: Path, course_id: str) -> dict[str, Any]:
    """Read and parse course.yaml, raising a clear error on invalid YAML."""
    try:
        with config_path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except yaml.YAMLError as exc:
        raise CourseConfigError(
            f"Course '{course_id}' has invalid YAML in course.yaml: {exc}"
        ) from exc

    if not isinstance(data, dict):
        raise CourseConfigError(
            f"Course '{course_id}' course.yaml must contain a mapping of "
            f"fields, got {type(data).__name__}"
        )

    return data


def _validate_required_fields(data: dict[str, Any], course_id: str) -> None:
    """Raise a clear error listing any missing required fields."""
    missing = [name for name in REQUIRED_FIELDS if name not in data]
    if missing:
        raise CourseConfigError(
            f"Course '{course_id}' course.yaml is missing required field(s): "
            f"{', '.join(missing)}"
        )


def _validate_field_types(data: dict[str, Any], course_id: str) -> None:
    """Raise a clear error if required fields have the wrong shape."""
    if not isinstance(data["features"], dict):
        raise CourseConfigError(
            f"Course '{course_id}' field 'features' must be a mapping, "
            f"got {type(data['features']).__name__}"
        )
    if not isinstance(data["mission_order"], list):
        raise CourseConfigError(
            f"Course '{course_id}' field 'mission_order' must be a list, "
            f"got {type(data['mission_order']).__name__}"
        )