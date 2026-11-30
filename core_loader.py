"""
Core Engine & Subject Registry for the Unified Engineering Learning Platform.
Dynamically loads and caches the 5 specialized computer science disciplines:
1. Database Management Systems (DBMS)
2. Artificial Intelligence (AI)
3. Software Engineering (SE)
4. Cloud Computing (Cloud)
5. Object-Oriented Programming in C++ (OOP)
"""

import os
import sys
import importlib.util
from typing import Dict, List, Any, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SUBJECT_REGISTRY = {
    "dbms": {
        "id": "dbms",
        "folder": "dbms_story_lab",
        "name": "Database Management Systems",
        "category": "Core",
        "short_name": "DBMS",
        "icon": "🗄️",
        "color": "#10B981",
        "badge": "Data Architecture & Storage",
        "gradient": "linear-gradient(135deg, #064E3B 0%, #059669 50%, #10B981 100%)",
        "border_color": "rgba(16, 185, 129, 0.35)",
        "tagline": "Master relational calculus, SQL optimization, normalization surgery, ACID concurrency, and internal storage structures like B+ Trees.",
        "tags": ["Relational Algebra", "SQL Plans", "ACID", "2PL & WAL", "B+ Trees", "Normalization", "Storage Engines"],
        "hero_stat": "12 Forensic Cases • 48 In-Depth Modules"
    },
    "ai": {
        "id": "ai",
        "folder": "ai_story_lab",
        "name": "Artificial Intelligence",
        "category": "Core",
        "short_name": "AI",
        "icon": "🧠",
        "color": "#8B5CF6",
        "badge": "Cognitive Systems & Search",
        "gradient": "linear-gradient(135deg, #4C1D95 0%, #6D28D9 50%, #8B5CF6 100%)",
        "border_color": "rgba(139, 92, 246, 0.35)",
        "tagline": "Explore goal-oriented agents, heuristic A* state-space search, adversarial Minimax, CSP solvers, Bayesian networks, and reinforcement learning.",
        "tags": ["A* & Heuristics", "Minimax & Alpha-Beta", "CSPs", "Propositional Logic", "Bayesian Inference", "Q-Learning"],
        "hero_stat": "25 Forensic Cases • 100 In-Depth Modules"
    },
    "se": {
        "id": "se",
        "folder": "se_story_lab",
        "name": "Software Engineering",
        "category": "Core",
        "short_name": "SE",
        "icon": "💻",
        "color": "#6366F1",
        "badge": "SDLC, Architecture & Testing",
        "gradient": "linear-gradient(135deg, #312E81 0%, #4338CA 50%, #6366F1 100%)",
        "border_color": "rgba(99, 102, 241, 0.35)",
        "tagline": "Investigate real architectural breakdowns, agile lifecycle evolutions, IEEE SRS requirements, UML topologies, SOLID patterns, and automated test suites.",
        "tags": ["Waterfall & Scrum", "IEEE SRS & QFD", "Process DFDs", "UML Topologies", "Cohesion & Coupling", "Forensics"],
        "hero_stat": "16 Forensic Cases • 64 In-Depth Modules"
    },
    "cloud": {
        "id": "cloud",
        "folder": "cloud_story_lab",
        "name": "Cloud Computing",
        "category": "Elective",
        "short_name": "Cloud",
        "icon": "☁️",
        "color": "#38BDF8",
        "badge": "Distributed Systems & Infra",
        "gradient": "linear-gradient(135deg, #0C4A6E 0%, #0369A1 50%, #38BDF8 100%)",
        "border_color": "rgba(56, 189, 248, 0.35)",
        "tagline": "Engineer hyperscale cloud topologies, contrast AWS primitives (SQS, S3, EC2), dissect hypervisors, orchestrate MapReduce, and design green FinOps architectures.",
        "tags": ["AWS SQS/S3/EC2", "Type-1/2 Hypervisors", "SDN & VPCs", "Hadoop & MapReduce", "NoSQL Ring", "FinOps & PUE"],
        "hero_stat": "16 Forensic Cases • 64 In-Depth Modules"
    },
    "oop": {
        "id": "oop",
        "folder": "oop_story_lab",
        "name": "Object-Oriented Programming (C++)",
        "category": "Core",
        "short_name": "C++ OOP",
        "icon": "⚡",
        "color": "#F59E0B",
        "badge": "Memory Layout & System Design",
        "gradient": "linear-gradient(135deg, #78350F 0%, #B45309 50%, #F59E0B 100%)",
        "border_color": "rgba(245, 158, 11, 0.35)",
        "tagline": "Master low-level memory layouts, pointers, VTable dispatch mechanisms, virtual destructors, RAII, move semantics, and enterprise design patterns.",
        "tags": ["Stack & Heap Layout", "Pointers & References", "Virtual Dispatch", "Polymorphism", "Templates", "Design Patterns"],
        "hero_stat": "29 Forensic Cases • 116 In-Depth Modules"
    },
    "dsa": {
        "id": "dsa",
        "folder": "dsa_story_lab",
        "name": "Data Structures & Algorithms",
        "category": "Core · Placement Prerequisite",
        "short_name": "DSA",
        "icon": "🧩",
        "color": "#06B6D4",
        "badge": "LeetCode • Code360 • CS Theory",
        "gradient": "linear-gradient(135deg, #164E63 0%, #0891B2 50%, #06B6D4 100%)",
        "border_color": "rgba(6, 182, 212, 0.38)",
        "tagline": "Crack A-Z algorithmic interviews with an interactive dual Python 3 + C++17 Online Judge paired with asymptotic proofs, Master Theorem, DP recurrences, and graph invariants.",
        "tags": ["Dual Python+C++ Judge", "Arrays/Sliding Window", "Trees & Graphs", "Dynamic Programming", "Asymptotic Proofs", "Tries & Bitmask"],
        "hero_stat": "19 Forensic Cases • 76 Modules • 38 Judges"
    },
    "sd": {
        "id": "sd",
        "folder": "sd_story_lab",
        "name": "System Design (HLD & LLD)",
        "category": "Placement Prerequisite",
        "short_name": "Sys Design",
        "icon": "🏛️",
        "color": "#EC4899",
        "badge": "HLD Architecture • Machine Coding",
        "gradient": "linear-gradient(135deg, #831843 0%, #BE185D 50%, #EC4899 100%)",
        "border_color": "rgba(236, 72, 153, 0.38)",
        "tagline": "Architect web-scale distributed backends and clean SOLID OOP systems: consistent hashing, Raft quorums, LRU & rate limiters, Snowflake IDs, TinyURL, Chat & Parking Lot.",
        "tags": ["Back-of-Envelope Math", "Caching & Hash Ring", "CAP/PACELC & Raft", "HLD Case Studies", "SOLID & Concurrency", "Machine Coding Labs"],
        "hero_stat": "14 Forensic Cases • 56 In-Depth Modules"
    },
    "ip": {
        "id": "ip",
        "folder": "ip_story_lab",
        "name": "Image Processing",
        "category": "Core · Elective",
        "short_name": "Img Proc",
        "icon": "🎞️",
        "color": "#F43F5E",
        "badge": "Spatial • Spectral • Video Coding",
        "gradient": "linear-gradient(135deg, #881337 0%, #E11D48 50%, #F43F5E 100%)",
        "border_color": "rgba(244, 63, 94, 0.38)",
        "tagline": "Master digital image topology, 2-D Fourier & homomorphic filters, Wiener restoration, HSI/color segmentation, wavelets, morphology, Hough/Otsu, and MPEG/SVC video coding.",
        "tags": ["2D FFT & Wiener", "HSI & Wavelets", "Morphology & Otsu", "Motion & MPEG/SVC", "Python NumPy Labs"],
        "hero_stat": "16 Forensic Cases • 64 In-Depth Modules"
    },
    "cn": {
        "id": "cn",
        "folder": "cn_story_lab",
        "source_type": "networks",
        "course_id": "computer_networks",
        "name": "Computer Networks",
        "category": "Core",
        "short_name": "Networks",
        "icon": "🌐",
        "color": "#3B82F6",
        "badge": "Protocols, Topologies & Routing",
        "gradient": "linear-gradient(135deg, #1E3A8A 0%, #1D4ED8 50%, #3B82F6 100%)",
        "border_color": "rgba(59, 130, 246, 0.35)",
        "tagline": "Master packet traversal, STP loop prevention, IPv6 subnetting, BGP/OSPF routing, TCP congestion, and network security forensics.",
        "tags": ["STP & Loops", "IPv4/IPv6 & CIDR", "BGP & OSPF", "TCP Congestion", "DNS & TLS", "VLANs & SDN"],
        "hero_stat": "22 Forensic Cases • 110 Modules"
    },
    "ca": {
        "id": "ca",
        "folder": "ca_story_lab",
        "source_type": "networks",
        "course_id": "computer_architecture",
        "name": "Computer Architecture",
        "category": "Core",
        "short_name": "Comp Arch",
        "icon": "🖥️",
        "color": "#F97316",
        "badge": "Microarchitecture & Silicon",
        "gradient": "linear-gradient(135deg, #7C2D12 0%, #C2410C 50%, #F97316 100%)",
        "border_color": "rgba(249, 115, 22, 0.35)",
        "tagline": "Dissect CPU pipelines, superscalar hazard resolution, multi-level page tables, cache coherence (MESI), and branch prediction.",
        "tags": ["Pipeline Hazards", "Branch Predictors", "Multi-Level Page Tables", "Cache Hierarchy", "MESI Coherence"],
        "hero_stat": "99 Forensic Cases • 439 Modules"
    },
    "cc": {
        "id": "cc",
        "folder": "cc_story_lab",
        "source_type": "networks",
        "course_id": "compiler_construction",
        "name": "Compiler Construction",
        "category": "Core",
        "short_name": "Compilers",
        "icon": "🛠️",
        "color": "#EAB308",
        "badge": "Lexing, ASTs & Code Generation",
        "gradient": "linear-gradient(135deg, #713F12 0%, #A16207 50%, #EAB308 100%)",
        "border_color": "rgba(234, 179, 8, 0.35)",
        "tagline": "Build language frontends and backends: DFA lexers, LL(1)/LR parsers, AST type-checkers, SSA intermediate representations, and register allocation.",
        "tags": ["DFA Lexing", "LL(1) & LR Parsing", "AST Typecheck", "SSA Form", "Register Allocation"],
        "hero_stat": "117 Forensic Cases • 539 Modules"
    },
    "cog": {
        "id": "cog",
        "folder": "cog_story_lab",
        "source_type": "networks",
        "course_id": "cognitive_computing",
        "name": "Cognitive Computing",
        "category": "Core",
        "short_name": "Cognitive",
        "icon": "🧠",
        "color": "#A855F7",
        "badge": "Neuromorphic & Cognitive Models",
        "gradient": "linear-gradient(135deg, #581C87 0%, #7E22CE 50%, #A855F7 100%)",
        "border_color": "rgba(168, 85, 247, 0.35)",
        "tagline": "Explore spiking neural networks, associative memory architectures, cognitive architectures (ACT-R/SOAR), and neural semantic grounding.",
        "tags": ["Spiking Neurons (SNN)", "Associative Memory", "Cognitive Maps", "Semantic Vectors"],
        "hero_stat": "136 Forensic Cases • 671 Modules"
    },
    "ml": {
        "id": "ml",
        "folder": "ml_story_lab",
        "source_type": "networks",
        "course_id": "machine_learning",
        "name": "Machine Learning",
        "category": "Core",
        "short_name": "ML",
        "icon": "🤖",
        "color": "#14B8A6",
        "badge": "Statistical Learning & Deep Networks",
        "gradient": "linear-gradient(135deg, #134E4A 0%, #0F766E 50%, #14B8A6 100%)",
        "border_color": "rgba(20, 184, 166, 0.35)",
        "tagline": "Master supervised regression, loss landscapes, backpropagation calculus, regularization math, transformer attention, and inference optimization.",
        "tags": ["Loss Landscapes", "Backprop Math", "Attention Mechanisms", "Regularization"],
        "hero_stat": "90 Forensic Cases • 440 Modules"
    },
    "qc": {
        "id": "qc",
        "folder": "qc_story_lab",
        "source_type": "networks",
        "course_id": "quantum_computing",
        "name": "Quantum Computing",
        "category": "Core",
        "short_name": "Quantum",
        "icon": "⚛️",
        "color": "#6366F1",
        "badge": "Qubits, Superposition & Circuits",
        "gradient": "linear-gradient(135deg, #312E81 0%, #4338CA 50%, #6366F1 100%)",
        "border_color": "rgba(99, 102, 241, 0.35)",
        "tagline": "Simulate quantum state vectors, Hadamard gates, quantum entanglement, Deutsch-Jozsa algorithms, and quantum error mitigation.",
        "tags": ["Qubit Statevectors", "Hadamard & CNOT", "Entanglement", "Quantum Circuits"],
        "hero_stat": "32 Forensic Cases • 132 Modules"
    },
    "toc": {
        "id": "toc",
        "folder": "toc_story_lab",
        "source_type": "networks",
        "course_id": "theory_of_computation",
        "name": "Theory of Computation",
        "category": "Core",
        "short_name": "Computation",
        "icon": "🔎",
        "color": "#EC4899",
        "badge": "Automata, Grammars & Decidability",
        "gradient": "linear-gradient(135deg, #831843 0%, #BE185D 50%, #EC4899 100%)",
        "border_color": "rgba(236, 72, 153, 0.35)",
        "tagline": "Prove formal language properties: DFA/NFA equivalence, pumping lemma boundaries, Turing machine tape machines, NP-completeness, and undecidability.",
        "tags": ["DFA/NFA Machines", "CFG & Pushdown Automata", "Pumping Lemma", "Turing Computability"],
        "hero_stat": "112 Forensic Cases • 506 Modules"
    }
}

