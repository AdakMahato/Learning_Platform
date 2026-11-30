# Machine Learning: activity → experience migration map

This documents how the original 98 activities (`ML-000` .. `ML-097`) map into
the 26 learner-facing "experience" missions (`MLX-<arc>.<n>`) that
`course.yaml`'s `mission_order` now actually uses.

**Nothing was deleted.** Every original `ML-0NN.yaml` file remains on disk,
byte-for-byte, under `courses/machine_learning/missions/`. They are simply no
longer listed in `mission_order`, so `core.learning_path.get_learning_path()`
never surfaces them as a separate learner-facing choice — they exist purely
as the source content the experience files below were concatenated from
(see `_build_experiences.py`'s history for the exact mechanism, since removed
after use). Any existing learner progress recorded under an old `ML-0NN` key
in `mission_states` is preserved as-is; it simply won't be shown, since
nothing routes to those IDs anymore.

**One activity was retired outright: `ML-053`** ("Ready for the Model?", the
Arc 3 original capstone). `ML-065`, added later to close a different
numbering gap, is a near-identical but deeper capstone with the *same title
and the same purpose* — a genuine duplicate, not two different lessons.
`ML-065` is used as the Experience 3.6 source; `ML-053` was not used anywhere.
Three other near-duplicate pairs were **not** retired, but combined as
back-to-back practice within one experience instead of two: `ML-049`+`ML-058`
("Too Many Features?", asked twice at increasing scale), `ML-050`+`ML-059`
("The Split You Must Make", practiced twice), and `ML-052`+`ML-063` ("Build
the Pipeline", built twice, the second time with a tempting distractor
added) — the topic repeats, but the actual numbers/scenarios differ, so nothing
is a wasted rerun of an identical exercise.

| Experience | Arc | Title | Sources |
|---|---|---|---|
| MLX-0.1 | 0 | Meet the Machine | ML-000, ML-001 |
| MLX-0.2 | 0 | Teach the Machine | ML-002, ML-003 |
| MLX-0.3 | 0 | Three Ways a Machine Can Learn | ML-004, ML-005 |
| MLX-0.4 | 0 | The ML Briefing | ML-006, ML-007 |
| MLX-1.1 | 1 | What Did the Machine Actually Learn? | ML-008, ML-009, ML-010 |
| MLX-1.2 | 1 | The Memorization Trap | ML-011, ML-012, ML-015 |
| MLX-1.3 | 1 | How Wrong Is the Model? | ML-013, ML-014 |
| MLX-1.4 | 1 | Find the Sweet Spot | ML-016, ML-017 |
| MLX-1.5 | 1 | Your First Model Review | ML-018, ML-019, ML-020 |
| MLX-2.1 | 2 | Open the Dataset | ML-021, ML-022, ML-023 |
| MLX-2.2 | 2 | What's Typical? | ML-024, ML-025, ML-026 |
| MLX-2.3 | 2 | How Spread Out Is the Data? | ML-027, ML-028 |
| MLX-2.4 | 2 | Read the Data | ML-029, ML-030, ML-031 |
| MLX-2.5 | 2 | Become a Data Detective | ML-032, ML-033, ML-034, ML-035 |
| MLX-3.1 | 3 | The Dataset Is Lying | ML-036..ML-041 |
| MLX-3.2 | 3 | Make the Data Model-Ready | ML-042, ML-043, ML-044, ML-049, ML-057, ML-058 |
| MLX-3.3 | 3 | Put Everything on the Same Playing Field | ML-045, ML-046, ML-047, ML-048, ML-054, ML-055, ML-056 |
| MLX-3.4 | 3 | Protect the Experiment | ML-050, ML-059, ML-051, ML-060, ML-061, ML-062 |
| MLX-3.5 | 3 | Build the Safe Pipeline | ML-052, ML-063, ML-064 |
| MLX-3.6 | 3 | Ready for the Model? | ML-065 (ML-053 retired, see above) |
| MLX-4.1 | 4 | Can We Predict a Number? | ML-066, ML-067, ML-068 |
| MLX-4.2 | 4 | The Line Learns | ML-069..ML-075 |
| MLX-4.3 | 4 | How Good Is Our Model? | ML-076, ML-077, ML-078, ML-084, ML-085, ML-086 |
| MLX-4.4 | 4 | How Does the Machine Find the Line? | ML-079, ML-080, ML-081 |
| MLX-4.5 | 4 | When One Feature Isn't Enough | ML-087..ML-093 |
| MLX-4.6 | 4 | Build the Regression System | ML-082, ML-083, ML-094, ML-095, ML-096, ML-097 |

**Mechanism (Option A from the restructuring brief):** each `MLX-*.yaml` is a
normal mission file understood by the existing, unmodified Mission Engine —
its `stages:` list is simply the concatenation of its source activities'
`stages:` lists, in order. Every source activity's own `completion` stage
(originally its "you can now ✓ ..." + "Next: **X**" screen) is kept verbatim
as the connective tissue between merged sources: for every source except the
last one in an experience, that completion stage is retyped from
`completion` to `text` (same title, same content — it already reads as a
checkpoint/bridge) so it doesn't try to end the mission early. Only the
*last* source's completion stage stays type `completion`, and becomes the
experience's real debrief and gateway to the next experience via the
existing `core.learning_path.get_next_activity()` / "NEXT" preview
mechanism — completely unchanged code.

No new engine, no new persistence shape, no core/ changes beyond one
additive, backward-compatible header extension (see the restructuring
report, section 4).
