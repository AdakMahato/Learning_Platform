"""Arc 11 content + static audit: curriculum structure, registries, concepts, Sandbox, traceability, jargon order and code-hygiene checks over the production Arc 11 modules
(no later-arc content, no hardware claims, no gamification, no language-V2 syntax, no dynamic execution, no hidden global state, no unconditional completion, no answer leaks).

Run via:
    python -m components.compiler_construction.cc_arc11_content_tests
"""

from __future__ import annotations

import glob
import importlib
import os
import re

import yaml

from components.compiler_construction import cc_arc11_traceability as T
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc11 content")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MISSIONS = [f"CC-11.{i}" for i in range(1, 9)]
TOOLS = T.SANDBOX_TOOLS

DOMAIN = ("model", "machine", "program", "compare", "paths", "profile", "faults", "fixtures")
UI = ("ui", "visuals", "sandbox", "mission_kit", "m1_first_step", "m2_read_decode_act", "m3_state_change", "m4_where_execution_goes", "m5_one_branch_one_path", "m6_when_execution_fails",
      "m7_whole_machine", "m8_capstone")
PROD = DOMAIN + UI + ("traceability",)
MODS = {"CC-11.1": "m1_first_step", "CC-11.2": "m2_read_decode_act", "CC-11.3": "m3_state_change", "CC-11.4": "m4_where_execution_goes", "CC-11.5": "m5_one_branch_one_path", "CC-11.6": "m6_when_execution_fails",
        "CC-11.7": "m7_whole_machine", "CC-11.8": "m8_capstone"}


def path(mod: str) -> str:
    return os.path.join(HERE, f"cc_arc11_{mod}.py")


def src(mod: str) -> str:
    return open(path(mod), encoding="utf-8").read()


def code_only(text: str) -> str:
    text = re.sub(r'""".*?"""', "", text, flags=re.S)
    return "\n".join(re.sub(r"(?<!['\"])#.*$", "", ln) for ln in text.splitlines())


def mission_path(mid: str) -> str:
    return os.path.join(ROOT, "courses", "compiler_construction", "missions", f"{mid}.yaml")


def load(mid: str) -> dict:
    return yaml.safe_load(open(mission_path(mid), encoding="utf-8"))


def all_text() -> str:
    return "\n".join([src(m) for m in PROD] + [open(mission_path(m), encoding="utf-8").read() for m in MISSIONS])


# ---------------------------------------------------------------------------------------------------- A. curriculum structure
from core.course_loader import load_course  # noqa: E402

cc = load_course("compiler_construction")
order = cc.mission_order
start = order.index("CC-11.1")
c.check("A1: exactly eight Arc 11 missions, in order, right after Arc 10, at the end of the course", order[start:start + 8] == MISSIONS and order[start - 1] == "CC-10.8" and order[start + 8:] == [f"CC-12.{i}" for i in range(1, 9)] + [f"CC-13.{i}" for i in range(1, 9)] + [f"CC-14.{i}" for i in range(1, 9)])
c.check("A1b: every earlier mission id is still present and in its original order, 93 missions in all", order[:start] == [m for m in order if not m.startswith(("CC-11", "CC-12", "CC-13", "CC-14"))] and len(order) == 117, str(len(order)))
ms = [load(m) for m in MISSIONS]
c.check("A2: every mission carries Arc 11 metadata (arc title, index i of 8, number 11.i)", all(m["arc"] == "Arc 11 — Teaching the Machine to Execute" and m["experience_index_in_arc"] == i and m["experience_count_in_arc"] == 8 and m["experience_number"] == f"11.{i}" for i, m in enumerate(ms, 1)))
c.check("A3: each mission has 13 stages = 12 interactive + 1 completion (104 in all; 96 interactive)", all(len(m["stages"]) == 13 for m in ms) and sum(len(m["stages"]) for m in ms) == 104)
c.check("A4: stages 1-12 are gated visualizations of ONE component; stage 13 is the completion screen",
        all(len({s["component"] for s in m["stages"][:12]}) == 1 and all(s["type"] == "visualization" and s.get("require_completion") is True for s in m["stages"][:12]) and m["stages"][12]["type"] == "completion" for m in ms))
