# Cognitive Computing — Arc 4 Implementation Report: Let the Network Grow

**Date:** 2026-10-25 · **Spec:** `docs/course_design/cognitive_computing/arc4_cognitive_computing_design.md` (read; not edited)
**Status: LIMITED FREEZE — WITH DOCUMENTED LIMITATIONS (explicitly approved 2026-10-25).** `components/cognitive_computing/test_arc4_freeze.py` enforces the existing §12 manifest of 27 files (13 Arc 4 production modules, 8 mission YAMLs, 6 Arc 4 test files); the manifest values and scope are unchanged by this decision. The freeze covers only those 27 files (§13). Nothing has been committed or pushed, and Arc 5 has not been started. The Arc 0–3 limited freezes are preserved apart from the approved, narrowly scoped exceptions recorded in §9 and §10.

## 1. Status and scope

- Arc 4 adds eight missions (`CC4-M1` … `CC4-M8`) to `courses/cognitive_computing/course.yaml`, four lab components, a pure engine, an independent oracle, 63 structured gates, and a separate learner artifact.
- The evidence behind the limited freeze is: the full Cognitive Computing suite passed after the last code change (§7), every mission was opened in a real browser without an exception, one targeted stage (CC4-M2, residual reveal) was checked in a real browser and passed (§8), and the approved design's structure (8 missions, 64 designed stages) is present in the YAML (§4).
- The limitations that remain in force are in §11 — chiefly partial browser QA (the targeted residual-reveal check has passed, but general browser coverage remains partial), no real-browser storage verification and no independent educational review.

## 2. Arc identity and learning goals

Arc 4 is **"Let the Network Grow"** (YAML `arc: "Arc 4 — Let the Network Grow"`, experiences 4.1–4.8). A fixed network cannot fit a pattern its architecture cannot draw; the arc lets the learner grow the architecture one hidden unit at a time, by measuring what the current model gets wrong, auditioning candidate units against that error, installing exactly one, freezing it, and deciding when to stop.

| Mission | Title | Type | Purpose |
|---|---|---|---|
| CC4-M1 | A Curve the Network Cannot Draw | story | Two-Band Signature Bench; fit the best straight-line baseline (`β0 = 4/11`, `β1 = −1/11`) and see its capacity limit. |
| CC4-M2 | Residuals Are Clues | investigation | Residuals, squared error and MSE; where the baseline fails and what a residual pattern implies. |
| CC4-M3 | Candidates Audition in Parallel | lab | tanh candidate activations and the covariance score against the residual; ranking, ties, limits of the score. |
| CC4-M4 | Install One, Then Freeze It | lab | Install the best candidate, refit the output connections, freeze the incoming weights, compare train and validation error. |
| CC4-M5 | Build a Cascade, Not a Tower | lab | A second unit reads the input and the first unit's activation; cascade connection matrix, replay, comparison. |
| CC4-M6 | Bigger Is Not Automatically Better | investigation | Stopping rules (patience, validation gap, complexity), best checkpoint, rerun and selection. |
| CC4-M7 | When the Growth Process Goes Wrong | investigation | Failure-first: constant candidate, near-duplicate candidate, frozen-weight misunderstanding, label noise, bad stopping, repair. |
| CC4-M8 | Shift Handover: Defend the Architecture | capstone | Request, configuration, baseline, growth on a shifted dataset, comparison, limitation, justification, commit. |

## 3. Implemented architecture

All modules are in `components/cognitive_computing/`.

