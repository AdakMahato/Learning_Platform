# Cognitive Computing — Arc 3 Implementation Report: Context Has a Memory

**Date:** 2026-10-12 · **Spec:** `docs/course_design/cognitive_computing/arc3_cognitive_computing_design.md` (read in full; not edited)
**Verdict: LIMITED FREEZE (recorded 2026-10-12, after the SHA-256 manifest guard passed).** Arc 0, Arc 1 and Arc 2 freezes preserved. Nothing was committed or pushed. Arc 4 has not been designed or started.

## 1. What was built

- **Engine (`cc3_srn_model.py`, pure — no Streamlit/Plotly):** one vector Elman SRN implementation (`z = Wx x + Wh h_prev + b_h`, `h = tanh z`, `o = Wy h + b_y`, `y = sigmoid o`); the scalar model is its 1×1 special case with the same trace shape. Explicit shape validation (no broadcasting), bounded sequences (≤12), bounded/finite parameters, bounded initial state; `step`, `forward`, `run_scalar`, `current_only`, `context_contrast`, `compare` (first divergence), `boundary` (reset/carry; parameters never touched), `stale_state_run` (the labelled bug), `probe` / `probe_sensitivity` (recurrence-only), `tanh_slope`. (The forward function is named `forward`, not `run`, because the Arc 0 hygiene scan rejects any call named `run` in non-test package files.)
- **Scenarios (`cc3_scenarios.py`):** one source for the two fixed, hand-set, untrained models (`srn_scalar_v1`, `srn_vec2_v1`), encodings, sequences, probe constants.
- **Independent oracle (`cc3_reference.py`):** imports only `math` (AST-tested); hand literals; unrolled scalar and unrolled 2×2 vector re-implementations; hand-written answer sheets for all 50 gates.
- **Gates (`cc3_gates.py`):** 50 data-defined structured gates with server-side keys computed from the engine, diagnostic feedback that never contains the answer (tested for every gate and field), staged hints, worked paths, an order-pair–dependent gate family, and a commit gate that is blocked until eight evidence checks recompute true.
- **Notebook (`cc3_notebook.py`, `cc3_state.py`):** artifact `cc3_temporal_context_notebook`, kind the same, schema 1, arc `CC3`, final stage `arc3_temporal_context_baseline`. Stores only validated gate answers and the chosen order pair; recomputes the scalar trace, order comparison, probe, boundary comparison, vector trace, capstone, predictions, limitation, next experiment, eight checks and the stage on load/import. Export/import bounded to 100 KB with preview then confirm.
- **Figures (`cc3_figures.py`, each with a `*_data` twin):** event ribbon/timeline, recurrent node-link diagram, number-flow waterfall, timestep lanes with handoff arrows, side-by-side order comparison with divergence marker, unit×time heatmap, linked input/state/output view, recurrence probe, sensitivity plot, tanh curve with slopes, reset/carry boundary view.
- **Labs (thin renderers):** `cc3_sequence_lab` (M1–M4, 32 views), `cc3_state_lab` (M5–M7, 24 views), `cc3_handover_lab` (M8, 8 views) = 64 views, each used by exactly one stage. `cc3_ui.py` reuses the Arc 2 gate-renderer pattern.

## 2. Missions (verified through the real loader and a real Mission-Engine playthrough)

| Mission | Type | Designed stages | + completion | Gates / explorations |
|---|---|---|---|---|
| CC3-M1 The Same Signal, Different Story | story | 8 | 1 | 6 / 2 |
| CC3-M2 What Flows Around the Loop | investigation | 8 | 1 | 8 / 0 |
| CC3-M3 The First Update | lab | 8 | 1 | 8 / 0 |
| CC3-M4 Order Matters | lab | 8 | 1 | 4 / 4 |
| CC3-M5 How Long Does Context Last? | lab | 8 | 1 | 5 / 3 |
| CC3-M6 Reset, Carry, or Leak | investigation | 8 | 1 | 6 / 2 |
| CC3-M7 Read the Hidden State | lab | 8 | 1 | 5 / 3 |
| CC3-M8 Shift Handover: Track the Sequence | capstone | 8 | 1 | 8 / 0 |
| **Total** | | **64** | **8 = 72 YAML stages** | **50 / 14** |

