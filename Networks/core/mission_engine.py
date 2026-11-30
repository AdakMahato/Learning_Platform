"""Generic Mission Engine.

Renders a MissionConfig's stages one at a time, driven entirely by data
(stage["type"] plus stage-specific fields). Contains no networking logic and
no Computer Networks-specific behavior - future courses reuse this unchanged.

Stage rendering chrome (headers, progress, feedback, nav buttons, completion)
lives in components/mission_ui.py; this module owns sequencing, state, and
per-stage-type dispatch only.
"""

from __future__ import annotations

import random
from typing import Any, Callable

import streamlit as st

from components import mission_ui, journey_tracker
from components.visualization_registry import is_visualization_complete, render_visualization
from core.activity_state import ensure_activity_state
from core.course_loader import CourseConfig
from core.learning_path import get_next_activity
from core.mission_loader import MissionConfig
from core.stage_layout import layout_of, pending_added


def render_mission(mission: MissionConfig, course: CourseConfig | None = None) -> None:
    """Render the student's current stage of a mission and handle navigation.

    `course` is optional and only needed for the completion stage's
    "next activity" resolution (see _render_completion_stage) - passing
    None preserves the old standalone-mission behavior (used by
    example_mission.yaml's framework tests, which aren't part of any
    course catalog). Every normal course caller (pages/missions.py)
    should pass the loaded course.
    """
    state = _get_mission_state(mission.id)
    total = len(mission.stages)
    index = _clamp(state["stage_index"], 0, total - 1)
    state["stage_index"] = index
    stage = mission.stages[index]
    stage_type = stage.get("type", "text")

    mission_ui.render_mission_header(
        mission.title, mission.difficulty, mission.estimated_time,
        arc=mission.raw.get("arc"),
        mission_statement=mission.raw.get("short_description"),
        experience_number=mission.raw.get("experience_number"),
        experience_index=mission.raw.get("experience_index_in_arc"),
        experience_count=mission.raw.get("experience_count_in_arc"),
    )
    mission_ui.render_stage_progress(index, total)
    _render_added_stage_notice(mission, state)
    _render_journey_indicator(stage)
    st.divider()

    if stage_type == "completion":
        stage_complete = _render_completion_stage(mission, stage, state, index, course)
    else:
        renderer = _STAGE_RENDERERS.get(stage_type, _render_unknown_stage)
        stage_complete = renderer(mission, stage, state, index)

    if stage_type == "completion":
        # The completion stage is a terminal screen; no Previous/Next needed.
        return

    st.divider()
    is_last_stage = index == total - 1
    previous_clicked, next_clicked = mission_ui.render_navigation(
        can_go_previous=index > 0,
        can_go_next=stage_complete,
        is_last_stage=is_last_stage,
        key_prefix=f"{mission.id}_{index}",
    )

    if previous_clicked and index > 0:
        state["stage_index"] = index - 1
        st.rerun()

    if next_clicked and stage_complete and index < total - 1:
        state["completed_stages"].add(index)
        state["stage_index"] = index + 1
        st.rerun()


def _render_added_stage_notice(mission: MissionConfig, state: dict[str, Any]) -> None:
    """Tell a learner who already has work in this mission which required stages were added after they started. Their earlier stages stay complete; the mission is
    complete again only once the added stages are done (see core.progress_schema.remap_payload). Silent for a mission without added stages or for a learner who has
    done none of the original stages."""
    layout = layout_of(mission.stages)
    if layout is None:
        return
    done = state.get("completed_stages", set())
    pending = pending_added(layout, done)
    if not pending or not any(i not in layout["added"] for i in done):
        return
    titles = ", ".join(str(mission.stages[i].get("title", f"stage {i + 1}")) for i in pending)
    st.info(f"New required lab stage(s) were added to this mission: {titles}. Your earlier work is kept; the mission counts as complete once these are done.")


def _get_mission_state(mission_id: str) -> dict[str, Any]:
    """Return this mission's session-state slice, creating it if needed.

    Delegates to the generic Activity State layer (core.activity_state) -
    Computer Networks missions still live under the exact same
    st.session_state["mission_states"] backing store and shape as
    before; this is a pure indirection, not a behavior change.
    """
    return ensure_activity_state(
        mission_id,
        default_state={"stage_index": 0, "responses": {}, "completed_stages": set()},
    )


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(value, high))


def _render_journey_indicator(stage: dict[str, Any]) -> None:
    """Render a persistent journey timeline, if this stage declares one.

    Entirely optional and generic: a stage's YAML can include a "journey"
    field ({"title": ..., "milestones": [...], "current_index": ...}) to
    show a mission-wide progress indicator distinct from the per-stage
    progress bar. Stages without this field render nothing extra - this
    doesn't assume every mission needs a journey indicator, only that any
    mission can opt in with plain data, no code changes required.
    """
    journey = stage.get("journey")
    if not journey:
        return
    journey_tracker.render(
        journey.get("title", "Journey"),
        journey.get("milestones", []),
        journey.get("current_index", 0),
    )


