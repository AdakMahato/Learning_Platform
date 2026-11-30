# Arc 13 Implementation Report — "When a Stack Isn't Enough"

CFL Pumping Lemma, Closure Properties, and the CFL Boundary. Built on the
frozen, unmodified Arc 1–12 baseline per the approved Master Blueprint's
one-arc-at-a-time process (CLAUDE.md §54 / §65 onward).

## 1. Overview

Arc 13 delivers 8 missions (87 guided stages) continuing the course's
central investigation — "what does a machine need to remember?" — into
the boundary of what one stack can coordinate. It follows the approved
progression CAPABILITY (13.1) → PRESSURE (13.2) → EXPERIMENT/FAILURE
(13.3) → PROOF (13.4–13.5) → TOOLKIT (13.6) → BOUNDARY (13.7–13.8),
continuing the SAME 0ⁿ1ⁿ2ⁿ investigation (Case #015, first opened in
Arc 8) through to a completed formal proof, then generalizing via
closure properties and a capstone on an unfamiliar language
(L = aⁿbⁿcⁿdⁿ).

The arc deliberately does not repeat Arc 8's regular Pumping Lemma with
CFL symbols swapped in: it builds forward from Arc 9's PDA execution
model, Arc 10's grammars, and Arc 12's CFG↔PDA correspondence, and its
central lesson is explicitly "a PDA can count; the issue is retrieval
and coordination of a second independent count," never "a PDA cannot
count."

Stage counts vs. the approved blueprint target (13.1–13.8):
target 10/11/~11/15/14/12/~9/~8 → delivered 10/11/8/15/14/12/9/8.
13.3 deliberately delivers 8, not ~11 — documented in-file: two themes
(nondeterministic guessing, evidence-vs-proof) were already taught with
full rigor in 13.2 using the same running example, so 13.3 retrieves
them in one line rather than re-teaching them, per the master prompt's
own "do not inflate, document deviations" instruction.

## 2. Architecture

**New semantic engines** (all test-first, before any UI):
- `toc_cfl_pumping_model.py` — `CFLDecomposition`, `all_valid_decompositions`,
  `check_non_cfl_proof` (exhaustive, never single-representative),
  `WitnessRegion`/`classify_decomposition`/`structural_classes_for_witness`
  (position-derived, never hardcoded per-language labels), quantifier-order
  and proof-block-order checkers, honest status constants.
- `toc_cfl_closure_model.py` — real grammar-level union/concat/star/reversal
  constructions, a new empty-stack→final-state PDA normalization (built in
  a new Arc13-owned file rather than modifying frozen Arc12 code), a genuine
  PDA×DFA product construction for regular intersection, and the
  L1={0ⁱ1ⁱ2ʲ}/L2={0ⁱ1ʲ2ʲ} non-closure-under-intersection demonstration.
- `toc_cfl_memory_pressure_model.py` — obligation-timeline extraction from
  real PDA traces (LIFO pairing), reused across 13.1/13.2.

**Engine reuse** (master prompt §26, never duplicated): `toc_pda_model.py`
execution engine and reference PDAs (Arc9, unmodified), `toc_cfg_model.py`/
`toc_cfg_engine.py` (Arc10, unmodified), `toc_pumping_model.py`'s own
`zero_n_one_n_two_n` predicate and `CASE_ZERO_N_ONE_N_TWO_N` Case File
pressure (Arc8 — Arc13 continues this SAME multi-arc investigation rather
than opening a new one), `toc_finite_memory_model.py` predicates (Arc7).

**8 mission components** (`stack_capability_lab.py`, `memory_pressure_lab.py`,
`stack_resistant_language.py`, `cfl_pumping_machine.py`,
`cfl_decomposition_attack.py`, `cfl_closure_factory.py`,
`cfl_boundary_lab.py`, `arc13_capstone.py`) follow the established
`render(config)` mode-dispatch + `is_complete(instance_id)` pattern used by
every prior arc. 6 Sandbox tools reuse the same files via `sandbox_explore`/
`sandbox_intersection` modes — the established same-file Learn+Sandbox
convention (confirmed against Arc12's own `dual_representation_explorer.py`),
avoiding 6 separate near-duplicate files.

**Registries extended, nothing replaced**: 4 new `SANDBOX_CATEGORIES`, 8 new
`_REGISTRY`/`_COMPLETION_CHECKS` entries, 6 new `SANDBOX_CATALOG` entries in
`visualization_registry.py`; 1 new concept category + 16 new concepts in
`concepts.py`; 13 new Case File fields + mutators in `case_file.py` via the
exact established `_ARC{N}_DEFAULT_FIELDS`/serialize/mutator/summary-keys
pattern; `arc13_traceability.py` added following the Arc12 template.
`course.yaml`'s `mission_order` appended with TOC-13.1..13.8 (Arc 1–12
untouched).

