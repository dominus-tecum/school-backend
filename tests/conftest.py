import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import Base, get_db
from app.main import app
from app.models.school import School, Subscription
from app.models.user import User, UserRole
from app.models.staff import Staff, ClassAssignment
from app.models.student import Student, Guardian, GradeLevel
from app.utils.security import hash_password

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = _override_get_db


@pytest.fixture(autouse=True)
def _fresh_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


_HASH_CACHE = {}


def _hash(pw: str) -> str:
    if pw not in _HASH_CACHE:
        _HASH_CACHE[pw] = hash_password(pw)
    return _HASH_CACHE[pw]


def seed_school(db, name="Test School", code="TST-AAAA-BBBB"):
    school = School(name=name, code=code, is_active=True)
    db.add(school)
    db.flush()
    db.add(Subscription(
        school_id=school.id, status="active", plan="standard",
        expires_at=datetime.now(timezone.utc) + timedelta(days=365),
    ))
    db.commit()
    db.refresh(school)
    return school


def seed_user(db, school, username, role, password="pass1234", full_name=None):
    u = User(
        school_id=school.id if school else None,
        username=username,
        full_name=full_name or username.title(),
        hashed_password=_hash(password),
        role=UserRole(role) if isinstance(role, str) else role,
        is_active=True,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def login(client, school_code, username, password="pass1234"):
    r = client.post("/api/auth/login", json={
        "school_code": school_code, "username": username, "password": password,
    })
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def world(client, db):
    school = seed_school(db)
    seed_user(db, school, "admin1", "admin")
    teacher_user = seed_user(db, school, "teacher1", "teacher")
    parent_user = seed_user(db, school, "parent1", "parent")

    staff = Staff(school_id=school.id, employee_number="T001",
                  full_name="Teacher One", user_id=teacher_user.id)
    db.add(staff)
    db.commit()
    db.refresh(staff)

    db.add_all([
        ClassAssignment(school_id=school.id, staff_id=staff.id, grade_level=GradeLevel.GRADE_5,
                        section="A", subject="Math", academic_year="2026/2027"),
        ClassAssignment(school_id=school.id, staff_id=staff.id, grade_level=GradeLevel.KG,
                        section="A", subject=None, academic_year="2026/2027"),
    ])

    s_a = Student(school_id=school.id, student_number="S001", full_name="Abebe",
                  grade_level=GradeLevel.GRADE_5, section="A")
    s_b = Student(school_id=school.id, student_number="S002", full_name="Bekele",
                  grade_level=GradeLevel.GRADE_5, section="B")
    s_kg = Student(school_id=school.id, student_number="S003", full_name="Meron",
                   grade_level=GradeLevel.KG, section="A")
    db.add_all([s_a, s_b, s_kg])
    db.commit()
    for s in (s_a, s_b, s_kg):
        db.refresh(s)

    db.add_all([
        Guardian(student_id=s_a.id, full_name="Guardian A", relationship_type="father",
                 phone="+251911111111", user_id=parent_user.id),
        Guardian(student_id=s_kg.id, full_name="Guardian KG", relationship_type="father",
                 phone="+251911111112", user_id=parent_user.id),
    ])
    db.commit()

    return {
        "school": {"id": school.id, "code": school.code},
        "tokens": {
            "admin": login(client, school.code, "admin1"),
            "teacher": login(client, school.code, "teacher1"),
            "parent": login(client, school.code, "parent1"),
        },
        "s_a": s_a.id,
        "s_b": s_b.id,
        "s_kg": s_kg.id,
    }