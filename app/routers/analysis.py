"""Sample upload + analysis pipeline execution."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlmodel import Session

from app.config import settings
from app.database import get_session
from app.deps import require_role
from app.models.case import AnalysisRun, Case, RunStatus, Sample, SampleType
from app.models.user import Role, User
from app.schemas import AnalysisRunOut, AnalysisStatusOut
from app.services import allele_caller
from app.services.custody_chain import append_block

router = APIRouter(prefix="/analysis", tags=["analysis"])

_PROGRESS = {
    RunStatus.queued: 5,
    RunStatus.running: 50,
    RunStatus.complete: 100,
    RunStatus.failed: 100,
}

# Known demo haplotypes so users can try the pipeline with no input file.
DEMO_PROFILES: dict[str, dict[str, list[int]]] = {
    "single": {
        "DYS390": [24],
        "DYS389I": [13],
        "DYS389II": [29],
        "DYS19": [15],
        "DYS391": [10],
        "DYS392": [11],
        "DYS393": [13],
        "DYS385a": [11],
        "DYS385b": [14],
        "DYS438": [10],
        "DYS439": [12],
        "DYS448": [19],
    },
    "mixture": {
        "DYS390": [24, 25],
        "DYS389I": [13],
        "DYS389II": [29, 30],
        "DYS19": [15, 16],
        "DYS391": [10],
        "DYS392": [11, 13],
        "DYS393": [13],
        "DYS385a": [11],
        "DYS385b": [14],
        "DYS438": [10],
        "DYS439": [12],
        "DYS448": [19],
    },
}


def _execute(session: Session, run_id: int) -> AnalysisRun:
    """Run the pipeline now (sync) or dispatch to Celery, per PIPELINE_MODE."""
    if settings.pipeline_mode == "celery":
        from app.workers.tasks import run_pipeline_task

        run_pipeline_task.delay(run_id)
        return session.get(AnalysisRun, run_id)
    from app.services.pipeline import run_pipeline

    return run_pipeline(session, run_id)


@router.post("/run", response_model=AnalysisRunOut)
async def run_analysis(
    session: Session = Depends(get_session),
    user: User = Depends(require_role([Role.scientist, Role.supervisor])),
    case_id: int = Form(...),
    sample_type: SampleType = Form(SampleType.blood),
    collection_location: str = Form(""),
    demo: str | None = Form(None),
    file: UploadFile | None = File(None),
) -> AnalysisRun:
    """Upload an electropherogram (or use a demo) and run the full pipeline."""
    case = session.get(Case, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")

    # Resolve the trace CSV text from an upload or a named demo profile.
    if file is not None and file.filename:
        if not file.filename.lower().endswith((".csv", ".txt")):
            raise HTTPException(status_code=400, detail="Trace must be a .csv or .txt file")
        raw = await file.read()
        if len(raw) > settings.max_upload_mb * 1024 * 1024:
            raise HTTPException(status_code=413, detail="File exceeds size limit")
        csv_text = raw.decode("utf-8", errors="replace")
    elif demo in DEMO_PROFILES:
        csv_text = allele_caller.synthesize_trace(DEMO_PROFILES[demo])
    else:
        raise HTTPException(status_code=400, detail="Provide a trace file or demo=single|mixture")

    sample = Sample(
        case_id=case_id, sample_type=sample_type, collection_location=collection_location
    )
    session.add(sample)
    session.commit()
    session.refresh(sample)

    path = settings.upload_path / f"sample_{sample.id}.csv"
    path.write_text(csv_text, encoding="utf-8")
    sample.file_path = str(path)
    session.add(sample)
    session.commit()

    append_block(
        session,
        case_id=case_id,
        event_type="sample_received",
        actor_id=user.full_name,
        description=f"Sample #{sample.id} ({sample_type.value}) received for analysis",
    )

    run = AnalysisRun(sample_id=sample.id, status=RunStatus.queued)
    session.add(run)
    session.commit()
    session.refresh(run)

    return _execute(session, run.id)


@router.get("/{run_id}/status", response_model=AnalysisStatusOut)
def status(run_id: int, session: Session = Depends(get_session)) -> AnalysisStatusOut:
    run = session.get(AnalysisRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return AnalysisStatusOut(
        id=run.id,
        status=run.status,
        progress_pct=_PROGRESS.get(run.status, 0),
        error_message=run.error_message,
    )


@router.get("/{run_id}/result", response_model=AnalysisRunOut)
def result(run_id: int, session: Session = Depends(get_session)) -> AnalysisRun:
    run = session.get(AnalysisRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@router.get("/{run_id}/trace")
def trace(run_id: int, session: Session = Depends(get_session)) -> dict:
    """Downsampled electropherogram + allele markers for charting."""
    run = session.get(AnalysisRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    sample = session.get(Sample, run.sample_id)
    if sample is None or not sample.file_path:
        raise HTTPException(status_code=404, detail="No trace for run")

    import numpy as np

    bp, rfu = allele_caller.parse_trace(open(sample.file_path, encoding="utf-8").read())
    # Downsample to keep the payload light.
    step = max(1, len(bp) // 600)
    points = [[float(bp[i]), round(float(rfu[i]), 1)] for i in range(0, len(bp), step)]

    markers = []
    for locus, v in (run.allele_calls or {}).items():
        cfg = allele_caller.LADDER.get(locus)
        if not cfg:
            continue
        for allele in v["alleles"]:
            center = cfg["ref_bp"] + (allele - cfg["ref_allele"]) * 4
            idx = int(np.argmin(np.abs(bp - center)))
            markers.append(
                {"coord": [float(bp[idx]), round(float(rfu[idx]), 1)], "value": str(allele)}
            )
    return {"trace": points, "markers": markers}
