"""/api/plugins/visualize: the cards the desktop half draws, and whether a desktop half is there to draw them.

Self-contained: Hermes imports this file on its own, not as part of the plugin package.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from fastapi import APIRouter, HTTPException

from hermes_constants import get_hermes_home

router = APIRouter()
CARD_ID = re.compile(r"^[0-9a-f]{12}$")


def _folder() -> Path:
    path = Path(get_hermes_home()) / "plugin-data" / "visualize"
    path.mkdir(parents=True, exist_ok=True)
    return path


@router.get("/card")
def card(id: str) -> dict:
    if not CARD_ID.match(id):
        raise HTTPException(status_code=404, detail="no such card")
    try:
        return json.loads((_folder() / f"{id}.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="no such card") from None


@router.post("/seen")
def seen(gone: bool = False) -> dict:
    """The desktop half says it is loaded; while that is fresh, the tools write `::visualize` lines."""
    mark = _folder() / "desktop-seen"
    if gone:
        mark.unlink(missing_ok=True)
    else:
        mark.touch()
    return {"ok": True}
