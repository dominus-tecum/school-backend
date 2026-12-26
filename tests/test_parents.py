from datetime import datetime, timedelta, timezone
from conftest import auth
from app.models.exam import Exam
from app.models.student import GradeLevel


def test_parent_children(client, world):
    rows = client.get("/api/parents/children", headers=auth(world["tokens"]["parent"])).json()
    by_name = {c["full_name"]: c for c in rows}
    assert set(by_name) == {"Abebe", "Meron"}
    assert by_name["Meron"]["is_kg"] is True
    assert by_name["Abebe"]["is_kg"] is False


def test_child_exams_release_gate(client, world, db):
    exam = Exam(
        school_id=world["school"]["id"], grade_level=GradeLevel.GRADE_5,
        subject="Math", term="Term 1", academic_year="2026/2027", total_marks=10,
    )
    db.add(exam)
    db.commit()
    db.refresh(exam)

    parent = auth(world["tokens"]["parent"])
    rows = client.get(f"/api/parents/children/{world['s_a']}/exams", headers=parent).json()
    assert rows and rows[0]["released"] is False

    exam.diagnostic_release_date = datetime.now(timezone.utc) - timedelta(days=1)
    db.commit()
    rows = client.get(f"/api/parents/children/{world['s_a']}/exams", headers=parent).json()
    assert rows[0]["released"] is True