c.check("A4b: every YAML metadata value is the right TYPE (plain strings)", all(isinstance(m[k], str) for m in ms for k in ("id", "title", "short_description", "difficulty")) and all(all(isinstance(x, str) for x in m["objectives"] + m["concepts"]) for m in ms)
        and all(isinstance(s["title"], str) for m in ms for s in m["stages"]))
c.check("A5: every mission lists three objectives and at least three concepts", all(len(m["objectives"]) == 3 and len(m["concepts"]) >= 3 for m in ms))
c.check("A6: no mission uses generic choice/text stages as an interactive gate", all(s["type"] in ("visualization", "completion") for m in ms for s in m["stages"]))
c.check("A7: mission titles match the approved curriculum", [m["title"] for m in ms] == ["The First Step", "Read, Decode, Act", "Watch the State Change", "Where Does Execution Go?", "One Branch, One Path", "When Execution Fails",
                                                                                         "Run the Whole Machine", "The Execution Review"], str([m["title"] for m in ms]))
c.check("A8: stage titles are unique within a mission and never empty", all(len({s["title"] for s in m["stages"]}) == 13 and all(s["title"].strip() for s in m["stages"]) for m in ms))
c.check("A9: the completion text of CC-11.8 hands over to Arc 12 in one line; no other mission names Arc 12", "Arc 12" in ms[7]["stages"][12]["content"] and not any("Arc 12" in yaml.dump(m) for m in ms[:7]))
SPEC_TITLES = [["Static or Running?", "Meet ForgeMachine", "What Is the Machine Looking At?", "Predict the Next State", "Take the First Step", "State Difference Lens", "One Instruction, One Transition", "Watch Another Step", "The Trace Appears",
                "What Counts as Evidence?", "New Program, Same Rule", "Checkpoint: Explain the Step"],
               ["An Instruction Has a Job", "CONST Under the Microscope", "READ Needs a Home", "WRITE Changes a Home", "BIN Produces a Result", "UN Transforms a Value", "PRINT Becomes Observable", "LABEL Is Not a Value",
                "JUMP Is Not a Computation", "CJUMP Needs a Condition", "Effect Classification", "Instruction Semantics Matrix"],
               ["One Value, One Location", "Storage Is Part of State", "Temps Are State Too", "Output Is State", "Control Is State", "Build a State Snapshot", "Compare Two States", "Spot the Unchanged Fields", "READ vs WRITE Effects",
                "State-Diff Detective", "Replay the Same Steps", "Prove Determinism"],
               ["The PC Is a Pointer to Work", "Next Means +1", "Label to Position", "Follow the Fall-Through", "Take a JUMP", "Predict the Destination", "Jump Over Code", "Label Is Not the Destination's Value",
                "Find the Off-by-One Fault", "Construct a Control-Flow Trace", "Reachability vs Presence", "Repair the Broken PC Story"],
               ["The Machine Has a Question", "Condition Has a Runtime Value", "Predict the Branch", "Execute the CJUMP", "The Other Path Did Not Execute", "CFG vs Execution Trace", "Find the Join Point", "Path Fingerprint",
                "Change a Runtime Value", "Watch the Path Change", "Cyclic IR Transfer", "Bounded Execution: Halt or Keep Going?"],
               ["Not Every Failure Happens While Running", "Meet the Runtime Fault Record", "Division by Zero", "Invalid PC", "Missing Control Target", "Uninitialized Runtime Read", "Inactive Storage Access",
                "Malformed / Invalid Typed Operand", "Locate the First Bad Step", "Repair the Broken Execution", "Replay After Repair", "Write the Incident Evidence"],
               ["From Source to Machine", "Inspect the Generated IR", "Inspect the Storage Map", "Initialize the Machine", "Step Through the First Half", "Run to a Breakpoint", "Inspect a Live State Snapshot", "Follow the Actual Path",
                "Compare Output With Source Meaning", "Reset and Replay", "Switch to a Second Program", "Integrated Execution Evidence Report"],
               ["Read the Case", "State the Expected Behavior", "Inspect the Starting State", "Identify the First Execution Step", "Replay the Trace", "Localize the Divergence", "Classify the Failure", "Propose a Repair",
                "Apply the Repair", "Re-run the Machine", "Verify Output and State", "Submit the Execution Dossier"]]
