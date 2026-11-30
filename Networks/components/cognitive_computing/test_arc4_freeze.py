"""Arc 4 protection guard: the SHA-256 of every protected Arc 4 file must equal the value recorded in section 12 of
courses/cognitive_computing/ARC4_IMPLEMENTATION_REPORT.md.

The report is the single source of truth for the hash VALUES; this file pins only the approved PATH scope (27 files), so a row cannot be
added to or removed from the report table without this guard noticing. This file contains no hashes and is deliberately NOT in the
protected list (it cannot hash itself); the report is not hashed either. This guard enforces the manifest; it is not itself a decision
that Arc 4 is frozen - that status is recorded in the report.

Shared wiring (components/visualization_registry.py, courses/cognitive_computing/course.yaml), aster_workbench.py and test_qa_polish.py are
intentionally NOT hashed (future arcs must extend the shared files; test_arc4_registry.py checks their Arc 4 structure).

To change a protected file: give an explained reason, get approval to reopen the scope, update the hash in the report section 12 table,
and re-run the relevant tests. Never edit this test to make a failure pass."""

from __future__ import annotations

import hashlib
import pathlib
import re
import shutil

ROOT = pathlib.Path(__file__).resolve().parents[2]
REPORT = ROOT / "courses" / "cognitive_computing" / "ARC4_IMPLEMENTATION_REPORT.md"
PKG = "components/cognitive_computing/"
MISSIONS = "courses/cognitive_computing/missions/"
GUARD = PKG + "test_arc4_freeze.py"                                       # this file: never in the manifest
ROW = re.compile(r"^\| `([^`]+)` \| `([^`]*)` \|", re.M)
HEX64 = re.compile(r"[0-9a-f]{64}")

MODULES = tuple(PKG + f"cc4_{n}.py" for n in ("baseline_lab", "candidate_lab", "cascade_model", "figures", "gates", "growth_lab", "handover_lab",
                                                  "journal", "reference", "runs", "scenarios", "state", "ui"))
YAMLS = tuple(MISSIONS + f"CC4-M{i}.yaml" for i in range(1, 9))
TESTS = tuple(PKG + f"test_arc4_{n}.py" for n in ("artifact", "components", "models", "reference", "registry", "support"))
EXPECTED_PATHS = frozenset(MODULES + YAMLS + TESTS)                       # the approved 27-file scope (paths only)


def read_rows(report: pathlib.Path = REPORT) -> list[tuple[str, str]]:
    text = report.read_text(encoding="utf-8")
    marker = "## 12."
    assert marker in text, "protection-manifest section (## 12.) missing from the Arc 4 report"
    return ROW.findall(text[text.index(marker):])


def mismatches(manifest: dict[str, str], root: pathlib.Path) -> list[str]:
    bad = []
    for rel, digest in sorted(manifest.items()):
        path = root / rel
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            bad.append(rel)
    return bad


def unlisted(manifest: dict[str, str], root: pathlib.Path) -> list[str]:
    live = {p.relative_to(root).as_posix() for pat in ("cc4_*.py", "test_arc4_*.py") for p in (root / "components" / "cognitive_computing").glob(pat)}
    live |= {p.relative_to(root).as_posix() for p in (root / "courses" / "cognitive_computing" / "missions").glob("CC4-M*.yaml")}
    live.discard(GUARD)
    return sorted(live - set(manifest))


ROWS = read_rows()
MANIFEST = dict(ROWS)


def test_scope_is_exactly_the_approved_27_files():
    assert (len(MODULES), len(YAMLS), len(TESTS), len(EXPECTED_PATHS)) == (13, 8, 6, 27)
    paths = [p for p, _ in ROWS]
    assert len(paths) == len(set(paths)), f"duplicate manifest rows: {sorted({p for p in paths if paths.count(p) > 1})}"
    assert set(paths) == EXPECTED_PATHS, f"missing from the report table: {sorted(EXPECTED_PATHS - set(paths))}; unexpected in it: {sorted(set(paths) - EXPECTED_PATHS)}"
    assert len(paths) == 27


def test_every_recorded_hash_is_a_64_character_lowercase_sha256():
    bad = {p: h for p, h in ROWS if not HEX64.fullmatch(h)}
    assert not bad, f"malformed hash values: {bad}"


def test_the_guard_and_the_report_are_not_in_the_manifest_and_shared_files_are_not_hashed():
    for rel in (GUARD, "courses/cognitive_computing/ARC4_IMPLEMENTATION_REPORT.md", "components/visualization_registry.py", "courses/cognitive_computing/course.yaml",
                PKG + "aster_workbench.py", PKG + "test_qa_polish.py"):
        assert rel not in MANIFEST, rel


def test_no_unlisted_arc4_files():
    """A new cc4_* module, Arc 4 test or CC4 mission YAML must be added to the protection record, not slip in unprotected."""
    assert unlisted(MANIFEST, ROOT) == []


def test_protected_files_match_recorded_hashes():
    details = []
    for rel, digest in sorted(MANIFEST.items()):
        path = ROOT / rel
        actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "<file missing>"
        if actual != digest:
            details.append(f"{rel}: recorded {digest}, actual {actual}")
    assert not details, "Arc 4 protected files differ from the report section 12 manifest:\n" + "\n".join(details)


def _copy_fixture(dest_root: pathlib.Path) -> None:
    for rel in MANIFEST:
        dest = dest_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dest)


def test_guard_detects_a_changed_or_deleted_file(tmp_path):
    """Controlled fixture: copy the protected files, change one byte of one copy, confirm the guard flags exactly it."""
    _copy_fixture(tmp_path)
    assert mismatches(MANIFEST, tmp_path) == []
    victim = PKG + "cc4_cascade_model.py"
    with open(tmp_path / victim, "ab") as fh:
        fh.write(b"\n# tamper\n")
    assert mismatches(MANIFEST, tmp_path) == [victim]
    (tmp_path / victim).unlink()
    assert mismatches(MANIFEST, tmp_path) == [victim]                    # a deleted file is also flagged


def test_a_report_table_with_a_missing_duplicate_or_extra_row_is_rejected(tmp_path):
    """Controlled fixture on a copy of the report: the scope check must flag each kind of manifest edit."""
    base = REPORT.read_text(encoding="utf-8")
    victim_row = next(m.group(0) for m in ROW.finditer(base) if m.group(1) == PKG + "cc4_runs.py")
    cases = {"missing": base.replace(victim_row, ""), "duplicate": base.replace(victim_row, victim_row + "\n" + victim_row),
             "extra": base.replace(victim_row, victim_row + "\n| `" + PKG + "cc4_extra.py` | `" + "0" * 64 + "` |")}
    for kind, text in cases.items():
        copy = tmp_path / f"{kind}.md"
        copy.write_text(text, encoding="utf-8")
        paths = [p for p, _ in read_rows(copy)]
        assert len(paths) != len(set(paths)) or set(paths) != EXPECTED_PATHS, kind
