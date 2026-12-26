from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey, Text
from sqlalchemy.sql import func

from app.database import Base


class Homework(Base):
    __tablename__ = "homework"

    id = Column(Integer, primary_key=True, index=True)
    school_id = Column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    grade_level = Column(String(50), nullable=False)
    section = Column(String(20), nullable=True)
    subject = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    due_date = Column(String(20), nullable=True)  # YYYY-MM-DD, kept as string for simple display
    academic_year = Column(String(20), nullable=False)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())