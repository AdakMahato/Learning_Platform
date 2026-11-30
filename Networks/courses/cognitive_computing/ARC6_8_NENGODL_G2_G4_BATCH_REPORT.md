# NengoDL lab family: G1 tuning + G2 LMU + G3 SPA retrieval + G4 SPA temporal (2026-10-28)

Scope: four assessed lab-bench stages added to existing missions, all inside the O2-approved set. Nothing was committed, pushed, frozen or hash-edited; no package was installed or upgraded; `requirements.txt` and every Arc 0-4 file, guard and hash are untouched; `concepts.py` is untouched. The Streamlit app (Python 3.11, NumPy 2.4.6) never imports Nengo, NengoDL, TensorFlow or Keras (tested in a subprocess). Nothing is trained inside a render.

## 1. What was built, and where (placement differs from the prompt's guess)
The prompt guessed placements; this batch followed the **approved plan** (O2), which differs:

| Lab | Stage id | Mission | Gate | Script | Reference result |
|---|---|---|---|---|---|
| G1 deepening: validation-guided SNN tuning | `CC7-M7-B3` "Tune Before You Test" | CC7-M7 (after B1, B2) | `snn_tune` | `labs/nengodl/snn_tuning.py` (`ccbench.snntune.v1`) | `snn_tuning_reference.json` |
| G2 Legendre Memory Unit | `CC8-M7-B1` "Remember the Input from Ten Steps Ago" | CC8-M7 | `lmu_judge` | `lmu_delay_memory.py` (`ccbench.lmu.v1`) | `lmu_delay_memory_reference.json` |
| G3 SPA retrieval optimisation | `CC5-M6-B1` "Optimise a Semantic-Pointer Memory" | CC5-M6 | `spa_judge` | `spa_retrieval.py` (`ccbench.spa.v1`) | `spa_retrieval_reference.json` |
| G4 SPA temporal memory | `CC6-M7-B1` "Hold a Memory Through Time" | CC6-M7 | `spatime_judge` | `spa_temporal_memory.py` (`ccbench.spatime.v1`) | `spa_temporal_memory_reference.json` |

Each is one assessed stage (the plan said "+2"; the prompt said "one each"; one each was built). All four use component `ccbench_nengo_lab` and `added_in: lab-bench`; `ccbench.snn.v1` is unchanged (G1 tuning has its own versioned schema). The G1 check is now named "Spiking classifier and tuning (NengoDL G1)" and is **not awarded until `snn_tune` has passed**; "NengoDL laboratories G2 to G4" is awarded when all three of `lmu_judge`, `spa_judge`, `spatime_judge` have passed. The journal still has exactly 8 checks.

Shared protocol (`labs/nengodl/lab_common.py`, mirrored in `ccbench_nengo.py`): candidates (2-3) train on the training cases only; the best **validation** score selects (objective and tie-break are written into the file before training; ties go to fewer trainable parameters, then first listed); only the selected candidate is retrained and scored **once** on the test cases. The file lists each candidate's validation predictions and the selected model's test predictions only.

## 2. Models trained, held-out evaluations, measured runtime (reference runs, Python 3.10.22, NumPy 1.23.5, TF 2.10.1, Nengo 3.2.0, NengoDL 3.6.0, CPU)
| Lab | Candidates -> validation | Selected | Test | Run time |
|---|---|---|---|---|
| G1 tuning (96 cases: 48/24/24) | 2 neurons/ch lr .02: 24/24; 8 lr .02: 24/24; 8 lr .002: 24/24 | C1 (12 weights; three-way tie, smaller model kept) | 24/24 (Wilson 0.862-1.000) | 15.6 s |
| G2 LMU (200 seq: 120/40/40) | order 6, theta 4: MSE 0.3719; theta 12: **0.0088**; theta 24: 0.1281 | C2 (theta 12) | MSE 0.0043 (memoryless line: 0.5727) | 40.6 s |
| G3 SPA retrieval (200: 120/40/40) | 3 neurons: 30/40; 5 neurons lr .001: **37/40**; 5 lr .003: 35/40 | C2 (272 neurons) | 36/40 (Wilson 0.769-0.960) | 17.6 s |
| G4 SPA temporal (160: 96/32/32) | 96 neurons tau 10 ms: 23/32; 192 tau 10: 24/32; 96 tau 30: **31/32** | C3 (tau 30 ms) | 29/32 (Wilson 0.758-0.968) | 59.1 s |

