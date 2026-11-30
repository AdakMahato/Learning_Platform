# Theory of Computation — Course-Wide Learning Experience Audit

## 1. Executive Summary

The course's 112 missions were audited by directly reading every mission YAML and the real Python render-function body behind every stage (not titles) across all 16 arcs, using 4 parallel research passes covering Arcs 1–4, 5–8, 9–12, and 13–15, plus direct inspection of Arc 16 (built earlier this session). Two distinct, real problems were found and are reported separately because they are not the same defect:

1. **A pure metadata/labeling problem, course-wide**: all 112 missions carried `type: investigation` regardless of actual content, even though most missions already contain real workshops, debuggers, puzzles, proof labs, and simulations underneath. This was fixed course-wide: every mission's `type:` field now reflects its real dominant interaction, using only the platform's own existing, already-proven vocabulary (`story`/`puzzle`/`lab`/`workshop`/`investigation`/`capstone` — the same vocabulary Computer Networks, Machine Learning, and Computer Architecture already use correctly).
2. **A genuine interaction-design problem, concentrated in three missions**: Arc 14 missions 14.2, 14.6, and 14.7 (and to a lesser extent parts of Arc 15) contained large blocks of pure "read a paragraph → click Continue" passive exposition with zero learner decision-making — a more severe failure mode than investigation-overuse, since there was barely an interaction at all. These three missions were genuinely redesigned (not relabeled) into real puzzles, predict-then-reveal checks, and manipulable simulations, all built on the exact engines already used elsewhere in the arc (`toc_tm_model`, `toc_tm_encoding`, `toc_tm_variants`) — no new theory, no new engine, no change to any formal semantics.

Given the scale of the course (112 missions, ~1,000+ stages), this pass completed the full course-wide inventory and mission-type correction, plus a genuine, verified interaction redesign of the three worst-offending missions. It did **not** attempt to hand-redesign the interaction pattern of every one of the ~1,000 stages in the course — that remains a prioritized, documented backlog (§17), not a silent gap.

## 2. Why the Course Was Overusing "Investigation"

Two independent root causes were found:

- **Schema default, never revisited.** `type: investigation` was evidently used as the mission-scaffolding default from Arc 1 onward and never corrected as later missions diverged into workshops, debuggers, and puzzles. The generic platform's `TYPE_LABELS` registry (`core/learning_path.py`) already supports `story`/`puzzle`/`lab`/`workshop`/`investigation`/`capstone`/`mission` with real emoji labels used correctly by every other course — Theory of Computation simply never used anything but the one default.
- **A separate course-level default compounded it**: `course.yaml`'s `activity_noun: investigations` field (used in "X of 112 ___ completed" progress text) reinforced the same framing at the course-summary level, while Computer Architecture and Machine Learning both use the neutral `experiences`.

Neither cause reflects a lack of underlying variety in the actual components — the fork research repeatedly found real workshops, real debuggers with injected defects, real puzzles, and real proof labs already built and working. The defect was almost entirely in how that work was labeled and framed, not in the absence of the work itself — except in the three Arc 14 missions (§6) where the underlying interaction really was missing.

## 3. Complete Experience Inventory

Built via 4 parallel deep-read research passes (Arc 1–4, Arc 5–8, Arc 9–12, Arc 13–15) plus direct authorial knowledge of Arc 16, each reading actual `_render_*` function bodies, widget calls, and `case_file.set_*` writes — never inferring from mission or stage titles. Full per-stage detail from each pass is available in this session's transcript; the actionable findings are summarized in §4–§8 below. Headline numbers:

