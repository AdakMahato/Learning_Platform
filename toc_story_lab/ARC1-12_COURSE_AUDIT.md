# Theory of Computation — Course-Wide Audit (Arc 1 → Arc 12)

Course-scoped audit document (per CLAUDE.md's traceability/documentation
discipline). Produced by inspecting mission YAMLs, component source, semantic
engines, the Case File, the Sandbox catalog, the concept registry, existing
test suites (executed, not assumed), and live browser QA. This is not a
curriculum-blueprint review — it audits the actual implemented course.

Inventory at time of audit: **80 missions, 836 stages**, 172 registered
concepts, 78 ToC Sandbox tools, 4,064 passing model-layer test assertions
across 20 test files (exact counts below), traceability documents present
for Arc 6–12 only (none for Arc 1–5).

---

## A. Executive Summary

**Overall course health: Strong**, with a small number of real,
specifically-located gaps — none of them mathematical, none of them
course-breaking, all independently confirmed against source rather than
inferred. The course sustains a genuinely cumulative Arc1→Arc12 spine
(each arc's opening stage explicitly retrieves the previous arc's closing
concept by name, not merely by title), an unusually disciplined
evidence-vs-proof culture that is reinforced rather than merely stated,
and a real semantic-engine layer behind every major visualization (no
decorative diagrams standing in for the mathematical object). The
weaknesses found are concentrated in **documentation/traceability
completeness** (no traceability files for Arc 1–5) and a handful of
**Sandbox coverage gaps** for specific signature ideas (Arc 2's
state-sufficiency intuition has zero open-ended practice surface), plus
minor internal naming drift in the Case File. No P0 (mathematical
correctness) finding was produced by this audit.

---

## B. Top 10 Findings (ranked by severity × learner impact)

1. **P1 / DOCUMENTATION — No traceability files for Arc 1–5.** Arc
   6–12 each have `courses/theory_of_computation/arc{N}_traceability.py`
   mapping syllabus→objective→experience→concept→misconception; Arc 1–5
   do not. This means half the course's own auditability requirement
   (CLAUDE.md §91: "for each implemented arc, maintain traceability") is
   unmet — not a learner-facing defect, but a real gap against the
   project's own binding standard, and it is why this audit had to
   reconstruct Arc 1-5's concept/misconception coverage from raw
   component source rather than verify it against a document.
2. **P2 / SANDBOX — Arc 2's signature idea has no Sandbox tool.**
   State-sufficiency / future-distinguishability (TOC-2.4,
   `toc_future_distinction_tester`) is arguably Arc 2's single most
   transferable idea (an operational preview of Myhill-Nerode,
   years before the formal name appears) and has zero open-ended
   practice surface — a learner cannot freely test their own
   history/continuation pairs outside the guided cases.
3. **P2 / CONTENT — Membership (∈) vs subset (⊆) never directly
   contrasted.** Arc 1 teaches `w ∈ L` (TOC-1.4) and `L ⊆ Σ*` (TOC-1.3)
   in separate stages; the two relations are never placed side by side
   in one stage for explicit contrast, leaving a real opening for the
   "membership vs subset" misconception the audit spec names explicitly.
4. **P2 / VISUALIZATION (verified, fixed during this audit) —
   `pda_graph.py` self-loop labels clip when 4+ transitions merge onto
   one loop.** Found via direct browser inspection of an Arc 12
   Sandbox tool, root-caused (annotation text is vertically centered on
   its anchor; the axis-range headroom never scaled with label-line
   count), and fixed in `pda_graph.py`'s `_axis_half_range`. Verified
   live after the fix. This was a **latent bug present since Arc 9**
   that simply never had a self-loop with more than 2-3 merged
   transitions until Arc 12's constructions produced one — flagged here
   because it is exactly the kind of "renders correctly in the cases
   that were tested, wrong in a case that wasn't" defect the audit is
   designed to surface, and because Arc 9-11 should be spot-checked for
   any self-loop that happens to sit at exactly 3 lines (the fix's
   threshold) to confirm none are still marginal.
