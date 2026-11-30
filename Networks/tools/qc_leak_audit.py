"""Answer-leakage audit for all assessed gates (pre-submission state).

Renders every Batch 1 mission with Streamlit's AppTest in its initial state (no answer entered, no button pressed), collects the learner-visible text of each
gate stage (teaching markdown, lab outputs, display items, captions, metrics, tables) and screens it against the gate's own answer key:
  * numeric atoms (every number in the gate key, including composite parts): flagged when the same value appears in the visible text as a decimal,
    a fraction a/b, sqrt(n) or sqrt(n)/m (trivial atoms 0, +-1, 2 are ignored unless the key has nothing else);
  * choice keys / classification / order / multiselect / rubric: flagged when a key option's full label appears in the visible text.
The screen is a *heuristic*; every flagged stage and every stage with a lab is then reviewed by hand (the manual verdict table is produced from this output).
Usage: python tools/qc_leak_audit.py OUT.json
"""
import json
import math
import pathlib
import re
import sys

from streamlit.testing.v1 import AppTest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from components.quantum_computing import qc_content  # noqa: E402

NUM = re.compile(r"(?<![\w.])(-?\d+(?:\.\d+)?)(?![\w.]*\()")
FRAC = re.compile(r"(-?\d+)\s*/\s*(\d+)")
SQRT = re.compile(r"sqrt\(\s*(\d+(?:\.\d+)?)\s*\)(?:\s*/\s*(\d+))?")
TRIVIAL = {0.0, 1.0, -1.0, 2.0}


def atoms(g):
    out = []
    kind = g["kind"]
    if kind == "composite":
        for p in g["parts"].values():
            out += atoms(p)
    elif kind == "numeric":
        out += [float(v) for v in g["key"].values()]
    return out


def labels_of(g, stage):
    """Key option labels for non-numeric gates (strings that would give the answer away if stated verbatim)."""
    kind, out = g["kind"], []
    blocks = {b["name"]: b for b in stage["interaction"].get("blocks", [])} if stage["interaction"].get("blocks") else {}
    cards = stage["interaction"].get("cards", {})

    def one(gg, blk):
        k = gg["kind"]
        if k == "choice" and blk:
            out.append(blk["options"][gg["key"]])
        elif k == "classify" and blk:
            out.extend(f"{blk['items'][i]} -> {blk['categories'][c]}" for i, c in gg["key"].items())
        elif k == "multiselect" and blk:
            out.extend(blk["options"][o] for o in gg["correct"])
        elif k == "order":
            out.append(" -> ".join((blk or {}).get("cards", cards).get(c, c) for c in gg["key"]) if (blk or cards) else "")
    if kind == "composite":
        for n, p in g["parts"].items():
            one(p, blocks.get(n))
    else:
        one(g, next(iter(blocks.values()), None))
    return [x for x in out if x]


def numbers_in(text):
    vals = set()
    t = text.replace("−", "-")
    for m in SQRT.finditer(t):
        v = math.sqrt(float(m.group(1)))
        vals.add(round(v / (float(m.group(2)) if m.group(2) else 1), 9))
        vals.add(round(-v / (float(m.group(2)) if m.group(2) else 1), 9))
    for m in FRAC.finditer(t):
        if float(m.group(2)):
            vals.add(round(float(m.group(1)) / float(m.group(2)), 9))
    for m in NUM.finditer(t):
        vals.add(round(float(m.group(1)), 9))
    return vals


def has(vals, a):
    return any(abs(v - a) <= max(2e-3 * abs(a), 6e-4) for v in vals)


def collect(block):
    """(kind, text) for the learner-visible static elements of one stage block, in order."""
    out = []
    for c in block.children.values():
        t = type(c).__name__
        if t in ("Markdown", "Caption", "Success", "Info", "Warning", "Error", "Subheader"):
            out.append((t, c.value))
        elif t == "Metric":
            out.append((t, f"{c.label} {c.value}"))
        elif t in ("Table", "Dataframe"):
            try:
                out.append((t, c.value.to_string()))
            except Exception:
                pass
        elif t == "Selectbox":
            out.append(("Select", str(c.value)))
        elif t == "Block":
            out += collect(c)
    return out


def audit_missions(mids, verbose=False):
    res = {}
    if True:
        for mid in mids:
            data = qc_content.load_mission(mid)
            code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('{mid}')"
            at = AppTest.from_string(code, default_timeout=180).run()
            assert not at.exception, mid
            blocks = [b for b in at.main.children.values() if type(b).__name__ == "Block"]
            assert len(blocks) == len(data["stages"]), (mid, len(blocks))
            for st_, blk in zip(data["stages"], blocks):
                if "gate" not in st_:
                    continue
                items = collect(blk)
                teaching_idx = next((i for i, (t, _) in enumerate(items) if t == "Markdown"), None)
                note_idx = next((i for i, (t, x) in enumerate(items) if t == "Caption" and x.startswith("The lab above is for exploring")), None)
                seg = []
                for i, (t, x) in enumerate(items):
                    if t == "Subheader" or (t == "Caption" and ("Assessed gate" in x)):
                        continue
                    where = "teaching" if i == teaching_idx else ("lab" if (note_idx is not None and i < note_idx) else "display_or_gate")
                    seg.append({"where": where, "type": t, "text": x})
                g = st_["gate"]
                at_ = atoms(g)
                nontriv = [x for x in at_ if x not in TRIVIAL]
                found = []
                for e in seg:
                    vals = numbers_in(e["text"])
                    hit = [x for x in (nontriv or at_) if has(vals, x)]
                    if hit:
                        found.append({"where": e["where"], "type": e["type"], "atoms_found": sorted(set(hit)), "snippet": e["text"][:160]})
                # stricter per-source screen: share of ALL atoms (trivial ones included) present in the lab / display text, and in the teaching text, separately
                share = {}
                for src in ("teaching", "lab", "display_or_gate"):
                    vals = set()
                    for e in seg:
                        if e["where"] == src:
                            vals |= numbers_in(e["text"])
                    share[src] = (sum(has(vals, x) for x in at_) / len(at_)) if at_ else None
                lab = [l for l in labels_of(g, st_) if len(l) > 6]
                text_all = " ".join(e["text"] for e in seg)
                label_hits = [l for l in lab if l.lower() in text_all.lower()]
                it = st_["interaction"]
                res[st_["id"]] = {"mission": mid, "title": st_["title"], "gate_kind": g["kind"], "interaction": it.get("kind"), "lab": it.get("lab"),
                                  "has_display": bool(it.get("display")), "numeric_atoms": at_, "nontrivial_atoms": nontriv,
                                  "found_in_visible_text": found, "label_hits": label_hits, "atom_share": share,
                                  "frac_nontrivial_found": (len({x for f in found for x in f["atoms_found"]}) / len(nontriv)) if nontriv else None,
                                  "visible": seg}
            if verbose:
                print(mid, "ok", flush=True)
    return res


def main():
    res = audit_missions([f"QC{a}-M{m}" for a in range(4) for m in range(1, 9)], verbose=True)
    pathlib.Path(sys.argv[1]).write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    flagged = [k for k, v in res.items() if (v["frac_nontrivial_found"] or 0) >= 0.5 or v["label_hits"] or max((x or 0) for x in v["atom_share"].values()) >= 0.6]
    print(len(res), "gates;", len(flagged), "flagged by heuristics:", flagged)


if __name__ == "__main__":
    main()