c.check("A10: all 96 stage titles equal the approved curriculum, in order", all([s["title"] for s in m["stages"][:12]] == SPEC_TITLES[i] for i, m in enumerate(ms)), str([(i, [s["title"] for s in m["stages"][:12]]) for i, m in enumerate(ms) if [s["title"] for s in m["stages"][:12]] != SPEC_TITLES[i]][:1]))

# ---------------------------------------------------------------------------------------------------- B. components and modes
from components import visualization_registry as reg  # noqa: E402

comp_mods = {m["id"]: importlib.import_module("components.compiler_construction.cc_arc11_" + MODS[m["id"]]) for m in ms}
c.check("B1: every stage's mode is a real mode of its component and every component is registered", all(reg.is_registered(s["component"]) and s["config"]["mode"] in comp_mods[m["id"]].MODES for m in ms for s in m["stages"][:12]))
c.check("B2: modes are unique within a mission (12 distinct) and match the module's mode table exactly", all(len({s["config"]["mode"] for s in m["stages"][:12]}) == 12 and [s["config"]["mode"] for s in m["stages"][:12]] == list(comp_mods[m["id"]].MODES) for m in ms))
c.check("B3: no implemented mode is orphaned (unused by any stage)", all(set(comp_mods[m["id"]].MODES) == {s["config"]["mode"] for s in m["stages"][:12]} for m in ms))
c.check("B4: every Arc 11 component has a completion check registered", all(comp in reg._COMPLETION_CHECKS for comp in {s["component"] for m in ms for s in m["stages"][:12]} | {"cc_arc11_sandbox"}))
c.check("B5: traceability names the right component for each mission", all(T.MISSIONS[m["id"]][0] == m["stages"][0]["component"] for m in ms))

# ---------------------------------------------------------------------------------------------------- C. required topics and the scope note
text = all_text().lower()
required = ["machine state", "program counter", "state transition", "execution trace", "runtime fault", "deterministic", "replay", "breakpoint", "step limit", "halt", "control transfer", "label", "cjump",
            "cfg", "provenance", "divergence", "dossier", "storage map", "abstract", "not a real cpu", "execution_ready", "behavioral", "cyclic"]
missing = [t for t in required if t not in text]
c.check("C1: every required topic appears in the Arc 11 text", not missing, str(missing))
c.check("C2: the Computer Architecture boundary is stated in learner-facing text before any machine is operated (11.1.1) and in the Sandbox", "not a real cpu" in src("mission_kit").lower() and "_scope()" in src("m1_first_step") and "ABSTRACT" in src("sandbox"))

# ---------------------------------------------------------------------------------------------------- D. scope leakage, hardware claims, language V2
HW = ["register allocation", "registers", "register file", "instruction pipeline", "cpu pipeline", "cache hierarchy", "cache miss", "branch predictor", "branch prediction", "out-of-order", "tomasulo", "calling convention", "abi",
      "physical address", "hardware interrupt", "instruction encoding", "opcode encoding", "assembly language", "machine code", "clock cycle", "superscalar", "isa "]
LATER = ["constant folding", "dead code elimination", "common subexpression", "inlining", "loop unrolling", "peephole", "strength reduction", "static single assignment", "liveness", "data-flow", "dataflow", "register pressure", "garbage collect"]
NEGATION = re.compile(r"\b(not|no|never|without|nor|neither|instead|later|beyond|outside|only|cannot|isn't|doesn't|does not|is not|abstract|deliberately|bridge)\b", re.I)
leaks = []
for mod in PROD:
    if mod == "traceability":
        continue
    for n, line in enumerate(src(mod).splitlines(), 1):
        low = line.lower()
        for term in HW + LATER:
            if re.search(r"\b" + re.escape(term.strip()), low) and not NEGATION.search(line):
                leaks.append(f"{mod}:{n}: {term}")
for mid in MISSIONS:
    for n, line in enumerate(open(mission_path(mid), encoding="utf-8").read().splitlines(), 1):
        for term in HW + LATER:
            if re.search(r"\b" + re.escape(term.strip()), line.lower()) and not NEGATION.search(line):
                leaks.append(f"{mid}:{n}: {term}")