- **Scenario layer (`cc4_scenarios.py`):** single source of every teaching constant. 21 rows on `x = −1.0 … 1.0` built from integer tenths so band edges are exact; train rows are the even indices (11), validation rows the odd indices (10). Three datasets: `two_band_v1` (canonical), `two_band_shifted_v1` (M8), `two_band_label_noise_v1` (M7). `UNIVERSAL_NOTE` states that the data are synthetic and scores are not probabilities; `FIDELITY` states the simplification below.
- **Cascade engine (`cc4_cascade_model.py`, pure — no Streamlit/Plotly):** a bounded, deterministic **teaching variant** of Cascade-Correlation. Kept from the historical idea: start with no hidden units; score candidates by the magnitude of the covariance between the candidate's activation and the current residual; install the best; freeze its incoming weights; let later candidates read the input and every earlier hidden activation; refit the output connections. Simplified: candidate incoming weights are tuned by a bounded deterministic coordinate search (seeded generator, `MAX_EVALS = 3000`), not gradient ascent or Quickprop; the output connections are refitted by ordinary unregularised least squares. This is **not** a reproduction of the historical training procedure and the UI says so. Candidates and the output fit see training rows only; an audition never changes the active model; an install adds exactly one unit; every loop is bounded.
- **Independent oracle (`cc4_reference.py`):** imports only `math` and `fractions`; hand-derived rational literals for the baseline, Gaussian elimination for least squares, and a separate re-implementation of the coordinate search. Tests compare the engine with the oracle, not with itself.
- **Gates (`cc4_gates.py`):** 63 data-defined structured gates (`CC4-M1`: 7; `CC4-M2`–`CC4-M8`: 8 each) with server-side keys computed from the engine, plus an eight-check commit gate (`m8_commit`) that is blocked until the evidence checks recompute true.
- **Figures (`cc4_figures.py`):** Plotly factories, each drawn from a `*_data` twin so tests can assert on the numbers. Train rows are circles, validation rows diamonds; classes and connection kinds are distinguished by shape/pattern/label, not colour alone.
- **Labs (thin renderers, each stage uses exactly one view):** `cc4_baseline_lab` (M1–M2, 16 views), `cc4_candidate_lab` (M3–M4, 16), `cc4_growth_lab` (M5–M7, 24), `cc4_handover_lab` (M8, 8) = 64 views. `cc4_ui.py` is the shared styling and generic gate renderer (it never knows an answer).
- **Journal (`cc4_journal.py`) and state (`cc4_state.py`):** see §6.
- **Run caching (`cc4_runs.py`, 26 lines, pure):** `lru_cache` wrappers `dataset` (maxsize 8), `grow` (maxsize 96) and `audition`, keyed on hashable settings, so deterministic engine runs are not recomputed on each Streamlit rerun (CLAUDE.md §40). Actual callers (verified by search): `cc4_candidate_lab.py`, `cc4_growth_lab.py`, `cc4_handover_lab.py`. It is not in the design's file list; it adds no behaviour, only memoisation.
- **Shared wiring:** `components/visualization_registry.py` gained one import line, two comment lines and four `render` plus four `is_complete` entries for `cc4_baseline_lab`, `cc4_candidate_lab`, `cc4_growth_lab`, `cc4_handover_lab` (11 added lines; the registry diff is 66 additions and 0 deletions for the whole Cognitive Computing course). No Sandbox entry and no Concepts entry was added (§11).

## 4. Content coverage (verified through the real loader)

Verified by loading all eight YAMLs: each mission has **8 designed stages + 1 completion screen = 9 stages**.

| Mission | Designed stages | + completion | Gates | Exploration |
|---|---|---|---|---|
| CC4-M1 | 8 | 1 | 7 | 1 (`opener`) |
| CC4-M2 | 8 | 1 | 8 | 0 |
| CC4-M3 | 8 | 1 | 8 | 0 |
| CC4-M4 | 8 | 1 | 8 | 0 |
| CC4-M5 | 8 | 1 | 8 | 0 |
| CC4-M6 | 8 | 1 | 8 | 0 |
| CC4-M7 | 8 | 1 | 8 | 0 |
| CC4-M8 | 8 | 1 | 8 | 0 |
| **Total** | **64** | **8 = 72 YAML stages** | **63** | **1** |

All 64 designed stages are `visualization` stages with `require_completion: true`; the last stage of each mission is `completion`. The 64 views map one-to-one onto the 64 designed stages. Note: the stage totals (64 / 72) match the design; the design does not state a gate count, so "63 gates + 1 exploration stage" is recorded here as the observed structure (`test_arc4_registry.py` asserts `len(G.GATES) == 63`). Mission order in `course.yaml` is `CC0-M1 … CC3-M8, CC4-M1 … CC4-M8` (40 missions).

## 5. Approved scenario decisions (implementation choices approved separately from the original design)

- **M8 capstone dataset `two_band_shifted_v1`:** both positive bands are shifted by +0.1, from `[−0.8, −0.5]` and `[0.4, 0.7]` to `[−0.7, −0.4]` and `[0.5, 0.8]`. The canonical rows are never edited (the variant is built as a separate dataset with its own ID) and the train/validation split indices are unchanged. Constants: `CAPSTONE_ID`, `BANDS` in `cc4_scenarios.py`.
- **M7 variant `two_band_label_noise_v1`:** the canonical dataset with the **training label at `x = 0.0` (training row index 10, `NOISE_FLIP_ROW = 10`) flipped from 0 to 1**. This is a single-label corruption (label noise), not a feature outlier; the source comment and the gate text describe it as a "corrupted training label".
- The design file does not state these two choices explicitly; they are recorded here as separately approved decisions.

