"""End-to-end pipeline orchestrator.

Stages: UPLOAD -> EXTRACT -> CALL -> DECONVOLVE -> MATCH -> LR -> REPORT.
This runs the analytical services in order and writes results onto the
AnalysisRun row. Designed to run synchronously in-process (default) or inside a
Celery task — the function body is identical either way.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlmodel import Session

from app.models.case import AnalysisRun, RunStatus, Sample
from app.services import allele_caller, lr_engine, mixture_deconv, noc_estimator
from app.services.custody_chain import append_block

PIPELINE_VERSION = "1.0.0"


def major_haplotype(allele_calls: dict[str, dict]) -> dict[str, int]:
    """Single best (major) allele per locus — used as the LR query haplotype."""
    return {
        locus: int(sorted(v["alleles"])[0]) for locus, v in allele_calls.items() if v.get("alleles")
    }


def run_pipeline(session: Session, analysis_run_id: int) -> AnalysisRun:
    """Execute the full pipeline for one AnalysisRun and persist all outputs."""
    run = session.get(AnalysisRun, analysis_run_id)
    if run is None:
        raise ValueError(f"AnalysisRun {analysis_run_id} not found")

    run.status = RunStatus.running
    run.started_at = datetime.now(UTC)
    run.error_message = None
    session.add(run)
    session.commit()

    try:
        sample = session.get(Sample, run.sample_id)
        if sample is None or not sample.file_path:
            raise ValueError("Sample has no uploaded electropherogram.")

        with open(sample.file_path, encoding="utf-8") as fh:
            csv_text = fh.read()

        # CALL — allele calling
        calls = allele_caller.call_alleles(csv_text)
        if not calls:
            raise ValueError("No alleles could be called above the RFU threshold.")

        # NOC — number of contributors
        noc_result = noc_estimator.estimate_noc(calls)

        # DECONVOLVE — mixture separation
        contributors = mixture_deconv.deconvolve(session, calls, noc_result["noc"])

        # MATCH + LR — population query on the major contributor
        haplotype = major_haplotype(calls)
        lr_result = lr_engine.compute_lr(session, haplotype)

        run.allele_calls = calls
        run.noc_posterior = noc_result
        run.mixture_profiles = contributors
        run.lr_value = lr_result["lr"]
        run.lr_population = "All-India reference"
        run.shap_values = lr_result["shap_values"]
        run.status = RunStatus.complete
        run.completed_at = datetime.now(UTC)
        session.add(run)
        session.commit()
        session.refresh(run)

        append_block(
            session,
            case_id=_case_id_for_sample(session, sample),
            event_type="analysis_run",
            actor_id="AI-PIPELINE",
            description=f"Pipeline v{PIPELINE_VERSION} complete: NOC={noc_result['noc']}, "
            f"LR={lr_result['lr']:.3g}",
        )
        return run

    except Exception as exc:  # noqa: BLE001 — record failure, surface message
        run.status = RunStatus.failed
        run.error_message = str(exc)
        run.completed_at = datetime.now(UTC)
        session.add(run)
        session.commit()
        session.refresh(run)
        return run


def _case_id_for_sample(session: Session, sample: Sample) -> int:
    return sample.case_id
