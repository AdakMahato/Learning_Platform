"""The committed depth record: one recomputed row per passed gate, built from the deterministic engines (never from a stored flag). Used by `ccdepth_arc._derive` and the integration stage."""

from __future__ import annotations

from components.cognitive_computing import ccdepth_agent as AGENT
from components.cognitive_computing import ccdepth_analogy as ANALOGY
from components.cognitive_computing import ccdepth_bayes as BAYES
from components.cognitive_computing import ccdepth_fiction as FICTION
from components.cognitive_computing import ccdepth_image as IMAGE
from components.cognitive_computing import ccdepth_meta as META
from components.cognitive_computing import ccdepth_nlg as NLG
from components.cognitive_computing import ccdepth_qa as QA
from components.cognitive_computing import ccdepth_stream as STREAM

LIMITATION = ("Synthetic teaching fixtures and deterministic rule-based engines: not a production platform, not a learned model, not the IBM Watson service. "
              "The record shows what was worked out in the course, not performance on real data.")


def _bayes() -> dict:
    ea = BAYES.explaining_away()
    return {"topic": "Bayesian-network semantics", "result": f"d-separation read from the arrows and checked by enumeration; P(fault | alarm) = {ea['p_f_given_a']:.3f}, falling to {ea['p_f_given_a_m']:.3f} once a miscalibrated sensor is known"}



def _analogy() -> dict:
    c, r = ANALOGY.best_mappings("circuit"), ANALOGY.best_mappings("roster")
    return {"topic": "Analogical reasoning", "result": f"structure mapping scored by preserved relations: the circuit reaches {c['best_total']} of 6 with one mapping, the name-matched roster at most {r['best_total']} of 6 (tied by {len(r['best'])} mappings)"}


def _meta() -> dict:
    v = META.voc(0.10, "quick")
    lo, hi = META.usable_interval("quick")
    return {"topic": "Metareasoning", "result": f"value of computation of the quick test at a belief of 0.10 is {v['voc']:.1f} against a cost of {v['cost']:g}; a result can change the action only for priors between {lo:.3f} and {hi:.3f}"}


def _nlg() -> dict:
    kinds = {k: NLG.primary_violation(NLG.check(v)) for k, v in NLG.DRAFTS.items()}
    return {"topic": "Controlled language generation", "result": f"four executable constraints (required facts, no unsupported claim, length, format) separate {sum(1 for v in kinds.values() if v != 'none')} of {len(kinds)} fixed drafts from the one that may be sent"}


def _fiction() -> dict:
    e = FICTION.explore("design")
    return {"topic": "Interactive fiction", "result": f"a stateful story with {e['states']} reachable states, a loop and a delayed consequence; exhaustive check: {e['dead_ends']} dead ends, {len(e['violations'])} broken invariants, shortest safe ending {e['min_steps']['Handover']} choices"}


def _stream() -> dict:
    c = STREAM.compare(2_000, 0)
    return {"topic": "Big-data analytics at scale", "result": f"{STREAM.N_ROWS:,} synthetic rows analysed in 2,000-row chunks hold {STREAM.ratio_held(2_000):g} times fewer rows at once and agree with the in-memory result (variance relative difference {c['agree']['variance_rel']:.0e}); a one-pass sum-of-squares variance fails at large offsets"}


def _image() -> dict:
    serves = {k: IMAGE.serves(p) for k, p in IMAGE.NAMED.items()}
    return {"topic": "Image-information extraction frameworks", "result": "four named rule-based pipelines judged on tuning images of two applications: " + "; ".join(f"{k.upper()} serves {v}" for k, v in serves.items()) + "; the lamp pipeline cannot be reused for corrosion spots"}


def _qa() -> dict:
    m = QA.reference_model()
    v = QA.evaluate(m, "validation")
    return {"topic": "Estimation in a Deep-QA service (local model)", "result": f"a logistic confidence model estimated on 400 synthetic candidates scores {v['brier']:.3f} (Brier) on validation against {QA.raw_baseline('validation')['brier']:.3f} for the raw retrieval score; "
            f"answering at confidence 0.8 or more covers {v['abstain']['coverage']:.2f} of candidates with precision {v['abstain']['precision']:.2f}; not the IBM Watson service"}


def _agent() -> dict:
    out = AGENT.execute(AGENT.REQUESTS["r4"], "complete")
    return {"topic": "Language-agent workflow", "result": f"a keyword router chained {len(out['steps'])} local tools for the handover note; every one of {len(out['lines'])} answer lines names its tool and source sentences; a damaged input passes the workflow's own check"}


ROWS = {"bayes_dsep": _bayes, "analogy_map": _analogy, "meta_voc": _meta, "nlg_control": _nlg, "fiction_state": _fiction, "bigdata_chunk": _stream, "image_frame": _image, "qa_estimate": _qa, "agent_flow": _agent}


def rows(P) -> list[dict]:
    return [fn() for gid, fn in ROWS.items() if P(gid)]
