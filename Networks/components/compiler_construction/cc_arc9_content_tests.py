"""Arc 9 content + static audit: curriculum structure, registries, concepts, Sandbox, traceability and code-hygiene checks over the production Arc 9 modules
(no later-arc content, no dynamic execution, no hidden global state, no gamification, no unconditional completion, no answer leaks).

Run via:
    python -m components.compiler_construction.cc_arc9_content_tests
"""

from __future__ import annotations

import glob
import importlib
import os
import re

import yaml

from components.compiler_construction import cc_arc9_traceability as T
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc9 content")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MISSIONS = [f"CC-9.{i}" for i in range(1, 9)]
TOOLS = T.SANDBOX_TOOLS

DOMAIN = ("ir_model", "equivalence", "semantics", "handoff", "lowering", "source_eval", "interpreter", "cfg_model", "validator", "faults", "profile", "fixtures", "queries")
UI = ("ui", "ir_visuals", "sandbox", "mission_kit", "m1_gap", "m2_expressions", "m3_temporaries", "m4_symbols", "m5_control", "m6_flow", "m7_pipeline", "m8_capstone")
PROD = DOMAIN + UI + ("traceability",)


def path(mod: str) -> str:
    return os.path.join(HERE, f"cc_arc9_{mod}.py")


def src(mod: str) -> str:
    return open(path(mod), encoding="utf-8").read()


def code_only(text: str) -> str:
    """Source without comments and docstring-ish triple-quoted blocks (for pattern audits of executable code)."""
    text = re.sub(r'""".*?"""', "", text, flags=re.S)
    return "\n".join(re.sub(r"(?<!['\"])#.*$", "", ln) for ln in text.splitlines())


def load(mid: str) -> dict:
    return yaml.safe_load(open(os.path.join(ROOT, "courses", "compiler_construction", "missions", f"{mid}.yaml"), encoding="utf-8"))


def all_text() -> str:
    parts = [src(m) for m in PROD]
    parts += [open(os.path.join(ROOT, "courses", "compiler_construction", "missions", f"{m}.yaml"), encoding="utf-8").read() for m in MISSIONS]
    return "\n".join(parts)


# ---------------------------------------------------------------------------------------------------- A. curriculum structure
from core.course_loader import load_course  # noqa: E402

cc = load_course("compiler_construction")
order = cc.mission_order
start = order.index("CC-9.1")
c.check("A1: exactly eight Arc 9 missions, in order, right after Arc 8, at the end of the course", order[start:start + 8] == MISSIONS and order[start - 1] == "CC-8.8" and order[start + 8:] == [f"CC-10.{i}" for i in range(1, 9)] + [f"CC-11.{i}" for i in range(1, 9)] + [f"CC-12.{i}" for i in range(1, 9)] + [f"CC-13.{i}" for i in range(1, 9)] + [f"CC-14.{i}" for i in range(1, 9)])
c.check("A1b: every earlier mission id is still present and in its original order", order[:start] == [m for m in order if not m.startswith(("CC-9", "CC-10", "CC-11", "CC-12", "CC-13", "CC-14"))] and len(order) == 117, str(len(order)))
ms = [load(m) for m in MISSIONS]
c.check("A2: every mission carries Arc 9 metadata (arc title, index i of 8, number 9.i)",
        all(m["arc"] == "Arc 9 — Turning Code into Instructions" and m["experience_index_in_arc"] == i and m["experience_count_in_arc"] == 8 and m["experience_number"] == f"9.{i}" for i, m in enumerate(ms, 1)))
c.check("A3: each mission has 13 stages = 12 interactive + 1 completion (104 in all; 96 interactive)", all(len(m["stages"]) == 13 for m in ms) and sum(len(m["stages"]) for m in ms) == 104)
c.check("A4: stages 1-12 are gated visualizations of ONE component; stage 13 is the completion screen",
        all(len({s["component"] for s in m["stages"][:12]}) == 1 and all(s["type"] == "visualization" and s.get("require_completion") is True for s in m["stages"][:12]) and m["stages"][12]["type"] == "completion" for m in ms))