Honest readings: G1 ends in a tie on validation (the page says the validation cases cannot separate the candidates). G2 has a clear winner and shows that theta 4 cannot hold a lag of 10 steps. G3's gain from training is mild (13-18 -> 30-37 of 40) and the hard look-alike cases are the likeliest misses. In G4 training did **not** help the selected candidate on validation (untrained 31, trained 31; for C1 it was worse: 28 -> 23); the long-delay-with-distractor condition is the hardest. These are what the runs gave.

## 3. What proves Nengo / LMU / SPA is really used
* The scripts import and call `nengo`, `nengo_dl` (Simulator, `fit`, `predict`), `nengo.networks.CircularConvolution`, `nengo.spa.Vocabulary` and nengo-dl's LMU-style cell (A, B from the LMU derivation with zero-order hold, fixed; weights trained). Heavy imports are only inside `run()` (AST test).
* The result file carries the exact versions (Python 3.10.x, NumPy 1.23.x, TF 2.10.x, Nengo 3.2.0, NengoDL 3.6.0), which the contract enforces. The shipped reference files are genuine runs of these scripts, made in this campaign.
* **Trust limit (stated in the app and the tests):** the course cannot verify that a learner's file came from a real run on their machine. The app validates structure, the fixture hash, splits, ids, recomputes every score from the stored predictions against its own copy of the task, and re-applies the selection rule. Uploaded JSON is never proof of execution.
* Documented adaptations: the LMU cell's hidden-to-hidden recurrence is removed (otherwise a short horizon still learns the task through the recurrence); the SPA vocabulary has two deliberate look-alike pairs.

## 4. Self-reported versus reference credit
The learner chooses "My own run" (default) or the maintainer's reference result (labelled "analysis only; interpretation credit, not credit for running NengoDL"). The journal's `nengodl_record` states `run reported by the learner (self-reported, not verified by the course)` for own runs and the interpretation-credit wording for the reference. Gate answers are validation-only; **no answer key depends on a test outcome** (tested by flipping every test prediction). The test result and (for G4) the time-indexed trace are shown only after the gate passes; the page and stored evidence recompute them from the compact evidence lines (never the file). The G4 trace is not part of the stored evidence and reappears when the file is supplied again.

