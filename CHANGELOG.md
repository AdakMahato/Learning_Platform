# Changelog — Engineering Story Labs

## [v2.2.0] - 2026-11-30
### Added
- **Floating Three-Surface Architecture (`master_ui.py`, `app.py`, `homepage_ui.py`)**:
  - Detached static top header (`Surface 1`) and independent vertically scrollable rounded lower body panel (`Surface 2`) across both the Public Landing Page (`?view=landing`) and Learning Workspace.
  - Symmetrical `24px` outer, center, and row-to-row card grid gutters across Workspace Hub and Subject Catalog grids.
  - Cross-track **`★ Pinned (N)`** popover switcher and contextual quick-resume / All Tracks controls in `Surface 1`, plus a 4-pill Domain Filter (`All`, `Systems & Infra`, `Algorithms & Core`, `AI, Data & Math`) on the Workspace Hub.
  - Direct 1-click Home navigation (`_go_home()`, `← Home`, sidebar `Home`, and underline-free clickable brand link).
  - 3-column website footer navigation grid (`Platform`, `Core Tracks`, `Systems & AI`) with smooth in-page section anchors and direct track links.
- **Integrated 15-Discipline Curriculum (`core_loader.py`, `Networks/`)**:
  - Added 7 tracks (`cn`, `ca`, `cc`, `cog`, `ml`, `qc`, `toc`) spanning **15 disciplines**, **854 labs**, and **3,905 modules**, with widget/numpy stability fixes across ML, Cognitive Computing, and Computer Networks components.

### Changed
- Consolidated XP & Rank telemetry exclusively to the compact left sidebar `Workspace Telemetry` card, removing duplicate header/hub badges and sidebar bottom clutter.
- Preserved `[data-testid="stExpandSidebarButton"]` as a floating top-left pill button when the sidebar is collapsed while keeping Streamlit deploy/menu chrome hidden.
- Updated `Dockerfile`, `.dockerignore`, and `.gitignore` to package `homepage_ui.py`, `assets/`, and `Networks/` runtime modules while excluding non-runtime `Networks/docs/` (`1.8GB`).

### Verified
- Executed full unit suite (`tests/`): **16/16** tests passing.
- Verified live Streamlit app (`1440x900`, `1280x800`, `817x835`) with 0 console errors.

## [v2.1.0] - 2026-11-30
### Added
- **Dedicated Public Marketing Homepage (`homepage_ui.py`)**:
  - Full-width modern SaaS landing page inspired by Linear, Raycast, Brilliant, and Vercel.
  - Standalone top navigation bar with dynamic discipline counts, lab counts, and prominent **"Let's Start — Enter Learning →"** CTA.
  - Hero section featuring headline *"Engineering is better when you build, break and understand."*, dynamic SVG technical schematic, and trust badges.
  - Dynamic 4-metric statistics ribbon reading live data from registered disciplines.
  - Dynamic 3-column curriculum grid rendering any number of disciplines (8 to 16+) without layout breakage.
  - Architectural comparison matrix table ("Why Engineering Story Labs vs Traditional CS Courses").
  - 6-step incident investigation methodology cards.
  - High-conversion bottom call-to-action banner.
- **Dynamic Subject Expansion Architecture**:
  - Replaced hardcoded 10-column layout in `render_top_bar` with responsive brand/navigation/selector/telemetry structure, eliminating potential `IndexError` when expanding from 8 to 15–16 subjects.
  - Derived all metric counters, schematics, and footer links directly from `len(core_loader.SUBJECT_REGISTRY)`.
  - Added `tests/test_dynamic_subjects.py` verifying seamless scaling across 15+ mock disciplines.

### Changed
- **Homepage vs Workbench Isolation**:
  - `app.py` layout dispatcher updated to conditionally suppress `render_sidebar` and `render_top_bar` when viewing the landing page.
  - Injected CSS targeting `[data-testid="stSidebar"]` and `[data-testid="collapsedControl"]` on the landing page so it renders as a pure, distraction-free landing experience.
  - Added clean "← Public Home" button in the internal workspace top bar to allow effortless two-way transitions between the public marketing home and the internal learning workbench.

### Verified
- Executed full test suite: 15/15 tests passing (curriculum integrity, AST sandboxing, C++ compiler, POSIX limits, HMAC authentication, dynamic expansion).
- Streamlit application server running healthy at `http://localhost:8501` (HTTP 200 OK).
