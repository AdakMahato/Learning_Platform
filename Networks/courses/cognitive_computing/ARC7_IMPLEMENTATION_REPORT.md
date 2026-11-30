# Arc 7 Implementation Report - Every Spike Tells a Story

**Subtitle:** leaky integrate-and-fire neurons and spike codes
**Status:** READY WITH LIMITATIONS
**Artifact key:** `cc7_spike_signal_labbook` (schema 1, course `cognitive_computing`, arc `CC7`)
**Freeze status:** NOT frozen. No freeze guard exists or was added for this arc.

## 1. What was built
64 instructional stages (1 ungated exploratory opener + 63 structured gates) and 8 completion screens in `CC7-M1..M8`, four lab renderers, a pure engine, an independent oracle, gates with server-side keys, a versioned labbook journal (inputs stored, everything derived recomputed on load/import), and shared infrastructure `cclab_gates/journal/state/ui` (unprotected, shared by Arcs 5-8). The LIF state machine runs in exact decimal (Fraction) arithmetic so threshold ties are decided as on paper; refractory convention: hold at reset, input ignored, counter falls 1 per step; rates are spikes per step over an inclusive window.

## 2. Batch-wide exception (approved, applied once)
Five test edits (`test_arc0/2/3/4_registry.py`, `test_arc4_components.py`: registry-diff `==` to `>=`, `== 40` to `>= 40`) and six hash-cell updates (ARC0_SHA256 entry in `test_arc1_registry.py`; ARC1 section 10 row; ARC2 section 9 row; ARC3 section 9 row; two ARC4 section 12 rows). Nothing else in Arcs 0-4 was changed; the Arc 0-4 freeze guards pass.

## 3. Shared wiring (additions only)
`course.yaml` mission list appended (LF) and its stale header comment updated once all four arcs were integrated; `visualization_registry.py` gained one import line plus four render and four completion-check entries for this arc (CRLF preserved). `concepts.py` and its loader are untouched; no sandbox entry was added.

## 4. Validation (actual results)
- `python -m pytest components/cognitive_computing/test_arc7_*.py -q -p no:cacheprovider` -> **403 passed** in about 98 s, 1 warning (SciPy/NumPy version notice, pre-existing).
- Durable wiring tests `test_arc7_registry.py` (15) and batch `test_arc5_8_course_wiring.py` (13, incl. A->B->A->B isolation across all courses) pass.
- Full Cognitive Computing suite once: **2496 passed in 536.86 s**; the log is kept at `.claude/jobs/bf52bb8c/tmp/logs/cc_full.log` (job directory; not part of the repository).
- Cross-course regression (read-only script): all missions of Machine Learning (90), Computer Networks (22 of 27 listed - five listed IDs have no file, pre-existing and unchanged), Computer Architecture (99), Theory of Computation (112), Compiler Construction (117) load with every component registered; 30 representative missions render; every course shell and the hub render; concept registries validate.
- Browser (Chrome, scratch origin localhost:8503, real localStorage backend; QA checkpoint after the first report): Arc 8 launch re-diagnosed - the earlier 'did not open' was an automation fault (the Start button was clicked while its Arc 8 expander was collapsed); with the section expanded CC8-M1 opens at Stage 1 of 9. Verified in the real browser: Arc 8 opener (slider changes window; Next unlocks), a partial and an invalid Choose-theta submission (feedback does not reveal the value, Next blocked) then the valid one, reload persistence of the passed gate, all four M8 capstones (seeded scratch evidence from the labbook builder: commit accepted, stage reached, summary shown; Arc 8 also refused a commit with missing 'Trade-offs' evidence), Arc 8 export identifiers (CC8 / cc8_time_window_labbook / schema 1, no diagnostic states), import preview, Cancel (storage unchanged) and Confirm (storage updated to 61 gates after the fix below), the Arc 8 diagnostic sandbox (flagged, storage unchanged), Arc 5 opener interaction, Arc 6 hand-set-diagnostic labelling, Arc 7 opener. NOT verified in a real browser: gate flows beyond those listed for Arcs 5-7, a downloaded export file's bytes, narrower-viewport layout, other browsers.
- Defect found and fixed (shared `cclab_ui.py`): confirming an import called st.rerun() immediately after the localStorage write, so the write was dropped (import looked applied, reverted on reload). A 1.0 s flush delay before the rerun fixed it (verified in Chrome); regression test `test_confirming_an_import_gives_the_browser_storage_write_time_to_flush_before_the_rerun`. Arcs 1-4 use their own protected panels and were not checked for the same pattern.
- After the fix: full Cognitive Computing suite re-run once: **2497 passed in 521.36 s** (log copied outside the repository: `D:\Streamlit\test-artifacts\cc_full_arcs5_8_rerun_20261025.log`; first run: `cc_full_arcs5_8_20261025.log`).
- After the 2026-10-26 QA follow-up changes: full suite **2503 passed, 1 warning in 507.91 s**, exit 0 (log: `D:\Streamlit\test-artifacts\cc_full_postfix_20261026.log`); Arc 4 limited-freeze guard passes.

