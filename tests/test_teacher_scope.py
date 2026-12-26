from conftest import auth


def test_teacher_sees_only_own_sections(client, world):
    r = client.get("/api/students/", headers=auth(world["tokens"]["teacher"]))
    assert r.status_code == 200
    names = {s["full_name"] for s in r.json()}
    assert "Abebe" in names          # grade 5 A
    assert "Meron" in names          # KG A
    assert "Bekele" not in names     # grade 5 B — not theirs


def test_admin_sees_all_students(client, world):
    r = client.get("/api/students/", headers=auth(world["tokens"]["admin"]))
    assert len(r.json()) == 3


def test_teacher_cannot_create_student(client, world):
    r = client.post("/api/students/", headers=auth(world["tokens"]["teacher"]), json={
        "student_number": "S999", "full_name": "Nope",
        "grade_level": "grade_5", "section": "A",
    })
    assert r.status_code == 403