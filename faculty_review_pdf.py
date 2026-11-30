"""
Professional Institutional PDF Report Generator for Faculty Academic Evaluations.

Produces A4 academic evaluation reports styled in Crimson Minimalism:
- White canvas, #A51E32 Crimson accents, #F3F4F5 bright grey section headers,
  #292929 charcoal body typography, #E5E7E9 soft table borders.
- Page 1: Institutional header, faculty details, subject/case/model metadata,
  evaluation date, and overall rating summary.
- Subsequent pages: Complete rating questionnaire, MCQ responses, and full
  multi-page wrapped written feedback (no clipped or overflowing text).
"""

import html
import io
import re
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

import faculty_review_storage as storage

CRIMSON = colors.HexColor("#A51E32")
CRIMSON_PALE = colors.HexColor("#F9ECEF")
CHARCOAL = colors.HexColor("#292929")
MUTED = colors.HexColor("#777D84")
BG_GREY = colors.HexColor("#F3F4F5")
BORDER_SOFT = colors.HexColor("#E5E7E9")
SUCCESS = colors.HexColor("#347653")
WHITE = colors.white


def _sanitize_filename_part(val: str, fallback: str = "Item") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", str(val or "").strip()).strip("_")
    return cleaned[:40] if cleaned else fallback


def build_pdf_filename(review: Dict[str, Any]) -> str:
    """Returns suggested filename: FacultyReview_Subject_Case_Model_Date.pdf."""
    subj = _sanitize_filename_part(review.get("subject_id") or review.get("subject_name"), "Subject")
    case_part = f"Case{int(review['case_id']):02d}" if str(review.get("case_id", "")).isdigit() else "Case"
    model_part = _sanitize_filename_part(review.get("model_id") or review.get("model_title"), "Model")
    date_part = _sanitize_filename_part(review.get("evaluation_date"), "Date")
    return f"FacultyReview_{subj}_{case_part}_{model_part}_{date_part}.pdf"


def _esc_para(text: Any) -> str:
    s = html.escape(str(text or ""))
    return s.replace("\n", "<br/>")


def _build_styles() -> Dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "kicker": ParagraphStyle(
            "FRKicker",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=CRIMSON,
            spaceAfter=2,
        ),
        "title": ParagraphStyle(
            "FRTitle",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=19,
            leading=24,
            textColor=CHARCOAL,
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "FRSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            textColor=MUTED,
            spaceAfter=10,
        ),
        "section": ParagraphStyle(
            "FRSection",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12.5,
            leading=16,
            textColor=CHARCOAL,
            spaceBefore=12,
            spaceAfter=6,
        ),
        "label": ParagraphStyle(
            "FRLabel",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12.5,
            textColor=MUTED,
        ),
        "body": ParagraphStyle(
            "FRBody",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=14,
            textColor=CHARCOAL,
        ),
        "body_bold": ParagraphStyle(
            "FRBodyBold",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=13.5,
            textColor=CHARCOAL,
        ),
        "score_big": ParagraphStyle(
            "FRScoreBig",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=24,
            leading=28,
            textColor=CRIMSON,
        ),
        "q_header": ParagraphStyle(
            "FRQHeader",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13.5,
            textColor=CHARCOAL,
        ),
        "small_muted": ParagraphStyle(
            "FRSmallMuted",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11.5,
            textColor=MUTED,
        ),
    }