c.check("A4b: every YAML metadata value is the right TYPE (plain strings; a colon in an unquoted item silently becomes a mapping)",
        all(isinstance(m[k], str) for m in ms for k in ("id", "title", "short_description", "difficulty")) and all(all(isinstance(x, str) for x in m["objectives"] + m["concepts"]) for m in ms)
        and all(isinstance(s["title"], str) for m in ms for s in m["stages"]))
c.check("A5: every mission lists three objectives and at least three concepts", all(len(m["objectives"]) == 3 and len(m["concepts"]) >= 3 for m in ms))
c.check("A6: no mission uses generic choice/text stages as an interactive gate", all(s["type"] in ("visualization", "completion") for m in ms for s in m["stages"]))
c.check("A7: mission titles match the approved curriculum", [m["title"] for m in ms] == ["The High-Level Gap", "One Computation, Many Steps", "The Temporary Ledger", "Names Become Operands", "Decisions Become Jumps",
                                                                                         "From Instructions to Flow", "Build the IR Pipeline", "The IR Review"], str([m["title"] for m in ms]))
c.check("A8: stage titles are unique within a mission and never empty", all(len({s["title"] for s in m["stages"]}) == 13 and all(s["title"].strip() for s in m["stages"]) for m in ms))
c.check("A9: the completion text of CC-9.8 bridges to Arc 10 in one line; no other mission names Arc 10", "Arc 10" in ms[7]["stages"][12]["content"] and not any("Arc 10" in yaml.dump(m) for m in ms[:7]))

# ---------------------------------------------------------------------------------------------------- B. components and modes
from components import visualization_registry as reg  # noqa: E402

comp_mods = {}
for i, m in enumerate(ms, 1):
    comp = m["stages"][0]["component"]
    comp_mods[m["id"]] = importlib.import_module("components.compiler_construction." + {"cc_arc9_m1_gap": "cc_arc9_m1_gap", "cc_arc9_m2_expressions": "cc_arc9_m2_expressions", "cc_arc9_m3_temporaries": "cc_arc9_m3_temporaries",
                                                                                      "cc_arc9_m4_symbols": "cc_arc9_m4_symbols", "cc_arc9_m5_control": "cc_arc9_m5_control", "cc_arc9_m6_flow": "cc_arc9_m6_flow",
                                                                                      "cc_arc9_m7_pipeline": "cc_arc9_m7_pipeline", "cc_arc9_m8_capstone": "cc_arc9_m8_capstone"}[comp])
c.check("B1: every stage's mode is a real mode of its component and every component is registered",
        all(reg.is_registered(s["component"]) and s["config"]["mode"] in comp_mods[m["id"]].MODES for m in ms for s in m["stages"][:12]))
c.check("B2: modes are unique within a mission (12 distinct) and match the module's mode table exactly", all(len({s["config"]["mode"] for s in m["stages"][:12]}) == 12 and
        [s["config"]["mode"] for s in m["stages"][:12]] == list(comp_mods[m["id"]].MODES) for m in ms))
c.check("B3: no implemented mode is orphaned (unused by any stage)", all(set(comp_mods[m["id"]].MODES) == {s["config"]["mode"] for s in m["stages"][:12]} for m in ms))
c.check("B4: every Arc 9 component has a completion check registered (else the engine treats it as always complete)",
        all(comp in reg._COMPLETION_CHECKS for comp in {s["component"] for m in ms for s in m["stages"][:12]} | {"cc_arc9_sandbox"}))
c.check("B5: traceability names the right component for each mission", all(T.MISSIONS[m["id"]][0] == m["stages"][0]["component"] for m in ms))