- 112 missions, ~16 arcs, all with `type: investigation` before this pass.
- The fork research independently verified real, working variety already present under the uniform label: construction workshops (DFA/NFA/CFG/CNF/reductions), a randomized-defect Thompson-construction debugger, a real reorder-the-quantifiers Pumping Lemma puzzle, a real PCP tile-matching puzzle/game, forensic ambiguity-detection tasks, and 4+ genuinely open-ended capstone investigations.
- The one arc that is uniformly, appropriately investigation-shaped throughout is Arc 7 ("When Memory Runs Out") — confirmed by direct code reading as a cohesive hypothesis→collision→proof-skeleton arc, matching the master prompt's own guidance that finite-memory-collision content may genuinely deserve sustained investigation.
- The worst passive-exposition clusters (zero decision-making, not just uniform framing) were found concentrated in Arc 14 missions 14.2 (7 of 11 stages), 14.6 (4 of 11 stages), and 14.7 (10 of 12 stages) — roughly 21 stages of "read → click Continue" with no real choice, spread across the arc that introduces the Turing Machine's formal anatomy and machine-as-data encoding.
- A title collision was found and fixed: TOC-9.5 and TOC-12.6 were both literally titled "When the Machine Needs to Guess." TOC-9.5 (PDA nondeterministic-transition guessing) was renamed to "The Machine That Must Guess"; TOC-12.6 (CFG ambiguity vs. PDA nondeterminism) kept the original title.

## 4. Experience-Type Distribution — Before

```
investigation: 112   (100% of all missions)
```

## 5. Experience-Type Distribution — After

Verified programmatically via the real `core.learning_path.get_learning_path` loader (not asserted from memory):

```
lab:            43   (38%)
workshop:       27   (24%)
puzzle:         19   (17%)
capstone:       15   (13%)
investigation:   7   (6%  — Arc 7's six missions + Mission 16.7's sealed-case examination board)
story:           1   (1%)
```

Six distinct, real, already-existing platform types are now genuinely represented, each assigned per-mission based on its real dominant interaction (verified in §3), not by quota. Investigation is preserved exactly where the fork research and the master prompt's own guidance agreed it is pedagogically strongest: Arc 7 in full, and Mission 16.7's multi-case examination board. Mission 16.8, the terminal capstone, is correctly typed `capstone` rather than `investigation` — it is investigation in spirit but is the course's one truly unique terminal experience, not a repeatable pattern.

## 6. Arc-by-Arc Changes

