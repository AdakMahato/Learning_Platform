# Cognitive Computing — Arc 2 Implementation Report: Memory That Finds Its Way Back

**Date:** 2026-10-12 · **Spec:** `docs/course_design/cognitive_computing/arc2_cognitive_computing_design.md` (read in full; not edited)
**Verdict: LIMITED FREEZE (recorded 2026-10-12, after the SHA-256 manifest guard passed).** Arc 0 and Arc 1 freezes preserved. Nothing was committed or pushed. Arc 3 has not been designed or started.

## 1. What was built

- **Engines (pure, no Streamlit/Plotly):** `cc2_hopfield_model.py` (validation, binary↔bipolar, Hebbian weights, local field, one-unit asynchronous update with the *retain-on-tie* rule, traces, settle-to-stable, synchronous contrast, pairwise energy and the equivalent full-sum form, 16-state enumeration with a hard cap of 12 units, fixed points, state table) and `cc2_boltzmann_model.py` (validation, `T` strictly positive and bounded, energy with per-term breakdown, minimum-shifted stable normalisation, exact distribution, marginalisation, stable sigmoid, conditional probability, a local-RNG seeded Gibbs sampler with hard bounds, sampling summary, a cooling schedule). `cc2_scenarios.py` is the single source for every pattern, mask, schedule and toy parameter.
- **Independent oracle:** `cc2_reference.py` imports only `math` (AST-tested): hand-derived literals (matrix, fields, canonical trace, 16 energies via E = −(q²−4)/8, eight Boltzmann energies, Z and P at T = 0.5/1/2, conditional values, visible marginals), small explicit re-implementations written differently from the engines, and the hand-written correct answer for all 32 gates.
- **Gates:** `cc2_gates.py` — 32 data-defined structured gates with server-side answer keys computed from the engines; diagnostic feedback; staged hints and a worked path; three configuration-dependent gates (`m8_run`, `m8_compare`, `m8_limit`) that check the learner's *own* configuration; the dossier and defend gates are blocked until the seven evidence checks recompute true.
- **Journal:** `cc2_journal.py` + `cc2_state.py` — artifact `cc2_associative_memory_journal`, kind the same, schema 1, arc `CC2`, final stage `arc2_associative_memory_baseline`. Stores only validated gate answers and the experiment settings; recomputes every summary, prediction, diagnosis, limitation, check and the stage on load/import. Export/import: bounded to 100 KB, sanitised, preview then confirm, saved work untouched on a rejected import.
- **Figures and labs:** `cc2_figures.py` (every figure has a `*_data` twin) and four registered components — `cc2_memory_lab`, `cc2_energy_lab`, `cc2_boltzmann_lab`, `cc2_handover_lab` — with 63 views, each used by exactly one stage. Visual forms: pattern grid, signed weight heatmap with symmetric-partner highlight, unit graph with local-field contributions, energy trajectory with flip markers, pairwise-term bars, 16-state energy bars with stable-state markers, endpoint bars, eight-state energy + exact probability, temperature-comparison bars, exact-vs-sample bars, seeded sample trace, cooling chart, Boltzmann unit diagram.

## 2. Mission coverage (validated through the real loader and a real Mission-Engine playthrough)

| Mission | Type | Designed stages | YAML stages (incl. completion) |
|---|---|---|---|
| CC2-M1 Pattern on the Wall | story | 7 | 8 |
| CC2-M2 Write Memory into Weights | lab | 8 | 9 |
| CC2-M3 One Bit at a Time | lab | 8 | 9 |
| CC2-M4 Energy Is the Landscape | investigation | 9 | 10 |
| CC2-M5 When Memory Misremembers | investigation | 8 | 9 |
| CC2-M6 Put Randomness in the Loop | lab | 8 | 9 |
| CC2-M7 Change the Temperature | lab | 8 | 9 |
| CC2-M8 Shift Handover: Which Memory Should Aster Trust? | capstone | 8 (S1 is a text stage) | 9 |
| **Total** | | **64** | **72** |

Course order is `CC0-M1…M8, CC1-M1…M8, CC2-M1…M8` (24 missions).

