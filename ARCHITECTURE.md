# System Architecture — Engineering Story Labs

## 1. Top-Level Architectural Overview

```
                      +---------------------------------------+
                      |       Browser / Streamlit Client       |
                      +---------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                                      app.py                                       |
|  - URL Query Param Sync (?view=landing, ?view=workspace, ?subject=X&case=Y)        |
|  - View Dispatcher:                                                               |
|    * Landing View -> homepage_ui.render_homepage(...) [Sidebar & Top-bar suppressed]  |
|    * Workspace View -> render_workspace_top_bar() + render_sidebar()             |
|      -> render_master_hub() | render_subject_catalog() | render_case_investigation() |
+-----------------------------------------------------------------------------------+
           |                                                      |
           v                                                      v
+---------------------------+                      +--------------------------------+
|      homepage_ui.py       |                      |          master_ui.py          |
| - Standalone Public Nav   |                      | - Midnight Indigo Theme Tokens |
| - Dynamic Stats Ribbon    |                      | - HTML Sanitization Pipeline   |
| - Dynamic Disciplines Grid|                      | - Markdown Sanitizer (AST)     |
| - Comparison Matrix Table |                      | - Incident Cards, Steppers     |
| - 6-Step Forensic Cycle   |                      | - Code Blocks & Badges         |
+---------------------------+                      +--------------------------------+
           |                                                      |
           +---------------------------+--------------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------------+
|                                  core_loader.py                                   |
| - SUBJECT_REGISTRY: Dynamic dictionary of all registered subjects (8 core + N ext)|
| - Loads stories, episodes, quizzes, and forensic challenges                       |
| - Memory Caching Layer (_SUBJECT_CACHE)                                           |
+-----------------------------------------------------------------------------------+
           |                                                      |
           v                                                      v
+---------------------------+                      +--------------------------------+
|   unified_persistence.py  |                      |           runners.py           |
| - SQLite WAL Database     |                      | - Sandboxed Python 3 Execution |
| - PBKDF2 Password Hashing |                      | - Live g++ C++17 Compiler      |
| - Brute-Force Lockout     |                      | - SQLite Query Authorizer Hook |
| - HMAC-Signed Session Auth|                      | - POSIX setsid() & RLIMITs     |
+---------------------------+                      +--------------------------------+
```

## 2. Dynamic Subject Expansion Architecture
A major architectural requirement is enabling learners to add **7–8 additional subjects** without breaking the layout or encountering crashes:
1. **Dynamic Subject Registry**: `core_loader.SUBJECT_REGISTRY` serves as the single source of truth. Any subject registered here automatically propagates to:
   - Homepage disciplines showcase.
   - Platform statistics ribbons and dynamic SVG schematics.
   - Workspace track switcher and dropdown selectors.
   - Cross-track global search and telemetry progress calculation.
2. **Scalable Workspace Top Bar**: Replaced hardcoded fixed-length column arrays (`st.columns([0.85, ... 10 items])`) with a responsive 3-section layout:
   - `c_brand`: Platform branding and identity.
   - `c_nav`: Quick return (`← Public Home`), `All Tracks`, and a scalable `selectbox` track switcher that gracefully handles 1 to 50+ subjects.
   - `c_xp`: Tabular user XP, telemetry, and rank badge.
3. **Responsive Grid Layout**: `homepage_ui.py` renders disciplines in uniform 3-card chunks (`CHUNK_SIZE = 3`), guaranteeing consistent aspect ratios and avoiding orphaned columns or layout distortion.

## 3. Sandboxing & Security Invariants
- Code execution inside `runners.py` enforces static AST inspections, blocking unauthorized OS calls (`os.system`, `subprocess`, `open`, `eval`, `exec`).
- Execution is sandboxed using isolated temp directories, POSIX `setsid()`, `RLIMIT_CPU`, `RLIMIT_FSIZE`, `RLIMIT_NOFILE`, and strict process group timeouts.
- SQLite execution employs `sqlite3.set_authorizer` to prevent schema mutations and unauthorized attachment/extension loading.
- All user-facing strings and markdown render through `master_ui.py` sanitization helpers to prevent XSS vulnerabilities.