# Cache loaded subject modules
_SUBJECT_CACHE: Dict[str, Dict[str, Any]] = {}

def get_subject_meta(subject_id: str) -> Optional[Dict[str, Any]]:
    return SUBJECT_REGISTRY.get(subject_id)

def get_all_subject_metas() -> List[Dict[str, Any]]:
    return list(SUBJECT_REGISTRY.values())

def _load_networks_subject_data(meta: Dict[str, Any]) -> Dict[str, Any]:
    """Dynamically adapts a YAML-based course from Networks/courses into the unified learning schema."""
    import yaml
    from pathlib import Path

    course_id = meta.get("course_id", meta["id"])
    course_dir = Path(BASE_DIR) / meta["folder"]
    c_yaml_path = course_dir / "course.yaml"
    
    c_meta = {}
    if c_yaml_path.exists():
        try:
            with open(c_yaml_path, "r", encoding="utf-8") as f:
                c_meta = yaml.safe_load(f) or {}
        except Exception:
            c_meta = {}
            
    m_dir = course_dir / "missions"
    configured_order = c_meta.get("mission_order", [])
    
    mission_ids = []
    seen = set()
    for mid in configured_order:
        if (m_dir / f"{mid}.yaml").exists() and mid not in seen:
            mission_ids.append(mid)
            seen.add(mid)
            
    if m_dir.exists():
        for mf in sorted(m_dir.glob("*.yaml")):
            stem = mf.stem
            if stem not in seen:
                mission_ids.append(stem)
                seen.add(stem)
                
    stories = []
    level_content = {}
    
    for idx, mid in enumerate(mission_ids, start=1):
        mfile = m_dir / f"{mid}.yaml"
        try:
            with open(mfile, "r", encoding="utf-8") as mf:
                mdata = yaml.safe_load(mf)
        except Exception:
            continue
            
        if not isinstance(mdata, dict):
            continue
            
        cid = idx
        title = mdata.get("title", mid)
        hook = mdata.get("short_description") or mdata.get("description") or "Interactive engineering investigation."
        diff = str(mdata.get("difficulty", "Core")).capitalize()
        topics = list(mdata.get("concepts", []))[:4] or [meta["short_name"]]
        arc = mdata.get("arc") or mdata.get("type", "Interactive Lab").capitalize()
        
        stories.append({
            "id": cid,
            "mission_id": mid,
            "title": title,
            "hook": hook,
            "difficulty": diff,
            "topics": topics,
            "primary": arc,
            "genre": "Systems Investigation"
        })
        
        stages = mdata.get("stages", [])
        chunk_size = max(1, (len(stages) + 4) // 5)
        episodes = []
        
        for ep_i in range(0, len(stages), chunk_size):
            ep_stages = stages[ep_i:ep_i + chunk_size]
            blocks = []
            for stg in ep_stages:
                if not isinstance(stg, dict):
                    continue
                stype = stg.get("type", "text")
                stitle = stg.get("title", "")
                
                if stype in ("text", "story", "markdown"):
                    blocks.append({
                        "type": "markdown",
                        "title": stitle,
                        "content": stg.get("content", "")
                    })
                elif stype in ("choice", "question"):
                    options = stg.get("options", ["Option A", "Option B"])
                    question = stg.get("question", "")
                    correct = stg.get("correct", 0)
                    feedback = stg.get("feedback", "")
                    blocks.append({
                        "type": "micro_challenge",
                        "title": stitle or "Concept Check",
                        "question": question,
                        "options": options,
                        "answer": correct,
                        "explanation": feedback,
                        "hint": feedback
                    })
                elif stype == "concept":
                    content = stg.get("content", "")
                    sections = stg.get("sections", [])
                    sec_md = ""
                    for sec in sections:
                        if isinstance(sec, dict):
                            sec_md += f"\n\n**{sec.get('title', '')}**\n\n{sec.get('content', '')}"
                    blocks.append({
                        "type": "concept",
                        "title": stitle or "Architecture & Theory",
                        "content": content + sec_md
                    })
                elif stype == "visualization":
                    v_cfg = dict(stg.get("config") or {})
                    for k, v in stg.items():
                        if k not in ("type", "title", "component", "config", "require_completion"):
                            v_cfg.setdefault(k, v)
                    blocks.append({
                        "type": "visualization",
                        "title": stitle or "Interactive System Visualizer",
                        "component": stg.get("component"),
                        "config": v_cfg
                    })
                elif stype == "challenge":
                    blocks.append({
                        "type": "problem",
                        "title": stitle or "Engineering Challenge",
                        "content": stg.get("description", "") or stg.get("content", "")
                    })
                elif stype == "completion":
                    blocks.append({
                        "type": "markdown",
                        "title": stitle or "Investigation Complete",
                        "content": stg.get("content", "You have successfully completed this investigation phase.")
                    })
                else:
                    blocks.append({
                        "type": "markdown",
                        "title": stitle,
                        "content": stg.get("content") or stg.get("description") or str(stg)
                    })
                    
            phase_num = len(episodes) + 1
            first_title = ep_stages[0].get("title", f"Investigation Phase {phase_num}") if ep_stages else f"Phase {phase_num}"
            episodes.append({
                "title": f"Phase {phase_num}: {first_title}",
                "blocks": blocks
            })
            
        if not episodes:
            episodes = [{"title": "Phase 1: Mission Briefing", "blocks": [{"type": "markdown", "title": title, "content": hook}]}]
            
        level_content[str(cid)] = {"episodes": episodes}
        
    bundle = {
        "meta": meta,
        "stories": stories,
        "level_content": level_content,
        "stories_by_id": {s["id"]: s for s in stories}
    }
    _SUBJECT_CACHE[meta["id"]] = bundle
    return bundle

def load_subject_data(subject_id: str) -> Dict[str, Any]:
    if subject_id in _SUBJECT_CACHE:
        return _SUBJECT_CACHE[subject_id]
        
    meta = SUBJECT_REGISTRY.get(subject_id)
    if not meta:
        raise ValueError(f"Unknown subject identifier: {subject_id}")
        
    if meta.get("source_type") == "networks":
        return _load_networks_subject_data(meta)
        
    folder_path = os.path.join(BASE_DIR, meta["folder"])
    sd_path = os.path.join(folder_path, "story_data.py")
    lc_path = os.path.join(folder_path, "level_content.py")
    
    # Load story_data
    spec_sd = importlib.util.spec_from_file_location(f"{subject_id}_story_data", sd_path)
    mod_sd = importlib.util.module_from_spec(spec_sd)
    spec_sd.loader.exec_module(mod_sd)
    
    # Load level_content
    spec_lc = importlib.util.spec_from_file_location(f"{subject_id}_level_content", lc_path)
    mod_lc = importlib.util.module_from_spec(spec_lc)
    spec_lc.loader.exec_module(mod_lc)
    
    stories = getattr(mod_sd, "STORIES", [])
    level_content = getattr(mod_lc, "LEVEL_CONTENT", {})
    
    subject_bundle = {
        "meta": meta,
        "stories": stories,
        "level_content": level_content,
        "stories_by_id": {s["id"]: s for s in stories}
    }
    
    _SUBJECT_CACHE[subject_id] = subject_bundle
    return subject_bundle

def get_case(subject_id: str, case_id: int) -> Optional[Dict[str, Any]]:
    bundle = load_subject_data(subject_id)
    return bundle["stories_by_id"].get(case_id)

def get_case_modules(subject_id: str, case_id: int) -> List[Dict[str, Any]]:
    bundle = load_subject_data(subject_id)
    lc = bundle["level_content"]
    data = lc.get(str(case_id), lc.get(case_id, {}))
    return data.get("episodes", [])


_CURRICULUM_TOTALS_CACHE: Optional[Dict[str, int]] = None


def get_static_curriculum_totals() -> Dict[str, int]:
    """Returns cached static counts of subjects, cases, and modules (never user-specific)."""
    global _CURRICULUM_TOTALS_CACHE
    if _CURRICULUM_TOTALS_CACHE is not None:
        return _CURRICULUM_TOTALS_CACHE
    total_subjects = len(SUBJECT_REGISTRY)
    total_cases = 0
    total_modules = 0
    for sid in SUBJECT_REGISTRY:
        bundle = load_subject_data(sid)
        stories = bundle.get("stories", [])
        total_cases += len(stories)
        for st_item in stories:
            total_modules += len(get_case_modules(sid, st_item["id"]))
    _CURRICULUM_TOTALS_CACHE = {
        "total_subjects": total_subjects,
        "total_cases": total_cases,
        "total_modules": total_modules,
    }
    return _CURRICULUM_TOTALS_CACHE
