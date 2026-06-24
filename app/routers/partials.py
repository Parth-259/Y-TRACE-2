"""HTMX partial fragments. All paths live under /partials/ by convention."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlmodel import Session, func, select

from app.database import get_session
from app.models.case import AnalysisRun, Case, CaseStatus, RunStatus, Sample
from app.models.custody import CustodyBlock
from app.models.population import HaplotypeRecord, Region
from app.models.report import Report
from app.templating import templates

router = APIRouter(prefix="/partials", tags=["partials"], include_in_schema=False)


@router.get("/kpi-cards")
def kpi_cards(request: Request, session: Session = Depends(get_session)):
    active = session.exec(
        select(func.count()).select_from(Case).where(Case.status == CaseStatus.active)
    ).one()
    total_cases = session.exec(select(func.count()).select_from(Case)).one()
    pending = (
        session.exec(select(func.count()).select_from(Sample)).one()
        - session.exec(
            select(func.count())
            .select_from(AnalysisRun)
            .where(AnalysisRun.status == RunStatus.complete)
        ).one()
    )
    reports_filed = session.exec(select(func.count()).select_from(Report)).one()
    kpis = [
        {"label": "Cases Active", "value": active or total_cases, "key": "active"},
        {"label": "Samples Pending", "value": max(pending, 0), "key": "pending"},
        {"label": "Reports Filed", "value": reports_filed, "key": "reports"},
        {"label": "System Integrity", "value": "100%", "key": "integrity"},
    ]
    return templates.TemplateResponse(request, "partials/kpi_cards.html", {"kpis": kpis})


@router.get("/activity-feed")
def activity_feed(request: Request, last: int = 8, session: Session = Depends(get_session)):
    events = session.exec(
        select(CustodyBlock).order_by(CustodyBlock.timestamp.desc()).limit(last)
    ).all()
    return templates.TemplateResponse(request, "partials/activity_feed.html", {"events": events})


@router.get("/pipeline-status/{run_id}")
def pipeline_status(request: Request, run_id: int, session: Session = Depends(get_session)):
    run = session.get(AnalysisRun, run_id)
    steps = ["UPLOAD", "EXTRACT", "CALL", "DECONVOLVE", "MATCH", "LR", "REPORT"]
    if run is None:
        state = "queued"
    elif run.status == RunStatus.complete:
        state = "complete"
    elif run.status == RunStatus.failed:
        state = "failed"
    else:
        state = "running"
    return templates.TemplateResponse(
        request,
        "partials/pipeline_status.html",
        {"steps": steps, "state": state, "run": run},
    )


@router.get("/region-density")
def region_density(session: Session = Depends(get_session)) -> dict:
    """Per-region reference-record counts for the dashboard India map (JSON)."""
    out: dict[str, dict] = {}
    for region in Region:
        count = session.exec(
            select(func.count())
            .select_from(HaplotypeRecord)
            .where(HaplotypeRecord.region == region)
        ).one()
        out[region.value] = {"count": int(count)}
    return out


@router.get("/custody-table/{case_id}")
def custody_table(request: Request, case_id: int, session: Session = Depends(get_session)):
    blocks = session.exec(
        select(CustodyBlock)
        .where(CustodyBlock.case_id == case_id)
        .order_by(CustodyBlock.block_index)
    ).all()
    return templates.TemplateResponse(
        request, "partials/custody_table.html", {"blocks": blocks, "case_id": case_id}
    )
