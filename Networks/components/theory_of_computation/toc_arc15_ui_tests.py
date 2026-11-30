"""Arc 15 UI suite: runs every Streamlit-level and structural suite for the rebuilt Arc 15 in one command and totals the results.

The earlier version of this file asserted the OLD Arc 15 missions' content (different titles and stage modes) and could not survive the rebuild; it is
replaced by this aggregator over the new suites:

    toc_arc15_content_tests         YAML against the specification, registries, concepts, traceability, safety and isolation
    toc_arc15_answer_key_tests      answer position / length / wording leaks and classify-table patterns
    toc_arc15_visual_tests          the eleven visuals against independently recomputed data
    toc_arc15_state_tests           Case File record, claim history, back-fill, persistence round trip, dossier rendering
    toc_arc15_sandbox_tests         the ten Sandbox tools
    toc_arc15_interaction_tests     the anti-passivity audit and a fresh-render sweep of all 93 stages
    toc_arc15_protection_tests      Arc 1-14 / Arc 16 files unchanged, bridge intact, other courses unaffected
    toc_arc15_flow_tests            every one of the 93 stages solved through AppTest the way a learner would

(The engine, reference and mutation suites - toc_arc15_engine_tests, toc_arc15_mutation_tests, and the older toc_arc15_model_tests - are model-level
and are run separately.)

Run via:  python -m components.theory_of_computation.toc_arc15_ui_tests
"""

from __future__ import annotations

import contextlib
import importlib
import io
import re
import sys
import time

SUITES = ["toc_arc15_content_tests", "toc_arc15_answer_key_tests", "toc_arc15_visual_tests", "toc_arc15_state_tests", "toc_arc15_sandbox_tests", "toc_arc15_interaction_tests",
          "toc_arc15_protection_tests", "toc_arc15_flow_tests"]


def main() -> int:
    total = failed = 0
    for name in SUITES:
        t0 = time.time()
        buf = io.StringIO()
        mod = importlib.import_module(f"components.theory_of_computation.{name}")
        try:
            with contextlib.redirect_stdout(buf):
                code = mod.main()
        except Exception as exc:          # a crash inside a suite is a failure, and must not hide the other suites
            print(f"{name}: CRASHED - {type(exc).__name__}: {exc}")
            failed += 1
            continue
        out = buf.getvalue()
        m = re.search(r"(\d+)/(\d+) checks passed", out)
        passed, count = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
        total += count
        failed += count - passed
        for line in out.splitlines():
            if line.startswith("FAIL"):
                print(line)
        print(f"{name}: {passed}/{count} checks passed ({time.time() - t0:.0f}s)")
        if code and passed == count:
            failed += 1
    print(f"\n{total - failed}/{total} checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
