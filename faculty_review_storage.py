"""
Database-Free Faculty Feedback & Academic Evaluation Storage Engine.

Stores faculty evaluations in browser window.localStorage under an isolated
per-user namespace ('esl_faculty_v1:reviews:<user_key>'), with temporary UI
state kept in Streamlit st.session_state.

LIMITATIONS:
- Browser LocalStorage is browser- and origin-local. It does NOT provide
  cross-device synchronization or shared institutional cloud storage.
- Faculty members export their completed evaluations as PDF (for Google Form
  submission) and can use JSON Export/Import for local backup or transfer.
"""

import copy
import datetime
import json
import os
import uuid
from typing import Any, Dict, List, Optional, Tuple

import streamlit as st

import core_loader as loader
import unified_persistence as persistence

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "faculty_review_config.json")
FACULTY_LS_PREFIX = "esl_faculty_v1:reviews:"
FACULTY_EXPORT_SCHEMA = "esl_faculty_reviews_v1"

# Headless unit-test fallback store (zero database)
_FACULTY_MEMORY_STORE: Dict[str, str] = {}

_CONFIG_CACHE: Optional[Dict[str, Any]] = None


def load_review_config(force_reload: bool = False) -> Dict[str, Any]:
    """Loads dynamic faculty review configuration from faculty_review_config.json."""
    global _CONFIG_CACHE
    if _CONFIG_CACHE is not None and not force_reload:
        return _CONFIG_CACHE
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                _CONFIG_CACHE = data
                return _CONFIG_CACHE
    _CONFIG_CACHE = {
        "schema_version": "1.0",
        "institution": "Thapar Institute of Engineering & Technology",
        "platform_name": "Engineering Story Labs",
        "rating_scale": {
            "1": "Poor",
            "2": "Below Expectations",
            "3": "Satisfactory",
            "4": "Good",
            "5": "Excellent",
        },
        "subjects": [],
        "rating_questions": [],
        "mcq_questions": [],
        "open_ended_questions": [],
    }
    return _CONFIG_CACHE


def get_configured_subjects() -> List[Dict[str, Any]]:
    """Merges faculty_review_config.json subject metadata with core_loader.SUBJECT_REGISTRY."""
    cfg = load_review_config()
    cfg_map = {str(s["id"]): s for s in cfg.get("subjects", []) if isinstance(s, dict) and "id" in s}
    subjects: List[Dict[str, Any]] = []
    for sid, meta in loader.SUBJECT_REGISTRY.items():
        cmeta = cfg_map.get(sid, {})
        if cmeta.get("enabled", True) is False:
            continue
        subjects.append(
            {
                "id": sid,
                "name": meta["name"],
                "short_name": meta["short_name"],
                "icon": meta.get("icon", ""),
                "course_code": cmeta.get("course_code", sid.upper()),
                "department": cmeta.get("department", "Computer Science & Engineering"),
                "assigned_faculty": cmeta.get("assigned_faculty", ["Dr. Faculty Reviewer"]),
            }
        )
    return subjects


def get_subject_cases(subject_id: str) -> List[Dict[str, Any]]:
    """Returns cases available under the selected subject."""
    if subject_id not in loader.SUBJECT_REGISTRY:
        return []
    bundle = loader.load_subject_data(subject_id)
    return [
        {
            "id": int(s["id"]),
            "title": str(s["title"]),
            "difficulty": str(s.get("difficulty", "Core")),
            "topics": list(s.get("topics", [])),
        }
        for s in bundle.get("stories", [])
    ]


def get_case_models(subject_id: str, case_id: int) -> List[Dict[str, Any]]:
    """Returns individual evaluable models/modules for a case, plus whole-case option."""
    episodes = loader.get_case_modules(subject_id, int(case_id))
    models: List[Dict[str, Any]] = []
    for idx, ep in enumerate(episodes, start=1):
        ep_title = str(ep.get("title", f"Module {idx}"))
        models.append(
            {
                "id": f"mod_{idx}",
                "title": f"Model {idx}: {ep_title}",
                "module_num": idx,
            }
        )
    models.append(
        {
            "id": "case_overall",
            "title": "Complete Case (All Models Combined)",
            "module_num": 0,
        }
    )
    return models


def _matches_scope(q: Dict[str, Any], subject_id: str, case_id: Optional[int], model_id: Optional[str]) -> bool:
    subjects = q.get("subjects")
    if isinstance(subjects, list) and subjects and subject_id not in subjects:
        return False
    cases = q.get("cases")
    if isinstance(cases, list) and cases and case_id not in cases:
        return False
    models = q.get("models")
    if isinstance(models, list) and models and model_id not in models:
        return False
    return True