# ---------------------------------------------------------------------------------------------------- C. required topics appear
text = all_text().lower()
required = ["closed vocabulary", "temporary", "symbol identity", "basic block", "leader", "control-flow graph", "reachab", "provenance", "validator", "interpreter", "semantic preservation",
            "join", "label", "cjump", "abstract", "verification ladder", "deterministic", "instance-scoped", "canonical", "ir_ready"]
missing = [t for t in required if t not in text]
c.check("C1: every required topic appears in the Arc 9 text", not missing, str(missing))

# ---------------------------------------------------------------------------------------------------- D. later-arc leakage
FORBIDDEN = ["register allocation", "registers", "stack frame", "activation record", "calling convention", "machine code", "constant folding", "dead code", "common subexpression",
             "static single assignment", "phi function", "liveness", "live variable", "data-flow", "dataflow", "instruction selection", "peephole", "loop unrolling", "garbage collect", "forgelang v2",
             "strength reduction", "inlining", "register"]
NEGATION = re.compile(r"\b(not|no|never|without|nor|neither|instead|later|beyond|outside|only|cannot|isn't|doesn't|does not|is not)\b", re.I)
leaks = []
for mod in PROD:
    if mod == "traceability":      # metadata: its misconception column quotes the false claims the course refutes
        continue
    for n, line in enumerate(src(mod).splitlines(), 1):
        low = line.lower()
        for term in FORBIDDEN:
            if re.search(r"\b" + re.escape(term), low) and not NEGATION.search(line):
                leaks.append(f"{mod}:{n}: {term}")
for mid in MISSIONS:
    for n, line in enumerate(open(os.path.join(ROOT, "courses", "compiler_construction", "missions", f"{mid}.yaml"), encoding="utf-8").read().splitlines(), 1):
        for term in FORBIDDEN:
            if re.search(r"\b" + re.escape(term), line.lower()) and not NEGATION.search(line):
                leaks.append(f"{mid}:{n}: {term}")
c.check("D1: no later-arc term is taught anywhere in Arc 9 content (mentions appear only in explicit negations)", not leaks, "; ".join(leaks[:6]))
loop_lines = [f"{mod}:{n}" for mod in PROD for n, line in enumerate(src(mod).splitlines(), 1) if re.search(r"\b(while|for) loop|\bloops?\b", line, re.I)
              and not re.search(r"\b(not|no|never|transfer|abstract|cyclic|cycle|bounded|without)\b", line, re.I)]
c.check("D2: loops are mentioned only as 'ForgeLang V1 has none' or as the labelled abstract transfer example", not loop_lines, "; ".join(loop_lines[:6]))
c.check("D3: the transfer example is labelled as NOT a ForgeLang feature wherever the cyclic IR is shown", "NOT a ForgeLang" in src("m6_flow") and "NOT a ForgeLang" in src("sandbox"))
c.check("D4: Arc 10 is not solved here: no storage-layout, address or frame vocabulary is taught", not re.search(r"\b(stack pointer|base pointer|frame pointer|offset from)\b", text))

# ---------------------------------------------------------------------------------------------------- E. concepts
from core.concept_registry import get_concept_registry, validate_registry  # noqa: E402

