from conftest import seed_school, seed_user, login, auth


def test_login_and_me(client, db):
    school = seed_school(db)
    seed_user(db, school, "admin1", "admin")
    token = login(client, school.code, "admin1")
    r = client.get("/api/users/me", headers=auth(token))
    assert r.status_code == 200
    assert r.json()["username"] == "admin1"


def test_login_bad_password(client, db):
    school = seed_school(db)
    seed_user(db, school, "admin1", "admin")
    r = client.post("/api/auth/login", json={
        "school_code": school.code, "username": "admin1", "password": "nope",
    })
    assert r.status_code == 401


def test_school_isolation(client, db):
    s1 = seed_school(db, "School One", "ONE-AAAA-BBBB")
    s2 = seed_school(db, "School Two", "TWO-AAAA-BBBB")
    seed_user(db, s1, "admin1", "admin")
    seed_user(db, s2, "admin2", "admin")
    t1 = login(client, s1.code, "admin1")
    t2 = login(client, s2.code, "admin2")
    assert client.get("/api/schools/me", headers=auth(t1)).json()["name"] == "School One"
    assert client.get("/api/schools/me", headers=auth(t2)).json()["name"] == "School Two"