"""SQLModel table models. Importing this package registers every table."""

from app.models.case import AnalysisRun, Case, Sample
from app.models.custody import CustodyBlock
from app.models.population import HaplotypeRecord
from app.models.report import Report
from app.models.user import User

__all__ = [
    "User",
    "Case",
    "Sample",
    "AnalysisRun",
    "CustodyBlock",
    "HaplotypeRecord",
    "Report",
]
