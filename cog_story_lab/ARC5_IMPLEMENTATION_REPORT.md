# Arc 5 Implementation Report - Follow the Error Trail

**Subtitle:** gradient descent and backpropagation
**Status:** READY WITH LIMITATIONS
**Artifact key:** `cc5_error_trail_labbook` (schema 1, course `cognitive_computing`, arc `CC5`)
**Freeze status:** NOT frozen. No freeze guard exists or was added for this arc.

## 1. What was built
64 instructional stages (1 ungated exploratory opener + 63 structured gates) and 8 completion screens in `CC5-M1..M8`, four lab renderers, a pure engine, an independent oracle, gates with server-side keys, a versioned labbook journal (inputs stored, everything derived recomputed on load/import), and shared infrastructure `cclab_gates/journal/state/ui` (unprotected, shared by Arcs 5-8). The error-vs-parameter tracer, chain-rule ledger, gradient trail and capstone repair are computed by a pure NumPy engine checked against a plain-loop oracle and finite differences.

## 2. Batch-wide exception (approved, applied once)
Five test edits (`test_arc0/2/3/4_registry.py`, `test_arc4_components.py`: registry-diff `==` to `>=`, `== 40` to `>= 40`) and six hash-cell updates (ARC0_SHA256 entry in `test_arc1_registry.py`; ARC1 section 10 row; ARC2 section 9 row; ARC3 section 9 row; two ARC4 section 12 rows). Nothing else in Arcs 0-4 was changed; the Arc 0-4 freeze guards pass.

## 3. Shared wiring (additions only)
`course.yaml` mission list appended (LF) and its stale header comment updated once all four arcs were integrated; `visualization_registry.py` gained one import line plus four render and four completion-check entries for this arc (CRLF preserved). `concepts.py` and its loader are untouched; no sandbox entry was added.

## 4. Validation (actual results)
- `python -m pytest components/cognitive_computing/test_arc5_*.py -q -p no:cacheprovider` -> **370 passed** in about 84 s, 1 warning (SciPy/NumPy version notice, pre-existing).
- Durable wiring tests `test_arc5_registry.py` (15) and batch `test_arc5_8_course_wiring.py` (13, incl. A->B->A->B isolation across all courses) pass.
- Full Cognitive Computing suite once: **2496 passed in 536.86 s**; the log is kept at `.claude/jobs/bf52bb8c/tmp/logs/cc_full.log` (job directory; not part of the repository).
- Cross-course regression (read-only script): all missions of Machine Learning (90), Computer Networks (22 of 27 listed - five listed IDs have no file, pre-existing and unchanged), Computer Architecture (99), Theory of Computation (112), Compiler Construction (117) load with every component registered; 30 representative missions render; every course shell and the hub render; concept registries validate.
- Browser (Chrome, scratch origin localhost:8503, real localStorage backend; QA checkpoint after the first report): Arc 8 launch re-diagnosed - the earlier 'did not open' was an automation fault (the Start button was clicked while its Arc 8 expander was collapsed); with the section expanded CC8-M1 opens at Stage 1 of 9. Verified in the real browser: Arc 8 opener (slider changes window; Next unlocks), a partial and an invalid Choose-theta submission (feedback does not reveal the value, Next blocked) then the valid one, reload persistence of the passed gate, all four M8 capstones (seeded scratch evidence from the labbook builder: commit accepted, stage reached, summary shown; Arc 8 also refused a commit with missing 'Trade-offs' evidence), Arc 8 export identifiers (CC8 / cc8_time_window_labbook / schema 1, no diagnostic states), import preview, Cancel (storage unchanged) and Confirm (storage updated to 61 gates after the fix below), the Arc 8 diagnostic sandbox (flagged, storage unchanged), Arc 5 opener interaction, Arc 6 hand-set-diagnostic labelling, Arc 7 opener. NOT verified in a real browser: gate flows beyond those listed for Arcs 5-7, a downloaded export file's bytes, narrower-viewport layout, other browsers.
- Defect found and fixed (shared `cclab_ui.py`): confirming an import called st.rerun() immediately after the localStorage write, so the write was dropped (import looked applied, reverted on reload). A 1.0 s flush delay before the rerun fixed it (verified in Chrome); regression test `test_confirming_an_import_gives_the_browser_storage_write_time_to_flush_before_the_rerun`. Arcs 1-4 use their own protected panels and were not checked for the same pattern.
- After the fix: full Cognitive Computing suite re-run once: **2497 passed in 521.36 s** (log copied outside the repository: `D:\Streamlit\test-artifacts\cc_full_arcs5_8_rerun_20261025.log`; first run: `cc_full_arcs5_8_20261025.log`).
- After the 2026-10-26 QA follow-up changes: full suite **2503 passed, 1 warning in 507.91 s**, exit 0 (log: `D:\Streamlit\test-artifacts\cc_full_postfix_20261026.log`); Arc 4 limited-freeze guard passes.

