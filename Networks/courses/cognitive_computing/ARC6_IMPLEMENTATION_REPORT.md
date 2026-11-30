# Arc 6 Implementation Report - Don't Drop the Thread

**Subtitle:** BPTT and gated sequence memory
**Status:** READY WITH LIMITATIONS
**Artifact key:** `cc6_sequence_memory_labbook` (schema 1, course `cognitive_computing`, arc `CC6`)
**Freeze status:** NOT frozen. No freeze guard exists or was added for this arc.

## 1. What was built
64 instructional stages (1 ungated exploratory opener + 63 structured gates) and 8 completion screens in `CC6-M1..M8`, four lab renderers, a pure engine, an independent oracle, gates with server-side keys, a versioned labbook journal (inputs stored, everything derived recomputed on load/import), and shared infrastructure `cclab_gates/journal/state/ui` (unprotected, shared by Arcs 5-8). Only the Elman cell is trained (BPTT with optional truncation and clipping); the LSTM and GRU traces are hand-set controlled diagnostics, labelled as such everywhere.

## 2. Batch-wide exception (approved, applied once)
Five test edits (`test_arc0/2/3/4_registry.py`, `test_arc4_components.py`: registry-diff `==` to `>=`, `== 40` to `>= 40`) and six hash-cell updates (ARC0_SHA256 entry in `test_arc1_registry.py`; ARC1 section 10 row; ARC2 section 9 row; ARC3 section 9 row; two ARC4 section 12 rows). Nothing else in Arcs 0-4 was changed; the Arc 0-4 freeze guards pass.

## 3. Shared wiring (additions only)
`course.yaml` mission list appended (LF) and its stale header comment updated once all four arcs were integrated; `visualization_registry.py` gained one import line plus four render and four completion-check entries for this arc (CRLF preserved). `concepts.py` and its loader are untouched; no sandbox entry was added.

## 4. Validation (actual results)
- `python -m pytest components/cognitive_computing/test_arc6_*.py -q -p no:cacheprovider` -> **339 passed** in about 58 s, 1 warning (SciPy/NumPy version notice, pre-existing).
- Durable wiring tests `test_arc6_registry.py` (15) and batch `test_arc5_8_course_wiring.py` (13, incl. A->B->A->B isolation across all courses) pass.
- Full Cognitive Computing suite once: **2496 passed in 536.86 s**; the log is kept at `.claude/jobs/bf52bb8c/tmp/logs/cc_full.log` (job directory; not part of the repository).
- Cross-course regression (read-only script): all missions of Machine Learning (90), Computer Networks (22 of 27 listed - five listed IDs have no file, pre-existing and unchanged), Computer Architecture (99), Theory of Computation (112), Compiler Construction (117) load with every component registered; 30 representative missions render; every course shell and the hub render; concept registries validate.
- Browser (Chrome, scratch origin localhost:8503, real localStorage backend; QA checkpoint after the first report): Arc 8 launch re-diagnosed - the earlier 'did not open' was an automation fault (the Start button was clicked while its Arc 8 expander was collapsed); with the section expanded CC8-M1 opens at Stage 1 of 9. Verified in the real browser: Arc 8 opener (slider changes window; Next unlocks), a partial and an invalid Choose-theta submission (feedback does not reveal the value, Next blocked) then the valid one, reload persistence of the passed gate, all four M8 capstones (seeded scratch evidence from the labbook builder: commit accepted, stage reached, summary shown; Arc 8 also refused a commit with missing 'Trade-offs' evidence), Arc 8 export identifiers (CC8 / cc8_time_window_labbook / schema 1, no diagnostic states), import preview, Cancel (storage unchanged) and Confirm (storage updated to 61 gates after the fix below), the Arc 8 diagnostic sandbox (flagged, storage unchanged), Arc 5 opener interaction, Arc 6 hand-set-diagnostic labelling, Arc 7 opener. NOT verified in a real browser: gate flows beyond those listed for Arcs 5-7, a downloaded export file's bytes, narrower-viewport layout, other browsers.
- Defect found and fixed (shared `cclab_ui.py`): confirming an import called st.rerun() immediately after the localStorage write, so the write was dropped (import looked applied, reverted on reload). A 1.0 s flush delay before the rerun fixed it (verified in Chrome); regression test `test_confirming_an_import_gives_the_browser_storage_write_time_to_flush_before_the_rerun`. Arcs 1-4 use their own protected panels and were not checked for the same pattern.
- After the fix: full Cognitive Computing suite re-run once: **2497 passed in 521.36 s** (log copied outside the repository: `D:\Streamlit\test-artifacts\cc_full_arcs5_8_rerun_20261025.log`; first run: `cc_full_arcs5_8_20261025.log`).
- After the 2026-10-26 QA follow-up changes: full suite **2503 passed, 1 warning in 507.91 s**, exit 0 (log: `D:\Streamlit\test-artifacts\cc_full_postfix_20261026.log`); Arc 4 limited-freeze guard passes.
- QA follow-up (Arc 6 only): the 'Policy at the boundary' / 'State policy at the boundary' radio (CC6-M7-S1, CC6-M1-S6) only changed a caption. It now emphasises the selected policy's trace (both are still drawn) and shows the engine-computed state that sequence 2 starts from and its first hidden state (`cc6_figures.carry_readout`); the gate recall is deliberately not shown. Real-browser: switching reset to carry and back changed the emphasis and readout deterministically. Tests added in `test_arc6_components.py`.

