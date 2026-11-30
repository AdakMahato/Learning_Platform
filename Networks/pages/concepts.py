"""The Concepts page - the course's permanent knowledge/reference layer.

Answers "what does this concept mean, and where can I learn/experiment
with it?" - genuinely distinct from Learn ("what should I learn next?")
and Sandbox ("let me experiment"). Every piece of concept data here is
read directly from core.concept_registry - the single centralized
concept model - never a second, page-local copy. This page owns only
rendering, navigation, filtering, and state; no course's concept
content lives here.

Nothing here assumes which course is active - "OSI Layer" browsing and
the "capstone" callout in "Where You See It" are both purely data-driven
(they simply produce nothing for a course whose concepts don't set
osi_layers, or whose final activity isn't meaningfully a capstone), so
this same code renders correctly for Machine Learning, Computer
Networks, or any future course.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.layout import go_to_mission, go_to_sandbox_tool
from core.concept_registry import get_categories, get_concept, get_concepts, get_concepts_by_category, get_concepts_by_osi_layer, search_concepts
from core.course_context import get_active_course
from core.learning_path import get_activity_status, get_learning_path

from core.course_pages import course_page_adapter

_adapter = course_page_adapter(get_active_course(), "concepts")
if _adapter is not None:                      # this course owns the page (see courses/<id>/page_adapters.py); every other course falls through
    _adapter(get_active_course())
    st.stop()

st.session_state.setdefault("concepts_viewing_id", None)
st.session_state.setdefault("concepts_search_query", "")
st.session_state.setdefault("concepts_compare_ids", [])
st.session_state.setdefault("concepts_view_mode", "browse")


def _course():
    return get_active_course()


def _activity_titles() -> dict[str, str]:
    return {a.id: a.title for a in get_learning_path(_course())}


def _activity_progress_label(activity_id: str) -> str | None:
    """A concept's aggregate "have I learned this" status, derived
    entirely from the existing per-activity progress system - no second
    progress model."""
    course = _course()
    activity = next((a for a in get_learning_path(course) if a.id == activity_id), None)
    if activity is None:
        return None
    status = get_activity_status(course, activity)
    return {"completed": "✅ Learned", "in_progress": "🟡 Currently learning"}.get(status)


def _category_label(course, category_id: str) -> str:
    return next((c["label"] for c in get_categories(course) if c["id"] == category_id), category_id)


def _has_osi_layers(course) -> bool:
    return any(c.get("osi_layers") for c in get_concepts(course))


def _final_activity_id(course) -> str | None:
    """The course's last activity in learning-path order - the generic,
    data-driven signal for "this is the capstone," used instead of a
    hardcoded activity id so this works for any course."""
    path = get_learning_path(course)
    return path[-1].id if path else None


def _render_concept_chip(concept_id: str, key_prefix: str) -> None:
    """A small, clickable reference to another concept - used for
    "Related concepts" and cross-links, so the student can move between
    concepts without a dead end."""
    concept = get_concept(_course(), concept_id)
    if concept is None:
        return
    if st.button(f"🔗 {concept['name']}", key=f"{key_prefix}_{concept_id}"):
        st.session_state["concepts_viewing_id"] = concept_id
        st.session_state["concepts_view_mode"] = "browse"
        st.rerun()


def _render_search_result_row(concept: dict[str, Any]) -> None:
    with st.container(border=True):
        col1, col2 = st.columns([4, 1])
        with col1:
            difficulty = concept.get("difficulty", "")
            st.markdown(f"**{concept['name']}** {difficulty}")
            st.caption(concept["short_description"])
            layers = concept.get("osi_layers", [])
            layer_text = f"Layer {'/'.join(str(l) for l in layers)}" if layers else None
            category_label = _category_label(_course(), concept["category"])
            availability = []
            if concept.get("activities"):
                availability.append("📖 Learn")
            if concept.get("sandbox_tools"):
                availability.append("🧰 Experiment")
            loc = f"📍 {category_label}" + (f" · {layer_text}" if layer_text else "")
            st.caption(loc + ("  ·  " + "  ".join(availability) if availability else ""))
        with col2:
            if st.button("Open →", key=f"search_open_{concept['id']}"):
                st.session_state["concepts_viewing_id"] = concept["id"]
                st.rerun()


def _render_concept_row(concept: dict[str, Any], key_prefix: str, checkbox: bool = False) -> None:
    """One compact browse-mode row: name, one-line explanation, and a
    difficulty badge where available - enough to answer "what is this?"
    without opening the full detail view. In compare-select mode, an
    extra checkbox lets the learner add it to the comparison tray."""
    cols = st.columns([0.4, 3.6, 1]) if checkbox else st.columns([4, 1])
    if checkbox:
        cb_col, name_col, open_col = cols
        with cb_col:
            checked = concept["id"] in st.session_state["concepts_compare_ids"]
            new_checked = st.checkbox("", value=checked, key=f"{key_prefix}_cmp_{concept['id']}", label_visibility="collapsed")
            if new_checked and not checked and len(st.session_state["concepts_compare_ids"]) < 4:
                st.session_state["concepts_compare_ids"].append(concept["id"])
            elif not new_checked and checked:
                st.session_state["concepts_compare_ids"].remove(concept["id"])
    else:
        name_col, open_col = cols
    with name_col:
        difficulty = concept.get("difficulty", "")
        st.markdown(f"**{concept['name']}** {difficulty}")
        st.caption(concept["short_description"])
    with open_col:
        if st.button("Open →", key=f"{key_prefix}_{concept['id']}"):
            st.session_state["concepts_viewing_id"] = concept["id"]
            st.rerun()


def _render_mode_switcher(course) -> str:
    modes = ["Topic", "Skill", "Question", "Mathematics", "Compare", "Knowledge Map"]
    return st.radio("Explore by", modes, horizontal=True, key="concepts_explore_mode")


def _render_topic_browse(course) -> None:
    show_osi = _has_osi_layers(course)
    if show_osi:
        view_mode = st.radio("Group by", ["Category", "OSI Layer"], horizontal=True, key="concepts_browse_submode")
    else:
        view_mode = "Category"

    if view_mode == "Category":
        for category in get_categories(course):
            concepts = get_concepts_by_category(course, category["id"])
            if not concepts:
                continue
            with st.expander(f"{category['icon']} {category['label']}  —  {len(concepts)} concept{'s' if len(concepts) != 1 else ''}"):
                for concept in concepts:
                    _render_concept_row(concept, key_prefix="browse_open")
    else:
        for layer_num in range(7, 0, -1):
            concepts = get_concepts_by_osi_layer(course, layer_num)
            if not concepts:
                continue
            layer_name = {7: "Application", 6: "Presentation", 5: "Session", 4: "Transport", 3: "Network", 2: "Data Link", 1: "Physical"}[layer_num]
            with st.expander(f"Layer {layer_num} — {layer_name}  —  {len(concepts)} concept{'s' if len(concepts) != 1 else ''}"):
                for concept in concepts:
                    _render_concept_row(concept, key_prefix=f"osi_open_{layer_num}")
        cross_cutting = [c for c in get_concepts(course) if not c.get("osi_layers")]
        if cross_cutting:
            with st.expander(f"🔀 Cross-Cutting (not cleanly mapped to one layer)  —  {len(cross_cutting)} concept{'s' if len(cross_cutting) != 1 else ''}"):
                for concept in cross_cutting:
                    _render_concept_row(concept, key_prefix="cross_open")


def _render_skill_browse(course) -> None:
    """Group concepts by their skill_tags metadata - "choose a model,"
    "debug overfitting," etc. - purely data-driven, so a course whose
    concepts don't set skill_tags simply shows nothing here rather than
    a broken or hardcoded list."""
    concepts = get_concepts(course)
    all_skills: dict[str, list[dict[str, Any]]] = {}
    for concept in concepts:
        for skill in concept.get("skill_tags", []):
            all_skills.setdefault(skill, []).append(concept)
    if not all_skills:
        st.info("No skill-based navigation is available for this course yet.")
        return
    for skill in sorted(all_skills):
        with st.expander(f"🎯 I want to {skill}  —  {len(all_skills[skill])} concept{'s' if len(all_skills[skill]) != 1 else ''}"):
            for concept in all_skills[skill]:
                _render_concept_row(concept, key_prefix=f"skill_{skill}")


def _render_question_browse(course) -> None:
    """Group concepts by their question_tags metadata - "I want to
    understand...", "I want to calculate...", etc."""
    concepts = get_concepts(course)
    all_questions: dict[str, list[dict[str, Any]]] = {}
    for concept in concepts:
        for question in concept.get("question_tags", []):
            all_questions.setdefault(question, []).append(concept)
    if not all_questions:
        st.info("No question-based navigation is available for this course yet.")
        return
    for question in sorted(all_questions):
        with st.expander(f"❓ {question}  —  {len(all_questions[question])} concept{'s' if len(all_questions[question]) != 1 else ''}"):
            for concept in all_questions[question]:
                _render_concept_row(concept, key_prefix=f"question_{question}")


