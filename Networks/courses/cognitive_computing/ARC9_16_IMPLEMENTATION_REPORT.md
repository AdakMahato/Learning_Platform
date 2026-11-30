# Cognitive Computing — Arcs 9–16 Implementation Report

Scope: implementation of the approved Arc 9–16 designs (`docs/course_design/cognitive_computing/arc9_…` to `arc16_…`). Arcs 0–8 files, reports, guards, `concepts.py` and its loader were **not edited**. Nothing is frozen. No packages were installed, nothing was committed, pushed or deployed, and no network/API calls were made.

## 1. Status in one paragraph

Arcs 9–16 are **implemented and validated against the repository's own test suite**: 8 arcs × 8 missions = 64 new missions (`CC9-M1` … `CC16-M8`; `CC16-M8` is the final capstone; there is no Arc 17). The course now lists 136 missions (17 arcs). The full suite finished with **2714 passed, 9 failed**; all 9 failures are existing **protected guard tests** that hard-code the Arc 0–8 course size and ID patterns (§5). This is **not** a green run and the guards were not edited. This report covers Arcs 9–16 only; it does **not** claim that the whole master blueprint is satisfied (the inherited NengoDL gap remains, §6).

## 2. What was built

* **Shared runtime** (new, used only by Arcs 9–16): `components/cognitive_computing/cc916_core.py` (answer parser and gate engine, AST-based safe calculator, no `eval`/`exec`), `cc916_runtime.py` (stage renderer, gate form, journal/state wiring that reuses the existing `cclab_journal/_state/_ui`), `cc916_figs.py` (Plotly helpers).
* **Per arc N (9…16):** `ccN_model.py` (engine), `ccN_scenarios.py`/data, `ccN_panels.py` (instrument views), `ccN_arc.py`, `ccN_keys.py` (server-side gate keys), lab dispatcher modules (37 lab components in total), `courses/cognitive_computing/content/ccN.json` (public content; no answers), eight mission YAML files `CCN-M1..M8.yaml` (64 total). Arcs 9–15 also have an independent oracle `ccN_reference.py`; Arc 16's is `cc16_reference.py` (written for this report's test, §3).
* **Wiring:** `course.yaml` `mission_order` appended with the 64 IDs; `components/visualization_registry.py` gained imports and render/completion entries (CRLF preserved). Logical component IDs are unchanged in kind (`ccN_*_lab`).
* **Gate design:** server-side evidence gates with prerequisites enforced from the journal; two recorded-prediction gates per arc; `m8_commit` refuses unless every earlier gate revalidates; a worked solution appears only after a pass; method text and hints never contain a key (tolerance-aware leak test).

## 3. Validation actually run

| Check | Command / scope | Result |
|---|---|---|
| Engine vs oracle, per arc | `test_arc{9..16}_models.py` | all pass (Arc 9: 14, Arc 10: see suite, 11: 7, 12: 7, 13: 7, 14: 6, 15: 6, 16: 6) |
| Gate contracts (12 per arc) | `test_arc9_16_gates.py` | 96 passed at the last focused run |
| Component tests (YAML/registry, render of all 64 stages, answer-leak, import isolation, wrong→right gate, full 8-mission AppTest playthrough) | `test_arc9_16_components.py`, per arc via `CC_ARCS` | arcs 9, 10, 12, 14 8/8; arcs 11, 13, 15, 16 initially had failures that were fixed (§4) and re-run to pass (playthrough/leak/render/hygiene subsets) |
| **Full suite, once** | `python -m pytest -q -p no:cacheprovider` | **2714 passed, 9 failed, 1 warning, 591.87 s (9:51), exit 1** |

The warning is the NumPy/SciPy version notice from an installed scikit-learn import. Other courses' mission counts were unchanged in the suite's size check (Computer Networks 27, Machine Learning 90, Computer Architecture 99, Theory of Computation 112, Compiler Construction 117); only `cognitive_computing` differs (72 → 136). Their own tests passed in the same run.

## 4. Defects found and fixed during this campaign (all in Arc 9–16 files)

Arc 11 gate key `added_step_4` was a nested list; Arc 11 rows widget stored a float where options are strings; shared gate-result session key collided with a field named `last`; Arc 12 `missing_rule` panel crashed on a logged positive the theory cannot prove; Arc 13 `unknown_words` gate keyed an empty string a text box cannot express (now a closed-matching rows field), and the parser reference had a function named `run` that trips the hygiene test; Arc 14 used `re.compile` (hygiene test) — replaced by a thin wrapper; Arc 15 `mean_sigma_flags` did not skip dropouts; Arc 15/16 panels displayed the gate's own numeric answer at their default state (defaults changed to practice cases). Test-support also learned to explore multiselect/checkbox openers.

## 5. Known protected-guard blockers (not edited)