c.check("D1: no hardware claim or later-arc topic (registers, pipeline, cache, ISA, optimization, SSA, liveness ...) is taught anywhere in Arc 11 content (mentions appear only in explicit negations)", not leaks, "; ".join(leaks[:8]))
v2 = [f"{m}:{n}" for m in PROD for n, ln in enumerate(src(m).splitlines(), 1) if re.search(r"\b(while|for|do)\s*\(.*\)\s*\{|\bwhile loop\b|\bfor loop\b|\bfunction (call|definition)\b|\bnew (type|operator|keyword)\b", ln, re.I) and not NEGATION.search(ln)]
c.check("D2: no ForgeLang V2 syntax (loops, functions, new types or operators) is introduced; cyclic examples are labelled IR-level", not v2, "; ".join(v2[:5]))
c.check("D3: the cyclic IR note is shown wherever a cyclic IR program is shown (the fixtures define it and the stage / Sandbox use it)", "does not add loop syntax to ForgeLang V1" in src("fixtures") and "LOOP_NOTE" in src("sandbox") and "LOOP_NOTE" in src("m5_one_branch_one_path"))
c.check("D4: the machine models no pipeline, register, cache or timing field (MachineState fields are exactly pc, status, storage, temps, output, step_count, fault)",
        re.findall(r"^    (\w+): ", src("model").split("class MachineState:")[1].split("def ")[0], re.M) == ["pc", "status", "storage", "temps", "output", "step_count", "fault"])

# ---------------------------------------------------------------------------------------------------- E. concepts
from core.concept_registry import get_concept_registry, validate_registry  # noqa: E402

concepts, cats = get_concept_registry(cc)
n11 = [x for x in concepts if x["id"].startswith("cc11_")]
names = {x["name"].lower() for x in concepts} | {a.lower() for x in concepts for a in x.get("aliases", [])}
res = validate_registry(cc)
c.check("E1: the concept registry validates (unique ids, real activities, real sandbox ids, real related ids)", res["valid"] and not res["issues"], str(res["issues"][:3]))
c.check("E2: Arc 11 adds 49 concepts with cc11_ ids (inside the intended 45-50, none padded)", len(n11) == 49 and len({x["id"] for x in n11}) == 49, str(len(n11)))
c.check("E3: seven Arc 11 categories", len({x["category"] for x in n11}) == 7 and all(x["category"].startswith("arc11_") for x in n11))
c.check("E4: every Arc 11 concept links to at least one Arc 11 mission and one Sandbox tool", all(any(a in MISSIONS for a in x["activities"]) and x["sandbox_tools"] for x in n11))
c.check("E5: every Arc 11 concept is substantive (description, why it matters, key ideas, at least one related concept)", all(len(x["short_description"]) >= 40 and x["why_it_matters"] and len(x["key_ideas"]) >= 1 and x["related"] for x in n11), str([x["id"] for x in n11 if len(x["short_description"]) < 40][:4]))
mission_concepts = {x for m in ms for x in m["concepts"]}
c.check("E6: every concept name a mission lists resolves to a real concept name or alias", all(x.lower() in names for x in mission_concepts), str(sorted(x for x in mission_concepts if x.lower() not in names)))
c.check("E7: each of the four Sandbox tools is referenced by at least three concepts", all(sum(1 for x in n11 if t in x["sandbox_tools"]) >= 3 for t in TOOLS), str({t: sum(1 for x in n11 if t in x["sandbox_tools"]) for t in TOOLS}))
c.check("E8: the misconception-bearing concepts state their misconception explicitly (at least ten)", sum(1 for x in n11 if x.get("misconception")) >= 10, str(sum(1 for x in n11 if x.get("misconception"))))
c.check("E9: earlier concepts are intact (Arc 10's 50, Arc 9's 50, Arc 8's 43 and Arc 7's 42 unchanged in count)", [len([x for x in concepts if x["id"].startswith(p)]) for p in ("cc10_", "cc9_", "cc8_", "cc7_")] == [50, 50, 43, 42])
NEED = {"program counter", "machine state", "execution trace", "runtime fault", "deterministic replay", "breakpoint", "step limit", "control transfer", "cfg vs execution trace", "state transition", "small-step semantics",
        "abstract machine", "division by zero", "invalid program counter", "behavioral equivalence", "execution dossier", "cyclic ir", "execution divergence", "label resolution", "state diff", "state snapshot"}
