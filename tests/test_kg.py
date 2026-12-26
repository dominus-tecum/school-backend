from datetime import date
from conftest import auth


def test_kg_report_and_parent_view(client, world):
    teacher = auth(world["tokens"]["teacher"])
    parent = auth(world["tokens"]["parent"])
    today = date.today().isoformat()

    r = client.post("/api/kg/reports", headers=teacher, json={
        "student_id": world["s_kg"], "date": today, "mood": "happy",
        "meals": [{"meal": "breakfast", "status": "all"}],
        "nap_minutes": 45, "notes": "Good day", "visible_to_parent": True,
    })
    assert r.status_code == 200, r.text

    r = client.post("/api/kg/observations", headers=teacher, json={
        "student_id": world["s_kg"], "domain": "language", "note": "Sang a song",
        "level": "developing", "observed_on": today, "visible_to_parent": True,
    })
    assert r.status_code == 200, r.text

    data = client.get(f"/api/kg/my/{world['s_kg']}", headers=parent).json()
    assert len(data["reports"]) == 1
    assert data["reports"][0]["mood"] == "happy"
    assert len(data["observations"]) == 1


def test_kg_report_on_non_kg_student(client, world):
    r = client.post("/api/kg/reports", headers=auth(world["tokens"]["teacher"]), json={
        "student_id": world["s_a"], "date": date.today().isoformat(),
    })
    assert r.status_code == 422