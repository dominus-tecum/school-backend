import enum
from sqlalchemy import (
    Column, Integer, String, DateTime, Boolean, ForeignKey, Enum, Text
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class CommentVisibility(str, enum.Enum):
    PARENTS = "parents"
    ADMIN = "admin"
    BOTH = "both"


class StudentComment(Base):
    __tablename__ = "student_comments"

    id = Column(Integer, primary_key=True, index=True)
    school_id = Column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    author_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    author_name = Column(String(200), nullable=False)
    body = Column(Text, nullable=False)
    visibility = Column(Enum(CommentVisibility), nullable=False, default=CommentVisibility.BOTH)
    deleted = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    student = relationship("Student")