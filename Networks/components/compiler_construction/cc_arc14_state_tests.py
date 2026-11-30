"""Arc 14 STATE tests: the persistent `backend_contract` and `compiler_release_manifest` in the Compiler Forge project, and the session state of the stages.

  * the documented defaults, idempotent setters, a case's RESOLVED status that never moves backwards, the readiness flags;
  * a verified translation is stored only for a build the real equivalence check accepts; its FRESHNESS (CURRENT / STALE / UNVERIFIED) is recomputed by rebuilding it - the stored flag alone never makes the
    backend "ready";
  * only compact, durable facts are persisted (no trace, no machine state, no draft listing); everything survives a JSON round trip;
  * the session root `cc_arc14_state` and the `_a14_` widget keys are per instance.

Run via:
    python -m components.compiler_construction.cc_arc14_state_tests
"""

from __future__ import annotations

import io
import json
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

_total = 0
_failures: list[str] = []


def _check(name: str, condition: bool, detail: str = "") -> None:
    global _total
    _total += 1
    if not condition:
        _failures.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _app() -> None:
    import json
    import streamlit as st
    from components.compiler_construction import cc_arc14_codegen as CG
    from components.compiler_construction import cc_arc14_fixtures as FX
    from components.compiler_construction import cc_arc14_mission_kit as mk
    from components.compiler_construction import cc_arc14_ui as ui
    from components.compiler_construction import cc_forge_state as forge

    r: dict = {}
    d = forge._default_project()
    r["defaults"] = (d["backend_contract"], d["compiler_release_manifest"])
    proj = forge.ensure_project()
    bc, rm = proj["backend_contract"], proj["compiler_release_manifest"]
    r["fresh"] = (bc["status"], bc["backend_ready"], rm["status"], rm["release_candidate"], forge.is_backend_ready(), forge.is_release_candidate())
    # idempotence
    forge.add_backend_principle("P1", "a"); forge.add_backend_principle("P1", "b")
    forge.record_rescue_case("CASE-A", "EVIDENCE-GATHERED"); forge.record_rescue_case("CASE-A", "RESOLVED", "Instruction selection", "fix", "fp1", "5 of 5"); forge.record_rescue_case("CASE-A", "OPEN")
    forge.add_incident_trail_entry("CASE-A", "t", "b", "r", "g"); forge.add_incident_trail_entry("CASE-A", "t2", "b2", "r2", "g2")
    r["idem"] = (len(bc["principles"]), bc["principles"][0]["text"], bc["rescue_cases"]["CASE-A"]["status"], bc["rescue_cases"]["CASE-A"]["verification_fp"], len(rm["incident_trail"]), rm["incident_trail"][0]["title"])
    # a verified translation is stored only for an equivalent build
    prog = FX.program_of("a14_calc")
    r["stored_bad"] = mk.record_translation("bad", prog, CG.BackendPolicy(defects=(CG.D_SWAP_NONCOMMUTATIVE,)))
    r["n_after_bad"] = len(bc["verified_translations"])
    r["stored_good"] = mk.record_translation("good", prog, CG.DEFAULT_POLICY)
    r["stored_again"] = mk.record_translation("good", prog, CG.DEFAULT_POLICY)
    r["n_after_good"] = len(bc["verified_translations"])
    r["fresh_after_good"] = ui.last_translation_freshness(bc)
    # readiness needs a CURRENT verification, not just the stored flag
    forge.set_backend_status("backend_ready")
    r["ready_current"] = (forge.is_backend_ready(), ui.backend_ready(bc))
    saved_fp = bc["verified_target_fingerprint"]
    bc["verified_target_fingerprint"] = "tampered"
    r["fresh_tampered"] = ui.last_translation_freshness(bc)
    r["ready_tampered"] = (forge.is_backend_ready(), ui.backend_ready(bc))
    bc["verified_target_fingerprint"] = saved_fp
    stored = bc["verified_translations"][0]
    lines = list(stored["lines"])
    src = stored["source"]
    stored["source"] = src.replace("int a = 7;", "int a = 8;")
    r["fresh_edited_program"] = ui.last_translation_freshness(bc)
    stored["source"] = src
    r["fresh_restored"] = ui.last_translation_freshness(bc)
    bc["last_verified_translation"] = None
    r["fresh_none"] = ui.last_translation_freshness(bc)
    bc["last_verified_translation"] = {"id": "ghost", "status": "EQUIVALENT"}
    r["fresh_missing"] = ui.last_translation_freshness(bc)
    # compactness and a JSON round trip
    forge.set_release_manifest({"source": "a", "target": "b"}, [{"n": 1, "name": "x", "ok": True}], True)
    blob = json.dumps(forge.ensure_project(), sort_keys=True)
    r["json_ok"] = json.loads(blob) == json.loads(json.dumps(json.loads(blob), sort_keys=True))
    def keys_of(x):
        if isinstance(x, dict):
            for k, v in x.items():
                yield k
                yield from keys_of(v)
        elif isinstance(x, list):
            for v in x:
                yield from keys_of(v)
    r["no_traces"] = not ({"events", "trace", "actions", "regs", "mem", "output", "machine_state", "items"} & set(keys_of(bc)))
    r["size_small"] = len(json.dumps(bc)) < 6000
    # the session root and widget keys are per instance
    ui.state("CC-14.1_0")["x"] = 1
    ui.state("CC-14.1_1")["x"] = 2
    r["root"] = (sorted(st.session_state["cc_arc14_state"]), ui.ns_key("CC-14.1_0", "a", "b"))
    forge.set_release_status("release_candidate")
    r["release"] = (forge.is_release_candidate(), forge.ensure_project()["compiler_release_manifest"]["status"])
    forge.set_release_status("not started")
    r["release_off"] = forge.is_release_candidate()
    # the status panel reads the project
    r["panel"] = "\n".join(ui.backend_status_lines())
    st.session_state["_t"] = r