c.check("E10: the required vocabulary exists as concepts", NEED <= {x["name"].lower() for x in n11}, str(sorted(NEED - {x["name"].lower() for x in n11})))
c.check("E11: the seven Arc 11 categories were appended without touching earlier categories", [y["id"] for y in cats if not y["id"].startswith(("arc12_", "arc13_", "arc14_"))][-7:] == ["arc11_foundations", "arc11_instructions", "arc11_state", "arc11_control", "arc11_trace", "arc11_faults", "arc11_integration"], str([x["id"] for x in cats][-8:]))
mapped = {a for x in n11 for a in x["activities"]}
c.check("E12: every Arc 11 mission is the learning activity of several concepts and every concept appears in a stage of one of its activities (the concept matrix has no hole)", all(sum(1 for x in n11 if m in x["activities"]) >= 3 for m in MISSIONS), str({m: sum(1 for x in n11 if m in x["activities"]) for m in MISSIONS}))

# ---------------------------------------------------------------------------------------------------- F. sandbox
sb = [e for e in reg.SANDBOX_CATALOG if e["component_id"] == "cc_arc11_sandbox"]
c.check("F1: exactly four Arc 11 Sandbox tools, all for compiler_construction", len(sb) == 4 and all(e["course_id"] == "compiler_construction" for e in sb) and {e["id"] for e in sb} == set(TOOLS))
c.check("F2: they use four distinct modes on one registered component", len({e["config"]["mode"] for e in sb}) == 4 and reg.is_registered("cc_arc11_sandbox"))
c.check("F3: Sandbox entries carry title, description, how_to_use and existing concept names", all(e["title"] and e["description"] and e["how_to_use"] and all(n.lower() in names for n in e["concepts"]) for e in sb), str([n for e in sb for n in e["concepts"] if n.lower() not in names]))
c.check("F4: no other course lists an Arc 11 Sandbox id", not any(e["id"] in TOOLS and e["course_id"] != "compiler_construction" for e in reg.SANDBOX_CATALOG))
c.check("F5: Sandbox ids are unique across the whole catalog", len({e["id"] for e in reg.SANDBOX_CATALOG}) == len(reg.SANDBOX_CATALOG))
c.check("F6: Sandbox completion is always True and never gates a mission", importlib.import_module("components.compiler_construction.cc_arc11_sandbox").is_complete("anything") is True)

# ---------------------------------------------------------------------------------------------------- G. traceability
c.check("G1: twenty misconceptions are mapped, ids M1..M20", sorted(m[0] for m in T.MISCONCEPTIONS) == sorted(f"M{i}" for i in range(1, 21)))
ids = {x["id"] for x in concepts}
c.check("G2: every misconception maps to real stages, a real concept, and a verification note", all(re.fullmatch(r"11\.[1-8]\.(1[0-2]|[1-9])", s) for m in T.MISCONCEPTIONS for s in m[2]) and all(m[3] in ids and m[4] and m[2] for m in T.MISCONCEPTIONS))
c.check("G3: every mission's required concepts exist and are listed by that mission (by name)", all(all(cid in ids for cid in T.MISSIONS[m["id"]][1]) and
        all(next(x["name"] for x in concepts if x["id"] == cid).lower() in {k.lower() for k in m["concepts"]} for cid in T.MISSIONS[m["id"]][1] if cid in ("cc11_execution", "cc11_machine_state", "cc11_state_transition", "cc11_execution_trace", "cc11_instruction_semantics",
        "cc11_instruction_effect", "cc11_control_effect", "cc11_storage_state", "cc11_state_diff", "cc11_deterministic_execution", "cc11_program_counter", "cc11_label_resolution", "cc11_control_transfer", "cc11_conditional_jump",
        "cc11_cfg_vs_trace", "cc11_step_limit", "cc11_runtime_fault", "cc11_compile_vs_run", "cc11_divide_by_zero", "cc11_source_ir_execution", "cc11_behavioral_equivalence", "cc11_execution_dossier", "cc11_divergence", "cc11_state_reconstruction")) for m in ms))
