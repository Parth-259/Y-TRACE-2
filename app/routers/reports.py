"""Court-ready report generation, signing, and filing."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from sqlmodel import Session

from app.database import get_session
from app.deps import require_role
from app.models.case import AnalysisRun, Case, CaseStatus
from app.models.report import Report, ReportStatus
from app.models.user import Role, User
from app.schemas import CourtReceipt, ReportCreate, ReportOut
from app.services.court_submit import file_report
from app.services.custody_chain import append_block
from app.services.report_builder import build_report

router = APIRouter(prefix="/reports", tags=["reports"])


def _build_context(session: Session, case: Case, run: AnalysisRun, report_id: int, officer: str):
    one_in = int(round(run.lr_value)) if run.lr_value else 0
    allele_rows = [
        {"locus": loc, "alleles": ", ".join(str(a) for a in v["alleles"])}
        for loc, v in (run.allele_calls or {}).items()
    ]
    from app.routers.custody import _blocks

    last_hashes = [b.block_hash[:16] for b in _blocks(session, case.id)][-4:]
    return {
        "report_id": report_id,
        "case_number": case.case_number,
        "case_title": case.title,
        "lab_officer": officer,
        "allele_rows": allele_rows,
        "lr_value": run.lr_value,
        "lr_population": run.lr_population,
        "frequency_statement": f"1 in {one_in:,} individuals in the {run.lr_population} population",
        "noc": (run.noc_posterior or {}).get("noc"),
        "contributors": run.mixture_profiles or [],
        "custody_hashes": last_hashes,
    }


@router.post("/generate", response_model=ReportOut)
def generate(
    body: ReportCreate,
    session: Session = Depends(get_session),
    user: User = Depends(require_role([Role.scientist, Role.supervisor])),
) -> Report:
    case = session.get(Case, body.case_id)
    run = session.get(AnalysisRun, body.analysis_run_id)
    if case is None or run is None:
        raise HTTPException(status_code=404, detail="Case or analysis run not found")

    report = Report(case_id=case.id, analysis_run_id=run.id, status=ReportStatus.draft)
    session.add(report)
    session.commit()
    session.refresh(report)

    built = build_report(_build_context(session, case, run, report.id, user.full_name))
    report.pdf_path = built["path"]
    report.status = ReportStatus.ready
    session.add(report)
    session.commit()
    session.refresh(report)

    append_block(
        session,
        case_id=case.id,
        event_type="report_generated",
        actor_id=user.full_name,
        description=f"Report #{report.id} generated ({built['format'].upper()})",
    )
    return report


@router.get("/{report_id}/preview")
def preview(report_id: int, session: Session = Depends(get_session)):
    report = session.get(Report, report_id)
    if report is None or not report.pdf_path:
        raise HTTPException(status_code=404, detail="Report not found")
    path = Path(report.pdf_path)
    if path.suffix == ".pdf":
        return FileResponse(str(path), media_type="application/pdf")
    return HTMLResponse(path.read_text(encoding="utf-8"))


@router.post("/{report_id}/sign", response_model=ReportOut)
def sign(
    report_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(require_role([Role.supervisor])),
) -> Report:
    report = session.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    report.supervisor_id = user.id
    report.signed_at = datetime.now(UTC)
    report.status = ReportStatus.ready
    session.add(report)
    session.commit()
    session.refresh(report)
    append_block(
        session,
        case_id=report.case_id,
        event_type="report_signed",
        actor_id=user.full_name,
        description=f"Report #{report.id} signed off by supervisor",
    )
    return report


@router.post("/{report_id}/file", response_model=CourtReceipt)
def file_to_court(
    report_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(require_role([Role.supervisor])),
) -> CourtReceipt:
    report = session.get(Report, report_id)
    if report is None or not report.pdf_path:
        raise HTTPException(status_code=404, detail="Report not found")

    receipt = file_report(report.id, report.pdf_path)
    report.court_receipt_id = receipt["receipt_id"]
    report.filed_at = datetime.now(UTC)
    report.status = ReportStatus.filed
    session.add(report)

    case = session.get(Case, report.case_id)
    if case:
        case.status = CaseStatus.filed
        session.add(case)
    session.commit()

    append_block(
        session,
        case_id=report.case_id,
        event_type="court_filed",
        actor_id=user.full_name,
        description=f"Report #{report.id} filed to e-Courts: {receipt['receipt_id']}",
    )
    return CourtReceipt(**receipt)