All 64 designed stages are interactive and `require_completion`; no objective was dropped or merged. Exploration stages complete from in-session interaction only (not persisted); gates are persisted.

## 3. Mathematical evidence

- Canonical `[1,0,1]` (hand table, 6 dp): h = 0.604368 / 0.199473 / 0.663889; y = 0.684654 / 0.571841 / 0.699868; step 2 recurrent term 0.302184 uses the computed h₁, not h₀ (a wrong-h₀ trace gives a visibly different h₂ and is rejected without leaking the value).
- Context contrast (x = 0): h_prev = +0.6 → h 0.1973753202, y 0.5712248806; h_prev = −0.6 → h −0.3799489623, y 0.3998863302.
- Engine = oracle for all 27 length-3 sequences × 4 initial states (scalar), all 81 length-4 sequences (2-unit vector, unrolled), and the probe (6 recurrent weights × 3 starts).
- Probe (h₀ 0.8 vs 0.9, 8 steps): final-state difference 0.00031 (w_h 0.5), 0.00933 (0.9), 0.00203 (1.2) — larger recurrence keeps the state large but merges nearby starts: the counterexample the claim gate requires.
- Reset/carry: A = [1,1,0] hands over h = 0.274066; the carry effect on B's outputs shrinks 0.041 → 0.020 → 0.010.
- **Oracle caught one of my own hand literals again** (probe h₂ written 0.187693; correct 0.187722 by series); the engine was right and the oracle literal was fixed.

## 4. Validation (fresh, this session)

| Command | Result |
|---|---|
| `pytest components/cognitive_computing/test_arc3_models.py` | 60 passed |
| `... test_arc3_reference.py` | 12 passed |
| `... test_arc3_artifact.py` | 30 passed |
| `... test_arc3_registry.py` | 21 passed (includes running the Arc 1 and Arc 2 freeze guards) |
| `... test_arc3_components.py` | 32 passed (includes the full 8-mission learner flow, A→B→A→B isolation, categorical-axis regression) |
| all five together | **155 passed** |
| `pytest test_arc0_registry.py test_arc1_registry.py test_arc1_freeze.py test_arc2_registry.py test_arc2_freeze.py` | **80 passed** (17 + 31 + 5 + 20 + 7) |
| `PYTHONPATH=. python components/compiler_construction/cc_arc12_cross_course_smoke_tests.py` | **44/44** (CC now 32 missions; compiler 117, CA 99, CN 27, ML 90, ToC 112 unchanged) |

**Not run:** the remaining Arc 0/1/2 suites (models/artifact/reference/components), the mutation battery, full platform regression, `case_file_persistence_tests.py`.

## 5. Freeze protection and the authorised exception

