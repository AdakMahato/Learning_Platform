"""Tests for the Case File's browser-durable persistence (added during the
Arc 1 remediation pass - see case_file.py's module docstring).

Run: python -m components.theory_of_computation.case_file_persistence_tests

Two layers are tested:
1. Pure-function round-trips (no Streamlit runtime needed): the generic
   core.persistence.save_course_artifact/load_course_artifact primitive,
   and case_file's own Rule-aware serialize/deserialize.
2. A real AppTest session forcing a durable in-memory backend (bypassing
   the real LocalStorage component's browser-only round trip, which
   cannot run headless - see core/persistence.py's own docstring) to
   verify the actual save-on-mutate / hydrate-on-first-touch wiring fires
   and round-trips correctly end to end within one session.
"""
from __future__ import annotations

import io
import sys

if sys.stdout.encoding is not None and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from core import persistence as p
from components.theory_of_computation import toc_model as m
from components.theory_of_computation import case_file as cf

_failures: list[str] = []
_total = 0


def _check(name: str, condition: bool, detail: str = "") -> None:
    global _total
    _total += 1
    print(("PASS" if condition else "FAIL"), name, detail)
    if not condition:
        _failures.append(name)


def _test_pure_functions() -> None:
    backend = p.InMemoryStorageBackend()

    # --- generic artifact primitive round trip -----------------------
    _check("load_course_artifact: nothing stored yet returns None",
           p.load_course_artifact(backend, "theory_of_computation", "case_file") is None)

    data = {"hello": "world", "n": 3}
    ok = p.save_course_artifact(backend, "theory_of_computation", "case_file", data)
    _check("save_course_artifact: reports success", ok is True)
    loaded = p.load_course_artifact(backend, "theory_of_computation", "case_file")
    _check("load_course_artifact: round-trips the exact data", loaded == data, str(loaded))

    # --- course isolation: a different course_id must not see this artifact
    other = p.load_course_artifact(backend, "computer_architecture", "case_file")
    _check("load_course_artifact: course-scoped, not visible to a different course_id", other is None)

    # --- a different artifact_key under the same course must not collide
    other_key = p.load_course_artifact(backend, "theory_of_computation", "some_other_artifact")
    _check("load_course_artifact: artifact-key-scoped, no collision with a different key", other_key is None)

    # --- malformed payloads are rejected gracefully, never raise ------
    backend.set_item(p._artifact_key_for("theory_of_computation", "case_file"), "not json")
    _check("load_course_artifact: malformed JSON returns None, does not raise",
           p.load_course_artifact(backend, "theory_of_computation", "case_file") is None)
    backend.set_item(p._artifact_key_for("theory_of_computation", "case_file"), "[]")
    _check("load_course_artifact: non-dict JSON returns None",
           p.load_course_artifact(backend, "theory_of_computation", "case_file") is None)

    # --- backward compatibility: an Arc-1-era entry (no Arc 2 fields at
    # all) must deserialize cleanly, with sensible Arc 2 defaults --------
    arc1_only_entry = {
        "case_id": "case_a", "case_number": "#001", "title": "Test Case",
        "alphabet": ["0", "1"], "language_description": None,
        "positive_examples": [], "negative_examples": [],
        "hypothesis_history": [], "current_hypothesis_index": None,
        "tested_strings": [], "arc_last_touched": "Arc 1",
        # deliberately no relevant_information/state_meanings/etc.
    }
    restored_old = cf._deserialize_entry(arc1_only_entry)
    _check("deserialize_entry: Arc-1-only payload does not raise",
           restored_old["case_id"] == "case_a")
    _check("deserialize_entry: Arc 2 fields default sensibly for an Arc-1-only payload",
           restored_old["arc2_relevant_information"] is None
           and restored_old["arc2_state_meanings"] == {}
           and restored_old["arc2_tested_histories"] == []
           and restored_old["arc2_tested_continuations"] == []
           and restored_old["arc2_memory_size_estimate"] is None)

    # --- stabilization-pass Phase 7 migration: a save made BEFORE the
    # arc{N}_ field-naming normalization (genuine old-style unprefixed
    # keys, with real data in them) must deserialize with zero data loss,
    # reading through to the new canonical keys - and re-serializing that
    # restored entry must write ONLY the canonical keys, never the old
    # ones, so the old keys are quietly retired on the very next save.
    pre_migration_entry = {
        "case_id": "case_a", "case_number": "#001", "title": "Test Case",
        "alphabet": ["0", "1"], "language_description": None,
        "positive_examples": [], "negative_examples": [],
        "hypothesis_history": [], "current_hypothesis_index": None,
        "tested_strings": [], "arc_last_touched": "Arc 5",
        # Old-style Arc 2-5 unprefixed keys, as a real pre-migration save
        # would have had them, each with genuine, checkable data.
        "relevant_information": "parity of the number of 1s seen so far",
        "state_meanings": {"EVEN": "An even number of 1s have been seen so far."},
        "tested_histories": [{"history": "1", "resulting_state": "ODD"}],
        "tested_continuations": [{"history_a": "1", "history_b": "11", "continuation": "0", "distinguished": False}],
        "memory_size_estimate": 2,
        "dfa_state_set": ["EVEN", "ODD"], "dfa_state_meanings": {}, "dfa_transition_table": [],
        "dfa_start_state": "EVEN", "dfa_accepting_states": ["EVEN"], "dfa_tests": [],
        "dfa_counterexamples": [], "dfa_definition": {"Q": ["EVEN", "ODD"], "Sigma": ["0", "1"], "q0": "EVEN", "F": ["EVEN"]},
        "nfa_state_set": [], "nfa_state_meanings": {}, "nfa_transitions": [], "nfa_epsilon_transitions": [],
        "nfa_start_state": None, "nfa_accepting_states": [], "nfa_tests": [], "nfa_counterexamples": [],
        "nfa_active_state_traces": [], "nfa_epsilon_closures": [], "nfa_definition": None,
        "regex_expression": "1*01*", "regex_tests": [], "grammar_nonterminals": ["S"], "grammar_terminals": ["0", "1"],
        "grammar_productions": [["S", ["0", "S"]]], "grammar_derivations": [], "grammar_tests": [],
        "moore_states": [], "moore_outputs": {}, "moore_transitions": [], "moore_output_trace": None,
        "mealy_states": [], "mealy_transition_outputs": [], "mealy_output_trace": None,
        "representation_notes": "a pre-migration note",
    }
    restored_pre_migration = cf._deserialize_entry(pre_migration_entry)
    _check("Phase 7 migration: old-style relevant_information reads through to the canonical key",
           restored_pre_migration["arc2_relevant_information"] == "parity of the number of 1s seen so far")
    _check("Phase 7 migration: old-style state_meanings reads through to the canonical key",
           restored_pre_migration["arc2_state_meanings"] == {"EVEN": "An even number of 1s have been seen so far."})
    _check("Phase 7 migration: old-style tested_histories/tested_continuations read through with no data loss",
           restored_pre_migration["arc2_tested_histories"] == [{"history": "1", "resulting_state": "ODD"}]
           and restored_pre_migration["arc2_tested_continuations"] == [
               {"history_a": "1", "history_b": "11", "continuation": "0", "distinguished": False}])
    _check("Phase 7 migration: old-style memory_size_estimate reads through", restored_pre_migration["arc2_memory_size_estimate"] == 2)
    _check("Phase 7 migration: old-style DFA construction (Arc 3) reads through with no data loss",
           restored_pre_migration["arc3_dfa_state_set"] == ["EVEN", "ODD"]
           and restored_pre_migration["arc3_dfa_start_state"] == "EVEN"
           and restored_pre_migration["arc3_dfa_definition"]["q0"] == "EVEN")
    _check("Phase 7 migration: old-style regex/grammar (Arc 5) reads through with no data loss",
           restored_pre_migration["arc5_regex_expression"] == "1*01*"
           and restored_pre_migration["arc5_grammar_productions"] == [["S", ["0", "S"]]]
           and restored_pre_migration["arc5_representation_notes"] == "a pre-migration note")

    reserialized = cf._serialize_entry(restored_pre_migration)
    _old_keys = ["relevant_information", "state_meanings", "tested_histories", "tested_continuations",
                 "memory_size_estimate", "dfa_state_set", "dfa_state_meanings", "dfa_transition_table",
                 "dfa_start_state", "dfa_accepting_states", "dfa_tests", "dfa_counterexamples", "dfa_definition",
                 "nfa_state_set", "nfa_state_meanings", "nfa_transitions", "nfa_epsilon_transitions",
                 "nfa_start_state", "nfa_accepting_states", "nfa_tests", "nfa_counterexamples",
                 "nfa_active_state_traces", "nfa_epsilon_closures", "nfa_definition",
                 "regex_expression", "regex_tests", "grammar_nonterminals", "grammar_terminals",
                 "grammar_productions", "grammar_derivations", "grammar_tests", "moore_states", "moore_outputs",
                 "moore_transitions", "moore_output_trace", "mealy_states", "mealy_transition_outputs",
                 "mealy_output_trace", "representation_notes"]
    _check("Phase 7 migration: re-serializing a migrated entry writes ONLY canonical keys, "
           "never the old unprefixed ones (the old keys are retired after one save)",
           not any(k in reserialized for k in _old_keys))
    _check("Phase 7 migration: re-serialized entry still carries the real data under the canonical key",
           reserialized["arc2_relevant_information"] == "parity of the number of 1s seen so far"
           and reserialized["arc5_regex_expression"] == "1*01*")

    # --- case_file's own Rule-aware serialize/deserialize -------------
    store: dict = {}
    even_1 = m.Rule(m.RULE_EVEN_COUNT, {"symbol": "1"})
    odd_0 = m.Rule(m.RULE_ODD_COUNT, {"symbol": "0"})
    store["case_a"] = {
        "case_id": "case_a", "case_number": "#001", "title": "Test Case",
        "alphabet": ["0", "1"], "language_description": None,
        "positive_examples": ["0", "11"], "negative_examples": ["1"],
        "hypothesis_history": [
            {"summary": "wrong guess", "status": cf.STATUS_COUNTEREXAMPLE_FOUND, "note": "n1", "rule": odd_0},
            {"summary": "right guess", "status": cf.STATUS_SUPPORTED, "note": "n2", "rule": even_1},
        ],
        "tested_strings": [{"string": "0", "verdict": "IN LANGUAGE"}],
        "current_hypothesis": None,
        "arc_last_touched": "Arc 1",
    }
    store["case_a"]["current_hypothesis"] = store["case_a"]["hypothesis_history"][1]

    serialized = cf._serialize_store(store)
    _check("serialize_store: produces JSON-safe data (no Rule objects)",
           all("rule" not in h for h in serialized["case_a"]["hypothesis_history"]))
    import json
    reserialized_text = json.dumps(serialized)  # must not raise
    _check("serialize_store: output is genuinely JSON-serializable", isinstance(reserialized_text, str))

    restored = cf._deserialize_store(json.loads(reserialized_text))
    _check("deserialize_store: hypothesis history length preserved",
           len(restored["case_a"]["hypothesis_history"]) == 2)
    _check("deserialize_store: Rule objects correctly reconstructed",
           restored["case_a"]["hypothesis_history"][0]["rule"] == odd_0
           and restored["case_a"]["hypothesis_history"][1]["rule"] == even_1)
    _check("deserialize_store: current_hypothesis re-linked to the correct history entry",
           restored["case_a"]["current_hypothesis"] is restored["case_a"]["hypothesis_history"][1])
    _check("deserialize_store: examples/tested_strings preserved",
           restored["case_a"]["positive_examples"] == ["0", "11"]
           and restored["case_a"]["tested_strings"] == [{"string": "0", "verdict": "IN LANGUAGE"}])


