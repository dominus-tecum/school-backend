from conftest import auth


def test_parent_sees_only_parent_visible_comments(client, world):
    teacher = auth(world["tokens"]["teacher"])
    parent = auth(world["tokens"]["parent"])
    sid = world["s_a"]

    for body, vis in [("for parents", "parents"), ("internal", "admin"), ("both", "both")]:
        r = client.post(f"/api/students/{sid}/comments", headers=teacher,
                        json={"body": body, "visibility": vis})
        assert r.status_code == 201, r.text

    rows = client.get(f"/api/students/{sid}/comments", headers=parent).json()
    bodies = {c["body"] for c in rows}
    assert "for parents" in bodies and "both" in bodies
    assert "internal" not in bodies


def test_parent_cannot_post_comment(client, world):
    r = client.post(f"/api/students/{world['s_a']}/comments",
                    headers=auth(world["tokens"]["parent"]),
                    json={"body": "x", "visibility": "parents"})
    assert r.status_code == 403