## 3. Mathematical evidence

Hopfield (all asserted against the oracle literals): matrix `w_ij = ξ_iξ_j/4`, zero diagonal, symmetric; fields of the cue `(0.25, 0.75, −0.25, −0.25)`; `h₂ = 0.75` → unit 2 flips to +1; canonical trace `[2,1,3,4]` with fields `0.75, 0.75, −0.75, −0.75` and energies `0, −1.5, −1.5, −1.5, −1.5`; `E(ξ) = −1.5`, `E(cue) = 0`, `E(−1,−1,−1,−1) = +0.5`; every one-unit update of every state of four networks never raises the energy (strict decrease on a flip); tie retains; synchronous two-unit cycle at constant `E = +1`; inverse stable at equal energy; the two-pattern network has exactly four stable states.
Boltzmann: the eight energies match the independent table; `Z = 13.9818477402` (T = 1), `33.9017837` (0.5), `10.1489739` (2); `P(111) = 0.2900 / 0.4851 / 0.1984`; conditional `σ(1.4) = 0.8022`, `σ(2.8) = 0.9427`, `σ(0.7) = 0.6682`; visible marginals sum to one; the exact distribution is seed-independent; the sampler is reproducible and does not touch the global RNG.
**Oracle scope:** every state of the bounded examples (16 four-unit states, every unit×state update, eight-unit networks on a stride of states, eight Boltzmann states at six temperatures). **The oracle caught one error of mine** — a hand literal for the later steps of the canonical trace (I had written ±0.25 instead of ±0.75); it was corrected in the oracle, not in the engine.

## 4. Validation (fresh, this session)

