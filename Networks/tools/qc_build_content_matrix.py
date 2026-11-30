"""Assemble the 200-row stage review matrix from the four independent per-arc review files and record the disposition of each finding."""
import pathlib
import re

HOME = pathlib.Path.home() / "qclogs" / "review"
D = pathlib.Path(__file__).resolve().parents[1] / "docs/course_design/quantum_computing/implementation/batch1"
(D / "content_review").mkdir(exist_ok=True)

FIXED = {
    "QC0-M2-S6": "hint 2 rewritten so it agrees with the key (deterministic vs classical stochastic)",
    "QC0-M7-S4": "SD tolerance 1e-2 absolute (13.7 and 13.69 accepted)",
    "QC0-M8-S7": "prompt now says 'in the order this arc introduced them' (the key is the teaching order, not a dependency order)",
    "QC0-M3-S6": "square card formula now shows (magnitude)^2, so magnitude -> square is a supported link",
    "QC0-M3-S3": "irrational-key tolerance rule (0.8485 / 1.1785 / 0.7071 accepted)",
    "QC0-M1-S5": "prompt now says at least two are needed to pass",
    "QC0-M7-S6": "wording changed from 'Write' to 'Choose' the calibrated conclusion",
    "QC1-M4-S3": "gate target changed to (5, 3); the teaching no longer solves the gate instance",
    "QC1-M3-S4": "misconception text corrected (1 + i^2 = 0)",
    "QC1-M8-S1": "cross-reference corrected (bra is built in S7)",
    "QC1-M7-S3": "third category reworded to the threshold wording (no tie-break)",
    "QC1-M2-S3": "task changed to e^(i 3 pi/4) (not in the listed standard angles); S2 keeps pi/3",
    "QC2-M3-S3": "Set B changed to {(1,i),(i,1)}: orthogonal (overlap 0) with norms^2 2, so 'orthogonal is not orthonormal' is really shown",
    "QC2-M2-S4": "decoy replaced by a statement that is genuinely false",
    "QC2-M8-S2": "0.7071 now accepted (irrational-key tolerance rule)",
    "QC3-M6-S4": "irrational keys accept the printed 6-decimal values; parser accepts (4+sqrt(3))/8",
    "QC3-M6-S6": "as above",
    "QC3-M8-S7": "as above",
    "QC3-M3-S3": "reveal rewritten (completeness is a property of the projector family)",
    "QC3-M5-S5": "feedback for the 'half' option corrected",
    "QC3-M7-S3": "hint 2 made precise (this 50/50 Z ensemble)",
    "QC3-M8-S2": "added diag(1,2), a right-size non-unitary operator, to the classification",
}
rows_all = []
for a in range(4):
    text = (HOME / f"arc{a}_review.md").read_text(encoding="utf-8")
    (D / "content_review" / f"arc{a}_independent_review.md").write_text(text, encoding="utf-8")
    rows = []
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        m = re.match(r"^(?:QC\d-)?(M\d)-(S\d+)", cells[0])
        if not m or len(cells) < 10:
            continue
        sid = f"QC{a}-{m.group(1)}-{m.group(2)}"
        rows.append((sid, cells))
    assert len(rows) == 50, (a, len(rows))
    rows_all += rows
L = ["# Batch 1 Content Review Matrix (200 stages)", "",
     "**Method and independence.** Four reviewer subagents (one per arc, a fresh context each, not shown the implementer's conclusions) read the complete learner-facing content of every stage (teaching text, controls, options, answer keys, hints, reveal, feedback) dumped by `tools/qc_dump_stage_text.py`, recomputed numeric keys with numpy, and wrote the rows below. They are **AI reviewers from the same model family as the implementer, not human subject-matter experts**; the implementer then triaged and fixed findings. Their full reports are in `content_review/arcN_independent_review.md` (verbatim). The reviewers did not run the app or the labs; lab widgets, the numeric parser and the Qiskit environment were checked by the implementer (tests and browser runs). Columns come from the reviewers; `Disposition` was added by the implementer. **The reviewer columns describe the content as it was BEFORE the fixes listed under Disposition** (for example the QC3-M8-S5 note that Qiskit was not run is superseded by `qiskit_visual_evidence/`).", "",
     "| Stage | Reviewer assessment (objective; math; worked example; prerequisites; clarity; action vs objective; distractors/hints/reveal; feedback) | Reviewer result | Disposition |", "|---|---|---|---|"]
cnt = {"PASS": 0, "CONCERN": 0, "DEFECT": 0}
for sid, c in rows_all:
    last = c[-1]
    res = next((w for w in ("DEFECT", "CONCERN", "PASS") if last.upper().startswith(w)), "?")
    if res == "?":
        res = "CONCERN"        # one row (QC3-M4-S2) was split by a pipe character inside the reviewer cell; see the verbatim file for the exact wording
    cnt[res] = cnt.get(res, 0) + 1
    disp = ("FIXED: " + FIXED[sid]) if sid in FIXED else ("PASS" if res == "PASS" else "OPEN (Low/Medium; recorded in the issue register)")
    mid = " ; ".join(x.replace("|", "/") for x in c[1:-1])
    L.append("| " + sid + " | " + mid + " | " + last.replace("|", "/") + " | " + disp + " |")
L += ["", f"Reviewer result counts: {cnt}. Stages with a FIXED disposition: {sum(1 for s, _ in rows_all if s in FIXED)}.", "",
      "## Findings that remain OPEN after this campaign (not fixed; none is a wrong numeric key or wrong mathematics)",
      "* Many gate instances are printed in the teaching or the worked example, and second hints often state the final value (QC0, QC1, QC2, QC3 systemic). The gate then partly tests transcription. Fixed for QC1-M4-S3 (the clearest case); the remainder is a design-level change to worked examples and hint ladders that was not re-authored here.",
      "* Several undefined-vocabulary uses in QC1 (trace, matrix dagger, rank, invertibility before QC2) and QC2 real-valued H hiding the H versus H-dagger distinction in M5.",
      "* Recognition-proxy tasks (QC0-M5-S6, QC0-M7-S5/S6, QC0-M6-S2/S6) and one-sided distractor length (QC1-M7-S5, QC1-M8-S7).",
      "* Low-severity wording items listed in each reviewer file.", ""]
(D / "BATCH1_CONTENT_REVIEW_MATRIX.md").write_text("\n".join(L), encoding="utf-8")
print(cnt, len(rows_all))
