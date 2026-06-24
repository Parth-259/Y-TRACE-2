"""Chain-of-custody: deterministic SHA-256 hash chain.

Each block commits to its own content plus the previous block's hash, so any
retroactive edit breaks every downstream hash. The verifier is strictly
read-only — it never mutates the database.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from sqlmodel import Session, select

from app.models.custody import CustodyBlock

GENESIS_PREV = "0" * 64


def canonical_ts(dt: datetime) -> str:
    """Timezone-stable timestamp string.

    SQLite drops tzinfo on round-trip, so we hash a naive-UTC ISO string that is
    identical whether the value is read fresh or back out of the database.
    """
    return dt.replace(tzinfo=None).isoformat()


def compute_hash(
    block_index: int,
    timestamp: str,
    event_type: str,
    actor_id: str,
    description: str,
    previous_hash: str,
) -> str:
    payload = f"{block_index}|{timestamp}|{event_type}|{actor_id}|{description}|{previous_hash}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def append_block(
    session: Session,
    case_id: int,
    event_type: str,
    actor_id: str,
    description: str,
) -> CustodyBlock:
    """Create and persist the next block in a case's custody chain."""
    existing = session.exec(
        select(CustodyBlock)
        .where(CustodyBlock.case_id == case_id)
        .order_by(CustodyBlock.block_index)
    ).all()
    block_index = len(existing)
    previous_hash = existing[-1].block_hash if existing else GENESIS_PREV

    ts = datetime.now(UTC)
    block_hash = compute_hash(
        block_index, canonical_ts(ts), event_type, actor_id, description, previous_hash
    )
    block = CustodyBlock(
        case_id=case_id,
        block_index=block_index,
        event_type=event_type,
        actor_id=actor_id,
        description=description,
        block_hash=block_hash,
        previous_hash=previous_hash,
        timestamp=ts,
    )
    session.add(block)
    session.commit()
    session.refresh(block)
    return block


def verify_chain(blocks: list[CustodyBlock]) -> dict:
    """Re-hash every block from genesis; report first tampered index if any.

    Pure function: takes an ordered list of blocks and returns a verdict. Does
    not touch the session or DB.
    """
    ordered = sorted(blocks, key=lambda b: b.block_index)
    prev = GENESIS_PREV
    for b in ordered:
        expected = compute_hash(
            b.block_index, canonical_ts(b.timestamp), b.event_type, b.actor_id, b.description, prev
        )
        if b.previous_hash != prev or b.block_hash != expected:
            return {
                "valid": False,
                "blocks_verified": b.block_index,
                "total_blocks": len(ordered),
                "failed_at": b.block_index,
            }
        prev = b.block_hash
    return {
        "valid": True,
        "blocks_verified": len(ordered),
        "total_blocks": len(ordered),
        "failed_at": None,
    }
