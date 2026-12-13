"""ORM models for the `app` schema (application tables, not the warehouse)."""

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class PipelineStep(Base):
    """Row counts before and after one KDD preprocessing step for one source.

    Written by etl/load.py on every load (previous rows replaced); shown on the
    KDD Pipeline page.
    """

    __tablename__ = "pipeline_step"
    __table_args__ = {"schema": "app"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(40))
    step_order: Mapped[int] = mapped_column(Integer)
    step: Mapped[str] = mapped_column(String(60))
    rows_in: Mapped[int] = mapped_column(Integer)
    rows_out: Mapped[int] = mapped_column(Integer)
    details: Mapped[str] = mapped_column(Text, default="")
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