def _render_math_browse(course) -> None:
    """Group concepts by their math_topics metadata, showing (per the
    Mathematics view spec) where each mathematical idea actually
    appears across the course's real activities."""
    concepts = get_concepts(course)
    all_topics: dict[str, list[dict[str, Any]]] = {}
    for concept in concepts:
        for topic in concept.get("math_topics", []):
            all_topics.setdefault(topic, []).append(concept)
    if not all_topics:
        st.info("No mathematical concepts are tagged for this course yet.")
        return
    titles = _activity_titles()
    course_order = [a.id for a in get_learning_path(course)]
    for topic in sorted(all_topics):
        with st.expander(f"🧮 {topic}  —  {len(all_topics[topic])} concept{'s' if len(all_topics[topic]) != 1 else ''}"):
            for concept in all_topics[topic]:
                st.markdown(f"**{concept['name']}**")
                st.caption(concept["short_description"])
                activity_ids = sorted(concept.get("activities", []), key=lambda aid: course_order.index(aid) if aid in course_order else 999)
                if activity_ids:
                    st.caption("Appears in: " + " → ".join(titles.get(aid, aid) for aid in activity_ids))
                if st.button("Open →", key=f"math_open_{topic}_{concept['id']}"):
                    st.session_state["concepts_viewing_id"] = concept["id"]
                    st.rerun()
                st.divider()


