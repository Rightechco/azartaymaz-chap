from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(include_in_schema=False)
_INDEX_PATH = Path(__file__).parent / "index.html"


@router.get("/", response_class=HTMLResponse)
async def live_console() -> HTMLResponse:
    return HTMLResponse(_INDEX_PATH.read_text(encoding="utf-8"))