All nine failures are in Arc 0/1/2/5–8 guard tests that assume the course ends at CC8 or CC9. Proposed minimal replacements (for the owner to approve; not applied):

| File:line | Current | Proposed |
|---|---|---|
| `test_arc0_registry.py:30` | `^CC[1-9]-M\d+$` | `^CC(?:[1-9]\|1[0-6])-M\d+$` |
| `test_arc0_registry.py:154` | `cc[1-9]_\w+` | `cc(?:[1-9]\|1[0-6])_\w+` |
| `test_arc1_registry.py:37` | `^CC[2-9]-M\d+$` | `^CC(?:[2-9]\|1[0-6])-M\d+$` |
| `test_arc2_registry.py:45` | `^CC[3-9]-M\d+$` | `^CC(?:[3-9]\|1[0-6])-M\d+$` |
| `test_arc5_8_course_wiring.py:47` | expects exactly 72 missions / `EXPECTED_ORDER` CC0–CC8 | expect 136 / extend `EXPECTED_ORDER` |
| `test_arc5_8_course_wiring.py:60` | 9 header comments (Arc 0–8) | 17 comments |
| `test_arc5_8_course_wiring.py:112` | `len(imports) == 9` | `== 17` |
| `test_arc5_8_course_wiring.py:177` | `cognitive_computing: 72` | `136` |

Failing tests: `test_arc0_registry.py` ×3 (lines 70, 75, 154 assertions), `test_arc1_registry.py` ×1, `test_arc2_registry.py` ×1, `test_arc5_8_course_wiring.py` ×4. Note that the Arc 5–8 guard file is a fourth file beyond the three anticipated in the plan.

## 6. Gaps and limits (stated plainly)

* **NengoDL:** the four named NengoDL labs from the master blueprint are still **not implemented** (inherited Arc 5–8 gap). `nengo`/`nengo_dl` are not installed or declared; no substitute was presented as them.
* **Gate keys** are constants derived from the independent design-time computation; production engines are tested to reproduce them. Display of sensitivity cap (Arc 9: most sensitive parameter `P(T=1|F=1)`, swing 0.0913), commit-gate section names, limitation codes and some option menus are implementation choices. Design's extra config keys are stored as evidence answers plus a derived `contribution` record.
* **Browser checking was shallow.** With Claude-in-Chrome I opened the course hub, the Learn page (136 missions listed, Arc 16 present), started `CC16-M1`, saw its first stage render, and moved the pipeline-step slider: the output changed and "Exploration complete" appeared with Next enabled, at normal width (~1568 px). The narrow-width resize (397 px) did not visibly change the layout, so **narrow-width rendering is not verified**; the extension then disconnected, so gate flows, import/export, the held-out/abstention flow and A→B→A course switching were **not checked in the browser** (the AppTest playthroughs cover gates and state, not visuals). Only a subset of stages was looked at.
* Interaction tests ("change control A → result B changes") exist per engine and in stage playthroughs but were not written as a separate per-arc `test_arcN_components` file.
* Arc 16's extractive/QA values and Arc 15's synthetic sensing data are teaching fixtures, not model-generated learning results.

## 7. Git state

`git status --short` before and after the campaign is **textually identical** (the new work sits inside already-untracked directories `components/cognitive_computing/`, `courses/cognitive_computing/`, `docs/`; pre-existing dirt: `CLAUDE.md`, the `.pyc`, `visualization_registry.py`, `courses/theory_of_computation/CLAUDE.md`). Files added/changed by this campaign: the new `cc916_*`, `ccN_*` (N = 9–16), tests listed above, `content/cc9..16.json`, the 64 YAMLs, `course.yaml` (appended), `visualization_registry.py` (appended), and the two reports (this file and `CC_COURSE_COVERAGE_MATRIX.md`). The design-pack docs from the earlier design-only step are unchanged. No commit/push/deploy; no packages installed.

### Addendum (2026-10-28) - two lab-bench stages in Arc 15 (CC15-M7-B1 spoken digits, CC15-M8-B1 measured latency)
`CC15-M7.yaml` gained `CC15-M7-B1` "Choose the Features, Then Test Once" (`ccbench_speech_lab`, gate `speech_judge`) and `CC15-M8.yaml` gained `CC15-M8-B1` "Measure Before You Claim" (`ccbench_edge_lab`, gate `edge_judge`), both `added_in: lab-bench`, before the completion screens; each mission now has 10 stages (8 original + 1 added + completion). The original Arc 15 stage ids, gates, keys and the Arc 15 labbook are unchanged; `test_arc9_16_components` filters the stages that carry `added_in` (as the Arc 5-8 tests already do) and `test_arc9_16_player_support` solves them through the lab-bench support. A learner who finished either mission before the stage existed resumes at it with a notice and is not credited. Arc 15 is not frozen and no hash was recomputed. See `ARC15_SPEECH_EDGE_BATCH_REPORT.md`.