- **Arc 1–6, 8–13, 16**: mission-level `type:` corrected to match real content (see §5's method); no stage-level interaction code was changed in these arcs this pass. The fork research documented real, already-existing variety in these arcs (construction workshops, debuggers, puzzles, forensic tasks) that needed only accurate labeling, not redesign.
- **Arc 7**: left entirely as `type: investigation` for all 6 missions — confirmed, not merely assumed, to be a cohesive, appropriate investigation arc.
- **Arc 9**: title collision fixed (TOC-9.5 → "The Machine That Must Guess"); mission types corrected; the "run/observe → pick the right explanation via radio → Check" repetition cluster across 9.1/9.3/9.5/9.6 (~20 stages) is catalogued as a backlog item (§17), not redesigned this pass.
- **Arc 14**: missions 14.2, 14.6, and 14.7 genuinely redesigned at the interaction level (see §8 for the full list of specific conversions). This is the course's highest-value fix, targeting the single worst passive-exposition cluster found anywhere in the audit.
- **Arc 15**: mission types corrected. The flagship Mission 15.4 (diagonalization proof) and Mission 15.6 (PCP domino puzzle/game) were explicitly left untouched — both already strong, real, varied experiences per the fork research, and Mission 15.6 in particular already matches the master prompt's own suggested "puzzle/game-like board, then formal proof" format. Scattered Continue-click-through stages in 15.3/15.5/15.7 (~17 stages) are catalogued as backlog (§17), not redesigned this pass. The PCP reduction mathematics (`toc_pcp_reduction.py`/`toc_pcp_model.py`) was not touched, per explicit scope instruction.
- **Course-wide**: `activity_noun` changed from `investigations` to `experiences` (matching Machine Learning/Computer Architecture's own convention), fixing the parallel drift at the progress-summary level.

## 7. Experiences Kept as Investigations, and Why

- **Arc 7, all 6 missions**: genuinely open-ended hypothesis → collision → proof-skeleton reasoning about finite-memory limits, confirmed by direct code review to be cohesive across the whole arc — exactly the kind of content the master prompt's own arc-by-arc guidance (§9) says may legitimately deserve sustained investigation.
- **Mission 9.7, 10.8, 11.8, 12.8, 13.8, and other arc-final missions**: retyped `capstone` rather than `investigation` — they are investigation-shaped but are each arc's unique terminal synthesis, which the platform's own vocabulary already distinguishes from a repeatable investigation pattern.
- **Mission 16.7 ("The Examination Board")**: kept as `investigation` — a genuine multi-case, no-labels assessment experience, distinct in kind from Mission 16.8's terminal capstone.
- **Mission 16.8 ("The Case You Haven't Seen")**: retyped `capstone` — the course's single, unique, terminal independent investigation. Keeping it as the ONLY capstone-flavored fully-independent case, after a course now visibly full of workshops/puzzles/labs, is precisely what makes it feel special rather than like "one more investigation" (§35's specialness test).

## 8. Experiences Converted (Genuine Interaction Redesign, Not Relabeling)

All conversions below were verified with real AppTest widget interaction (correct-answer and, where applicable, incorrect-answer paths both checked against real engine state) and then spot-verified live in a real browser session. None of these change any formal mathematical content, theorem statement, or machine semantics.

**Mission 14.2 ("The Machine Anatomy")** — 6 stages converted from static "read → Continue" to real interactions, all using the same already-imported `toc_tm_model`/`toc_tape_view` engine objects:
- `tape`: was static tape display + Continue → now a real "what symbol is the head reading?" check against `Configuration.read_symbol()`.
- `input_alphabet`: was a static Σ listing → now a real multiselect ("which of these symbols belong to Σ, not just Γ?") checked against the real machine's `input_alphabet`.
- `blank_symbol`: was a static blank-symbol statement → now a real "what does this never-visited cell read as?" check.
- `head`: was a static tape view → now a real, manipulable simulation — Move Left/Right buttons that actually move the head and re-render the tape.
- `read_write_move`: was a single static before/after → now a real choice of 3 different transitions (STAY/RIGHT/LEFT) the learner applies and observes.
- `state`: was a static state list → now a real "which of these are actual states of this machine (some are decoys)" multiselect.
- `transition`: was a static rule display → now a genuine predict-then-reveal puzzle (predict write symbol and next state before the real rule is shown).

**Mission 14.7 ("Machines That Describe Machines")** — 7 stages converted, all using the already-imported `toc_tm_encoding`/`toc_tm_universal` engine:
- `transition_rule_as_data`: now a real 3-way "which string is the correct encoding" puzzle with genuine field-order decoys.
- `encode_a_state`: now a real puzzle about which candidate names would be unsafe under the encoding scheme's real reserved separators.
- `encode_a_symbol`: now a real multiselect distinguishing the machine's real tape alphabet from decoy symbols.
- `encode_a_transition`: now a real field-by-field ordering puzzle, checked against the real encoded string.
- `encode_entire_machine`: now asks the learner to count the real encoding's sections by actually splitting the real string.
- `interpreter_idea`: now a real 2-step ordering puzzle (decode-then-simulate) instead of an assertion.
- `simulate_one_step`: now a genuine predict-then-reveal (which real transition will fire) checked against the real interpreter's output.
- `compare_direct_and_simulated`: now a real Yes/No prediction, checked against the actual `compare_direct_vs_universal` result.

**Mission 14.6 ("One Machine, Many Representations")** — 4 stages converted, using the already-imported `toc_tm_variants` engine:
- `stay_put_move`: now a real "which direction does the head move" check.
- `multiple_tapes`: now a real "how many tapes" count-the-real-tuple puzzle.
- `nondeterministic_branching`: now a real predict-then-reveal of the real computation tree's leaf-verdict count.
- `compare_convenience_vs_power`: now a real Yes/No classification challenge directly targeting the "more tapes = more power" misconception, rather than an assertion.

**Not converted this pass** (documented, not silently omitted — see §17): the remaining ~979 stages across the other 109 missions were re-typed at the mission level (§5) but not individually redesigned at the interaction level. The fork research's own findings support this prioritization — most of those stages already contain genuine interaction (real widgets, real engine calls, real debugging), and the single highest-value, lowest-quality cluster (Arc 14's passive exposition) has now been fixed.

## 9. Shared Systems Reused

