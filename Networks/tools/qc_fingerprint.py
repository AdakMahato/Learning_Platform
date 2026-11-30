"""Source fingerprint for browser QA: SHA-256 over (path, SHA-256) of the files that determine what the learner sees. Prints JSON; importable."""
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
PATTERNS = ["components/quantum_computing/*.py", "courses/quantum_computing/**/*", "components/visualization_registry.py", "core/*.py", "pages/*.py", "app.py", "requirements.txt",
            "labs/quantum_qiskit/*", ".streamlit/*"]


def files():
    out = []
    for pat in PATTERNS:
        out += [p for p in ROOT.glob(pat) if p.is_file() and "__pycache__" not in p.parts and not p.name.startswith("test_")]
    return sorted(set(out))


def fingerprint():
    per = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files()}
    top = hashlib.sha256("\n".join(f"{k} {v}" for k, v in sorted(per.items())).encode()).hexdigest()
    return {"fingerprint": top, "files": len(per), "per_file": per}


if __name__ == "__main__":
    fp = fingerprint()
    print(json.dumps({k: v for k, v in fp.items() if k != "per_file"}) if "--short" in sys.argv else json.dumps(fp, indent=1))
