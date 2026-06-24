"""Case, Sample, and AnalysisRun models."""

from datetime import UTC, datetime
from enum import Enum

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class CaseStatus(str, Enum):
    open = "open"
    active = "active"
    closed = "closed"
    filed = "filed"


class SampleType(str, Enum):
    blood = "blood"
    saliva = "saliva"
    semen = "semen"
    touch = "touch"
    swab = "swab"


class RunStatus(str, Enum):
    queued = "queued"
    running = "running"
    complete = "complete"
    failed = "failed"


class Case(SQLModel, table=True):
    __tablename__ = "cases"

    id: int | None = Field(default=None, primary_key=True)
    case_number: str = Field(index=True, unique=True)  # YTI/YYYY/LAB/NNN
    title: str
    description: str = ""
    status: CaseStatus = Field(default=CaseStatus.open)
    created_by: int = Field(foreign_key="users.id")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Sample(SQLModel, table=True):
    __tablename__ = "samples"

    id: int | None = Field(default=None, primary_key=True)
    case_id: int = Field(foreign_key="cases.id", index=True)
    sample_type: SampleType = Field(default=SampleType.blood)
    collection_date: datetime = Field(default_factory=lambda: datetime.now(UTC))
    collection_location: str = ""
    collector_id: str = ""
    fta_card_id: str = ""
    storage_condition: str = "−20°C"
    file_path: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AnalysisRun(SQLModel, table=True):
    __tablename__ = "analysis_runs"

    id: int | None = Field(default=None, primary_key=True)
    sample_id: int = Field(foreign_key="samples.id", index=True)
    status: RunStatus = Field(default=RunStatus.queued)

    allele_calls: dict | None = Field(default=None, sa_column=Column(JSON))
    noc_posterior: dict | None = Field(default=None, sa_column=Column(JSON))
    mixture_profiles: list | None = Field(default=None, sa_column=Column(JSON))
    shap_values: dict | None = Field(default=None, sa_column=Column(JSON))

    lr_value: float | None = None
    lr_population: str | None = None
    pipeline_version: str = "1.0.0"

    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None
