from datetime import date
from conftest import auth


def test_teacher_marks_and_reads_attendance(client, world):
    t = auth(world["tokens"]["teacher"])
    today = date.today().isoformat()
    r = client.post(
        "/api/attendance/mark?grade_level=grade_5&section=A",
        headers=t,
        json={"date": today, "entries": [{"student_id": world["s_a"], "status": "absent"}]},
    )
    assert r.status_code == 201, r.text
    r2 = client.get(
        f"/api/attendance/class?date={today}&grade_level=grade_5&section=A", headers=t
    )
    assert r2.status_code == 200
    entries = r2.json()["entries"]
    assert entries and entries[0]["status"] == "absent"


def test_teacher_cannot_mark_other_section(client, world):
    r = client.post(
        "/api/attendance/mark?grade_level=grade_5&section=B",
        headers=auth(world["tokens"]["teacher"]),
        json={"date": date.today().isoformat(), "entries": []},
    )
    assert r.status_code == 403

def test_teacher_cannot_read_other_section_attendance(client, world):
    r = client.get(f"/api/attendance/student/{world['s_b']}", headers=auth(world["tokens"]["teacher"]))
    assert r.status_code == 403