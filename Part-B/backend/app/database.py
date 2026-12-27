from __future__ import annotations

import os
from collections.abc import Generator

from sqlmodel import Session, SQLModel, create_engine

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./scartissue.db")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
    if engine.dialect.name == "sqlite":
        migrate_learning(engine)


def migrate_learning(db) -> None:
    """Add provenance to existing local demos, including interrupted upgrades."""
    with db.begin() as conn:
        conn.exec_driver_sql("BEGIN IMMEDIATE")
        columns = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(learningrecord)")}
        if not columns:
            return
        if "memory_provider" not in columns:
            conn.exec_driver_sql(
                "ALTER TABLE learningrecord ADD COLUMN memory_provider VARCHAR NOT NULL DEFAULT 'legacy_local'"
            )
        if "memory_bank_id" not in columns:
            conn.exec_driver_sql("ALTER TABLE learningrecord ADD COLUMN memory_bank_id VARCHAR")
        if "memory_document_json" not in columns:
            conn.exec_driver_sql("ALTER TABLE learningrecord ADD COLUMN memory_document_json VARCHAR")


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
