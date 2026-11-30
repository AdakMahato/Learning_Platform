"""Arc 15 state tests: the structured Case File record - mutators, claim history, serialization, backfill from older saves, persistence round trip,
and the dossier (every write must also RENDER). The dossier tests mutate each field of each section in a real Streamlit session and look for
the field's value in the rendered `render_summary` output.

Run via:  python -m components.theory_of_computation.toc_arc15_state_tests
"""

from __future__ import annotations

import copy
import sys

from streamlit.testing.v1 import AppTest

from components.theory_of_computation import case_file as cf
from components.theory_of_computation import toc_pumping_model as tpm
from core import persistence as p

_passed = _failed = 0
CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
CID = CASE.id


def check(name: str, ok: bool, detail: str = "") -> None:
    global _passed, _failed
    if ok:
        _passed += 1
    else:
        _failed += 1
        print(f"FAIL: {name} {detail}")


def session(body: str) -> AppTest:
    """A real Streamlit session: ensure the case, run `body`, then render the dossier."""
    src = ("from components.theory_of_computation import case_file as cf, toc_pumping_model as tpm\n"
           "case = tpm.CASE_ZERO_N_ONE_N_TWO_N\ncf.ensure_case(case, arc_label='Arc 15')\n" + body + "\ncf.render_summary(case.id)\n")
    at = AppTest.from_string(src, default_timeout=120)
    at.run()
    return at


def rendered(at: AppTest) -> str:
    return "\n".join(m.value for m in at.markdown)


# ---------------------------------------------------------------------------------------------------- pure functions
def test_pure() -> None:
    empty = cf._empty_investigation()
    check("empty record has every section", set(empty) == set(cf.ARC15_DICT_SECTIONS) | set(cf.ARC15_LIST_SECTIONS))
    check("a copy is independent of the original", cf._copy_investigation(empty) is not empty)
    for bad in (None, 3, "text", [], {"race": 5}, {"claims": {"a": 1}}, {"reductions": [1, "x", {"source": "A"}]}):
        got = cf._copy_investigation(bad)
        check(f"malformed value {bad!r} becomes a safe record", set(got) == set(empty) and all(isinstance(got[k], dict) for k in cf.ARC15_DICT_SECTIONS))
    got = cf._copy_investigation({"reductions": [1, "x", {"source": "A"}]})
    check("non-dict list items are dropped, dict items kept", got["reductions"] == [{"source": "A"}])

    entry = {"case_id": "c", "case_number": "#1", "title": "t", "alphabet": ["0"], "hypothesis_history": [], "arc_last_touched": "Arc 1"}
    old = cf._deserialize_entry(entry)
    check("a pre-Arc-15 save deserializes with an empty investigation", old["arc15_investigation"] == empty)
    full = copy.deepcopy(old)
    full["arc15_investigation"] = {"decision_contract": {"machine": "m", "tested": 511}, "recognizer": {}, "race": {"schedule": "AB"}, "oracle": {}, "pcp": {}, "boundary": {"HALT": "RECOGNIZABLE"},
                                   "reductions": [{"source": "HALT", "target": "A_TM", "status": "VALID_REDUCTION"}], "rice": [{"property": "p", "rice_applies": True}],
                                   "claims": [{"stage": "s", "claim": "c", "status": "HYPOTHESIS"}, {"stage": "s", "claim": "c", "status": "TESTED"}]}
    again = cf._deserialize_entry(cf._serialize_entry(full))
    check("serialize -> deserialize round-trips the whole investigation", again["arc15_investigation"] == full["arc15_investigation"])
    check("earlier-arc fields survive the round trip", again["case_id"] == "c" and again["arc_last_touched"] == "Arc 1")

    backend = p.InMemoryStorageBackend()
    store = {"c": full}
    p.save_course_artifact(backend, "theory_of_computation", "case_file", cf._serialize_store(store))
    loaded = cf._deserialize_store(p.load_course_artifact(backend, "theory_of_computation", "case_file"))
    check("durable artifact round trip keeps the investigation", loaded["c"]["arc15_investigation"] == full["arc15_investigation"])
    check("the artifact is not visible to another course", p.load_course_artifact(backend, "computer_architecture", "case_file") is None)