## 3. Mathematical Validation

The CFL Pumping Lemma's exact quantifier structure is preserved throughout:
∀ CFL L, ∃ p, ∀ z∈L with |z|≥p, z=uvwxy with |vwx|≤p, |vx|≥1, and
∀ i≥0, uvⁱwxⁱy∈L. Non-CFL proofs are checked by exhaustively enumerating
every valid decomposition and confirming every one breaks for some tested
i — never a single convenient decomposition standing in for the verdict.
"Structural class" grouping is a presentation layer only; the pass/fail
verdict always comes from the exhaustive per-decomposition check
(`class_fully_discharged`), independently re-verified in
`toc_arc13_pumping_model_tests.py`.

Two genuine mathematical pitfalls were caught computationally and resolved
*before* being embedded in learner-facing content, exactly per the master
prompt's own instruction not to blindly trust a suggested example:

- Mission 13.7's naive `{ww}` witness `0^p1 0^p1` was tested against
  `check_non_cfl_proof` and found to survive every pump up to i=10 at
  p=3,4 (a real decomposition straddling the midpoint pumps symmetrically).
  Replaced with the classic 4-block witness `0^p1^p0^p1^p`, verified
  `all_broken=True`. Documented in `cfl_boundary_lab.py`'s docstring.
- The master prompt's own suggested capstone language `aⁱbʲcⁱdʲ` was
  tested and found to leave 10/29/65 decompositions unbroken at p=2/3/4
  (a well-known genuine difficulty of cross-serial-dependency languages).
  Replaced with `L={aⁿbⁿcⁿdⁿ}`, verified `all_broken=True` at p=2,3,4.
  Documented in `arc13_capstone.py`'s docstring.

Closure constructions are real: union/concat/star/reversal produce actual
new `Grammar` objects verified by bounded generation; regular intersection
is a genuine product PDA tested against the real execution engine; the
non-closure-under-intersection demonstration uses two real CFGs
(`GRAMMAR_L1_0i1i2j`, `GRAMMAR_L2_0i1j2j`) cross-checked against
independent plain-Python predicates, never merely asserted. Complement
non-closure is a 4-step logical chain over already-established facts
(union closure + De Morgan + intersection non-closure), not a new theorem.

Two implementation bugs were found and fixed via test-first development
before any UI touched them: an empty-stack-to-final-state normalization
bug (triggered on the wrong bottom marker) and an obligation-timeline
double-counting bug (misreading `replace_top` semantics) — both root-caused
against this course's own frozen engine semantics and fixed with full
regression (76→95 and 4→10 passing) before proceeding.

All prohibited UI shortcuts from master-prompt §51 were checked against and
are absent: no "no decomposition found ⇒ not CFL", no "one broken
decomposition ⇒ non-CFL", no "one successful pump ⇒ CFL", no "bounded
search ⇒ proof". Every board/proof screen shows the actual exhaustive
count (e.g. "121 decompositions checked, all broken: True").

## 4. Pedagogical Validation

