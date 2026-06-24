"""Field capture endpoint (mobile lateral-flow strip sync)."""

from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlmodel import Session

from app.config import settings
from app.database import get_session
from app.deps import require_role
from app.models.case import Case
from app.models.user import Role, User
from app.services.custody_chain import append_block

router = APIRouter(prefix="/field", tags=["field"])

# In-memory store of strip results keyed by sync id (fine for the mock).
_RESULTS: dict[str, dict] = {}


@router.post("/sync")
async def sync(
    session: Session = Depends(get_session),
    user: User = Depends(require_role([Role.field])),
    case_id: int = Form(...),
    image: UploadFile = File(...),
) -> dict:
    """Receive a lateral-flow strip photo and return a binary Y/N + confidence."""
    case = session.get(Case, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")

    raw = await image.read()
    if len(raw) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image exceeds size limit")

    digest = hashlib.sha256(raw).hexdigest()
    # Deterministic mock band-intensity read from the image bytes.
    confidence = round((int(digest[:4], 16) % 1000) / 1000.0, 3)
    positive = confidence >= 0.5
    sync_id = digest[:12]

    path = settings.upload_path / f"strip_{sync_id}.bin"
    path.write_bytes(raw)

    _RESULTS[sync_id] = {
        "sync_id": sync_id,
        "case_id": case_id,
        "result": "positive" if positive else "negative",
        "confidence": confidence,
    }
    append_block(
        session,
        case_id=case_id,
        event_type="field_sync",
        actor_id=user.full_name,
        description=f"Field strip synced ({sync_id}): "
        f"{'positive' if positive else 'negative'} @ {confidence}",
    )
    return _RESULTS[sync_id]


@router.get("/sync/{sync_id}/result")
def sync_result(sync_id: str, _: User = Depends(require_role([Role.field]))) -> dict:
    if sync_id not in _RESULTS:
        raise HTTPException(status_code=404, detail="Sync id not found")
    return _RESULTS[sync_id]