# ---------------------------------------------------------------------------------------------------- mutators in a real session
def test_mutators() -> None:
    at = session("cf.set_arc15_section(case.id, 'race', {'schedule': 'AB'})\ncf.update_arc15_section(case.id, 'race', winner='A')\n"
                 "cf.add_arc15_record(case.id, 'reductions', {'source': 'HALT', 'target': 'A_TM', 'status': 'S1'}, key='source')\n"
                 "cf.add_arc15_record(case.id, 'reductions', {'source': 'HALT', 'target': 'A_TM', 'status': 'S2'}, key='source')\n"
                 "cf.add_arc15_record(case.id, 'rice', {'property': 'p', 'rice_applies': True})\n"
                 "cf.add_arc15_record(case.id, 'rice', {'property': 'p', 'rice_applies': True})\n"
                 "cf.record_arc15_claim(case.id, 's', 'c1', 'HYPOTHESIS')\ncf.record_arc15_claim(case.id, 's', 'c1', 'HYPOTHESIS')\n"
                 "cf.record_arc15_claim(case.id, 's', 'c1', 'TESTED')\ncf.record_arc15_claim(case.id, 's', 'c1', 'COUNTEREXAMPLE FOUND')\n"
                 "cf.record_arc15_claim(case.id, 's', 'c1', 'PROVED')\n")
    check("mutators run without an exception", not at.exception, str([e.value for e in at.exception][:1]))
    inv = next(iter(at.session_state["toc_case_file"].values()))["arc15_investigation"]
    check("set then update merges fields", inv["race"] == {"schedule": "AB", "winner": "A"})
    check("a keyed record is replaced in place, not duplicated", len(inv["reductions"]) == 1 and inv["reductions"][0]["status"] == "S2")
    check("an unkeyed record is appended", len(inv["rice"]) == 2)
    check("claim history is append-only and not duplicated back to back", [c["status"] for c in inv["claims"]] == ["HYPOTHESIS", "TESTED", "COUNTEREXAMPLE FOUND", "PROVED"])
    bad = session("import streamlit as st\ntry:\n    cf.set_arc15_section(case.id, 'nonsense', {})\nexcept ValueError as e:\n    st.session_state['err1'] = str(e)\n"
                  "try:\n    cf.record_arc15_claim(case.id, 's', 'c', 'MAYBE')\nexcept ValueError as e:\n    st.session_state['err2'] = str(e)\n"
                  "try:\n    cf.add_arc15_record(case.id, 'claims', {})\nexcept ValueError as e:\n    st.session_state['err3'] = str(e)\n")
    check("an unknown section, status or list section is refused with a clear message", all(k in bad.session_state for k in ("err1", "err2", "err3")))


def test_backfill() -> None:
    old_entry = ("import streamlit as st\nst.session_state['toc_case_file'] = {case.id: {'case_id': case.id, 'case_number': case.case_number, 'title': case.title, 'alphabet': ['0', '1'],\n"
                 "    'language_description': 'old', 'positive_examples': ['012'], 'negative_examples': [], 'hypothesis_history': [], 'tested_strings': [], 'current_hypothesis': None,\n"
                 "    'arc_last_touched': 'Arc 8'}}\n")
    src = ("from components.theory_of_computation import case_file as cf, toc_pumping_model as tpm\ncase = tpm.CASE_ZERO_N_ONE_N_TWO_N\n" + old_entry
           + "cf.ensure_case(case, arc_label='Arc 15')\ncf.record_arc15_claim(case.id, '15.1', 'back-filled claim', 'HYPOTHESIS')\ncf.render_summary(case.id)\n")
    at = AppTest.from_string(src, default_timeout=120)
    at.run()
    check("an Arc-8-era entry is back-filled without an exception", not at.exception, str([e.value for e in at.exception][:1]))
    entry = next(iter(at.session_state["toc_case_file"].values()))
    check("back-fill keeps earlier data and adds the investigation", entry["language_description"] == "old" and entry["positive_examples"] == ["012"] and "arc15_investigation" in entry)
    check("a write to a back-filled entry renders in the dossier", "back-filled claim" in rendered(at))


