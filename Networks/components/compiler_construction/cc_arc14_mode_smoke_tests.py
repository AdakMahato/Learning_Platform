"""Arc 14 MODE SMOKE: every one of the 96 interactive stages (and the capstone for each of the six cases) renders from a FRESH session with the REAL task functions (no stubs) without an exception, shows a
header and at least one learner control, and answers nothing by itself: no task is solved and no stage is complete after a bare render. An unknown mode is reported, never raised. A capstone stage that judges
earlier work (verify, file) renders a clear 'do this first' message when that work is missing.

Run via:
    python -m components.compiler_construction.cc_arc14_mode_smoke_tests
"""

from __future__ import annotations

import importlib

from streamlit.testing.v1 import AppTest

from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc14 mode smoke")
MODS = {1: "cc_arc14_m1_meet_forgecpu", 2: "cc_arc14_m2_translate_small_things", 3: "cc_arc14_m3_give_every_value_a_home", 4: "cc_arc14_m4_turn_paths_into_jumps", 5: "cc_arc14_m5_survive_register_pressure",
        6: "cc_arc14_m6_catch_the_miscompiler", 7: "cc_arc14_m7_assemble_the_whole_pipeline", 8: "cc_arc14_m8_compiler_rescue_operation"}
CASES = ("CASE-A", "CASE-B", "CASE-C", "CASE-D", "CASE-E", "CASE-F")


def _app() -> None:
    import importlib as _il
    import streamlit as st
    mod = _il.import_module("components.compiler_construction." + st.session_state["_mod"])
    mod.render({"mode": st.session_state["_mode"], "instance_id": st.session_state["_inst"]})
    st.session_state["_done"] = mod.is_complete(st.session_state["_inst"])


def render(m: int, k: int, mode: str, case: str | None = None):
    at = AppTest.from_function(_app, default_timeout=120)
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = MODS[m], mode, f"CC-14.{m}_{k - 1}"
    if case is not None:
        at.session_state["cc_arc14_state"] = {"CC-14.8_cases": {"active": case}}
    at.run()
    return at


bad, empty, done = [], [], []
n = 0
for m in range(1, 9):
    modes = list(importlib.import_module("components.compiler_construction." + MODS[m]).MODES)
    for k, mode in enumerate(modes, 1):
        for case in (CASES if m == 8 else (None,)):
            n += 1
            at = render(m, k, mode, case)
            if at.exception:
                bad.append((m, k, mode, case, [e.message[:120] for e in at.exception]))
                continue
            if not (at.markdown and (at.selectbox or at.button or at.multiselect or at.dataframe)):
                empty.append((m, k, mode, case))
            if at.session_state["_done"]:
                done.append((m, k, mode, case))
c.check(f"S1: all {n} renders (96 stages, the capstone once per case) completed without an exception from a fresh session with the real task functions", not bad, str(bad[:3]))
c.check("S2: every render shows a header and at least one learner control or table", not empty, str(empty[:3]))
c.check("S3: nothing completes itself: after a bare render no stage is complete (completion follows verified work, never rendering)", not done, str(done[:3]))

at = AppTest.from_function(_app, default_timeout=60)
at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = MODS[1], "no_such_mode", "CC-14.1_0"
at.run()
c.check("S4: an unknown mode shows an error message and raises nothing", not at.exception and any("Unknown" in e.value for e in at.error), str([e.value for e in at.error]))

# a capstone stage that judges earlier work, with that work missing
for k, mode in ((11, "verify_and_regress"), (12, "file_the_incident")):
    at = render(8, k, mode, "CASE-A")
    c.check(f"S5-{k}: capstone stage 14.8.{k} with no repair on file renders a clear instruction (no exception, nothing judged, not complete)", not at.exception and any("first" in i.value for i in at.info) and not at.session_state["_done"], str([i.value for i in at.info]))

# the capstone shows the six neutral cases and their statuses
at = render(8, 1, "open_the_incident", "CASE-C")
tbl = at.dataframe[0].value
c.check("S6: the capstone's case table lists the six cases A-F with their neutral titles and the status OPEN for each fresh case", list(tbl["Case"]) == list("ABCDEF") and set(tbl["Status"]) == {"OPEN"} and list(tbl["Title"]) == ["The Calculated Result", "The Two Paths", "The Crowded Block", "The Stored Value", "The Long Chain", "The Final Build"], str(tbl)[:300])
c.check("S7: the active case selector offers all six cases and starts on the stored one", [o for o in at.selectbox(key="CC-14.8_0_a14_active").options] == [f"{l} - {t}" for l, t in zip("ABCDEF", ["The Calculated Result", "The Two Paths", "The Crowded Block", "The Stored Value", "The Long Chain", "The Final Build"])]
        and at.selectbox(key="CC-14.8_0_a14_active").value.startswith("C - "), "")

c.finish()
