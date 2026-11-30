"""
Database-Free Multi-User Persistence & Authentication Engine for Engineering Story Labs.

Architecture:
- Uses browser window.localStorage (via local_storage_bridge) for persistent,
  user-specific learning progress and browser-local account profiles.
- Uses Streamlit st.session_state strictly for temporary UI interactions and
  current-session hydration.
- Every user has an independent storage namespace:
    * Authenticated user: 'esl_v1:progress:user:<username>'
    * Guest session:      'esl_v1:progress:guest:<unique_browser_guest_id>'
- Zero databases (no SQLite, PostgreSQL, Supabase, or Firebase).

LIMITATIONS (Browser LocalStorage):
- Progress is stored locally in the user's current browser for this origin.
- Does NOT provide cross-device synchronization or server-side multi-user
  cloud persistence. Clearing browser site data removes local progress.
- Use the built-in JSON Export / Import backup controls to transfer progress
  across browsers or devices.
"""

import copy
import datetime
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import streamlit as st
import streamlit.components.v1 as components

from local_storage_bridge import local_storage_bridge

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LEGACY_PROGRESS_FILE = os.path.join(BASE_DIR, "platform_progress.json")

SUBJECT_IDS = ("dbms", "ai", "se", "cloud", "oop", "dsa", "sd", "ip")
USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")
_PBKDF2_ITERS = 260_000
_AUTH_RATE_LOCK = threading.Lock()
_AUTH_FAIL_TRACKER: Dict[str, Tuple[int, float]] = {}

LS_PREFIX = "esl_v1:"
LS_REGISTRY_KEY = f"{LS_PREFIX}registry"
LS_ACTIVE_USER_KEY = f"{LS_PREFIX}active_user"
LS_GUEST_ID_KEY = f"{LS_PREFIX}guest_id"
LS_PROGRESS_PREFIX = f"{LS_PREFIX}progress:"
EXPORT_SCHEMA_VERSION = "esl_progress_v1"

# Ephemeral process secret for HMAC session tokens (no disk/DB secret file needed)
_PROCESS_SECRET: Optional[bytes] = None

# In-memory fallback store used strictly in headless unit tests (outside Streamlit)
_MEMORY_STORE: Dict[str, Any] = {
    "registry": {},
    "progress": {},
}

DEFAULT_STATE: Dict[str, Any] = {
    "completed": {sid: [] for sid in SUBJECT_IDS},
    "active_modules": {},
    "completed_modules": [],
    "solved_challenges": [],
    "bookmarks": [],
    "xp": {sid: 0 for sid in SUBJECT_IDS},
    "last_activity": None,
    "notes": {},
}

# Temporary UI interaction key prefixes cleared on account switch
_TRANSIENT_UI_PREFIXES = (
    "active_mod_",
    "mcq_",
    "quiz_",
    "code_",
    "submitted_",
    "eval_",
    "lab_",
    "notebook_",
    "concept_",
    "case_jumper_",
    "fr_",
)


def _has_streamlit_context() -> bool:
    """Returns True when running inside an active Streamlit ScriptRunContext."""
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        return get_script_run_ctx() is not None
    except Exception:
        return False


def get_auth_mode() -> str:
    """Returns active deployment auth mode: 'local', 'multiuser', or 'required'."""
    mode = (os.environ.get("PLATFORM_AUTH_MODE") or "multiuser").strip().lower()
    return mode if mode in ("local", "multiuser", "required") else "multiuser"


def _get_secret_key() -> bytes:
    global _PROCESS_SECRET
    env_key = os.environ.get("PLATFORM_SECRET_KEY", "").strip()
    if len(env_key) >= 16:
        return env_key.encode("utf-8")
    if _PROCESS_SECRET is None:
        _PROCESS_SECRET = secrets.token_bytes(32)
    return _PROCESS_SECRET


def get_progress_storage_key(user_key: str) -> str:
    """Returns the isolated browser localStorage key for a given user namespace."""
    return f"{LS_PROGRESS_PREFIX}{user_key}"


