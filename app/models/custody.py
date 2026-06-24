"""Chain-of-custody block (deterministic SHA-256 hash chain)."""

from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class CustodyBlock(SQLModel, table=True):
    __tablename__ = "custody_blocks"

    id: int | None = Field(default=None, primary_key=True)
    case_id: int = Field(foreign_key="cases.id", index=True)
    block_index: int
    event_type: str  # e.g. "sample_received", "analysis_run", "report_generated", "court_filed"
    actor_id: str
    description: str
    block_hash: str
    previous_hash: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