# --- Stage renderers -------------------------------------------------------
# Each renderer takes (mission, stage, state, index) and returns whether the
# stage is "complete" - i.e. whether Next should be enabled.


def _render_text_stage(
    mission: MissionConfig, stage: dict[str, Any], state: dict[str, Any], index: int
) -> bool:
    if stage.get("title"):
        st.subheader(stage["title"])
    st.markdown(stage.get("content", ""))
    return True


def _render_concept_stage(
    mission: MissionConfig, stage: dict[str, Any], state: dict[str, Any], index: int
) -> bool:
    st.subheader(f"📖 {stage.get('title', 'Concept')}")
    st.markdown(stage.get("content", ""))
    for section in stage.get("sections", []):
        with st.expander(section.get("title", "More")):
            st.markdown(section.get("content", ""))
    return True


def _render_question_stage(
    mission: MissionConfig, stage: dict[str, Any], state: dict[str, Any], index: int
) -> bool:
    st.markdown(f"**{stage['question']}**")
    key = f"{mission.id}_{index}_answer"
    existing = state["responses"].get(index)

    draft = st.text_area("Your answer", value=existing or "", key=key, height=100)
    if st.button("Submit answer", key=f"{key}_submit"):
        if draft.strip():
            state["responses"][index] = draft.strip()
            st.rerun()
        else:
            # A required-input check, not a correctness judgment - this
            # question is never graded (see the neutral default feedback
            # below), so the only thing worth validating is that the
            # learner actually wrote something.
            st.warning("Please enter a response before submitting.")

    if state["responses"].get(index):
        # This stage type never evaluates the response - the mission
        # author's own "feedback" text is a follow-up explanation, not a
        # correctness verdict, so it always renders AFTER an explicit
        # neutral acknowledgment. This is the one place that decides
        # what the learner sees first, so no authored explanation -
        # however it happens to be worded ("Exactly...", "Correct...")
        # - can read as a graded judgment on their specific answer.
        explanation = stage.get("feedback", "").strip()
        feedback = f"Response recorded. {explanation}" if explanation else "Response recorded - keep it in mind as we go."
        mission_ui.render_feedback(feedback)
        return True
    return False


def _render_choice_stage(
    mission: MissionConfig, stage: dict[str, Any], state: dict[str, Any], index: int
) -> bool:
    st.markdown(f"**{stage['question']}**")
    options: list[str] = stage["options"]
    key = f"{mission.id}_{index}_choice"
    existing = state["responses"].get(index)
    default_index = existing["selected"] if existing else 0

    selected_label = st.radio("Choose one", options, index=default_index, key=key)
    if st.button("Submit answer", key=f"{key}_submit"):
        selected_index = options.index(selected_label)
        correct_index = _resolve_correct_index(stage, state)
        is_correct = selected_index == correct_index
        state["responses"][index] = {"selected": selected_index, "correct": is_correct}
        st.rerun()

    if existing:
        explanation = _resolve_explanation(stage, state)
        if existing["correct"]:
            mission_ui.render_feedback(f"Correct! {explanation}".strip(), is_correct=True)
        else:
            mission_ui.render_feedback(f"Not quite. {explanation}".strip(), is_correct=False)
        return True
    return False


def _resolve_correct_index(stage: dict[str, Any], state: dict[str, Any]) -> int | None:
    """Return the correct option index, resolving a variant reference if present.

    A choice stage can either give a static "correct" index, or defer to
    whichever variant a group of prior visualization stages randomly picked
    (see "variants"/"variant_group" on visualization stages) via
    "correct_from_variant_group". This lets a randomized diagnostic
    scenario spanning several tool stages have a matching randomized
    correct answer, without any of that logic being Computer
    Networks-specific.
    """
    group = stage.get("correct_from_variant_group")
    if group is not None:
        variant_index = state.get(f"_variant_group_{group}")
        if variant_index is not None:
            return variant_index
    return stage.get("correct")


def _resolve_explanation(stage: dict[str, Any], state: dict[str, Any]) -> str:
    """Return this stage's explanation, resolving a per-variant override if present."""
    group = stage.get("correct_from_variant_group")
    explanations_by_variant = stage.get("explanation_by_variant")
    if group is not None and explanations_by_variant:
        variant_index = state.get(f"_variant_group_{group}")
        if variant_index is not None and 0 <= variant_index < len(explanations_by_variant):
            return explanations_by_variant[variant_index]
    return stage.get("explanation", "")


def _render_visualization_stage(
    mission: MissionConfig, stage: dict[str, Any], state: dict[str, Any], index: int
) -> bool:
    if stage.get("title"):
        st.subheader(stage["title"])

    component_name = stage.get("component", "")
    visualization_config = dict(_resolve_stage_config(stage, state, index))
    instance_id = visualization_config.setdefault("instance_id", f"{mission.id}_{index}")
    render_visualization(component_name, visualization_config)

    if stage.get("require_completion"):
        return is_visualization_complete(component_name, instance_id)
    return True