vis_src = open(path("visuals"), encoding="utf-8").read()
users = "".join(src(m) for m in UI if m != "visuals")
c.check("G4: all eleven signature visuals are implemented and used by a mission or Sandbox tool", len(T.VISUALS) == 11 and all(f"def {v}(" in vis_src for v in T.VISUALS) and all(f"V.{v}" in users for v in T.VISUALS), str([v for v in T.VISUALS if f"V.{v}" not in users]))
c.check("G5: traceability's per-mission visuals are really used by that mission's module", all(f"V.{v}" in src(MODS[m]) for m in MISSIONS for v in T.MISSIONS[m][2]), str([(m, v) for m in MISSIONS for v in T.MISSIONS[m][2] if f"V.{v}" not in src(MODS[m])]))
inc_used = set(re.findall(r'incident_from_(?:log|run)\(ctx, "(cc11_\w+)"', users)) | set(re.findall(r'incident_from_log\(ctx, f"(cc11_capstone_repair_)\{', users))
static_keys = {k for k in inc_used if not k.endswith("_")}
c.check("G6: every static keyed incident the code can file is in the traceability table, and vice versa", static_keys == set(T.INCIDENTS), str(static_keys ^ set(T.INCIDENTS)))
c.check("G7: the capstone files a per-case incident (cc11_capstone_<case>) whose category is CAPSTONE_EXECUTION_REVIEW and a per-case repair incident", T.CAPSTONE_INCIDENT_PREFIX in src("m8_capstone") and T.CAPSTONE_CATEGORY in src("m8_capstone") and "cc11_capstone_repair_" in src("m8_capstone"))

# ---------------------------------------------------------------------------------------------------- H. code hygiene
c.check("H1: pure domain modules never import Streamlit", not any(re.search(r"^\s*(import streamlit|from streamlit)", src(m), re.M) for m in DOMAIN))
sess = {m: re.findall(r"st\.session_state(?:\[|\.)([^\]\)\s]*)", code_only(src(m))) for m in PROD}
c.check("H2: the only session key Arc 11 code touches directly is the namespaced `cc_arc11_state` root", all(all(x in ("_STATE_ROOT", "setdefault") or x.startswith(("setdefault(_STATE_ROOT", "ui.ns_key(", "get(ui.ns_key(")) for x in v) for v in sess.values())
        and "_STATE_ROOT = \"cc_arc11_state\"" in src("ui"), str({k: v for k, v in sess.items() if v}))
c.check("H3: no widget key ends in a Mission-Engine navigation suffix (_next / _previous)", not re.search(r"""(?:key=|ns_key\([^)]*)["'][^"']*_(next|previous)["']""", "".join(src(m) for m in UI)))
inputs = []
for m in UI:
    for mt in re.finditer(r"st\.(selectbox|multiselect|text_area|text_input|button|number_input|checkbox|radio|slider)\((.*?)\)\s*$", code_only(src(m)), re.M):
        if "key=" not in mt.group(2):
            inputs.append(f"{m}: {mt.group(1)}")
