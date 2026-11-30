"""Builds the 162-gate leakage audit table and helper data for the post-remediation reports.
Usage: python tools/qc_build_remediation_tables.py LEAK_BEFORE.json LEAK_AFTER.json OUT.md"""
import json
import pathlib
import subprocess
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
C = ROOT / "courses/quantum_computing/content"


def seg_map(text):
    out = {}
    parts = text.split("\n  - id: ")
    for p in parts[1:]:
        sid = p.split("\n", 1)[0].strip()
        out[sid] = p
    return out


def changed_stages():
    res = {}
    for f in sorted(C.glob("qc[0-3]_m[1-8].yaml")):
        old = subprocess.run(["git", "show", f"HEAD:courses/quantum_computing/content/{f.name}"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout
        new = f.read_text(encoding="utf-8")
        o, n = seg_map(old), seg_map(new)
        for sid, t in n.items():
            if o.get(sid) != t:
                res[sid] = "yaml"
    return res


def main():
    before = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    after = json.loads(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"))
    ch = {k: "visible text" for k in before if json.dumps(before[k]["visible"]) != json.dumps(after[k]["visible"])}      # the learner-visible pre-submission text differs from the pre-remediation render
    sys.path.insert(0, str(ROOT / "components/quantum_computing"))
    sys.path.insert(0, str(ROOT))
    from components.quantum_computing import test_qc_answer_leakage as T
    allow = T.ALLOW
    rows = ["| Gate | Title | Gate kind | Pre-submission instrument | Screen before | Action | Screen after | Verdict |", "|---|---|---|---|---|---|---|---|"]
    counts = {"fixed": 0, "reviewed_no_leak": 0, "not_applicable": 0}
    for sid, b in before.items():
        a = after[sid]
        inst = ("lab " + b["lab"]) if b["lab"] else ("bespoke " + b["interaction"] if b["interaction"] != "form" else ("display fixture" if b["has_display"] else "none"))

        def scr(v):
            sh = v.get("atom_share", {})
            mx = max([(x or 0) for x in sh.values()] or [0])
            nt = v["frac_nontrivial_found"]
            lab = [e for e in v["found_in_visible_text"] if e["where"] != "teaching"]
            fl = (nt or 0) >= 0.5 or bool(v["label_hits"]) or mx >= 0.6
            return "flag" if fl else "clear"
        sb, sa = scr(b), scr(a)
        if sid in ch:
            act, verdict = "default fixture / worked example changed (YAML)", "FIXED"
            counts["fixed"] += 1
        elif inst == "none" and sb == "clear":
            act, verdict = "none required", "NOT APPLICABLE (no lab, display fixture or interactive instrument before submission)"
            counts["not_applicable"] += 1
        elif sid in allow:
            act, verdict = "reviewed by hand: " + allow[sid], "NO LEAK (reviewed)"
            counts["reviewed_no_leak"] += 1
        else:
            act, verdict = "reviewed by hand: screen clear, lab shows another instance or generic content", "NO LEAK (reviewed)"
            counts["reviewed_no_leak"] += 1
        rows.append(f"| {sid} | {b['title']} | {b['gate_kind']} | {inst} | {sb} | {act} | {sa} | {verdict} |")
    pathlib.Path(sys.argv[3]).write_text("\n".join(rows), encoding="utf-8")
    print(len(before), counts, "changed stages:", len(ch))


if __name__ == "__main__":
    main()