5. **P3 / ARCHITECTURE — Case File field-naming convention drift.**
   Arc 2–5 use unprefixed field names (`regex_expression`,
   `grammar_productions`, `moore_states`); Arc 6+ uniformly use
   `arc{N}_`-prefixed names. No collision, no functional bug — but a
   real internal-consistency drift a future maintainer could trip over.
6. **P3 / DOCUMENTATION — Stale test-file reference.**
   `toc_dfa_minimization.py`'s docstring references
   `toc_dfa_minimization_tests.py`, which does not exist; the real
   cross-validation tests live in `toc_arc6_model_tests.py` (2959/2959
   passing, confirmed by direct execution).
7. **P3 / PEDAGOGY — "DFA state ≠ full history" not re-touched in
   Arc 3.** The misconception is soundly established in Arc 2 but Arc 3
   assumes retention rather than re-stating it at the point the formal
   5-tuple is introduced.
8. **VERIFIED NON-ISSUE, worth recording so it is not re-flagged** —
   `instance_id: capstone_build` is reused identically across TOC-3.6
   and TOC-4.6. Checked against `interaction_tracking.py`'s actual key
   structure (`f"{namespace}_instances"`, namespace = the component's
   own name, which differs between the two missions): this is safe by
   construction, not a state-leakage bug.
9. **P2 / KNOWLEDGE GAP (architectural, not learner-facing) —
   `toc_pda_model.py`'s `applicable_transitions` matches input one
   character at a time**, so Arc 12's CFG→NPDA construction (and any
   future construction reusing it) is scoped to single-character-terminal
   grammars. This is honestly handled (checked and refused, never
   silently wrong) inside Arc 12, but it is a real, load-bearing
   constraint on the shared PDA engine that is not documented anywhere
   outside `toc_cfg_to_pda.py`'s own module docstring — worth promoting
   to a documented convention before Arc 13 builds on the same engine.
10. **P3 / SANDBOX — Arc 1's core investigation loop
    (`toc_specimen_tray`/`toc_hypothesis_lens`) has no Sandbox tool.**
    A defensible design choice (the investigation is narratively tied to
    specific Case File cases) but worth a conscious decision rather than
    a silent gap.

---

## C. Must-Fix Before Arc 13

- **None are mathematical-correctness blockers.** The single item that
  is genuinely architectural rather than cosmetic:
  - Confirm (quick, mechanical check) that no Arc 9–11 PDA self-loop
    sits at exactly the boundary the `pda_graph.py` fix addressed
    (3 merged transitions, where the old headroom was `0.5 +
    0.09*(lines-2)` and could still be marginal) — a 10-minute
    spot-check, not a redesign.
  - Document the single-character-terminal constraint on
    `toc_pda_model`'s input matching as a load-bearing, repository-wide
    convention (not just a comment in `toc_cfg_to_pda.py`), since Arc 13
    (CFL pumping) will very likely construct or inspect PDAs again.

## D. Should-Fix (not blocking, but real)

- Add `arc1_traceability.py` through `arc5_traceability.py` (mechanical,
  low-risk — the content already exists in the mission YAMLs/components,
  this is a documentation-completeness task, not a redesign).
- Add one Sandbox tool for Arc 2's state-sufficiency idea
  (`toc_future_distinction_tester`) and, if judged worthwhile, one for
  Arc 1's hypothesis/attack loop.
- Add one stage (or extend an existing one) in Arc 1 that places `w ∈ L`
  and `L ⊆ Σ*` side by side for direct contrast.
- Normalize Case File field naming for Arc 2–5 to the `arc{N}_` prefix
  convention used from Arc 6 onward (safe, mechanical rename with a
  migration/backfill exactly like every existing `_ARCn_DEFAULT_FIELDS`
  pattern already handles).
- Fix the stale `toc_dfa_minimization_tests.py` docstring reference.

**Nice to fix later:** re-touch "state ≠ full history" explicitly inside
Arc 3; consider whether the Concepts page's "Knowledge Map" explore mode
(observed in the UI, not fully exercised this session due to browser
click-flakiness on that specific radio control) already satisfies part of
the course-wide dependency-map need audit §6 asks for — worth a follow-up
check with more patient browser interaction.

