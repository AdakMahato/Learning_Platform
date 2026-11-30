ENGINEERING STORY LABS — THAPAR INSTITUTE OF ENGINEERING & TECHNOLOGY
=======================================================================

Unified interactive computer science & systems engineering platform spanning
15 subjects, sandboxed Python/C++/SQL labs, and a Faculty Review & PDF Export
system.

1. SYSTEMATIC FOLDER STRUCTURE
------------------------------
All 15 subjects live at the repository root using a uniform <id>_story_lab/
convention:
  - dbms_story_lab/   Database Management Systems (Core)
  - ai_story_lab/     Artificial Intelligence (Core)
  - se_story_lab/     Software Engineering (Core)
  - cloud_story_lab/  Cloud Computing (Elective)
  - oop_story_lab/    Object-Oriented Programming in C++ (Core)
  - dsa_story_lab/    Data Structures & Algorithms (Core · Placement Prerequisite)
  - sd_story_lab/     System Design HLD & LLD (Placement Prerequisite)
  - ip_story_lab/     Image Processing (Core · Elective)
  - cn_story_lab/     Computer Networks (Core)
  - ca_story_lab/     Computer Architecture (Core)
  - cc_story_lab/     Compiler Construction (Core)
  - cog_story_lab/    Cognitive Computing (Core)
  - ml_story_lab/     Machine Learning (Core)
  - qc_story_lab/     Quantum Computing (Core)
  - toc_story_lab/    Theory of Computation (Core)

Core platform modules:
  - app.py                      Master Streamlit orchestrator
  - core_loader.py              Dynamic curriculum loader & subject registry
  - homepage_ui.py              Landing page & Thapar Campus showcase
  - master_ui.py                Crimson Minimalism UI & Bento theme system
  - unified_persistence.py      Database-free browser LocalStorage engine
  - local_storage_bridge/       Bidirectional Streamlit <-> LocalStorage bridge
  - runners.py                  Sandboxed Python 3, C++17, and SQLite runner
  - faculty_review_config.json  Dynamic faculty evaluation configuration
  - faculty_review_storage.py   LocalStorage faculty draft & review storage
  - faculty_review_pdf.py       ReportLab A4 institutional PDF generator
  - faculty_review_ui.py        Faculty Review sidebar views & 5-step workflow
  - assets/campus_images/       Drop .jpg/.jpeg/.png campus photos here

2. DATABASE-FREE PERSISTENCE & LIMITATIONS
------------------------------------------
- Uses browser window.localStorage (zero SQL/cloud database required).
- Progress and faculty review drafts are saved locally per browser.
- Does NOT sync automatically across devices; use JSON Export/Import in the
  sidebar to back up or transfer data.

3. RUNNING LOCALLY
------------------
  python -m pip install -r requirements.txt
  streamlit run app.py --server.port 8501

4. RUNNING TESTS
----------------
  python -m pytest tests/ -q

5. STREAMLIT CLOUD DEPLOYMENT
-----------------------------
- Main file path: app.py
- Python packages: requirements.txt
- System packages: packages.txt (installs g++ for C++17 labs)
