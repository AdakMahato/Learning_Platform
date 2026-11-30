"""ML-064 "The Preprocessing Review": the learner audits a fictional
colleague's preprocessing pipeline, one flaw at a time. For each issue
they pick the correct problem category from a short set of plausible
options (a multiple-choice "identify the problem"), then write a free
-text "why does this matter" and "what would you do instead" - required
non-empty but not graded on wording, the same convention used by
ml_messy_table's ungraded reasoning fields. Once every issue's category
has been correctly identified, a final review verdict is generated from
the actual flaws present, rather than the learner picking their own
verdict.

Config:
    instance_id: str
    issues: [
        {
            "id": str,
            "excerpt": str,                # what the analyst did
            "category_options": [str, ...],
            "correct_category": str,       # must be one of category_options
            "why_it_matters": str,          # revealed after correct
            "safer_action": str,            # revealed after correct
        }, ...
    ]
"""

from __future__ import annotations

from typing import Any

import streamlit as st


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_pipeline_audit_instances", {})
    return all_instances.setdefault(instance_id, {"correct": set(), "notes": {}})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_pipeline_audit_instances", {}).get(instance_id, {})
    total = state.get("_total", 999)
    if len(state.get("correct", set())) < total:
        return False
    return all(len(state.get("notes", {}).get(cid, {}).get("why", "").strip()) > 0
               and len(state.get("notes", {}).get(cid, {}).get("fix", "").strip()) > 0
               for cid in state.get("correct", set()))


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    issues: list[dict[str, Any]] = config.get("issues", [])
    state = _state(instance_id)
    state["_total"] = len(issues)

    st.markdown("##### 📝 Reviewing `preprocessing_pipeline_v1`")
    st.caption(f"{len(state['correct'])} of {len(issues)} issues reviewed")

    for issue in issues:
        iid = issue["id"]
        key = f"{instance_id}_{iid}"
        already_correct = iid in state["correct"]
        with st.container(border=True):
            st.markdown(f"**Step:** {issue['excerpt']}")
            category = st.selectbox(
                "What's wrong with this step?", ["— choose —"] + issue["category_options"],
                key=f"{key}_cat", disabled=already_correct,
            )
            note = state["notes"].get(iid, {})
            why = st.text_input("Why does this matter?", value=note.get("why", ""), key=f"{key}_why", disabled=already_correct)
            fix = st.text_input("What would you do instead?", value=note.get("fix", ""), key=f"{key}_fix", disabled=already_correct)
            state["notes"][iid] = {"why": why, "fix": fix}

            can_check = category != "— choose —" and why.strip() and fix.strip()
            if st.button("Submit review", key=f"{key}_check", disabled=already_correct or not can_check):
                if category == issue["correct_category"]:
                    state["correct"].add(iid)
                    st.rerun()
                else:
                    st.error("That's not the core problem with this step - look again at what information was used, and when.")
            if already_correct:
                st.success(f"Confirmed: **{issue['correct_category']}**. {issue['why_it_matters']} Safer approach: {issue['safer_action']}")

    if is_complete(instance_id):
        st.divider()
        st.error(
            "**Final review: REJECTED.**\n\n"
            f"This pipeline contains {len(issues)} confirmed issue(s), including active data leakage. "
            "A pipeline cannot be approved - even 'with changes' - while test information is still "
            "leaking into training; every flaw above must be fixed and the pipeline re-run before resubmission."
        )
