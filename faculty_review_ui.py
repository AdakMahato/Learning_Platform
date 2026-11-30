"""
Faculty Feedback & Academic Evaluation UI for Thapar Institute Faculty Reviewers.
Follows the Crimson Minimalism + Sculpted Bento design system.
"""

import copy
import datetime
import html
import json
import uuid
from typing import Any, Dict, List, Optional

import streamlit as st

import faculty_review_pdf as pdf_gen
import faculty_review_storage as storage
import unified_persistence as persistence


def _new_draft_review(
    subject_id: str = "",
    subject_name: str = "",
    course_code: str = "",
    case_id: Optional[int] = None,
    case_title: str = "",
    model_id: str = "",
    model_title: str = "",
) -> Dict[str, Any]:
    prof = st.session_state.get("fr_faculty_profile", {})
    return {
        "review_id": uuid.uuid4().hex[:12],
        "faculty_info": {
            "name": prof.get("name", ""),
            "email": prof.get("email", ""),
            "department": prof.get("department", "Computer Science & Engineering"),
            "designation": prof.get("designation", "Faculty Reviewer"),
        },
        "subject_id": subject_id,
        "subject_name": subject_name,
        "course_code": course_code,
        "case_id": case_id,
        "case_title": case_title,
        "model_id": model_id,
        "model_title": model_title,
        "evaluation_date": datetime.date.today().isoformat(),
        "status": "draft",
        "ratings": {},
        "mcqs": {},
        "comments": {},
        "overall_rating": 0.0,
    }


def render_faculty_review_section(active_tab: str, on_switch_tab) -> None:
    """Entrypoint for the Faculty Review workspace inside Surface 2."""
    ukey, display_label, _ = persistence.get_current_identity()

    # Top Sub-navigation strip inside Faculty Review
    tabs = [
        ("overview", "Overview"),
        ("submit", "Submit Evaluation"),
        ("my_reviews", "My Reviews"),
        ("export", "Export Reports"),
    ]
    nav_cols = st.columns(len(tabs), gap="small")
    for idx, (tkey, tlabel) in enumerate(tabs):
        with nav_cols[idx]:
            if st.button(
                tlabel,
                key=f"fr_subtab_{tkey}",
                use_container_width=True,
                type="primary" if active_tab == tkey else "secondary",
            ):
                on_switch_tab(tkey)
                st.rerun()

    st.markdown('<div class="top-nav-divider" style="margin:12px 0 18px 0;"></div>', unsafe_allow_html=True)

    if active_tab == "overview":
        _render_overview(ukey, display_label, on_switch_tab)
    elif active_tab == "submit":
        _render_submit_evaluation(ukey, on_switch_tab)
    elif active_tab == "my_reviews":
        _render_my_reviews(ukey, on_switch_tab)
    elif active_tab == "export":
        _render_export_reports(ukey, display_label)


