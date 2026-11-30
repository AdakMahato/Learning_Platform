# Cognitive Computing — course-wide coverage matrix (CLO1–4)

States: **implemented** (code and content exist) · **tested** (automated test passes) · **browser-checked** · **not checked** · **blocked**. CLO wording is from the master design brief (`COGNITIVE_COMPUTING_MASTER_JOURNEY.md` §3); no official syllabus file was found, so this matrix tracks the brief, not an official syllabus. Arc 0–8 reports are untouched.

| CLO | Where taught | Implemented | Tested | Browser-checked | Notes |
|---|---|---|---|---|---|
| **CLO1** language-processing workflows | Arc 13 (tokens → grammar → parsing → meaning), Arc 14 (extraction, sentiment, extractive summary, controlled generation, interactive fiction), Arc 16 (local Deep QA) | yes (Arcs 13, 14, 16) | engine-vs-oracle, gate, render and playthrough tests pass; held-out text and QA numbers match the design | Arc 16 first stage only | Rule/lexical methods on synthetic text; no learned language model, no real corpora |
| **CLO2** information extraction from images | Arc 15 M6 (pixels → threshold → regions → rules → unseen images) | yes | tested (model, gates, render, playthrough) | not checked | Rule-based, six synthetic images; no learned image model |
| **CLO3** SNN development | Arc 7 (leaky membrane, spike coding; pure NumPy); Arc 16 treats the SNN as a selectable component | partly | Arc 7 tests as before | not re-checked | **Blocked:** the four named NengoDL labs are not implemented — `nengo`/`nengo_dl` are not installed or declared and were not substituted. Inherited course-level gap |
| **CLO4** cognitive-analytics tools | Arc 8 time windows; Arc 9 probabilistic inference; Arc 15 stream/IoT cleaning, anomaly baselines, forecasting with leakage control, text/image/audio analytics, fusion, edge budgets; Arc 16 end-to-end trace | yes | tested | not checked | No external analytics products taught; teaching fixtures, not production tools |

## Arc-by-arc (Arcs 9–16)

| Arc | Topic | Missions | Engine tests | Components/playthrough | Browser |
|---|---|---|---|---|---|
| 9 | Bayesian reasoning | 8 | pass | pass | not checked |
| 10 | Case-based reasoning | 8 | pass | pass | not checked |
| 11 | Constraint satisfaction | 8 | pass | pass (after key fix) | not checked |
| 12 | Concept learning and EBL | 8 | pass | pass | not checked |
| 13 | Grammar and parsing | 8 | pass | pass (after gate fix) | not checked |
| 14 | Language workflows | 8 | pass | pass | not checked |
| 15 | Sensing, fusion, vision, audio | 8 | pass | pass | not checked |
| 16 | Deep QA and capstone (`CC16-M8`) | 8 | pass | pass | first stage only |

## Course-level verdict

Arcs 9–16 are implemented and pass their own tests. The **whole course/blueprint is not declared compliant**: the NengoDL labs (CLO3) are unimplemented, nine protected guard tests fail until their owner approves the replacements listed in `ARC9_16_IMPLEMENTATION_REPORT.md` §5, and browser verification is minimal (see §6 there). Arcs 5–8 remain "ready with limitations"; no arc was frozen.


---

## Re-baseline of 2026-10-28 (dated addition; the text above is the 2026-10-27 state and is kept)

The CLO and arc tables above predate the lab-bench work. Current state, from the repository:

| CLO | Now | What changed since the table above | Still limiting |
|---|---|---|---|
| **CLO1** language workflows | implemented; **Partial** against the literal wording | learner-quality pass (prompts, labels, voice) and a real scikit-learn / networkx step in Arc 14 | rule/lexical methods on synthetic text; nothing deployed; no language agents in the LLM sense |
| **CLO2** image information extraction | implemented; **Partial** | none | six synthetic images; one application family |
| **CLO3** SNN development | **Partial (improved)**. The "Blocked" note above is **superseded**: `CC7-M7-B1/B2/B3` train, tune and judge a NengoDL spiking classifier on a held-out set; `CC8-M7-B1` (LMU), `CC5-M6-B1` (semantic-pointer retrieval) and `CC6-M7-B1` (semantic-pointer memory with delay) add three more NengoDL models; all in an isolated, optional Python 3.10 environment, with the app never importing NengoDL | the labs are small fixtures; a learner's own run is a pasted self-reported file; the course cannot authenticate it; the temporal semantic-pointer lab shows weak optimisation in its reference run |
| **CLO4** cognitive-analytics tools | **Partial** | `CC14-M4` calls `TfidfVectorizer` and `networkx.pagerank`; `CC15-M8-B1` runs a latency benchmark script; `CC15-M7-B1` analyses real spoken-digit recordings | the learner mostly operates provided engines; no external analytics products |

**Lab bench.** All eight lab-bench checks now have a built lab (pruning, quantisation, knowledge extraction, energy proxy, spiking classifier and tuning, NengoDL G2-G4, speech analytics, measured latency) and the record has a functional commit step (`CC15-M8-B2`, gate `bench_commit`): the bench is complete only when all eight checks pass **and** the commit questions are answered from the learner's own recorded evidence. A record that lacks commit evidence imports safely and stays uncommitted.

**Arc table.** Arcs 9-16 rows are unchanged except Arc 15, which now has two added assessed stages (`CC15-M7-B1`, `CC15-M8-B1`) and a commit stage (`CC15-M8-B2`) alongside its eight original stages in the respective missions. Browser state is still "not checked" for most arcs: the final course-wide browser acceptance pass has **not** been done.

**Verdict.** Still **not declared compliant or complete**. Syllabus status per row is in `docs/course_audit/cognitive_computing/SYLLABUS_COVERAGE_MATRIX.md` (re-baseline section R) and `docs/course_audit/cognitive_computing/POST_ARC15_CLOSURE_REAUDIT.md`.


---

## Update of 2026-10-29 (depth and CLO-evidence batch)

| CLO | Now | What changed | Still limiting |
|---|---|---|---|
| **CLO1** language workflows | **Partial (improved)** | `CC14-M8-D1`: a local keyword-routed agent chains the extractor, sentiment scorer, summariser, controlled generator and checker with per-step and per-line provenance; `CC14-M6-D1` adds executable generation constraints | rule-based; nothing deployed outside the app; not an LLM agent |
| **CLO2** image extraction | **Partial (improved)** | `CC15-M6-D1`: two applications, learner-selected pipelines under different constraints, tuning versus held-out images, cause-labelled failures | rule-based pipelines on 13 synthetic images; no learned classifier |
| **CLO3** SNN development | **Partial (improved)**, audited, unchanged | spiking neurons in two task families (temporal order, delay memory) with held-out assessment; the semantic-pointer labs are rectified-linear by design | "various cognitive tasks" is two spiking task families |
| **CLO4** analytics tools | **Partial (improved)** | `CC16-M8-D1`: five workloads, two candidate tools each, numbers from the engines, no tool best everywhere; commit of the depth record | learners operate and compare provided implementations; they do not write them |

Arc table: Arcs 9, 10, 11, 14, 15 and 16 gain depth stages (`ccdepth_lab`); browser state of the course as a whole is still "not checked" (final acceptance pass pending). Verdict unchanged: **not declared compliant or complete**.