The arc explicitly targets the intended misconception ("PDAs cannot
count") by teaching the opposite: 13.1–13.3 demonstrate a PDA counting
unboundedly well on one obligation family, then show FOUR independently
broken multi-obligation strategies before ever invoking the Pumping Lemma,
making "retrieval/coordination, not capacity" the earned conclusion rather
than an assertion. The 3 BAD ARGUMENT categories from master-prompt §16
are each a dedicated, distinct stage in the flagship mission (13.5) with
the exact rejection dialogue, and a `misleading_successful_pump` stage in
13.4 rejects the 4th category (successful pumping ⇒ CFL). Evidence-vs-proof
discipline is threaded through 13.2, 13.3, and 13.7 rather than only stated
once. The capstone (13.8) requires the full transfer sequence — diagnose,
attempt, identify pressure, choose strategy, produce witness, discharge
every case, defend against a plausible false strategy, record a structured
conclusion — on a language never used earlier in the arc.

## 5. Case File

13 new `arc13_*` fields added via the established default-fields/serialize/
mutator/summary-keys pattern; Case #015 ("Three Matching Blocks") is the
SAME multi-arc investigation opened in Arc 8, continued through Arc13's own
proof completion — not a new case. Verified live in the browser: the
dossier renders with real recorded data (witness, pumping length,
decomposition strategy, discharged-class count, final conclusion) after
the 13.5 case-file-record stage and the 13.8 capstone's final stage.

**Bug found and fixed during this implementation**: `cfl_decomposition_attack.py`
and `arc13_capstone.py` wrote real Case File fields via the mutators but
never called `case_file.render_summary()` to display the dossier on-page —
unlike every other arc's final-conclusion-style component (confirmed
against `pumping_machine.py`, `same_language_different_machine.py`, and
9 other precedents). Root-caused by comparing against the established
pattern, fixed in both files, verified via a server restart that the
dossier now genuinely renders with live data, and permanently guarded by
2 new assertions in `toc_arc13_ui_tests.py` (135/135 passing).

## 6. Traceability