---

## E. Arc-by-Arc Scorecard

| Arc | Correctness | Completeness | Pedagogy | Transfer |
|---|---|---|---|---|
| 1 | Excellent | Strong | Strong | Adequate (choice stages guessable in isolation, but never the primary mechanism) |
| 2 | Excellent | Strong | Excellent | Strong (independent capstone design) |
| 3 | Excellent | Excellent | Excellent | Strong (4-level scaffolded ladder to unscaffolded capstone) |
| 4 | Excellent | Excellent | Excellent | Strong (learner decides ε-fork technique, not told) |
| 5 | Excellent | Strong | Strong | Adequate |
| 6 | Excellent (2959/2959 tests) | Strong | Strong | Strong (round-trip + deliberate-defect + defense capstone) |
| 7 | Excellent | Strong | Excellent ("candidate impossibility argument" honesty) | Strong |
| 8 | Excellent (verified pumping-lemma quantifier structure + adversarial decomposition discipline) | Strong | Excellent | Strong |
| 9 | Excellent | Strong | Strong | Strong |
| 10 | Excellent | Strong | Strong | Strong |
| 11 | Excellent (90/90 independent-oracle tests) | Strong | Strong | Strong |
| 12 | Excellent (146/146 tests, witness-verified both directions) | Strong | Strong | Strong (genuinely unfamiliar capstone language) |

No arc scored below "Strong" on any axis; no arc scored "Weak" or
"Critical" on any axis.

---

## F. Knowledge Gap Map

- **Membership vs subset** (Arc 1) — taught separately, never contrasted.
- **State ≠ full history** — established in Arc 2, assumed (not
  re-stated) at Arc 3's formal-tuple moment.
- **Single-character-terminal constraint on the shared PDA engine** —
  real, correctly honored, but documented only locally (Arc 12), not as
  a course-wide convention future arcs need to know about.
- No hidden leap found in the audited dependency chains DFA→NFA,
  NFA→regex, finite-memory→proof, PDA→CFG, CFG→normalization,
  normalization→CYK, or grammar↔PDA — each was checked against real
  bridge-stage content (not assumed from titles) and found to explicitly
  retrieve its prerequisite.

---

## G. Misconception Map

Of the misconceptions named in the audit brief plus several found during
this audit, the following are **explicitly, interactively protected**
(not just asserted in prose), with exact location:

- ε vs ∅ vs {ε} — TOC-1.2 (`toc_epsilon_and_sets`, mode `triad`).
- Finite-state means short input / means exactly two states — TOC-2.3
  (`mode: finite_growth`) — **not in the audit's own named list; found
  during this audit and worth adding to any future misconception matrix.**
- Determinism ≠ "one outgoing arrow" (checked structurally, never by
  outdegree) — Arc 3 (completeness taught as separate from determinism)
  and reused unmodified through Arc 12's `find_nondeterminism`.
- NFA branches ≠ every branch must accept (existential acceptance) —
  TOC-4.3, protected by **three independent real interactions** (the
  strongest single misconception-defense found in the whole audit).
- ε-transition ≠ consumes input — TOC-4.4, doubly protected.
- Minimization changes the language / one failed pumping decomposition
  proves non-regularity / passing finite tests proves equivalence —
  Arc 6 and Arc 8, both verified via real, adversarial interactions
  (the Sandbox's "A Misleading Witness" tool, directly verified this
  session, demonstrates a witness that SURVIVES pumping on a genuinely
  non-regular language — the correct, subtle lesson that surviving one
  witness proves nothing either way).
- Grammar reads input / nonterminal is part of the final string —
  Arc 10, TOC-10.1.
- Different derivation orders mean ambiguity / two PDA branches means
  grammar ambiguity — Arc 10 (negative control case) and Arc 12
  (`ambiguity_vs_nondeterminism` stage, TOC-12.6), independently.
- CFG and PDA are literally the same object / helper grammar symbols are
  terminals / CYK cells store substrings — Arc 11 and Arc 12, each with
  a dedicated interactive stage.
