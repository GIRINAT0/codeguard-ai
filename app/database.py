"""Database persistence for CodeGuard AI review history using SQLAlchemy."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, Float, Integer, String, Text, create_engine, desc
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.config import DATABASE_URL


class Base(DeclarativeBase):
    pass


class ReviewRecord(Base):
    __tablename__ = "review_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    language: Mapped[str] = mapped_column(String(32))
    classification: Mapped[str] = mapped_column(String(32))
    quality_score: Mapped[int] = mapped_column(Integer)
    cyclomatic_complexity: Mapped[float] = mapped_column(Float)
    issue_count: Mapped[int] = mapped_column(Integer)
    summary: Mapped[str] = mapped_column(Text)


_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=_connect_args)
Base.metadata.create_all(engine)


def save_review(
    language: str,
    classification: str,
    quality_score: int,
    cyclomatic_complexity: float,
    issue_count: int,
    summary: str,
) -> int:
    with Session(engine) as session:
        row = ReviewRecord(
            language=language,
            classification=classification,
            quality_score=quality_score,
            cyclomatic_complexity=cyclomatic_complexity,
            issue_count=issue_count,
            summary=summary,
        )
        session.add(row)
        session.commit()
        session.refresh(row)
        return row.id


def list_recent_reviews(limit: int = 10) -> list[dict[str, Any]]:
    with Session(engine) as session:
        rows = (
            session.query(ReviewRecord)
            .order_by(desc(ReviewRecord.id))
            .limit(limit)
            .all()
        )
        return [
            {
                "id": r.id,
                "created_at": r.created_at.isoformat() if r.created_at else "",
                "language": r.language,
                "classification": r.classification,
                "quality_score": r.quality_score,
                "cyclomatic_complexity": r.cyclomatic_complexity,
                "issue_count": r.issue_count,
                "summary": r.summary,
            }
            for r in rows
        ]
