"""Celery tasks wrapping the pipeline (used only when PIPELINE_MODE=celery).

The default profile runs the pipeline synchronously in-process and never imports
this module, so Celery/Redis are optional.
"""

from __future__ import annotations

from celery import Celery
from sqlmodel import Session

from app.config import settings
from app.database import engine
from app.services.pipeline import run_pipeline

celery_app = Celery("ytrace", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.task_always_eager = settings.pipeline_mode != "celery"


@celery_app.task(name="run_pipeline_task")
def run_pipeline_task(analysis_run_id: int) -> int:
    with Session(engine) as session:
        run = run_pipeline(session, analysis_run_id)
        return run.id