def _render_overview(ukey: str, display_label: str, on_switch_tab) -> None:
    reviews = storage.load_faculty_reviews(ukey)
    finalized = [r for r in reviews if r.get("status") == "finalized"]
    drafts = [r for r in reviews if r.get("status") != "finalized"]
    subjects_covered = len({r.get("subject_id") for r in reviews if r.get("subject_id")})

    st.markdown(
        f"""
        <div class="case-header-bar" style="--track-accent:#A51E32;">
          <div class="case-header-kicker">THAPAR INSTITUTE OF ENGINEERING &amp; TECHNOLOGY &middot; ACADEMIC EVALUATION</div>
          <h1 class="case-header-title">Faculty Feedback &amp; Curriculum Evaluation</h1>
          <div class="case-header-meta">
            Structured academic review portal for evaluating Engineering Story Labs subjects, forensic cases,
            and interactive learning models. Export finalized evaluations as institutional PDFs for Google Form submission.
          </div>
          <div class="topic-chip-row">
            <span class="diff-chip diff-core">Reviewer: {html.escape(display_label)}</span>
            <span class="topic-chip">Database-Free Browser LocalStorage</span>
            <span class="topic-chip">Institutional PDF Export</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    m1, m2, m3, m4 = st.columns(4, gap="medium")
    for col, val, lbl in [
        (m1, str(len(reviews)), "Total Reviews"),
        (m2, str(len(finalized)), "Finalized Reports"),
        (m3, str(len(drafts)), "Saved Drafts"),
        (m4, str(subjects_covered), "Subjects Reviewed"),
    ]:
        with col:
            st.markdown(
                f"""
                <div class="metric-item" style="margin-bottom:14px;">
                  <div class="metric-val">{html.escape(val)}</div>
                  <div class="metric-lbl">{html.escape(lbl)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("#### Academic Evaluation Workflow")
    steps = [
        ("01", "Select Subject", "Choose your assigned Thapar course and academic track."),
        ("02", "Select Case", "Pick the specific forensic case study you explored."),
        ("03", "Select Model", "Evaluate individual learning models or the complete case."),
        ("04", "Written Feedback", "Document strengths, missing topics, inaccuracies, and recommendations."),
        ("05", "Save / Finalize", "Save drafts locally anytime or finalize when ready."),
        ("06", "Export PDF", "Download your formatted report for Google Form upload."),
    ]
    c_row1 = st.columns(3, gap="medium")
    for i, (num, title, desc) in enumerate(steps[:3]):
        with c_row1[i]:
            st.markdown(
                f'<div class="metric-item" style="margin-bottom:12px;"><div style="color:#A51E32;font-weight:700;font-size:0.78rem;">STEP {num}</div><div style="font-weight:700;color:#292929;margin:4px 0;">{html.escape(title)}</div><div style="font-size:0.84rem;color:#777D84;">{html.escape(desc)}</div></div>',
                unsafe_allow_html=True,
            )
    c_row2 = st.columns(3, gap="medium")
    for i, (num, title, desc) in enumerate(steps[3:]):
        with c_row2[i]:
            st.markdown(
                f'<div class="metric-item" style="margin-bottom:16px;"><div style="color:#A51E32;font-weight:700;font-size:0.78rem;">STEP {num}</div><div style="font-weight:700;color:#292929;margin:4px 0;">{html.escape(title)}</div><div style="font-size:0.84rem;color:#777D84;">{html.escape(desc)}</div></div>',
                unsafe_allow_html=True,
            )

    a1, a2, a3 = st.columns(3, gap="small")
    with a1:
        if st.button("Start New Evaluation", key="fr_ov_start", type="primary", use_container_width=True):
            st.session_state["fr_active_review"] = _new_draft_review()
            on_switch_tab("submit")
            st.rerun()
    with a2:
        if st.button("View My Reviews", key="fr_ov_my", use_container_width=True):
            on_switch_tab("my_reviews")
            st.rerun()
    with a3:
        if st.button("Export Reports & Backups", key="fr_ov_exp", use_container_width=True):
            on_switch_tab("export")
            st.rerun()

    st.info(
        "Storage Notice: Drafts and review history are stored locally in your browser's LocalStorage "
        "under your active profile namespace. LocalStorage does not sync across devices or shared servers. "
        "Export finalized PDFs for Google Form submission and use JSON Export in 'Export Reports' for backups."
    )


def _context_key(subject_id: str, case_id: Any, model_id: str) -> str:
    return f"{subject_id}::{case_id}::{model_id}"


def _has_any_comment(review: Dict[str, Any]) -> bool:
    comments = review.get("comments") or {}
    return any(bool(str(v).strip()) for v in comments.values())


def _switch_evaluation_context(
    prev_review: Dict[str, Any],
    new_sid: str,
    new_subj_meta: Dict[str, Any],
    new_cid: Optional[int],
    new_case_title: str,
    new_mid: str,
    new_model_title: str,
    ukey: str,
) -> None:
    """Preserves the previous (subject, case, model) draft and loads the target context."""
    drafts_map = st.session_state.setdefault("fr_context_drafts", {})
    prev_sid = str(prev_review.get("subject_id") or "")
    prev_cid = prev_review.get("case_id")
    prev_mid = str(prev_review.get("model_id") or "")
    if prev_sid and prev_cid is not None and prev_mid:
        if _has_any_comment(prev_review):
            saved_prev = storage.save_review(prev_review, ukey)
            drafts_map[_context_key(prev_sid, prev_cid, prev_mid)] = copy.deepcopy(saved_prev)
        else:
            drafts_map[_context_key(prev_sid, prev_cid, prev_mid)] = copy.deepcopy(prev_review)

    target_key = _context_key(new_sid, new_cid, new_mid)
    target = drafts_map.get(target_key)
    if target is None and new_cid is not None and new_mid:
        target = storage.find_existing_review(new_sid, new_cid, new_mid, ukey)
    if target is None:
        target = _new_draft_review(
            subject_id=new_sid,
            subject_name=new_subj_meta["name"],
            course_code=new_subj_meta["course_code"],
            case_id=new_cid,
            case_title=new_case_title,
            model_id=new_mid,
            model_title=new_model_title,
        )
    else:
        target = copy.deepcopy(target)
        # Keep latest reviewer profile fields if target didn't have them filled yet
        prof = st.session_state.get("fr_faculty_profile", {})
        t_finfo = target.setdefault("faculty_info", {})
        for fk in ("name", "email", "department", "designation"):
            if not str(t_finfo.get(fk) or "").strip() and prof.get(fk):
                t_finfo[fk] = prof[fk]

    drafts_map[target_key] = copy.deepcopy(target)
    st.session_state["fr_active_review"] = target
    st.rerun()


def _render_submit_evaluation(ukey: str, on_switch_tab) -> None:
    subjects = storage.get_configured_subjects()
    if not subjects:
        st.error("No subjects are configured in faculty_review_config.json.")
        return

    subj_ids = [s["id"] for s in subjects]
    subj_map = {s["id"]: s for s in subjects}

    review = st.session_state.get("fr_active_review")
    if not isinstance(review, dict) or not review.get("review_id"):
        default_sid = subj_ids[0]
        default_cases = storage.get_subject_cases(default_sid)
        default_cid = default_cases[0]["id"] if default_cases else None
        default_ctitle = default_cases[0]["title"] if default_cases else ""
        default_models = storage.get_case_models(default_sid, default_cid) if default_cid is not None else []
        default_mid = default_models[0]["id"] if default_models else ""
        default_mtitle = default_models[0]["title"] if default_models else ""
        existing_init = (
            storage.find_existing_review(default_sid, default_cid, default_mid, ukey)
            if (default_cid is not None and default_mid)
            else None
        )
        if existing_init is not None:
            review = copy.deepcopy(existing_init)
        else:
            review = _new_draft_review(
                subject_id=default_sid,
                subject_name=subj_map[default_sid]["name"],
                course_code=subj_map[default_sid]["course_code"],
                case_id=default_cid,
                case_title=default_ctitle,
                model_id=default_mid,
                model_title=default_mtitle,
            )
        st.session_state["fr_active_review"] = review

    # Ensure initial blank draft gets populated with valid default context
    if not review.get("subject_id"):
        default_sid = subj_ids[0]
        default_cases = storage.get_subject_cases(default_sid)
        default_cid = default_cases[0]["id"] if default_cases else None
        default_ctitle = default_cases[0]["title"] if default_cases else ""
        default_models = storage.get_case_models(default_sid, default_cid) if default_cid is not None else []
        default_mid = default_models[0]["id"] if default_models else ""
        default_mtitle = default_models[0]["title"] if default_models else ""
        review["subject_id"] = default_sid
        review["subject_name"] = subj_map[default_sid]["name"]
        review["course_code"] = subj_map[default_sid]["course_code"]
        review["case_id"] = default_cid
        review["case_title"] = default_ctitle
        review["model_id"] = default_mid
        review["model_title"] = default_mtitle

    rid = review["review_id"]
    st.markdown("### Submit Academic Evaluation")
    st.caption(
        f"Draft ID: `{rid}` · Status: **{str(review.get('status', 'draft')).upper()}** · "
        "Each Subject / Case / Model is saved independently and auto-saved as you switch."
    )

    # Step 0: Faculty Reviewer Details
    with st.container(border=True):
        st.markdown("**Reviewer Information**")
        finfo = review.setdefault("faculty_info", {})
        fc1, fc2 = st.columns(2, gap="medium")
        with fc1:
            f_name = st.text_input(
                "Faculty Name *",
                value=finfo.get("name", ""),
                placeholder="e.g., Dr. A. Sharma",
                key=f"fr_fname_{rid}",
            )
            f_dept = st.text_input(
                "Department",
                value=finfo.get("department", "Computer Science & Engineering"),
                key=f"fr_fdept_{rid}",
            )
        with fc2:
            f_desig = st.text_input(
                "Designation",
                value=finfo.get("designation", "Assistant Professor"),
                key=f"fr_fdesig_{rid}",
            )
            f_email = st.text_input(
                "Institutional Email",
                value=finfo.get("email", ""),
                placeholder="name@thapar.edu",
                key=f"fr_femail_{rid}",
            )
        finfo["name"] = f_name
        finfo["department"] = f_dept
        finfo["designation"] = f_desig
        finfo["email"] = f_email
        st.session_state["fr_faculty_profile"] = dict(finfo)

    # Steps 1-3: Subject, Case, Model Selection
    with st.container(border=True):
        st.markdown("**Steps 1–3 · Subject, Case & Model Selection**")
        s1, s2, s3 = st.columns(3, gap="medium")

        cur_sid = review.get("subject_id") if review.get("subject_id") in subj_ids else subj_ids[0]
        with s1:
            sel_sid = st.selectbox(
                "1. Academic Subject *",
                options=subj_ids,
                index=subj_ids.index(cur_sid),
                format_func=lambda x: f"[{subj_map[x]['course_code']}] {subj_map[x]['name']}",
                key=f"fr_subj_{rid}",
            )
        if sel_sid != cur_sid:
            new_subj_meta = subj_map[sel_sid]
            new_cases = storage.get_subject_cases(sel_sid)
            new_cid = new_cases[0]["id"] if new_cases else None
            new_ctitle = new_cases[0]["title"] if new_cases else ""
            new_models = storage.get_case_models(sel_sid, new_cid) if new_cid is not None else []
            new_mid = new_models[0]["id"] if new_models else ""
            new_mtitle = new_models[0]["title"] if new_models else ""
            _switch_evaluation_context(
                review, sel_sid, new_subj_meta, new_cid, new_ctitle, new_mid, new_mtitle, ukey
            )

        sel_subj_meta = subj_map[sel_sid]
        cases = storage.get_subject_cases(sel_sid)
        case_ids = [c["id"] for c in cases]
        case_map = {c["id"]: c for c in cases}
        cur_cid = review.get("case_id") if review.get("case_id") in case_ids else (case_ids[0] if case_ids else None)
        with s2:
            if case_ids:
                sel_cid = st.selectbox(
                    "2. Case / Unit *",
                    options=case_ids,
                    index=case_ids.index(cur_cid),
                    format_func=lambda cid: f"Case {cid:02d}: {case_map[cid]['title']}",
                    key=f"fr_case_{rid}_{sel_sid}",
                )
            else:
                st.warning("No cases found.")
                sel_cid = None

        if sel_cid is not None and sel_cid != cur_cid:
            new_models = storage.get_case_models(sel_sid, sel_cid)
            new_mid = new_models[0]["id"] if new_models else ""
            new_mtitle = new_models[0]["title"] if new_models else ""
            _switch_evaluation_context(
                review, sel_sid, sel_subj_meta, sel_cid, case_map[sel_cid]["title"], new_mid, new_mtitle, ukey
            )

        models = storage.get_case_models(sel_sid, sel_cid) if sel_cid is not None else []
        model_ids = [m["id"] for m in models]
        model_map = {m["id"]: m for m in models}
        cur_mid = review.get("model_id") if review.get("model_id") in model_ids else (model_ids[0] if model_ids else "")
        with s3:
            if model_ids:
                sel_mid = st.selectbox(
                    "3. Model / Module *",
                    options=model_ids,
                    index=model_ids.index(cur_mid),
                    format_func=lambda mid: model_map[mid]["title"],
                    key=f"fr_model_{rid}_{sel_sid}_{sel_cid}",
                )
            else:
                sel_mid = ""

        if sel_mid and sel_mid != cur_mid and sel_cid is not None:
            _switch_evaluation_context(
                review, sel_sid, sel_subj_meta, sel_cid, case_map[sel_cid]["title"], sel_mid, model_map[sel_mid]["title"], ukey
            )

        review["subject_id"] = sel_sid
        review["subject_name"] = sel_subj_meta["name"]
        review["course_code"] = sel_subj_meta["course_code"]
        if sel_cid is not None:
            review["case_id"] = sel_cid
            review["case_title"] = case_map[sel_cid]["title"]
        if sel_mid:
            review["model_id"] = sel_mid
            review["model_title"] = model_map[sel_mid]["title"]

        # Duplicate review prevention check
        if sel_cid is not None and review.get("model_id"):
            existing = storage.find_existing_review(sel_sid, sel_cid, review["model_id"], ukey)
            if existing and existing["review_id"] != rid and not st.session_state.get(f"fr_allow_dup_{rid}"):
                st.warning(
                    f"An evaluation already exists for this Subject, Case, and Model "
                    f"(Status: {existing['status'].upper()}, Updated: {existing['evaluation_date']})."
                )
                d1, d2 = st.columns(2, gap="small")
                with d1:
                    if st.button("Resume Existing Review", key=f"fr_resume_dup_{rid}", type="primary", use_container_width=True):
                        st.session_state["fr_active_review"] = existing
                        st.rerun()
                with d2:
                    if st.button("Create Separate Review Anyway", key=f"fr_force_dup_{rid}", use_container_width=True):
                        st.session_state[f"fr_allow_dup_{rid}"] = True
                        st.rerun()

    # Load dynamic questions for selected context
    qset = storage.get_questions_for_context(sel_sid, review.get("case_id"), review.get("model_id"))

    # Step 4: Detailed Written Feedback & Comments
    with st.container(border=True):
        st.markdown("**Step 4 · Detailed Written Feedback & Recommendations**")
        comments = review.setdefault("comments", {})
        for q in qset["open_ended"]:
            qid = q["id"]
            req_mark = " *" if q.get("required") else ""
            txt = st.text_area(
                f"{q['label']}{req_mark}",
                value=comments.get(qid, ""),
                placeholder=q.get("placeholder", "Enter detailed academic observations..."),
                height=115,
                key=f"fr_c_{rid}_{qid}",
            )
            comments[qid] = txt

    # Step 5: Save Draft, Finalize & Export PDF
    with st.container(border=True):
        st.markdown("**Step 5 · Save, Finalize & Generate Institutional PDF Report**")
        is_valid, val_errors = storage.validate_review(review)

        b1, b2, b3 = st.columns(3, gap="small")
        with b1:
            if st.button("Save Draft", key=f"fr_save_draft_{rid}", use_container_width=True):
                review["status"] = "draft"
                saved = storage.save_review(review, ukey)
                st.session_state["fr_active_review"] = saved
                st.success("Draft saved to browser LocalStorage.")
        with b2:
            if st.button("Finalize Evaluation", key=f"fr_finalize_{rid}", type="primary", use_container_width=True):
                if not is_valid:
                    for err in val_errors:
                        st.error(err)
                else:
                    review["status"] = "finalized"
                    saved = storage.save_review(review, ukey)
                    st.session_state["fr_active_review"] = saved
                    st.success("Evaluation finalized! Your PDF report is ready to download below.")
        with b3:
            if st.button("New Blank Review", key=f"fr_new_blank_{rid}", use_container_width=True):
                st.session_state["fr_active_review"] = _new_draft_review()
                st.rerun()

        # Always keep active draft synced in session & auto-save non-empty drafts to LocalStorage
        st.session_state["fr_active_review"] = review
        if sel_cid is not None and review.get("model_id"):
            st.session_state.setdefault("fr_context_drafts", {})[
                _context_key(sel_sid, sel_cid, review["model_id"])
            ] = copy.deepcopy(review)
            if _has_any_comment(review):
                sig = json.dumps(
                    {"finfo": review.get("faculty_info"), "comments": review.get("comments")},
                    sort_keys=True,
                )
                sig_key = f"_fr_autosave_sig_{rid}"
                if st.session_state.get(sig_key) != sig:
                    saved = storage.save_review(review, ukey)
                    st.session_state["fr_active_review"] = saved
                    st.session_state[sig_key] = sig

        # PDF generation (blocked if evaluation is completely empty)
        try:
            pdf_bytes = pdf_gen.generate_faculty_review_pdf(review)
            fname = pdf_gen.build_pdf_filename(review)
            st.download_button(
                "Download This Module PDF (for Google Form Upload)",
                data=pdf_bytes,
                file_name=fname,
                mime="application/pdf",
                key=f"fr_dl_pdf_{rid}",
                type="primary",
                use_container_width=True,
            )
            if not is_valid:
                st.caption("Note: Some mandatory fields are still incomplete. You can download a draft PDF or fill all `*` fields and finalize.")
        except ValueError:
            st.caption("Enter written feedback to enable PDF export.")

        all_saved_reviews = storage.load_faculty_reviews(ukey)
        subj_reviews = [r for r in all_saved_reviews if r.get("subject_id") == sel_sid]
        try:
            cons_bytes = pdf_gen.generate_consolidated_faculty_report_pdf(
                subj_reviews if subj_reviews else all_saved_reviews,
                faculty_override=review.get("faculty_info"),
                scope_label=sel_subj_meta["name"] if subj_reviews else "All Evaluated Subjects",
            )
            cons_fname = pdf_gen.build_consolidated_pdf_filename(
                sel_sid if subj_reviews else "AllSubjects",
                datetime.date.today().isoformat(),
            )
            st.download_button(
                f"Download 1 Consolidated PDF (All Evaluated Cases & Modules in {sel_subj_meta['short_name']})",
                data=cons_bytes,
                file_name=cons_fname,
                mime="application/pdf",
                key=f"fr_dl_cons_pdf_{rid}_{sel_sid}",
                use_container_width=True,
            )
        except ValueError:
            pass


def _render_my_reviews(ukey: str, on_switch_tab) -> None:
    st.markdown("### My Reviews & Saved Drafts")
    reviews = storage.load_faculty_reviews(ukey)

    if not reviews:
        st.info("No evaluations saved in this profile yet. Start a new evaluation to create your first report.")
        if st.button("Start New Evaluation", key="fr_my_empty_start", type="primary"):
            st.session_state["fr_active_review"] = _new_draft_review()
            on_switch_tab("submit")
            st.rerun()
        return

    f1, f2 = st.columns(2, gap="medium")
    with f1:
        subj_opts = ["All Subjects"] + sorted({r.get("subject_name") or r.get("subject_id", "") for r in reviews})
        sel_subj_filter = st.selectbox("Filter by Subject", options=subj_opts, key="fr_my_subj_filter")
    with f2:
        sel_stat_filter = st.selectbox("Filter by Status", options=["All", "Finalized", "Draft"], key="fr_my_stat_filter")

    filtered = [
        r for r in reviews
        if (sel_subj_filter == "All Subjects" or (r.get("subject_name") or r.get("subject_id")) == sel_subj_filter)
        and (sel_stat_filter == "All" or r.get("status", "draft").lower() == sel_stat_filter.lower())
    ]

    for r in filtered:
        rid = r["review_id"]
        status = str(r.get("status", "draft")).upper()
        case_str = f"Case {int(r['case_id']):02d}: {r.get('case_title', '')}" if str(r.get("case_id", "")).isdigit() else str(r.get("case_title", ""))
        with st.container(border=True):
            c_info, c_act1, c_act2, c_act3 = st.columns([2.6, 0.9, 1.1, 0.7], gap="small", vertical_alignment="center")
            with c_info:
                st.markdown(f"**{html.escape(r.get('subject_name', ''))}** · {html.escape(case_str)}")
                st.caption(
                    f"Model: {r.get('model_title', 'N/A')} | Date: {r.get('evaluation_date', '')} | "
                    f"Status: {status}"
                )
            with c_act1:
                if st.button("Edit / Resume", key=f"fr_edit_{rid}", use_container_width=True):
                    st.session_state["fr_active_review"] = r
                    on_switch_tab("submit")
                    st.rerun()
            with c_act2:
                try:
                    pdf_bytes = pdf_gen.generate_faculty_review_pdf(r)
                    st.download_button(
                        "Export PDF",
                        data=pdf_bytes,
                        file_name=pdf_gen.build_pdf_filename(r),
                        mime="application/pdf",
                        key=f"fr_my_pdf_{rid}",
                        use_container_width=True,
                    )
                except ValueError:
                    st.button("PDF Unavailable", key=f"fr_my_nopdf_{rid}", disabled=True, use_container_width=True)
            with c_act3:
                if st.button("Delete", key=f"fr_del_{rid}", use_container_width=True):
                    storage.delete_review(rid, ukey)
                    if (st.session_state.get("fr_active_review") or {}).get("review_id") == rid:
                        st.session_state.pop("fr_active_review", None)
                    st.rerun()


def _render_export_reports(ukey: str, display_label: str) -> None:
    st.markdown("### Export Reports & JSON Backups")
    reviews = storage.load_faculty_reviews(ukey)

    with st.container(border=True):
        st.markdown("**Consolidated Single PDF (All Evaluated Cases & Modules Combined)**")
        subj_names = sorted({r.get("subject_name") or r.get("subject_id", "") for r in reviews if r.get("subject_id")})
        scope_opts = ["All Evaluated Subjects"] + subj_names
        sel_scope = st.selectbox("Select Scope for Consolidated PDF", options=scope_opts, key="fr_cons_scope")
        scoped_reviews = (
            reviews
            if sel_scope == "All Evaluated Subjects"
            else [r for r in reviews if (r.get("subject_name") or r.get("subject_id")) == sel_scope]
        )
        try:
            cons_bytes = pdf_gen.generate_consolidated_faculty_report_pdf(
                scoped_reviews,
                faculty_override=st.session_state.get("fr_faculty_profile"),
                scope_label=sel_scope,
            )
            cons_fname = pdf_gen.build_consolidated_pdf_filename(
                "AllSubjects" if sel_scope == "All Evaluated Subjects" else sel_scope,
                datetime.date.today().isoformat(),
            )
            st.download_button(
                f"Download Consolidated PDF ({sel_scope})",
                data=cons_bytes,
                file_name=cons_fname,
                mime="application/pdf",
                key="fr_exp_cons_pdf",
                type="primary",
                use_container_width=True,
            )
        except ValueError:
            st.caption("No evaluations with written feedback in this scope yet.")

    with st.container(border=True):
        st.markdown("**Individual Module PDF Reports**")
        exportable = []
        for r in reviews:
            try:
                pdf_bytes = pdf_gen.generate_faculty_review_pdf(r)
                exportable.append((r, pdf_bytes))
            except ValueError:
                continue

        if not exportable:
            st.caption("No non-empty evaluations available for PDF export yet.")
        else:
            for r, pdf_bytes in exportable:
                rid = r["review_id"]
                fname = pdf_gen.build_pdf_filename(r)
                c1, c2 = st.columns([3.0, 1.3], vertical_alignment="center")
                with c1:
                    st.markdown(f"**{html.escape(fname)}**")
                    st.caption(
                        f"{r.get('subject_name', '')} · {r.get('model_title', '')} · "
                        f"Status: {str(r.get('status', 'draft')).upper()}"
                    )
                with c2:
                    st.download_button(
                        "Download PDF",
                        data=pdf_bytes,
                        file_name=fname,
                        mime="application/pdf",
                        key=f"fr_exp_pdf_{rid}",
                        type="primary",
                        use_container_width=True,
                    )

    with st.container(border=True):
        st.markdown("**JSON Backup & Restore (Database-Free LocalStorage Portability)**")
        st.caption(
            f"Active reviewer namespace: `{ukey}` ({display_label}). "
            "Browser LocalStorage does not sync across devices. Export JSON to back up or transfer drafts."
        )
        b1, b2 = st.columns(2, gap="medium")
        with b1:
            st.download_button(
                "Export All Reviews (JSON)",
                data=storage.export_reviews_json(ukey),
                file_name=f"faculty_reviews_backup_{datetime.date.today().isoformat()}.json",
                mime="application/json",
                key="fr_export_all_json",
                use_container_width=True,
            )
        with b2:
            imp_nonce = st.session_state.get("_fr_import_nonce", 0)
            up = st.file_uploader("Import Reviews Backup (JSON)", type=["json"], key=f"fr_imp_up_{imp_nonce}")
            if up is not None:
                if st.button("Restore Reviews from JSON", key="fr_imp_btn", use_container_width=True):
                    raw_txt = up.getvalue().decode("utf-8", errors="replace")
                    ok, msg = storage.import_reviews_json(raw_txt, ukey)
                    if ok:
                        st.session_state["_fr_import_nonce"] = imp_nonce + 1
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)