## 5. Decisions, simplifications, limitations

Fidelity: educational deterministic simulations, not research-grade or biological/hardware claims. Gate-count convention: only M1-S1 is ungated; "ungraded" design stages are recorded-prediction gates. Persistence is browser-local. Headless tests use an in-memory stand-in; real-browser storage durability and the import lifecycle were NOT exercised for this arc specifically (verified for Arcs 5, 7 and 8 via the shared panel).

## 6. Proposed file scope and hashes (proposed - not an active freeze guard)
Recorded for a future, separately approved freeze; this report's own hash is excluded.

| File | SHA-256 |
|---|---|
| `components/cognitive_computing/cc6_bptt_lab.py` | `bdfe1e49188822e4a2c5ab7d30a780aa60813be775e998245ea26767dfa549c9` |
| `components/cognitive_computing/cc6_cue_lab.py` | `a9c7749bdf6480693ab8a933c6c4a0124283e3d53ea73290534b8a21a44ec13c` |
| `components/cognitive_computing/cc6_figures.py` | `27f04e09204d1186e50d4e95fb8bda70b28348f6bec3d6db2ebea8d7d3723124` |
| `components/cognitive_computing/cc6_gate_lab.py` | `e7cf400c681dd81b115baedd979832fef0ef4b1a5cd054219a6b2356952e4f95` |
| `components/cognitive_computing/cc6_gates.py` | `37bcdda7e26a5d5ed1718ff3bf431f466ee51c3af5201bebd753e6ef0701abcc` |
| `components/cognitive_computing/cc6_journal.py` | `1e0ccd364574b9a2c9a54ef269c125621913fa1da1ec423c4a0a278ec4c5b881` |
| `components/cognitive_computing/cc6_model.py` | `940bd7420aed0f74943d17052c3ada4cef38cb3b010488bdc9055a73e4a03eaf` |
| `components/cognitive_computing/cc6_reference.py` | `94bed6404b9e7b8389ca57612a3aa6f05c179aee98bfd923c2cd336d3a018bd2` |
| `components/cognitive_computing/cc6_scenarios.py` | `1e25876d4aac7799fe5b98173a2a0985d891e200a9242fd3a1631d660ae11334` |
| `components/cognitive_computing/cc6_state.py` | `7295f3fbff251e6b2e398aada65040d761b1400979a9cf5ae5d8f874f3424090` |
| `components/cognitive_computing/cc6_trial_lab.py` | `215446b1085a39e3b7d563a65f62ccb8b79bb27020ce6709b404d0e1f2b90862` |
| `components/cognitive_computing/cc6_ui.py` | `91fbdbd25dea6f3e25dc5b1f0707bd14273d0797b5bac9b658f3bccaa2c1544c` |
| `components/cognitive_computing/test_arc6_artifact.py` | `77e254be3a903eedb2df0892794cd23119510d7a02821d950910f637a0b9f907` |
| `components/cognitive_computing/test_arc6_components.py` | `adcaa826f8bb1733ed3fb96bcf6d0ab404ed847ad8a21e10740a46fde3ba6b44` |
| `components/cognitive_computing/test_arc6_models.py` | `044073990d9c271fc778e8717fc6f489fe95b2b2dc498d6d8bf1319f45d0c7ec` |
| `components/cognitive_computing/test_arc6_reference.py` | `68d3ebfb9def58d31dc5aa876e968491c524ea5365e53192f28917e120f47331` |
| `components/cognitive_computing/test_arc6_registry.py` | `5a13013117eab57c9c37da45c759ee8ac3d006b469418b5c98e4306d54c36540` |
| `components/cognitive_computing/test_arc6_support.py` | `45268ec53cd23cebe11ae647b3e578b88509cb3ec75b6bd413aa5553e5370f30` |
| `courses/cognitive_computing/missions/CC6-M1.yaml` | `6db1e5444f40b7d0416377513097de70709f6cd2cf523f3114425125d42ee80e` |
| `courses/cognitive_computing/missions/CC6-M2.yaml` | `6d0630ed8aba0a0e77166a89593a1a17d2c19fc956c99a2fe6aacd9a5b2f79a1` |
| `courses/cognitive_computing/missions/CC6-M3.yaml` | `42999899ebf3ca1386c5f1f0d6db31ba891b02134c8438405abe434746cb38a2` |
| `courses/cognitive_computing/missions/CC6-M4.yaml` | `6d5dd0fe93a2e674f6457d1b616ccbfa6ad0d3e146519af04adcd99963778fb6` |
| `courses/cognitive_computing/missions/CC6-M5.yaml` | `a4c8e47eeeac37af0806746a48970369d4cc8b5754fe7580d585e359c58d0f99` |
| `courses/cognitive_computing/missions/CC6-M6.yaml` | `4eac995a6df7f26dcf5533c58e78917b4e3206c639681cbad9fd75ff0184c574` |
| `courses/cognitive_computing/missions/CC6-M7.yaml` | `8ac375b6d8aa9a67a1d5d574ee44976800a2f477c9854345436692708add71d7` |
| `courses/cognitive_computing/missions/CC6-M8.yaml` | `6a5904f2d7dc7a59f5843aa2f09454b67137d56fdf7b98070bce29a6b0c49cde` |

### Addendum 1 (2026-10-28) - G4 semantic-pointer temporal-memory lab in CC6-M7
`CC6-M7.yaml` gained `CC6-M7-B1` "Hold a Memory Through Time" (`ccbench_nengo_lab`, view `spatime`, gate `spatime_judge`, `added_in: lab-bench`) before the completion screen; CC6-M7 now has 10 stages (8 original + 1 added + completion). A real Nengo/NengoDL semantic-pointer working memory with a delay and a distractor (`labs/nengodl/spa_temporal_memory.py`) is trained in the optional environment and judged by validation, with a time-indexed trace after the gate passes. Original stage ids, gates and keys are unchanged; `test_arc6_registry` and `test_arc6_components` now filter the stages that carry `added_in` and play the mission through the lab-bench support. A learner who finished CC6-M7 earlier resumes at the new stage with a notice and is not credited. Arc 6 remains not frozen; no hash was recomputed. See `ARC6_8_NENGODL_G2_G4_BATCH_REPORT.md`.
