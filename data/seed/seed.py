"""Database seeder: demo users, India Y-STR reference DB, and a starter case.

Run standalone (`python -m data.seed.seed`) or automatically on app startup when
SEED_DB=true. Idempotent: it only inserts when a table is empty.
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

from sqlmodel import Session, select

from app.config import BASE_DIR
from app.database import engine, init_db
from app.models.case import Case, CaseStatus
from app.models.population import HaplotypeRecord, LanguageGroup, Region
from app.models.user import Role, User
from app.security import hash_password
from app.services.custody_chain import append_block

RNG = random.Random(2026)  # deterministic seed for reproducible reference data

# Allele ranges per locus (numbering consistent with the allele caller's ladder,
# informed by published Indian Y-STR literature ranges).
LOCUS_RANGES: dict[str, tuple[int, int]] = {
    "DYS390": (22, 26),
    "DYS389I": (12, 15),
    "DYS389II": (28, 31),
    "DYS385a": (10, 15),
    "DYS385b": (12, 18),
    "DYS19": (13, 17),
    "DYS391": (9, 12),
    "DYS392": (10, 14),
    "DYS393": (12, 15),
    "DYS438": (9, 12),
    "DYS439": (10, 13),
    "DYS448": (18, 21),
    "DYS456": (14, 17),
    "DYS458": (15, 18),
    "DYS635": (20, 24),
    "YGATAH4": (11, 13),
}

REGION_STATES: dict[Region, list[str]] = {
    Region.north: ["Delhi", "Punjab", "Haryana", "Uttar Pradesh"],
    Region.south: ["Tamil Nadu", "Kerala", "Karnataka", "Andhra Pradesh"],
    Region.east: ["West Bengal", "Bihar", "Odisha", "Jharkhand"],
    Region.west: ["Maharashtra", "Gujarat", "Rajasthan", "Goa"],
    Region.central: ["Madhya Pradesh", "Chhattisgarh"],
    Region.northeast: ["Assam", "Manipur", "Nagaland", "Meghalaya"],
}

LANG_BY_REGION: dict[Region, list[LanguageGroup]] = {
    Region.north: [LanguageGroup.indo_aryan],
    Region.south: [LanguageGroup.dravidian],
    Region.east: [LanguageGroup.indo_aryan, LanguageGroup.austroasiatic],
    Region.west: [LanguageGroup.indo_aryan],
    Region.central: [LanguageGroup.indo_aryan, LanguageGroup.dravidian],
    Region.northeast: [LanguageGroup.tibeto_burman],
}

HAPLOGROUPS = ["H1", "H2", "L", "R1a", "R2", "J2", "C"]


def _random_alleles() -> dict[str, int]:
    return {locus: RNG.randint(lo, hi) for locus, (lo, hi) in LOCUS_RANGES.items()}


def generate_records(per_region: int = 80) -> list[HaplotypeRecord]:
    records: list[HaplotypeRecord] = []
    for region, states in REGION_STATES.items():
        langs = LANG_BY_REGION[region]
        for _ in range(per_region):
            records.append(
                HaplotypeRecord(
                    region=region,
                    language_group=RNG.choice(langs),
                    state=RNG.choice(states),
                    alleles=_random_alleles(),
                    haplogroup=RNG.choice(HAPLOGROUPS),
                    frequency_weight=round(RNG.uniform(0.5, 1.5), 3),
                )
            )
    return records


def export_csv(records: list[HaplotypeRecord], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    loci = list(LOCUS_RANGES.keys())
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["region", "language_group", "state", "haplogroup", *loci])
        for r in records:
            writer.writerow(
                [
                    r.region.value,
                    r.language_group.value,
                    r.state,
                    r.haplogroup,
                    *[r.alleles[loc] for loc in loci],
                ]
            )


def seed_users(session: Session) -> User:
    existing = session.exec(select(User)).first()
    if existing:
        return session.exec(select(User).where(User.role == Role.scientist)).first() or existing
    users = [
        User(
            email="scientist@ytrace.in",
            full_name="Dr. A. Sharma (Scientist)",
            hashed_password=hash_password("scientist123"),
            role=Role.scientist,
        ),
        User(
            email="supervisor@ytrace.in",
            full_name="Dr. R. Rao (Supervisor)",
            hashed_password=hash_password("supervisor123"),
            role=Role.supervisor,
        ),
        User(
            email="field@ytrace.in",
            full_name="Constable K. Singh (Field)",
            hashed_password=hash_password("field123"),
            role=Role.field,
        ),
    ]
    session.add_all(users)
    session.commit()
    return users[0]


def seed_haplotypes(session: Session) -> None:
    if session.exec(select(HaplotypeRecord)).first():
        return
    records = generate_records(per_region=80)
    session.add_all(records)
    session.commit()
    export_csv(records, BASE_DIR / "data" / "seed" / "ystr_haplotypes.csv")


def seed_demo_case(session: Session, scientist: User) -> None:
    if session.exec(select(Case)).first():
        return
    case = Case(
        case_number="YTI/2026/DEL/001",
        title="Demo Case — Touch DNA, NCR",
        description="Seeded demonstration case. Run the Sample Analysis page with the demo sample.",
        status=CaseStatus.active,
        created_by=scientist.id,
    )
    session.add(case)
    session.commit()
    session.refresh(case)
    append_block(
        session,
        case_id=case.id,
        event_type="case_opened",
        actor_id=scientist.full_name,
        description="Demo case opened by seeder",
    )


def seed_all(session: Session) -> None:
    scientist = seed_users(session)
    seed_haplotypes(session)
    seed_demo_case(session, scientist)


if __name__ == "__main__":
    init_db()
    with Session(engine) as s:
        seed_all(s)
    print("Seed complete. Demo logins:")
    print("  scientist@ytrace.in / scientist123")
    print("  supervisor@ytrace.in / supervisor123")
    print("  field@ytrace.in / field123")