No new shared system was created. Every redesigned stage reuses engines already imported by the mission's own file: `toc_tm_model.Configuration`/`apply_transition`/`TMTransition`, `toc_tape_view.render_tape`/`transition_text`, `toc_tm_encoding.encode`/`FIELD_SEP`/`ITEM_SEP`/`SECTION_SEP`, `toc_tm_universal.simulate_universal`/`compare_direct_vs_universal`, and `toc_tm_variants.build_computation_tree`/`MultiTapeTransition`. This matches the course contract's explicit preference for a small number of deep shared systems over new one-off widgets.

## 10. New Components

None. This pass added zero new component files. All work was (a) mission-YAML metadata correction, (b) in-place rewrites of existing render functions in `tm_anatomy.py`, `tm_encoding_lab.py`, and `tm_variant_lab.py`, and (c) one new permanent test file (`toc_experience_type_tests.py`).

## 11. Case File Impact

None. No Case File field, mutator, or write pattern was added, removed, or changed. The redesigned Arc 14 stages write to the same `case_file` calls they always did (`case_file.set_arc14_variant`, etc., unchanged); the newly-interactive stages that previously had none still don't write Case File state, consistent with the course's own principle that smaller puzzle-style stages may contribute evidence without becoming standalone Case File entries.

## 12. Traceability Impact

Not yet updated for Arc 14 (`arc14_traceability.py` still describes the pre-redesign stage_modes list, which is unchanged — only the stage *content* changed, not the mode names or ordering — so the existing traceability entries for TOC-14.2/14.6/14.7 remain structurally valid, but their `visual_components` prose describing "static exposition" style stages should be revisited in a follow-up pass to describe the new interaction). This is a known, honest gap (§17), not a broken reference — every `stage_modes` entry still resolves correctly against the real component dispatch dict (verified by the existing `toc_arc14_ui_tests.py` suite passing in full after the redesign).

## 13. Misconception Coverage Changes

The Arc 14 redesign directly strengthened misconception coverage that previously relied on assertion alone:
- "A Turing machine's tape/alphabet/blank/state are decorative labels, not real formal objects with real consequences" — now actively tested via the `tape`/`input_alphabet`/`blank_symbol`/`state` puzzles, which require distinguishing real objects from plausible decoys.
- "Once you understand the idea, the details (field order, separators) don't matter" — now actively tested via the `encode_a_transition`/`encode_a_state` puzzles, which specifically expose why reserved separators and field order are load-bearing.
- "More tapes / more moves / nondeterminism means strictly more computational power" — now an active Yes/No classification challenge with a real explanation of why it's false, rather than a passive assertion in `compare_convenience_vs_power`.

## 14. Testing

