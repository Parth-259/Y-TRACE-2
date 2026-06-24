"""Court-ready report record."""

from datetime import UTC, datetime
from enum import Enum

from sqlmodel import Field, SQLModel


class ReportStatus(str, Enum):
    draft = "draft"
    ready = "ready"
    filed = "filed"


class Report(SQLModel, table=True):
    __tablename__ = "reports"

    id: int | None = Field(default=None, primary_key=True)
    case_id: int = Field(foreign_key="cases.id", index=True)
    analysis_run_id: int = Field(foreign_key="analysis_runs.id")
    status: ReportStatus = Field(default=ReportStatus.draft)
    supervisor_id: int | None = Field(default=None, foreign_key="users.id")
    signed_at: datetime | None = None
    pdf_path: str | None = None
    court_receipt_id: str | None = None
    filed_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