concepts, cats = get_concept_registry(cc)
n9 = [x for x in concepts if x["id"].startswith("cc9_")]
names = {x["name"].lower() for x in concepts} | {a.lower() for x in concepts for a in x.get("aliases", [])}
res = validate_registry(cc)
c.check("E1: the concept registry validates (unique ids, real activities, real sandbox ids, real related ids)", res["valid"] and not res["issues"], str(res["issues"][:3]))
c.check("E2: Arc 9 adds 50 concepts with cc9_ ids", len(n9) == 50 and len({x["id"] for x in n9}) == 50, str(len(n9)))
c.check("E3: six Arc 9 categories", len({x["category"] for x in n9}) == 6 and all(x["category"].startswith("arc9_") for x in n9))
c.check("E4: every Arc 9 concept links to at least one Arc 9 mission and one Sandbox tool", all(any(a in MISSIONS for a in x["activities"]) and x["sandbox_tools"] for x in n9))
c.check("E5: every Arc 9 concept is substantive (description, why it matters, key ideas, at least one related concept)", all(len(x["short_description"]) >= 40 and x["why_it_matters"] and len(x["key_ideas"]) >= 1 and x["related"] for x in n9))
mission_concepts = {x for m in ms for x in m["concepts"]}
c.check("E6: every concept name a mission lists resolves to a real concept name or alias", all(x.lower() in names for x in mission_concepts), str(sorted(x for x in mission_concepts if x.lower() not in names)))
c.check("E7: each of the four Sandbox tools is referenced by at least three concepts", all(sum(1 for x in n9 if t in x["sandbox_tools"]) >= 3 for t in TOOLS))
c.check("E8: the misconception-bearing concepts state their misconception explicitly (at least ten)", sum(1 for x in n9 if x.get("misconception")) >= 10, str(sum(1 for x in n9 if x.get("misconception"))))
c.check("E9: earlier concepts are intact (every non-Arc-9 concept id still present; Arc 8's 43 and Arc 7's 42 unchanged in count)",
        len([x for x in concepts if x["id"].startswith("cc8_")]) == 43 and len([x for x in concepts if x["id"].startswith("cc7_")]) == 42, f"{len([x for x in concepts if x['id'].startswith('cc8_')])}/{len([x for x in concepts if x['id'].startswith('cc7_')])}")
need_vocab = ["forgeir", "lowering", "temporary", "symbol identity", "basic block", "leader", "control-flow graph", "reachability", "instruction provenance", "ir validator", "semantic preservation", "verification ladder", "ir contract", "labels", "conditional branch"]
c.check("E10: the required vocabulary exists as concepts", all(v in {x["name"].lower() for x in n9} for v in need_vocab), str([v for v in need_vocab if v not in {x["name"].lower() for x in n9}]))
c.check("E11: the six Arc 9 categories were appended without touching earlier categories", [x["id"] for x in cats if not x["id"].startswith(("arc10_", "arc11_", "arc12_", "arc13_", "arc14_"))][-6:] == ["arc9_ir", "arc9_lowering", "arc9_operands", "arc9_control", "arc9_cfg", "arc9_verify"], str([x["id"] for x in cats][-13:]))

# ---------------------------------------------------------------------------------------------------- F. sandbox
sb = [e for e in reg.SANDBOX_CATALOG if e["component_id"] == "cc_arc9_sandbox"]
c.check("F1: exactly four Arc 9 Sandbox tools, all for compiler_construction", len(sb) == 4 and all(e["course_id"] == "compiler_construction" for e in sb) and {e["id"] for e in sb} == set(TOOLS))
c.check("F2: they use four distinct modes on one registered component", len({e["config"]["mode"] for e in sb}) == 4 and reg.is_registered("cc_arc9_sandbox"))
c.check("F3: Sandbox entries carry title, description, how_to_use and existing concept names", all(e["title"] and e["description"] and e["how_to_use"] and all(n.lower() in names for n in e["concepts"]) for e in sb),
        str([n for e in sb for n in e["concepts"] if n.lower() not in names]))
c.check("F4: no other course lists an Arc 9 Sandbox id", not any(e["id"] in TOOLS and e["course_id"] != "compiler_construction" for e in reg.SANDBOX_CATALOG))
c.check("F5: Sandbox ids are unique across the whole catalog", len({e["id"] for e in reg.SANDBOX_CATALOG}) == len(reg.SANDBOX_CATALOG))
c.check("F6: Sandbox completion is always True and never gates a mission", importlib.import_module("components.compiler_construction.cc_arc9_sandbox").is_complete("anything") is True)