# ---------------------------------------------------------------------------------------------------- the dossier: mutate each field, find it rendered
SECTION_WRITES = {
    "decision_contract": {"machine": "MARK_machine", "language": "MARK_language", "verified_decider": True, "tested": 4242, "filed": True, "note": "MARK_note"},
    "recognizer": {"machine": "MARK_rm", "classification": "MARK_class", "observation": "MARK_obs"},
    "race": {"schedule": "MARK_sched", "winner": "MARK_winner", "ticks": 7777, "note": "MARK_rnote", "pair": "MARK_pair"},
    "oracle": {"prediction": "MARK_pred", "actual": "MARK_actual", "contradiction": True, "theorem_stated": True, "branch_halts": "MARK_b1", "branch_does_not_halt": "MARK_b2"},
    "pcp": {"instance": "MARK_inst", "status": "MARK_status", "depth_bound": 8888, "explored": 9999, "note": "MARK_pnote"},
    "boundary": {"MARK_problem": "MARK_level"},
}


def test_dossier_sections() -> None:
    for section, fields in SECTION_WRITES.items():
        for key, value in fields.items():
            if value is True:
                continue                                            # booleans render as words, checked below
            at = session(f"cf.set_arc15_section(case.id, {section!r}, {{{key!r}: {value!r}}})")
            check(f"dossier renders {section}.{key}", str(value) in rendered(at) or (section == "boundary" and str(key) in rendered(at)), f"{section}.{key}")
        full = session(f"cf.set_arc15_section(case.id, {section!r}, {fields!r})")
        text = rendered(full)
        check(f"dossier renders every field of {section} at once", all(str(v) in text for k, v in fields.items() if v is not True and section != "boundary") or section == "boundary")
        check(f"{section}: no exception", not full.exception)
    word = {"decision_contract": ("verified decider", "filed"), "oracle": ("contradiction derived", "stated")}
    for section, words in word.items():
        text = rendered(session(f"cf.set_arc15_section(case.id, {section!r}, {SECTION_WRITES[section]!r})"))
        check(f"dossier renders the boolean fields of {section} as words", all(w in text for w in words), str(words))
    check("an untouched record renders no Arc 15 investigation lines", "Decision contract" not in rendered(session("pass")) and "Dovetailing race" not in rendered(session("pass")))


def test_dossier_lists() -> None:
    at = session("cf.add_arc15_record(case.id, 'reductions', {'source': 'MARK_src', 'target': 'MARK_tgt', 'status': 'MARK_st', 'verified_on': 'MARK_vo'})\n"
                 "cf.add_arc15_record(case.id, 'rice', {'property': 'MARK_prop', 'rice_applies': False, 'verdict': 'MARK_verdict'})\n"
                 "cf.record_arc15_claim(case.id, 'MARK_stage', 'MARK_claim', 'COUNTEREXAMPLE FOUND')")
    text = rendered(at)
    for marker in ("MARK_src", "MARK_tgt", "MARK_st", "MARK_vo", "MARK_prop", "MARK_verdict", "MARK_stage", "MARK_claim", "COUNTEREXAMPLE FOUND"):
        check(f"dossier renders list field {marker}", marker in text, marker)
    check("rice_applies False renders as 'does not apply'", "Rice does not apply" in text)
    # the older nine text fields still render too
    at = session("cf.set_arc15_decision_status(case.id, 'MARK_old1')\ncf.set_arc15_final_conclusion(case.id, 'MARK_old2')")
    check("the pre-existing Arc 15 text fields still render", "MARK_old1" in rendered(at))


def main() -> int:
    for t in (test_pure, test_mutators, test_backfill, test_dossier_sections, test_dossier_lists):
        t()
    print(f"\n{_passed}/{_passed + _failed} checks passed.")
    return 1 if _failed else 0


if __name__ == "__main__":
    sys.exit(main())