def _appest_case_id() -> None:
    """Runs inside AppTest via from_function: forces a durable in-memory
    backend, exercises the real ensure_case/add_hypothesis/_maybe_save
    wiring, then verifies (a) the artifact was actually written and
    (b) a fresh hydration pass restores it correctly."""
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.theory_of_computation import case_file as cf
    from components.theory_of_computation import toc_model as m

    set_active_course(load_course("theory_of_computation"))
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    cf.ensure_case(m.CASE_A)
    cf.add_hypothesis(m.CASE_A.id, m.Rule(m.RULE_EVEN_COUNT, {"symbol": "1"}), note="first guess")
    cf.record_example(m.CASE_A.id, "0", is_positive=True)
    cf.update_current_hypothesis_status(m.CASE_A.id, cf.STATUS_SUPPORTED, note="survived")

    raw = backend.get_item(p._artifact_key_for("theory_of_computation", "case_file"))
    st.session_state["_test_raw_after_save"] = raw is not None and "even_1" not in raw  # sanity placeholder

    # Simulate a brand new session reading from the SAME backend (a
    # returning learner in a new browser tab, same durable storage).
    st.session_state.clear()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("theory_of_computation"))
    restored_entry = cf.ensure_case(m.CASE_A)
    st.session_state["_test_restored_hypothesis_count"] = len(restored_entry["hypothesis_history"])
    st.session_state["_test_restored_status"] = restored_entry["current_hypothesis"]["status"]
    st.session_state["_test_restored_positive"] = list(restored_entry["positive_examples"])


