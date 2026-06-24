"""Database engine + session factory (SQLModel over SQLAlchemy)."""

from collections.abc import Generator

from sqlmodel import Session, SQLModel, create_engine

from app.config import settings

# check_same_thread is a SQLite-only knob; harmless to compute and skip otherwise.
connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}

engine = create_engine(settings.database_url, echo=False, connect_args=connect_args)


def init_db() -> None:
    """Import models so they register on SQLModel.metadata, then create tables."""
    import app.models  # noqa: F401  (side-effect: registers all tables)

    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
