"""Pydantic request/response models. Routers never return raw dicts."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.models.case import CaseStatus, RunStatus, SampleType
from app.models.report import ReportStatus
from app.models.user import Role


# --- Auth ---
class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: Role


class UserOut(BaseModel):
    id: int
    full_name: str
    email: str
    role: Role
    lab_id: str


# --- Cases ---
class CaseCreate(BaseModel):
    title: str
    description: str = ""
    case_number: str | None = None  # auto-generated if omitted


class CaseUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    status: CaseStatus | None = None


class CaseOut(BaseModel):
    id: int
    case_number: str
    title: str
    description: str
    status: CaseStatus
    created_by: int
    created_at: datetime
    updated_at: datetime


# --- Analysis ---
class AnalysisRunOut(BaseModel):
    id: int
    sample_id: int
    status: RunStatus
    allele_calls: dict | None = None
    noc_posterior: dict | None = None
    mixture_profiles: list | None = None
    shap_values: dict | None = None
    lr_value: float | None = None
    lr_population: str | None = None
    error_message: str | None = None


class AnalysisStatusOut(BaseModel):
    id: int
    status: RunStatus
    progress_pct: int
    error_message: str | None = None


class SampleOut(BaseModel):
    id: int
    case_id: int
    sample_type: SampleType
    collection_location: str
    file_path: str | None = None


# --- Population ---
class PopulationQuery(BaseModel):
    haplotype: dict
    region: list[str] = []
    language_group: list[str] = []


class PopulationResult(BaseModel):
    lr: float
    population_frequency: float
    n_matches: int
    stratum_size: int
    shap_values: dict
    frequency_statement: str


# --- Custody ---
class CustodyBlockOut(BaseModel):
    block_index: int
    event_type: str
    actor_id: str
    description: str
    block_hash: str
    previous_hash: str
    timestamp: datetime


class CustodyEventCreate(BaseModel):
    event_type: str
    description: str


class VerifyResult(BaseModel):
    valid: bool
    blocks_verified: int
    total_blocks: int
    failed_at: int | None = None


# --- Reports ---
class ReportCreate(BaseModel):
    case_id: int
    analysis_run_id: int


class ReportOut(BaseModel):
    id: int
    case_id: int
    analysis_run_id: int
    status: ReportStatus
    pdf_path: str | None = None
    court_receipt_id: str | None = None


class CourtReceipt(BaseModel):
    receipt_id: str
    status: str
    timestamp: str
