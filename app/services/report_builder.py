"""Court-ready report generation.

Renders templates/report_template.html with the case + analysis context, then
produces a PDF via WeasyPrint. If WeasyPrint (and its native cairo/pango deps)
is not installed, it gracefully falls back to writing a styled .html file so the
flow never hard-fails on a fresh machine.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.config import BASE_DIR, settings

_env = Environment(
    loader=FileSystemLoader(str(BASE_DIR / "app" / "templates")),
    autoescape=select_autoescape(["html"]),
)


def build_report(context: dict) -> dict:
    """Render the report; return {path, format}. format is 'pdf' or 'html'."""
    context.setdefault("generated_at", datetime.now(UTC).strftime("%d %b %Y, %H:%M UTC"))
    html = _env.get_template("report_template.html").render(**context)

    case_no = str(context.get("case_number", "report")).replace("/", "-")
    stem = f"YTRACE_{case_no}_{context.get('report_id', 0)}"

    try:
        from weasyprint import HTML  # imported lazily; optional dependency

        out = settings.reports_path / f"{stem}.pdf"
        HTML(string=html, base_url=str(BASE_DIR)).write_pdf(str(out))
        return {"path": str(out), "format": "pdf"}
    except Exception:  # noqa: BLE001 — WeasyPrint missing or native libs absent
        out = settings.reports_path / f"{stem}.html"
        Path(out).write_text(html, encoding="utf-8")
        return {"path": str(out), "format": "html"}
