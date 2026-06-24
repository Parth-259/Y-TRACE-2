"""Tests for the likelihood-ratio engine."""

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

import app.models  # noqa: F401  (registers tables)
from app.models.population import HaplotypeRecord, LanguageGroup, Region
from app.services.lr_engine import compute_lr


def _session() -> Session:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    return Session(engine)


def _rec(alleles: dict) -> HaplotypeRecord:
    return HaplotypeRecord(
        region=Region.north,
        language_group=LanguageGroup.indo_aryan,
        state="Delhi",
        alleles=alleles,
        haplogroup="R1a",
    )


def test_lr_is_inverse_of_frequency():
    session = _session()
    match = {"DYS390": 24, "DYS19": 15}
    # 3 matching records out of 10 -> p = 0.3 -> LR = 3.33
    for _ in range(3):
        session.add(_rec(dict(match)))
    for i in range(7):
        session.add(_rec({"DYS390": 20 + i, "DYS19": 10}))
    session.commit()

    result = compute_lr(session, match)
    assert result["n_matches"] == 3
    assert result["stratum_size"] == 10
    assert abs(result["lr"] - (10 / 3)) < 0.01
    assert abs(result["population_frequency"] - 0.3) < 1e-6


def test_minimum_frequency_floor():
    session = _session()
    for i in range(10):
        session.add(_rec({"DYS390": 20 + i, "DYS19": 10}))
    session.commit()
    # No exact match -> p floored at 1/(2N) = 1/20 -> LR = 20
    result = compute_lr(session, {"DYS390": 99, "DYS19": 99})
    assert result["n_matches"] == 0
    assert abs(result["lr"] - 20.0) < 1e-6


def test_shap_covers_every_queried_locus():
    session = _session()
    session.add(_rec({"DYS390": 24, "DYS19": 15, "DYS392": 11}))
    session.commit()
    result = compute_lr(session, {"DYS390": 24, "DYS19": 15, "DYS392": 11})
    assert set(result["shap_values"].keys()) == {"DYS390", "DYS19", "DYS392"}
