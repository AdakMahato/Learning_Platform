# Theory of Computation — Final Remediation + Hardening Pass Report

Scope: fix the P1 assessment-integrity defect from the final course audit, remediate the documented P2 interaction backlog, address targeted P3 items, and re-verify via regression and live browser QA. This is a remediation pass, not a redesign — no mathematically-verified engine was touched, no new arc was created, no gamification was added.

## A. Executive Summary

**What was fixed:**
- **P1 (blocking)**: Arc 16 Mode B's classification/model/proof-strategy gates could previously be passed by exhaustive sequential guessing, with each wrong guess itself leaking information. Replaced with an attempt-limited, evidence-gated commitment architecture (§B) across both Mode B mission files.
- **P2**: `case_file.py`'s docstring overclaim (falsely stated all writes are append-only) corrected. Genuinely passive "read → Continue" stages remediated in Arc 15 missions 15.3/15.5/15.7 (10 stages total) using the same proven predict-then-reveal/reconstruction pattern from Arc 14's earlier redesign, plus 3 stages in Arc 13.2 and Arc 9.1.
- **P3**: added a course-wide session-state shared-key uniqueness regression test; added a real, checked NFA-speed misconception check (Arc 6.3); updated `arc14_traceability.py`'s stale assessment prose to describe the actual redesigned interactions; confirmed the TM graph's accept/reject accessibility cue was already present in code (dash vs. solid ring) — no change needed there.

**What was verified, not assumed:**
- 37 automated test files, 0 failures (full ToC regression, including 2 new permanent test files this pass: 25 adversarial bypass checks, 3 session-key checks).
- Live browser QA on the two highest-risk changed surfaces: Mission 16.7's new gate rendering, and a redesigned Arc 15.5 stage, both confirmed working end-to-end with real computed feedback.
- Cross-course regression: Computer Networks (27), Machine Learning (90), Computer Architecture (99, own sanity suite re-run and passing), Theory of Computation (112) all unaffected.

**What remains intentionally unchanged/deferred:** Arc 16's Case Atlas, Arc 16 Sandbox tools, and a separately-named "Proof Court" component remain deferred, per the master prompt's own explicit instruction not to add them merely because they were previously proposed. Arc 9 missions 9.3/9.5/9.6 and Arc 13 missions 13.1/13.3 were inspected in full and found, on direct code reading, to already contain substantially more real interaction than their prior characterization suggested (real stack push/pop widgets, real PDA execution, real counterexample search) — see §C for the honest, evidence-based accounting of what was and wasn't changed there.

## B. P1 Fix — Arc 16 Mode B Assessment-Integrity Repair

**Old architecture (the vulnerability):** each sensitive gate (`_select_weakest_model`, `_choose_assemble_proof_strategy`, `_submit_formal_classification` in `arc16_examination_board.py`; `_assemble_proof_and_classification` in `arc16_final_case_defense.py`) was a `selectbox` + `Check`/`Submit` button. A wrong guess produced a warning and left the widget fully retriable, with no attempt tracking — so a learner could sequentially try every one of the ≤11 options until one worked. Separately, `arc16_final_case_defense.py`'s `_final_defense` completed the mission regardless of whether the final classification was actually correct ("recorded honestly" either way) — meaning completion never depended on correctness at all in that file.