def main() -> None:
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_app, default_timeout=240)
    at.run()
    _check("the state script ran without exception", not at.exception, str([e.message for e in at.exception]))
    if at.exception:
        return
    r = at.session_state["_t"]
    bcd, rmd = r["defaults"]
    _check("S1: the documented defaults of the backend contract (versions unset, no policy, no translations, no rescue cases, not ready) and of the release manifest (no fingerprints, no criteria, no trail, not a candidate)",
           bcd["status"] == "not started" and bcd["backend_ready"] is False and bcd["target_version"] is None and bcd["policy"] is None and bcd["verified_translations"] == [] and bcd["rescue_cases"] == {} and bcd["capstone_dossier"] is None
           and rmd["status"] == "not started" and rmd["release_candidate"] is False and rmd["fingerprints"] == {} and rmd["criteria"] == [] and rmd["incident_trail"] == [], str(r["defaults"])[:200])
    _check("S2: a fresh project is neither 'backend ready' nor a release candidate", r["fresh"] == ("not started", False, "not started", False, False, False), str(r["fresh"]))
    _check("S3: setters are idempotent by id (a principle added twice is stored once with its first text; an incident-trail entry once per case) and a case's RESOLVED status never moves backwards", r["idem"] == (1, "a", "RESOLVED", "fp1", 1, "t"), str(r["idem"]))
    _check("S4: a translation whose build is NOT equivalent to the IR is never stored", r["stored_bad"] is False and r["n_after_bad"] == 0)
    _check("S5: an equivalent translation is stored once (idempotent by id) and is then CURRENT", r["stored_good"] is True and r["stored_again"] is True and r["n_after_good"] == 1 and r["fresh_after_good"] == "CURRENT", str((r["n_after_good"], r["fresh_after_good"])))
    _check("S6: the backend is READY only while the verification is CURRENT: the stored flag alone says ready, the recomputed check agrees; a tampered fingerprint makes the verification STALE and the backend no longer ready, even though the stored flag is still set",
           r["ready_current"] == (True, True) and r["fresh_tampered"] == "STALE" and r["ready_tampered"] == (True, False), str((r["ready_current"], r["fresh_tampered"], r["ready_tampered"])))
    _check("S7: editing the stored program makes the verification STALE (the translation is rebuilt from what is stored and no longer matches); restoring it makes it CURRENT again", r["fresh_edited_program"] == "STALE" and r["fresh_restored"] == "CURRENT", str((r["fresh_edited_program"], r["fresh_restored"])))
    _check("S8: with no verified translation the freshness is UNVERIFIED, and a reference to a translation that is not on file is STALE (never silently ready)", r["fresh_none"] == "UNVERIFIED" and r["fresh_missing"] == "STALE", str((r["fresh_none"], r["fresh_missing"])))
    _check("S9: the whole project survives a JSON round trip, holds no trace, no machine state and no action list, and the backend contract stays small", r["json_ok"] and r["no_traces"] and r["size_small"], str((r["json_ok"], r["no_traces"], r["size_small"])))
    _check("S10: session state lives under ONE root `cc_arc14_state`, keyed by instance, and widget keys carry the `_a14_` infix", r["root"] == (["CC-14.1_0", "CC-14.1_1"], "CC-14.1_0_a14_a_b"), str(r["root"]))
    _check("S11: the release manifest becomes a candidate only through its own setter, and can be switched off again", r["release"] == (True, "release_candidate") and r["release_off"] is False, str((r["release"], r["release_off"])))
    _check("S12: the Forge status panel is read from the project: it names the target, the policy, the number of verified translations and their freshness, and the count of the SIX capstone cases resolved (practice incidents are not counted)",
           "Verified translations on file: 1" in r["panel"] and "ForgeCPU-1" in r["panel"] and "Rescue cases resolved: 1 of 6" in r["panel"], r["panel"][:400])

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


main()