First wiring run: 5 frozen assertions failed. **Authorised exception (user approval, this session):** only the stale assertions were edited, keeping their protections:
1. `test_arc0_registry.py` — import-line pattern `cc[12]_` → `cc[123]_`; registry-diff count adds `ARC3_REGISTRY_ADDITIONS = 9` (still additions-only, zero deletions).
2. `test_arc2_registry.py` — mission order: first 24 IDs must still be Arc 0, 1, 2; later IDs must match `CC[3-9]-M#`; learning path equals `mission_order`; registry-diff count `13 + 22 + 11 + 9`.
Dependent hash records updated: `ARC0_SHA256` entry for `test_arc0_registry.py` (`441e4a44…` → `0245e47a…`) inside `test_arc1_registry.py`; Arc 1 report §10 row for `test_arc1_registry.py` (`f403081d…` → `75867108…`); Arc 2 report §9 row for `test_arc2_registry.py` (`3c9c9905…` → `57364455…`).
The fifth failure was **my own** code (a function named `run` tripped the Arc 0 hygiene scan); it was fixed by renaming, not by an exception. `test_arc1_freeze.py` and `test_arc2_freeze.py` needed no change and pass. No Arc 0/1/2 production file, mission YAML, `concepts.py`, `requirements.txt` or the design document was changed.
**Shared files (additions only):** `components/visualization_registry.py` +9 lines (one import, two comments, 3 render + 3 completion entries; CRLF preserved; 55 added / 0 deleted against `HEAD` in total) and `courses/cognitive_computing/course.yaml` (CC3 IDs appended; one comment line updated). The tracked `components/__pycache__/visualization_registry.cpython-311.pyc` regenerates as a side effect; not staged or reverted.

## 6. Browser QA — real browser (connected Chrome), 2026-10-12

| # | Check | Result | Route |
|---|---|---|---|
| 1 | Trace gate (`[RISE, FLAT, RISE]`) renders with six empty inputs and no computed value shown before it passes | PASS | scratch harness rendering the registered component |
| 2 | Vector heatmap: categorical step/symbol axis, values equal the trace, selected-cell outline, slider-linked readout (step 3, FALL, unit 1 = −0.6062) | PASS | scratch harness |
| 3 | Reset-vs-carry figure: reset/carry diverge only after the boundary, handoff value labelled, warning banner | **FAIL → fixed → PASS** (boundary label overlapped subplot titles; moved) | scratch harness |
| 4 | Real `app.py`: Cognitive Computing opens; progress shows "0 of 32 missions" | PASS | actual app |

**Not tested in a browser:** the other 60+ views (including all gates being passed in a browser, order permute, probe slider, capstone commit), export/import and the native file picker, browser-local-storage durability and reload-resume, keyboard operation beyond slider arrows, narrow screens, light theme, other browsers. Heatmap text contrast on pale cells was not zoom-inspected. Servers on ports 8767/8768 were stopped and the tab closed.

## 7. Persistence

Headless tests prove: save only when the snapshot changes, hydrate once, resume re-validates evidence, tampered stored evidence and forged stage/flags are ignored, corrupt or wrong-course stored data neither blocks nor is overwritten, a non-durable backend never writes, Arc 0/1/2 keys are never touched. They use an in-memory stand-in and **do not prove real browser local-storage durability.**

## 8. Known limitations (honest)

1. **No Arc 3 entries in the Concepts glossary** — `concepts.py` is Arc 1-protected and the loader has no merge point; definitions are in the stages. Needs approval to change.
2. **No Sandbox entry** (none added by design: it would duplicate the missions).
3. Browser coverage is the smoke above; most views have AppTest/figure-data evidence only.
4. Multi-select gates (`needs`, `edges`, `order_matters`, `caveats`, `review`) can be guessed with the widget's "Select all"; certification relies on the numeric gates and recomputed checks.
5. Exploration stages (14) are session-only; the chosen order pair and gate answers are persisted.
6. Gate prose, hints and mission text have had no independent educational review.
7. The vector model's parameters, the M8 case and the boundary sequences are illustrative hand choices, not capacity or accuracy results; no claim of trained behaviour or calibrated scores is made.
8. The pair-dependent M4 gates (`m4_compare`, `m4_cause`) are forgotten in-session when the pair changes; on a stored notebook they are re-validated against the stored pair.
9. Gate tolerances are 0.002 (≈3-decimal rounding); learners who round more coarsely are told only that a value is off.

## 9. LIMITED FREEZE scope (25 protected files; enforced by `test_arc3_freeze.py`)

Hashes recorded 2026-10-12 and verified against the live files before the guard was written (25/25 matched, nothing unlisted). The guard reads this table as its external manifest; `test_arc3_freeze.py` is deliberately not listed (no self-hash).