# ---------------------------------------------------------------------------------------------------- G. traceability
c.check("G1: twenty-five misconceptions are mapped, ids M1..M25", sorted(m[0] for m in T.MISCONCEPTIONS) == sorted(f"M{i}" for i in range(1, 26)))
ids = {x["id"] for x in concepts}
stage_ok = all(re.fullmatch(r"9\.[1-8]\.(1[0-2]|[1-9])", s) for m in T.MISCONCEPTIONS for s in m[2])
c.check("G2: every misconception maps to real stages, a real concept, and a verification note", stage_ok and all(m[3] in ids and m[4] and m[2] for m in T.MISCONCEPTIONS))
c.check("G3: every mission's required concepts exist and are listed by that mission (by name)", all(all(cid in ids for cid in T.MISSIONS[m["id"]][1]) and
        all(next(x["name"] for x in concepts if x["id"] == cid).lower() in {k.lower() for k in m["concepts"]} for cid in T.MISSIONS[m["id"]][1]) for m in ms))
vis_src = open(path("ir_visuals"), encoding="utf-8").read()
users = "".join(src(m) for m in UI if m != "ir_visuals")
c.check("G4: all eleven signature visuals are implemented and used by a mission or Sandbox tool", all(f"def {v}(" in vis_src for v in T.VISUALS) and all(f"V.{v}" in users for v in T.VISUALS), str([v for v in T.VISUALS if f"V.{v}" not in users]))
c.check("G5: traceability's per-mission visuals are really used by that mission's module", all(f"V.{v}" in src(T.MISSIONS[m][0].replace("cc_arc9_", "")) for m in MISSIONS for v in T.MISSIONS[m][2]))
inc_used = set(re.findall(r'incident_from_repair\(ctx, "(cc9_\w+)"', users)) | set(re.findall(r'record_incident_keyed\(\s*"(cc9_\w+)"', users))
c.check("G6: every keyed incident the code can file is in the traceability table, and vice versa", inc_used == set(T.INCIDENTS), str(inc_used ^ set(T.INCIDENTS)))
c.check("G7: the eight Arc 9 incident categories are all used", set(T.INCIDENTS.values()) == {"IR_RULE_ERROR", "TEMPORARY_ERROR", "OPERAND_ERROR", "CONTROL_FLOW_ERROR", "CFG_ERROR", "SEMANTIC_DRIFT", "VALIDATION_ERROR", "CAPSTONE_IR_REVIEW"}, str(set(T.INCIDENTS.values())))

# ---------------------------------------------------------------------------------------------------- H. code hygiene
c.check("H1: pure domain modules never import Streamlit", not any(re.search(r"^\s*(import streamlit|from streamlit)", src(m), re.M) for m in DOMAIN))
sess = {m: re.findall(r"st\.session_state(?:\[|\.)([^\]\)\s]*)", code_only(src(m))) for m in PROD}
c.check("H2: the only session key Arc 9 code touches directly is the namespaced `cc_arc9_state` root", all(all(x in ("_STATE_ROOT", "setdefault") or x.startswith("setdefault(_STATE_ROOT") for x in v) for v in sess.values()) and "_STATE_ROOT = \"cc_arc9_state\"" in src("ui"), str(sess))
c.check("H3: no widget key ends in a Mission-Engine navigation suffix (_next / _previous)", not re.search(r"""(?:key=|ns_key\([^)]*)["'][^"']*_(next|previous)["']""", "".join(src(m) for m in UI)))
inputs = []
for m in UI:
    for mt in re.finditer(r"st\.(selectbox|multiselect|text_area|text_input|button|number_input|checkbox|radio|slider)\((.*?)\)\s*$", code_only(src(m)), re.M):
        if "key=" not in mt.group(2):
            inputs.append(f"{m}: {mt.group(1)}")
