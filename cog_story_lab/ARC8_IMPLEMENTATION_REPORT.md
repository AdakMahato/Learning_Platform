# Arc 8 Implementation Report - The Time-Window Machine

**Subtitle:** state-space window memory and Legendre read-out
**Status:** READY WITH LIMITATIONS
**Artifact key:** `cc8_time_window_labbook` (schema 1, course `cognitive_computing`, arc `CC8`)
**Freeze status:** NOT frozen. No freeze guard exists or was added for this arc.

## 1. What was built
64 instructional stages (1 ungated exploratory opener + 63 structured gates) and 8 completion screens in `CC8-M1..M8`, four lab renderers, a pure engine, an independent oracle, gates with server-side keys, a versioned labbook journal (inputs stored, everything derived recomputed on load/import), and shared infrastructure `cclab_gates/journal/state/ui` (unprotected, shared by Arcs 5-8). Bounded explicit-Euler LMU-style memory (d <= 6, <= 1000 steps, dt/theta <= 0.05, stability indicator < 1). The instability diagnostic is separately bounded (dt/theta <= 0.5, <= 200 steps, halts above 1e3), flagged diagnostic-only and never stored or committable.

## 2. Batch-wide exception (approved, applied once)
Five test edits (`test_arc0/2/3/4_registry.py`, `test_arc4_components.py`: registry-diff `==` to `>=`, `== 40` to `>= 40`) and six hash-cell updates (ARC0_SHA256 entry in `test_arc1_registry.py`; ARC1 section 10 row; ARC2 section 9 row; ARC3 section 9 row; two ARC4 section 12 rows). Nothing else in Arcs 0-4 was changed; the Arc 0-4 freeze guards pass.

## 3. Shared wiring (additions only)
`course.yaml` mission list appended (LF) and its stale header comment updated once all four arcs were integrated; `visualization_registry.py` gained one import line plus four render and four completion-check entries for this arc (CRLF preserved). `concepts.py` and its loader are untouched; no sandbox entry was added.

## 4. Validation (actual results)
- `python -m pytest components/cognitive_computing/test_arc8_*.py -q -p no:cacheprovider` -> **368 passed** in about 49 s, 1 warning (SciPy/NumPy version notice, pre-existing).
- Durable wiring tests `test_arc8_registry.py` (15) and batch `test_arc5_8_course_wiring.py` (13, incl. A->B->A->B isolation across all courses) pass.
- Full Cognitive Computing suite once: **2496 passed in 536.86 s**; the log is kept at `.claude/jobs/bf52bb8c/tmp/logs/cc_full.log` (job directory; not part of the repository).
- Cross-course regression (read-only script): all missions of Machine Learning (90), Computer Networks (22 of 27 listed - five listed IDs have no file, pre-existing and unchanged), Computer Architecture (99), Theory of Computation (112), Compiler Construction (117) load with every component registered; 30 representative missions render; every course shell and the hub render; concept registries validate.
- Browser (Chrome, scratch origin localhost:8503, real localStorage backend; QA checkpoint after the first report): Arc 8 launch re-diagnosed - the earlier 'did not open' was an automation fault (the Start button was clicked while its Arc 8 expander was collapsed); with the section expanded CC8-M1 opens at Stage 1 of 9. Verified in the real browser: Arc 8 opener (slider changes window; Next unlocks), a partial and an invalid Choose-theta submission (feedback does not reveal the value, Next blocked) then the valid one, reload persistence of the passed gate, all four M8 capstones (seeded scratch evidence from the labbook builder: commit accepted, stage reached, summary shown; Arc 8 also refused a commit with missing 'Trade-offs' evidence), Arc 8 export identifiers (CC8 / cc8_time_window_labbook / schema 1, no diagnostic states), import preview, Cancel (storage unchanged) and Confirm (storage updated to 61 gates after the fix below), the Arc 8 diagnostic sandbox (flagged, storage unchanged), Arc 5 opener interaction, Arc 6 hand-set-diagnostic labelling, Arc 7 opener. NOT verified in a real browser: gate flows beyond those listed for Arcs 5-7, a downloaded export file's bytes, narrower-viewport layout, other browsers.
- Defect found and fixed (shared `cclab_ui.py`): confirming an import called st.rerun() immediately after the localStorage write, so the write was dropped (import looked applied, reverted on reload). A 1.0 s flush delay before the rerun fixed it (verified in Chrome); regression test `test_confirming_an_import_gives_the_browser_storage_write_time_to_flush_before_the_rerun`. Arcs 1-4 use their own protected panels and were not checked for the same pattern.
- After the fix: full Cognitive Computing suite re-run once: **2497 passed in 521.36 s** (log copied outside the repository: `D:\Streamlit\test-artifacts\cc_full_arcs5_8_rerun_20261025.log`; first run: `cc_full_arcs5_8_20261025.log`).
- After the 2026-10-26 QA follow-up changes: full suite **2503 passed, 1 warning in 507.91 s**, exit 0 (log: `D:\Streamlit\test-artifacts\cc_full_postfix_20261026.log`); Arc 4 limited-freeze guard passes.
- QA follow-up (Arc 8 only): long chart titles are now wrapped at 42 characters with a matching top margin (`cc8_figures._layout`), because a title was clipped at about 400 px. Real-browser (same-origin iframe, inner widths 397 and 765 px, not device emulation): no horizontal overflow, the CC8-M1 opener title fully visible, and the CC8-M6-S1 dimension slider moved the reconstruction window error from 0.4919 (d = 1) to 0.0574 (d = 6), equal to the engine. Tests added in `test_arc8_components.py`.