## 6. Learner artifact and persistence

- **Artifact:** key and kind `cc4_cascade_growth_journal`, `schema_version` 1, `arc` `CC4`, `course_id` `cognitive_computing`, final stage `arc4_growth_baseline` (in-progress stage `cc4_in_progress`), stored through the generic `core.persistence` course-artifact API under its own key. The Arc 0–3 artifact keys are untouched (tested).
- **Trust model:** only validated gate answers (including the capstone's bounded settings) are stored. The dataset summary, baseline fit, candidate scores, installed-unit parameters and frozen status, output-coefficient snapshots, metrics, best checkpoint, stopping reason, chosen model, limitations, every completion check and the stage are **recomputed from the deterministic engine** on load and import. A stored or imported "validated" flag, check result, parameter or metric is never read.
- **Import:** `parse_import` validates without touching saved work (size limit 100,000 bytes, non-finite numbers rejected, unknown keys dropped, schema version must be 1, no silent migration). `cc4_state` stages the result for preview; only `confirm_import` replaces the journal and it clears session passes.
- **Durable vs session-only:** `cc4_state` hydrates once per session and saves only when the serialised journal changes. When `core.persistence.get_session_backend()` reports a durable backend the journal is written to browser-local storage; otherwise it is held for the session only and the UI says so. Exploration state, attempts and per-instance passes are session-only and never persisted. The journal is not mission-progress state, and the ordinary progress backup does not include it (the UI says to use Export).
- **State tests:** nine direct tests of `cc4_state.py` were added to `test_arc4_artifact.py` (hydrate-once and durability reporting, `commit_gate` pass/fail/attempt/save-once, non-durable session never writing, resume from stored evidence, `_forget_config_passes`, a failed config attempt forgetting nothing, exploration tracking, staged import confirm/cancel, rejected import). They use a plain dict for `st.session_state` and an in-memory backend.

## 7. Validation evidence

Evidence quality: results below were observed in this working session. Terminal output was **not** saved as a complete log: the retained `tmp/full.txt` holds only the last 15 lines of one earlier run, so the counts below are session-reported rather than backed by a saved full log.

| Command (from `D:\Streamlit\Networks`) | Result | Duration |
|---|---|---|
| `python -m pytest components/cognitive_computing/test_arc4_artifact.py -q -p no:cacheprovider` | 40 passed, 1 warning | 9.51 s |
| `python -m pytest components/cognitive_computing/test_arc4_*.py components/cognitive_computing/test_qa_polish.py -q -p no:cacheprovider` | 174 passed, 1 warning | 48.75 s |
| `python -m pytest components/cognitive_computing -q -p no:cacheprovider` | **1009 passed, 0 failed**, 1 warning | 246.04 s (4:06) |

- Before the approved guard exception the same suite gave 995 passed / 5 failed (the five stale guards, §9); immediately after the exception it gave 1000 passed (258.71 s); after adding the nine state tests, 1009.
- The only warning is the existing SciPy/NumPy compatibility warning (NumPy 2.4.6 against SciPy's stated requirement of < 2.3.0).
- Per-file test counts (collection): `test_arc4_artifact.py` 40, `test_arc4_components.py` 34, `test_arc4_models.py` 59, `test_arc4_reference.py` 16, `test_arc4_registry.py` 22, `test_qa_polish.py` 3, `test_arc4_support.py` 0 (helpers) = 174.
- Test layers: **unit/model** — `test_arc4_models.py`, `test_arc4_reference.py` (engine against the independent oracle); **journal/state** — `test_arc4_artifact.py`; **AppTest (Streamlit rendering, learner flows, A→B→A→B isolation)** — `test_arc4_components.py`, `test_qa_polish.py`; **registry/structure** — `test_arc4_registry.py`.
- **Mutation check (session-observed):** with `cc4_state._forget_config_passes` replaced by a no-op in memory only (no file changed), `test_changing_the_capstone_configuration_forgets_only_config_dependent_session_passes` failed (1 failed, 39 deselected). No output file was saved for this check.
- Not run in this report step: the other courses' suites (no shared platform file changed beyond the Cognitive Computing registry lines; see §11).

## 8. Browser smoke tests

- Using the connected Chrome browser, all 40 Cognitive Computing missions were opened without an exception, and the Arc 4 charts were inspected. **Not every stage was played in the browser.** (Separately, AppTest drivers played every stage of every Arc 4 mission through the real Mission Engine.)
- **Targeted real-browser check, residual reveal (PASS):** after the last reported test run, a focused check of the residual-reveal adjustment (see §10) was performed in the connected Chrome browser against `http://localhost:8501`. It covers **one stage on a fresh scratch session**, not the arc. No files changed in the repository and no existing browser storage or learner progress was cleared.
  - **Stage and condition:** Cognitive Computing → Learn → Arc 4 → `CC4-M2` "Residuals Are Clues", stage index 0, "Predict the residual signs" (`mode: residual`, `view: predict`). The Progress panel showed 0 of 40 missions completed.
  - **Initial state at row r00, before interaction (observed; PASS):** the caption read "No residual is shown yet. Commit your prediction, or move the slider to reveal one row at a time."; the chart title was "Residuals (hidden until you choose)"; the legend entries were "training (hidden)" and "validation (hidden)"; the plotted points were drawn at zero; no residual number appeared.
  - **Keyboard slider interaction (observed; PASS):** each row's caption showed the baseline residual for the selected row. Expected values were calculated independently of the UI from the live row data and the baseline `β0 = 4/11`, `β1 = −1/11` (source/expected-value reasoning, not browser observation): r01 (x = −0.9, t = 0, ŷ ≈ 0.44545, e ≈ −0.44545), browser displayed `e = -0.4455`; r04 (x = −0.6, t = 1, ŷ ≈ 0.41818, e ≈ +0.58182), browser displayed `e = +0.5818`; returning to r00 (x = −1.0, t = 0, ŷ ≈ 0.45455, e ≈ −0.45455), browser displayed `Row r00: residual e = -0.4545`.
  - **Row selection and persistence of the reveal (observed):** the displayed value changed with each row selection and did not remain stale. After returning to r00 the value stayed visible and the "No residual is shown yet" caption did not return, as the `row_moved` flag in the source intends.
  - **Contract:** the revealed residual is the baseline model's residual for the selected data row, `e = t − ŷ`; it is not derived from the learner's own prediction.
  - **Wording observation (not a functional failure; no change made):** the chart stayed muted with its "hidden" title and legend entries while the caption disclosed one row's value, so the chart title is slightly ambiguous once a row has been revealed.
  - **Post-gate behavior (observed; PASS):** after a complete but deliberately arbitrary answer ("about zero" for both groups) and "Check my answers", the page showed "Prediction committed; the residual plot now shows the evidence.", an "All residuals" chart appeared, and the Next button became active. This gate is an exploratory prediction commitment, not a graded correctness check; no "All residuals" chart was present before the commit.
  - **Correction of an earlier note:** an earlier explanatory example described r04 as t = 0 with e ≈ −0.4242. That was wrong. The canonical band makes t = 1 at x = −0.6, so r04 has ŷ ≈ 0.41818 and e ≈ +0.58182. It was an explanatory mistake, not a code defect.
- **Not claimed:** native browser local-storage durability, full responsive/mobile QA, cross-browser QA, or accessibility testing with assistive technology.

## 9. Frozen-guard exception history

Arc 4's registry additions and the increase of the course from 32 to 40 missions made five assertions in earlier-arc guards stale (995 passed / 5 failed). The user explicitly approved a narrow exception covering exactly four guard files and the dependent hash records; nothing else in Arcs 0–3 was changed.

| Guard file | Change |
|---|---|
| `test_arc0_registry.py` | import regex `cc[123]_` → `cc[1-9]_`; new constant `ARC4_REGISTRY_ADDITIONS = 11`, included in the registry-diff total (now 66). |
| `test_arc2_registry.py` | expected registry-diff total `13 + 22 + 11 + 9` → `13 + 22 + 11 + 9 + 11`. |
| `test_arc3_registry.py` | same total change. |
| `test_arc3_components.py` | `sizes["cognitive_computing"] == 32` replaced by `>= 32` plus an assertion that the first 32 learning-path IDs are `CC0-M1 … CC3-M8` in order; the `CC3-` prefix, path-size and cross-course isolation assertions are kept. |

Dependent hash-record updates (only the named cells): the `test_arc0_registry.py` entry in `ARC0_SHA256` inside `test_arc1_registry.py`; the `test_arc1_registry.py` row in the Arc 1 report §10; the `test_arc2_registry.py` row in the Arc 2 report §9; the `test_arc3_registry.py` and `test_arc3_components.py` rows in the Arc 3 report §9. All five recorded values were re-verified against the current file bytes before this report was written (64 hex characters each, exact match).

Notes: `test_arc3_registry.py` uses **LF** line endings (the other three guard files are CRLF); the edits preserved each file's existing endings. The three registry-diff guards only assert while the registry change is uncommitted (`if out:`). **No commit has been made.**

## 10. Out-of-scope polish decisions

These changes were made during a QA pass and are not part of the original Arc 4 build.

- **`aster_workbench.py` (Arc 0 UI file):** a None-safe ΔT/r display. Before, opening `CC0-M8` before its earlier missions showed "ΔT = None °C · r = None °C/min"; a `_calc_text` helper now shows "not yet recorded". `aster_workbench.py` is not in Arc 0's listed protection scope or any hash manifest. This was authorised as a **narrow Arc 0 UI exception**; no other Arc 0 production change is authorised.
- **Chart labels:** all Arc 4 chart text (`cc4_figures.py`) was raised to at least 12 px (cascade edge-weight labels from 9 to 13 px).
- **Residual reveal:** in the M2 prediction view (`cc4_baseline_lab.py`) the first row's residual is hidden until the learner moves the slider or commits a prediction. AppTest evidence exists and the targeted real-browser recheck has been completed and passed (§8). It is QA polish rather than original Arc 4 scope.
- **Tests, not course content:** `test_qa_polish.py` (3 tests: Arc 0 None-safe display, Arc 4 12 px source-level readability assertion, residual-not-revealed-initially) and `test_cascade_edge_weight_labels_are_legible_size` in `test_arc4_components.py`.
- **`cc4_runs.py`:** caching helper, described in §3.
- **`cc1_ffn_figures.py` (frozen Arc 1):** left unchanged; its 10 px edge labels (visible in CC1-M5/M6) are a known, unaddressed limitation.

## 11. Known limitations and open risks

- Browser QA was partial (§8): not every stage was played in a browser. The targeted residual-reveal check (CC4-M2, stage 0) passed on a fresh scratch session; its only note is a slightly ambiguous chart title after a row is revealed, recorded as a wording observation and not changed.
- Persistence was tested with an in-memory stand-in for browser storage, which proves the lifecycle logic and not real browser local-storage durability.
- No independent educational or pedagogical review has been done.
- No central glossary (Concepts) or Sandbox additions for Arc 4: `concepts.py` and the shared concept loader are protected by Arc 1's freeze, so Arc 4 definitions live in the mission stages only. The concepts page therefore shows no Arc 4 terms and there is no Arc 4 Sandbox tool (`test_no_sandbox_entry_was_added_by_arc4`).
- The engine is a teaching variant (§3): candidate search is a bounded coordinate search and the output refit is unregularised least squares, so results are not those of a faithful Cascade-Correlation implementation.
- The scenario data are synthetic; scores are least-squares model scores, not probabilities.
- The two approved scenario choices (§5) are not written into the design document.
- The 27 files in §12 (including the six Arc 4 test files) are enforced by `test_arc4_freeze.py`, which reads hash values from §12 and pins only the path scope; shared wiring (`visualization_registry.py`, `course.yaml`) and `aster_workbench.py` are deliberately not hashed. The freeze decision is recorded in §13. The worktree is almost entirely untracked, so `git diff` shows no history for Arc 4.
- Other courses' suites were not rerun for this report; the only shared-platform change is the additive Cognitive Computing block in `visualization_registry.py` (which the Arc 0–4 registry tests check).

## 12. Arc 4 protection manifest — consumed by `test_arc4_freeze.py`

This is the protection manifest read by `components/cognitive_computing/test_arc4_freeze.py`. The guard takes the hash values from this table (the report is the single source of truth for values), pins the 27 approved paths itself, and checks that the table has exactly that path set, with no missing, duplicate or extra rows and 64-character hexadecimal hashes. It also checks that every file's SHA-256 matches and that no unlisted `cc4_*.py`, `test_arc4_*.py` or `CC4-M*.yaml` exists. The limited freeze approved on 2026-10-25 (§13) applies to exactly these 27 files. The report's own hash and the guard's are deliberately excluded. Hashes were computed from the live file bytes on 2026-10-25 and were not changed when the guard was added.

Scope: 27 files — 13 production modules, 8 mission YAMLs, 6 Arc 4 test files.

| File | SHA-256 |
|---|---|
| `components/cognitive_computing/cc4_baseline_lab.py` | `5b855bba797f7e44614f63ac34d061e532c04121700728550470f6217bce7a74` |
| `components/cognitive_computing/cc4_candidate_lab.py` | `14b71da485a1a5aef58cd99cd376ee87e68870d5f436d0a3994bbac1f28d156b` |
| `components/cognitive_computing/cc4_cascade_model.py` | `c237d268ba0d651592c440800ed74c2b8431e001da559685b61c15b09ad83001` |
| `components/cognitive_computing/cc4_figures.py` | `ab0d7dc719ce7a51e3f2e2026f6de00bd550259024ddfe461dd0e9fc0aeea9fe` |
| `components/cognitive_computing/cc4_gates.py` | `b65af32b95e0de85854ebcb3f1b4112b9418e2188b32f9a745e734d7fd323a18` |
| `components/cognitive_computing/cc4_growth_lab.py` | `1e2559fef03d4424dd16e2a5ab685cc171b54e22bad6ab71d7ba517f24cb05fc` |
| `components/cognitive_computing/cc4_handover_lab.py` | `5b8d8f7f4aad57664dd7ab0a9581ed79c03d8f3767b55fa3e9901bfeecf121ad` |
| `components/cognitive_computing/cc4_journal.py` | `a892d11f1889b69172f7b266669da4e7b10ddda62d02e2603e7f5c0181c342e9` |
| `components/cognitive_computing/cc4_reference.py` | `5932137855f8d2a5b46e8ab1502008045b96eb7c4d289519cd2586390a4ae4d6` |
| `components/cognitive_computing/cc4_runs.py` | `4e7c4879cc7829c4619761993d9fe63bb56c70cd6f65795303bfe67e04aac90e` |
| `components/cognitive_computing/cc4_scenarios.py` | `7dd6b7979fce873fe7734dca90f6543db6ffa9dce1748e77968f4d30a451f851` |
| `components/cognitive_computing/cc4_state.py` | `d93fee9fbc6e322c47fa061de6e3ff8c8b9be33beaf2ac59d289df6b2e3ea953` |
| `components/cognitive_computing/cc4_ui.py` | `bf5c8ccd992a354b9efd9b776c86f87238720219fc8a27ec9d7378bd1e08d6e7` |
| `courses/cognitive_computing/missions/CC4-M1.yaml` | `cb9be3964821634e9c9a4b8317e575f939113c1092d9ab4c399fa0a12c918159` |
| `courses/cognitive_computing/missions/CC4-M2.yaml` | `03582784ec20c6baf17dff4863457c3943a6a2da1e5800482a2f0b25d427af7a` |
| `courses/cognitive_computing/missions/CC4-M3.yaml` | `03fa2bc4d95add47f9c2c659288946dee58c2b3cc911a20a02a761d78165c6e2` |
| `courses/cognitive_computing/missions/CC4-M4.yaml` | `c461c06f9007c35078ed9b00c88a3bdf9ac76d574ed1cecd951aeaadeafce4cf` |
| `courses/cognitive_computing/missions/CC4-M5.yaml` | `df6014a4e35b2e9f74d8520058993b1466f80f4517c2e9d54f7b53cf102fa0d2` |
| `courses/cognitive_computing/missions/CC4-M6.yaml` | `5c4275e2fcc8d84486dee2c2a8824712df131d728d8cb013c30353da4a4502e1` |
| `courses/cognitive_computing/missions/CC4-M7.yaml` | `798ecc553005a77e4b8e88755aa3d48060cee918ae9a85af034f2b6192c98913` |
| `courses/cognitive_computing/missions/CC4-M8.yaml` | `6a0ad85de99b4f52249f8dcdc22c7d1f18779b3bb336d1cc57f07ca7104cb769` |
| `components/cognitive_computing/test_arc4_artifact.py` | `0c20e74c3ae87bffce17eedc76597c68631b505dcb129bb2c370251bb1bb2384` |
| `components/cognitive_computing/test_arc4_components.py` | `fb419bdb7094dd0d7888684708f814858ded7d7d7c57a30c3017fc7e85579f25` |
| `components/cognitive_computing/test_arc4_models.py` | `43305e98ad93d71f3385da2c20809942df3e0785770dce25b091895463649f4d` |
| `components/cognitive_computing/test_arc4_reference.py` | `b387d424961b8ea85f71dd3c937062519973f500f5b1eace633cd7dd57a60364` |
| `components/cognitive_computing/test_arc4_registry.py` | `0284c75cc99530e5c2b772c1ca7b6487760f364352f6d641cdbe3180e27916f1` |
| `components/cognitive_computing/test_arc4_support.py` | `abf4c48e953b02694dabc2e8145818e321a144feac704726bf5fb5cd82dc3be6` |

Deliberately **not** hashed (reasons):
- `components/visualization_registry.py` (hash currently `dcf509f1…`) and `courses/cognitive_computing/course.yaml` (`f3fdbfea…`) are shared files that every future arc must edit; Arc 1–3 protect them with additive-diff assertions rather than hashes.
- `aster_workbench.py` (Arc 0 UI) — outside Arc 0's protection scope, and the approved exception is already recorded in §10.
- `test_qa_polish.py` (`3c09041c…`) — spans Arc 0 and Arc 4 QA checks; it is not in the manifest unless a separate cross-arc exception is approved.
- `test_arc4_freeze.py` itself (no self-hash, following the Arc 1–3 convention) and this report.

Scope decisions recorded: the four `*_lab` UI modules (`cc4_baseline_lab.py`, `cc4_candidate_lab.py`, `cc4_growth_lab.py`, `cc4_handover_lab.py`) are in scope, the targeted residual-reveal browser check having passed (§8); `test_arc4_support.py` (a helper) is in scope; the guard parses this table in the manner of `test_arc3_freeze.py` for Arc 3 §9.

## 13. Freeze decision

**LIMITED FREEZE — WITH DOCUMENTED LIMITATIONS.** Explicitly approved by the user on 2026-10-25.

- **Enforcement:** `components/cognitive_computing/test_arc4_freeze.py` enforces the existing §12 manifest of 27 files: 13 Arc 4 production modules, 8 mission YAMLs and 6 Arc 4 test files. The manifest hash values and scope are unchanged by this decision.
- **Scope of the freeze:** only those 27 files. It does **not** directly hash the shared `components/visualization_registry.py` or `courses/cognitive_computing/course.yaml` (their Arc 4 structure is covered by `test_arc4_registry.py`; the registry-diff checks are vacuous after a commit), `aster_workbench.py`, `test_qa_polish.py`, this report or the guard itself.
- **Browser and QA evidence:** the residual-reveal browser check passed for the targeted CC4-M2 stage (§8). Broader browser coverage, real-browser persistence, responsive, cross-browser and accessibility checks, and an independent pedagogical review remain incomplete, as documented in §8 and §11.
- **Teaching simplification and other limitations:** the Cascade-Correlation teaching variant (§3) simplifies the historical training procedure, and every other limitation in §11 remains in force.
- **Repository state:** no commit or push has been made, and Arc 5 has not started.
- **Changing a protected file:** give an explained reason, obtain approval to reopen the scope, update the §12 hash and re-run the guard. Never edit the guard to make a failure pass.


**Freeze-reopening note (2026-11-19, owner-authorized, narrowly scoped).** The course owner explicitly authorized changing exactly one assertion in `test_arc4_registry.py` (`test_six_courses_still_discovered_with_unchanged_isolation`): the expected roster changed from six courses to seven, i.e. `assert len(ids) == 6 and "cognitive_computing" in ids and len(set(ids)) == 6` became `assert len(ids) == 7 and "cognitive_computing" in ids and "quantum_computing" in ids and len(set(ids)) == 7`, because UCS619 Quantum Computing is now a registered course. The hash of this file in the table above was re-recorded: old `55078ec7f6bbac0a28fca69762aa93ffd70932756490c6191aa86b4d4cf8662b`, new `0284c75cc99530e5c2b772c1ca7b6487760f364352f6d641cdbe3180e27916f1`. Every other Arc 1-4 freeze protection, protected file, hash and assertion remains in force and unchanged.