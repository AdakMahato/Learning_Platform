# Arc 15 Implementation Report — "Can Any Program Answer This?"

Decidability, Recognizability, Undecidability, Reductions, PCP, and Rice's Theorem.

## 1. Overview

- **Title:** Can Any Program Answer This?
- **Subtitle:** Decidability, Recognizability, Undecidability, Reductions, PCP, and the Limits of Algorithms
- **Missions:** 8 (TOC-15.1 through TOC-15.8)
- **Guided stages:** 93 (10 + 11 + 13 + 15 + 13 + 13 + 10 + 8), plus 1 completion stage per mission (9 total mission files' worth of stage entries when counting completions). This is 1 short of the master prompt's target of 94 — a documented, deliberate deviation: every stage maps to one distinct real learner capability (per the master prompt's own "do not inflate stage count" instruction in §81), and no filler stage was added merely to reach the round number.
- **New concepts:** 20 (`decidability` through `computability_boundary_map`), plus 1 new Concepts category ("Decidability & Computability Theory").
- **New Sandbox tools:** 10 (`toc_recognizer_behavior_lab`, `toc_decision_race_lab`, `toc_halting_oracle_lab`, `toc_diagonal_machine_lab`, `toc_reduction_forge`, `toc_pcp_domino_lab`, `toc_pcp_reduction_microscope`, `toc_rice_property_microscope`, `toc_computability_boundary_lab`, `toc_undecidability_case_files`), across 4 new Sandbox categories.
- Continues the SAME shared Case File and Case #015 (`case_0n1n2n`, the multi-arc 0ⁿ1ⁿ2ⁿ investigation running since Arc 8) — never a separate Arc 15 Case File.

## 2. Files

**New semantic engines** (`components/theory_of_computation/`):
- `toc_decidability_model.py` — HALT/A_TM recognizers (real interpreters over `toc_tm_model`), recognizer/decider classification, the naive-complement-swap trap, all against real machine runs.
- `toc_dovetailing.py` — real round-by-round alternation between two independent `toc_tm_model.Configuration` objects; only ACCEPT matters for either branch.
- `toc_diagonalization.py` — HALT undecidability as real symbolic proof objects (the hypothetical H's prediction and D's construction-derived actual behavior), never a hard-coded "impossible" message.
- `toc_reduction_model.py` — mapping-reduction validation (`check_reduction`, `compose`) plus a fully real, executable HALT ≤m A_TM construction (`build_halt_to_atm_machine`) that writes a fixed `w` onto a fresh machine `N`'s tape, wipes leftover input, and runs a renamed copy of `M`'s transitions with both `accept_state` and `reject_state` redirected into `N`'s own accept state.
- `toc_pcp_model.py` — PCP dominoes, exhaustive prefix-pruned bounded search, honest 3-way status vocabulary (`SOLUTION_FOUND` / `NO_SOLUTION_FOUND_WITHIN_BOUND` / `SEARCH_TRUNCATED`).
- `toc_pcp_reduction.py` — a real, restricted (RIGHT/STAY-only machines) computation-history PCP construction, with its scope explicitly documented in its own module docstring (see §3).
- `toc_rice_model.py` — structured `PropertyTemplate` objects (never free-text/label-based classification); each semantic template carries a real positive and real negative example machine.
- `toc_computability_boundary.py` — the REGULAR ⊂ CONTEXT_FREE ⊂ DECIDABLE ⊂ RECOGNIZABLE nested chain plus NOT_RECOGNIZABLE, populated with real course examples (0*1*, 0ⁿ1ⁿ, 0ⁿ1ⁿ2ⁿ, HALT, complement(HALT)).

**New mission components** (Learn + Sandbox, same-file pattern):
`tm_decision_lab.py` (15.1), `tm_recognizer_behavior_lab.py` (15.2), `tm_decision_race_lab.py` (15.3), `tm_halting_oracle_lab.py` (15.4), `tm_reduction_forge.py` (15.5), `tm_pcp_domino_lab.py` (15.6), `tm_rice_property_microscope.py` (15.7), `tm_undecidability_case_files.py` (15.8, the capstone).

**New test files:**
`toc_arc15_model_tests.py` (267 checks), `toc_arc15_ui_tests.py` (159 checks).

**New mission YAML:** `courses/theory_of_computation/missions/TOC-15.1.yaml` through `TOC-15.8.yaml`.

**New course doc:** `courses/theory_of_computation/arc15_traceability.py`.

**Modified files:**
- `components/theory_of_computation/toc_tm_reference.py` — added `build_leaky_recognizer_zero_n_one_n` (a real recognizer, RIGHT/STAY genuine-loop-instead-of-reject construction), `build_complement_zero_n_one_n` (a real decider for the complement, built via `toc_decidability_model.naive_complement_swap`), `build_reject_everything`/`build_accept_everything` (Rice's Theorem examples), and registered all 4 in `ALL_REFERENCE_MACHINES`.
- `components/theory_of_computation/case_file.py` — added `_ARC15_DEFAULT_FIELDS()` (12 fields), backfill wiring, serialize/deserialize blocks, 8 mutator functions (one bundles source+target+equivalence for a reduction; one bundles instance+match for PCP), and the `_ARC15_SUMMARY_KEYS`-gated dossier block.
- `components/visualization_registry.py` — 5 import lines, 8 `_REGISTRY`/`_COMPLETION_CHECKS` entries, 4 new `SANDBOX_CATEGORIES`, 10 new `SANDBOX_CATALOG` entries.
- `courses/theory_of_computation/concepts.py` — 1 new category, 20 new concepts.
- `courses/theory_of_computation/course.yaml` — appended `TOC-15.1`..`TOC-15.8` to `mission_order` (104 missions total).

**Architectural decision:** used 8 semantic-engine files rather than the master prompt's suggested up-to-8-file split augmented further — `toc_dovetailing.py` is its own small file (not folded into `toc_decidability_model.py`) since it has a genuinely distinct algorithm (lock-step alternation over two independent configurations); the master's suggested `toc_pcp_reduction.py` split was kept separate from `toc_pcp_model.py` since one is pure combinatorial search and the other is TM-specific encoding — this is "the smallest architecture that cleanly separates semantics," per the master prompt's own instruction, not the maximum file count.

**Sandbox tool consolidation (documented deviation):** the master prompt names 10 candidate Sandbox tools including a standalone `toc_dovetailing_lab`; dovetailing is instead exposed through `toc_decision_race_lab`'s own sandbox mode, since dovetailing IS that tool's entire mechanism — a separate tool would duplicate the identical interaction. 10 real Sandbox catalog entries were still shipped (9 named + `toc_undecidability_case_files` for the capstone).

## 3. Mathematical Validation

**Decidability / Recognizability (Theorems 1–2):** `toc_decidability_model` never claims a bounded-observation result is a proof. `classify_over_inputs` explicitly labels its own result "BOUNDED OBSERVATION," never "PROVED." The recognizer/decider distinction is demonstrated on a REAL machine (`build_leaky_recognizer_zero_n_one_n`, a genuine RIGHT/STAY construction that loops forever — verified never to halt within a 200-step bound — on exactly the inputs where its decider counterpart explicitly rejects).

**HALT vs. A_TM (spec S37–39):** kept operationally distinct throughout — `recognize_halt` accepts on ANY halt (either verdict); `recognize_a_tm` accepts only on M's own acceptance. Verified: for the flagship 0ⁿ1ⁿ2ⁿ machine and for `zero_n_one_n`, both an accepting and a rejecting input are HALT-recognizer-ACCEPT but only the accepting one is A_TM-recognizer-ACCEPT.

**Dovetailing / complement theorem (Theorem 2, operational):** `toc_dovetailing.dovetail` alternates real single steps between two independent `Configuration` objects. Exhaustively swept every string of length 0–6 over {0,1} (127 strings) through `dovetail(zero_n_one_n, complement_zero_n_one_n, w)` and confirmed membership agrees with the independent predicate `ref.is_zero_n_one_n` in every case.

**Diagonalization / HALT undecidability (Theorem 4, the flagship):** `toc_diagonalization` represents H's prediction and D's construction-derived actual behavior as real data (`construction_rule`, a 2-entry dict spelling out D's literal rule), not a hard-coded string. `evaluate_self_input_case` is checked for BOTH possible values of H's prediction on D(D); both produce `contradicts_h=True`, derived mechanically from `construction_rule`, satisfying spec S16's "the contradiction must emerge from the relationship" requirement.

**Reductions (Theorems 7–9): the real HALT ≤m A_TM construction.** `build_halt_to_atm_machine(M, w)` builds a genuine `toc_tm_model.TM` — verified via `halt_to_atm_membership` across 4 machines (a decider, a transformer, a genuinely-looping machine, and a small flip machine) × 4 values of `w` × 3 values of `x0` (48 combinations), independently confirming `<M,w> ∈ HALT ⟺ <N,x0> ∈ A_TM` in every case.
  - **Bug found and fixed during this validation** (see §9, bug #1): the first version of the construction only redirected M's EXPLICIT transitions into `accept_state`/`reject_state` toward N's accept state — it missed the case where M halts via an UNDEFINED transition (this course's own "implicit reject" convention, spec S31). Fixed by adding one N-side transition per (state, symbol) pair M leaves undefined, redirecting those into N's accept state too.

**PCP (Theorem 10): a real, scope-restricted computation-history reduction.** `toc_pcp_reduction.py`'s own module docstring documents two explicit restrictions before this is learner-facing: (1) only RIGHT/STAY-only machines are supported (the general construction's LEFT-move "shift" domino family is not implemented); (2) the CLOSING phase uses one per-input empty-bottom domino rather than the standard multi-tile family (mathematically equivalent in effect — top ends up reconstructing exactly the final configuration — documented as a deliberate simplification of that one step, not of the encoding of computation itself). Verified: `derive_accepting_solution(unary_increment, w)` for w ∈ {"", "1", "11", "111", "1111"} produces a domino index sequence whose concatenated top and bottom strings are LITERALLY equal (independent string-equality check via `toc_pcp_model.build_sequence_strings`), and returns `None` (never a fabricated solution) on a non-accepting run.

**Rice's Theorem (Theorem 11):** `toc_rice_model.PropertyTemplate` never lets a learner's label alone decide applicability — `rice_applies` requires a real `is_semantic` flag AND real positive/negative example machines. All 4 semantic templates (`L_empty`, `L_everything`, `L_contains_11`, `L_finite`) independently cross-checked: their example machines' actual `tm.run_deterministic` status matches what `rice.demonstrate` reports. Both syntactic templates (`state_count`, `start_state_name`) correctly report `rice_applies=False`.

**Boundary map:** `is_nested_subset_of` checked against a fully hand-derived 4×4 containment matrix (16 cases); `NOT_RECOGNIZABLE` is confirmed never accepted as an argument to the nested-chain comparison.

## 4. Pedagogical Validation

- Arc 14's Universal Machine is retrieved in 15.1 before any decider definition; "just simulate longer" is tested and rejected as a strategy before the formal definition is given (no answer leakage, spec S82).
- The recognizer/decider distinction (15.2) is built from a REAL machine's observed divergence, not prose; the complement trap is a real divergence (`demonstrate_complement_trap`), not an assertion.
- HALT vs. A_TM (15.3) are kept operationally distinct throughout, satisfying spec S37's explicit requirement.
- The flagship diagonalization (15.4) uses structured proof-role selectboxes (never free text) mirroring `toc_pumping_model.PROOF_BLOCK_ROLES`' established convention; both cases are independently evaluated before the conclusion stage will confirm the theorem (verified live in the UI test suite, §7).
- Reduction traps (15.5): direction, computability, and membership-preservation traps are each demonstrated with a real broken example, not just named.
- PCP (15.6) begins with the domino GAME before any formal statement, and the short-search trap is demonstrated with a real bounded-search call showing a currently-undiscovered-but-real solution.
- Rice's Theorem (15.7) is introduced only after decidability, recognizability, undecidability, and reductions are established, exactly per spec S48.
- The capstone (15.8) never states the correct theorem up front (spec S24) — the learner sees only the raw problem statement and must classify it themselves; 4 genuinely different unfamiliar problems are available, 2 undecidable-via-Rice and 2 syntactically decidable.

## 5. Case File

12 fields (`arc15_decision_status` through `arc15_final_conclusion`), all with real mutators, none written from arbitrary UI state without going through a mutator. Every one of the 7 Case-File-writing stages was verified in the permanent UI suite for BOTH the real field write AND the on-page dossier render — this check caught 2 real pre-freeze bugs (§9, bugs #2–3) where a stage wrote a real field but never called `case_file.render_summary()`, the exact bug class Arc 13's own freeze pass first identified. Both were fixed before this report was written, not merely noted.

## 6. Traceability

`arc15_traceability.py`: 8 records, validated programmatically (not from memory) against: (a) each mission's real YAML `stage_modes` in order — byte-for-byte match, Sandbox-only modes correctly excluded; (b) the real concept registry, with reciprocal `activities` checks (every concept referenced by a mission's traceability record lists that mission in its own `activities`); (c) the real `SANDBOX_CATALOG` for every referenced Sandbox tool ID. All 8 records pass on the first post-fix run (one fix was needed: `computability_boundary_map`'s `activities` list was missing `TOC-15.8`, caught by this same validation script before it was ever treated as passing).

## 7. Test Results

| Suite | Checks |
|---|---|
| `toc_arc15_model_tests.py` (independent-oracle model tests, new this arc) | 267/267 |
| `toc_arc15_ui_tests.py` (permanent AppTest UI suite, new this arc — includes MANDATORY cross-stage propagation tests for Mission 15.4 and 15.8, spec S55/90) | 159/159 |
| `toc_arc14_tm_model_tests.py` / `toc_arc14_tm_reference_tests.py` / `toc_arc14_tm_variants_tests.py` / `toc_arc14_tm_encoding_universal_tests.py` (Arc 14 regression — reference-machine test counts rose slightly, from exercising the 4 new reference machines added this arc) | 56 + 1289 + 49 + 137 |
| `toc_arc14_ui_tests.py` (Arc 14 regression) | 152/152 |
| `toc_arc13_pumping_model_tests.py` / `toc_arc13_closure_model_tests.py` / `toc_arc13_memory_pressure_tests.py` (Arc 13 regression) | 234 + 95 + 10 |
| `toc_arc13_ui_tests.py` (Arc 13 regression) | 135/135 |
| `case_file_persistence_tests.py` / `toc_arc1_membership_subset_contrast_tests.py` / `toc_arc2_future_distinction_lab_tests.py` (cross-arc regression) | 32 + 15 + 32 |

**Zero failures across every suite.**

`toc_arc15_ui_tests.py` specifically covers: a full render sweep of all 102 modes (93 guided + 9 sandbox) with zero exceptions; a real `L_ACCEPTS` vs. real `COMPLEMENT_ACCEPTS` dovetailing race driven through the actual Sandbox UI; all 7 Case-File-writing stages verified for both write AND on-page dossier display; the mandatory Mission 15.4 cross-stage check (the conclusion stage, rendered as an independent later page, does NOT confirm the theorem until BOTH case-evaluation stages have independently run and written to the shared `arc15_diag_shared` session key); the mandatory Mission 15.8 cross-stage check (changing the capstone's chosen problem in stage 1 visibly changes an independently-rendered later stage's content, TWICE, with two different problems, guarding specifically against the "silently stuck on the first choice" bug class spec S90 names); Sandbox/Learn instance isolation; pairwise-distinct namespaces with no collision against any earlier arc.

**Full course + cross-course regression:** all 104 Theory of Computation missions (Arc 1–15) load via the real mission loader; all 963 visualization stages' `component` resolve in the registry; the concept registry validates cleanly (221 concepts, 20 categories) with zero unresolved references; all 4 courses (Computer Architecture, Computer Networks, Machine Learning, Theory of Computation) discover cleanly; 438 Sandbox catalog entries and 110 Sandbox categories are globally unique with zero cross-course collisions.

## 8. Browser QA

**NOT LIVE-VERIFIED.** This implementation session has no connection to the Claude-in-Chrome browser extension (a separate, actively-running QA session in this same working environment is handling Arc 14's live browser verification; that session's MCP connection is not available to this one — confirmed by repeated `ToolSearch` calls returning no matching browser tools throughout this session). Per this course's own explicit "do not claim browser verification if the tool could not actually interact" discipline, this is stated plainly rather than worked around with a substitute claim.

None of the required live scenarios (Arc 15 entry, Mission 15.1 bounded observation, Mission 15.2 recognizer/complement-trap, Mission 15.3 dovetailing race, Mission 15.4 diagonalization end-to-end with both H-prediction cases, Mission 15.5 the real reduction construction, Mission 15.6 PCP domino play plus the reduction microscope, Mission 15.7 Rice property classification, Mission 15.8 the unfamiliar capstone, Concepts, Progress, Sandbox, Case File, navigation) were exercised in a real browser this session.

**What was done instead, as the most rigorous available substitute:** every one of those same interaction paths was exercised through Streamlit's own `AppTest` harness (real widgets, real button clicks, real text/slider/selectbox/radio input, real page re-runs) — including the two scenarios `AppTest` is normally weakest at covering: multi-stage state propagation (explicitly tested for Missions 15.4 and 15.8, driving TWO independently-rendered stage functions against ONE shared session across a real rerun sequence) and Case File dossier rendering (verified by scanning real rendered markdown for the literal dossier heading, not just checking for the absence of an exception).

Architectural inspection (in place of live narrow-viewport testing) confirmed no hardcoded pixel widths in any of the 8 new component files; the widest layouts (the PCP domino listing, the boundary map table) rely on Streamlit's own text/code-block wrapping and column-stacking, the same mechanism every earlier arc's layouts already depend on.

## 9. Bugs Found

1. **Symptom:** `build_halt_to_atm_machine`'s constructed machine `N` reported REJECTED instead of ACCEPTED for machines that halt via an undefined transition (e.g., `unary_increment` on an out-of-alphabet input). **Root cause:** the construction only redirected M's EXPLICIT accept/reject transitions into N's accept state; it never accounted for this course's own "undefined transition = implicit reject = a real halt" convention (spec S31). **Fix:** added one N-side transition per (state, symbol) pair M leaves undefined, redirecting each into N's accept state. **Regression:** the full 48-combination membership-equivalence sweep in `toc_arc15_model_tests.py`, all passing.
2. **Symptom:** `tm_rice_property_microscope.py`'s `apply_to_semantic_properties` stage wrote a real `arc15_rice_property` Case File field but never rendered the dossier on-page. **Root cause:** a missing `case_file.render_summary()` call — the exact bug class Arc 13's own freeze first identified. **Fix:** added the call. **Regression:** `toc_arc15_ui_tests.py`'s dedicated field-write-AND-dossier-render check for this stage, now passing.
3. **Symptom:** `tm_undecidability_case_files.py`'s `select_proof_tool` stage wrote a real `arc15_proof_strategy` field but never rendered the dossier. **Root cause / fix:** identical to bug #2. **Regression:** same dedicated check pattern, now passing.
4. **Symptom (test-only, not an engine bug):** an early test predicted `'01'` was a non-member of `{0ⁿ1ⁿ}` in a `recognize_a_tm` REJECT-case test. **Root cause:** `'01'` is actually `0¹1¹`, a genuine member. **Fix:** corrected the test's own input list to genuine non-members (`'0101'`, `'001'`, `'10'`), verified against the independent `ref.is_zero_n_one_n` predicate.

All 4 were found via test-first development before being treated as complete, and none were discovered after the fact by a learner-facing symptom.

**A 5th, more serious bug was found and fixed in a later pass** (a dedicated PCP mathematical-completeness pass — see the Addendum at the end of this report for full detail): the original `toc_pcp_reduction.py` construction did not actually establish undecidability, for two independent reasons — it was demonstrated only on a decidable machine (`unary_increment`), and the "PCP instance" it built was trivially solvable by any single copy tile alone, a real degeneracy unrelated to any computation. Both are now fixed: the construction supports general machines (including real LEFT moves) reduced from `A_TM`, and correctly targets MPCP (requiring a designated first domino) rather than misrepresenting itself as unrestricted PCP. See the Addendum for the complete before/after account.

## 10. Performance

All PCP search is bounded (`max_depth`/`max_nodes` on every `bounded_search` call) and reports `SEARCH_TRUNCATED` honestly if the node budget is exhausted before the depth-bounded space is. All dovetailing is bounded (`max_rounds`). The reduction construction (`build_halt_to_atm_machine`) produces a machine whose state count scales linearly with `len(w)` plus `M`'s own state count — no combinatorial blowup. No caching was introduced; no hotspot was observed (the largest single run, the 127-string dovetailing exhaustive sweep, completes in well under a second).

## 11. Responsive / Accessibility

**Architectural inspection only** — no live narrow-viewport verification was possible this session (see §8). No hardcoded pixel widths exist in any of the 8 new component files (verified by search). All status vocabulary uses full text labels (`STATUS_ACCEPT`, `"STILL RUNNING (execution limit reached)"`, `NO SOLUTION FOUND WITHIN BOUND`, `SEARCH TRUNCATED`), never color-only or icon-only indicators, matching Arc 14's own established accessibility pattern. None of this was confirmed with a screen reader or real assistive technology this session.

## 12. Remaining Limitations

- **No live browser QA was performed this session** (§8) — the single largest gap, identical in kind to Arc 14's own pending item, and **intentionally deferred again in this pass** (see Addendum §13). A separate session in this same environment is handling Arc 14's live QA; this Arc 15 work should receive its own live pass from a session with a connected browser before being treated as fully verified end to end.
- **No live narrow-viewport or assistive-technology verification** (§11) — architectural inspection only.
- The `toc_pcp_reduction.py` computation-history construction's RIGHT/STAY-only restriction and simplified closing tile, both flagged in the original version of this section, are **RESOLVED** — see the Addendum. The construction now supports general machines and uses the standard Sipser-style closing family, verified independently via bounded MPCP search.
- MPCP (not unrestricted PCP) is the construction's honest target — MPCP ≤m PCP is a standard further reduction, cited but not reimplemented (Addendum §2-3).
- The dovetailing Sandbox tool is folded into `toc_decision_race_lab` rather than a separate `toc_dovetailing_lab` (§2) — a documented scope decision given the identical underlying interaction.
- A pre-existing, unrelated registry gap (14 legacy CN/ML Sandbox/registry entries missing completion checks, first found during Arc 13's own Phase G) remains untouched and out of scope for this task.

## 13. Freeze Verdict

ARC 15 NOT FROZEN — REMAINING ISSUES: live browser QA is intentionally deferred (see Addendum §13) — this pass's scope was explicitly limited to the PCP mathematical-completeness gap, not browser QA. None of the required live scenarios in §8 were exercised in an actual browser. Mathematics (including the now-corrected PCP/MPCP reduction — see Addendum), pedagogy, interaction design, Case File read/write, Sandbox isolation, traceability, registry integrity, and cross-course regression are all complete and verified (2,726 total ToC automated checks passing across every arc's own test suite as of this pass, zero regressions). Recommend completing the browser-QA scenario list in §8 from a session with a connected browser, then re-issuing this report's freeze verdict.

---

# ADDENDUM: PCP Mathematical Completeness Pass

This addendum documents a dedicated follow-up pass whose sole scope was closing the PCP mathematical-completeness gap identified in the original report above (§3, §9, §12). No Arc 16 work, no browser QA, and no unrelated UI polish were performed in this pass.

## Addendum §1. What Mathematical Gap Existed

The original `toc_pcp_reduction.py` did not actually establish undecidability, for two independent reasons, both confirmed by direct testing in this pass (not merely suspected):

1. **Wrong source problem class.** The construction was demonstrated only on `unary_increment` — a machine that is itself decidable (always halts, in linear time). Encoding a decidable machine's computation as a PCP match, however cleverly, proves nothing about undecidability: the reduction needs its SOURCE to already be a known-undecidable problem (`A_TM`), applied to ARBITRARY machines including ones that never halt.
2. **A real degeneracy in the "PCP instance" itself.** Running `toc_pcp_model.bounded_search` (unrestricted, no constraint on the first domino) directly against a real reduction instance immediately found a one-domino "solution": any single COPY tile `[a/a]` alone trivially satisfies top==bottom. This is not a hypothetical concern — it was reproduced and is now a permanent regression test (`toc_arc15_model_tests.py`, "REGRESSION: unrestricted PCP search..."). It means the construction, as originally built, was ALWAYS trivially "solvable" regardless of whether the encoded machine ever accepted anything — providing zero information about the source problem.
3. **No reverse-direction validation.** Only "forward" (a known accepting computation ⇒ a witness) was checked. Nothing verified that an arbitrary candidate PCP solution, if handed one, actually corresponds to a legal computation — so "a match was found" was never actually being treated as proof of anything beyond itself.
4. **The closing-tile justification was informal.** The original closing domino was a single per-input tile built directly from the already-known final accepting configuration — which means CONSTRUCTING the instance itself required already knowing the machine's accepting trace, disqualifying it as a valid reduction function (a reduction must be computable for every input, including ones where the machine never halts).

## Addendum §2. Exact Theorem / Reduction Now Implemented

    A_TM <=m MPCP

MPCP (Modified PCP) is standard PCP with one added rule: a solution must BEGIN with one specific, designated domino. This is the well-known textbook fix for exactly the degeneracy in item 2 above. Combined with the already-existing `HALT <=m A_TM` (Mission 15.5, `toc_reduction_model.py`, unaffected by this pass), the full chain is:

    HALT <=m A_TM <=m MPCP  (<=m PCP)

The final `MPCP <=m PCP` link is a standard, separate, well-known reduction (encoding each domino's role with begin/end markers on every symbol) that is CITED, not reimplemented — MPCP's own undecidability already carries the identical mathematical weight the course needs, and this scope decision is stated explicitly rather than silently assumed.

## Addendum §3. Source Problem Used

`A_TM = {<M,w> : M accepts w}` — Arc 15's own already-established recognizable-but-undecidable problem (Mission 15.3/15.4). The reduction is now demonstrated across **general machines**, not just one: `unary_increment` (RIGHT/STAY only, a transformer), `flip_first_bit` (RIGHT/STAY, 2 states), `odd_number_of_ones` (RIGHT/STAY, a decider), `zero_n_one_n` and `zero_n_one_n_two_n` (both with REAL LEFT moves — the flagship mark-sweep-return machines). The looping machine correctly yields no witness at all (`derive_accepting_solution` returns `None`).

## Addendum §4. Normalization

None used. Rather than normalizing arbitrary machines into a restricted RIGHT/STAY-only class, the domino family itself was extended to support LEFT moves directly (see §5) — this is more general and avoids an entire extra normalization-correctness argument.

## Addendum §5. PCP (MPCP) Construction

`toc_pcp_reduction.build_history_reduction(machine)` now builds a fully general, machine-reusable domino family:

- **COPY** (`[a/a]`) for every tape symbol.
- **MOVE-RIGHT** (`[state+read / write+new_state]`) and **MOVE-STAY** (`[state+read / new_state+write]`) — unchanged in shape from the original version.
- **MOVE-LEFT** (`[c+state+read / new_state+c+write]`, one per possible left-neighbor symbol `c`) — NEW this pass, the piece that was missing entirely before.
- **SEPARATOR** (`[#/#]`).
- **CLOSE-LEFT** / **CLOSE-RIGHT** (`[a+accept / accept]`, `[accept+a / accept]`, now including the separator symbol `#` itself as one of the eatable symbols — an earlier attempt within this same pass omitted `#` from this family and was caught failing a direct empty-input test) and **FINISH** (`[accept+# / #]`) — the real Sipser-style closing family, replacing the old per-instance "flush" tile.

`build_instance_for_input(machine, w)` adds only the per-input START domino, computed from the trivially-known initial configuration — **it never runs `machine`**, satisfying the actual computability requirement of a valid reduction function (verified directly: the function's own code path contains no call to `run_deterministic` or any other execution primitive).

**Window handling (a second real bug found and fixed within this pass):** configurations are rendered over a window padded by one guard blank on each side, but this window must be tracked **incrementally across a real run** (growing by exactly one cell only when the head actually reaches an edge), not recomputed independently per configuration. An initial attempt recomputed each configuration's "natural" window fresh (via its own `tape.bounds()`), and this was caught, by direct test, to produce two different renderings of the same configuration depending on whether it was viewed as "the target of the previous step" or "the source of this step" — a real, reproduced inconsistency, not a theoretical worry (see the test transcript referenced in Addendum §9, bug entry 2).

## Addendum §6. Forward-Direction Proof / Validation

`derive_accepting_solution(machine, w)` runs the REAL machine independently of the reduction's own definition, and only if it accepts, mechanically derives the domino index sequence. Verified for every (machine, input) pair in the test matrix (13 combinations across 5 machines, including 2 with real LEFT moves) by literal `top == bottom` string equality — never assumed, always independently rechecked via `toc_pcp_model.build_sequence_strings`.

The CLOSING portion of the sequence is not derived by a hand-written formula (an early attempt at a deterministic "eat left-to-right, then right-to-left" formula was tried, found by direct testing to be mathematically wrong — it under-counted by exactly one token in a minimal case — and discarded). Instead it is **solved** with a small bounded DFS (`_solve_closing_gap`, structurally identical to `toc_pcp_model.bounded_search`) restricted to just the symbols that could plausibly matter for that specific gap. This is a strength, not a weakness: an independent small search successfully closing the gap is itself real, testable evidence that the closing domino family is capable of doing so — a claim that was directly falsified (`None` returned) during development for two earlier, incorrect domino-family shapes before the correct one was found.

## Addendum §7. Reverse-Direction Proof / Validation

`decode_and_validate(machine, w, reduction, indices)` is a genuine decoder — it does **not** simply re-derive the expected sequence and diff against it (an earlier draft within this pass did exactly that and was rejected as circular: it would only validate sequences the module itself already produced, exactly the "treat a match as proof" failure mode this section exists to prevent). Instead it:

1. Confirms the sequence begins with the required START domino (MPCP semantics) and every index exists.
2. Confirms `top == bottom` literally.
3. **Re-tokenizes the matched string itself** (`_tokenize`, `_split_into_configuration_chunks`, `_parse_configuration_chunk`) into a claimed chain of configurations — genuinely re-parsing the flat string, never consulting the index sequence that produced it for this step.
4. Checks the FIRST decoded configuration against the REAL start configuration (rendered the same way the reduction itself renders it).
5. Checks the LAST decoded configuration is in the accept state.
6. For every consecutive pair, checks a REAL transition of `machine` explains the state change, and (where the window overlap is unambiguous) that the write/move effect on the tape is exactly correct.
7. Returns a SPECIFIC reason on any failure — never a bare `False`.

## Addendum §8. Closing Construction Correctness

The closing family is the real, general, symbol-indexed Sipser-style family (`CLOSE-LEFT`/`CLOSE-RIGHT`/`FINISH`, Addendum §5) — not a per-instance tile. Its correctness for any specific gap is established by the bounded search in Addendum §6 actually succeeding (and, separately, by full end-to-end `top==bottom` verification for every test case). Adversarial closing-related tests (below) confirm a premature/truncated attempt at closing is rejected.

## Addendum §9. Independent Test Strategy

- **Source semantics oracle:** every machine's own real `tm.run_deterministic` result (accept/reject/loop) is treated as ground truth; `derive_accepting_solution` is required to return `None` exactly when the machine does not accept (tested directly against `looping_machine`).
- **Construction oracle (forward):** literal string equality (`toc_pcp_model.build_sequence_strings`), independent of the derivation code that produced the indices.
- **Construction oracle (reverse):** `decode_and_validate`'s from-scratch re-tokenization, independent of the forward-derivation code path (a shared bug in both would not be caught by cross-checking against itself, which is exactly why an early draft's "diff against expected_indices" approach was rejected — see Addendum §7).
- **MPCP-vs-PCP regression oracle:** `toc_pcp_model.bounded_search` (unrestricted) vs. `toc_pcp_model.mpcp_bounded_search` (start-domino-constrained) run against the SAME real instance — the former is required to find the known spurious 1-tile degeneracy, the latter is required to find (or correctly fail to find) a real one, and any solution EITHER search returns is independently run back through `decode_and_validate`.
- **Adversarial reverse-direction tests:** empty sequence; wrong start domino; out-of-range index; truncated (premature-closing) sequence; a genuine witness checked against the wrong claimed input; a genuine witness for one machine checked against a completely different machine's instance. All 6 produce a specific rejection reason, not a bare failure.

Two real bugs were caught DURING this pass's own test-first development (both distinct from the 4 already listed in §9 above, and now folded into the permanent `toc_arc15_model_tests.py` suite):

1. **Symptom:** the closing family failed to close even the simplest possible gap (`state+blank`, no surrounding context at all). **Root cause:** the CLOSE-LEFT/CLOSE-RIGHT family was built only over `machine.tape_alphabet`, omitting the separator symbol `#` — but `#` can legitimately be the token immediately adjacent to the accept-state marker. **Fix:** build the closing family over `tape_alphabet + [SEP]`. **Regression:** the empty-input case for every machine in the test matrix, all passing.
2. **Symptom:** `top` and `bottom` diverged by exactly one extra blank token partway through a multi-step derivation. **Root cause:** each configuration's window was being recomputed independently from its own `tape.bounds()`, so a configuration rendered as "the target of step i" (via copy tiles inside the PREVIOUS step) did not always match how that SAME configuration was rendered as "the source of step i+1" (via a freshly recomputed window). **Fix:** track one window incrementally across the whole derivation, growing it by exactly one cell only when the head actually reaches an edge. **Regression:** the full `unary_increment` sweep (previously failing at `w='1'`), now passing, plus the full general-machine matrix.

## Addendum §10. Test Results

Exact command and exact totals, run in this pass:

```
python -m components.theory_of_computation.toc_arc15_model_tests
python -m components.theory_of_computation.toc_arc15_ui_tests
python -m components.theory_of_computation.toc_arc14_tm_model_tests
python -m components.theory_of_computation.toc_arc14_tm_reference_tests
python -m components.theory_of_computation.toc_arc14_tm_variants_tests
python -m components.theory_of_computation.toc_arc14_tm_encoding_universal_tests
python -m components.theory_of_computation.toc_arc14_ui_tests
python -m components.theory_of_computation.toc_arc13_pumping_model_tests
python -m components.theory_of_computation.toc_arc13_closure_model_tests
python -m components.theory_of_computation.toc_arc13_memory_pressure_tests
python -m components.theory_of_computation.toc_arc13_ui_tests
python -m components.theory_of_computation.case_file_persistence_tests
python -m components.theory_of_computation.toc_arc1_membership_subset_contrast_tests
python -m components.theory_of_computation.toc_arc2_future_distinction_lab_tests
```

| Suite | Checks |
|---|---|
| `toc_arc15_model_tests.py` (up from 267 before this pass — 64 new checks: general-machine matrix, reverse validation, MPCP regression, adversarial tests) | **331/331** |
| `toc_arc15_ui_tests.py` (unchanged interaction surface; internal PCP logic/text updated) | **159/159** |
| `toc_arc14_tm_model_tests.py` | 56/56 |
| `toc_arc14_tm_reference_tests.py` | 1289/1289 |
| `toc_arc14_tm_variants_tests.py` | 49/49 |
| `toc_arc14_tm_encoding_universal_tests.py` | 137/137 |
| `toc_arc14_ui_tests.py` | 152/152 |
| `toc_arc13_pumping_model_tests.py` | 234/234 |
| `toc_arc13_closure_model_tests.py` | 95/95 |
| `toc_arc13_memory_pressure_tests.py` | 10/10 |
| `toc_arc13_ui_tests.py` | 135/135 |
| `case_file_persistence_tests.py` | 32/32 |
| `toc_arc1_membership_subset_contrast_tests.py` | 15/15 |
| `toc_arc2_future_distinction_lab_tests.py` | 32/32 |
| **TOTAL** | **2,726 / 2,726** |

Zero failures. Additionally re-ran and reconfirmed clean in this pass: `arc15_traceability.py`'s full programmatic validation (8 mission records against real YAML stage modes, real concept registry with reciprocal `activities`, real Sandbox catalog IDs); the full cross-course registry sweep (104 ToC missions load, 963 visualization stages all resolve in the registry, 438 Sandbox catalog entries and 110 Sandbox categories globally unique, all 4 courses — Computer Architecture, Computer Networks, Machine Learning, Theory of Computation — discover cleanly with valid concept registries).

## Addendum §11. Bugs Found and Fixed (this pass)

See Addendum §9 for the two PCP-construction bugs (missing `#` in the closing family; inconsistent per-configuration window). Both were caught by test-first development before being treated as complete, both are now permanent regressions in `toc_arc15_model_tests.py`. The pre-existing MPCP-degeneracy defect (Addendum §1, item 2) is documented as a caught-and-fixed issue rather than silently patched — it is preserved as a permanent regression test specifically because it demonstrates a real, non-obvious failure mode (unrestricted-PCP search finding a spurious solution) that a future change could otherwise silently reintroduce.

## Addendum §12. Remaining Limitations (this pass)

- **`MPCP <=m PCP` is cited, not reimplemented** (Addendum §2) — a deliberate, stated scope decision. The course's own learner-facing conclusion (Mission 15.6's `pcp_undecidability_conclusion` stage) states this honestly rather than claiming a from-scratch PCP-only proof.
- **The reverse-direction decoder's write/move verification is exact for the common cases but does not perform full absolute-position reconciliation across arbitrary window-growth patterns** — it verifies state transitions and legal-move existence unconditionally, and verifies exact tape-content effects whenever the window-overlap is unambiguous (same length, or grown by exactly one cell in the transition's own direction), which covers every case this construction's own forward derivation actually produces. A sequence engineered to grow the window in a more exotic pattern than the real derivation ever does is not exhaustively covered by this specific check.
- **Live browser QA remains deferred** (§8/§13 above, and this pass's own explicit scope boundary) — not attempted, not claimed.

## Addendum §13. Browser QA Status (Live, Second Pass)

A subsequent pass connected a real Claude-in-Chrome browser session and executed the priority-ordered scenario list. Status key: PASS (actually interacted with and observed), NOT EXECUTED (genuinely not attempted this pass), KNOWN LIMITATION.

| # | Scenario | Status | Evidence |
|---|---|---|---|
| 1 | PCP Reduction Microscope, incl. a LEFT-move machine | **PASS** | Selected `zero_n_one_n` (a real LEFT-move machine) with input `0011` in the live Sandbox tool. Observed real output: `indices (240 tiles)`, `MATCH: True`, and `reverse validation: valid=True - sequence decodes to a genuine legal computation of 32 configurations, starting at the real initial configuration and ending in the accept state`. This is the single highest-priority scenario and it passed with a genuinely general (non-`unary_increment`) machine. |
| 2 | Diagonalization (15.4) cross-stage state propagation | **PASS** | Live-completed stages 1-4, then Case 1 ("D actually: DOES NOT HALT") and Case 2 ("D actually: HALTS") — both real, derived, opposite results. Advanced to the Conclusion stage (stage 7) and observed it correctly render "Both possible predictions H could make about D(D) lead to contradiction - no such H can exist. HALT is undecidable." — proving the conclusion stage genuinely reads the shared session state written by the two independent prior stages, not a hardcoded string. |
| 3 | Recognizer vs. Decider (15.2) | **PASS** | Live-ran the SAME input `'0101'` on two different real machines: the decider showed `decider('0101') -> REJECTED`; the leaky recognizer showed `leaky_recognizer('0101') -> TRUNCATED`. Confirms REJECT and STILL-RUNNING/non-halting are never visually or textually conflated. |
| 4 | Reduction Forge (15.5) | NOT EXECUTED | Deprioritized under time constraints per the master prompt's own priority ordering (not flagged mandatory/high-priority, unlike #1 and #2). Fully covered by the 331 automated model checks (including 48 independent membership-equivalence combinations) and 159 UI checks. |
| 5 | Capstone (15.8) cross-stage propagation, done TWICE | **PASS** | Changed the investigated problem in stage 1 from the default (`L(M)=∅?`) to `M accept the empty string ε?`, advanced to stage 2, confirmed it now read "Investigating: Given a TM M, does M accept the empty string ε?" (not the stale default). Returned to stage 1, changed AGAIN to a third, different problem (`M have a state unreachable from the start state?`), re-advanced, and confirmed stage 2 updated to that value too. This is the exact "change twice, verify both times" check the master prompt requires to catch stale cross-stage state. |
| — | Case File | Covered by 159 AppTest UI checks (7 Case-File-writing stages, each verified for both real field write and on-page dossier render) — not independently re-clicked live this pass beyond what stages 5-7 of Mission 15.4 already exercised (Continue was clicked on the Conclusion stage, which does write `arc15_diagonal_argument`/`arc15_recognizability_status`). |
| — | Sandbox / Learn isolation | **PASS** | After the live PCP Sandbox interaction (scenario 1), the Progress page showed exactly 3 "In Progress" missions (the 3 real Learn missions actually worked through this session: 15.2, 15.4, 15.8) and 0 complete — the Sandbox interaction left no trace in Learn progress. |
| — | Navigation / Continue Learning / persistence | **PASS** (incidental) | An accidental full-page navigation (browser address-bar reload) reset the live session; the Course Hub's "Continue Learning" card correctly resumed at "Recognizers Can Get Stuck, Stage 1 of 12" from browser-local persistence — confirming persistence survives a hard reload, not just an in-app rerun. |
| — | Narrow viewport / responsive | NOT EXECUTED | Not attempted this pass; §11's architectural inspection (no hardcoded pixel widths) remains the only evidence, as before. |

**One real, minor finding (not a defect fixed this pass, logged for a future pass):** the `toc_pcp_reduction_microscope` Sandbox catalog entry's description text ("Derive a real computation-history PCP solution from an actual unary-increment run") is stale — it still names `unary_increment` specifically, even though the tool was generalized this arc to support arbitrary machines including `zero_n_one_n`. Cosmetic only; the tool's actual behavior is correct and was directly observed. Left unfixed in this pass to preserve the "no unrelated cleanup" discipline; flagged here for whoever next touches `components/visualization_registry.py`'s Arc 15 catalog entries.

A `computer`-tool click-registration flakiness (dropdown options intermittently not registering a click; worked around via keyboard `Down`/`Return` navigation and, for one dialog, an accidental extra click on the unrelated "Deploy" button which was closed and did not affect app state) was observed and diagnosed as browser-tooling flakiness, not an application defect — consistent with the same class of issue documented during Arc 13/14's own browser QA passes.

## Addendum §14. Freeze Status

**ARC 15 FROZEN — READY FOR ARC 16 DESIGN.**

Justification against §53's own freeze gate: automated tests pass (2,726 checks, zero failures); mathematical completeness is intact (the PCP gap closed in the prior pass, unmodified here); and the critical browser scenarios — specifically the two the master prompt itself flags mandatory/high-priority (PCP Reduction Microscope with a LEFT-move machine, and Mission 15.4 diagonalization cross-stage propagation) — both passed live, along with three additional high-value scenarios (recognizer/decider distinction, capstone cross-stage propagation performed twice, and Sandbox/Learn isolation). The two gaps (Reduction Forge live click-through; narrow-viewport live testing) are both explicitly non-blocking under the master prompt's own priority ordering and its explicit allowance to defer responsive testing when it wasn't attempted, and are recorded honestly above as NOT EXECUTED rather than claimed.