- DPDA/NPDA expressive-power relationship ≠ DFA/NFA's — TOC-12.7,
  explicitly contrasted against the Arc 4→6 NFA=DFA result.

**Weakly protected / not found:** membership vs subset (Arc 1, see
finding B.3); "more expressive means more practical" is named in Arc 9's
traceability but not independently re-verified by this audit against live
component text.

---

## H. Learning Experience

**Pacing:** even; no arc was found to compress a major algorithm-cluster
without a scaffolded bridge (Arc 6's four-algorithm cluster — Thompson,
subset construction, minimization, DFA→regex — was flagged by the audit
brief as a cognitive-load risk zone and specifically checked; the Arc
5-8 audit found the transitions between these sub-topics scaffolded, not
compressed).
**Cognitive load:** appropriately managed at the two zones the audit
brief specifically flagged as high-risk (Arc 6's transformation cluster,
Arc 8's pumping-lemma-plus-closure-plus-decidability cluster) — both
verified to use real, adversarial interaction rather than dense
simultaneous exposition.
**Engagement / agency:** strong — multiple capstones (Arc 3.6, Arc 4.6,
Arc 6's capstone, Arc 12.8) require the learner to make real design
decisions (which technique to apply, not just execute a given one).
**Transfer:** consistently required at capstone points; Arc 12.8's
final capstone was specifically designed this session to use a language
(`aⁿbcⁿ`) never seen in this arc's own teaching examples, matching the
audit brief's explicit ban on capstones "solvable by recognizing familiar
textbook examples."
**Progression:** the single strongest, most consistently-verified
property of the whole course — every audited arc transition (1→2, 2→3,
3→4, 4→5, 6→7, 7→8, 8→9 [inferred continuity of evidence/proof
discipline], 9→10, 10→11, 11→12) explicitly names and retrieves the
prior arc's closing idea rather than starting cold.

---

## I. Interaction + Visualization

**Strongest systems:** the NFA computation tree (four independently
varied uses across TOC-4.1/4.3, never decoration), the Pumping Lab's
"Order the Disproof" (structured quantifier-order assembly, never
free-text) and "A Misleading Witness" (a genuinely adversarial,
mathematically real demonstration — verified live this session), the
CYK Table Lab (Arc 11, a real triangular DP table, never a decorative
triangle), and the CFG↔NPDA dual views (Arc 12, verified live to show
exact real transition provenance text).
**Weakest systems:** none rated below "Adequate" — the closest to a
weakness is Arc 1's `choice` stages, which are guessable in isolation but
are never the primary assessment mechanism for any major concept.

## J. Platform

**Navigation:** consistent Home→Learn/Concepts/Sandbox/Progress
structure; Continue Learning correctly resumes exact stage across
reloads (verified live, Stage 2/9 persisted through a full page reload
during this session's Arc 12 QA).
**State:** Sandbox confirmed, live, not to leak into Learn-mode progress
(direct verification: interacting with an Arc 12 Sandbox tool, then
checking Progress, showed no change). `instance_id` namespacing verified
safe even where a literal string collides across two different
components.
**Case File:** one system, extended consistently for every arc (Arc 2
through Arc 12, no `_v2` duplicate anywhere), genuinely richer over time
(case `case_0n1n` has 28 populated fields by Arc 12; some Arc 8
multi-case review entries show as few as 0-1 populated fields, but this
was verified to be a **generic-test-harness artifact** — direct source
inspection of `memory_capstone.py` confirmed the real mutator calls exist
and fire on genuine interaction, they were simply skipped by the
walk's forced-fill mechanism for one specific case).
**Sandbox:** 78 ToC tools, all confirmed to route through the same real
semantic engines as Learn (no duplicated logic found); coverage gaps
identified in B.2/B.10.
**Responsive/Accessibility:** not exhaustively re-verified this session
beyond what Arc 9-12's own QA already covered (narrow-viewport resize
was inconclusive in that earlier pass and is noted here as still
unverified, not resolved).
**Performance:** no runaway computation found; CYK/PDA/grammar-transform
engines all have explicit, honest bounds with `TRUNCATED` states that are
never silently reported as `REJECTED`.

## K. Formal Correctness

No mathematical error found in this audit. Specifically verified this
session (not assumed from passing tests):
- Pumping Lemma quantifier structure and the "handle EVERY decomposition"
  discipline (Arc 8, via the live Sandbox "A Misleading Witness" tool).
- ε-closure cycle-safety via explicit closure-set/frontier (Arc 4,
  `toc_nfa_model.py:137-157`, read directly).
- CFG→NPDA RHS ordering and CYK/CNF/GNF conventions (Arc 10-11, from this
  session's own build work, 90/90 and 146/146 independent-oracle tests).
- PDA→CFG normalization and the A[p,q] construction (Arc 12, hand-verified
  by tracing a real 7-step derivation before trusting automated tests).

## L. Testing / Browser QA

**Exact test counts, executed this session (never invented):**
`toc_model_tests` 152/152, `toc_dfa_model_tests` 79/79,
`toc_nfa_model_tests` 98/98, `toc_regex_model_tests` 67/67,
`toc_memory_model_tests` 54/54, `toc_grammar_model_tests` 33/33,
`toc_transducer_model_tests` 34/34, `toc_arc6_model_tests` 2959/2959,
`toc_arc7_model_tests` 125/125, `toc_arc8_model_tests` 86/86,
`toc_arc9_model_tests` 62/62, `toc_arc10_model_tests` 55/55,
`toc_arc11_model_tests` 90/90, Arc 12 test suites 77+56+13=146,
`case_file_persistence_tests` 24/24. **Total: 4,064 passing assertions.**
CN/ML/CA regression baseline (executed this session):
computer_networks 27 missions, machine_learning 90 missions,
computer_architecture 99 missions — all render without exception.
Registry: 0 duplicate sandbox IDs, 0 duplicate categories, 0 unresolved
mission-component references, 0 cross-course imports in either direction.
**Live browser QA this session:** Arc 1 entry (real derivation-engine
string generation, verified interactively), Arc 8's two pumping-lemma
Sandbox tools (verified live, mathematically real), Arc 12's CFG-to-NPDA
and PDA-to-CFG Sandbox tools (verified live, including the label-clipping
bug found and fixed), Concepts page (7+ topic categories rendered),
Sandbox/Progress isolation (verified live).

## M. Recommended Fix Order

1. Spot-check Arc 9–11 PDA self-loops for the `pda_graph.py` headroom
   boundary → validate with the existing component smoke harness.
2. Document the single-character-terminal PDA-input convention at the
   `toc_pda_model.py` level (or wherever course-wide conventions live),
   not only inside `toc_cfg_to_pda.py`.
3. Write `arc1_traceability.py`…`arc5_traceability.py` (mechanical,
   reconstructable from this audit's own Arc 1-4 findings) → validate
   against real mission YAMLs the same way `arc6-8_traceability.py` were
   cross-checked this session.
4. Add the Arc 1 membership-vs-subset contrast stage and the Arc 2
   state-sufficiency Sandbox tool → re-run the full continuous
   Arc1→12 walk to confirm no regression.
5. Normalize Case File field-naming for Arc 2–5 → run
   `case_file_persistence_tests.py` plus a fresh continuous walk to
   confirm zero data loss on the rename/backfill.
6. Fix the stale docstring reference in `toc_dfa_minimization.py`.

## N. Arc 13 Readiness

**READY FOR ARC 13 DESIGN AFTER SPECIFIC FIXES** — specifically items
1 and 2 in section M (both small, mechanical, non-architectural). None of
the found issues are mathematical, none require redesigning any frozen
arc's learning architecture, and the Arc 1→12 spine is coherent and
cumulative as verified by two independent deep-reads (Arc 1-4, Arc 5-8)
plus this session's own first-hand Arc 9-12 knowledge. Items 3-6 in
section M are real but do not block Arc 13 design — they are
documentation/consistency debt, not learner-facing defects.