## 5. Decisions, simplifications, limitations
Finding: the oracle (exact rationals) disagreed with a first float implementation on a decimal tie (0.1 x 4 vs threshold 0.4); a 1e-12 tolerance was tried and rejected (it fires falsely when the settling level equals the threshold), so the engine itself now uses exact decimal arithmetic.
Fidelity: educational deterministic simulations, not research-grade or biological/hardware claims. Gate-count convention: only M1-S1 is ungated; "ungraded" design stages are recorded-prediction gates. Persistence is browser-local. Headless tests use an in-memory stand-in; in real Chrome on a scratch origin (scratch-seeded, not hand-played) export/import preview, cancel, wrong-arc rejection and confirm were driven and the confirmed write survived a reload.

## 6. Proposed file scope and hashes (proposed - not an active freeze guard)
Recorded for a future, separately approved freeze; this report's own hash is excluded.

| File | SHA-256 |
|---|---|
| `components/cognitive_computing/cc7_code_lab.py` | `d666e12fcb5abc7fb2d639163e6284ae46fba1a0b06aabff7567804e9ef2e91b` |
| `components/cognitive_computing/cc7_decode_lab.py` | `1fd0bb4406b035c9e5a21fcfa7e3a1966e8b516dd20f34bc47f3671a507480a2` |
| `components/cognitive_computing/cc7_event_lab.py` | `f97c31f0d29ae8b93de161822b68fd0f86056ebf172b5d77e6f1cee6ce1573a2` |
| `components/cognitive_computing/cc7_figures.py` | `f96c318cc3e5b5f05220accd112243cf1b56e8a497910d2eda859da173040df2` |
| `components/cognitive_computing/cc7_gates.py` | `07b06acfa1e66c0a3459a3774ac14e8aa56fd20500d4c8be15fde597de3d69fc` |
| `components/cognitive_computing/cc7_journal.py` | `d4d391d1ec4014916b13ba9a7525958b74a30e43106817e6c1b55bee2b95a7f0` |
| `components/cognitive_computing/cc7_membrane_lab.py` | `a2f27344faa518cdb3ca5f33a26f00a4db92aed33e64be14f059a6d1ba4e8479` |
| `components/cognitive_computing/cc7_model.py` | `afbee2da66b5b82a39a47422765f5cfb0805286793b0efcb772a74619ed79d52` |
| `components/cognitive_computing/cc7_reference.py` | `7d6c53b715f9e99ec6637064db502e88f9a5a52b4e9955e65075c77cabe5d369` |
| `components/cognitive_computing/cc7_scenarios.py` | `f5fae415866d66905074c672fa8055ae7ef2f7ca3b703b38cfa56a7f9e7c6152` |
| `components/cognitive_computing/cc7_state.py` | `4f78a5bf636f4a95e4ad35412015ce5e34bc3aed59bbb138b73cbe8586649840` |
| `components/cognitive_computing/cc7_ui.py` | `35227a512b566dc2e481a23c7d1d1313632f381a6576e1b65c267e6e70c4b671` |
| `components/cognitive_computing/test_arc7_artifact.py` | `1df266c05a154e64750410a0833b2993f7555c0656d600cc97e9ee55b25ccf19` |
| `components/cognitive_computing/test_arc7_components.py` | `4ff90e51f1eca293100191ecfc8a63ec9ca6dbc7bcb96fd89eea7c6193eab4dd` |
| `components/cognitive_computing/test_arc7_models.py` | `b77cfeda6c71c6b2d4ea064eddbd836555e3f057ed8c65453d94eebead4a3f2c` |
| `components/cognitive_computing/test_arc7_reference.py` | `a016f11c020e7677178007989bca05e35c8fa636f03372bf652bb5ff8625a8dc` |
| `components/cognitive_computing/test_arc7_registry.py` | `44c591ccc4ae22f3f5dcc6ddf110f222360a783c0431449b2a20c12cacbc439d` |
| `components/cognitive_computing/test_arc7_support.py` | `18d30c29c0d99844f4a7f62867b5a3ced4e9819abc48af680ac66ace9a9e666b` |
| `courses/cognitive_computing/missions/CC7-M1.yaml` | `9b3ccc60623f45429a3c78af4fce856802fc254018a6f0826e418a8dfc544764` |
| `courses/cognitive_computing/missions/CC7-M2.yaml` | `e5a0f6d0d19c33479cd2efc2c92e0d25a91faef5c7e1af0a9f496b729935814b` |
| `courses/cognitive_computing/missions/CC7-M3.yaml` | `dc1677d325ae9e13fcd408b2b6d8e8c09f695ef4bd76ea9b333efd35046f14ec` |
| `courses/cognitive_computing/missions/CC7-M4.yaml` | `bbbb432332743482d711373cd0f65c3c61eb78e6ac937e3028d6a65231b34e00` |
| `courses/cognitive_computing/missions/CC7-M5.yaml` | `5d2a8a67a7333abbcb2caa246ee90cc79113032e3874c05fce76add5c09078c4` |
| `courses/cognitive_computing/missions/CC7-M6.yaml` | `0e8947258f174ff97110f4f2e530b6df281f45054976f1fab0a512b6eb41c5c1` |
| `courses/cognitive_computing/missions/CC7-M7.yaml` | `0a5c2a6ff9d605c715b7ff7586db9e9b48a1341b28ac57c4a536f374c9cf8bb1` |
| `courses/cognitive_computing/missions/CC7-M8.yaml` | `0c2c36719f5fd91219706cc9828d45d4ef78e612fe3f04ad34e0c1498cc467f4` |


