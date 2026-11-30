"""Arc 1 limited-freeze guard: the SHA-256 of every protected Arc 1 file must equal the value recorded in section 10 of
courses/cognitive_computing/ARC1_IMPLEMENTATION_REPORT.md.

The expected hashes live in that report (the external manifest), so this file contains no hashes and is deliberately NOT in
the protected list (it cannot hash itself). To change a protected file: give an explained reason, get approval to reopen the
freeze scope, update the hash in the report section 10 table, and re-run the relevant tests. Never edit this test to make a
failure pass."""

from __future__ import annotations

import hashlib
import pathlib
import re
import shutil

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
REPORT = ROOT / "courses" / "cognitive_computing" / "ARC1_IMPLEMENTATION_REPORT.md"
EXPECTED_COUNT = 26  # 5 core + 6 UI + 8 YAML + concepts.py + 5 tests + cc1_testkit.py
ROW = re.compile(r"^\| `([^`]+)` \| `([0-9a-f]{64})` \|", re.M)


def load_manifest(report: pathlib.Path = REPORT) -> dict[str, str]:
    text = report.read_text(encoding="utf-8")
    marker = "## 10. LIMITED FREEZE"
    assert marker in text, "freeze section missing from the Arc 1 report"
    return dict(ROW.findall(text[text.index(marker):]))


def mismatches(manifest: dict[str, str], root: pathlib.Path) -> list[str]:
    bad = []
    for rel, digest in sorted(manifest.items()):
        path = root / rel
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            bad.append(rel)
    return bad


MANIFEST = load_manifest()


def test_manifest_is_complete():
    assert len(MANIFEST) == EXPECTED_COUNT, f"expected {EXPECTED_COUNT} recorded hashes, found {len(MANIFEST)}"
    pkg = "components/cognitive_computing/"
    for name in ("cc1_ffn_model", "cc1_ffn_reference", "cc1_ffn_gates", "cc1_ffn_card", "cc1_ffn_figures", "cc1_ffn_state",
                 "cc1_ui", "cc1_neuron_lab", "cc1_network_lab", "cc1_xor_lab", "cc1_handover_lab", "cc1_testkit"):
        assert pkg + name + ".py" in MANIFEST
    for i in range(1, 9):
        assert f"courses/cognitive_computing/missions/CC1-M{i}.yaml" in MANIFEST
    assert "courses/cognitive_computing/concepts.py" in MANIFEST
    for name in ("models", "reference", "artifact", "registry", "components"):
        assert f"{pkg}test_arc1_{name}.py" in MANIFEST


def test_no_unlisted_arc1_files():
    """A new cc1_* module or CC1 mission YAML must be added to the freeze record, not slip in unprotected."""
    live = {p.relative_to(ROOT).as_posix() for p in (ROOT / "components" / "cognitive_computing").glob("cc1_*.py")}
    live |= {p.relative_to(ROOT).as_posix() for p in (ROOT / "courses" / "cognitive_computing" / "missions").glob("CC1-M*.yaml")}
    assert live <= set(MANIFEST), f"unprotected Arc 1 files: {sorted(live - set(MANIFEST))}"


def test_protected_files_match_recorded_hashes():
    bad = mismatches(MANIFEST, ROOT)
    assert not bad, f"Arc 1 is limited-frozen; modified or missing: {bad}"


def test_guard_detects_a_changed_file(tmp_path):
    """Controlled fixture: copy the protected files, change one byte of one copy, confirm the guard flags exactly it."""
    for rel in MANIFEST:
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dest)
    assert mismatches(MANIFEST, tmp_path) == []
    victim = "components/cognitive_computing/cc1_ffn_model.py"
    with open(tmp_path / victim, "ab") as fh:
        fh.write(b"\n# tamper\n")
    assert mismatches(MANIFEST, tmp_path) == [victim]
    (tmp_path / victim).unlink()
    assert mismatches(MANIFEST, tmp_path) == [victim]  # a deleted file is also flagged


def test_guard_detects_a_changed_recorded_hash(tmp_path):
    """The same guard must fail if the report's recorded hash is edited to something that does not match the live file."""
    fake = tmp_path / "report.md"
    first = next(iter(MANIFEST))
    fake.write_text("## 10. LIMITED FREEZE\n| `%s` | `%s` |\n" % (first, "0" * 64), encoding="utf-8")
    assert mismatches(load_manifest(fake), ROOT) == [first]
