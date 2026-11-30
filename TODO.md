# TODO & Engineering Roadmap — Engineering Story Labs

## Completed Tasks
- [x] Apply Midnight Indigo design system tokens across `.streamlit/config.toml` and `master_ui.py`.
- [x] Create distinct Public Homepage (`homepage_ui.py`) with standalone public navbar, hero schematic, metrics ribbon, comparison matrix, and 6-step methodology.
- [x] Separate Homepage from Internal Workbench: Suppress sidebar and top-nav on the landing page via CSS and layout conditional dispatch in `app.py`.
- [x] Add prominent **"Let's Start — Enter Learning →"** and **"Let's Start Learning Now →"** entry points across the homepage.
- [x] Eliminate hardcoded 10-column layout in `render_top_bar` to dynamically scale for 7–8 additional subjects (15–16+ tracks) without `IndexError`.
- [x] Implement dynamic subject count and 3-column chunked grid in `homepage_ui.py`.
- [x] Verify complete curriculum integrity and sandboxing (16/16 unit tests passing).
- [x] Integrate additional 7 `Networks/` subjects (`cn`, `ca`, `cc`, `cog`, `ml`, `qc`, `toc`) into `core_loader.py` and `Dockerfile`.
- [x] Ship detached floating header + independent scrollable panel UI, unified 24px grids, cross-track Pinned switcher, and 1-click Home navigation.

## Upcoming / Backlog Tasks
- [ ] Add dark-mode/contrast customization toggles for low-light lab environments.
- [ ] Implement exportable certificate of completion when reaching "Principal Architect" rank.
- [ ] Expand online judge test coverage for edge-case memory limits on C++17 submissions.
