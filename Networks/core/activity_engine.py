"""Generic Learning Experience dispatcher.

Routes a loaded activity's content object to the correct "Experience
Engine" based on its declared `type`, so a caller (e.g. pages/missions.py)
never needs to know which engine implementation actually renders a given
activity - only that a renderer is registered for its type.

This module owns dispatch only:
    1. determine the activity's type,
    2. find the registered renderer for that type,
    3. invoke it,
    4. fail clearly if no renderer is registered.

It owns no curriculum sequencing (core.learning_path), no persistence
(core.persistence), no assessment, no concept management
(core.concept_registry), and no visualization registration
(components.visualization_registry) - those remain separate concerns.
"""

from __future__ import annotations

from typing import Callable

from core.course_loader import CourseConfig
from core.learning_path import TYPE_LABELS
from core.mission_engine import render_mission
from core.mission_loader import MissionConfig

ActivityRenderer = Callable[[MissionConfig, "CourseConfig | None"], None]


class UnsupportedActivityTypeError(Exception):
    """Raised when an activity's declared type has no registered Experience Engine."""


def _render_mission_activity(activity: MissionConfig, course: CourseConfig | None) -> None:
    """Adapter only - delegates entirely to the existing Mission Engine.
    Duplicates none of its behavior and owns none of its state.
    """
    render_mission(activity, course)


# type -> Experience Engine. Every type in core.learning_path.TYPE_LABELS
# (mission, story, puzzle, investigation, lab, workshop) is, today, the
# same stages-based content format the Mission Engine already renders -
# that taxonomy label describes the activity for display purposes only
# (see TYPE_LABELS' own usage) and has never itself selected a rendering
# engine. Registering all of them here - rather than the literal string
# "mission" alone - is what keeps every existing Computer Networks
# activity, regardless of its declared type, routed through the exact
# same Mission Engine it uses today.
#
# A genuinely new activity *format* (e.g. a future engine with its own
# content shape, not just a new display label) earns its own entry only
# once that engine actually exists. Until then, dispatching an unknown
# type here would be inventing fallback behavior, which this module
# deliberately does not do - see render_activity below.
_EXPERIENCE_ENGINES: dict[str, ActivityRenderer] = {
    activity_type: _render_mission_activity for activity_type in TYPE_LABELS
}


def get_activity_type(activity: MissionConfig) -> str:
    """Return an activity's declared type, defaulting to "mission".

    This mirrors the exact same default core.learning_path's
    _activity_from_mission already applies, so behavior for content with
    no explicit `type:` field is unchanged by introducing this dispatcher.
    """
    return str(activity.raw.get("type", "mission"))


def render_activity(activity: MissionConfig, course: CourseConfig | None = None) -> None:
    """Render a loaded activity through its registered Experience Engine.

    Args:
        activity: The loaded activity content (a MissionConfig today - the
            only content shape that exists).
        course: The currently loaded course, passed through to the engine
            (e.g. for completion "next activity" resolution).

    Raises:
        UnsupportedActivityTypeError: If no Experience Engine is
            registered for this activity's type. This is deliberate:
            an unrecognized type must fail clearly rather than silently
            falling back to the Mission Engine or any other guess.
    """
    activity_type = get_activity_type(activity)
    renderer = _EXPERIENCE_ENGINES.get(activity_type)
    if renderer is None:
        raise UnsupportedActivityTypeError(
            f"No Experience Engine is registered for activity type '{activity_type}'."
        )
    renderer(activity, course)
