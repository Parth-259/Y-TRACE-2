"""Case CRUD."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, func, select

from app.database import get_session
from app.deps import get_current_user, require_role
from app.models.case import Case, CaseStatus
from app.models.user import Role, User
from app.schemas import CaseCreate, CaseOut, CaseUpdate
from app.services.custody_chain import append_block

router = APIRouter(prefix="/cases", tags=["cases"])


def next_case_number(session: Session, lab: str = "DEL") -> str:
    year = datetime.now(UTC).year
    count = session.exec(select(func.count()).select_from(Case)).one()
    return f"YTI/{year}/{lab}/{count + 1:03d}"


@router.get("", response_model=list[CaseOut])
def list_cases(
    session: Session = Depends(get_session), _: User = Depends(get_current_user)
) -> list[Case]:
    return session.exec(select(Case).order_by(Case.created_at.desc())).all()


@router.post("", response_model=CaseOut)
def create_case(
    body: CaseCreate,
    session: Session = Depends(get_session),
    user: User = Depends(require_role([Role.scientist, Role.supervisor])),
) -> Case:
    case = Case(
        case_number=body.case_number or next_case_number(session),
        title=body.title,
        description=body.description,
        status=CaseStatus.open,
        created_by=user.id,
    )
    session.add(case)
    session.commit()
    session.refresh(case)
    append_block(
        session,
        case_id=case.id,
        event_type="case_opened",
        actor_id=user.full_name,
        description=f"Case {case.case_number} opened",
    )
    return case


@router.get("/{case_id}", response_model=CaseOut)
def get_case(
    case_id: int, session: Session = Depends(get_session), _: User = Depends(get_current_user)
) -> Case:
    case = session.get(Case, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


@router.patch("/{case_id}", response_model=CaseOut)
def update_case(
    case_id: int,
    body: CaseUpdate,
    session: Session = Depends(get_session),
    _: User = Depends(require_role([Role.scientist, Role.supervisor])),
) -> Case:
    case = session.get(Case, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(case, field, value)
    case.updated_at = datetime.now(UTC)
    session.add(case)
    session.commit()
    session.refresh(case)
    return case
