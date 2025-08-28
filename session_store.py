# backend/session_store.py
import uuid
from typing import Dict, Any, Optional, List

_sessions: Dict[str, Dict[str, Any]] = {}

def create_session() -> str:
    sid = str(uuid.uuid4())
    _sessions[sid] = {
        "files": [],          # list of {file_id, file_name, source}
        "chat": []            # optional: chat history
    }
    return sid

def get_session(session_id: str) -> Optional[Dict[str, Any]]:
    return _sessions.get(session_id)

def add_file_to_session(session_id: str, file_meta: Dict[str, Any]) -> None:
    s = _sessions.get(session_id)
    if not s:
        return
    if not any(f["file_id"] == file_meta["file_id"] for f in s["files"]):
        s["files"].append(file_meta)

def remove_file_from_session(session_id: str, file_id: str) -> None:
    s = _sessions.get(session_id)
    if not s:
        return
    s["files"] = [f for f in s["files"] if f["file_id"] != file_id]

def add_chat_to_session(session_id: str, role: str, content: str) -> None:
    s = _sessions.get(session_id)
    if not s:
        return
    s["chat"].append({"role": role, "content": content})