## 7. Addendum 2026-10-28 - lab-bench stage added to CC7-M6 (post-report extension)
Authorised by the owner (syllabus-gap closure, decisions O1-O3, O7, O8). **Nothing in sections 1-6 was edited.**

* **What changed.** `CC7-M6.yaml` gained one stage, `CC7-M6-B1` "What Does a Spike Cost?" (`component: ccbench_energy_lab`, `added_in: lab-bench`), before the completion screen: a labelled *estimated normalized energy units* proxy (1.0 / 0.25 / 0.3 EU), not joules and not measured energy. CC7-M6 now has 10 stages (8 original + 1 added + completion). The original stage ids `CC7-M6-S1..S8`, their gates and every Arc 7 key are unchanged.
* **Tests.** `test_arc7_registry.py` gained `_original`, `ADDED` and a test pinning the one declared addition; its original-shape assertions (9 stages including completion, 64 designed stages, 63 gates) now run over the stages without `added_in`. `test_arc7_components.py` applies the same filter and plays the whole mission through the real engine, solving the added stage with the lab-bench support.
* **Progress of existing learners.** As described in the Arc 5 addendum: finished CC7-M6 learners keep their eight stages, are not credited with the new stage, resume at it and see a notice.
* **Section 6 hash table.** Proposed, not an active guard, and superseded for `CC7-M6.yaml`, `test_arc7_registry.py` and `test_arc7_components.py`. No hash recomputed; Arc 7 remains **not frozen**.

### Addendum 3 (2026-10-28) - two lab-bench stages in CC7-M7 (CLO3 spiking-network lab)
`CC7-M7.yaml` gained `CC7-M7-B1` "Encode the Pulses" and `CC7-M7-B2` "Train and Judge the Spiking Classifier" (`ccbench_snn_lab`, `added_in: lab-bench`) before the completion screen; CC7-M7 now has 11 stages (8 original + 2 added + completion). The original stage ids, gates and keys are unchanged. B2 trains a small spiking network in NengoDL in the separate optional environment (`labs/nengodl/`) and judges a result the learner pastes or uploads (or the maintainer's reference result, analysis-only); the Streamlit app never imports NengoDL or TensorFlow. `test_arc7_registry.ADDED` lists the two ids; the original-shape assertions still run over the stages without `added_in`. Learners with earlier CC7-M7 progress keep their eight stages and must complete the two added ones. Details: `ARC7_CLO3_SNN_LAB_REPORT.md`. Arc 7 remains not frozen; no hash was recomputed.

### Addendum (2026-10-28) - G1 validation-guided tuning stage in CC7-M7
`CC7-M7.yaml` gained `CC7-M7-B3` "Tune Before You Test" (`ccbench_nengo_lab`, view `tune`, gate `snn_tune`, `added_in: lab-bench`) after `CC7-M7-B2`; CC7-M7 now has 12 stages (8 original + 3 added + completion). Three spiking-network designs are trained in NengoDL, chosen on separate validation cases by a stated rule and tie-break, and the chosen one is scored once on the untouched test cases (separate schema `ccbench.snntune.v1`; `ccbench.snn.v1` is unchanged). The check formerly named "Spiking classifier (NengoDL)" is now "Spiking classifier and tuning (NengoDL G1)" and is awarded only when `snn_tune` has also passed. `test_arc7_registry.ADDED` lists the three ids. Arc 7 remains not frozen; no hash was recomputed. See `ARC6_8_NENGODL_G2_G4_BATCH_REPORT.md`.
