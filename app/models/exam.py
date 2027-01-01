import enum
from sqlalchemy import Column, Integer, String, Text, Float, Boolean, DateTime, ForeignKey, Enum, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class QuestionType(str, enum.Enum):
    MULTIPLE_CHOICE = "multiple_choice"
    TRUE_FALSE = "true_false"
    MATCHING = "matching"
    EXPLAIN = "explain"


class Exam(Base):
    __tablename__ = "exams"

    id = Column(Integer, primary_key=True, index=True)
    school_id = Column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    grade_level = Column(String(50), nullable=False)
    section = Column(String(50), nullable=True)
    subject = Column(String(200), nullable=False)
    term = Column(String(50), nullable=False)
    academic_year = Column(String(20), nullable=False)
    date = Column(DateTime(timezone=True), nullable=True)
    total_marks = Column(Float, nullable=False, default=0)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    diagnostic_release_date = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    questions = relationship("Question", back_populates="exam", cascade="all, delete-orphan",
                            order_by="Question.order")


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    exam_id = Column(Integer, ForeignKey("exams.id", ondelete="CASCADE"), nullable=False, index=True)
    order = Column(Integer, nullable=False, default=0)
    type = Column(Enum(QuestionType), nullable=False)
    text = Column(Text, nullable=False)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="SET NULL"), nullable=True, index=True)
    marks = Column(Float, nullable=False, default=1)
    correct_answer = Column(String(500), nullable=True)   # MC key / "true" / "false"
    options = Column(JSON, nullable=True)                 # MC: [{"key":"A","text":"..."}]
    matching_pairs = Column(JSON, nullable=True)          # matching: [{"left":"...","right":"..."}]
    marking_guide = Column(Text, nullable=True)           # explain
    image_url = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    exam = relationship("Exam", back_populates="questions")
    topic = relationship("Topic")
    scores = relationship("StudentScore", back_populates="question", cascade="all, delete-orphan")


class StudentScore(Base):
    __tablename__ = "student_scores"

    id = Column(Integer, primary_key=True, index=True)
    school_id = Column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    is_correct = Column(Boolean, nullable=False, default=True)
    marks_awarded = Column(Float, nullable=False, default=0)
    student_answer = Column(Text, nullable=True)   # optional display-only wrong answer
    marked_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    marked_at = Column(DateTime(timezone=True), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    question = relationship("Question", back_populates="scores")
    student = relationship("Student")