def _normalize_state(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Validates and sanitizes persisted state, safely recovering from corrupted fields."""
    out = copy.deepcopy(DEFAULT_STATE)
    if not isinstance(data, dict):
        return out

    comp = data.get("completed")
    if isinstance(comp, dict):
        for sid in SUBJECT_IDS:
            vals = comp.get(sid, [])
            if isinstance(vals, (list, set, tuple)):
                clean_ids = []
                for v in vals:
                    if isinstance(v, bool):
                        continue
                    if isinstance(v, (int, float)) or (isinstance(v, str) and v.strip().isdigit()):
                        clean_ids.append(int(v))
                out["completed"][sid] = sorted(set(clean_ids))

    xp = data.get("xp")
    if isinstance(xp, dict):
        for sid in SUBJECT_IDS:
            try:
                out["xp"][sid] = max(0, int(xp.get(sid, 0)))
            except (TypeError, ValueError):
                out["xp"][sid] = 0

    if isinstance(data.get("active_modules"), dict):
        out["active_modules"] = {
            str(k): max(1, int(v))
            for k, v in data["active_modules"].items()
            if isinstance(v, (int, float)) and not isinstance(v, bool)
        }

    if isinstance(data.get("completed_modules"), list):
        out["completed_modules"] = sorted({str(x) for x in data["completed_modules"] if x is not None})

    if isinstance(data.get("solved_challenges"), list):
        out["solved_challenges"] = sorted({str(x) for x in data["solved_challenges"] if x is not None})

    if isinstance(data.get("bookmarks"), list):
        out["bookmarks"] = sorted({str(x) for x in data["bookmarks"] if ":" in str(x)})

    last_act = data.get("last_activity")
    if isinstance(last_act, dict) and isinstance(last_act.get("subject"), str):
        try:
            out["last_activity"] = {
                "subject": str(last_act["subject"]),
                "case_id": int(last_act.get("case_id", 0)),
                "module": max(1, int(last_act.get("module", 1))),
            }
        except (TypeError, ValueError):
            out["last_activity"] = None

    if isinstance(data.get("notes"), dict):
        out["notes"] = {str(k): str(v) for k, v in data["notes"].items() if v is not None}

    return out


def safe_parse_progress_json(raw_json: Optional[str]) -> Tuple[Dict[str, Any], Optional[str]]:
    """Safely parses a raw localStorage JSON string, returning (state, warning_or_none)."""
    if not raw_json or not isinstance(raw_json, str) or not raw_json.strip():
        return copy.deepcopy(DEFAULT_STATE), None
    try:
        parsed = json.loads(raw_json)
        if not isinstance(parsed, dict):
            return copy.deepcopy(DEFAULT_STATE), "Corrupted local progress format detected; initialized clean state."
        return _normalize_state(parsed), None
    except Exception:
        return copy.deepcopy(DEFAULT_STATE), "Corrupted local progress JSON detected; safely reset to clean state."


def _queue_ls_write(key: str, value: Optional[str]) -> None:
    """Queues a localStorage write/delete operation for the active Streamlit session."""
    if not _has_streamlit_context():
        return
    pending: List[Dict[str, Optional[str]]] = st.session_state.setdefault("_ls_pending_writes", [])
    # Deduplicate same key in current batch, keeping latest value
    pending = [op for op in pending if op.get("key") != key]
    pending.append({"key": key, "value": value})
    st.session_state["_ls_pending_writes"] = pending


def sync_browser_storage() -> None:
    """
    Hydrates user identity, local registry, and active progress from browser localStorage,
    and flushes any pending writes queued during the previous rerun.
    """
    if not _has_streamlit_context():
        return

    explicit_user_key = None
    if st.session_state.get("auth_token"):
        verified = verify_session_token(st.session_state["auth_token"])
        if verified and verified.startswith("user:"):
            explicit_user_key = verified
    elif st.session_state.get("_ls_guest_id"):
        explicit_user_key = f"guest:{st.session_state['_ls_guest_id']}"

    pending_writes = list(st.session_state.get("_ls_pending_writes", []))
    read_nonce = int(st.session_state.get("_ls_read_nonce", 0))

    bridge_val = local_storage_bridge(
        active_user_key=explicit_user_key,
        write_ops=pending_writes,
        read_nonce=read_nonce,
        key="esl_local_storage_bridge",
    )

    if pending_writes and isinstance(bridge_val, dict) and bridge_val.get("ready"):
        st.session_state["_ls_pending_writes"] = []

    if not isinstance(bridge_val, dict) or not bridge_val.get("ready"):
        return

    st.session_state["_ls_storage_available"] = bool(bridge_val.get("storage_available", True))
    if bridge_val.get("write_error"):
        st.session_state["_ls_warning"] = f"Browser storage write warning: {bridge_val['write_error']}"

    guest_id = str(bridge_val.get("guest_id") or "").strip()
    if guest_id:
        st.session_state["_ls_guest_id"] = guest_id

    # Hydrate local account registry
    reg_raw = bridge_val.get("registry_raw")
    if isinstance(reg_raw, str) and reg_raw.strip():
        try:
            reg_parsed = json.loads(reg_raw)
            if isinstance(reg_parsed, dict):
                st.session_state["_ls_registry"] = reg_parsed
        except Exception:
            st.session_state.setdefault("_ls_registry", {})
    else:
        st.session_state.setdefault("_ls_registry", {})

    # Restore authenticated user across page refresh if session token wasn't in RAM yet
    if not st.session_state.get("auth_token") and not st.session_state.get("_explicit_logout"):
        ls_active = bridge_val.get("active_user")
        if isinstance(ls_active, str) and USERNAME_RE.match(ls_active.strip().lower()):
            uname = ls_active.strip().lower()
            st.session_state["auth_username"] = uname
            st.session_state["auth_token"] = issue_session_token(f"user:{uname}")

    resolved_key = bridge_val.get("resolved_user_key")
    if isinstance(resolved_key, str) and resolved_key:
        ls_cache = st.session_state.setdefault("_ls_progress_cache", {})
        # Only hydrate from browser if not already dirty/loaded for this user key
        if resolved_key not in ls_cache or st.session_state.get("_ls_force_hydrate"):
            parsed_state, warn = safe_parse_progress_json(bridge_val.get("progress_raw"))
            ls_cache[resolved_key] = parsed_state
            st.session_state.pop("_ls_force_hydrate", None)
            if warn:
                st.session_state["_ls_warning"] = warn

        fac_cache = st.session_state.setdefault("_ls_faculty_reviews_cache", {})
        if resolved_key not in fac_cache or st.session_state.get("_ls_faculty_force_hydrate"):
            fac_raw = bridge_val.get("faculty_reviews_raw")
            fac_cache[resolved_key] = fac_raw if isinstance(fac_raw, str) else ""
            st.session_state.pop("_ls_faculty_force_hydrate", None)


def flush_pending_writes() -> None:
    """
    Flushes any writes queued mid-run (without st.rerun) directly to window.localStorage
    at the end of the Streamlit render pass.
    """
    if not _has_streamlit_context():
        return
    pending = st.session_state.get("_ls_pending_writes")
    if not pending:
        return
    ops_json = json.dumps(pending)
    nonce = secrets.token_hex(4)
    components.html(
        f"""
        <!-- ls-flush:{nonce} -->
        <script>
        (function() {{
          try {{
            var ops = {ops_json};
            for (var i = 0; i < ops.length; i++) {{
              var op = ops[i];
              if (op && typeof op.key === "string") {{
                if (op.value === null || op.value === undefined) {{
                  window.parent.localStorage.removeItem(op.key);
                }} else {{
                  window.parent.localStorage.setItem(op.key, String(op.value));
                }}
              }}
            }}
          }} catch (e) {{}}
        }})();
        </script>
        """,
        height=0,
    )
    st.session_state["_ls_pending_writes"] = []


def _hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERS)
    return f"pbkdf2_sha256${_PBKDF2_ITERS}${salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    try:
        alg, iters_s, salt_hex, hash_hex = stored_hash.split("$", 3)
        if alg != "pbkdf2_sha256":
            return False
        iters = int(iters_s)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def issue_session_token(user_key: str, ttl_seconds: int = 7 * 86400) -> str:
    exp = int(time.time()) + ttl_seconds
    payload = f"{user_key}|{exp}"
    sig = hmac.new(_get_secret_key(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}|{sig}"


def verify_session_token(token: str) -> Optional[str]:
    try:
        user_key, exp_s, sig = str(token).rsplit("|", 2)
        if int(exp_s) < int(time.time()):
            return None
        payload = f"{user_key}|{exp_s}"
        expected = hmac.new(_get_secret_key(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
        if hmac.compare_digest(sig, expected):
            return user_key
    except Exception:
        return None
    return None


def _get_registry() -> Dict[str, Dict[str, Any]]:
    if _has_streamlit_context():
        return st.session_state.setdefault("_ls_registry", {})
    return _MEMORY_STORE["registry"]


def _save_registry(registry: Dict[str, Dict[str, Any]]) -> None:
    if _has_streamlit_context():
        st.session_state["_ls_registry"] = registry
        _queue_ls_write(LS_REGISTRY_KEY, json.dumps(registry))
    else:
        _MEMORY_STORE["registry"] = registry


def list_registered_users() -> List[str]:
    """Returns sorted usernames registered in this browser's LocalStorage."""
    return sorted(_get_registry().keys())


def register_user(username: str, password: str) -> Tuple[bool, str]:
    uname = (username or "").strip().lower()
    if not USERNAME_RE.match(uname):
        return False, "Username must be 3-32 characters (letters, digits, '.', '_', '-')."
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if len(password) > 128:
        return False, "Password exceeds 128 character limit."

    reg = _get_registry()
    if uname in reg:
        return False, "That username is already registered in this browser."

    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    reg[uname] = {
        "pw_hash": _hash_password(password),
        "created_at": now,
        "last_login": now,
    }
    _save_registry(reg)
    return True, uname


def authenticate_user(username: str, password: str) -> Tuple[bool, str]:
    uname = (username or "").strip().lower()
    if not USERNAME_RE.match(uname) or not password or len(password) > 128:
        return False, "Invalid username or password format."

    now_ts = time.time()
    with _AUTH_RATE_LOCK:
        fails, locked_until = _AUTH_FAIL_TRACKER.get(uname, (0, 0.0))
        if now_ts < locked_until:
            wait_s = int(locked_until - now_ts) + 1
            return False, f"Too many failed attempts for this account. Retry in {wait_s}s."

    reg = _get_registry()
    user_rec = reg.get(uname)
    if not user_rec or not _verify_password(password, user_rec.get("pw_hash", "")):
        with _AUTH_RATE_LOCK:
            fails, _ = _AUTH_FAIL_TRACKER.get(uname, (0, 0.0))
            fails += 1
            if fails >= 5:
                _AUTH_FAIL_TRACKER[uname] = (0, now_ts + 30.0)
            else:
                _AUTH_FAIL_TRACKER[uname] = (fails, 0.0)
        return False, "Invalid username or password."

    with _AUTH_RATE_LOCK:
        _AUTH_FAIL_TRACKER.pop(uname, None)
    user_rec["last_login"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    _save_registry(reg)
    return True, uname


def _clear_transient_ui_state() -> None:
    """Clears temporary UI interaction state so account switching never leaks prior user data."""
    if not _has_streamlit_context():
        return
    for key in list(st.session_state.keys()):
        if key.startswith(_TRANSIENT_UI_PREFIXES):
            del st.session_state[key]
    for key in (
        "completed",
        "active_modules",
        "completed_modules",
        "solved_challenges",
        "bookmarks",
        "xp",
        "last_activity",
        "notes",
        "nav_case",
        "platform_initialized",
        "_loaded_user_key",
        "_last_scroll_route",
    ):
        st.session_state.pop(key, None)


def set_authenticated_user(username: Optional[str]) -> None:
    """Switches active workspace identity cleanly without exposing prior user data."""
    _clear_transient_ui_state()
    if username:
        uname = username.strip().lower()
        st.session_state["auth_username"] = uname
        st.session_state["auth_token"] = issue_session_token(f"user:{uname}")
        st.session_state.pop("_explicit_logout", None)
        _queue_ls_write(LS_ACTIVE_USER_KEY, uname)
    else:
        st.session_state.pop("auth_username", None)
        st.session_state.pop("auth_token", None)
        st.session_state["_explicit_logout"] = True
        _queue_ls_write(LS_ACTIVE_USER_KEY, None)

    st.session_state["_ls_force_hydrate"] = True
    st.session_state["_ls_faculty_force_hydrate"] = True
    st.session_state["_ls_read_nonce"] = int(st.session_state.get("_ls_read_nonce", 0)) + 1
    init_progress()


def get_current_identity() -> Tuple[Optional[str], str, bool]:
    """Returns (user_key, display_label, is_authenticated)."""
    if not _has_streamlit_context():
        return "guest:test", "Guest Session", False

    token = st.session_state.get("auth_token")
    if token:
        verified = verify_session_token(token)
        if verified and verified.startswith("user:"):
            uname = verified.split(":", 1)[1]
            return verified, f"@{uname}", True
        st.session_state.pop("auth_token", None)
        st.session_state.pop("auth_username", None)

    if get_auth_mode() == "required":
        return None, "Sign In Required", False

    guest_id = st.session_state.get("_ls_guest_id") or st.session_state.get("_guest_workspace_id")
    if not guest_id:
        guest_id = secrets.token_hex(8)
        st.session_state["_guest_workspace_id"] = guest_id
    return f"guest:{guest_id}", "Guest Session", False


def load_user_progress(user_key: Optional[str] = None) -> Dict[str, Any]:
    ukey = user_key or get_current_identity()[0]
    if not ukey:
        return copy.deepcopy(DEFAULT_STATE)

    if _has_streamlit_context():
        ls_cache = st.session_state.setdefault("_ls_progress_cache", {})
        if ukey in ls_cache:
            return _normalize_state(ls_cache[ukey])
        return copy.deepcopy(DEFAULT_STATE)

    raw = _MEMORY_STORE["progress"].get(get_progress_storage_key(ukey))
    if isinstance(raw, str):
        state, _ = safe_parse_progress_json(raw)
        return state
    return copy.deepcopy(DEFAULT_STATE)


def save_user_progress(data: Dict[str, Any], user_key: Optional[str] = None) -> None:
    ukey = user_key or get_current_identity()[0]
    if not ukey:
        return
    clean = _normalize_state(data)
    serialized = json.dumps(clean)

    if _has_streamlit_context():
        ls_cache = st.session_state.setdefault("_ls_progress_cache", {})
        ls_cache[ukey] = clean
        _queue_ls_write(get_progress_storage_key(ukey), serialized)
    else:
        _MEMORY_STORE["progress"][get_progress_storage_key(ukey)] = serialized


def export_user_progress_json(user_key: Optional[str] = None) -> str:
    """Exports the active user's validated progress as a portable JSON backup string."""
    ukey = user_key or get_current_identity()[0] or "guest:unknown"
    state = load_user_progress(ukey)
    payload = {
        "schema": EXPORT_SCHEMA_VERSION,
        "user_key": ukey,
        "exported_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "state": state,
    }
    return json.dumps(payload, indent=2)


def import_user_progress_json(raw_json: str, user_key: Optional[str] = None) -> Tuple[bool, str]:
    """Validates and restores a JSON backup strictly into the target user's namespace."""
    ukey = user_key or get_current_identity()[0]
    if not ukey:
        return False, "No active user workspace to import into."
    if not raw_json or not isinstance(raw_json, str):
        return False, "Empty or invalid backup file."
    try:
        parsed = json.loads(raw_json)
    except Exception:
        return False, "Invalid JSON file: could not parse backup."

    if not isinstance(parsed, dict):
        return False, "Invalid backup structure: expected a JSON object."

    if "state" in parsed:
        if not isinstance(parsed["state"], dict):
            return False, "Invalid backup structure: 'state' must be an object."
        candidate = parsed["state"]
    else:
        candidate = parsed

    required_keys = {"completed", "xp", "active_modules"}
    if not any(k in candidate for k in required_keys):
        return False, "Backup JSON does not contain recognized Engineering Story Labs progress fields."

    normalized = _normalize_state(candidate)
    save_user_progress(normalized, ukey)

    if _has_streamlit_context():
        st.session_state.pop("platform_initialized", None)
        st.session_state.pop("_loaded_user_key", None)
        init_progress()

    return True, f"Progress restored to {ukey}."


def init_progress() -> None:
    ukey, _, _ = get_current_identity()
    if not st.session_state.get("platform_initialized") or st.session_state.get("_loaded_user_key") != ukey:
        disk_data = load_user_progress(ukey)
        st.session_state["completed"] = {k: set(v) for k, v in disk_data["completed"].items()}
        st.session_state["active_modules"] = dict(disk_data["active_modules"])
        st.session_state["completed_modules"] = set(disk_data.get("completed_modules", []))
        st.session_state["solved_challenges"] = set(disk_data.get("solved_challenges", []))
        st.session_state["bookmarks"] = set(disk_data.get("bookmarks", []))
        st.session_state["xp"] = dict(disk_data["xp"])
        st.session_state["last_activity"] = disk_data.get("last_activity")
        st.session_state["notes"] = dict(disk_data.get("notes", {}))
        st.session_state["_loaded_user_key"] = ukey
        st.session_state["platform_initialized"] = True


def save_progress() -> None:
    if not st.session_state.get("platform_initialized"):
        return
    ukey = st.session_state.get("_loaded_user_key") or get_current_identity()[0]
    disk_data = {
        "completed": {k: sorted(list(v)) for k, v in st.session_state["completed"].items()},
        "active_modules": st.session_state["active_modules"],
        "completed_modules": sorted(list(st.session_state.get("completed_modules", set()))),
        "solved_challenges": sorted(list(st.session_state.get("solved_challenges", set()))),
        "bookmarks": sorted(list(st.session_state.get("bookmarks", set()))),
        "xp": st.session_state["xp"],
        "last_activity": st.session_state.get("last_activity"),
        "notes": st.session_state.get("notes", {}),
    }
    save_user_progress(disk_data, ukey)


def is_case_bookmarked(subject_id: str, case_id: int) -> bool:
    init_progress()
    return f"{subject_id}:{case_id}" in st.session_state.get("bookmarks", set())


def toggle_bookmark(subject_id: str, case_id: int) -> bool:
    init_progress()
    bset = st.session_state.setdefault("bookmarks", set())
    bkey = f"{subject_id}:{case_id}"
    if bkey in bset:
        bset.remove(bkey)
        added = False
    else:
        bset.add(bkey)
        added = True
    save_progress()
    return added


def get_active_module(subject_id: str, case_id: int) -> int:
    init_progress()
    key = f"{subject_id}_{case_id}"
    return st.session_state["active_modules"].get(key, 1)


def set_active_module(subject_id: str, case_id: int, module_num: int) -> None:
    init_progress()
    key = f"{subject_id}_{case_id}"
    st.session_state["active_modules"][key] = module_num
    st.session_state["last_activity"] = {"subject": subject_id, "case_id": case_id, "module": module_num}
    save_progress()


def complete_module(subject_id: str, case_id: int, current_module: int, total_modules: int) -> None:
    init_progress()
    next_mod = min(current_module + 1, total_modules)
    key = f"{subject_id}_{case_id}"
    st.session_state["active_modules"][key] = max(st.session_state["active_modules"].get(key, 1), next_mod)

    mod_key = f"{subject_id}_{case_id}_m{current_module}"
    completed_mods = st.session_state.setdefault("completed_modules", set())
    if mod_key not in completed_mods:
        completed_mods.add(mod_key)
        st.session_state["xp"][subject_id] = st.session_state["xp"].get(subject_id, 0) + 50

    if current_module == total_modules:
        st.session_state["completed"].setdefault(subject_id, set()).add(case_id)

    st.session_state["last_activity"] = {"subject": subject_id, "case_id": case_id, "module": next_mod}
    save_progress()


def has_solved_challenge(challenge_key: str) -> bool:
    init_progress()
    return challenge_key in st.session_state.get("solved_challenges", set())


def award_challenge_xp(subject_id: str, amount: int = 15, challenge_key: str = None) -> bool:
    init_progress()
    solved = st.session_state.setdefault("solved_challenges", set())
    if challenge_key:
        if challenge_key in solved:
            return False
        solved.add(challenge_key)
    st.session_state["xp"][subject_id] = st.session_state["xp"].get(subject_id, 0) + amount
    save_progress()
    return True


def get_case_status(subject_id: str, case_id: int, total_modules: int = 4) -> Tuple[str, str, int]:
    init_progress()
    completed_set = st.session_state["completed"].get(subject_id, set())
    if case_id in completed_set:
        return "Completed", "completed", total_modules

    active_mod = get_active_module(subject_id, case_id)
    if active_mod > 1:
        return f"In Progress · M{active_mod}", "progress", active_mod

    return "Unstarted", "locked", 1


def get_subject_stats(subject_id: str, total_cases: int) -> Tuple[int, int, int, int]:
    init_progress()
    completed = len(st.session_state["completed"].get(subject_id, set()))
    xp = st.session_state["xp"].get(subject_id, 0)
    pct = int((completed / max(1, total_cases)) * 100)
    return completed, total_cases, pct, xp


def get_global_stats(all_subjects: list) -> Dict[str, Any]:
    init_progress()
    total_cases = 0
    total_completed = 0
    total_xp = sum(st.session_state["xp"].values())

    for s in all_subjects:
        sid = s["meta"]["id"]
        cnt = len(s["stories"])
        total_cases += cnt
        total_completed += len(st.session_state["completed"].get(sid, set()))

    global_pct = int((total_completed / max(1, total_cases)) * 100)

    if total_xp >= 4000:
        rank = "Principal Architect"
    elif total_xp >= 2000:
        rank = "Staff Engineer"
    elif total_xp >= 1000:
        rank = "Senior Engineer"
    elif total_xp >= 400:
        rank = "Systems Engineer II"
    elif total_xp >= 100:
        rank = "Associate Engineer"
    else:
        rank = "Apprentice"

    return {
        "total_cases": total_cases,
        "total_completed": total_completed,
        "global_pct": global_pct,
        "total_xp": total_xp,
        "rank": rank,
        "last_activity": st.session_state.get("last_activity"),
    }


def reset_subject_progress(subject_id: str) -> None:
    init_progress()
    st.session_state["completed"][subject_id] = set()
    st.session_state["xp"][subject_id] = 0

    prefix = f"{subject_id}_"
    for k in list(st.session_state["active_modules"].keys()):
        if k.startswith(prefix):
            del st.session_state["active_modules"][k]
    st.session_state["completed_modules"] = {
        k for k in st.session_state.get("completed_modules", set()) if not k.startswith(prefix)
    }
    st.session_state["solved_challenges"] = {
        k for k in st.session_state.get("solved_challenges", set()) if not k.startswith(prefix)
    }
    st.session_state["bookmarks"] = {
        k for k in st.session_state.get("bookmarks", set()) if not k.startswith(f"{subject_id}:")
    }

    save_progress()


def reset_all_progress() -> None:
    init_progress()
    for sid in SUBJECT_IDS:
        st.session_state["completed"][sid] = set()
        st.session_state["xp"][sid] = 0
    st.session_state["active_modules"] = {}
    st.session_state["completed_modules"] = set()
    st.session_state["solved_challenges"] = set()
    st.session_state["bookmarks"] = set()
    st.session_state["last_activity"] = None
    st.session_state["notes"] = {}
    save_progress()
