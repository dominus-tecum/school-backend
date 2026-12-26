from conftest import auth


def test_fee_generate_pay_and_parent_view(client, world):
    admin = auth(world["tokens"]["admin"])
    parent = auth(world["tokens"]["parent"])

    r = client.post("/api/fees/structures", headers=admin, json={
        "name": "Term 1 Tuition", "amount": 1000, "grade_level": "grade_5",
        "academic_year": "2026/2027", "due_date": "2027-01-15",
    })
    assert r.status_code == 201, r.text
    fs_id = r.json()["id"]

    r = client.post(f"/api/fees/structures/{fs_id}/generate", headers=admin, json={})
    assert r.status_code == 200
    assert r.json() == {"created": 2, "skipped": 0}   # Abebe + Bekele

    r = client.post(f"/api/fees/structures/{fs_id}/generate", headers=admin, json={})
    assert r.json() == {"created": 0, "skipped": 2}

    inv = client.get("/api/fees/invoices?grade_level=grade_5", headers=admin).json()
    abebe = next(i for i in inv if i["student_id"] == world["s_a"])

    r = client.post(f"/api/fees/invoices/{abebe['id']}/payments", headers=admin,
                    json={"amount": 400, "method": "cash"})
    assert r.status_code == 201, r.text
    inv = client.get("/api/fees/invoices?grade_level=grade_5", headers=admin).json()
    abebe = next(i for i in inv if i["student_id"] == world["s_a"])
    assert abebe["status"] == "partial" and abebe["balance"] == 600

    r = client.post(f"/api/fees/invoices/{abebe['id']}/payments", headers=admin,
                    json={"amount": 600, "method": "bank"})
    assert r.status_code == 201
    inv = client.get("/api/fees/invoices?grade_level=grade_5", headers=admin).json()
    abebe = next(i for i in inv if i["student_id"] == world["s_a"])
    assert abebe["status"] == "paid"

    mine = client.get("/api/fees/my", headers=parent).json()
    assert len(mine) == 1
    assert mine[0]["student_id"] == world["s_a"]