_COMPARE_FIELDS = [
    ("short_description", "Purpose"), ("formula", "Mathematical idea"),
    ("when_to_use", "When to use"), ("when_not_to_use", "When not to use"),
    ("misconception", "Common misconception"),
]


def _render_compare(course) -> None:
    concepts = get_concepts(course)
    labels = [c["name"] for c in concepts]
    id_by_label = {c["name"]: c["id"] for c in concepts}

    selected_labels = st.multiselect(
        "Choose 2-4 concepts to compare", labels,
        default=[c["name"] for c in concepts if c["id"] in st.session_state["concepts_compare_ids"]],
        max_selections=4, key="concepts_compare_multiselect",
    )
    st.session_state["concepts_compare_ids"] = [id_by_label[l] for l in selected_labels]

    if len(selected_labels) < 2:
        st.caption("Pick at least two concepts to see a side-by-side comparison.")
        return

    selected = [get_concept(course, id_by_label[l]) for l in selected_labels]
    rows = []
    for field_key, field_label in _COMPARE_FIELDS:
        row = {"": field_label}
        for concept in selected:
            row[concept["name"]] = concept.get(field_key) or "—"
        rows.append(row)
    st.table(rows)


def _render_knowledge_map(course) -> None:
    """A visual concept graph built purely from each concept's own
    `related` metadata - never a hand-drawn, hardcoded edge list."""
    import plotly.graph_objects as go
    import math

    concepts = get_concepts(course)
    if not concepts:
        return
    ids = [c["id"] for c in concepts]
    n = len(ids)
    angle_step = 2 * math.pi / n
    positions = {cid: (math.cos(i * angle_step), math.sin(i * angle_step)) for i, cid in enumerate(ids)}
    id_to_concept = {c["id"]: c for c in concepts}

    edge_x, edge_y = [], []
    seen_edges = set()
    for concept in concepts:
        for related_id in concept.get("related", []):
            if related_id not in positions:
                continue
            edge = tuple(sorted([concept["id"], related_id]))
            if edge in seen_edges:
                continue
            seen_edges.add(edge)
            x0, y0 = positions[concept["id"]]
            x1, y1 = positions[related_id]
            edge_x += [x0, x1, None]
            edge_y += [y0, y1, None]

    node_x = [positions[cid][0] for cid in ids]
    node_y = [positions[cid][1] for cid in ids]
    node_text = [id_to_concept[cid]["name"] for cid in ids]
    node_color = [hash(id_to_concept[cid]["category"]) % 12 for cid in ids]

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=edge_x, y=edge_y, mode="lines", line=dict(width=0.5, color="#B0BEC5"), hoverinfo="none", showlegend=False))
    fig.add_trace(go.Scatter(x=node_x, y=node_y, mode="markers", marker=dict(size=10, color=node_color, colorscale="Rainbow"),
                              text=node_text, hovertext=node_text, hoverinfo="text", showlegend=False))
    fig.update_layout(height=650, margin=dict(l=10, r=10, t=10, b=10), xaxis=dict(visible=False), yaxis=dict(visible=False))
    st.plotly_chart(fig, width="stretch", key="concepts_knowledge_map")
    st.caption(f"{len(seen_edges)} connections across {n} concepts. Pick a concept below to jump straight to it.")

    pick = st.selectbox("Open a concept:", ["—"] + [c["name"] for c in concepts], key="concepts_map_pick")
    if pick != "—":
        matched = next(c for c in concepts if c["name"] == pick)
        if st.button(f"Open {pick} →", key="concepts_map_open"):
            st.session_state["concepts_viewing_id"] = matched["id"]
            st.rerun()