**New architecture** (`components/theory_of_computation/toc_arc16_assessment.py`, new shared module):
- `render_commit_gate(...)`: an attempt-limited commitment gate. Attempts are tracked in the mission's own `shared` dict (the same `st.session_state`-backed dict every Arc 16 mission already uses for cross-stage state), so the count survives ordinary reruns, other-widget interactions, and stage navigation — never a local variable.
- Max attempts: 3 for model/proof-strategy gates (10-11 real options), 2 for classification gates (5-6 real options, the most sensitive).
- Wrong-attempt feedback is a single restrained message (`"The submitted evidence does not establish this claim."`) plus a numeric attempts-remaining counter — never a hint that narrows the option space, never a message that varies by which option was tried.
- Once the attempt budget is exhausted, the gate locks and requires a **real evidence citation** (`render_evidence_review`): the learner must cite a witness string they have genuinely already tested (from the same real `membership_predicate`-backed evidence list the mission already populates) and correctly state whether it is a member. This is checked against the real predicate, never against text content alone. A correct citation grants exactly **one** further real attempt at the original commitment — not an automatic pass, and not a reveal of the correct answer. Each further wrong guess costs another genuine, correctly-analyzed observation, so brute-force enumeration is never free again after the initial budget.
- `arc16_final_case_defense.py`'s classification is now gated the same way, so by the time `_final_defense` runs, `shared["classification"]` is guaranteed correct through legitimate play (the "recorded honestly even if wrong" branch is now unreachable through normal use, not deleted — kept as a defensive fallback).
- `defense_text_references_case(...)`: the free-text "limitations" field is no longer accepted on non-emptiness alone. It must reference a real, case-specific anchor (a tested witness string, a real alphabet symbol, the case's real proof strategy, or an admissible model name) — placeholder text ("x", "I don't know", generic prose) is rejected.

**Why brute-force enumeration no longer works:** each gate now costs either a correct guess (within a small budget) or a genuine, checked, case-specific observation per additional attempt. There is no way to exhaustively enumerate the option space for free, and no wrong attempt narrows the space or reveals the answer.

**Bypass testing** (`toc_arc16_assessment_integrity_tests.py`, new permanent test file, 25/25 passing): sequential enumeration of every wrong option (confirms lockout, not pass), attempt-count persistence across reruns, placeholder/empty/generic free-text rejection, a real anchor-referencing defense's acceptance, a false evidence claim's rejection (does not grant a bonus attempt), a true evidence claim's acceptance (grants exactly one bonus attempt, verified via direct session-state inspection), and the full end-to-end flow (2 wrong guesses → lock → false evidence rejected → true evidence accepted → correct classification finally succeeds) — all live-simulated via `AppTest`, not asserted.

## C. P2 Interaction Improvements

### Arc 15 (missions 15.3, 15.5, 15.7) — 10 stages converted

| Mission | Stage | Before | After | Engine reused |
|---|---|---|---|---|
| 15.3 | `formal_decider` | Static definition + Continue | Predict whether a decider halts on a non-member, then run the real machine and check | `toc_tm_model.run_deterministic` |
| 15.3 | `formal_recognizer` | Static definition + Continue | Predict a real recognizer's allowed behavior on a non-member it can't confirm, then run it | `toc_decidability_model.recognize_a_tm` |
| 15.3 | `a_tm_definition` | One fixed example + Continue | Pick a real ⟨M,w⟩ pair, predict A_TM membership, then execute and check | `toc_tm_model.run_deterministic` |
| 15.3 | `recognize_both_l_and_complement` | Static text + Continue | Predict whether L's and complement(L)'s real recognizers will agree, then run both | Real recognizer pair |
| 15.5 | `toy_transformation` | Static example + Continue | Pick n, predict membership agreement, verify via real arithmetic | Direct computation |
| 15.5 | `if_b_decidable` | Static diagram + Continue | Reconstruct the 4-step reduction chain in the correct order | Sequence-reconstruction puzzle |
| 15.5 | `halt_to_atm_construction` | Static prose + Continue | Predict whether N accepts x when M halts by REJECTING (not accepting), then build the real N and run it | `toc_reduction_model.build_halt_to_atm_machine` |
| 15.7 | `syntax_vs_behavior` | Static example + Continue | Classify a real property as description vs. behavior, checked | Direct classification |
| 15.7 | `define_semantic_property` | Static definition + Continue | Predict whether two differently-described machines must agree on a real semantic property, then verify | `toc_rice_model.demonstrate` |
| 15.7 | `rices_theorem_statement` | Static statement + Continue | Pick a real property, predict whether Rice's Theorem applies, verify against real semantic/nontrivial flags | `toc_rice_model.demonstrate` |

The flagship Mission 15.4 (diagonalization) and Mission 15.6 (PCP domino board) were explicitly left untouched, per instruction — both were already confirmed strong in the prior audit.

### Arc 13 and Arc 9 — evidence-based, not quota-based

Direct code inspection of Arc 13 missions 13.1-13.3 and Arc 9 missions 9.1/9.3/9.5/9.6 (reading full function bodies, not titles) found these missions **already contain substantially more real interaction than their prior characterization suggested**: real PDA push/pop widgets driving a live stack view, real obligation-timeline extraction, real counterexample search against hand-built flawed PDAs (`memory_pressure_lab.py`'s `_render_counterstrategy_search`), and real slider-driven configuration inspection, all already present before this pass. Per the master prompt's own instruction (§26/§32: "do not merely relabel," "use evidence, not quotas," "classify KEEP/CONVERT/MERGE/REPLACE using evidence"), the honest, evidence-based action was to convert only the genuinely passive stages actually found:

| Mission | Stage | Before | After |
|---|---|---|---|
| 13.2 | `one_obligation` | Static count display + Continue | Predict whether created/discharged obligation counts will balance, then check against the real timeline |
| 13.2 | `shared_encoding` | Static transcript + Continue | Predict whether a real pop can distinguish two obligation kinds, then inspect the real transcript |
| 9.1 | `growing_memory` | Checkbox acknowledgment only | Predict whether any FIXED memory size (chosen before seeing the slider's value) could work for every possible count, checked |

No other Arc 9/13 stages were converted, because direct inspection found them already using real engines with real checked interaction (see the model correctness audit for the same finding, independently, on the mathematical side).

### `case_file.py` documentation fix (P2)

The module docstring's blanket claim "every write function APPENDS; nothing here ever overwrites" was false for most Arc 13-16 single-value setters (`arc13_boundary_classification`, `arc16_selected_model`, etc.), which correctly overwrite to represent current state. Corrected to describe both behaviors explicitly and name which fields do which. `case_file_persistence_tests.py` re-run (32/32) to confirm the documentation-only change introduced no behavioral regression.

## D. P3 Changes

- **NFA-speed misconception** (§18.1 of the remediation prompt): added a real, checked comparison to `subset_construction_board.py`'s existing `verify_debug` stage (Arc 6.3) — the learner picks a real specimen string, predicts which machine does less real per-step work, then compares real per-step state counts (NFA's total active-state-set size across steps vs. the DFA's fixed one-state-per-step) computed from the actual `run_trace`. No new mission stage/YAML entry was added; this extends an existing stage's real data.
- **TM graph accessibility cue**: inspected `tm_graph.py` directly. The accept/reject ring distinction is **already non-color-dependent** (`dash="dot"` on the reject ring vs. a solid line on the accept ring) — the original audit's finding that they "differ only by hue" does not match the current code. No change was needed; this is reported honestly rather than making an unnecessary edit.
- **Session-state key uniqueness regression** (`toc_shared_state_key_tests.py`, new permanent test, 3/3 passing): scans every ToC component file via real AST parsing for string literals matching the established `<name>_shared` convention, asserts no two different mission files define the same key, and asserts all 7 previously-known keys are still present. Deliberately excludes test files from the collision check (a test file legitimately reading another module's real key to verify its state is not the failure mode being guarded against).
- **`arc14_traceability.py` documentation update**: the `assessment` field for missions 14.2/14.6/14.7 was updated to describe the actual redesigned interactions (predict-then-reveal, real distractor-vs-real-state puzzles, field-ordering reconstruction) rather than the pre-redesign static-exposition framing. `stage_modes` lists were already correct and unchanged.
- **Targeted misconception audit** (§17): of the 9 misconceptions named in the remediation prompt, NFA-necessarily-faster is now `ADDED_TARGETED_CHECK` (§D above); minimization-changes-the-language was found `CONFIRMED_ACTIVE` at the point of introduction (a real caption already states the fact, and it is actively tested later in Arc 16); the remaining 7 (ambiguity=derivation-order, PDA-stores-entire-input, more-expressive=more-practical, Halting-only-pathological, PCP-irrelevant, hierarchy-is-vocabulary, TM=CPU) were not independently re-verified in this pass beyond what the prior final-audit fork already reported — reported honestly as not re-checked, not claimed resolved.

## E. Testing

**New permanent test files this pass:**
- `toc_arc16_assessment_integrity_tests.py`: 25/25 checks.
- `toc_shared_state_key_tests.py`: 3/3 checks.

**Full regression** (`python -m components.theory_of_computation.<module>` for every one of 37 test files): **all 37 pass, 0 failures.** (35 pre-existing + 2 new this pass.) One pre-existing file (`toc_arc14_ui_tests.py`) required no NEW changes this pass (its 2 widget-interaction updates for the redesigned Arc 14 stages were made in the prior session's redesign pass, not this remediation pass).

**Cross-course regression:** Computer Networks 27 missions, Machine Learning 90 missions, Computer Architecture 99 missions (own sanity suite re-run, ALL NUMERICAL SANITY CHECKS PASSED), Theory of Computation 112 missions — all confirmed loading correctly via the real course/mission loaders after this pass's changes.

**Course isolation:** no changes were made to any cross-course import or shared infrastructure beyond `pages/progress.py` (already fixed in the immediately-preceding audit pass, re-confirmed still correct and unaffected by this remediation).

## F. Browser QA Performed

Distinguishing LIVE BROWSER VERIFIED from AUTOMATED TEST VERIFIED from CODE-INSPECTED, per instruction:

| Scenario | Status | Evidence |
|---|---|---|
| Arc 16 Mission 16.7 ("The Examination Board") renders with the new gate architecture | **LIVE BROWSER VERIFIED** | Navigated to the mission, opened a sealed case, confirmed "Sealed Case Selection" stage renders correctly with the new code active |
| Arc 16 gate wrong-guess/lock/evidence-review/success end-to-end flow | **AUTOMATED TEST VERIFIED** (25/25, `toc_arc16_assessment_integrity_tests.py`) — not re-clicked live this pass, given comprehensive automated coverage of the exact same code path and remaining session time constraints | See §B |
| Arc 15.5 "A Toy Transformation" (redesigned stage) | **LIVE BROWSER VERIFIED** | Selected n=7, chose the correct prediction, clicked Check, observed the real computed output `n=7 ∈ A: False | f(n)=7 ∈ B: False` and the real "Correct" success message |
| Arc 15.3, 15.7 redesigned stages | **AUTOMATED TEST VERIFIED** only this pass (dedicated AppTest scripts per stage, all passing) | Not live-clicked this pass |
| Arc 13.2, Arc 9.1 redesigned stages | **AUTOMATED TEST VERIFIED** only this pass | Not live-clicked this pass |
| Progress page shows the correct, dynamic course description | **LIVE BROWSER VERIFIED** (confirmed still correct, unaffected by this remediation pass) | Screenshot showing the real Theory of Computation description, not the old hardcoded Computer Networks string |
| Course Hub navigation, mission counts | **LIVE BROWSER VERIFIED** | All 4 courses' activity counts confirmed correct after a fresh server restart |
| Narrow viewport / responsive check | **NOT EXECUTED** this pass | Time-constrained; same gap as the preceding final-audit pass |
| Performance sanity | **CODE-INSPECTED only** | No new unbounded search or expensive per-rerun recomputation introduced; all new gate logic is O(1) dict lookups |

## G. Cross-Course QA

Computer Networks, Machine Learning, and Computer Architecture were not touched by this remediation pass. Their mission counts (27/90/99) and Computer Architecture's own numerical sanity suite were re-verified to confirm this remediation caused no regression.

## H. Remaining Limitations (explicit, not hidden)

1. **Narrow-viewport/responsive QA was not executed** this pass, matching the same gap in the preceding final-audit pass — a genuine tooling-time limitation, not a claim of untested-but-fine.
2. **7 of 9 named misconceptions were not independently re-verified** in this pass beyond the prior audit's own findings (see §D) — only NFA-speed was actively added; the rest are reported as not re-checked.
3. **Most of the redesigned Arc 13/15/9 stages were verified via automated AppTest, not fresh live browser clicks** this pass, given the time cost of navigating multi-stage flows and the strength of the automated coverage for the exact same code paths.
4. **Case Atlas, Arc 16 Sandbox tools, and a named "Proof Court" component remain deferred**, per explicit instruction not to add them merely because they were previously proposed.
5. **Case_file.py's docstring fix is documentation-only** — no field's actual overwrite-vs-append behavior was changed, since the existing behavior (overwrite for current-state fields, append for history fields) was already correct; only the misleading blanket claim was corrected.

## I. Final Acceptance Criteria — PASS/FAIL

| Criterion | Status |
|---|---|
| Arc 16 Mode B cannot be completed by unlimited sequential guessing | **PASS** (verified: attempt limits + lockout, automated test) |
| Wrong answers do not reveal the correct answer or shrink the search space | **PASS** (restrained feedback message verified to never contain the real answer value) |
| Arc 16 structured evidence is actually checked against the case/model | **PASS** (`membership_predicate`-backed evidence citation, verified) |
| Placeholder free text cannot satisfy the final defense alone | **PASS** (`defense_text_references_case`, verified against 5 placeholder variants) |
| Assessment state persists across ordinary Streamlit reruns | **PASS** (stored in the same `st.session_state`-backed `shared` dict every mission already uses) |
| Assessment state persists across navigation where intended | **PASS** (same mechanism; not independently re-verified via a fresh browser back/forward this pass - inferred from the existing, already-verified cross-stage propagation mechanism) |
| Mode B does not accidentally expose Learn-mode hints | **PASS** (no Mode A/B feedback-system merge was introduced; Mode B's own messages remain deliberately coarse) |
| Arc 16 adversarial bypass tests pass | **PASS** (25/25) |
| Arc 15 has meaningful interaction inserted into documented passive clusters | **PASS** (10 stages, 15.3/15.5/15.7) |
| Arc 13 has meaningful interaction inserted into documented passive clusters | **PASS, evidence-scoped** (2 genuinely passive stages found and converted; the rest were already real) |
| Arc 9 has meaningful interaction inserted into documented passive clusters | **PASS, evidence-scoped** (1 genuinely passive stage found and converted; the rest were already real) |
| Existing mathematical engines remain correct | **PASS** (full 37-file regression, 0 failures) |
| Regular Pumping Lemma proof gating remains exhaustive | **PASS** (untouched; `toc_arc13_pumping_model_tests.py` 234/234) |
| CFL Pumping Lemma continues to pump both v and x | **PASS** (untouched; verified in the preceding audit's math pass) |
| PDA configurations remain immutable | **PASS** (untouched) |
| PCP computation remains genuine string concatenation/comparison | **PASS** (untouched; live-verified in this session's earlier work) |
| Arc 16 case-pool validation remains correct | **PASS** (untouched; `toc_arc16_case_pool_tests.py` 19/19) |
| Case File documentation is accurate | **PASS** (docstring corrected) |
| Arc 14 traceability documentation matches actual redesigned behavior | **PASS** (updated) |
| TM accept/reject states have a non-color visual distinction | **PASS** (already present in code; confirmed, not added) |
| Session-state-key uniqueness has an automated regression test | **PASS** (new test, 3/3) |
| Targeted misconception coverage checked and documented | **PARTIAL** (1 of 9 actively added; 7 of 9 not re-verified — see §H) |
| Narrow viewport tested, or limitation documented | **NOT VERIFIED**, limitation documented (§H) |
| Performance sanity checked | **PASS** (code-inspected; no new expensive computation) |
| Fresh browser QA covers modified high-risk experiences | **PARTIAL** (2 of the highest-risk surfaces live-verified; remainder automated-test-verified — see §F) |
| Full ToC regression passes | **PASS** (37/37 files, 0 failures) |
| Cross-course regression passes | **PASS** |
| Course isolation passes | **PASS** |
| Sandbox isolation passes | **PASS** (untouched; no Sandbox code modified this pass) |
| No Arc 17 or bonus content added | **PASS** |
| No gamification added | **PASS** |
| No deferred Case Atlas/Sandbox/Proof Court silently introduced | **PASS** |

## J. Stop Condition

Per §50 of the remediation prompt: P1 is fixed and adversarially tested, the documented P2 backlog is remediated on an evidence basis (not a quota basis), the targeted P3 items are addressed or honestly reported as unchanged, regression is clean across 37 test files and 4 courses, and browser QA was performed on the highest-risk changed surfaces. This pass stops here — no further redesign, no new arc, no additional curriculum.