def _appest_arc1_only_backfill() -> None:
    """A learner returns for Arc 2 with a durably-saved Arc-1-only Case
    File (no Arc 2 keys at all) - ensure_case must backfill the Arc 2
    fields in place, and Arc 2 mutators must then work normally, without
    ever touching the pre-existing Arc 1 data."""
    import json
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.theory_of_computation import case_file as cf
    from components.theory_of_computation import toc_model as m

    set_active_course(load_course("theory_of_computation"))
    backend = p.InMemoryStorageBackend()
    arc1_only_store = {
        "case_a": {
            "case_id": "case_a", "case_number": "#001", "title": "Even Ones",
            "alphabet": ["0", "1"], "language_description": "strings with an even number of 1s",
            "positive_examples": ["0", "11"], "negative_examples": ["1"],
            "hypothesis_history": [], "current_hypothesis_index": None,
            "tested_strings": [], "arc_last_touched": "Arc 1",
        }
    }
    p.save_course_artifact(backend, "theory_of_computation", "case_file", arc1_only_store)

    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    entry = cf.ensure_case(m.CASE_A, arc_label="Arc 2")
    st.session_state["_test_arc1_data_preserved"] = (
        entry["positive_examples"] == ["0", "11"] and entry["language_description"] == "strings with an even number of 1s"
    )
    st.session_state["_test_arc2_fields_backfilled"] = (
        entry["arc2_relevant_information"] is None and entry["arc2_state_meanings"] == {}
    )
    cf.set_relevant_information("case_a", "parity of the number of 1s seen so far")
    cf.set_state_meaning("case_a", "EVEN", "An even number of 1s have been seen so far.")
    entry_after = cf.get_case("case_a")
    st.session_state["_test_arc2_mutation_worked"] = (
        entry_after["arc2_relevant_information"] == "parity of the number of 1s seen so far"
        and entry_after["arc2_state_meanings"].get("EVEN") == "An even number of 1s have been seen so far."
    )
    st.session_state["_test_arc1_data_still_intact"] = entry_after["positive_examples"] == ["0", "11"]


