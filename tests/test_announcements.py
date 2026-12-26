from conftest import auth


def test_announcement_visible_to_parent(client, world):
    admin = auth(world["tokens"]["admin"])
    parent = auth(world["tokens"]["parent"])

    r = client.post("/api/announcements/", headers=admin,
                    json={"title": "Sports day", "body": "Friday", "audience": "parents"})
    assert r.status_code == 201, r.text

    rows = client.get("/api/announcements/", headers=parent).json()
    assert len(rows) == 1 and rows[0]["title"] == "Sports day"

    r = client.delete(f"/api/announcements/{rows[0]['id']}", headers=admin)
    assert r.status_code == 200
    assert client.get("/api/announcements/", headers=parent).json() == []


def test_parent_cannot_create_announcement(client, world):
    r = client.post("/api/announcements/", headers=auth(world["tokens"]["parent"]),
                    json={"title": "x", "body": "y", "audience": "parents"})
    assert r.status_code == 403


def test_emergency_alert_logged(client, world):
    admin = auth(world["tokens"]["admin"])
    r = client.post(f"/api/students/{world['s_a']}/emergency", headers=admin,
                    json={"channel": "call", "phone": "+251911111111", "message": "Please call the school"})
    assert r.status_code == 201, r.text
    rows = client.get(f"/api/students/{world['s_a']}/emergency", headers=admin).json()
    assert len(rows) == 1 and rows[0]["channel"] == "call"