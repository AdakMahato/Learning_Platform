"""Builds BATCH1_POST_REMEDIATION_DEFECT_DISPOSITION.md (70 original visual-review DEFECT verdicts) and BATCH1_POST_REMEDIATION_LEAKAGE_AUDIT.md (162 gates).
Usage: python tools/qc_build_post_remediation_docs.py ORIG_REVIEWS.json FINAL_REVIEWS.json LEAK_TABLE.md OUT_DIR"""
import collections
import json
import pathlib
import sys

orig = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
final = json.loads(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"))
leak_table = pathlib.Path(sys.argv[3]).read_text(encoding="utf-8")
out = pathlib.Path(sys.argv[4])

G = {
    "V01": ("Lab example / task mismatch or lab output equal to the assessed answer", "FIXED", "qc_labs_qc1/2/3.py (`lab_args` defaults), qc_stage_ui.py, qc0..qc3 YAML (worked examples, fixtures)", "tests: test_qc_answer_leakage.py; fresh screens run_F"),
    "V02": ("Real/imaginary entry fields without placeholder", "FIXED", "qc_inputs.py (`complex_field` placeholder 'e.g. 3/4')", "test_qc_remediation_fixes.py::test_every_real_and_imaginary_entry_field_has_a_placeholder_and_a_label"),
    "V03": ("Faint / tiny category tick labels on two-outcome bar charts", "FIXED (tick size 16 px; colour follows the Streamlit theme)", "qc_labs_qc3.py `_bars`", "test_two_outcome_bar_charts_use_readable_category_ticks; fresh screens"),
    "V04": ("Double plus sign in the cross-term trace", "FIXED", "qc_labs_qc3.py (`lab_rotated` complex op)", "test_rotated_basis_cross_term_has_a_single_sign"),
    "V05": ("Table clipped at the right edge on narrow viewports", "FIXED", "qc_registry_adapter.py (stylesheet: smaller table type and padding below 640 px), qc_form_ui.py (shorter profile-table headers), qc_stage_ui.py (shorter experiment-table headers)", "fresh phone/tablet screens run_F; test_stylesheet_aligns_input_rows_and_tightens_tables_on_phones"),
    "V06": ("Input rows misaligned when one label wraps", "FIXED", "qc_registry_adapter.py (`align-items:flex-end` for rows containing text inputs)", "fresh tablet screens run_F"),
    "V07": ("Dropdown text truncated (workload names)", "FIXED", "qc_models.py (`WORKLOADS` names shortened)", "test_dropdown_workload_names_fit_a_narrow_select"),
    "V08": ("Square-root radicand missing / garbled lab sentence (earlier run)", "FIXED (already corrected before this campaign's final run; re-verified)", "qc_labs_qc1.py norm text", "fresh screens run_F; test_qc_final_qa_fixes.py"),
    "V09": ("Negative zero in the complex multiplication trace", "FIXED", "qc_labs_qc1.py (`complex_plane` mul op)", "fresh screens run_F"),
    "V10": ("Sign formatting '+ -1' in the vector construction trace", "FIXED", "qc_labs_qc1.py (`vec` build op)", "test_vector_construction_lab_does_not_print_plus_minus_signs"),
    "V11": ("Completion screen says gates passed while the hand-off table shows fewer (harness seeded only part of the progress)", "NOT REPRODUCIBLE for a learner (a completion screen can only be reached after every gate is passed); harness now seeds all gates done for completion screens", "tools/qc_browser_qa.py (`QC_SEED_ALL_DONE`)", "fresh completion screens run_F show consistent counts"),
    "V12": ("Zero- versus one-based entry labels in QC1-M8-S5", "FIXED (labels follow the prompt's zero-based indices via `index_base: 0`; the stage states the convention)", "qc_form_ui.py `_grid`, qc1_m8.yaml", "test_grid_entries_can_be_zero_based_and_say_so"),
    "V13": ("Duplicated preview paragraph", "FIXED", "qc2_m6.yaml (QC2-M6-S6 teaching)", "test_duplicate_preview_paragraph_removed_and_prompt_matches_the_lab"),
    "V14": ("Heatmap annotations low contrast", "FIXED (light fill, black annotations)", "qc_labs_qc2.py `_heat`", "test_gram_matrix_heatmap_uses_a_light_fill_so_entries_are_readable"),
    "V15": ("Slider shows the threshold rounded (0.01 for 0.012)", "FIXED", "qc_form_ui.py (`format='%.3f'`)", "test_constraint_slider_shows_the_threshold_digits"),
    "V16": ("Prompt describes a cos/sin construction the figure does not draw", "FIXED (prompt now refers to the readout)", "qc1_m2.yaml", "test_..._prompt_matches_the_lab"),
    "V17": ("Overlapping labels on the phasor figure (earlier run)", "FIXED (labels moved to the legend before this campaign; re-verified)", "qc_figures.py", "fresh screens run_F"),
    "V18": ("Aligned paths: the resultant arrow covers the path arrows (inherent to collinear vectors)", "ACCEPTED LIMITATION (Low): the numeric twin and legend state a1, a2 and A", "-", "fresh screens run_F"),
    "V19": ("Point label sits on a gridline / marker (cosmetic)", "ACCEPTED LIMITATION (Low)", "-", "fresh screens run_F"),
    "V20": ("Axis range of the span scatter (equal scale stretched the x range / clipped dots)", "FIXED", "qc_labs_qc1.py (`span` figure: square domain, range -6..6)", "fresh screens run_F"),
    "V21": ("Ragged radio wrapping on phone (browser layout of long option text)", "ACCEPTED LIMITATION (Low)", "-", "fresh screens run_F"),
    "V22": ("Inline code wraps inside an expression on phone", "ACCEPTED LIMITATION (Low): inline code wraps at hyphens", "-", "fresh screens run_F"),
    "V23": ("Blank trailing tile / capture truncated at 4800 px", "NOT A PRODUCT DEFECT: capture artefact; the harness now also records a bottom-of-page viewport screenshot of every screen", "tools/qc_final_qa.py", "`*_bottom.png` in run_F"),
    "V24": ("Duplicate question in a formative stage / preselected answer", "FIXED (lab radio has no default and a distinct label)", "qc_labs_qc3.py (`lab_state` describe op)", "test_formative_state_stage_has_no_preselected_answer"),
    "V25": ("Awkward 'P^2 = 2/1 times P (here 2P)' text", "FIXED", "qc_labs_qc1.py (`outer` proj op)", "fresh screens run_F"),
    "V26": ("Constraint controls cramped at tablet width", "FIXED (checkbox on its own row, two sliders)", "qc_form_ui.py `_lab_constraints`", "fresh tablet screens run_F"),
    "V27": ("Registered-gate lab prints vectors/matrices without naming them", "FIXED (the labs print their own vector or matrix names)", "qc_labs_qc1.py, qc_labs_qc2.py", "fresh screens run_F"),
}
STAGE = {}


def put(g, *stages):
    for s in stages:
        STAGE[s] = g


put("V01", "QC1-M5-S6", "QC2-M4-S2", "QC2-M4-S3", "QC2-M4-S4", "QC2-M5-S4", "QC2-M5-S6", "QC2-M6-S4", "QC2-M7-S1", "QC2-M7-S3", "QC3-M8-S7", "QC0-M4-S6", "QC2-M7-S2")
put("V02", "QC3-M2-S3", "QC3-M3-S2", "QC1-M1-S4", "QC1-M1-S6", "QC1-M2-S3", "QC1-M2-S6")
put("V03", "QC3-M5-S4", "QC3-M5-S6", "QC3-M7-S2", "QC3-M7-S4", "QC3-M7-S5")
put("V04", "QC3-M6-S4", "QC3-M6-S5")
put("V05", "QC0-M6-S2", "QC0-M6-S4", "QC0-M6-S6")
put("V06", "QC1-M5-S2", "QC1-M5-S4")
put("V07", "QC0-M6-S3")
put("V08", "QC1-M3-S4", "QC1-M5-S3")
put("V09", "QC1-M1-S3")
put("V10", "QC1-M3-S6")
put("V11", "QC1-M4", "QC1-M6", "QC1-M7", "QC1-M8-S8")
put("V12", "QC1-M8-S5")
put("V13", "QC2-M6-S6")
put("V16", "QC1-M2-S2")
put("V17", "QC1-M8-S6")
put("V18", "QC0-M4-S2", "QC0-M4-S3")
put("V19", "QC0-M3-S1", "QC1-M2-S1")
put("V20", "QC1-M4-S2")
put("V21", "QC2-M1-S2", "QC2-M1-S4")
put("V22", "QC2-M4-S3")
put("V23", "QC2-M6-S5", "QC3-M8-S6", "QC3-M8-S8")
put("V24", "QC3-M1-S1")
put("V25", "QC1-M6-S6")
put("V27", "QC1-M6-S4")
BY_VP = {("tablet", "QC0-M6-S6"): "V26", ("desktop", "QC0-M6-S6"): "V15", ("phone", "QC1-M1-S4"): "V02", ("tablet", "QC1-M1-S4"): "V06"}


def group_of(vp, key):
    stg = key.split("_")[1]
    mission = key.split("_")[0]
    if (vp, stg) in BY_VP:
        return BY_VP[(vp, stg)]
    if stg == "completion":
        return STAGE.get(mission, "?")
    return STAGE.get(stg, "?")


rows = []
cnt = collections.Counter()
disp_of = lambda g: G[g][1].split(" ")[0] + (" " + G[g][1].split(" ")[1] if G[g][1].startswith(("NOT", "ACCEPTED")) else "")
for k, v in sorted(orig.items()):
    if v["verdict"] != "DEFECT":
        continue
    vp, fn = k.split("/")
    g = group_of(vp, fn)
    if g == "?":
        raise SystemExit(f"unmapped {k}")
    nv = final.get(k, {}).get("verdict", "n/a")
    d_ = G[g][1]
    cnt["FIXED" if d_.startswith("FIXED") else ("ACCEPTED LIMITATION" if d_.startswith("ACCEPTED") else "NOT REPRODUCIBLE / not a product defect (capture or harness artefact)")] += 1
    rows.append((k, g, v["note"][:110].replace("\n", " ").replace("|", "/"), nv))
lines = ["# Batch 1 post-remediation defect disposition (the 70 original visual-review DEFECT verdicts)", "",
         "Source: `BATCH1_VISUAL_SCREEN_INSPECTION.md` and `final_browser_qa/run_20261121_*C/reviews_final.json` (pre-remediation baseline, final source fingerprint `d18f83c3...`). Every row is one original DEFECT-verdict tile (tile = one image tile of one screen at one viewport). Grouped causes keep the traceability: the group table gives the cause, disposition, files changed and test/evidence; the tile table maps each original tile to its group and shows the verdict of the same tile in the post-remediation run (`run_F`, individually inspected where the pixels changed; inherited from the earlier inspection only where unchanged within the stated tolerance).", "",
         "Verdicts come from AI inspectors, not human reviewers.", "", "## Disposition counts (70 original DEFECT tiles)", ""]
for d, n in sorted(cnt.items()):
    lines.append(f"* {d}: {n}")
lines += ["", "Dispositions used: FIXED = changed and re-inspected; NOT REPRODUCIBLE / NOT A PRODUCT DEFECT = capture or harness artefact; ACCEPTED LIMITATION = Low, cosmetic or browser-layout, left as is with a reason. OWNER DECISION and DEFERRED: none of the 70; the course-wide ASCII mathematical notation (not a verdict-driving item, listed under residual issues in the report) is the one OWNER DECISION.", "",
          "## Groups", "", "| Group | Cause | Disposition | Files changed | Test / evidence | Residual risk |", "|---|---|---|---|---|---|"]
for g, (c, d, f, e) in G.items():
    n = sum(1 for r in rows if r[1] == g)
    if n == 0 and g not in ("V08",):
        continue
    risk = "none known" if d.startswith("FIXED") else "Low; cosmetic or layout only"
    lines.append(f"| {g} ({n}) | {c} | {d} | {f} | {e} | {risk} |")
lines += ["", "## Tile table", "", "| # | Original tile | Group | Original inspector note (truncated) | Same tile after remediation |", "|---|---|---|---|---|"]
for i, r in enumerate(rows, 1):
    lines.append(f"| {i} | {r[0]} | {r[1]} | {r[2]} | {r[3]} |")
(out / "BATCH1_POST_REMEDIATION_DEFECT_DISPOSITION.md").write_text("\n".join(lines), encoding="utf-8")

(out / "BATCH1_POST_REMEDIATION_LEAKAGE_AUDIT.md").write_text("# Batch 1 post-remediation answer-leakage audit: all 162 gates\n\nMethod (tools/qc_leak_audit.py + manual review): every Batch 1 mission is rendered in its initial state (no answer entered, no button pressed) with Streamlit AppTest; the learner-visible text of each gate stage (teaching, lab output, display fixtures, captions, metrics, tables) is screened against the gate's own answer key (numeric atoms; verbatim key option text). The screen is a heuristic: every flagged gate and every gate with a lab was then reviewed by hand. `Screen before` is the result on the pre-remediation render, `Screen after` on the final source. FIXED = the learner-visible pre-submission text changed (lab default, worked example or fixture replaced by a different, independently verified instance). NO LEAK (reviewed) = the remaining flag is a task given, a definition, a rule statement, a trivial value or a different instance (reason given). Post-submission hints, rationale and the allowed worked-solution reveal are intentionally unchanged.\n\n" + leak_table, encoding="utf-8")
print(dict(cnt), len(rows))
