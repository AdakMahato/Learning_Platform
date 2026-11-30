"""Arc 2 limited-freeze guard: the SHA-256 of every protected Arc 2 file must equal the value recorded in section 9 of
courses/cognitive_computing/ARC2_IMPLEMENTATION_REPORT.md.

The expected hashes live in that report (the external manifest), so this file contains no hashes and is deliberately NOT in
the protected list (it cannot hash itself). To change a protected file: give an explained reason, get approval to reopen the
freeze scope, update the hash in the report section 9 table, and re-run the relevant tests. Never edit this test to make a
failure pass."""

from __future__ import annotations

import hashlib
import pathlib
import re
import shutil

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
REPORT = ROOT / "courses" / "cognitive_computing" / "ARC2_IMPLEMENTATION_REPORT.md"
GUARD = "components/cognitive_computing/test_arc2_freeze.py"   # this file: never in the manifest
EXPECTED_COUNT = 27  # 7 engine/oracle/gate/journal/figure + 6 UI/lab + 6 tests/support + 8 YAML
ROW = re.compile(r"^\| `([^`]+)` \| `([0-9a-f]{64})` \|", re.M)
PKG = "components/cognitive_computing/"


def load_manifest(report: pathlib.Path = REPORT) -> dict[str, str]:
    text = report.read_text(encoding="utf-8")
    marker = "## 9. LIMITED FREEZE"
    assert marker in text, "freeze section missing from the Arc 2 report"
    return dict(ROW.findall(text[text.index(marker):]))


def mismatches(manifest: dict[str, str], root: pathlib.Path) -> list[str]:
    bad = []
    for rel, digest in sorted(manifest.items()):
        path = root / rel
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            bad.append(rel)
    return bad


def unlisted(manifest: dict[str, str], root: pathlib.Path) -> list[str]:
    live = {p.relative_to(root).as_posix() for pat in ("cc2_*.py", "test_arc2_*.py") for p in (root / "components" / "cognitive_computing").glob(pat)}
    live |= {p.relative_to(root).as_posix() for p in (root / "courses" / "cognitive_computing" / "missions").glob("CC2-M*.yaml")}
    live.discard(GUARD)
    return sorted(live - set(manifest))


MANIFEST = load_manifest()


def test_manifest_is_complete():
    assert len(MANIFEST) == EXPECTED_COUNT, f"expected {EXPECTED_COUNT} recorded hashes, found {len(MANIFEST)}"
    for name in ("scenarios", "hopfield_model", "boltzmann_model", "reference", "gates", "journal", "figures", "state", "ui",
                 "memory_lab", "energy_lab", "boltzmann_lab", "handover_lab"):
        assert f"{PKG}cc2_{name}.py" in MANIFEST
    for name in ("models", "reference", "artifact", "registry", "components", "support"):
        assert f"{PKG}test_arc2_{name}.py" in MANIFEST
    for i in range(1, 9):
        assert f"courses/cognitive_computing/missions/CC2-M{i}.yaml" in MANIFEST
    assert GUARD not in MANIFEST and all(len(h) == 64 for h in MANIFEST.values())


def test_no_unlisted_arc2_files():
    """A new cc2_* module, Arc 2 test or CC2 mission YAML must be added to the freeze record, not slip in unprotected."""
    assert unlisted(MANIFEST, ROOT) == []


def test_protected_files_match_recorded_hashes():
    bad = mismatches(MANIFEST, ROOT)
    assert not bad, f"Arc 2 is limited-frozen; modified or missing: {bad}"


def _copy_fixture(dest_root: pathlib.Path) -> None:
    for rel in MANIFEST:
        dest = dest_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dest)


def test_guard_detects_a_changed_or_deleted_file(tmp_path):
    """Controlled fixture: copy the protected files, change one byte of one copy, confirm the guard flags exactly it."""
    _copy_fixture(tmp_path)
    assert mismatches(MANIFEST, tmp_path) == []
    victim = PKG + "cc2_hopfield_model.py"
    with open(tmp_path / victim, "ab") as fh:
        fh.write(b"\n# tamper\n")
    assert mismatches(MANIFEST, tmp_path) == [victim]
    (tmp_path / victim).unlink()
    assert mismatches(MANIFEST, tmp_path) == [victim]  # a deleted file is also flagged


def test_guard_detects_a_changed_recorded_hash(tmp_path):
    """The same guard must fail if the report's recorded hash is edited to something that does not match the live file."""
    fake = tmp_path / "report.md"
    first = next(iter(MANIFEST))
    fake.write_text("## 9. LIMITED FREEZE\n| `%s` | `%s` |\n" % (first, "0" * 64), encoding="utf-8")
    assert mismatches(load_manifest(fake), ROOT) == [first]


def test_guard_detects_unlisted_files(tmp_path):
    """A stray cc2_ module, Arc 2 test or CC2 mission in a copied tree is reported; the guard file itself is exempt."""
    _copy_fixture(tmp_path)
    assert unlisted(MANIFEST, tmp_path) == []
    (tmp_path / PKG / "cc2_extra.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / PKG / "test_arc2_extra.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "courses/cognitive_computing/missions/CC2-M9.yaml").write_text("id: CC2-M9\n", encoding="utf-8")
    (tmp_path / GUARD).write_text("# guard\n", encoding="utf-8")
    assert unlisted(MANIFEST, tmp_path) == sorted([PKG + "cc2_extra.py", PKG + "test_arc2_extra.py", "courses/cognitive_computing/missions/CC2-M9.yaml"])


def test_missing_marker_is_rejected(tmp_path):
    fake = tmp_path / "report.md"
    fake.write_text("## 9. Something else\n", encoding="utf-8")
    with pytest.raises(AssertionError):
        load_manifest(fake)