def _render_browse() -> None:
    course = _course()

    if not get_concepts(course):
        # A course with no concept data yet (e.g. a brand-new course) - a
        # real, expected state, not an error - mirrored on the Sandbox
        # page's own empty state for the same situation.
        st.title("📚 Concepts")
        st.caption("Explore the ideas behind this course and jump into related learning activities.")
        st.info("No concepts are available for this course yet.")
        return

    st.title("📚 Concepts")
    st.caption(f"Explore the ideas behind {course.title} and jump directly to detailed lessons and interactive experiments.")
    from components.progress_backup_ui import render_safety_notice
    render_safety_notice(compact=True)

    query = st.text_input("🔎 Search concepts...", value=st.session_state["concepts_search_query"], key="concepts_search_box")
    st.session_state["concepts_search_query"] = query

    if query.strip():
        results = search_concepts(course, query)
        st.markdown(f"**{len(results)} result{'s' if len(results) != 1 else ''} for \"{query}\"**" if results else "**No concepts found.**")
        for concept in results:
            _render_search_result_row(concept)
        return

    mode = _render_mode_switcher(course)
    st.divider()

    if mode == "Topic":
        _render_topic_browse(course)
    elif mode == "Skill":
        _render_skill_browse(course)
    elif mode == "Question":
        _render_question_browse(course)
    elif mode == "Mathematics":
        _render_math_browse(course)
    elif mode == "Compare":
        _render_compare(course)
    elif mode == "Knowledge Map":
        _render_knowledge_map(course)


def _render_where_you_see_it(concept: dict[str, Any], titles: dict[str, str]) -> None:
    """A narrative view of the concept's real activity list, distinct
    from the "Learn in Detail" buttons above: framed by actual course
    order (which activity introduces it first) and calling out the
    course's real FINAL activity specifically when the concept is
    genuinely used there - both derived from real data already in the
    registry and learning path, never a hardcoded activity id or a
    per-concept "capstone" label."""
    activity_ids = concept.get("activities", [])
    if not activity_ids:
        return
    course = _course()
    course_order = [a.id for a in get_learning_path(course)]
    ordered = sorted(activity_ids, key=lambda aid: course_order.index(aid) if aid in course_order else 999)
    final_id = _final_activity_id(course)

    st.divider()
    st.markdown("#### 🔗 Where You See It")
    first, rest = ordered[0], ordered[1:]
    st.markdown(f"**Introduced in:** {titles.get(first, first)}")
    non_final_rest = [aid for aid in rest if aid != final_id]
    if non_final_rest:
        st.markdown("**Also appears in:** " + ", ".join(titles.get(aid, aid) for aid in non_final_rest))
    if final_id in ordered:
        st.markdown(f"**🏛️ Applied in:** {titles.get(final_id, final_id)} (the course's final experience)")