## 5. Decisions, simplifications, limitations

Fidelity: educational deterministic simulations, not research-grade or biological/hardware claims. Gate-count convention: only M1-S1 is ungated; "ungraded" design stages are recorded-prediction gates. Persistence is browser-local. Headless tests use an in-memory stand-in; in real Chrome on a scratch origin (scratch-seeded, not hand-played) the import-confirm write survived a reload for this arc, and the commit-refusal path was observed.

## 6. Proposed file scope and hashes (proposed - not an active freeze guard)
Recorded for a future, separately approved freeze; this report's own hash is excluded.

| File | SHA-256 |
|---|---|
| `components/cognitive_computing/cc5_chain_lab.py` | `a7077c64610182a238042ab77d4b2b6251cf336c80c375eb000c3300bd23aee6` |
| `components/cognitive_computing/cc5_error_lab.py` | `cb880e22d60f12421bc5558d00ac72a40f323849281c5c9dd5fd8d0c737c346b` |
| `components/cognitive_computing/cc5_figures.py` | `0456d86147b636dd622d8dd4de03b08bbeaab7a73bf20570bdb59998411c6baa` |
| `components/cognitive_computing/cc5_gates.py` | `14a3b857dbd717a136fe79e16d42ac03fdeb56930e36310c909a5e015e2ee259` |
| `components/cognitive_computing/cc5_journal.py` | `3da124dd598e47c11e6d6e0c5f4c03d0595363a227f1ee6ee4c110093f028192` |
| `components/cognitive_computing/cc5_model.py` | `93d6234275059c6d1465c4f31f7f681a3024db872fb1c54b196b6949070d99e3` |
| `components/cognitive_computing/cc5_reference.py` | `f14193d79618b4ac2f9d3d1d8679e7492e974158b409abcb56dfbd63e4c9244d` |
| `components/cognitive_computing/cc5_repair_lab.py` | `8f39a13dc4f4463f99b67232ebc8ad1f6729259566f046452e20275257702b47` |
| `components/cognitive_computing/cc5_scenarios.py` | `13ce48e74736c9fd5ab6c527896c937ab3ed4ba2dfd520a6c1c858e95ef956b7` |
| `components/cognitive_computing/cc5_state.py` | `0ecdb4a0c52d0af31db2bdab3b18381d3b589514b7e4ac556ba22a60667f5f8c` |
| `components/cognitive_computing/cc5_trail_lab.py` | `c25e8cf5601f449506f1183b4eedde8552f780146e192dd02f617074fd8e4c52` |
| `components/cognitive_computing/cc5_ui.py` | `26541673fc0c3f48c7e4c767a980f42c747f45b891b19024346476c68b291594` |
| `components/cognitive_computing/test_arc5_8_course_wiring.py` | `4060284760019d0209383df030a398ab6c4e552463d32cac053d7d0a50cce987` |
| `components/cognitive_computing/test_arc5_artifact.py` | `7588b1c16fbce4c65656f8c4f3c400935a339e607a9f6b7122c851abc1bdf021` |
| `components/cognitive_computing/test_arc5_components.py` | `0145068e6834e799022d73656dedefc866362ab63a113cf9f8622c7d8871ca23` |
| `components/cognitive_computing/test_arc5_models.py` | `5a2abe1153b687f5a45c7c0bdcd8611bf8ef23d3703c2e96dffd975f9c4cf3df` |
| `components/cognitive_computing/test_arc5_reference.py` | `b845d40232bfba241d6018d43c5aeb6ac5dfc1d466a198917c13827446349d1b` |
| `components/cognitive_computing/test_arc5_registry.py` | `8b89de51a0ea2df3f51235cc61f860c77b2a9aa3959225ab6f26bf24977eb459` |
| `components/cognitive_computing/test_arc5_support.py` | `e3edbb62e4ca9a698e4fd7747a4d1a9bf72f680dbb073f94523228f5349ed2c0` |
| `courses/cognitive_computing/missions/CC5-M1.yaml` | `9abbd37bf4e90602958a32f572dccfab5f8b6fdad73d18cf823e9e165cd747d2` |
| `courses/cognitive_computing/missions/CC5-M2.yaml` | `7305a3fd311665672610a226da97d5eea24c0e4227b7f4879c92da49a67931e8` |
| `courses/cognitive_computing/missions/CC5-M3.yaml` | `a8c35bbe883307184eac1720addcd63d96a6523ad287e445ba2318cca8fe400d` |
| `courses/cognitive_computing/missions/CC5-M4.yaml` | `f435b4b4d49d25f5cf3a0efb66acf78a3e18f64d103e8361a83deb706bebdf5f` |
| `courses/cognitive_computing/missions/CC5-M5.yaml` | `4b2e43f9d2c00b376cba9da2c1a2795a62936c0bb35600c04b8e389c05e9c9df` |
| `courses/cognitive_computing/missions/CC5-M6.yaml` | `7cce533efcdc9fdb98217f00adb259fc7121653935af13a064b4428dbcbc476b` |
| `courses/cognitive_computing/missions/CC5-M7.yaml` | `f0a2732d78de8cdad555d13e08082cc0132e5602d41d36ba0b3e52af283c0b6b` |
| `courses/cognitive_computing/missions/CC5-M8.yaml` | `93aceaba0efe9661b3ac87d6b2931d15c6820649f4d3ffb79320f28ac5091e83` |


