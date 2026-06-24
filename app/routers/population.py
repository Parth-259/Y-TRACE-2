"""Population database query + likelihood ratio."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.database import get_session
from app.deps import require_role
from app.models.user import Role, User
from app.schemas import PopulationQuery, PopulationResult
from app.services import lr_engine

router = APIRouter(prefix="/population", tags=["population"])


@router.post("/query", response_model=PopulationResult)
def query(
    body: PopulationQuery,
    session: Session = Depends(get_session),
    _: User = Depends(require_role([Role.scientist, Role.supervisor])),
) -> PopulationResult:
    result = lr_engine.compute_lr(
        session,
        haplotype=body.haplotype,
        region=body.region or None,
        language_group=body.language_group or None,
    )
    return PopulationResult(**result)
