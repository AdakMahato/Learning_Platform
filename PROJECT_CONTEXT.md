# Project Context — Engineering Story Labs

## 1. Executive Summary
**Engineering Story Labs** (`Learning_Platform`) is an interactive computer science and systems engineering learning workbench spanning **15 disciplines**, **854 incident-driven case studies & missions**, and **3,905 interactive modules**.

Rather than abstract or toy problems, the platform utilizes forensic engineering case studies where learners dissect real-world production outages, concurrency bugs, memory leaks, distributed topology bottlenecks, CPU pipeline hazards, and formal language automata.

---

## 2. Complete 15-Discipline Curriculum Scope
| Track ID | Track Name | Short | Highlights | Lab Count | Modules |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `dbms` | Database Management Systems | DBMS | SQLite WAL sandboxes, ACID anomalies, 2PL, B+ Trees | 12 | 98 |
| `ai` | Artificial Intelligence | AI | A* search, Minimax alpha-beta, CSPs, Bayes, Q-learning | 25 | 103 |
| `se` | Software Engineering | SE | IEEE SRS, DFDs, UML, SOLID patterns, CI/CD forensics | 16 | 64 |
| `cloud` | Cloud Computing | Cloud | AWS primitives, hypervisors, MapReduce, FinOps | 16 | 64 |
| `oop` | C++ Object-Oriented Programming | C++ OOP | Live `g++` compilation, memory grids, VTables, RAII | 29 | 118 |
| `dsa` | Data Structures & Algorithms | DSA | Dual Python 3 / C++17 Online Judges + proofs | 19 | 76 |
| `sd` | System Design | Sys Design | Capacity math, consistent hashing, rate limiters, Raft | 14 | 56 |
| `ip` | Image Processing | Img Proc | 2D FFT, Wiener restoration, HSI, wavelets, morphology | 16 | 64 |
| `cn` | Computer Networks | Networks | Packet traversal, STP loops, IPv6 subnetting, BGP/OSPF | 23 | 110 |
| `ca` | Computer Architecture | Comp Arch | CPU pipelines, branch prediction, page tables, MESI | 99 | 439 |
| `cc` | Compiler Construction | Compilers | DFA lexers, LL(1)/LR parsers, ASTs, SSA form, codegen | 117 | 539 |
| `cog` | Cognitive Computing | Cognitive | Spiking neural nets (SNN), associative memory, ACT-R | 136 | 671 |
| `ml` | Machine Learning | ML | Loss landscapes, backprop calculus, attention, regularizers | 188 | 440 |
| `qc` | Quantum Computing | Quantum | Qubit statevectors, Hadamard, entanglement, algorithms | 32 | 132 |
| `toc` | Theory of Computation | Computation | DFA/NFA equivalence, pumping lemma, Turing machines | 112 | 506 |
| **TOTAL** | | | | **854** | **3,480** |

---

## 3. UI/UX Paradigm: Linear / Vercel Minimalist SaaS
The platform features an architectural separation between the **Public Marketing Landing Page** and the **Internal Engineering Workspace**:

- **Background Canvas**: `#0B0F19`
- **Primary Surface**: `#111827`
- **Secondary Surface**: `#171F2E`
- **Elevated Surface**: `#1C2638`
- **Primary Accent**: `#8178E8`
- **Secondary Accent**: `#A5A0F5`
- **Primary Text**: `#F1F3F8`
- **Secondary Text**: `#A1A8B7`
- **Muted Text**: `#737D90`
- **Subtle Borders**: `rgba(255, 255, 255, 0.07)`
- **Success Accent**: `#55C69A`

### Distinct Views & User Journeys
1. **Public Marketing Homepage (`/?view=landing` or root `/`)**:
   - Clean, full-width standalone layout (`max-width: 1260px`).
   - Workspace sidebar is completely suppressed and hidden via CSS (`[data-testid="stSidebar"] { display: none !important; }`).
   - Public header navbar with dynamic discipline counts, lab counts, and prominent **"Let's Start — Enter Learning →"** CTA.
   - Hero section with headline: *"Engineering is better when you build, break and understand."*
   - Interactive SVG technical schematic showing live kernel sandboxes, WAL, memory grids, and online judges.
   - Dynamic 4-metric statistics ribbon (`len(SUBJECT_REGISTRY)` disciplines, total labs, modules, dual judges).
   - Dynamic 3-column curriculum grid with direct **"Enter Track →"** buttons.
   - Linear/Brilliant-inspired **Architectural Comparison Matrix** ("Why Engineering Story Labs vs Traditional CS Courses").
   - 6-step learning methodology (Discover -> Understand -> Experiment -> Investigate -> Solve -> Master).
   - Featured incident labs and SaaS footer.
2. **Internal Engineering Workspace (`/?view=workspace` or top-nav toggle)**:
   - Full workspace telemetry, profile card, XP, and rank progression.
   - Scalable workspace top navigation with brand mark, "← Public Home" quick return, "All Tracks" button, and dynamic `Track Switcher` dropdown (scales to 8, 16, 24+ subjects without overflow or index errors).
   - Sidebar with workspace telemetry, module stepper, case jumper, and safe progress reset.
   - Cross-track global search across all forensic labs.
   - Subject catalog and case investigation workbench with sandboxed code runners (Python 3, C++17, SQLite).
