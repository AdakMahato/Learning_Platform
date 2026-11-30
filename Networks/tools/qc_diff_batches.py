"""Compare run C screenshots with run B pixel-wise. Unchanged images inherit the run-B verdict (same pixels, so the earlier individual inspection still describes them);
changed or never-reviewed images go into new review batches under run C."""
import json
import pathlib
import sys

import numpy as np
from PIL import Image

B, C = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
per_batch = int(sys.argv[3]) if len(sys.argv) > 3 else 30
import os
rev = json.loads((B / os.environ.get("REVIEWS", "reviews.json")).read_text(encoding="utf-8"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from components.quantum_computing import qc_content  # noqa: E402

FORCE = set(os.environ.get("FORCE_STAGES", "").split(","))                             # stages edited in this remediation are always re-inspected
inherit, todo = {}, []
stats = {}
for vp in ("desktop", "tablet", "phone"):
    d = json.loads((C / vp / "render.json").read_text(encoding="utf-8"))
    n_same = n_chg = n_new = 0
    for a in range(4):
        for m in range(1, 9):
            mid = f"QC{a}-M{m}"
            titles = {s["id"]: (s["title"], s["cls"], s["interaction"].get("kind"), s["interaction"].get("lab")) for s in qc_content.load_mission(mid)["stages"]}
            for sid, r in d["missions"][mid].items():
                for f in r["capture"]["tiles"]:
                    key = f"{vp}/{f}"
                    pc, pb = C / vp / "screens" / f, B / vp / "screens" / f
                    same = False
                    if key in rev and pb.exists():
                        ia, ib = Image.open(pc).convert("L"), Image.open(pb).convert("L")
                        if ia.size == ib.size:
                            diff = np.abs(np.asarray(ia, dtype=np.int16) - np.asarray(ib, dtype=np.int16))
                            same = (diff > 24).mean() < float(os.environ.get("DIFFTOL", "0.0004")) and key.split("/")[1].split("_")[1] not in FORCE
                    if same:
                        inherit[key] = {**rev[key], "inherited_from": "run_B (pixel-identical within the stated tolerance)"}
                        n_same += 1
                    else:
                        t = titles.get(sid, ("completion screen", "-", "-", "-"))
                        todo.append((vp, f"{vp}/screens/{f}", mid, sid, t, r["check"], len(r["capture"]["tiles"]), r["capture"]["css_height"]))
                        n_chg += key in rev
                        n_new += key not in rev
    stats[vp] = {"unchanged": n_same, "changed": n_chg, "not_reviewed_in_B": n_new}
(C / "reviews_inherited.json").write_text(json.dumps(inherit, indent=1), encoding="utf-8")
out = C / "review_batches"
out.mkdir(exist_ok=True)
index = []
for vp in ("desktop", "tablet", "phone"):
    items = [t for t in todo if t[0] == vp]
    batches, cur = [], []
    for it in items:
        cur.append(it)
        if len(cur) >= per_batch and it[6] == 1 or len(cur) >= per_batch + 3:
            batches.append(cur); cur = []
    if cur:
        batches.append(cur)
    for i, b in enumerate(batches, 1):
        name = f"{vp}_batch{i:02d}"
        lines = [f"# Review batch {name}: {len(b)} images (viewport {vp}); images that changed since the previous inspected run or were never inspected", "",
                 "| # | image (relative to the run directory) | mission | stage | stage title | class | interaction kind / lab | automated DOM facts |", "|---|---|---|---|---|---|---|---|"]
        for n, it in enumerate(b, 1):
            c = it[5]
            lines.append(f"| {n} | {it[1]} | {it[2]} | {it[3]} | {it[4][0]} | {it[4][1]} | {it[4][2]} / {it[4][3]} | plots={c['plots']} offscreen_nodes={c['offscreen_nodes']} controls={c['inputs']} css_height={it[7]} |")
        (out / f"{name}.md").write_text("\n".join(lines), encoding="utf-8")
        index.append({"batch": name, "images": len(b)})
(out / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
print(json.dumps(stats), len(index), "batches", sum(x["images"] for x in index), "images to inspect")
