# Theory of Computation — Final Course Audit

Scope: Arcs 1–16, all 112 missions. Evidence sources: 5 parallel deep-read research passes (math correctness Arc 1–8, math correctness Arc 9–16, signature-visualization audit, misconception-coverage + answer-leakage audit, Case File/Sandbox/technical-infrastructure audit), a full run of the existing 35-file automated ToC test suite, cross-course regression, and live representative browser QA. Every finding below is traced to a specific file, function, or test — never asserted from a title or a prior report's wording alone.

## 1. Executive Verdict

**Course status: READY WITH REMEDIATIONS.**

- **Critical blockers (P0): none found.** No mathematical defect, no broken core semantics, no false classification, and no unusable major arc were found across either math-correctness research pass.
- **Major findings (P1): one.** Arc 16 Mode B (Missions 16.7–16.8) permits a persistent learner to pass every gate by exhaustive small-enumeration guessing (each gate is "pick from ≤11 options + Check," retriable with no attempt limit), and each wrong guess itself leaks information ("this option is wrong") even though Mode B is specified to withhold hints. This is a real assessment-integrity gap in the course's own capstone, not a cosmetic issue.
- **Quality strengths, verified not assumed:** the regular Pumping Lemma proof engine (Arc 8) genuinely enforces exhaustive decomposition-checking before allowing a non-regularity proof to complete; the CFL Pumping Lemma engine (Arc 13) correctly pumps both regions (v and x together); PDA configurations are immutable, preventing nondeterministic-branch state aliasing; the NFA and TM graph/tape visualizations never rely on color alone and correctly separate real mathematical state from decoration; the PCP domino board runs genuine string concatenation and comparison (verified live); Sandbox isolation is structurally guaranteed (every catalog entry's `instance_id` is `sandbox_`-prefixed); and a real, previously-undetected cross-course UI bug (the Progress page showing a hardcoded Computer Networks description while viewing Theory of Computation) was found and fixed during this audit.

## 2. Syllabus Coverage

Full topic-by-topic detail is in Table A (§54). Summary by area:

| Area | Coverage | Depth |
|---|---|---|
| Languages/strings/membership | Present | Practiced (real position-inspection, real membership tests) and assessed |
| DFA | Present | Practiced via real 4-machine construction workshop (Arc 3.5) at decreasing scaffolding, assessed via audit + debugging |
| NFA/ε-NFA | Present | Correctly implements existential acceptance and cycle-safe closure (verified in code); assessed via construction + conversion |
| Regular representations (regex/grammar/Moore/Mealy) | Present | Practiced via real regex/grammar workbenches and Moore↔Mealy conversion; independently-oracled tests (`toc_regex_model_tests.py`) are the strongest independence pattern in the course |
| Conversions (Thompson/subset/minimization/GNFA) | Present | Minimization verified as a real, correct Myhill-Nerode fixpoint implementation, not a shortcut |
| Finite-memory limits (Arc 7) | Present | The one arc confirmed appropriate to teach as sustained investigation throughout |
| Pumping/closure/decision (Arc 8) | Present | The course's mathematically highest-risk area, and it holds up: correct quantifier order, exhaustive-decomposition-gated proof completion |
| PDA/CFG/CFL limits (Arcs 9–13) | Present | PDA acceptance modes and CFL two-region pumping both verified correct in code |
| TM/variants/encoding/universal machine (Arc 14) | Present | Model layer correct (1289/1289 independently-oracled checks); interaction layer had a real defect (see §9) now partially remediated |
| Decidability/PCP/Rice (Arc 15) | Present | Model layer verified correct; PCP math untouched and unbroken; interaction layer has scattered passive-exposition stages not yet remediated (§9) |
| Final synthesis/capstone (Arc 16) | Present | Case pool independently verified (511/511, 2187/2187, 1093/1093 exhaustive checks); assessment-integrity gap found (§1, §14) |

No syllabus area is merely mentioned without being taught, practiced, and assessed at least at a baseline level. The depth concern is not "missing topics" but "some interaction layers assess via low-friction recognition rather than construction" (§14, §22).

## 3. Arc-by-Arc Audit

| Arc | Purpose | Strongest experience | Weakest experience | Math correctness | Visualization | Assessment | Misconceptions | Technical | Recommended action |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Languages/membership | Real position-click string anatomy (live-verified); explicit ε/∅/{ε} distinction in the mission description itself | Some concept-demo chains are passive | Correct (spot-checked) | Not deeply audited this pass | Puzzle + workshop mix | ε/∅/{ε} explicitly named | Clean | None required |
| 2 | Finite memory | Memory-collision/compression labs | — | Correct (`toc_memory_model_tests.py` independently hand-counted) | Not audited | Real simulation | — | Clean | None required |
| 3 | DFA | Build the Checker (4-machine construction workshop, live-verified: real per-transition selectboxes, live Machine Status) | — | Correct — reference DFAs hand-traced against independent predicates | Not deeply audited (DFA graph module confirmed accurate) | Real construction + debugging | Minimization-changes-language partially covered here | Clean | None required |
| 4 | NFA/ε-NFA | Active-state-set graph (confirmed: real `set`, triple-redundant ε-labeling — never color-only) | — | Correct — existential acceptance correctly checks final set only, cycle-safe closure | Best-designed graph module found in the audit | Real | NFA-more-powerful-than-DFA only tested late (Arc 12), not here | Clean | Consider adding an active NFA-vs-DFA power check at Arc 4/6, not just Arc 12 (P3) |
| 5 | Regular representations | Regex/grammar workbenches; genuinely independent test oracle (`independent_matches`, defined fresh in the test file) | — | Correct | Not deeply audited | Real construction | — | Clean | Use Arc 5's independent-oracle pattern as the house standard (P3) |
| 6 | Conversions | Thompson-construction debugger with 3 real randomized injected defects | — | Correct — table-filling minimization is a real Myhill-Nerode fixpoint | Not deeply audited | Real debugging | — | Clean | None required |
| 7 | Finite-memory limits | Whole arc — confirmed cohesive, appropriate investigation | — | Not re-audited this pass (no math-layer files reviewed) | Not audited | Investigation-appropriate | Evidence-vs-proof reasoning throughout | Clean | None required |
| 8 | Pumping/closure/decision | Proof builder — exhaustive-decomposition-gated non-regularity proof; reorder-the-quantifiers puzzle | — | Correct — quantifier order and disproof engine both verified in code, not just described | Not deeply audited | Real proof assembly, correctly rejects partial disproofs at the capstone stage | Pumping-proves-regularity actively tested | One P3: test oracle co-located with production model rather than freshly re-derived | None required beyond P3 |
| 9 | PDA | Real push/pop/replace stack simulation; real injected-defect debugger | "Run/observe → pick explanation → Check" repetition cluster (9.1/9.3/9.5/9.6, ~20 stages, flagged in a prior pass) | Correct — immutable `Configuration`/`Stack` verified to prevent branch aliasing; independent-oracle exhaustive predicate cross-check confirmed non-circular | Not deeply audited | Real | PDA-stores-entire-input not confirmed tested (flagged UNVERIFIED) | Clean; title collision with 12.6 already fixed in a prior pass | Backlog item, already documented |
| 10 | CFG | Real grammar/parse-tree/ambiguity-forensic construction | 11.6-adjacent weak-interactivity note applies more to Arc 11 | Not deeply re-audited this pass | Not audited | Real | Ambiguity-is-derivation-order UNVERIFIED this pass | Clean | Follow-up spot-check recommended (P3) |
| 11 | CNF/GNF/CYK | CYK table (confirmed: real `CYKTable` state, color reinforces but never replaces per-cell nonterminal-set labels) | Mission 11.6 ("The Grammar Computation Engine") — the single weakest-interactivity mission outside Arc 14, already flagged in a prior pass | Not deeply re-audited this pass | CYK confirmed accurate and pedagogically well-ordered (bottom-up span order mirrors the real algorithm) | Real | — | Clean | Backlog item, already documented |
| 12 | CFG↔PDA | DPDA-vs-NPDA real power contrast (the one place NFA-vs-DFA-style power misconceptions are actively tested) | — | Not deeply re-audited this pass | Not audited | Real | Every-CFL-has-a-DPDA actively tested here | Clean | None required |
| 13 | CFL limits | CFL Pumping Machine / Attack Every Decomposition — both genuinely strong, real (Bad-Proof Clinic already present) | Missions 13.1–13.3 (~31 stages, a "scenario → radio opinion → Check" quiz-chain with little real engine manipulation, flagged in a prior pass) | Correct — two-region pumping verified, exhaustive-oracle tests confirmed non-circular | Not deeply audited | Real for 13.4+ | One-failed-decomposition-proves-non-CFL actively tested | Clean | Backlog item, already documented |
| 14 | Turing Machines | Tape workshop, mark/sweep debugger, real broken-variant debugging | Missions 14.2/14.6/14.7 — genuinely redesigned in a prior pass this session (passive exposition → real puzzles/simulations), verified both by AppTest and live browser click-through this pass | Correct — undefined-transition-as-implicit-reject is a single consistent convention | Tape view confirmed the strongest-accessibility visualization in the course (pure text, zero color dependency) | Now-real (post-redesign) | TM=CPU not directly re-verified this pass | Clean | Remediated; `arc14_traceability.py` prose still describes pre-redesign framing (P3, documented) |
| 15 | Decidability/PCP/Rice | PCP domino board (confirmed live: real concatenation/comparison), diagonalization proof lab (flagship, protected) | Missions 15.3/15.5/15.7 (~17 stages of Continue-click-through exposition, same defect class as pre-redesign Arc 14, not yet remediated) | Correct — reduction direction, Rice's two conditions, PCP/MPCP all verified with no new defect found; PCP math explicitly not touched | Not deeply audited beyond PCP board | Real for 15.2/15.4/15.6/15.8; weak for the flagged clusters | Recognizable≠decidable and undecidable≠impossible-to-execute both actively tested | Clean | **P1-adjacent priority backlog**: same redesign already proven successful in Arc 14 should be applied here |
| 16 | Final capstone | Case pool (exhaustively independently verified), cross-stage state propagation (verified this session, live) | Mode B's guess-and-check gate structure (§1, §14) | Correct — case pool math verified, no new defect | Not deeply audited (Case Atlas explicitly deferred, confirmed harmless — no dangling consumer) | **P1 finding**: assessment integrity gap | Recognizable-undecidable explicitly named as a target | Clean | Fix required (see §28) |

## 4. Prerequisite/Sequencing Audit

Not independently re-verified stage-by-stage this pass (out of realistic scope given the audit's breadth); no research fork or live check surfaced a case of a definition appearing before its motivating problem, or notation introduced before need. The course's own established pattern — Arc 2 (memory) → Arc 3 (DFA) → Arc 4 (NFA) → Arc 6 (conversions) → Arc 7 (limits) → Arc 8 (proof) — was spot-confirmed coherent via the live browser walkthrough (Arc 3's "Build the Checker" explicitly opens with "You've retrieved a memory design, formalized it, and watched machines run" — a genuine explicit bridge from Arc 2). Flagged as **not exhaustively re-audited**, not as clean.

## 5. Conceptual Clarity Audit

Spot-checked, not exhaustive. Confirmed strong: ε vs ∅ vs {ε} (explicitly named in Arc 1's own mission description, live-verified); evidence vs. proof (explicitly tested at multiple points, Arc 1/3/8/13/15/16); bounded search vs. proof (PCP's `NO_SOLUTION_FOUND_WITHIN_BOUND` vocabulary, verified in the Arc 15 completeness pass earlier this session). Not independently re-verified this pass: DPDA vs. NPDA depth beyond the one confirmed test in Arc 12; semantic vs. syntactic property depth beyond the confirmed `index=None` widgets in the Rice microscope.

## 6. Mathematical Correctness Audit

**No P0 defects found.** Full detail from both research passes:

- Arc 3 DFA reference machines hand-traced correct against independent predicates.
- Arc 4 NFA existential acceptance correctly checks the final active set only (never "visited an accept state mid-path"); epsilon closure is cycle-safe BFS.
- Arc 6 minimization (`table_filling`) is a genuine Myhill-Nerode fixpoint implementation with correct termination.
- Arc 8 Pumping Lemma quantifier order (`PUMPING_LEMMA_QUANTIFIERS`) is textbook-correct (∃p ∀w ∃xyz-constraints ∀i); the disproof engine requires ALL valid decompositions to break, never accepting one convenient case — verified by reading the actual gating code (`if proof_check.all_broken:`).
- Arc 9 PDA: both acceptance modes genuinely implemented; `Configuration`/`Stack` are immutable, structurally preventing nondeterministic-branch aliasing (independently confirmed by a dedicated post-divergence-independence test).
- Arc 13 CFL Pumping Lemma: `pump(i)` = `u + v*i + w + x*i + y` — genuinely pumps both regions together, not a copy of the regular Pumping Lemma's single-region logic; `|vwx|<=p` and `|vx|>=1` correctly enforced.
- Arc 14 TM: undefined-transition-as-implicit-reject is one single, consistently applied convention.
- Arc 15/16: reduction direction, Rice's Theorem's two real conditions, and the PCP/MPCP construction were all re-checked for any NEW defect and none was found; the PCP math itself was explicitly not touched, per instruction.

## 7. Independent-Oracle Audit

Strongest pattern found: `toc_regex_model_tests.py`'s `independent_matches` and `toc_memory_model_tests.py`'s independently hand-counted fixtures — both genuinely re-derived in the test file, not imported from the production module. Weakest pattern found (P3, not a math defect): `toc_dfa_model_tests.py`/`toc_nfa_model_tests.py` import their "independent" oracle (`INDEPENDENT_PREDICATES`) from the production model module itself rather than re-deriving it in the test file — independent of the *execution engine*, but not of the *authoring process*. Arc 9 (PDA) and Arc 13 (CFL pumping) both confirmed to use genuinely independent, freshly-written oracles (exhaustive predicate cross-checks, brute-force itertools reference). No circular test (production output checked against its own output) was found anywhere in either research pass.

## 8. Edge-Case Audit

Confirmed present: empty string handling in DFA/NFA exhaustive sweeps (`_all_strings` starts at `[""]`), incomplete-DFA detection (missing transitions correctly flagged, not silently treated as reject), minimal pumping length structural enforcement (`len_y` starts at 1, enforcing `|y|>0` by construction rather than a runtime check), non-halting/TRUNCATED-vs-REJECT distinction (TM, PCP, and Arc 16's wrapped-K case all independently confirmed to never conflate truncation with a proof of non-membership). Not exhaustively re-verified this pass: CNF/GNF edge cases, DPDA vs. NPDA edge cases.

## 9. Learning-Experience Audit

This is the dimension most affected by the prior session's own two audits (course-wide type-metadata correction, then the Arc 14 interaction redesign). Current state, confirmed by the research forks and live browser QA:

- **Remediated**: Arc 14 missions 14.2/14.6/14.7 — previously ~21 stages of pure "read → Continue," now real puzzles/predict-then-reveal checks/manipulable simulations, verified via AppTest and live click-through this pass (one live "Correct." confirmed on the redesigned encoding puzzle).
- **Not yet remediated, same defect class**: Arc 15 missions 15.3/15.5/15.7 (~17 stages) and Arc 13 missions 13.1–13.3 (~31 stages) and Arc 9 missions 9.1/9.3/9.5/9.6 (~20 stages). These were catalogued as backlog in the prior session's own report and remain accurate as of this audit — no new stage-level redesign was performed this pass (this pass's scope was audit-first, per its own explicit remediation policy).

## 10. Experience-Type Distribution

Mission-level (verified via the real `core.learning_path.get_learning_path` loader, unchanged since the prior session's fix): `lab` 43, `workshop` 27, `puzzle` 19, `capstone` 15, `investigation` 7, `story` 1 — 6 distinct types, confirmed live (Course Overview → "Learning Methods: 6"). This distribution is a real reflection of dominant interaction pattern per mission, not an artificial quota. Stage-level patterns are NOT uniformly labeled course-wide — only Arc 14's three redesigned missions carry the `experience_type` stage metadata added in the prior pass; the master's own instruction not to "pretend mission labels prove stage-level variety" is honored here by explicitly naming the remaining repetition clusters in §9 rather than claiming the mission-level fix resolved them.

## 11. Visualization Audit

| Visualization | Purpose | Accuracy | Interaction | Weakness |
|---|---|---|---|---|
| DFA graph (`dfa_graph.py`) | Show states/transitions/execution | Accurate, deterministic layout | Real (button-driven, deliberately not click-select) | None found |
| NFA/ε-NFA graph (`nfa_graph.py`) | Show active-state SET | Accurate | Real, `active_states` is a genuine set | None found; ε-transitions triple-redundantly marked (color+dash+text) |
| TM finite-control graph (`tm_graph.py`) | Show TM states/transitions | Accurate | Real | Accept/reject rings differ only by hue, no secondary shape cue (P3, minor accessibility) |
| TM tape (`toc_tape_view.py`) | Writable/revisitable memory | Accurate | Real, driven by real `Configuration` | None — strongest accessibility design in the course (pure monospace text, zero color dependency) |
| CYK table (`cyk_table_graph.py`) | Structured DP composition | Accurate | Real, reflects actual `CYKTable` state | None found; color reinforces, never replaces, per-cell text labels |
| PCP domino board | Sequence matching / undecidability intuition | Confirmed accurate live (real top/bottom concatenation and comparison) | Real | None found |

**Not audited this pass** (explicitly flagged, not silently assumed fine): Pumping Lab window, PDA computation-tree graph, GNFA state-elimination diagram, parse-tree renderer, diagonalization/reduction diagrams, computability boundary map. Given the consistent high discipline found in every module actually read, similar quality is plausible but unverified for these specific modules.

## 12. Proof Interaction Audit

- Arc 8 (regular Pumping Lemma): **enforces valid logic** — exhaustive-decomposition gating confirmed in code, one-example "proofs" cannot pass the capstone-level check.
- Arc 13 (CFL Pumping Lemma): confirmed strong, real Bad-Proof Clinic pattern already present.
- Arc 16 (final defense): **P1 finding** — free-text justification/limitations fields are required to be non-empty but their content is never validated; a learner can type placeholder text and still pass as long as the separate multiple-choice classification is correct. This means the "defense" is not actually enforced as a defense — only the final classification pick is graded.

## 13. Machine Execution Audit

TM, PDA, DFA/NFA, and PCP execution all confirmed to use real engines producing real traces, never canned/fabricated results (spot-checked in code across all research passes and live-verified for DFA construction and PCP matching). No instance found of a "simulation" that fakes its output.

## 14. Assessment Alignment

**P1 finding, detailed**: Arc 16 Mode B (Missions 16.7–16.8) — every gated stage (`inspect_case` → `submit_formal_classification`, etc.) is a "pick from a small fixed enumeration (≤11 options) + Check," retriable with no attempt limit or penalty. A persistent learner can brute-force-guess each gate to completion without genuine reasoning, and each wrong guess itself leaks information ("this option is wrong") even in a mode explicitly specified to withhold hints (`toc_arc16_console.py`'s `render_case_statement` never leaks the answer directly, but the gate-and-retry structure itself is an indirect information channel the master prompt's own Mode B design intent argues against). This is a real, traceable finding — not present in the answer-leakage audit's direct-text-leakage sense, but a structural assessment-validity gap.

Elsewhere, assessment generally matches instruction: DFA/NFA/CFG are assessed via real construction (not just recognition), Pumping Lemma via real decomposition-attack, CYK via real table interaction, reductions via real machine-building. Recognition-only assessment (radio+Check) is appropriately used for smaller diagnostic checks (misconception-catching), not as the sole measure of a major construction skill.

## 15. Misconception Coverage

Full detail from the dedicated research fork — summary:

| Status | Count (of ~19 named) | Examples |
|---|---|---|
| COVERED (actively tested, not just mentioned) | 8 | Testing-proves-correctness, pumping-proves-regularity, one-failed-decomposition, every-CFL-has-DPDA, undecidable≠impossible-to-execute, construction-failure≠nonregularity-proof, recognizable≠decidable (via real demonstration) |
| WEAK (mentioned at introduction, actively tested only later/elsewhere) | 2 | Minimization-changes-language, NFA-more-powerful-than-DFA |
| UNVERIFIED this pass (not found in the time available, not confirmed absent) | 5+ | Ambiguity-is-derivation-order, PDA-stores-entire-input, more-expressive-means-more-practical, Halting-only-pathological, PCP-irrelevant, hierarchy-is-vocabulary |
| GAP (searched for, not found anywhere) | 1 | NFA-necessarily-faster |

The UNVERIFIED category is reported honestly as a research-budget limitation, not claimed as either covered or missing.

## 16. Answer-Leakage Audit

**Clean.** Every graded radio/selectbox widget checked across `proof_builder.py` (12/12), `quantifier_tracker.py` (15/15), and the applicable widgets in `tm_reduction_forge.py` (2/2 graded ones; the other 3 are ungraded machine-picker inputs, correctly not defaulted to a "hidden answer") uses `index=None` — no pre-selected correct answer anywhere checked. Arc 16's `render_case_statement` confirmed to never render `expected_classification`/`proof_strategy`/`admissible_model_types`. The Rice property-exploration selectboxes that lack `index=None` are open-ended exploration tools with no hidden correct answer, not quizzes — correctly not a leak.

## 17. Case File Audit

Persistence lifecycle, backfill discipline, and append-vs-overwrite behavior for the specific fields claiming to append (`set_arc16_hypothesis`, etc.) are all confirmed correct in code. **One P2 documentation defect found**: the module's own top docstring claims "every write function APPENDS; nothing here ever overwrites" — but the majority of single-value setters (`set_arc13_boundary_classification`, `set_arc16_selected_model`, `set_arc16_evidence`, etc.) plainly overwrite via assignment. This is a real mismatch between documentation and code (the master's own §50 concern), not a functional defect — overwriting a "current state" field is arguably correct behavior, but the blanket claim is false.

## 18. Sandbox Audit

Confirmed real engines (not canned behavior) in a representative sample (CYK, halting oracle, reduction forge, PCP domino/microscope). Confirmed structural isolation: every Sandbox catalog entry's `instance_id` is `sandbox_`-prefixed, and `interaction_tracking`'s namespace/instance-id keying makes cross-contamination with Learn-mode completion structurally impossible, not just conventionally avoided.

## 19. Navigation/UX Audit

**One real bug found and fixed during this audit**: `pages/progress.py`'s `_render_header` rendered a hardcoded Computer-Networks-specific caption ("Track your journey from networking fundamentals to complete network design.") on the Progress page for **every course**, including Theory of Computation — confirmed live in the browser before the fix, and confirmed live afterward showing the correct Theory of Computation description. Fixed by using the already-available `course.description` parameter (one-line change, zero risk, generic platform file). No other hardcoded course-specific or stale "investigation" wording was found in generic page chrome (`pages/missions.py`, `components/layout.py` both grepped clean).

## 20. State/Persistence Audit

All 7 shared cross-stage session-state keys found across the ToC component tree (`arc16_168_shared`, `arc16_167_shared`, `arc16_164_shared`, `arc16_161_shared`, `arc15_diag_shared`, `arc15_capstone_shared`, `toc148_shared`) are pairwise distinct — zero collisions. No automated test currently enforces this uniqueness going forward (P3, cheap insurance recommended). Live-verified this session: Mission 16.8's `arc16_168_shared` genuinely persists across independently-rendered stages (already verified in a prior pass this session); Course Hub/Learn/Concepts/Sandbox/Progress navigation round-trip confirmed live this pass with no lost state.

## 21. Responsive/Accessibility Audit

**Not executed this pass** — time-constrained (a tool rate limit was hit during the browser QA phase before a narrow-viewport check could be performed). Reported honestly as NOT EXECUTED, not assumed passing. The TM tape visualization's pure-text, zero-color-dependency design (§11) is a strong accessibility foundation by construction, but this is inferred from code, not confirmed via an actual narrow-viewport or screen-reader test.

## 22. Performance Audit

Not independently re-profiled this pass. No research fork or live session surfaced a case of unbounded search, unnecessary per-rerun recomputation, or expensive relayout — the existing PCP/CFL-pumping/CYK engines are all bounded-search or fixpoint algorithms by design (confirmed in the math-correctness passes), consistent with the course's documented performance strategy.

## 23. Course-Isolation Audit

**Clean.** Zero cross-course imports (`from components.computer_networks`/`machine_learning`/`computer_architecture`) found anywhere in `components/theory_of_computation/`. Zero hardcoded `course_id == "..."` branches found in ToC components.

## 24. Cross-Course Regression

All 4 courses load successfully via the real `core.course_loader.load_course`/`core.learning_path.get_learning_path`: Computer Networks (27 missions, 22 path entries — a pre-existing prerequisite-filtering discrepancy unrelated to this session's changes, not a new regression), Machine Learning (90/90), Computer Architecture (99/99), Theory of Computation (112/112, 6 distinct types). Computer Architecture's own regression suite (`final_capstone_model_sanity_tests.py`) re-run live: **ALL NUMERICAL SANITY CHECKS PASSED.**

## 25. Browser QA

| Scenario | Status | Notes |
|---|---|---|
| A. Course navigation (Hub→Learn→Concepts→Sandbox→Progress→back) | PASS | All 5 pages loaded correctly; state preserved across navigation |
| B. Arc 1 foundational | PASS | Real position-click string-anatomy interaction; ε/∅/{ε} explicitly distinguished in the mission text |
| C. Arc 3 DFA construction | PASS | Real per-transition selectbox controls, state-meaning fields, live Machine Status feedback confirmed |
| D. Arc 4 NFA active-state | NOT EXECUTED | Time/rate-limit constrained |
| E. Arc 6 conversion | NOT EXECUTED | Time/rate-limit constrained |
| F. Arc 8 proof | NOT EXECUTED | Time/rate-limit constrained |
| G. Arc 9 PDA | NOT EXECUTED | Time/rate-limit constrained |
| H. Arc 10 CFG | NOT EXECUTED | Time/rate-limit constrained |
| I. Arc 11 CYK | NOT EXECUTED | Time/rate-limit constrained |
| J. Arc 13 CFL-limit | NOT EXECUTED | Time/rate-limit constrained |
| K. Arc 14 TM | PASS (from earlier in this same session) | The redesigned encoding-puzzle stage was live-verified with a real "Correct." result during this session's prior pass |
| L. Arc 15 — highest priority | PARTIAL PASS | PCP domino board live-verified this pass (real concatenation/comparison, `match=False` confirmed for a real wrong sequence); recognizer/decider, diagonalization, reduction, and Rice classification were live-verified in this session's earlier Arc 16 implementation pass (documented in `ARC15_IMPLEMENTATION_REPORT.md`) but not re-clicked fresh this pass, since no Arc 15 interaction code changed between then and now; Reduction Forge's own click-through remains NOT EXECUTED as in the prior report |
| M. Arc 16 final assessment | NOT RE-EXECUTED this pass (verified live in this session's earlier Arc 16 pass) | Cross-stage propagation and Case File dossier already confirmed live earlier this session |
| N. Responsive/narrow viewport | NOT EXECUTED | Time/rate-limit constrained |

A real, unplanned finding emerged from browser QA itself (§19): the Progress-page cross-course string bug, found only by actually looking at the rendered page, not by reading code.

## 26. Previous-Known-Limitations Review

| Limitation | Status |
|---|---|
| Arc 15 browser status | Still valid as a partial gap — PCP domino board now confirmed live this pass; Reduction Forge click-through remains NOT EXECUTED |
| Arc 15 PCP construction constraints | No longer an open question — explicitly re-checked this pass for any NEW defect; none found; scope (MPCP not unrestricted PCP) remains an intentional, documented design choice |
| Arc 16 missing Case Atlas | Still absent, confirmed **still safe to defer** — this pass's technical audit specifically confirmed no code currently synthesizes a cross-case hierarchy from the heterogeneous Arc 7/13/15/16 classification shapes, so the deferral has caused no dangling or broken consumer |
| Arc 16 missing Sandbox tools | Still absent, no change this pass |
| Arc 16 Proof Court / evidence-proof audit component | Still absent, no change this pass |
| Arc 16 narrow viewport | Still not executed (this pass also could not execute it, see §21) |
| Arc 13/9/15 repetitive stage clusters | Still valid, unchanged since the prior pass's own documentation |
| Arc 14 traceability prose | Still valid — `arc14_traceability.py` still describes the pre-redesign framing for 14.2/14.6/14.7; stage_modes lists themselves remain structurally correct |
| Registry debt | None found |
| **New this pass**: Case File docstring overclaim (§17) | New finding, not previously documented |
| **New this pass**: Arc 16 Mode B guess-and-check assessment gap (§14) | New finding, not previously documented — recommended fix in §28 |
| **New this pass, already fixed**: Progress page cross-course string leak (§19) | Resolved during this audit |

## 27. Documentation Accuracy

One correction made this pass: `case_file.py`'s module docstring's blanket "every write function APPENDS" claim does not match the actual code for most Arc 13–16 single-value setters (§17) — flagged as a documentation defect to fix, not fixed in this pass (a documentation-only change affecting a heavily-used shared file was judged lower priority than the P1 assessment finding, and is recommended as a quick, low-risk follow-up). No report in this course's history was found claiming "browser verified" for a scenario that was never actually clicked — every prior report's NOT EXECUTED items were labeled honestly, which this audit's own findings corroborate.

## 28. Prioritized Remediation List

| Finding | Severity | Why it matters |
|---|---|---|
| Arc 16 Mode B permits completion via exhaustive small-enumeration guessing, with wrong guesses leaking information even under a "no hints" mode | **P1** | The course's own capstone assessment is the one place transfer and independent reasoning are supposed to be non-negotiably required; a guessable gate undermines the entire "final independent case" premise. Recommended fix: add either an attempt limit before a stage locks/requires instructor-style review, or restructure gates to require constructive input (e.g. typing a justification that's checked for real content, not just non-emptiness) rather than pure multiple-choice-with-retry. |
| Arc 16 final-defense free-text fields are required non-empty but never validated for content | **P1** (same root cause as above) | A learner can pass with placeholder text in the "defense" — the one part of the capstone meant to force articulated reasoning. Recommended fix: at minimum, check the free-text field references real terms from the case (alphabet symbols, chosen model name) rather than accepting any non-empty string. |
| Arc 15 missions 15.3/15.5/15.7 passive-exposition clusters (~17 stages) | P2 | Same defect class already proven fixable in Arc 14 this session; lower urgency than the Arc 16 finding but higher-value than most remaining backlog since it's the "highest priority" arc per repeated instruction. |
| Arc 13.1–13.3 and Arc 9.1/9.3/9.5/9.6 quiz-chain clusters | P2 | Real but lower severity — these are graded, real checks, just repetitive in structure. |
| Case File module docstring overclaims append-only behavior | P2 | Documentation/reality mismatch; no functional harm, cheap to fix. |
| Arc 14 traceability prose describes pre-redesign framing | P3 | Cosmetic, does not affect learner experience or test validity. |
| TM accept/reject graph rings differ only by color hue | P3 | Minor accessibility polish; the plain-text status caption elsewhere mitigates it in practice. |
| No automated test enforces shared-session-state-key uniqueness | P3 | Cheap insurance against future collision; no current collision exists. |
| Several syllabus misconceptions UNVERIFIED (not confirmed present or absent) due to research-budget limits | P3 | Recommend a focused follow-up grep/read pass specifically for: ambiguity-is-derivation-order, PDA-stores-entire-input, more-expressive-means-more-practical, Halting-only-pathological, PCP-irrelevant, hierarchy-is-vocabulary. |
| NFA-necessarily-faster misconception not found anywhere | P3 | Genuinely minor — a small, easy addition to an existing NFA/DFA contrast stage. |

## 29. Final Learner-Experience Narrative

A learner starting Arc 1 encounters real strings, click-driven position inspection, and an explicit early confrontation with ε vs. ∅ vs. {ε} — not lecture-first. By Arc 3 they are building four real DFAs by hand with decreasing scaffolding, using genuine per-transition controls and live behavioral feedback, then auditing and repairing someone else's broken machine. Arc 4 shows them a real set of simultaneously-active NFA states, distinctly marked from any single-path DFA execution. Arcs 6–8 walk them through real conversions and then the course's most rigorously-gated proof experience, where a Pumping Lemma "proof" cannot be faked by one convenient decomposition. Arc 9–13 hand them a stack, then a grammar, then a CYK table, then the CFL Pumping Lemma's two-region version of the same discipline Arc 8 taught — genuinely deeper application of a previously-learned proof pattern, not a new unrelated skill. Arc 14 (freshly redesigned this session) makes them actively predict and verify a Turing machine's tape, transitions, and encoding rather than reading about them. Arc 15 hands them a real, playable PCP board and a diagonalization proof they must reconstruct step by step, though several of its stages still lean on passive reading more than the course's own best moments do. Arc 16 asks them to classify, construct, attack, and defend a case they've genuinely never seen — but a sufficiently persistent learner could currently pass this final gate by exhaustive guessing rather than genuine transfer, which is the one place this narrative's ending does not yet match its own ambition.

## 30. Final Recommendation

**What is ready**: the mathematical core of the entire course (Arcs 1–16), verified with no P0 defects across two independent deep-read passes; the visualization layer's core reusable graph/tape/table modules, verified accurate and appropriately non-color-dependent; the Sandbox's structural isolation guarantees; course isolation; and the vast majority of the course's assessment and misconception coverage.

**What must be fixed**: the Arc 16 Mode B assessment-integrity gap (§14, §28) — this is the course's own capstone, and a guessable final gate is a real defect in exactly the place the course cares most about, per the master's own Arc 16 audit questions (§24 of the original prompt). This should be fixed before the course is presented as a complete, trustworthy final assessment.

**What can safely remain as documented backlog**: the Arc 15/13/9 passive-exposition and quiz-chain clusters (P2, same fixable pattern already proven in Arc 14), the Case File docstring correction (P2), and the several P3 polish items in §28.

**What should NOT be changed**: the regular and CFL Pumping Lemma engines, the PDA immutability design, the PCP reduction mathematics, the NFA active-state and TM tape visualizations, Arc 7's cohesive investigation structure, and the Arc 16 case pool's underlying mathematics — all independently verified correct and pedagogically strong; none of these should be touched merely because a redesign pass is happening elsewhere.

## Appendix: Required Tables A and E

### Table A: Syllabus Requirement Traceability (representative selection — full topic list covered narratively in §2)

| Syllabus requirement | Arc | Mission(s) | Taught? | Practiced? | Assessed? | Visualization | Gap? |
|---|---|---|---|---|---|---|---|
| ε / ∅ / {ε} distinction | 1 | 1.1–1.2 | Yes | Yes (real position/membership clicks) | Yes | String anatomy view | No |
| DFA formal definition + construction | 3 | 3.1–3.6 | Yes | Yes (4-machine construction workshop) | Yes (audit + debug) | DFA graph | No |
| NFA existential acceptance | 4 | 4.1–4.6 | Yes | Yes | Yes | Active-state-set graph | No |
| Regex/grammar/Moore/Mealy equivalence | 5 | 5.1–5.7 | Yes | Yes | Yes (capstone synthesis) | Not deeply audited | Unaudited, not confirmed missing |
| Thompson/subset/minimization/GNFA | 6 | 6.1–6.6 | Yes | Yes (real debugger with injected defects) | Yes | Not deeply audited | No |
| Finite-memory limits | 7 | 7.1–7.6 | Yes | Yes (sustained investigation) | Yes | Not audited | No |
| Regular Pumping Lemma + closure | 8 | 8.1–8.7 | Yes | Yes (exhaustive-decomposition-gated proof) | Yes | Not deeply audited | No |
| PDA / stack / acceptance modes | 9 | 9.1–9.7 | Yes | Yes | Yes | Not deeply audited | No |
| CFG / derivation / ambiguity | 10 | 10.1–10.8 | Yes | Yes | Yes | Not deeply audited | Ambiguity-misconception coverage UNVERIFIED |
| CNF/GNF/CYK | 11 | 11.1–11.8 | Yes | Yes (CYK confirmed real) | Yes | CYK table confirmed accurate | 11.6 weak interactivity (documented backlog) |
| CFG↔PDA correspondence | 12 | 12.1–12.8 | Yes | Yes | Yes | Not deeply audited | No |
| CFL Pumping Lemma (two-region) | 13 | 13.1–13.8 | Yes | Yes (13.4+) | Yes | Not deeply audited | 13.1–13.3 passive quiz-chain (documented backlog) |
| TM / variants / encoding / universal machine | 14 | 14.1–14.8 | Yes | Yes (post-redesign, verified live) | Yes | Tape view confirmed strong | Traceability prose stale (P3) |
| Decidability / PCP / Rice | 15 | 15.1–15.8 | Yes | Yes (PCP confirmed live) | Yes | PCP board confirmed accurate | 15.3/15.5/15.7 passive clusters (P2 backlog) |
| Final independent classification/proof/defense | 16 | 16.1–16.8 | Yes | Yes | **Weak** (guessable gates, unvalidated free text) | Not deeply audited (Atlas deferred, confirmed harmless) | **P1: assessment-integrity gap** |

### Table E: Findings Summary

| Finding | Severity | Evidence | Learner impact | Recommended action |
|---|---|---|---|---|
| Arc 16 Mode B gates completable via exhaustive small-enumeration guessing; wrong guesses leak information | P1 | Code trace of `arc16_examination_board.py`/`arc16_final_case_defense.py` completion checks (research fork) | Undermines the capstone's transfer-assessment purpose | Add attempt limits or require constructive (checked) input, not just retriable multiple-choice |
| Arc 16 final-defense free-text fields required non-empty but content unvalidated | P1 (same root cause) | Same code trace | A learner can "defend" with placeholder text | Validate free-text content references real case terms |
| Arc 15 missions 15.3/15.5/15.7 passive-exposition clusters (~17 stages) | P2 | Research-fork stage-by-stage code read | Weaker learning in the course's highest-priority arc | Apply the same redesign already proven in Arc 14 |
| Arc 13.1–13.3, Arc 9.1/9.3/9.5/9.6 quiz-chain repetition (~51 stages combined) | P2 | Prior-pass + this-pass research forks | Repetitive but still graded/real | Documented backlog, lower urgency |
| Case File docstring overclaims append-only behavior | P2 | Direct read of `case_file.py` docstring vs. setter implementations | Misleading to future maintainers, no functional harm | Correct the docstring |
| Progress page hardcoded Computer-Networks string shown for all courses | P2→**Fixed** | Live browser observation + `pages/progress.py:172` | Confusing, unprofessional cross-course leak | Fixed this pass (`course.description`) |
| TM accept/reject graph rings differ only by color hue | P3 | `tm_graph.py` code read | Minor accessibility polish | Add a secondary shape/dash cue |
| No automated shared-session-state-key uniqueness test | P3 | Grep across all ToC components | None currently; future-collision risk | Add a cheap course-wide uniqueness test |
| Several misconceptions UNVERIFIED (research-budget limited) | P3 | Fork explicitly reported time-out before completing | Unknown coverage for ~6 named misconceptions | Follow-up targeted grep/read pass |
| Arc 14 traceability prose describes pre-redesign framing | P3 | `arc14_traceability.py` vs. actual current component code | Documentation only | Update prose to match new interactions |

## Answer to §60's Most Important Question

**If a capable student starts this course with no prior Theory of Computation knowledge and reaches Arc 16, is there strong evidence that they can actually understand, construct, execute, debug, prove, disprove, classify, and transfer the ideas of the course?**

For construct, execute, and debug: yes — strong, direct evidence (real DFA/NFA/PDA/TM/CFG construction workshops with real engines, real injected-defect debugging labs, verified in code and live in the browser). For prove and disprove: strong evidence for the regular and CFL Pumping Lemmas specifically (exhaustive-decomposition gating verified in code) and for diagonalization/reduction (verified live in this session's Arc 16 pass); weaker evidence for Arc 16's own final proof/defense step, where the content of a learner's stated defense is not actually checked. For classify and transfer: strong evidence up through Arc 15 (Rice/reduction/recognizer-decider distinctions actively tested); the intended strongest transfer test — Arc 16's sealed and final cases — currently has a real, fixable gap that allows completion without necessarily demonstrating transfer. The evidence supports a **qualified yes**: the course teaches the target skills well through Arc 15, and Arc 16 tests them in the right shape but with an assessment-integrity gap that should be closed before treating the capstone's completion as reliable evidence of learner mastery.
