from pydantic import BaseModel, Field
from typing import Optional, Literal
from datetime import datetime


# ---------- Topics ----------
class TopicCreate(BaseModel):
    name: str
    parent_topic_id: Optional[int] = None
    path: Optional[str] = None


class TopicResponse(BaseModel):
    id: int
    school_id: int
    parent_topic_id: Optional[int]
    name: str
    path: str

    class Config:
        from_attributes = True


# ---------- Questions ----------
class QuestionCreate(BaseModel):
    order: int = 0
    type: Literal["multiple_choice", "true_false", "matching", "explain"]
    text: str
    topic_id: Optional[int] = None
    marks: float = Field(gt=0)
    correct_answer: Optional[str] = None
    options: Optional[list[dict]] = None
    matching_pairs: Optional[list[dict]] = None
    marking_guide: Optional[str] = None
    image_url: Optional[str] = None


class QuestionResponse(BaseModel):
    id: int
    exam_id: int
    order: int
    type: str
    text: str
    topic_id: Optional[int]
    marks: float
    correct_answer: Optional[str]
    options: Optional[list]
    matching_pairs: Optional[list]
    marking_guide: Optional[str]
    image_url: Optional[str] = None

    class Config:
        from_attributes = True


# ---------- Exams ----------
class ExamCreate(BaseModel):
    grade_level: str
    section: Optional[str] = None
    subject: str
    term: str
    academic_year: str
    date: Optional[datetime] = None


class ExamResponse(BaseModel):
    id: int
    school_id: int
    grade_level: str
    section: Optional[str]
    subject: str
    term: str
    academic_year: str
    date: Optional[datetime]
    total_marks: float
    diagnostic_release_date: Optional[datetime]
    created_by: Optional[int]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class DiagnosticReleaseUpdate(BaseModel):
    diagnostic_release_date: Optional[datetime] = None


# ---------- Scores ----------
class WrongQuestionEntry(BaseModel):
    question_id: int
    student_answer: Optional[str] = None
    notes: Optional[str] = None


class StudentScoreSubmission(BaseModel):
    student_id: int
    wrong_questions: list[WrongQuestionEntry] = []


class ScoresBulkSubmit(BaseModel):
    students: list[StudentScoreSubmission]


# ---------- Results / Diagnostic ----------
class StudentResult(BaseModel):
    student_id: int
    student_name: str
    obtained_marks: float
    total_marks: float
    percentage: float
    


class TopicBreakdown(BaseModel):
    topic_id: Optional[int]
    topic_name: str
    total_questions: int
    correct_questions: int
    total_marks: float
    obtained_marks: float
    lost_marks: float


class MissedQuestion(BaseModel):
    question_id: int
    order: int
    text: str
    type: str
    marks: float
    options: Optional[list] = None
    image_url: Optional[str] = None
    correct_answer: Optional[str] = None
    matching_pairs: Optional[list] = None
    marking_guide: Optional[str] = None
    student_answer: Optional[str] = None
    teacher_note: Optional[str] = None


class DiagnosticResponse(BaseModel):
    exam_id: int
    student_id: int
    student_name: str
    obtained_marks: float
    total_marks: float
    percentage: float
    
    topic_breakdown: list[TopicBreakdown]
    missed_questions: list[MissedQuestion]
    recommendation: Optional[str] = None

class QuestionUpdate(BaseModel):
    order: Optional[int] = None
    text: Optional[str] = None
    topic_id: Optional[int] = None
    marks: Optional[float] = None
    correct_answer: Optional[str] = None
    options: Optional[list] = None
    matching_pairs: Optional[list] = None
    marking_guide: Optional[str] = None
    image_url: Optional[str] = None