def _test_arc2_backfill() -> None:
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_appest_arc1_only_backfill, default_timeout=30)
    at.run()
    _check("Arc2 backfill: no exception", not at.exception, str(at.exception))
    if at.exception:
        return
    _check("Arc2 backfill: Arc 1 data preserved on first touch", at.session_state["_test_arc1_data_preserved"])
    _check("Arc2 backfill: Arc 2 fields present with sensible defaults", at.session_state["_test_arc2_fields_backfilled"])
    _check("Arc2 backfill: Arc 2 mutators work on a backfilled entry", at.session_state["_test_arc2_mutation_worked"])
    _check("Arc2 backfill: Arc 1 data still intact after Arc 2 mutation", at.session_state["_test_arc1_data_still_intact"])


def _test_apptest_round_trip() -> None:
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_appest_case_id, default_timeout=30)
    at.run()
    _check("AppTest round trip: no exception", not at.exception, str(at.exception))
    if at.exception:
        return
    _check("AppTest round trip: a fresh session restores the hypothesis history (1 entry)",
           at.session_state["_test_restored_hypothesis_count"] == 1)
    _check("AppTest round trip: restored hypothesis status is SUPPORTED BY EVIDENCE",
           at.session_state["_test_restored_status"] == "SUPPORTED BY EVIDENCE")
    _check("AppTest round trip: restored positive examples include '0'",
           "0" in at.session_state["_test_restored_positive"])


def run() -> None:
    _test_pure_functions()
    _test_apptest_round_trip()
    _test_arc2_backfill()
    print()
    print(f"{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print("FAILURES:", _failures)
        sys.exit(1)


if __name__ == "__main__":
    run()