def _draw_chrome(canvas, doc, review: Dict[str, Any]):
    canvas.saveState()
    width, height = A4
    margin_x = 18 * mm

    # Subtle top running rule on pages 2+
    if doc.page > 1:
        canvas.setStrokeColor(BORDER_SOFT)
        canvas.setLineWidth(0.7)
        canvas.line(margin_x, height - 14 * mm, width - margin_x, height - 14 * mm)
        canvas.setFont("Helvetica-Bold", 8)
        canvas.setFillColor(CRIMSON)
        canvas.drawString(margin_x, height - 11.5 * mm, "THAPAR INSTITUTE OF ENGINEERING & TECHNOLOGY")
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)
        subj_lbl = f"{review.get('subject_name', '')} · {review.get('model_title', '')}"
        canvas.drawRightString(width - margin_x, height - 11.5 * mm, subj_lbl[:65])

    # Bottom footer with page number on every page
    canvas.setStrokeColor(BORDER_SOFT)
    canvas.setLineWidth(0.7)
    canvas.line(margin_x, 14 * mm, width - margin_x, 14 * mm)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(
        margin_x,
        10 * mm,
        "Engineering Story Labs · Academic Faculty Evaluation Report",
    )
    canvas.setFont("Helvetica-Bold", 8)
    canvas.setFillColor(CHARCOAL)
    canvas.drawRightString(width - margin_x, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_consolidated_pdf_filename(
    subject_label: str = "AllSubjects",
    eval_date: str = "",
) -> str:
    """Returns filename for a consolidated multi-case/multi-module PDF report."""
    subj = _sanitize_filename_part(subject_label, "AllSubjects")
    date_part = _sanitize_filename_part(eval_date, "Report")
    return f"FacultyReview_Consolidated_{subj}_{date_part}.pdf"


def generate_consolidated_faculty_report_pdf(
    reviews: List[Dict[str, Any]],
    faculty_override: Optional[Dict[str, Any]] = None,
    scope_label: str = "All Evaluated Subjects",
) -> bytes:
    """
    Generates a single consolidated A4 PDF containing all evaluated cases and
    models/modules grouped by Subject -> Case -> Model.
    Raises ValueError if there are no reviews with written feedback.
    """
    valid_reviews = [
        r for r in reviews
        if any(bool(str(v).strip()) for v in (r.get("comments") or {}).values())
    ]
    if not valid_reviews:
        raise ValueError("No evaluations with written feedback available to export.")

    # Sort deterministically by Subject, Case ID, Model ID
    valid_reviews.sort(
        key=lambda r: (
            str(r.get("subject_name") or r.get("subject_id") or ""),
            int(r["case_id"]) if str(r.get("case_id", "")).isdigit() else 9999,
            str(r.get("model_id") or ""),
        )
    )

    finfo = dict(faculty_override or {})
    if not str(finfo.get("name") or "").strip():
        for r in valid_reviews:
            rf = r.get("faculty_info") or {}
            if str(rf.get("name") or "").strip():
                finfo = dict(rf)
                break

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title=f"Consolidated Faculty Review - {scope_label}",
        author=str(finfo.get("name") or "Thapar Faculty"),
    )

    styles = _build_styles()
    story: List[Any] = []
    usable_w = A4[0] - 36 * mm
    header_meta = {
        "subject_name": scope_label,
        "model_title": f"{len(valid_reviews)} Module Evaluation(s)",
    }

    # Page 1: Institutional Cover & Summary Index
    story.append(Paragraph("THAPAR INSTITUTE OF ENGINEERING &amp; TECHNOLOGY", styles["kicker"]))
    story.append(Paragraph("Consolidated Faculty Evaluation Report", styles["title"]))
    story.append(
        Paragraph(
            f"Engineering Story Labs &middot; {_esc_para(scope_label)}",
            styles["subtitle"],
        )
    )
    story.append(HRFlowable(width="100%", thickness=1.5, color=CRIMSON, spaceBefore=2, spaceAfter=14))

    story.append(Paragraph("1. Faculty Reviewer Information", styles["section"]))
    fac_rows = [
        [
            Paragraph("Faculty Name", styles["label"]),
            Paragraph(_esc_para(finfo.get("name") or "Not specified"), styles["body_bold"]),
            Paragraph("Designation", styles["label"]),
            Paragraph(_esc_para(finfo.get("designation") or "Faculty Reviewer"), styles["body"]),
        ],
        [
            Paragraph("Department", styles["label"]),
            Paragraph(_esc_para(finfo.get("department") or "Computer Science & Engineering"), styles["body"]),
            Paragraph("Institutional Email", styles["label"]),
            Paragraph(_esc_para(finfo.get("email") or "Not provided"), styles["body"]),
        ],
    ]
    fac_table = Table(fac_rows, colWidths=[30 * mm, 57 * mm, 32 * mm, usable_w - 119 * mm])
    fac_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), BG_GREY),
                ("BACKGROUND", (2, 0), (2, -1), BG_GREY),
                ("BACKGROUND", (1, 0), (1, -1), WHITE),
                ("BACKGROUND", (3, 0), (3, -1), WHITE),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_SOFT),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_SOFT),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(fac_table)
    story.append(Spacer(1, 12))

    story.append(Paragraph("2. Evaluated Cases &amp; Modules Index", styles["section"]))
    idx_rows: List[List[Any]] = [
        [
            Paragraph("#", styles["body_bold"]),
            Paragraph("Subject", styles["body_bold"]),
            Paragraph("Case", styles["body_bold"]),
            Paragraph("Model / Module", styles["body_bold"]),
            Paragraph("Status", styles["body_bold"]),
        ]
    ]
    for i, r in enumerate(valid_reviews, start=1):
        c_str = f"Case {int(r['case_id']):02d}: {r.get('case_title', '')}" if str(r.get("case_id", "")).isdigit() else str(r.get("case_title", ""))
        idx_rows.append(
            [
                Paragraph(str(i), styles["body"]),
                Paragraph(_esc_para(r.get("subject_name") or r.get("subject_id", "")), styles["body"]),
                Paragraph(_esc_para(c_str), styles["body"]),
                Paragraph(_esc_para(r.get("model_title") or "N/A"), styles["body"]),
                Paragraph(_esc_para(str(r.get("status", "draft")).upper()), styles["body_bold"]),
            ]
        )

    idx_table = Table(
        idx_rows,
        colWidths=[10 * mm, 38 * mm, 46 * mm, usable_w - 118 * mm, 24 * mm],
        repeatRows=1,
    )
    idx_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), BG_GREY),
                ("LINEBELOW", (0, 0), (-1, 0), 1.2, CRIMSON),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_SOFT),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_SOFT),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(idx_table)

    # Detailed sections grouped by Subject -> Case -> Model (continuous flow to save space)
    story.append(PageBreak())
    last_subj = None
    last_case = None
    for idx_r, r in enumerate(valid_reviews):
        if idx_r > 0:
            story.append(Spacer(1, 10))
        sid = str(r.get("subject_id") or "")
        sname = str(r.get("subject_name") or sid)
        cid = r.get("case_id")
        ctitle = str(r.get("case_title") or "")
        case_disp = f"Case {int(cid):02d}: {ctitle}" if str(cid).isdigit() else ctitle
        mid = str(r.get("model_id") or "")
        mtitle = str(r.get("model_title") or mid)

        if sid != last_subj:
            story.append(Paragraph(f"SUBJECT: {_esc_para(sname.upper())}", styles["kicker"]))
            last_subj = sid
            last_case = None

        if (sid, cid) != last_case:
            story.append(Paragraph(_esc_para(case_disp), styles["section"]))
            last_case = (sid, cid)

        story.append(
            Paragraph(
                f"<b>{_esc_para(mtitle)}</b> &nbsp;|&nbsp; Status: {_esc_para(str(r.get('status', 'draft')).upper())} &nbsp;|&nbsp; Date: {_esc_para(r.get('evaluation_date', ''))}",
                styles["subtitle"],
            )
        )
        story.append(HRFlowable(width="100%", thickness=0.8, color=CRIMSON, spaceBefore=0, spaceAfter=6))

        qset = storage.get_questions_for_context(sid, cid, mid)
        comments = r.get("comments") or {}
        for q in qset["open_ended"]:
            qid = q["id"]
            resp_txt = str(comments.get(qid) or "").strip()
            if not resp_txt:
                continue
            q_box = Table([[Paragraph(html.escape(q["label"]), styles["q_header"])]], colWidths=[usable_w])
            q_box.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), BG_GREY),
                        ("LINEBEFORE", (0, 0), (0, 0), 2.5, CRIMSON),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                        ("LEFTPADDING", (0, 0), (-1, -1), 7),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ]
                )
            )
            story.append(q_box)
            story.append(Spacer(1, 3))
            paragraphs = [p.strip() for p in resp_txt.split("\n\n") if p.strip()] or [resp_txt]
            for para in paragraphs:
                story.append(Paragraph(_esc_para(para), styles["body"]))
                story.append(Spacer(1, 3))
            story.append(Spacer(1, 3))

    doc.build(
        story,
        onFirstPage=lambda c, d: _draw_chrome(c, d, header_meta),
        onLaterPages=lambda c, d: _draw_chrome(c, d, header_meta),
    )
    return buf.getvalue()