| File | SHA-256 |
|---|---|
| `components/cognitive_computing/cc3_figures.py` | `35c0dfe17821987f5ceb8c6a00fe1f8e89a965d6f570ced92735e36cf357b8a5` |
| `components/cognitive_computing/cc3_gates.py` | `d1a74fe0aaa6edff8f893eb43a61e928c0f0ece59f3c0d8dee1662cf13ef48d7` |
| `components/cognitive_computing/cc3_handover_lab.py` | `3397749fe03bc96bf05cf03348137af1060785fb15a4d592a127c235b396894f` |
| `components/cognitive_computing/cc3_notebook.py` | `5935afbd4077fc9feb42b4e4823a29e9ed93b304e3bc942caa6b48e424be0a10` |
| `components/cognitive_computing/cc3_reference.py` | `9baad217d27ce073d1830e8b172e3ac0c23e2b1ca92a9da0fde9eafc250af694` |
| `components/cognitive_computing/cc3_scenarios.py` | `fc463ea79709b3c99ae45e8c1c1b02a48e621eef345847ea77e1a35a545946f4` |
| `components/cognitive_computing/cc3_sequence_lab.py` | `e2816c930615392ea979884a24dcde37dce059eff71bac2a0d5b726223e6bddc` |
| `components/cognitive_computing/cc3_srn_model.py` | `73eb88273f14fb75b78405e4d0eada1634bc41ac599ed3c80d484b63d2a0a7af` |
| `components/cognitive_computing/cc3_state.py` | `3f990a26fcecf9362b32651f3156e1627306192b9e03ba849d9b344853012c8a` |
| `components/cognitive_computing/cc3_state_lab.py` | `4ed8aeea580c5e2f6409e778894473fa81d00d5dd4a3d67adfca1106367cc12d` |
| `components/cognitive_computing/cc3_ui.py` | `68c1ad3a6ff9a21ef005ead9bd1e932f714a73b5405f0524933bb4c4a6514667` |
| `components/cognitive_computing/test_arc3_artifact.py` | `ae6e73f1f05d4bcecc62e52433db498bbba3338e28222e129d8df8f6c9af39c0` |
| `components/cognitive_computing/test_arc3_components.py` | `5bd2e077e7c6e855861b82299b4b9c8a9806654595359f1ff4599497cf86de07` |
| `components/cognitive_computing/test_arc3_models.py` | `b244616a331d4c0fed548e3e28014394d61124622cb641de7061a48afdb9f74e` |
| `components/cognitive_computing/test_arc3_reference.py` | `e9e366cb45ab3d657105be8ed8693a0f5645a5077150bc669302edd48116bbfb` |
| `components/cognitive_computing/test_arc3_registry.py` | `d17c15447bc74b90bbe43a2215356e1efba4740bc3cb319b9511be1e8e6d3c3f` |
| `components/cognitive_computing/test_arc3_support.py` | `7669c1efbf57becdb33aa1636a9438543515ee26e8e8830db4720b8df3007c1e` |
| `courses/cognitive_computing/missions/CC3-M1.yaml` | `18531f63a2ec3576bdda89b121fbccf9b215a9374663297d409206633d357df6` |
| `courses/cognitive_computing/missions/CC3-M2.yaml` | `d757ddabf0e8c3d08a57749a0788e088ec2abdd8a77953514090ca4cd8648099` |
| `courses/cognitive_computing/missions/CC3-M3.yaml` | `4be616a996f5c130ab2c834a93d37bf05980f7bab626a5949f8c19660c9fa087` |
| `courses/cognitive_computing/missions/CC3-M4.yaml` | `e46cce49fd25b14f1a15077693022f3409953def14f54ec2a4eab319d3c4ad71` |
| `courses/cognitive_computing/missions/CC3-M5.yaml` | `cf46b1dc578f2e265f667069860ba97f106d663de81e1ab057c77ec862550087` |
| `courses/cognitive_computing/missions/CC3-M6.yaml` | `7d65c96826fdb3a8391729aeecb390f1773164bb5be34e87c57722084294fdf8` |
| `courses/cognitive_computing/missions/CC3-M7.yaml` | `8406c28956a2eb145c057a8c78638972333825c10f8778429bf80b5aae11065e` |
| `courses/cognitive_computing/missions/CC3-M8.yaml` | `e38b513d3fc917a4a6999be372f26bf8ecdf99d64304142ed1590f2c66bf0c6c` |

