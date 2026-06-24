"""Tests for the chain-of-custody hash chain."""

from datetime import UTC, datetime

from app.models.custody import CustodyBlock
from app.services.custody_chain import GENESIS_PREV, canonical_ts, compute_hash, verify_chain


def _block(index: int, prev: str, event: str = "evt", actor: str = "tester") -> CustodyBlock:
    ts = datetime(2026, 1, 1, 12, index, 0, tzinfo=UTC)
    desc = f"event {index}"
    h = compute_hash(index, canonical_ts(ts), event, actor, desc, prev)
    return CustodyBlock(
        case_id=1,
        block_index=index,
        event_type=event,
        actor_id=actor,
        description=desc,
        block_hash=h,
        previous_hash=prev,
        timestamp=ts,
    )


def _chain(n: int) -> list[CustodyBlock]:
    blocks, prev = [], GENESIS_PREV
    for i in range(n):
        b = _block(i, prev)
        blocks.append(b)
        prev = b.block_hash
    return blocks


def test_genesis_previous_hash_is_all_zero():
    chain = _chain(1)
    assert chain[0].previous_hash == "0" * 64


def test_valid_chain_verifies():
    result = verify_chain(_chain(4))
    assert result["valid"] is True
    assert result["blocks_verified"] == 4
    assert result["failed_at"] is None


def test_tamper_is_detected_at_correct_block():
    chain = _chain(4)
    chain[2].description = "MUTATED"  # break block 2 without re-hashing
    result = verify_chain(chain)
    assert result["valid"] is False
    assert result["failed_at"] == 2
