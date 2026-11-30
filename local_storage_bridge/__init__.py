"""Zero-dependency bidirectional Streamlit component for browser localStorage."""

import os
from typing import Any, Dict, List, Optional
import streamlit.components.v1 as components

_COMPONENT_DIR = os.path.dirname(os.path.abspath(__file__))
_local_storage_component = components.declare_component(
    "local_storage_bridge",
    path=_COMPONENT_DIR,
)


def local_storage_bridge(
    active_user_key: Optional[str] = None,
    write_ops: Optional[List[Dict[str, Optional[str]]]] = None,
    read_nonce: int = 0,
    key: str = "esl_local_storage_bridge",
) -> Optional[Dict[str, Any]]:
    """
    Synchronizes browser window.localStorage with Streamlit Python state.

    Parameters
    ----------
    active_user_key:
        Target user namespace (e.g. 'user:alice' or 'guest:<id>').
        When None, the bridge resolves 'esl_v1:active_user' or 'esl_v1:guest_id'.
    write_ops:
        List of {'key': str, 'value': Optional[str]} operations to apply atomically.
        A None value removes the key from localStorage.
    read_nonce:
        Incremented on account switch / import / reset to force a fresh read response.
    """
    return _local_storage_component(
        active_user_key=active_user_key,
        write_ops=write_ops or [],
        read_nonce=read_nonce,
        default=None,
        key=key,
    )