## 7. Addendum 2026-10-27 - lab-bench stage added to CC5-M7 (post-report extension)
Authorised by the owner (syllabus-gap closure, decisions O1-O3, O7). **Nothing in sections 1-6 was edited; this addendum records an additive change made after the report.**

* **What changed.** `CC5-M7.yaml` gained one stage, `CC5-M7-B1` "Cut the Weights" (`component: ccbench_prune_lab`, `added_in: lab-bench`), inserted before the completion screen. CC5-M7 now has 10 stages (8 original + 1 added + completion). The 8 original designed stages, their ids (`CC5-M7-S1..S8`), their gates and every Arc 5 gate key are unchanged; the new stage uses its own artifact `cc_lab_bench_labbook` and its own gate set (`ccbench_*`), not this arc's labbook.
* **Counts that changed in this arc's tests.** `test_arc5_registry.py` and `test_arc5_components.py` now assert the original shape (9 stages including completion, 64 designed stages, 63 gates) over the stages **without** `added_in`, plus a new test pinning the one declared addition. `test_arc5_8_course_wiring.py` gained the bench component key and import-line rule. No assertion was weakened for the original stages.
* **Progress of existing learners.** Mission completion is index-based, so a saved finished CC5-M7 would have silently reverted. A data-driven migration (`core/stage_layout.py`, `core/progress_schema.remap_payload`) re-expresses saved progress by stage identity; a learner who had finished CC5-M7 keeps stages S1-S8 complete, is **not** credited with the new stage, resumes at it, and sees a notice that new required lab stages were added. The mission counts as complete again once the stage is done.
* **Section 6 hash table.** The table in section 6 was "proposed - not an active freeze guard" and records the files as of the original report. `CC5-M7.yaml`, `test_arc5_registry.py`, `test_arc5_components.py` and (for the wiring) other files changed after it, so those rows are **superseded** by this addendum. No hash was recomputed and Arc 5 is still **not frozen**.

### Addendum 2 (2026-10-28) - two further lab-bench stages in CC5-M7
`CC5-M7.yaml` gained `CC5-M7-B2` "Round the Weights" (`ccbench_quant_lab`, quantization) and `CC5-M7-B3` "Extract the Rules" (`ccbench_extract_lab`, knowledge extraction from a model), both `added_in: lab-bench`, after `CC5-M7-B1`. CC5-M7 now has 12 stages (8 original + 3 added + completion). The original stage ids, gates and keys are unchanged; the new stages use the lab-bench artifact and gate set. Tests: `test_arc5_registry.ADDED` now lists the three ids; the original-shape assertions still run over the stages without `added_in`. A learner with progress saved before these stages keeps their earlier stages and must complete the added ones (see `ARC5_8_B2_BATCH_REPORT.md`). Arc 5 remains not frozen; no hash was recomputed.

### Addendum 3 (2026-10-28) - G3 semantic-pointer optimisation lab in CC5-M6
`CC5-M6.yaml` gained `CC5-M6-B1` "Optimise a Semantic-Pointer Memory" (`ccbench_nengo_lab`, view `spa`, gate `spa_judge`, `added_in: lab-bench`) before the completion screen. CC5-M6 now has 10 stages (8 original + 1 added + completion). A real Nengo/NengoDL role-filler retrieval network (`labs/nengodl/spa_retrieval.py`, `CircularConvolution` with `nengo.spa.Vocabulary`) is trained in the optional Python 3.10 environment; the app validates the learner's result file, recomputes every score and asks only validation questions; the held-out test result is shown after the gate passes. Original stage ids, gates and keys are unchanged. `test_arc5_registry.ADDED` lists `CC5-M6-B1`. A learner who finished CC5-M6 earlier keeps S1-S8, is not credited with the new stage and resumes at it with a notice. Arc 5 remains not frozen; no hash was recomputed. See `ARC6_8_NENGODL_G2_G4_BATCH_REPORT.md`.