Shared integration points (`visualization_registry.py`, `course.yaml`) are not owned by Arc 3 and are guarded by the existing registry tests.
Arc 4 has not been designed or started.

## 10. Closure — LIMITED FREEZE record

**Approved closure decisions (user, 2026-10-12):** add the SHA-256 manifest guard for the 25 files in §9; record LIMITED FREEZE after it passes; do not modify `concepts.py`, the concept loader or any earlier-arc file; keep Arc 3 definitions in the mission stages and accept the missing central glossary as a limitation; no glossary merge mechanism.

**Guard:** `components/cognitive_computing/test_arc3_freeze.py` (not in the protected list). It reads the §9 table as an external manifest and checks: the manifest is complete (25 rows, expected names, guard not listed), no unlisted `cc3_*.py` / `test_arc3_*.py` / `CC3-M*.yaml`, every live hash equals the recorded one, and — on temporary copies only — that a modified file, a deleted file, a wrong recorded hash, stray unlisted files and a missing section marker are each detected.

| Command (run this session) | Result |
|---|---|
| `python -m pytest -q -p no:cacheprovider components/cognitive_computing/test_arc3_freeze.py` | 7 passed |
| `... test_arc0_registry.py test_arc1_registry.py test_arc1_freeze.py test_arc2_registry.py test_arc2_freeze.py test_arc3_registry.py` | 101 passed (17 + 31 + 5 + 20 + 7 + 21) |

Before the guard was written, all 25 recorded hashes were compared with the live files: 0 mismatches, none regenerated. No earlier-arc file, hash record, `concepts.py` or the concept loader was changed in this closure step.

**Not rerun in this step (last results in §4):** the full 155 Arc 3 tests, the rest of the Arc 0/1/2 suites, the mutation battery, browser automation, full regression, cross-course smoke.

**To modify a protected Arc 3 file:** give an explained reason, obtain explicit approval, update its row in §9, and re-run the relevant tests. Never edit the guard to make a failure pass.

**Accepted limitations (unchanged):** partial browser QA (§6; most views and all browser persistence unverified), no central Arc 3 glossary entries (definitions stay in the stages), no Sandbox entry, guessable multi-select gates, session-only exploration progress, no independent educational review.

Nothing committed or pushed. Arc 4 has not been designed or started.


**Freeze-reopening note (2026-11-19, owner-authorized, narrowly scoped).** The course owner explicitly authorized changing exactly one assertion in `test_arc3_registry.py` (`test_six_courses_still_discovered_with_unchanged_isolation`): the expected roster changed from six courses to seven, i.e. `assert len(ids) == 6 and "cognitive_computing" in ids and len(set(ids)) == 6` became `assert len(ids) == 7 and "cognitive_computing" in ids and "quantum_computing" in ids and len(set(ids)) == 7`, because UCS619 Quantum Computing is now a registered course. The hash of this file in the table above was re-recorded: old `b6c48c1cc93377ef2f42359e7a820ab998521279aa916427f8718eb0329636b7`, new `d17c15447bc74b90bbe43a2215356e1efba4740bc3cb319b9511be1e8e6d3c3f`. Every other Arc 1-4 freeze protection, protected file, hash and assertion remains in force and unchanged.