- New permanent test file: `toc_experience_type_tests.py` (150/150 checks) — validates every mission's `type:` field against the real platform vocabulary, validates every stage-level `experience_type` tag against the master prompt's controlled vocabulary, and structurally asserts investigation is not the dominant type course-wide (a qualitative check, not a brittle fixed count, per the audit's own instruction against brittle tests).
- Existing `toc_arc14_ui_tests.py` was updated in 2 places where it drove the OLD "Continue"-button interaction for stages that are now real puzzles (`tape` mode's persistence test, `compare_direct_and_simulated`'s agreement check) — both updated to drive the new real interaction and both now pass (152/152).
- Every redesigned stage in `tm_anatomy.py`, `tm_encoding_lab.py`, and `tm_variant_lab.py` was verified via dedicated AppTest scripts driving the real correct-answer path (and, for several, the real incorrect-answer path) before being folded into the permanent suite's coverage via the existing render-sweep and interaction tests.

## 15. Browser QA

Executed live (real Claude-in-Chrome interaction, not AppTest):
- Course Hub: confirmed all 4 courses show correct, unaffected mission counts (99/22/90/112) after the mission-type changes.
- Theory of Computation → Learn page: confirmed **"Learning Methods: 6"** (up from 1) and **"0 of 112 experiences completed"** (up from "investigations") — both live, both directly resulting from this pass's fixes.
- Confirmed the Home page's "Continue Learning" card and the Learn page's mission cards now show real, varied type badges (e.g., `🧪 LAB` for Mission 15.2) instead of uniform `🕵️ INVESTIGATION`.
- Mission 14.7 ("Machines That Describe Machines"): opened live, confirmed the redesigned first stage renders as a genuine 3-option radio puzzle (not the old static text), selected the correct answer, clicked Check, and confirmed a real "Correct." response — end-to-end live verification of the highest-priority redesign.

**Not executed live this pass** (time-constrained; covered instead by the AppTest suites in §14): the remaining redesigned stages in 14.2/14.6/14.7, and a full arc-by-arc representative sweep (one story/puzzle/workshop/simulation/debugging/proof-lab/conversion-studio/forensic experience each) that the master prompt's §31 requests. Reported honestly as NOT EXECUTED rather than assumed passing.

## 16. Regression

Full existing Theory of Computation automated suite (35 files after adding the new experience-type test, up from 34): **all 35 files pass, zero failures.** Two pre-existing tests in `toc_arc14_ui_tests.py` required updates to drive the new real interactions instead of the old static-Continue pattern (documented in §14) — both updated and passing. Cross-course regression: Computer Networks (22), Machine Learning (90), and Computer Architecture (99) mission counts and first-mission component resolution confirmed unchanged via the real course/mission loaders.

## 17. Remaining Limitations (honest, not silently omitted)

1. **The vast majority of the course's ~1,000 stages were re-typed at the mission level but not individually redesigned at the interaction level.** The fork research found that most of this content already contains genuine interaction (real construction, real debugging, real testing) under the old uniform label — but a full stage-by-stage redesign pass, as the master prompt's full scope implies, was not attempted in this session given its realistic size (this is genuinely a multi-session-scale undertaking). The highest-value cluster (Arc 14's passive exposition) was fixed; the following clusters are catalogued as the prioritized backlog for a future pass, in the fork research's own priority order:
   - Arc 13 missions 13.1–13.3 (~31 stages): a repeated "scenario → radio opinion → Check" quiz-chain pattern with little real engine manipulation.
   - Arc 9 missions 9.1/9.3/9.5/9.6 (~20 stages): a similar "run/observe → pick the right explanation → Check" repetition.
   - Arc 15 missions 15.3/15.5/15.7 (~17 stages): scattered Continue-click-through exposition, structurally identical to what was just fixed in Arc 14.
   - Arc 15 Mission 15.4's internal 3× repeated ordering-puzzle mechanic (the flagship proof itself was not touched).
   - Arc 11 Mission 11.6 ("The Grammar Computation Engine"): the single weakest-interactivity mission outside Arc 14, flagged by the fork research as a strong candidate for conversion to a real puzzle.
2. **`arc14_traceability.py` was not updated** to describe the new interaction style of 14.2/14.6/14.7 — its `stage_modes` lists remain structurally valid and correct, but the descriptive prose still reflects the pre-redesign framing.
3. **A "Proof Court" / "Evidence vs. Proof Audit" as a dedicated, reusable named component** was not built — this was flagged as a separate deferred item in the prior Arc 16 pass and remains deferred here.
4. **Full representative browser QA across all 16 arcs (§31) and per-arc live verification** was not executed this pass beyond the specific items in §15 — time-constrained, and reported honestly rather than assumed.
5. **Arc 15's own "critical browser QA" priority items (§32)** were not re-executed as fresh live clicks this pass, because no Arc 15 component code was touched this pass (only its mission `type:` metadata, which cannot affect in-mission behavior) — the live evidence from the immediately preceding Arc 16 implementation pass in this same session (PCP reduction microscope, diagonalization cross-stage propagation, recognizer/decider behavior, Case File, Sandbox isolation, all confirmed PASS with real browser interaction) remains the current, valid evidence for those experiences and was not manufactured or assumed for this report.

## 18. Final Pedagogical Verdict

**VARIED**, with a documented, prioritized path to more variety. The course-wide "everything is investigation" metadata drift is fixed for all 112 missions using only the platform's own existing, proven vocabulary — no invented types, no gamification, no new theory. The single most damaging interaction-level defect found in the entire audit (Arc 14's ~21 stages of pure passive exposition) has been genuinely redesigned into real puzzles and simulations, verified both by automated tests and live browser interaction. The remaining interaction-level redesign opportunities are real, specific, and prioritized rather than hidden, and none of them block the course from functioning correctly today — the full 35-file regression suite and cross-course health checks both pass with zero failures.
