"""Test suite for future_distinction_lab.py (Arc 2 stabilization-pass
Sandbox addition - CLAUDE.md's ARC 1->12 STABILIZATION PASS, Phase 5).

Covers, per that task's own requirements:
  - engine-level correctness of find_distinguishing_continuation against
    an INDEPENDENT brute-force check (never validated against itself),
  - the seeded safe-merge example genuinely has no distinguishing
    continuation within the bound,
  - the seeded unsafe-merge example genuinely has one, with the exact
    counterexample verified,
  - representative valid/invalid interaction paths via a real AppTest
    session (mirroring toc_arc1_membership_subset_contrast_tests.py's own
    technique),
  - Sandbox isolation: this tool's own instance_id never marks any Learn
    mission stage's instance_id complete, and vice versa (they live in the
    same interaction_tracking namespace as future_distinction_tester.py by
    coincidence of shared infrastructure - namespace ISOLATION here means
    two different tools' own DIFFERENT _NAMESPACE values, verified below).

Run via:

    python -m components.theory_of_computation.toc_arc2_future_distinction_lab_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import future_distinction_lab as fdl
from components.theory_of_computation import toc_memory_model as mm
from components.theory_of_computation import toc_model as m

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _brute_force_distinguishing_continuation(history_a, history_b, rule, alphabet, max_length):
    """Independent oracle: re-implements the same bounded search using
    Python's own itertools rather than m.sigma_star_by_length, so this
    never validates find_distinguishing_continuation against its own
    machinery."""
    import itertools
    for length in range(max_length + 1):
        for tup in itertools.product(alphabet, repeat=length):
            cont = "".join(tup)
            a_in = m.evaluate_rule(history_a + cont, rule)
            b_in = m.evaluate_rule(history_b + cont, rule)
            if a_in != b_in:
                return cont
    return None


# --- find_distinguishing_continuation vs. an independent brute-force oracle

_test_cases = [
    (m.Rule(m.RULE_STARTS_WITH, {"prefix": "1"}), ["0", "1"], "10", "01"),
    (m.Rule(m.RULE_STARTS_WITH, {"prefix": "1"}), ["0", "1"], "10", "11"),
    (m.Rule(m.RULE_EVEN_COUNT, {"symbol": "1"}), ["0", "1"], "11", "1"),
    (m.Rule(m.RULE_ENDS_WITH, {"suffix": "01"}), ["0", "1"], "10", "00"),
    (m.Rule(m.RULE_EXACT_COUNT, {"symbol": "a", "n": 2}), ["a", "b"], "aa", "a"),
    (m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "ab"}), ["a", "b"], "ab", "ba"),
]
for rule, alphabet, ha, hb in _test_cases:
    got = fdl.find_distinguishing_continuation(ha, hb, rule, alphabet, 4)
    oracle = _brute_force_distinguishing_continuation(ha, hb, rule, alphabet, 4)
    # Both may find DIFFERENT continuations if there are multiple candidates
    # at the same shortest length in different tie-break order, but they
    # must agree on WHETHER one exists, and any continuation each reports
    # must independently verify as a real distinguishing continuation.
    check(f"{rule.rule_type} '{ha}' vs '{hb}': found-vs-not agrees with independent oracle",
          (got is None) == (oracle is None), f"lab={got!r} oracle={oracle!r}")
    if got is not None:
        check(f"{rule.rule_type} '{ha}' vs '{hb}': the lab's own reported continuation genuinely distinguishes",
              mm.continuation_distinguishes(ha, hb, got, rule))
    if oracle is not None and got is not None:
        check(f"{rule.rule_type} '{ha}' vs '{hb}': both found continuations are the same length "
              "(both search shortest-first)", len(got) == len(oracle))


# --- The two seeded examples are genuinely what they claim to be ----------

_safe = fdl._EXAMPLE_SAFE
_safe_rule = m.build_rule_from_selection(_safe["dim_key"], **_safe["kwargs"])
_safe_alphabet = fdl._ALPHABET_OPTIONS[_safe["alphabet_label"]]
_safe_found = fdl.find_distinguishing_continuation(
    _safe["history_a"], _safe["history_b"], _safe_rule, _safe_alphabet, fdl._MAX_SEARCH_LENGTH,
)
check("seeded SAFE-MERGE example: no distinguishing continuation found within the search bound",
      _safe_found is None, f"found={_safe_found!r}")
check("seeded SAFE-MERGE example sanity: both histories independently satisfy the rule already "
      "(genuinely safe, not just unsearched)",
      m.evaluate_rule(_safe["history_a"], _safe_rule) and m.evaluate_rule(_safe["history_b"], _safe_rule))

_unsafe = fdl._EXAMPLE_UNSAFE
_unsafe_rule = m.build_rule_from_selection(_unsafe["dim_key"], **_unsafe["kwargs"])
_unsafe_alphabet = fdl._ALPHABET_OPTIONS[_unsafe["alphabet_label"]]
_unsafe_found = fdl.find_distinguishing_continuation(
    _unsafe["history_a"], _unsafe["history_b"], _unsafe_rule, _unsafe_alphabet, fdl._MAX_SEARCH_LENGTH,
)
check("seeded UNSAFE-MERGE example: a distinguishing continuation IS found",
      _unsafe_found is not None)
if _unsafe_found is not None:
    check("seeded UNSAFE-MERGE example: the found continuation is the empty string (the two "
          "histories already disagree on 'starts with 1' before any continuation is added)",
          _unsafe_found == "")


# --- AppTest interaction paths (real widget interaction, not just render) -


def _app_manual_test() -> None:
    from components.theory_of_computation import future_distinction_lab as lab
    lab.render({"instance_id": "lab_manual"})


def _app_search() -> None:
    from components.theory_of_computation import future_distinction_lab as lab
    lab.render({"instance_id": "lab_search"})


def _app_invalid_string() -> None:
    from components.theory_of_computation import future_distinction_lab as lab
    lab.render({"instance_id": "lab_invalid"})


def _run(target):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(target, default_timeout=30)
    at.run()
    return at


def _is_marked(at, instance_id: str) -> bool:
    if "toc_distinction_lab_instances" not in at.session_state:
        return False
    return bool(at.session_state["toc_distinction_lab_instances"].get(instance_id, False))


at = _run(_app_manual_test)
check("initial render raises no exception", not at.exception, str(at.exception))
if not at.exception:
    check("not complete before any interaction", not _is_marked(at, "lab_manual"))
    # Use the seeded unsafe-merge example so the rule and both histories are
    # set consistently together, exactly the way a real learner would via
    # the "Load an unsafe-merge example" button.
    at.button(key="lab_manual_load_unsafe").click()
    at.run()
    at.text_input(key="lab_manual_continuation").set_value("")
    at.run()
    at.button(key="lab_manual_test").click()
    at.run()
    check("manual test of a valid continuation raises no exception", not at.exception, str(at.exception))
    if not at.exception:
        check("interaction is marked complete after testing one continuation", _is_marked(at, "lab_manual"))
        check("a distinguishing continuation produces an error-styled block (unsafe)",
              any("distinguishes" in b.value for b in at.error))

at2 = _run(_app_search)
check("search-path render raises no exception", not at2.exception, str(at2.exception))
if not at2.exception:
    # Use the seeded safe-merge example the same way.
    at2.button(key="lab_search_load_safe").click()
    at2.run()
    at2.button(key="lab_search_search").click()
    at2.run()
    check("automatic search raises no exception", not at2.exception, str(at2.exception))
    if not at2.exception:
        check("interaction is marked complete after running the search", _is_marked(at2, "lab_search"))
        check("a safe pair (both already satisfy 'starts with 1') reports no counterexample found",
              any("No distinguishing continuation found" in b.value for b in at2.success))

at3 = _run(_app_invalid_string)
check("invalid-string render raises no exception", not at3.exception, str(at3.exception))
if not at3.exception:
    at3.text_input(key="lab_invalid_hist_a").set_value("102")  # '2' is outside {0,1}
    at3.run()
    check("an out-of-alphabet history produces a validation error, not a crash",
          any("must use only symbols" in b.value for b in at3.error), str(at3.exception))
    check("no exception is raised for invalid input (validated, not evaluated blindly)", not at3.exception)


# --- Sandbox isolation: this tool's namespace never collides with Learn's -

check("this tool's interaction_tracking namespace is its own, distinct from "
      "future_distinction_tester.py's mission-mode namespace",
      fdl._NAMESPACE != "toc_future_tester")

from components.theory_of_computation import case_file as cf
check("this module never imports case_file (Sandbox-only tool, no fixed case to attach evidence "
      "to - matching language_construction.py's own precedent)",
      "case_file" not in dir(fdl) and not hasattr(fdl, "cf"))


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
