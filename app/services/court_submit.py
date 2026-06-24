"""e-Courts CIS submission. Deterministic mock for v1; prod swap documented."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from app.config import settings


def file_report(report_id: int, pdf_path: str) -> dict:
    """File a report to the court system and return a receipt.

    v1 is a deterministic mock so the full flow is exercisable offline. To go
    live, replace the body with a real CIS API call using settings.ecourts_api_url
    and settings.ecourts_api_key (e.g. an httpx.post with the PDF as multipart).
    """
    digest = hashlib.md5(f"{report_id}:{pdf_path}".encode()).hexdigest()[:8].upper()
    receipt_id = f"CRT/2026/DEL/{digest}"
    return {
        "receipt_id": receipt_id,
        "status": "accepted",
        "endpoint": settings.ecourts_api_url,
        "timestamp": datetime.now(UTC).isoformat(),
    }