| Command | Result |
|---|---|
| `pytest test_arc2_models.py` | 53 passed |
| `pytest test_arc2_reference.py` | 17 passed |
| `pytest test_arc2_artifact.py` | 30 passed |
| `pytest test_arc2_registry.py` | 20 passed (includes running the Arc 1 freeze guard and the Arc 0 manifest) |
| `pytest test_arc2_components.py` | 32 passed (includes the full 8-mission learner flow through the real Mission Engine, A→B→A→B isolation, and the browser-found axis defect) |
| all five together | **152 passed** |
| `pytest test_arc0_registry.py test_arc1_registry.py test_arc1_freeze.py` | **53 passed** (17 + 31 + 5) |
| `PYTHONPATH=. python components/compiler_construction/cc_arc12_cross_course_smoke_tests.py` | **44/44** (CC now 24 missions; other courses' counts unchanged: compiler 117, CA 99, CN 27, ML 90, ToC 112) |

**Not run:** the rest of the Arc 0/Arc 1 suites (components/models/artifact/reference), the mutation battery, full platform regression, `case_file_persistence_tests.py`. No shared infrastructure other than the additive registry/course lines changed.

## 5. Freeze protection and the authorised exception

Arc 0 and Arc 1 protected files are unchanged apart from the exception below (their SHA-256 guards pass). The Arc 1 report §10.2 records the Arc 1 side.
**Authorised exception (user approval, this session):** adding Arc 2 made three frozen scope assertions stale; only these were edited, keeping their original protections:
1. `test_arc0_registry.py` — the import-line pattern now admits `cc[12]_*`; 2. its registry-diff count is now 13 + 22 + 11 (`ARC2_REGISTRY_ADDITIONS = 11`), still additions-only with zero deletions; 3. `test_arc1_registry.py` — the first 16 mission IDs must still be Arc 0 then Arc 1, later IDs must match `CC[2-9]-M#`.
Resulting hash records: `ARC0_SHA256` entry for `test_arc0_registry.py` `9acd6032…` → `441e4a44…`; Arc 1 §10 row for `test_arc1_registry.py` `c0b2a162…` → `f403081d…`. No production file, mission YAML or other test of Arc 0 or Arc 1 was changed.
**A fourth stale guard was avoided without an exception:** the Arc 0 hygiene scan rejects `.run()` in non-test package files, which AppTest drivers need; rather than add an exemption, the Arc 2 test support is named `test_arc2_support.py`.
**Shared files (additions only):** `components/visualization_registry.py` +11 lines (one import line, two comment lines, four render entries, four completion entries; CRLF preserved; 46 added / 0 deleted against `HEAD` in total) and `courses/cognitive_computing/course.yaml` (CC2 IDs appended; one comment line updated). The tracked `components/__pycache__/visualization_registry.cpython-311.pyc` regenerated as a side effect; not staged or reverted. `requirements.txt`, `concepts.py` (frozen Arc 1 file) and the design document were not touched.

## 6. Browser QA — real browser (connected Chrome), 2026-10-12

| # | Check | Result | Route |
|---|---|---|---|
| 1 | Asynchronous update trace (order 2→1→3→4): energy 0 → −1.5, fields ±0.75, flip/unchanged decisions | PASS | scratch harness rendering the registered component |
| 2 | Pattern grid (cue inspection, selected cell outlined, damage not revealed) | PASS (rendered and read; cell-text contrast not zoom-inspected — one zoom timed out) | scratch harness |
| 3 | Boltzmann distribution and temperature slider (T 1.0 → 0.5: Z 13.9818 → 33.9018, P(111) 0.2900 → 0.4851; energies unchanged) | **FAIL → fixed → PASS** | scratch harness |
| 4 | Course navigation/isolation: hub shows 24 activities; Learn lists Arc 0 / Arc 1 / **Arc 2 (0/8)**; no other course's content | PASS | actual `app.py` |

**Defect found in the browser and fixed:** Plotly parsed the state labels `"000"…"111"` as numbers, putting the eight bars at x = 0, 1, 10, 11, 100…; the three Boltzmann figures now use a categorical axis (regression test added). No headless test had caught it.
**Not tested in a browser:** the other stage views (including the gates, sampling run/compare/cooling, the pattern-recovery reveal, the capstone configuration and dossier), export/import and the native file picker, browser-local-storage durability and reload-resume, keyboard operation beyond slider arrows, narrow-screen layouts, other browsers. A browser permission prompt blocked one script call; page text was used instead.

## 7. Persistence

Headless tests prove: save only when the snapshot changes, hydrate once, resume re-validates evidence, tampered stored evidence and forged stage/flags are ignored, a corrupt stored value neither blocks nor is overwritten, a non-durable backend never writes, Arc 0/Arc 1 keys are never touched. They use an in-memory stand-in and **do not prove real browser local-storage durability.**

## 8. Known limitations (honest)

1. **No Arc 2 entries in the Concepts glossary.** The generic loader imports a single `courses.<id>.concepts` module and has no merge point; the Arc 1 `concepts.py` is frozen. Definitions are in the stages. Needs approval (either to extend `concepts.py` or to add a merge mechanism).
2. **No Sandbox entry** for Arc 2 (none added by design: it would duplicate the missions).
3. Browser coverage is the lightweight smoke above; most stage views have only AppTest/figure-data evidence.
4. Multi-select gates (`invariants`, `assume`, `method`, the dossier review) can be guessed via the widget's own "Select all"; certification relies on the numeric gates and recomputed checks (same caveat as Arc 1).
5. Exploration stages complete from in-session interaction only; they are not persisted (gates are).
6. Gate prose, hints and mission text have not had an independent educational review.
7. The eight-unit failure cue, the capstone cue and the three memory patterns were found by search and verified by enumeration; they are illustrative, not capacity results. Capacity language is qualitative.
8. `cc2_ui.table` shows any column that mixes numbers and text as text (this fixed an Arrow-serialisation warning).

## 9. LIMITED FREEZE scope (27 protected files; enforced by `test_arc2_freeze.py`)

Hashes recorded 2026-10-12 and verified against the live files before the guard was written (27/27 matched, no unlisted Arc 2 files). The guard reads this table as its external manifest; `test_arc2_freeze.py` is deliberately not listed (no self-hash).

**Engines, oracle, gates, journal, scenarios, figures**

| File | SHA-256 |
|---|---|
| `components/cognitive_computing/cc2_scenarios.py` | `b9fd2616297716deb5a5c41976bf560b0060774640cf1af53b0b15cb7f3bab77` |
| `components/cognitive_computing/cc2_hopfield_model.py` | `c6e904b2e65ce458f797e8e7d38ddbd9262606647e10bd813161fe1f592e1c5c` |
| `components/cognitive_computing/cc2_boltzmann_model.py` | `983ec373a12ba94f956af115e652432a7a468ecbc4212db9609d305cff06b79a` |
| `components/cognitive_computing/cc2_reference.py` | `325506f6fe73d2c8a231031fa935c8fb871f1794670a2d3bec89ca8c7e0de885` |
| `components/cognitive_computing/cc2_gates.py` | `b3c969c1f38ed994f837168b731ec7b122ca5b91389ebc25f825f2022f97b551` |
| `components/cognitive_computing/cc2_journal.py` | `d64d3103710e079647e42da4b2a62db2f4d54ceef3e8f2521f4be209675466cf` |
| `components/cognitive_computing/cc2_figures.py` | `8735437bc71afa07ad541c76c832719aeb34bbc45cf139aaa35013eb8d62294c` |

**UI and labs**

| File | SHA-256 |
|---|---|
| `components/cognitive_computing/cc2_state.py` | `d6457a1ae9b231b629b08f9c0edea8383286e056aa46bc1dc124ca9bc9f50aa2` |
| `components/cognitive_computing/cc2_ui.py` | `fd2ff81923b8a3ece53b3e8c63bbe325bc64bd4ce847c9a3713bbbea096396ce` |
| `components/cognitive_computing/cc2_memory_lab.py` | `23e0ebdcd786780af69a3e99d6dc54d02d5f0f5ca33d5166e1014d812b699673` |
| `components/cognitive_computing/cc2_energy_lab.py` | `3d65da9a0bacbf08ebcc7ae91d9d960cc67f12623cc7cda51c4b84317114719a` |
| `components/cognitive_computing/cc2_boltzmann_lab.py` | `6184279bae149c26d984e39c16cd6648a3ce47a23bf21f7d7301feba99b7c244` |
| `components/cognitive_computing/cc2_handover_lab.py` | `e3e4e7553c26a7826de3ba81adecb75bc27eb58d66ad1a76a8ff68929efb576d` |

**Tests and support**

| File | SHA-256 |
|---|---|
| `components/cognitive_computing/test_arc2_models.py` | `e0a09312e72e054b151b45f407bcebf8af1e8c23169196d0f89139d9ad20fb48` |
| `components/cognitive_computing/test_arc2_reference.py` | `3513299277f9bee8c0a0fd988e034404f3d513b1c3e8f32f043cd0534388d99c` |
| `components/cognitive_computing/test_arc2_artifact.py` | `70699ef3cdc72c55e4aa2cbbf7fc90c7b771143e1155f7d328862bfcdcf4d185` |
| `components/cognitive_computing/test_arc2_registry.py` | `aa87adea0fb7fa52a48546e0f237425ae1c7de9e3fa7b0f5588aa94c79b70e08` |
| `components/cognitive_computing/test_arc2_components.py` | `a18bb18de51fe49f2a624a844dd71abee8cbe0f47d23f0a0f99fd6ebebe9feff` |
| `components/cognitive_computing/test_arc2_support.py` | `80f389efdd17653012a7533a17089949371cb71562700a68f2a09f656ff2dda2` |

**Freeze-reopening note (2026-11-19, owner-authorized, narrowly scoped).** The course owner explicitly authorized changing exactly one assertion in `test_arc2_registry.py` (`test_six_courses_still_discovered_with_unchanged_isolation`): the expected roster changed from six courses to seven, i.e. `assert len(ids) == 6 and "cognitive_computing" in ids and len(set(ids)) == 6` became `assert len(ids) == 7 and "cognitive_computing" in ids and "quantum_computing" in ids and len(set(ids)) == 7`, because UCS619 Quantum Computing is now a registered course. The hash of this file in the table above was re-recorded: old `6ef3648347adc720a3da2a3cab62b3fd796992cc5847fb776e5c32089b9673c0`, new `aa87adea0fb7fa52a48546e0f237425ae1c7de9e3fa7b0f5588aa94c79b70e08`. Every other Arc 1-4 freeze protection, protected file, hash and assertion remains in force and unchanged.

**Mission YAML**

| File | SHA-256 |
|---|---|
| `courses/cognitive_computing/missions/CC2-M1.yaml` | `825bdc383d9001740977908f2446bf05ad92a72cc41c5e59ebd1813b67394cf8` |
| `courses/cognitive_computing/missions/CC2-M2.yaml` | `3eb8b5fdebd1055ca64727484c4711354192bd22d6947da3d5f1bffd4facf747` |
| `courses/cognitive_computing/missions/CC2-M3.yaml` | `71c9adcd73cb94655fd7e1a47ec88c8f86c1b4d3c6c3b1adbad7c35478ff64e2` |
| `courses/cognitive_computing/missions/CC2-M4.yaml` | `0bf945616f3f94aa859e4d48d330338cd62ec5016f5e26eb1baab931bb614b62` |
| `courses/cognitive_computing/missions/CC2-M5.yaml` | `a1bd4894af6f04087eb2b4fd0286dfecba0a53d9c20b612549c847b0f210d8a2` |
| `courses/cognitive_computing/missions/CC2-M6.yaml` | `44a1e78e176dcba67970bc9ab4bf8b1a0f5b233b6e7e6d41df4d25f4cf91b9cc` |
| `courses/cognitive_computing/missions/CC2-M7.yaml` | `9ead6ef1982f3aa6aac6cb4ac80cdc163179d275dc01486d5887cb38a42b79d1` |
| `courses/cognitive_computing/missions/CC2-M8.yaml` | `127299a4b808307c02070bb805a671eb022c3b57afaa9dc8f106212b16c86278` |

Shared integration points (`visualization_registry.py`, `course.yaml`) are not owned by Arc 2 and are guarded by the existing registry tests.
Arc 3 has not been designed or started.

## 10. Closure — LIMITED FREEZE record

**Approved closure decisions (user, 2026-10-12):** add the manifest guard; record LIMITED FREEZE after it passes; do not touch `concepts.py`, the shared concept loader, Arc 0 production files or Arc 1 protected files; keep Arc 2 definitions in the mission stages and accept the absence of central glossary entries; preserve the other limitations.

**Scope note:** the approval referred to 26 protected files; the §9 tables list **27** (7 + 6 + 6 + 8). All 27 were verified against the live files (27/27 matched, nothing unlisted) and all 27 are protected. This is a miscount in the request, not a hash discrepancy; no hash was regenerated.

**Guard:** `components/cognitive_computing/test_arc2_freeze.py` (not in the protected list). It reads the §9 table as an external manifest and checks: the manifest is complete (27 rows, expected names), no unlisted `cc2_*.py` / `test_arc2_*.py` / `CC2-M*.yaml`, every live hash equals the recorded one, and — on temporary copies only — that a modified file, a deleted file, a wrong recorded hash and stray unlisted files are each detected.

| Command (run this session) | Result |
|---|---|
| `python -m pytest -q -p no:cacheprovider components/cognitive_computing/test_arc2_freeze.py` | 7 passed |
| `... test_arc2_registry.py -k "earlier_arc_freeze or concept_registry or registry_ids or git_diff or crlf"` | 5 passed (15 deselected); runs the Arc 1 freeze guard and Arc 0 manifest |
| `... test_arc1_freeze.py` | 5 passed |

Not rerun by design: the full 152 Arc 2 tests, full Arc 0/Arc 1 suites, mutation battery, browser automation, full regression (their last results are in §4). Protected files were not modified; no frozen guard failed.

**Authorised procedure to change a protected Arc 2 file:** explain the reason, obtain approval, update its row in §9, re-run the focused tests. Never edit the guard to pass.

**Accepted limitations (unchanged from §8):** no central Arc 2 glossary entries (definitions stay in the stages), no Sandbox entry, incomplete browser QA, guessable multi-select gates, no independent educational review, exploration stages not persisted, illustrative (not capacity) memory sets.

Nothing committed or pushed. Arc 3 has not been designed or started.
