from sqlalchemy import (
    Column, Integer, String, Date, DateTime, Text, ForeignKey, Boolean, UniqueConstraint
)
from sqlalchemy.sql import func

from app.database import Base


class KgDailyReport(Base):
    __tablename__ = "kg_daily_reports"
    __table_args__ = (UniqueConstraint("student_id", "date", name="uq_kg_report_student_date"),)

    id = Column(Integer, primary_key=True, index=True)
    school_id = Column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    mood = Column(String(30), nullable=True)
    meals = Column(Text, nullable=True)            # JSON: [{"meal": "breakfast", "status": "all"}]
    nap_minutes = Column(Integer, nullable=True)
    toileting = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)
    visible_to_parent = Column(Boolean, default=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class KgObservation(Base):
    __tablename__ = "kg_observations"

    id = Column(Integer, primary_key=True, index=True)
    school_id = Column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    domain = Column(String(30), nullable=False)    # social_emotional | language | motor | cognitive | other
    note = Column(Text, nullable=False)
    level = Column(String(20), nullable=True)      # emerging | developing | secure
    observed_on = Column(Date, nullable=False, index=True)
    visible_to_parent = Column(Boolean, default=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())