## 5. Regression evidence: migration and tamper protection
* Layouts: CC5-M6, CC6-M7, CC7-M7 (now three added stages) and CC8-M7 declare `added_in`; `core/stage_layout` / `progress_schema.remap_payload` re-express saved progress by stage identity. Tests: a finished-before learner keeps S1-S8, gets no credit for the new stages (neither the new stages nor the completion screen), and the mission engine shows the "New required lab stage(s)" notice and resumes at the first new stage; completion returns only after **every** new stage passes (all four missions, through the real mission engine). Browser check: a seeded legacy-finished learner showed "0 of 136 missions completed" and "Stage 9 of N" with the notice in all four missions.
* Tamper: an edited or forged evidence line, a wrong-lab evidence, a version change, a swapped slot, a claimed completion flag and a claimed `nengodl_record` all fail or are recomputed on import (tests); older exports without the new gates import and simply lack the credit.
* A finding fixed during testing: a validation-score gap of exactly 0.0005 was a tie by the stated rule but float noise made it a win in three places (app, script, oracle); all three now use the same epsilon (found by the oracle's random-corpus test).
* Storage flush: the delayed redraw after a pass (`ccbench_common`) waits `SAVE_FLUSH_SECONDS` before `st.rerun()`; an AST test pins the order and a mocked-sleep AppTest shows the wait happens on a pass and not on a wrong attempt.

## 6. Tests
Files: new `test_ccbench_nengo.py` (108 tests, independent oracle `ccbench_reference.py` additions); changed `test_ccbench_snn.py` (renamed G1 check, three-stage CC7-M7), `test_ccbench_support.py`, `test_ccbench_prune.py` (layout list), `test_arc5_registry.py`, `test_arc6_registry.py`, `test_arc6_components.py`, `test_arc7_registry.py`, `test_arc8_registry.py`, `test_arc8_components.py`, `test_arc5_8_course_wiring.py` (BENCH_KEYS). No test was weakened: original-shape assertions now run over the stages without `added_in`, as they already did for Arc 5/7 in earlier batches.
Coverage in `test_ccbench_nengo.py`: fixtures/splits against the oracle and pinned hashes; selection rule vs oracle on 400 random corpora and hand cases; Wilson and the memoryless baseline vs oracle; real reference files accepted by app and oracle; a malformed-input corpus per lab (40+ mutations each) and raw-text attacks; evidence round trip and tamper; answer keys vs an independent recomputation; no-test-dependence; gates (right, each field missing, each field wrong, no/foreign evidence, tolerances); record credit and forged imports; rendered stages (defaults, reference labelling, own-run labelling, bad paste, wrong -> corrected -> passed -> reveal -> rebuilt session); explorers vs independent Euler integration of the LMU memory and circular convolution by definition; migration; isolation (subprocess), hygiene (AST), script fixture dumps; real NengoDL runs.

**Full Cognitive Computing suite, run once after the last code change** (`CC_NENGODL_PYTHON` set, `-rs`): **3214 passed, 0 skipped, 1 warning** (a SciPy/NumPy version notice from scikit-learn), **991 s (16 min 31 s), exit code 0**; log `D:\Streamlit	est-artifacts\cc_full_nengo_g2g4_20261028.log`. It includes 5 real-NengoDL tests (the four labs and the repeatability test) with no skips. The previous full run was 3100 passed.

## 7. Browser spot checks (desktop Chrome, scratch app on port 8517, a disposable localStorage state; stopped and tab closed afterwards)
Checked through the real page for all four stages (G1 tuning `CC7-M7-B3`, G2 `CC8-M7-B1`, G3 `CC5-M6-B1`, G4 `CC6-M7-B1`):
* Defaults: "No result accepted yet", no test result, no answers; own run is the default source.
* A control changes real output: LMU horizon theta 12 -> 4 produced the "does not reach back 10.5 steps / outside the horizon" state; SPA query role 0 -> 1 changed the answer and margin (0.043 -> 0.535); G4 delay 20 -> 60 ms changed the margin (0.332 -> 0.207) and the distractor switch changed the unbound answer (code 4 -> wrong code 6); the G1 selection practice picked B for (20, 22, 22) and A for (24, 24, 24).
* Reference result labelled "(analysis only)"; test result absent until the gate passes.
* Wrong answers were refused with field-only feedback (the page names which fields are not right, never the key); after the corrected answers the gate passed, the test result and the worked solution appeared (G4 also showed the trace).
* Reload (a full page load = a new session) restored the passed stage from the stored evidence ("Showing the accepted result stored..."); a learner who had finished the mission before the stages existed resumed at the first new stage with the notice; the completion screen came only after the last new stage passed (CC8-M7 and CC7-M7 followed through; CC5-M6 and CC6-M7 to the pass).
* Not claimed: tablet/phone layouts, accessibility audits, other browsers, or a real own-run paste in the browser (the browser used the reference pathway; own-run labelling is covered by AppTest).

## 8. Proposed syllabus row statuses (the global matrix was NOT edited)
| Row | Proposed status |
|---|---|
| NengoDL SNN training and evaluation (CLO3) | Implemented with a tuning stage; self-reported or reference evidence |
| LMU / temporal memory in NengoDL (G2) | Implemented (one stage), real NengoDL LMU run by the learner or analysed from the reference |
| SPA retrieval optimisation (G3) | Implemented (one stage) |
| SPA temporal model (G4) | Implemented (one stage); the trace is session-only |
| Speech analytics | Not implemented |
| Edge-AI measured latency | Not implemented |

## 9. Remaining gaps
Speech analytics (approved FSDD subset) and Edge-AI measured latency are not implemented; Arc 15 lab stages remain; the independent course-wide re-audit and the final course-wide browser pass are not done; `Arc 5-8` are not frozen and no hash was recomputed; the G4 trace is not persisted; real runs depend on the optional environment and cannot be verified server-side. No claim of course-wide compliance is made.

### Addendum (2026-10-28, later) - the G4 trace is now persisted
Section 4 and section 9 above say the G4 time-indexed trace is not stored. That is **superseded**: the accepted evidence now carries one optional compact line `Q|131|...` (ten fixed time points), re-validated on every load and import, so the trace reappears after a reload without supplying the file again; older evidence without the line stays valid and the page explains that the file is needed for the trace. See `LAB_BENCH_COMMIT_AND_G4_TRACE_REPORT.md`.


---

## Addendum of 2026-10-28 (follow-up batch)
A speaker-disjoint stage (`CC15-M7-B2`) and a G4 data-effect stage (`CC6-M7-B2`) were added. See `ARC15_SPEAKER_GENERALIZATION_G4_OPTIMIZATION_REPORT.md`. Earlier results in this report are unchanged.