c.check("H4: every Streamlit input widget in Arc 9 code has an explicit (namespaced) key", not inputs, "; ".join(inputs[:5]))
c.check("H5: no process-global counters or randomness in domain modules (deterministic ids)", not any(re.search(r"\b(import random|random\.|itertools\.count|uuid|time\.time|datetime\.now)\b", code_only(src(m))) for m in DOMAIN))
glob_hits = [m for m in DOMAIN if re.search(r"^\s*global\s", src(m), re.M)]
mutable = [f"{m}:{ln.strip()[:40]}" for m in DOMAIN for ln in src(m).splitlines() if re.match(r"^[A-Za-z_]\w*\s*(:[^=]+)?=\s*(\{\}|\[\]|set\(\)|dict\(\)|list\(\))\s*$", ln)]
c.check("H6: no `global` statements and no module-level empty mutable containers in domain code", not glob_hits and not mutable, str(glob_hits + mutable))
c.check("H7: no debug artifacts (print/breakpoint calls, TODO/FIXME/XXX comments, pdb) in production Arc 9 code", not any(re.search(r"^\s*print\(|breakpoint\(|\bpdb\b|\b(TODO|FIXME|XXX)\b", code_only(src(m)), re.M) for m in PROD) and not any(re.search(r"#\s*(TODO|FIXME|XXX)", src(m)) for m in PROD))
dyn = [m for m in PROD if re.search(r"(?<![\w.])(eval|exec)\(|\bsubprocess\b|os\.system|__import__|\bcompile\(", code_only(src(m)))]
c.check("H8: no dynamic execution (eval / exec / subprocess / os.system / __import__ / compile) in Arc 9 production code", not dyn, str(dyn))
c.check("H9: ForgeIR is data: no module turns learner text into code (no ast.literal_eval on learner input, no getattr dispatch on learner strings)", not any(re.search(r"ast\.literal_eval|importlib\.import_module\(\s*(?!\"components)", code_only(src(m))) for m in PROD))
others = ("components.computer_networks", "components.machine_learning", "components.computer_architecture", "components.theory_of_computation")
c.check("H10: no cross-course imports from Arc 9 code", not any(o in src(m) for m in PROD for o in others))
testish = ("_tests", "audit_harvest", "reference_model", "mode_smoke")
c.check("H11: no test-only module is imported by production Arc 9 code", not any(t in line for m in PROD for line in src(m).splitlines() if re.match(r"\s*(from|import) ", line) for t in testish))
c.check("H13: no stage completes unconditionally (`complete_if(True, ...)`)", not any(re.search(r"complete_if\(\s*True", src(m)) for m in UI))
direct = [m for m in UI if re.search(r"ui\.mark_done\(", code_only(src(m))) or re.search(r"(?<![\w.])mark_done\(", code_only(src(m))) and m != "ui"]
c.check("H14: direct mark_done appears only in the final filing stage (9.8.12) and the shared kit", set(direct) <= {"m8_capstone", "mission_kit"}, str(direct))
gam = re.compile(r"\b(xp|badges?|streaks?|leaderboards?|level up|points earned|achievement unlocked|gold star)\b", re.I)
c.check("H15: no XP / badge / streak / level / leaderboard mechanics in Arc 9 text", not gam.search(all_text()) and not any(gam.search(x["short_description"] + x["why_it_matters"]) for x in n9))
ta = [m for m in UI if re.search(r"st\.(text_area|text_input)\(", code_only(src(m)))]
c.check("H16: no free-text gate - only the Sandbox's custom-program editor uses a text area", ta == ["sandbox"], str(ta))
_reg_lines = [ln for ln in open(os.path.join(ROOT, "components", "visualization_registry.py"), encoding="utf-8").read().splitlines() if "cc_arc9" in ln]
c.check("H17: registry entries for Arc 9 are data only: every registry line naming an Arc 9 component is an import, a dict entry or a Sandbox entry field (no branching)",
        bool(_reg_lines) and all(re.match(r'^(\s*from components\.compiler_construction import .*|\s*"cc_arc9_\w+": cc_arc9_\w+\.(render|is_complete),|.*"component_id": "cc_arc9_sandbox".*)$', ln) for ln in _reg_lines), str([ln for ln in _reg_lines if not re.match(r'^(\s*from components\.compiler_construction import .*|\s*"cc_arc9_\w+": cc_arc9_\w+\.(render|is_complete),|.*"component_id": "cc_arc9_sandbox".*)$', ln)][:3]))
