"""Aggregate per-image inspection verdicts from review_batches/*_result.md into reviews.json (image -> verdict, note)."""
import json
import pathlib
import re
import sys

run = pathlib.Path(sys.argv[1])
out = {}
dups = []
for f in sorted((run / "review_batches").glob("*_result.md")):
    for line in f.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|") or ".png" not in line:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        img = next((c for c in cells if c.endswith(".png") or ".png" in c), None)
        if not img:
            continue
        m = re.search(r"(?:screens/)?([\w.\-]+_t\d+\.png)", img)
        if not m:
            continue
        key = f.stem.split("_")[0] + "/" + m.group(1)
        verdict = next((c.upper() for c in cells if re.fullmatch(r"\**(PASS|DEFECT|NOT REVIEWED)\**", c.strip(), re.I)), None)
        if verdict is None:
            verdict = next((re.match(r"\**(PASS|DEFECT|NOT REVIEWED)", c, re.I).group(1).upper() for c in cells if re.match(r"\**(PASS|DEFECT|NOT REVIEWED)\b", c, re.I)), "UNPARSED")
        verdict = verdict.strip("*")
        note = cells[-1] if cells else ""
        if key in out:
            dups.append(key)
        out[key] = {"verdict": verdict, "note": note, "batch": f.stem.replace("_result", "")}
(run / "reviews.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
import collections
print(len(out), collections.Counter(v["verdict"] for v in out.values()), "dups", len(dups))
