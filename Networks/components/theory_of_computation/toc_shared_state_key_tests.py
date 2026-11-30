"""Permanent course-wide regression guard (remediation P3): the final
audit found the ToC course's cross-stage shared `st.session_state` keys
(e.g. `arc16_168_shared`, `arc15_diag_shared`) were all pairwise
distinct, but no automated test protected that invariant going forward.
A future mission that reuses an existing `_SHARED_KEY` string by
copy-paste accident would silently corrupt two missions' cross-stage
state into one dict - this test catches that class of defect.

What qualifies as a TRACKED shared key: any string literal, anywhere in
a ToC component file, matching the naming convention every existing
cross-stage shared key already follows - `<identifier>_shared` (e.g.
`arc16_168_shared`, `arc15_diag_shared`, `toc148_shared`) - whether it
is stored in a named `_SHARED_KEY` constant first or passed directly to
`st.session_state.setdefault(...)` inline (both real, current patterns
in this codebase). A string that merely contains the substring "shared"
without matching this exact suffix convention is NOT tracked, so this
stays a real regression guard rather than a brittle grep.

Run via:
    python -m components.theory_of_computation.toc_shared_state_key_tests
"""

from __future__ import annotations

import ast
import io
import re
import sys
from pathlib import Path

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


_COMPONENTS_DIR = Path(__file__).parent


_SHARED_KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_]*_shared$")


def _find_shared_key_literals() -> dict[str, list[str]]:
    """Return {key_value: [file names containing that literal shared-key
    string]}, found via real AST parsing (every string constant in the
    module), not a naive text grep - so a key embedded in an f-string
    expression or a comment is correctly excluded."""
    found: dict[str, list[str]] = {}
    for path in sorted(_COMPONENTS_DIR.glob("*.py")):
        if path.name == Path(__file__).name:
            continue  # this file's own baseline/expected-key literals are not real usages
        if "test" in path.name.lower():
            continue  # test files legitimately reference another module's real key to
                       # verify its state (e.g. reading arc16_167_shared to check a gate) -
                       # that is not the accidental-collision failure mode this test guards
                       # against, which is two MISSION component files defining the same key
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError:
            continue
        seen_in_file: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if _SHARED_KEY_PATTERN.match(node.value):
                    seen_in_file.add(node.value)
        for key in seen_in_file:
            found.setdefault(key, []).append(path.name)
    return found


_ASSIGNMENTS = _find_shared_key_literals()

check("at least one tracked *_shared key literal was found (the scan itself works)",
      len(_ASSIGNMENTS) > 0, str(_ASSIGNMENTS))

_duplicates = {key: files for key, files in _ASSIGNMENTS.items() if len(files) > 1}
check("no two different files assign the SAME shared-state key string (would silently merge two missions' state)",
      len(_duplicates) == 0, str(_duplicates))

# Known-good baseline from the final audit - if this list grows, that's fine
# (new missions adding new keys); if any of these disappear or collide, that's
# a real regression worth investigating.
# (Arc 15 was rebuilt: its old keys `arc15_capstone_shared` and `arc15_diag_shared` were retired with the old mission modules and replaced by
# `toc151_shared` and `toc153_shared`, the cross-stage keys of the new missions 15.1 and 15.3.)
_EXPECTED_BASELINE = {
    "toc151_shared", "toc153_shared", "arc16_161_shared", "arc16_164_shared",
    "arc16_167_shared", "arc16_168_shared", "toc148_shared",
}
_missing = _EXPECTED_BASELINE - set(_ASSIGNMENTS)
check(f"all {len(_EXPECTED_BASELINE)} previously-known shared keys are still present (none silently renamed away)",
      len(_missing) == 0, str(_missing))


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
