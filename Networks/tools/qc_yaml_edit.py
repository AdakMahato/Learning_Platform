"""Small helper for the remediation: add keys to a stage's `lab_args` flow mapping in a course YAML file (text edit; keeps comments and layout)."""
import pathlib
import re
import sys

C = pathlib.Path(__file__).resolve().parents[1] / "courses/quantum_computing/content"


def set_lab_args(sid, **kw):
    f = C / (sid.split("-")[0].lower() + "_" + sid.split("-")[1].lower() + ".yaml")
    s = f.read_text(encoding="utf-8")
    i = s.index(f"- id: {sid}\n")
    m = re.compile(r"lab_args: \{([^}]*)\}").search(s, i)
    nxt = s.find("\n  - id: ", i + 5)
    assert m and (nxt == -1 or m.start() < nxt), sid
    body = m.group(1)
    for k, v in kw.items():
        item = f"{k}: {v}"
        if re.search(rf"\b{k}:", body):
            body = re.sub(rf"\b{k}: [^,]*", item, body)
        else:
            body += ", " + item
    s = s[:m.start()] + "lab_args: {" + body + "}" + s[m.end():]
    f.write_text(s, encoding="utf-8")


def replace_text(sid, old, new):
    f = C / (sid.split("-")[0].lower() + "_" + sid.split("-")[1].lower() + ".yaml")
    s = f.read_text(encoding="utf-8")
    i = s.index(f"- id: {sid}\n")
    nxt = s.find("\n  - id: ", i + 5)
    j = nxt if nxt != -1 else len(s)
    seg = s[i:j]
    assert seg.count(old) == 1, (sid, old[:40], seg.count(old))
    f.write_text(s[:i] + seg.replace(old, new) + s[j:], encoding="utf-8")
