import enum
from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey, Enum, Date, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class GradeLevel(str, enum.Enum):
    NURSERY = "nursery"
    KG = "kg"
    PREP = "preparatory"
    GRADE_1 = "grade_1"
    GRADE_2 = "grade_2"
    GRADE_3 = "grade_3"
    GRADE_4 = "grade_4"
    GRADE_5 = "grade_5"
    GRADE_6 = "grade_6"
    GRADE_7 = "grade_7"
    GRADE_8 = "grade_8"
    GRADE_9 = "grade_9"
    GRADE_10 = "grade_10"
    GRADE_11 = "grade_11"
    GRADE_12 = "grade_12"


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    school_id = Column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True)
    student_number = Column(String(50), nullable=False)
    full_name = Column(String(200), nullable=False)
    gender = Column(String(10), nullable=True)
    birth_date = Column(Date, nullable=True)
    photo_url = Column(String(500), nullable=True)
    grade_level = Column(Enum(GradeLevel), nullable=False)
    section = Column(String(20), nullable=True)
    emergency_contact_name = Column(String(200), nullable=True)
    emergency_contact_phone = Column(String(20), nullable=True)

    # KHDA registration fields (optional — harmless for other countries)
    full_name_arabic = Column(String(200), nullable=True)
    emirates_id = Column(String(15), nullable=True)
    nationality = Column(String(100), nullable=True)
    religion = Column(String(50), nullable=True)
    place_of_birth = Column(String(100), nullable=True)
    country_of_birth = Column(String(100), nullable=True)
    passport_number = Column(String(50), nullable=True)
    passport_expiry = Column(Date, nullable=True)
    address = Column(Text, nullable=True)

    # Students of Determination (SEND)
    is_student_of_determination = Column(Boolean, default=False)
    sen_category = Column(String(100), nullable=True)
    sen_sub_category = Column(String(100), nullable=True)
    sen_severity = Column(String(50), nullable=True)
    has_iep = Column(Boolean, default=False)

    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    school = relationship("School", back_populates="students")
    guardians = relationship("Guardian", back_populates="student", cascade="all, delete-orphan")
    enrollments = relationship("Enrollment", back_populates="student", cascade="all, delete-orphan")


class Guardian(Base):
    __tablename__ = "guardians"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    full_name = Column(String(200), nullable=False)
    relationship_type = Column(String(50), nullable=False)
    phone = Column(String(20), nullable=False)
    email = Column(String(200), nullable=True)

    # KHDA parent registration fields
    emirates_id = Column(String(15), nullable=True)
    nationality = Column(String(100), nullable=True)
    contract_signed = Column(Boolean, default=False)
    contract_signed_at = Column(DateTime(timezone=True), nullable=True)

    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_active = Column(Boolean, default=True)

    student = relationship("Student", back_populates="guardians")

class Enrollment(Base):
    __tablename__ = "enrollments"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    grade_level = Column(Enum(GradeLevel), nullable=False)
    academic_year = Column(String(20), nullable=False)
    enrolled_at = Column(DateTime(timezone=True), server_default=func.now())
    is_current = Column(Boolean, default=True)

    student = relationship("Student", back_populates="enrollments")