def _resolve_stage_config(stage: dict[str, Any], state: dict[str, Any], index: int) -> dict[str, Any]:
    """Return this stage's config, picking a random variant once if present.

    "variants": [config_a, config_b, ...] lets a stage present one of
    several scenarios, chosen once per mission attempt and then stable
    across reruns (stored in mission state) - e.g. a diagnostic challenge
    that presents a different fault each attempt. "variant_group" lets
    several stages (e.g. several different tools all pointed at the same
    faulty network) share one shared random pick instead of each rolling
    independently; it defaults to this stage's own index, so a single stage
    using "variants" alone doesn't need to set it. A paired choice stage can
    read which variant was picked via "correct_from_variant_group".
    """
    variants = stage.get("variants")
    if not variants:
        return stage.get("config", {})

    group = stage.get("variant_group", str(index))
    variant_key = f"_variant_group_{group}"
    if variant_key not in state:
        state[variant_key] = random.randrange(len(variants))
    return variants[state[variant_key]]


def _render_challenge_stage(
    mission: MissionConfig, stage: dict[str, Any], state: dict[str, Any], index: int
) -> bool:
    st.subheader(f"🎯 {stage.get('title', 'Challenge')}")
    st.markdown(stage.get("description", ""))
    instructions = stage.get("instructions")
    if instructions:
        st.markdown("**Instructions:**")
        for item in instructions:
            st.markdown(f"- {item}")
    return True


def _render_completion_stage(
    mission: MissionConfig, stage: dict[str, Any], state: dict[str, Any], index: int,
    course: CourseConfig | None,
) -> bool:
    next_step = _build_next_step(course, mission)
    concepts_covered = _resolved_concept_names(course, mission.concepts)
    next_id, back_to_learn = mission_ui.render_completion(
        title=stage.get("title", "Mission Complete"),
        summary=stage.get("content") or stage.get("summary"),
        concepts_covered=concepts_covered,
        next_step=next_step,
        legacy_next_action=stage.get("next_action"),
        legacy_next_mission_id=stage.get("next_mission_id"),
        next_step_key=f"{mission.id}_{index}_next_step",
    )
    state["completed_stages"].add(index)

    if next_id:
        # Generic hand-off: this module only knows the *current* activity
        # is done and which activity ID comes next (resolved dynamically
        # via core.learning_path.get_next_activity, from course order -
        # never a hard-coded per-mission link). It has no reference to the
        # page that's hosting it, so it signals the request via
        # session_state rather than navigating directly. Whatever page
        # embeds the Mission Engine (see pages/missions.py) is responsible
        # for checking this key and switching which activity it loads
        # next - the exact same "Current activity -> Next activity ID ->
        # Mission Loader -> Mission Engine" flow works whether the next
        # activity is a mission or a story.
        st.session_state["requested_mission_id"] = next_id
        st.rerun()

    if back_to_learn:
        # Same rationale as above: mission_engine doesn't own the
        # "viewing_mission_id" key (pages/missions.py does), but writing
        # to it here to request "return to the catalog" follows the exact
        # same established hand-off pattern as requested_mission_id above,
        # rather than introducing a second signaling mechanism.
        st.session_state["viewing_mission_id"] = None
        st.rerun()

    return True


def _build_next_step(course: CourseConfig | None, mission: MissionConfig) -> dict[str, Any] | None:
    """Return the completion screen's "next step" descriptor, or None to
    signal legacy/standalone mode (see mission_ui.render_completion).
    """
    if course is None:
        return None
    next_activity = get_next_activity(course, mission.id)
    if next_activity is None:
        return {"kind": "end_of_path"}
    return {
        "kind": "next_activity",
        "id": next_activity.id,
        "type": next_activity.type,
        "title": next_activity.title,
        "short_description": next_activity.short_description,
        "concepts": _resolved_concept_names(course, next_activity.concepts),
    }


def _resolved_concept_names(course: CourseConfig | None, concept_texts: list[str]) -> list[str]:
    """The display-safe version of a mission's raw `concepts:` list: only
    entries with a real Concept-page destination, shown under their
    canonical registry name - never a label with nowhere to go. Falls
    back to the raw text when no course context is available (e.g. a
    standalone test mission opened outside the course catalog), since
    there's no registry to resolve against in that case.
    """
    if course is None:
        return concept_texts
    from core.concept_registry import resolve_activity_concepts
    return [c["name"] for c in resolve_activity_concepts(course, concept_texts)]


def _render_unknown_stage(
    mission: MissionConfig, stage: dict[str, Any], state: dict[str, Any], index: int
) -> bool:
    st.warning(f"Unknown stage type: '{stage.get('type')}'")
    return True


_STAGE_RENDERERS: dict[
    str, Callable[[MissionConfig, dict[str, Any], dict[str, Any], int], bool]
] = {
    "text": _render_text_stage,
    "question": _render_question_stage,
    "choice": _render_choice_stage,
    "concept": _render_concept_stage,
    "visualization": _render_visualization_stage,
    "challenge": _render_challenge_stage,
    "completion": _render_completion_stage,
}