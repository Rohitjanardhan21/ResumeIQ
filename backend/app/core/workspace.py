import hashlib
import re

from fastapi import Header, HTTPException

_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{32,128}$")


def get_workspace_id(
    workspace_token: str = Header(..., alias="X-Workspace-Token"),
) -> str:
    if not _TOKEN_RE.fullmatch(workspace_token):
        raise HTTPException(status_code=401, detail="Invalid workspace token")
    return hashlib.sha256(workspace_token.encode("utf-8")).hexdigest()