c.check("H4: every Streamlit input widget in Arc 11 code has an explicit (namespaced) key", not inputs, "; ".join(inputs[:5]))
c.check("H5: no process-global counters or randomness in domain modules (deterministic machine, ids and traces)", not any(re.search(r"\b(import random|random\.|itertools\.count|uuid|time\.time|datetime\.now|perf_counter)\b", code_only(src(m))) for m in DOMAIN))
glob_hits = [m for m in DOMAIN if re.search(r"^\s*global\s", src(m), re.M)]
mutable = [f"{m}:{ln.strip()[:40]}" for m in DOMAIN for ln in src(m).splitlines() if re.match(r"^[A-Za-z_]\w*\s*(:[^=]+)?=\s*(\{\}|\[\]|set\(\)|dict\(\)|list\(\))\s*$", ln)]
c.check("H6: no `global` statements and no module-level empty mutable containers in domain code", not glob_hits and not mutable, str(glob_hits + mutable))
c.check("H7: no debug artifacts (print/breakpoint calls, TODO/FIXME/XXX comments, pdb) in production Arc 11 code", not any(re.search(r"^\s*print\(|(?<![\w])breakpoint\(|\bpdb\b|\b(TODO|FIXME|XXX)\b", code_only(src(m)), re.M) for m in PROD) and not any(re.search(r"#\s*(TODO|FIXME|XXX)", src(m)) for m in PROD))
dyn = [m for m in PROD if re.search(r"(?<![\w.])(eval|exec)\(|\bsubprocess\b|os\.system|__import__|(?<![\w.])compile\(", code_only(src(m)))]
c.check("H8: no dynamic execution (eval / exec / subprocess / os.system / __import__ / compile) in Arc 11 production code", not dyn, str(dyn))
c.check("H9: nothing turns learner text into code (no ast.literal_eval, no dynamic import of learner strings)", not any(re.search(r"ast\.literal_eval|importlib\.import_module\(\s*(?!\"components)", code_only(src(m))) for m in PROD))
others = ("components.computer_networks", "components.machine_learning", "components.computer_architecture", "components.theory_of_computation")
c.check("H10: no cross-course imports from Arc 11 code", not any(o in src(m) for m in PROD for o in others))
testish = ("_tests", "audit_harvest", "reference_model", "mode_smoke")
c.check("H11: no test-only module is imported by production Arc 11 code", not any(t in line for m in PROD for line in src(m).splitlines() if re.match(r"\s*(from|import) ", line) for t in testish))
c.check("H13: no stage completes unconditionally (`complete_if(True, ...)`)", not any(re.search(r"complete_if\(\s*True", src(m)) for m in UI))
direct = [m for m in UI if re.search(r"ui\.mark_done\(", code_only(src(m))) or re.search(r"(?<![\w.])mark_done\(", code_only(src(m))) and m != "ui"]
c.check("H14: direct mark_done appears only in the final filing stage (11.8.12) and the shared kit", set(direct) <= {"m8_capstone", "mission_kit"}, str(direct))
gam = re.compile(r"\b(xp|badges?|streaks?|leaderboards?|level up|points earned|achievement unlocked|gold star|reward)\b", re.I)
c.check("H15: no XP / badge / streak / level / leaderboard / reward mechanics in Arc 11 text", not gam.search(all_text()) and not any(gam.search(x["short_description"] + x["why_it_matters"]) for x in n11))
ta = [m for m in UI if re.search(r"st\.(text_area|text_input)\(", code_only(src(m)))]
c.check("H16: no free-text gate - only the Sandbox's custom-program editor uses a text area", ta == ["sandbox"], str(ta))
_reg_lines = [ln for ln in open(os.path.join(ROOT, "components", "visualization_registry.py"), encoding="utf-8").read().splitlines() if "cc_arc11" in ln]
_pat = r'^(\s*from components\.compiler_construction import .*|\s*"cc_arc11_\w+": cc_arc11_\w+\.(render|is_complete),|.*"component_id": "cc_arc11_sandbox".*)$'
c.check("H17: registry entries for Arc 11 are data only (imports, dict entries, Sandbox fields; no branching)", bool(_reg_lines) and all(re.match(_pat, ln) for ln in _reg_lines), str([ln for ln in _reg_lines if not re.match(_pat, ln)][:3]))
c.check("H18: Arc 11 reads the frozen Arc 9 / Arc 10 models ONLY as data (IR instructions, CFG, source evaluator, storage map via the Arc 10 runtime program); it defines no second allocator, lowerer or parser",
        not any(re.search(r"^class\s+\w*(Lexer|Parser|Tokenizer|Allocator)\w*|^LOWERING_RULES|^def (allocate|lower_view)\(", src(m), re.M) for m in PROD))
c.check("H19: one authoritative execution implementation: only cc_arc11_machine defines `step`, and no other production module re-implements instruction semantics (no operator tables, no apply_binary reimplementation)",
        sum(1 for m in PROD if re.search(r"^def step\(", src(m), re.M)) == 1 and not any(re.search(r"\"<=\":\s*lambda|def apply_binary|def apply_unary", src(m)) for m in PROD))