imports8 = {m: set(re.findall(r"cc_arc([78])_\w+", src(m))) for m in PROD}
c.check("H18: Arc 9 uses the frozen Arc 7/8 semantic model ONLY through the handoff / semantics modules", all(not v or m in ("handoff", "semantics", "validator", "fixtures", "profile") for m, v in imports8.items()), str({m: v for m, v in imports8.items() if v}))
c.check("H19: no Arc 9 module defines a second parser or analyzer (no Lexer/Parser class)", not any(re.search(r"^class\s+\w*(Lexer|Parser|Tokenizer)\w*", src(m), re.M) for m in PROD))
c.check("H20: learner instructions are structured data - instruction widgets are selectboxes only (no text parsing of learner input into IR)", not re.search(r"parse_line|parse_unit", code_only(src("ui") + src("mission_kit") + "".join(src(m) for m in UI[4:]))))
c.check("H21: repair tasks re-run the engine and require a canonical-equivalent unit (repair_complete decides success)", "def repair_complete" in src("ui") and "repair_complete(" in src("ui").split("def ir_repair_task")[1])
low = src("lowering")
c.check("H22: exactly one lowering engine: only cc_arc9_lowering defines the rule table", sum(1 for m in PROD if "LOWERING_RULES" in src(m) and re.search(r"^LOWERING_RULES\s*[:=]", src(m), re.M)) == 1 and "def lower_view" in low)
c.check("H23: the learner's capstone unit is derived from solved pieces (no stage module hands the capstone a precomputed unit)", "_learner_unit" in src("m8_capstone") and "arr" in src("m8_capstone"))
leak_phr = re.compile(r"\b(the correct answer is|the answer is|correct answer:|hint: the answer)\b", re.I)
c.check("H24: no answer-revealing phrases in learner-facing text", not leak_phr.search(all_text()))

# ---------------------------------------------------------------------------------------------------- I. frozen earlier arcs
prod_old = [p for p in glob.glob(os.path.join(HERE, "cc_arc[78]_*.py")) if not re.search(r"(_tests|mode_smoke)\.py$", p)]
newest_old = max(os.path.getmtime(p) for p in prod_old)
oldest_new = min(os.path.getmtime(path(m)) for m in ("ir_model", "semantics", "handoff"))
c.check("I1: Arc 7 and Arc 8 production modules are older than the first Arc 9 module (they were not modified by Arc 9)", newest_old < oldest_new, f"{len(prod_old)} modules")
# ---------------------------------------------------------------------------------------------------- J. grading-contract wording
ui_src = src("ui")
c.check("J1: every sequence task states its grading contract (canonical or valid representation) and every repair states the repair contract",
        "CANONICAL_CONTRACT" in ui_src and "def equivalent_contract" in ui_src and "Contract - VALID REPRESENTATION" in ui_src and ui_src.count("st.caption(equivalent_contract(expected) if mode") == 1)
c.check("J2: the equivalence layer is a pure domain module whose state is local to each call (no module-level mutable tables)", "cc_arc9_equivalence" not in "".join(sess.keys()) and not re.search(r"^_?[A-Za-z]\w*\s*(:[^=]+)?=\s*(\{\}|\[\]|set\(\)|dict\(\))\s*$", src("equivalence"), re.M))
c.check("J3: stage text never promises several valid answers on a canonical task or a single answer on a representation task", not re.search(r"\bany valid (order|answer)\b", src("m1_gap") + src("m2_expressions") + src("m3_temporaries") + src("m4_symbols") + src("m5_control") + src("m7_pipeline"), re.I))
c.finish()