def generate_faculty_review_pdf(review: Dict[str, Any]) -> bytes:
    """
    Generates a multi-page A4 PDF report for the given faculty evaluation dict.
    Raises ValueError if the evaluation has no written feedback.
    """
    comments = review.get("comments") or {}
    has_any_comment = any(bool(str(v).strip()) for v in comments.values())
    if not has_any_comment:
        raise ValueError("Cannot generate PDF for an evaluation without written feedback.")

    qset = storage.get_questions_for_context(
        str(review.get("subject_id") or ""),
        review.get("case_id"),
        str(review.get("model_id") or ""),
    )

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title=f"Faculty Review - {review.get('subject_name', '')}",
        author=str((review.get("faculty_info") or {}).get("name") or "Thapar Faculty"),
    )

    styles = _build_styles()
    story: List[Any] = []
    usable_w = A4[0] - 36 * mm

    # =========================================================================
    # PAGE 1: INSTITUTIONAL HEADER, METADATA & OVERALL RATING SUMMARY
    # =========================================================================
    story.append(Paragraph("THAPAR INSTITUTE OF ENGINEERING &amp; TECHNOLOGY", styles["kicker"]))
    story.append(Paragraph("Academic Faculty Evaluation Report", styles["title"]))
    story.append(
        Paragraph(
            "Engineering Story Labs &middot; Structured Curriculum, Case &amp; Model Assessment",
            styles["subtitle"],
        )
    )
    story.append(HRFlowable(width="100%", thickness=1.5, color=CRIMSON, spaceBefore=2, spaceAfter=14))

    finfo = review.get("faculty_info") or {}
    status_str = str(review.get("status") or "draft").upper()
    answered_sections = sum(1 for q in qset["open_ended"] if str(comments.get(q["id"]) or "").strip())
    total_sections = max(1, len(qset["open_ended"]))

    # Faculty Information Table
    story.append(Paragraph("1. Faculty Reviewer Information", styles["section"]))
    fac_rows = [
        [
            Paragraph("Faculty Name", styles["label"]),
            Paragraph(_esc_para(finfo.get("name") or "Not specified"), styles["body_bold"]),
            Paragraph("Designation", styles["label"]),
            Paragraph(_esc_para(finfo.get("designation") or "Faculty Reviewer"), styles["body"]),
        ],
        [
            Paragraph("Department", styles["label"]),
            Paragraph(_esc_para(finfo.get("department") or "Computer Science & Engineering"), styles["body"]),
            Paragraph("Institutional Email", styles["label"]),
            Paragraph(_esc_para(finfo.get("email") or "Not provided"), styles["body"]),
        ],
    ]
    fac_table = Table(fac_rows, colWidths=[30 * mm, 57 * mm, 32 * mm, usable_w - 119 * mm])
    fac_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), BG_GREY),
                ("BACKGROUND", (2, 0), (2, -1), BG_GREY),
                ("BACKGROUND", (1, 0), (1, -1), WHITE),
                ("BACKGROUND", (3, 0), (3, -1), WHITE),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_SOFT),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_SOFT),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(fac_table)
    story.append(Spacer(1, 10))

    # Subject, Case & Model Details Table
    story.append(Paragraph("2. Evaluated Module &amp; Context", styles["section"]))
    subj_disp = f"{review.get('subject_name') or 'N/A'}"
    if review.get("course_code"):
        subj_disp = f"[{review.get('course_code')}] {subj_disp}"
    case_disp = (
        f"Case {int(review['case_id']):02d}: {review.get('case_title', '')}"
        if str(review.get("case_id", "")).isdigit()
        else str(review.get("case_title") or "N/A")
    )
    eval_rows = [
        [Paragraph("Subject", styles["label"]), Paragraph(_esc_para(subj_disp), styles["body_bold"])],
        [Paragraph("Case / Unit", styles["label"]), Paragraph(_esc_para(case_disp), styles["body"])],
        [Paragraph("Evaluated Model", styles["label"]), Paragraph(_esc_para(review.get("model_title") or "N/A"), styles["body_bold"])],
        [
            Paragraph("Evaluation Date", styles["label"]),
            Paragraph(_esc_para(f"{review.get('evaluation_date', '')}   |   Status: {status_str}"), styles["body"]),
        ],
    ]
    eval_table = Table(eval_rows, colWidths=[38 * mm, usable_w - 38 * mm])
    eval_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), BG_GREY),
                ("BACKGROUND", (1, 0), (1, -1), WHITE),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_SOFT),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_SOFT),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(eval_table)
    story.append(Spacer(1, 14))

    # Submission Summary Box
    story.append(Paragraph("3. Evaluation Submission Summary", styles["section"]))
    summary_rows = [
        [
            Paragraph(f"{answered_sections} / {total_sections}", styles["score_big"]),
            Paragraph(
                f"<b>Feedback Sections Completed:</b> {answered_sections} of {total_sections}<br/>"
                f"<b>Evaluation Status:</b> {_esc_para(status_str)}<br/>"
                f"<b>Evaluation Date:</b> {_esc_para(review.get('evaluation_date', ''))}<br/>"
                f"<b>Report ID:</b> {_esc_para(review.get('review_id', ''))}",
                styles["body"],
            ),
        ]
    ]
    summary_table = Table(summary_rows, colWidths=[50 * mm, usable_w - 50 * mm])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), CRIMSON_PALE),
                ("BACKGROUND", (1, 0), (1, 0), BG_GREY),
                ("BOX", (0, 0), (-1, -1), 1.0, CRIMSON),
                ("LINEBEFORE", (1, 0), (1, 0), 0.75, BORDER_SOFT),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (0, 0), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(summary_table)

    # =========================================================================
    # PAGE 2+: DETAILED WRITTEN FEEDBACK & RECOMMENDATIONS
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("4. Detailed Written Feedback &amp; Recommendations", styles["section"]))
    for q in qset["open_ended"]:
        qid = q["id"]
        resp_txt = str(comments.get(qid) or "").strip() or "No written comment provided."
        q_box = Table(
            [[Paragraph(html.escape(q["label"]), styles["q_header"])]],
            colWidths=[usable_w],
        )
        q_box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), BG_GREY),
                    ("LINEBEFORE", (0, 0), (0, 0), 2.5, CRIMSON),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(q_box)
        story.append(Spacer(1, 4))
        # Split long multi-paragraph text into individual Paragraph flowables so ReportLab
        # cleanly breaks across pages without overflowing a single table cell.
        paragraphs = [p.strip() for p in resp_txt.split("\n\n") if p.strip()]
        if not paragraphs:
            paragraphs = [resp_txt]
        for para in paragraphs:
            story.append(Paragraph(_esc_para(para), styles["body"]))
            story.append(Spacer(1, 5))
        story.append(Spacer(1, 6))

    doc.build(
        story,
        onFirstPage=lambda c, d: _draw_chrome(c, d, review),
        onLaterPages=lambda c, d: _draw_chrome(c, d, review),
    )
    return buf.getvalue()
