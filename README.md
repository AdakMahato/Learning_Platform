# Engineering Story Labs — Thapar Institute of Engineering & Technology

Unified, interactive computer science & systems engineering workbench spanning **15 engineering disciplines**, **forensic incident case studies**, **sandboxed Python 3 / C++17 / SQL execution**, and a **Faculty Feedback & Academic Evaluation System**.

---

## Curriculum Tracks (Uniform `<id>_story_lab/` Structure)

| Track | Folder | Discipline | Classification |
| :--- | :--- | :--- | :--- |
| 01 | `dbms_story_lab/` | Database Management Systems (DBMS) | Core |
| 02 | `ai_story_lab/` | Artificial Intelligence | Core |
| 03 | `se_story_lab/` | Software Engineering | Core |
| 04 | `cloud_story_lab/` | Cloud Computing | Elective |
| 05 | `oop_story_lab/` | Object-Oriented Programming (C++17) | Core |
| 06 | `dsa_story_lab/` | Data Structures & Algorithms (DSA) | Core · Placement Prerequisite |
| 07 | `sd_story_lab/` | System Design (HLD & LLD) | Placement Prerequisite |
| 08 | `ip_story_lab/` | Image Processing | Core · Elective |
| 09 | `cn_story_lab/` | Computer Networks | Core |
| 10 | `ca_story_lab/` | Computer Architecture | Core |
| 11 | `cc_story_lab/` | Compiler Construction | Core |
| 12 | `cog_story_lab/` | Cognitive Computing | Core |
| 13 | `ml_story_lab/` | Machine Learning | Core |
| 14 | `qc_story_lab/` | Quantum Computing | Core |
| 15 | `toc_story_lab/` | Theory of Computation | Core |

---

## Key Architecture & Features

- **Database-Free Browser `localStorage` Persistence (`unified_persistence.py`, `local_storage_bridge/`):**
  - Zero databases (no SQLite, PostgreSQL, Supabase, or Firebase).
  - Progress (completed cases, unlocked modules, XP, solved challenges, bookmarks, last visited lesson) and Faculty Review drafts auto-save to `window.localStorage` under isolated per-browser namespaces.
  - **JSON Export / Import**: Built-in sidebar **Save & Restore Progress (JSON)** and Faculty Review JSON backup/restore allow manual export and cross-device transfer.
  - *Limitation*: Browser `localStorage` is browser- and origin-local; it does not synchronize automatically across different devices or browsers.

- **Faculty Feedback & Academic Evaluation System (`faculty_review_ui.py`, `faculty_review_storage.py`, `faculty_review_pdf.py`, `faculty_review_config.json`):**
  - Dedicated **Faculty Review** sidebar section (`Overview`, `Submit Evaluation`, `My Reviews`, `Export Reports`).
  - Dynamic, externally configurable subject metadata and written feedback prompts in `faculty_review_config.json`.
  - Generates institutional A4 PDF reports (`FacultyReview_<Subject>_<Case>_<Model>_<Date>.pdf`) ready for Google Form submission.

- **Thapar Campus Showcase (`homepage_ui.py`, `assets/campus_images/`):**
  - Automatically loads and rotates `.jpg`, `.jpeg`, and `.png` campus photos from `assets/campus_images/` with ambient framing for both vertical and horizontal images.

- **Hardened Sandboxed Execution (`runners.py`):**
  - Static AST/regex safety gates blocking OS, subprocess, socket, and dynamic eval primitives.
  - Isolated temporary directories with POSIX `setsid()`, `RLIMIT_CPU`/`RLIMIT_FSIZE`/`RLIMIT_NOFILE`, strict timeouts, and process-group `killpg` cleanup.
  - SQLite read-only/authorizer hooks (`set_authorizer`) + `2.5s` progress deadline for SQL labs.

---

## Local Development

```bash
python -m pip install -r requirements.txt
streamlit run app.py --server.port 8501
```

## Testing

```bash
python -m pytest tests/ -q
```

## Deployment (Streamlit Community Cloud)

1. Push this repository to GitHub.
2. On [share.streamlit.io](https://share.streamlit.io), select the repository, branch (`main`), and main file `app.py`.
3. `requirements.txt` installs Python dependencies (including `reportlab`, `qiskit`, `plotly`, `scikit-learn`) and `packages.txt` installs `g++` for C++17 labs.