def _render_depth_levels(concept: dict[str, Any]) -> None:
    depth = concept.get("depth")
    if not depth:
        return
    st.markdown("#### 🎚️ Three Ways to Understand It")
    tabs = st.tabs(["🟢 Intuition", "🔵 Technical", "🟣 Mathematical"])
    with tabs[0]:
        st.markdown(depth.get("intuition", "—"))
    with tabs[1]:
        st.markdown(depth.get("technical", "—"))
    with tabs[2]:
        st.code(depth.get("mathematical", "—"), language=None)


def _render_calculate_it(concept: dict[str, Any]) -> None:
    if not (concept.get("formula") or concept.get("numerical_example")):
        return
    st.markdown("#### 🧮 Calculate It")
    if concept.get("formula"):
        st.code(concept["formula"], language=None)
        variables = concept.get("variables")
        if variables:
            st.caption(" · ".join(f"**{k}** = {v}" for k, v in variables.items()))
    if concept.get("numerical_example"):
        st.markdown(f"**Worked example:** {concept['numerical_example']}")


def _render_detail(concept: dict[str, Any]) -> None:
    if st.button("← Back to Concepts", key="concepts_back_button"):
        st.session_state["concepts_viewing_id"] = None
        st.rerun()

    difficulty = concept.get("difficulty", "")
    st.title(f"{concept['name']} {difficulty}")
    layers = concept.get("osi_layers", [])
    layer_text = f"OSI Layer {'/'.join(str(l) for l in layers)}" if layers else None
    category_label = _category_label(_course(), concept["category"])
    st.caption(category_label + (f" · {layer_text}" if layer_text else ""))

    st.markdown("#### 💡 Core Idea")
    st.markdown(concept["short_description"])

    st.markdown("#### 🌍 Why It Matters")
    st.markdown(concept["why_it_matters"])

    if concept.get("key_ideas"):
        st.markdown("#### 🔑 Key Ideas")
        for idea in concept["key_ideas"]:
            st.markdown(f"- {idea}")

    _render_depth_levels(concept)
    _render_calculate_it(concept)

    if concept.get("example"):
        st.markdown("#### Example")
        st.code(concept["example"], language=None)

    if concept.get("misconception"):
        st.markdown("#### ⚠️ Common Mistakes")
        st.warning(concept["misconception"])

    if concept.get("when_to_use") or concept.get("when_not_to_use"):
        col1, col2 = st.columns(2)
        with col1:
            if concept.get("when_to_use"):
                st.markdown("#### ✅ When to Use")
                st.markdown(concept["when_to_use"])
        with col2:
            if concept.get("when_not_to_use"):
                st.markdown("#### 🚫 When Not to Use")
                st.markdown(concept["when_not_to_use"])

    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("#### 📖 Learn in Detail")
        titles = _activity_titles()
        if concept["activities"]:
            for activity_id in concept["activities"]:
                title = titles.get(activity_id, activity_id)
                progress_label = _activity_progress_label(activity_id)
                label = f"→ {title}" + (f"  ({progress_label})" if progress_label else "")
                if st.button(label, key=f"detail_learn_{concept['id']}_{activity_id}"):
                    go_to_mission(activity_id)
        else:
            st.caption("No detailed activity linked yet.")

    with col2:
        st.markdown("#### 🧰 Experiment With It")
        if concept["sandbox_tools"]:
            from components.visualization_registry import get_sandbox_entry
            for tool_id in concept["sandbox_tools"]:
                entry = get_sandbox_entry(_course(), tool_id)
                if entry is None:
                    continue
                if st.button(f"→ {entry['title']}", key=f"detail_sandbox_{concept['id']}_{tool_id}"):
                    go_to_sandbox_tool(tool_id)
        else:
            st.caption("No Sandbox tool linked yet.")

    _render_where_you_see_it(concept, titles)

    if concept["related"]:
        st.divider()
        st.markdown("#### 🔗 Connected Concepts")
        for related_id in concept["related"]:
            _render_concept_chip(related_id, key_prefix=f"related_{concept['id']}")


_viewing_id = st.session_state["concepts_viewing_id"]
if _viewing_id is None:
    _render_browse()
else:
    _concept = get_concept(_course(), _viewing_id)
    if _concept is None:
        st.session_state["concepts_viewing_id"] = None
        st.rerun()
    else:
        _render_detail(_concept)