## 5. Decisions, simplifications, limitations
Open ambiguity (design gives no diagnostic bounds): alternatives were (A) relaxed cap 0.5 / 200 steps / halt at 1e3 [implemented, single policy block in cc8_scenarios], (B) a fixed menu of three unsafe ratios, (C) cap 1.0 with 1000 steps and overflow clamping. Recommendation A. Also: error is not monotone in d at a fixed Euler step (best d for the tuning signal is 5, not 6); this is taught, not hidden.
Fidelity: educational deterministic simulations, not research-grade or biological/hardware claims. Gate-count convention: only M1-S1 is ungated; "ungraded" design stages are recorded-prediction gates. Persistence is browser-local. Headless tests use an in-memory stand-in; in real Chrome on a scratch origin (scratch-seeded, not hand-played) the import-confirm write survived a reload and the capstone refusal naming the missing evidence was observed.

## 6. Proposed file scope and hashes (proposed - not an active freeze guard)
Recorded for a future, separately approved freeze; this report's own hash is excluded.

| File | SHA-256 |
|---|---|
| `components/cognitive_computing/cc8_basis_lab.py` | `23995568f7a2fe3422b2c83477dc4e13b7f38e85f81e3abac2b574a4316e43a4` |
| `components/cognitive_computing/cc8_figures.py` | `0230532ef9d8ebf4797b38d2a7a05e225a6e6850a9a58f61233c33991ec1bb87` |
| `components/cognitive_computing/cc8_gates.py` | `e960b6fc7b5641f306ba6c12766c90ca80ade90d0e9379910bce3836ccfc5621` |
| `components/cognitive_computing/cc8_journal.py` | `eee6d2a5dc5353ba8ad7451d2cf25cbe214388b6b1e8087d1713180f81bb4b58` |
| `components/cognitive_computing/cc8_model.py` | `f5737ec848d66d9605b545e6482be848cfdb75f9d81890e2789e8c337a193006` |
| `components/cognitive_computing/cc8_reference.py` | `de2c7f824ba885958acc379ec96dbe62ddd5e6934a85ee0a03cc2fb539b836db` |
| `components/cognitive_computing/cc8_replay_lab.py` | `8a15de0b1760dfdd4b746727ef09c8257d8cac681fdd9613e39d0f673d9ed15f` |
| `components/cognitive_computing/cc8_scenarios.py` | `9e422f0cd3fe6adf08e8996b586c611718eea798f4c4f8f4d111537d593d51b2` |
| `components/cognitive_computing/cc8_state.py` | `57865d3ee5319f9e6c89bc24a464783d51ff00e661f48f808f29ba8e8e76249f` |
| `components/cognitive_computing/cc8_stress_lab.py` | `593cb2b91432e66b4bfcff2f3a4b9680ae8ecca25408decd7e6d4a86393a7569` |
| `components/cognitive_computing/cc8_ui.py` | `104bfa05651d99e7f2fb1a018a24bc84a67332346165f737ce69da4cc1bb4283` |
| `components/cognitive_computing/cc8_window_lab.py` | `32f55e07c02e99f4aa3bb69f21ae1dfc16c9360fb59de97dd4fc7a84d1a5b51c` |
| `components/cognitive_computing/test_arc8_artifact.py` | `59691fc6706b737792491e1f2afd474f40d03fbed002348ddce9b320f82597c1` |
| `components/cognitive_computing/test_arc8_components.py` | `0865ec651b596642e68a7fbb8035269d1830e9f72e942047af25b70d26a57fe0` |
| `components/cognitive_computing/test_arc8_models.py` | `c1e12d02402e0ae88545e61c090f9897f6c4ae0a9d07d79667ebdf79210a2254` |
| `components/cognitive_computing/test_arc8_reference.py` | `a5d67839e6e6812255c8559ed8ba403c2d04dc951355243f20d9311b9e40a9eb` |
| `components/cognitive_computing/test_arc8_registry.py` | `be41adf7ee091813605416284138f767a51e3fcf7b70f3641bc9efd1d7d75902` |
| `components/cognitive_computing/test_arc8_support.py` | `8928284225a904d893cda778d0ea16e15cb94f8b86a49045ad1836d2f5dfc613` |
| `courses/cognitive_computing/missions/CC8-M1.yaml` | `65456be6eedbc505336e0345ca5e3c772dea9e73e6337071aa02d3baeb5f0c70` |
| `courses/cognitive_computing/missions/CC8-M2.yaml` | `20bf452db002e6a241be389b87b4af3046fd43136f4938e133c6d183dfd9bdc4` |
| `courses/cognitive_computing/missions/CC8-M3.yaml` | `b7c58ccad8f829859c08af36e36eb4ee96527d553c4715ee6729b84c51bb66df` |
| `courses/cognitive_computing/missions/CC8-M4.yaml` | `bbde34221f7ebe49807a4be9b7ac70bc40b38cd77099bcb9b16e406a2d5607c4` |
| `courses/cognitive_computing/missions/CC8-M5.yaml` | `44bbc8c38f977b81bcaa2e7058f0638b0749965abbfd3aef0980e2f6655fb727` |
| `courses/cognitive_computing/missions/CC8-M6.yaml` | `11263038f898267540fdf81102cf932bab76567e34340fd558c14577f2a88593` |
| `courses/cognitive_computing/missions/CC8-M7.yaml` | `0113bb15196ee1e0f8a5c364a6e08b531fb9db562c08b9e7781fd01d57b4461f` |
| `courses/cognitive_computing/missions/CC8-M8.yaml` | `5d9645fa8e5c50ba6d4c5c23ade3a040282d75f53a0cbef5d821ba4a37857f56` |

### Addendum 1 (2026-10-28) - G2 Legendre Memory Unit lab in CC8-M7
`CC8-M7.yaml` gained `CC8-M7-B1` "Remember the Input from Ten Steps Ago" (`ccbench_nengo_lab`, view `lmu`, gate `lmu_judge`, `added_in: lab-bench`) before the completion screen; CC8-M7 now has 10 stages (8 original + 1 added + completion). A real NengoDL LMU (`labs/nengodl/lmu_delay_memory.py`) is trained on a delayed-recall task, candidates (order, memory horizon theta) are compared on validation error against a memoryless baseline, and the test error is shown after the gate passes. Original stage ids, gates and keys are unchanged; `test_arc8_registry` and `test_arc8_components` filter the `added_in` stages and play the mission through the lab-bench support. A learner who finished CC8-M7 earlier resumes at the new stage with a notice and is not credited. Arc 8 remains not frozen; no hash was recomputed. See `ARC6_8_NENGODL_G2_G4_BATCH_REPORT.md`.