def get_questions_for_context(
    subject_id: str,
    case_id: Optional[int] = None,
    model_id: Optional[str] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    """Returns dynamically filtered rating, MCQ, and open-ended questions for the context."""
    cfg = load_review_config()
    return {
        "ratings": [
            q for q in cfg.get("rating_questions", [])
            if isinstance(q, dict) and _matches_scope(q, subject_id, case_id, model_id)
        ],
        "mcqs": [
            q for q in cfg.get("mcq_questions", [])
            if isinstance(q, dict) and _matches_scope(q, subject_id, case_id, model_id)
        ],
        "open_ended": [
            q for q in cfg.get("open_ended_questions", [])
            if isinstance(q, dict) and _matches_scope(q, subject_id, case_id, model_id)
        ],
    }


def get_faculty_storage_key(user_key: str) -> str:
    return f"{FACULTY_LS_PREFIX}{user_key}"


def _normalize_review(raw: Dict[str, Any], owner_key: str) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    rid = str(raw.get("review_id") or uuid.uuid4().hex[:12])
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    finfo = raw.get("faculty_info") if isinstance(raw.get("faculty_info"), dict) else {}

    clean_ratings: Dict[str, Dict[str, Any]] = {}
    if isinstance(raw.get("ratings"), dict):
        for qid, rval in raw["ratings"].items():
            if isinstance(rval, dict):
                score = rval.get("score")
                if isinstance(score, (int, float)) and not isinstance(score, bool) and 1 <= int(score) <= 5:
                    clean_ratings[str(qid)] = {
                        "score": int(score),
                        "note": str(rval.get("note") or ""),
                    }
                elif rval.get("note"):
                    clean_ratings[str(qid)] = {
                        "score": None,
                        "note": str(rval.get("note") or ""),
                    }

    clean_mcqs: Dict[str, str] = {}
    if isinstance(raw.get("mcqs"), dict):
        for qid, ans in raw["mcqs"].items():
            if isinstance(ans, str) and ans.strip():
                clean_mcqs[str(qid)] = ans.strip()

    clean_comments: Dict[str, str] = {}
    if isinstance(raw.get("comments"), dict):
        for qid, txt in raw["comments"].items():
            if txt is not None and str(txt).strip():
                clean_comments[str(qid)] = str(txt)

    scores = [v["score"] for v in clean_ratings.values() if isinstance(v.get("score"), int)]
    avg_rating = round(sum(scores) / len(scores), 2) if scores else 0.0

    status = str(raw.get("status") or "draft").lower()
    if status not in ("draft", "finalized"):
        status = "draft"

    return {
        "review_id": rid,
        "faculty_namespace": owner_key,
        "faculty_info": {
            "name": str(finfo.get("name") or ""),
            "email": str(finfo.get("email") or ""),
            "department": str(finfo.get("department") or "Computer Science & Engineering"),
            "designation": str(finfo.get("designation") or "Faculty Reviewer"),
        },
        "subject_id": str(raw.get("subject_id") or ""),
        "subject_name": str(raw.get("subject_name") or ""),
        "course_code": str(raw.get("course_code") or ""),
        "case_id": raw.get("case_id"),
        "case_title": str(raw.get("case_title") or ""),
        "model_id": str(raw.get("model_id") or ""),
        "model_title": str(raw.get("model_title") or ""),
        "evaluation_date": str(raw.get("evaluation_date") or datetime.date.today().isoformat()),
        "status": status,
        "ratings": clean_ratings,
        "mcqs": clean_mcqs,
        "comments": clean_comments,
        "overall_rating": avg_rating,
        "created_at": str(raw.get("created_at") or now_iso),
        "updated_at": str(raw.get("updated_at") or now_iso),
    }


def safe_parse_reviews_json(raw_json: Optional[str], owner_key: str) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    if not raw_json or not isinstance(raw_json, str) or not raw_json.strip():
        return [], None
    try:
        parsed = json.loads(raw_json)
        if not isinstance(parsed, list):
            return [], "Corrupted faculty review data in LocalStorage; recovered cleanly."
        reviews = []
        for item in parsed:
            norm = _normalize_review(item, owner_key)
            if norm is not None:
                reviews.append(norm)
        return reviews, None
    except Exception:
        return [], "Corrupted faculty review JSON in LocalStorage; safely recovered."


def load_faculty_reviews(user_key: Optional[str] = None) -> List[Dict[str, Any]]:
    ukey = user_key or persistence.get_current_identity()[0] or "guest:local"
    if persistence._has_streamlit_context():
        fac_cache = st.session_state.setdefault("_ls_faculty_reviews_cache", {})
        raw_str = fac_cache.get(ukey, "")
        reviews, warn = safe_parse_reviews_json(raw_str, ukey)
        if warn and not st.session_state.get("_ls_faculty_warn_shown"):
            st.session_state["_ls_warning"] = warn
            st.session_state["_ls_faculty_warn_shown"] = True
        return reviews
    raw_str = _FACULTY_MEMORY_STORE.get(get_faculty_storage_key(ukey), "")
    reviews, _ = safe_parse_reviews_json(raw_str, ukey)
    return reviews


def _save_faculty_reviews(reviews: List[Dict[str, Any]], user_key: Optional[str] = None) -> None:
    ukey = user_key or persistence.get_current_identity()[0] or "guest:local"
    cleaned = [r for r in (_normalize_review(item, ukey) for item in reviews) if r is not None]
    serialized = json.dumps(cleaned)
    if persistence._has_streamlit_context():
        fac_cache = st.session_state.setdefault("_ls_faculty_reviews_cache", {})
        fac_cache[ukey] = serialized
        persistence._queue_ls_write(get_faculty_storage_key(ukey), serialized)
    else:
        _FACULTY_MEMORY_STORE[get_faculty_storage_key(ukey)] = serialized


def save_review(review: Dict[str, Any], user_key: Optional[str] = None) -> Dict[str, Any]:
    """Saves or updates a single review inside the active faculty user's isolated namespace."""
    ukey = user_key or persistence.get_current_identity()[0] or "guest:local"
    norm = _normalize_review(review, ukey)
    if norm is None:
        raise ValueError("Invalid review payload")
    norm["updated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()

    reviews = load_faculty_reviews(ukey)
    replaced = False
    for idx, existing in enumerate(reviews):
        if existing["review_id"] == norm["review_id"]:
            reviews[idx] = norm
            replaced = True
            break
    if not replaced:
        reviews.insert(0, norm)
    _save_faculty_reviews(reviews, ukey)
    return norm


def delete_review(review_id: str, user_key: Optional[str] = None) -> bool:
    ukey = user_key or persistence.get_current_identity()[0] or "guest:local"
    reviews = load_faculty_reviews(ukey)
    filtered = [r for r in reviews if r["review_id"] != review_id]
    if len(filtered) == len(reviews):
        return False
    _save_faculty_reviews(filtered, ukey)
    return True


def find_existing_review(
    subject_id: str,
    case_id: int,
    model_id: str,
    user_key: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Finds an existing review for the same (subject, case, model) to prevent accidental duplicates."""
    for r in load_faculty_reviews(user_key):
        if (
            r.get("subject_id") == subject_id
            and str(r.get("case_id")) == str(case_id)
            and r.get("model_id") == model_id
        ):
            return r
    return None


def compute_overall_rating(review: Dict[str, Any]) -> float:
    ratings = review.get("ratings") or {}
    scores = [
        int(v["score"])
        for v in ratings.values()
        if isinstance(v, dict) and isinstance(v.get("score"), int) and 1 <= v["score"] <= 5
    ]
    return round(sum(scores) / len(scores), 2) if scores else 0.0


def validate_review(review: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Validates mandatory fields and prevents exporting/finalizing empty evaluations."""
    errors: List[str] = []
    finfo = review.get("faculty_info") or {}
    if not str(finfo.get("name") or "").strip():
        errors.append("Faculty Name is required.")
    if not str(review.get("subject_id") or "").strip():
        errors.append("Subject selection is required.")
    if review.get("case_id") is None or review.get("case_id") == "":
        errors.append("Case selection is required.")
    if not str(review.get("model_id") or "").strip():
        errors.append("Model selection is required.")

    comments = review.get("comments") or {}

    has_any_comment = any(bool(str(v).strip()) for v in comments.values())
    if not has_any_comment:
        errors.append("Evaluation is empty. Please provide written feedback before finalizing or exporting.")
        return False, errors

    qset = get_questions_for_context(
        str(review.get("subject_id") or ""),
        review.get("case_id"),
        str(review.get("model_id") or ""),
    )

    for q in qset["open_ended"]:
        if q.get("required"):
            txt = str(comments.get(q["id"]) or "").strip()
            if not txt:
                errors.append(f"Mandatory written response missing: {q['label']}")

    return len(errors) == 0, errors


def export_reviews_json(user_key: Optional[str] = None) -> str:
    ukey = user_key or persistence.get_current_identity()[0] or "guest:local"
    reviews = load_faculty_reviews(ukey)
    payload = {
        "schema": FACULTY_EXPORT_SCHEMA,
        "faculty_namespace": ukey,
        "exported_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "reviews": reviews,
    }
    return json.dumps(payload, indent=2)


def import_reviews_json(raw_json: str, user_key: Optional[str] = None) -> Tuple[bool, str]:
    ukey = user_key or persistence.get_current_identity()[0] or "guest:local"
    if not raw_json or not isinstance(raw_json, str):
        return False, "Empty or invalid JSON backup."
    try:
        parsed = json.loads(raw_json)
    except Exception:
        return False, "Invalid JSON file: could not parse backup."

    if not isinstance(parsed, dict) or not isinstance(parsed.get("reviews"), list):
        return False, "Invalid faculty review backup: expected a JSON object with a 'reviews' list."

    existing = load_faculty_reviews(ukey)
    by_id = {r["review_id"]: r for r in existing}
    imported_count = 0
    for item in parsed["reviews"]:
        norm = _normalize_review(item, ukey)
        if norm is not None:
            by_id[norm["review_id"]] = norm
            imported_count += 1

    _save_faculty_reviews(list(by_id.values()), ukey)
    return True, f"Restored {imported_count} evaluation(s) to {ukey}."