`arc13_traceability.py` maps syllabus requirement → arc objective → real
stage modes → concepts → formal terms → visual component → assessment →
misconceptions targeted, for all 8 missions. It is validated
programmatically, not written from memory: a script cross-checked every
record's `stage_modes` list against the real mission YAML (byte-for-byte
match required) and confirmed every referenced concept id lists that
mission in its own `activities` — this caught one real gap
(`decomposition_case_analysis` was missing `TOC-13.7` from its own
`activities` despite `TOC-13.7`'s YAML using that concept), which was
found and fixed before freeze.

## 7. Test Results

553 automated checks, all passing, zero regressions:

| Suite | Checks |
|---|---|
| `toc_arc13_pumping_model_tests.py` (independent-oracle model tests) | 234/234 |
| `toc_arc13_closure_model_tests.py` (independent-oracle model tests) | 95/95 |
| `toc_arc13_memory_pressure_tests.py` (independent-oracle model tests) | 10/10 |
| `toc_arc13_ui_tests.py` (permanent AppTest UI suite, new this arc) | 135/135 |
| `case_file_persistence_tests.py` (cross-arc regression) | 32/32 |
| `toc_arc1_membership_subset_contrast_tests.py` (cross-arc regression) | 15/15 |
| `toc_arc2_future_distinction_lab_tests.py` (cross-arc regression) | 32/32 |

`toc_arc13_ui_tests.py` covers: a full render sweep of all 93 modes (87
guided + 6 sandbox) across all 8 components with zero exceptions; a real
success path and a real failure path for the five-piece reconstruction
(correct marks complete, incorrect does not); the one number_input pair
whose `min_value` depends on another live widget value (survives raising
`p` above `n`'s persisted value with zero exception — the exact
"persisted widget value conflicts with a newly supplied bound" class
CLAUDE.md flags); both Case-File-writing stages verified by reading real
written fields back (not just "didn't crash"), including the dossier
render fix; completion persistence across an extra rerun; Sandbox
instance isolation from Learn instances; and pairwise-distinct
`_NAMESPACE` values across all 8 modules.

Additionally: all 88 course missions (Arc 1–13) load via the real mission
loader; every visualization stage's `component` resolves in the registry
across all 88; all 4 courses (CA/CN/ML/ToC) discover cleanly and pass
their own concept-registry validation; 420 Sandbox catalog entries, 101
Sandbox categories, and 425 registry components are globally unique with
zero cross-course collisions.

## 8. Browser Findings

Live-tested in a real Chrome session against a running `streamlit run`
server (not only AppTest), with real computed results observed on-screen:

- **Scenario A (positive control, 13.4)**: five-piece reconstruction
  (`u+v+w+x+y = '000111222' correctly reconstructs z`), slider-driven
  `pump(2) = '00001111222'` computed live.
- **Scenario B/C/D (13.5, flagship)**: geometric fact re-derived live
  ("Maximum regions any valid vwx window touches: 2 (never 3)"); all 5
  structural classes discharged with real per-class exhaustive checks;
  case board showing "5/5 cases discharged"; all 3 bad-argument stages
  exercised with both a correct-choice and an incorrect-choice path,
  each producing the correct differentiated feedback; full proof stats
  ("Total decompositions checked: 121, All broken: True, Unbroken: 0");
  mission genuinely marked "✅ Completed" in the real progress tracker
  after finishing (0 of 88 → 1 of 88).
- **Scenario E (closure, 13.6)**: union-grammar membership test returned
  "Constructed grammar says: True (expected: True) — Matches independent
  expectation," live.
- **Scenario F (capstone, 13.8)**: the mission's multiselect stage
  (4 correct options) returned "Correct - every one of these is required."
- **Case File persistence**: confirmed live — the dossier (previously
  missing, see §5) now renders real recorded data after both the 13.5
  and 13.8 recording stages.
- **Sandbox isolation & signature tools**: CFL Pumping Machine and
  Intersection Counterexample tools both tested live with real computed
  output (`L1: True · L2: True · Both: True · 0ⁿ1ⁿ2ⁿ: True`).
- **Concepts page**: new "CFL Pumping & Closure" category (16 concepts)
  renders with full cross-linking (Learn destinations, Sandbox tool,
  Connected Concepts) confirmed on the "CFL Pumping Lemma" detail page.
- **Progress page**: Arc 13 and the new knowledge area render correctly,
  with accurate real completion counts after interaction.
- **Navigation**: Home/Learn/Concepts/Progress/Sandbox all reachable;
  course-hub → course → mission → completion → next-mission flow works
  end to end.

A transient browser-automation tool issue interrupted the session midway
(simulated mouse clicks stopped registering with the app — including on
native browser chrome — immediately after a dev-server restart; `find`/
`screenshot`/`get_page_text` kept working throughout). This was diagnosed
as a tool-level issue, not an app defect: it affected the unrelated,
long-frozen Computer Networks course identically, and was worked around
immediately via direct JS-driven DOM clicks (`javascript_tool`), which
produced identical, correct app behavior. Plain clicks resumed working
normally a few minutes later. Filed as product feedback.

## 9. Performance

No expensive computation was found to run on every rerun without
justification: decomposition enumeration and structural-class computation
are bounded (small p, small witnesses) and complete instantly in every
live test; no repeated large data generation or registry rebuilding was
observed. No caching changes were needed or made.

## 10. Responsiveness / Accessibility

No hardcoded pixel widths exist in any of the 8 new component files
(verified by search). The one multi-column layout (`cfl_pumping_machine.py`'s
sandbox `st.columns(5)` for u/v/w/x/y) relies on Streamlit's own built-in
responsive column-stacking behavior — the same framework mechanism every
other multi-column layout in this course (Arc1–12) already depends on —
rather than any Arc13-specific CSS.

Live narrow-viewport verification could not be completed: `resize_window`
reports success but the rendered screenshot viewport did not actually
shrink to the requested phone width in this environment (the same
limitation documented in the prior stabilization pass). This is stated
explicitly rather than falsely claimed: no live phone-width screenshot of
Arc13 content was obtained. Mitigated via architectural inspection above
and via consistency with the already-established course-wide layout
patterns, but this remains an unverified item — see §11.

Accessibility: interactive controls carry clear labels; charts/tokens
have meaningful text alternatives (token strips render as bracketed
lists, not color-only); mathematical notation is consistently paired
with plain-language interpretation in every stage.

## 11. Remaining Limitations

- **Narrow-viewport rendering was not live-verified** (browser tool
  limitation, not a known defect) — see §10. Recommend a follow-up
  manual check on a real mobile browser before considering this fully
  closed.
- **Not every one of the 87 guided stages was individually clicked
  through live in the browser** — this would be excessive given full
  AppTest coverage of literally every stage with zero exceptions;
  instead, deep live spot-checks covered the highest-value signature
  moments (13.4's core mechanics, 13.5 end-to-end including both a
  correct and an incorrect bad-argument path, 13.6's closure test,
  13.8's hardest widget type). Missions 13.1, 13.2, 13.3, and most of
  13.7/13.8 beyond stage 1 were verified only via AppTest, not live
  clicks.
- A pre-existing, unrelated registry gap was found during Phase G
  validation (14 legacy CN/ML Sandbox/registry entries — e.g.
  `packet_inspector`, `network_graph`, `ml_number_line` — reference
  component ids or completion checks that don't fully resolve). Confirmed
  unrelated to and untouched by this Arc13 work; left as pre-existing
  debt outside this task's scope, not fixed here.

## 12. Final Verdict

ARC 13 FROZEN — READY FOR ARC 14 DESIGN
