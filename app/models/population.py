"""Y-STR population reference record."""

from datetime import UTC, datetime
from enum import Enum

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class Region(str, Enum):
    north = "north"
    south = "south"
    east = "east"
    west = "west"
    central = "central"
    northeast = "northeast"


class LanguageGroup(str, Enum):
    indo_aryan = "indo_aryan"
    dravidian = "dravidian"
    tibeto_burman = "tibeto_burman"
    austroasiatic = "austroasiatic"


class HaplotypeRecord(SQLModel, table=True):
    __tablename__ = "haplotype_records"

    id: int | None = Field(default=None, primary_key=True)
    region: Region = Field(index=True)
    language_group: LanguageGroup = Field(index=True)
    state: str = Field(index=True)
    alleles: dict = Field(sa_column=Column(JSON))  # {locus: allele_value}
    haplogroup: str = Field(index=True)
    frequency_weight: float = 1.0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