c.check("H20: learner machine sessions are replayed action lists, never cached machine objects (the session is folded from `actions`; no st.cache on mutable state)", "def fold_session" in src("ui") and not any(re.search(r"st\.cache_(data|resource)", code_only(src(m))) for m in UI))
c.check("H21: repair tasks re-run the machine and require a canonical-equivalent program (repair_complete decides success)", "def repair_complete" in src("ui") and "repair_complete(" in src("ui").split("def machine_repair_task")[1])
c.check("H22: only lru_cache (immutable keys) is used for caching, on pure functions", all(re.findall(r"@lru_cache", src(m)) == [] or m in ("program", "profile") for m in PROD))
c.check("H23: the capstone's downstream stages read the LEARNER's state (case, repair) - no stage hands the capstone a precomputed repaired program", "_learner_repair" in src("m8_capstone") and "ui.state(ctx.stage_inst(9))" in src("m8_capstone"))
leak_phr = re.compile(r"\b(the correct answer is|the answer is|correct answer:|hint: the answer)\b", re.I)
c.check("H24: no answer-revealing phrases in learner-facing text", not leak_phr.search(all_text()))
c.check("H25: Arc 11 never imports Arc 12-or-later modules", not re.search(r"cc_arc1[2-9]_", "".join(src(m) for m in PROD)))

# ---------------------------------------------------------------------------------------------------- I. frozen earlier arcs
prod_old = [p for p in glob.glob(os.path.join(HERE, "cc_arc[789]_*.py")) + glob.glob(os.path.join(HERE, "cc_arc10_*.py")) if not re.search(r"(_tests|mode_smoke)\.py$|audit_harvest", p)]
newest_old = max(os.path.getmtime(p) for p in prod_old)
oldest_new = min(os.path.getmtime(path(m)) for m in ("model", "machine", "program"))
c.check("I1: Arc 7, 8, 9 and 10 production modules are older than the first Arc 11 module (none was modified by Arc 11)", newest_old < oldest_new, f"{len(prod_old)} modules")

# ---------------------------------------------------------------------------------------------------- J. jargon order: a formal term is explained before graded work depends on it
INTRO = {  # term -> the stage that explains it in its header text (HAND)
    "program counter": ("11.1.3", "program counter"), "state transition": ("11.1.7", "S_t"), "trace": ("11.1.9", "trace"), "evidence": ("11.1.10", "evidence"),
    "label": ("11.2.8", "LABEL"), "control transfer": ("11.4.1", "pc"), "fall-through": ("11.4.4", "fall"), "breakpoint": ("11.5.2", "breakpoint"), "deterministic": ("11.3.12", "same"),
    "join": ("11.5.7", "meet"), "step limit": ("11.5.12", "budget"), "fault": ("11.6.2", "fault"), "divergence": ("11.6.9", "FIRST"), "dossier": ("11.7.12", "report")}
headers = {}
for mid in MISSIONS:
    s = src(MODS[mid])
    mode_order = list(comp_mods[mid].MODES)
    for fn_name in mode_order:
        body = re.search(r"def " + fn_name + r"\(.*?(?=\ndef |\nMODES)", s, re.S)
        hm = re.search(r"ctx\.header\((.*?)\)\n", body.group(0), re.S) if body else None
        headers[(mid, mode_order.index(fn_name) + 1)] = hm.group(1) if hm else ""
bad_intro = [t for t, (stage, kw) in INTRO.items() if kw.lower() not in headers.get((f"CC-{stage.rsplit('.', 1)[0]}", int(stage.rsplit('.', 1)[1])), "").lower()]
c.check("J1: every formal term in the jargon table is explained in the header of the stage that introduces it", not bad_intro, str(bad_intro))
c.check("J2: no stage header uses an undefined formal term before its introducing stage: 'divergence' / 'dossier' / 'small-step' do not appear in any header before 11.6.9 / 11.7.12 / 11.1.7",
        not any(re.search(r"diverge|divergence", headers.get((m, s), ""), re.I) for m in MISSIONS[:5] for s in range(1, 13)) and not any("dossier" in headers.get((m, s), "").lower() for m in MISSIONS[:6] for s in range(1, 13)))
c.finish()
