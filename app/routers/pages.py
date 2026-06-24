"""Server-rendered HTML pages (HTMX-driven UI)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlmodel import Session, select

from app.database import get_session
from app.models.case import AnalysisRun, Case, RunStatus
from app.models.report import Report
from app.routers.auth import authenticate
from app.security import create_access_token
from app.templating import optional_user, templates

router = APIRouter(tags=["pages"], include_in_schema=False)


def _page(request: Request, session: Session, name: str, active: str, **ctx):
    user = optional_user(request, session)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    return templates.TemplateResponse(request, name, {"user": user, "active": active, **ctx})


@router.get("/", response_class=HTMLResponse)
def index(request: Request, session: Session = Depends(get_session)):
    return RedirectResponse("/dashboard" if optional_user(request, session) else "/login", 303)


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html", {})


@router.post("/login")
def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    session: Session = Depends(get_session),
):
    user = authenticate(session, email, password)
    if user is None:
        return templates.TemplateResponse(
            request, "login.html", {"error": "Invalid credentials"}, status_code=401
        )
    token = create_access_token(subject=user.email, role=user.role.value)
    resp = RedirectResponse("/dashboard", status_code=303)
    resp.set_cookie("access_token", token, httponly=True, samesite="lax", max_age=480 * 60)
    return resp


@router.get("/logout")
def logout():
    resp = RedirectResponse("/login", status_code=303)
    resp.delete_cookie("access_token")
    return resp


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, session: Session = Depends(get_session)):
    cases = session.exec(select(Case).order_by(Case.created_at.desc())).all()
    return _page(request, session, "dashboard.html", "dashboard", cases=cases)


@router.get("/analysis", response_class=HTMLResponse)
def analysis_page(request: Request, session: Session = Depends(get_session)):
    cases = session.exec(select(Case).order_by(Case.created_at.desc())).all()
    return _page(request, session, "analysis.html", "analysis", cases=cases)


@router.get("/deconvolution", response_class=HTMLResponse)
def deconvolution_page(
    request: Request, run_id: int | None = None, session: Session = Depends(get_session)
):
    run = session.get(AnalysisRun, run_id) if run_id else None
    if run is None:
        run = session.exec(
            select(AnalysisRun)
            .where(AnalysisRun.status == RunStatus.complete)
            .order_by(AnalysisRun.completed_at.desc())
        ).first()
    return _page(request, session, "deconvolution.html", "deconvolution", run=run)


@router.get("/population", response_class=HTMLResponse)
def population_page(request: Request, session: Session = Depends(get_session)):
    return _page(request, session, "population.html", "population")


@router.get("/custody", response_class=HTMLResponse)
def custody_page(request: Request, session: Session = Depends(get_session)):
    cases = session.exec(select(Case).order_by(Case.created_at.desc())).all()
    return _page(request, session, "custody.html", "custody", cases=cases)


@router.get("/reports", response_class=HTMLResponse)
def reports_page(request: Request, session: Session = Depends(get_session)):
    reports = session.exec(select(Report).order_by(Report.created_at.desc())).all()
    return _page(request, session, "report_preview.html", "reports", reports=reports)


@router.get("/field", response_class=HTMLResponse)
def field_page(request: Request, session: Session = Depends(get_session)):
    cases = session.exec(select(Case).order_by(Case.created_at.desc())).all()
    return _page(request, session, "field.html", "field", cases=cases)
