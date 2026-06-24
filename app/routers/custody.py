"""Chain-of-custody ledger endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.database import get_session
from app.deps import get_current_user, require_role
from app.models.custody import CustodyBlock
from app.models.user import Role, User
from app.schemas import CustodyBlockOut, CustodyEventCreate, VerifyResult
from app.services.custody_chain import append_block, verify_chain

router = APIRouter(prefix="/custody", tags=["custody"])


def _blocks(session: Session, case_id: int) -> list[CustodyBlock]:
    return session.exec(
        select(CustodyBlock)
        .where(CustodyBlock.case_id == case_id)
        .order_by(CustodyBlock.block_index)
    ).all()


@router.get("/{case_id}", response_model=list[CustodyBlockOut])
def list_blocks(
    case_id: int, session: Session = Depends(get_session), _: User = Depends(get_current_user)
) -> list[CustodyBlock]:
    return _blocks(session, case_id)


@router.post("/{case_id}", response_model=CustodyBlockOut)
def add_event(
    case_id: int,
    body: CustodyEventCreate,
    session: Session = Depends(get_session),
    user: User = Depends(require_role([Role.scientist, Role.supervisor])),
) -> CustodyBlock:
    return append_block(
        session,
        case_id=case_id,
        event_type=body.event_type,
        actor_id=user.full_name,
        description=body.description,
    )


@router.get("/{case_id}/verify", response_model=VerifyResult)
def verify(
    case_id: int, session: Session = Depends(get_session), _: User = Depends(get_current_user)
) -> VerifyResult:
    # Read-only: verify_chain never mutates state.
    return VerifyResult(**verify_chain(_blocks(session, case_id)))
