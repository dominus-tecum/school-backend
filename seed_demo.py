"""Seed demo data: teachers, 10 students KG→Grade 8, exams/scores, comments,
announcements, attendance, fees, KG daily reports & observations.

Run from d:\\School\\backend with the backend running on :8000:
    python seed_demo.py
"""
import json
import urllib.error
import urllib.request
from datetime import date, timedelta

BASE = "http://localhost:8000"
SCHOOL_CODE = "TRJ-XJKU-RDGG"
ADMIN_USERNAME = "bfa-admin"
ADMIN_PASSWORD = "admin123"
YEAR = "2026/2027"
TODAY = date.today().isoformat()
YESTERDAY = (date.today() - timedelta(days=1)).isoformat()

TOKEN = ""


def call(method, path, body=None, auth=True):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if auth and TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8")
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw


def ok(s):
    return 200 <= s < 300


def find_by(path, field, value):
    s, rows = call("GET", path)
    if ok(s) and isinstance(rows, list):
        for r in rows:
            if r.get(field) == value:
                return r
    return None


def ensure_user(username, full_name, role, password):
    u = find_by("/api/users/", "username", username)
    if u:
        return u["id"]
    s, data = call("POST", "/api/users/", {
        "username": username, "full_name": full_name, "password": password,
        "role": role, "language": "en",
    })
    if not ok(s):
        print(f"  ! user {username}: {data}")
        return None
    return data["id"]


def ensure_staff(employee_number, full_name, position, user_id=None):
    st = find_by("/api/staff/", "employee_number", employee_number)
    if not st:
        s, data = call("POST", "/api/staff/", {
            "employee_number": employee_number, "full_name": full_name, "position": position,
        })
        if not ok(s):
            print(f"  ! staff {employee_number}: {data}")
            return None
        st = data
    if user_id and not st.get("user_id"):
        call("PUT", f"/api/staff/{st['id']}", {"user_id": user_id})
    return st["id"]


def ensure_assignment(staff_id, grade_level, section, subject):
    s, rows = call("GET", f"/api/staff/assignments?staff_id={staff_id}")
    if ok(s) and isinstance(rows, list):
        for a in rows:
            if a["grade_level"] == grade_level and a["section"] == section and a["academic_year"] == YEAR:
                return a["id"]
    s, data = call("POST", "/api/staff/assignments", {
        "staff_id": staff_id, "grade_level": grade_level, "section": section,
        "subject": subject, "academic_year": YEAR,
    })
    if not ok(s):
        print(f"  ! assignment {grade_level} {section}: {data}")
        return None
    return data.get("id")


def ensure_student(num, name, gender, grade, section, guardian_name, guardian_phone, emergency_phone):
    st = find_by("/api/students/", "student_number", num)
    if st:
        return st
    s, data = call("POST", "/api/students/", {
        "student_number": num, "full_name": name, "gender": gender,
        "grade_level": grade, "section": section,
        "emergency_contact_name": guardian_name,
        "emergency_contact_phone": emergency_phone,
        "guardians": [{"full_name": guardian_name, "relationship_type": "father", "phone": guardian_phone}],
    })
    if not ok(s):
        print(f"  ! student {name}: {data}")
        return None
    return data


def exam_exists(grade, subject, term):
    s, exams = call("GET", "/api/exams/")
    for e in exams or []:
        if e["grade_level"] == grade and e["subject"] == subject and e["term"] == term and e["academic_year"] == YEAR:
            return e
    return None


def make_exam(grade, subject, term, student_ids, questions, release=True):
    existing = exam_exists(grade, subject, term)
    if existing:
        print(f"  exam {subject} {grade} already exists (#{existing['id']})")
        return existing
    s, exam = call("POST", "/api/exams/", {
        "grade_level": grade, "subject": subject, "term": term,
        "academic_year": YEAR, "date": TODAY + "T09:00:00",
    })
    if not ok(s):
        print(f"  ! exam {subject} {grade}: {exam}")
        return None
    s, qs = call("POST", f"/api/exams/{exam['id']}/questions", questions)
    if not ok(s):
        print(f"  ! questions: {qs}")
        return exam
    qids = [q["id"] for q in qs]
    wrong_for_all = [{"question_id": qids[0], "student_answer": "A", "notes": "Careless mistake"}]
    if len(qids) > 3:
        wrong_for_all.append({"question_id": qids[3], "student_answer": "…", "notes": "Incomplete answer"})
    call("POST", f"/api/exams/{exam['id']}/scores", {
        "students": [{"student_id": sid, "wrong_questions": wrong_for_all} for sid in student_ids],
    })
    if release:
        call("PATCH", f"/api/exams/{exam['id']}/diagnostic-release",
             {"diagnostic_release_date": YESTERDAY + "T00:00:00"})
    print(f"  exam {subject} ({grade}) created, {len(qids)} questions, released={release}")
    return exam


MATH_Q = [
    {"order": 1, "type": "multiple_choice", "text": "What is 2 + 2?", "marks": 2,
     "correct_answer": "B", "options": [{"key": "A", "text": "3"}, {"key": "B", "text": "4"}]},
    {"order": 2, "type": "true_false", "text": "7 is a prime number.", "marks": 1, "correct_answer": "true"},
    {"order": 3, "type": "matching", "text": "Match the sums.", "marks": 3,
     "matching_pairs": [{"left": "2+2", "right": "4"}, {"left": "3+3", "right": "6"}]},
    {"order": 4, "type": "explain", "text": "Explain why 10 is an even number.", "marks": 4,
     "marking_guide": "Any answer stating that 10 is divisible by 2."},
]

ENGLISH_Q = [
    {"order": 1, "type": "multiple_choice", "text": "Choose the past tense of 'go'.", "marks": 2,
     "correct_answer": "B", "options": [{"key": "A", "text": "goed"}, {"key": "B", "text": "went"}]},
    {"order": 2, "type": "true_false", "text": "The plural of 'child' is 'children'.", "marks": 1, "correct_answer": "true"},
    {"order": 3, "type": "matching", "text": "Match the words to their meaning.", "marks": 3,
     "matching_pairs": [{"left": "happy", "right": "glad"}, {"left": "quick", "right": "fast"}]},
    {"order": 4, "type": "explain", "text": "Write one sentence using 'because'.", "marks": 4,
     "marking_guide": "Any complete sentence giving a reason."},
]


def main():
    global TOKEN
    s, data = call("POST", "/api/auth/login", {
        "school_code": SCHOOL_CODE, "username": ADMIN_USERNAME, "password": ADMIN_PASSWORD,
    }, auth=False)
    if not ok(s):
        print("Login failed:", data)
        return
    TOKEN = data["access_token"]
    print("Logged in as", data["user"]["full_name"])

    # ---------- teachers ----------
    teachers = [
        ("teacher-kg", "Selamawit Tadesse", "T101", [("kg", "A", "Homeroom")]),
        ("teacher-junior", "Dawit Bekele", "T102",
         [("grade_1", "A", "Homeroom"), ("grade_2", "A", "Homeroom"),
          ("grade_3", "A", "Homeroom"), ("grade_4", "A", "Homeroom")]),
        ("teacher-senior", "Hiwot Alemu", "T103",
         [("grade_5", "B", "Math"), ("grade_6", "A", "English"),
          ("grade_7", "A", "Science"), ("grade_8", "A", "Math")]),
    ]
    for username, full_name, emp, classes in teachers:
        uid = ensure_user(username, full_name, "teacher", "teacher123")
        sid = ensure_staff(emp, full_name, "teacher", uid)
        for g, sec, subj in classes:
            ensure_assignment(sid, g, sec, subj)
        print(f"teacher {username} ({full_name}) ready")

    # ---------- students ----------
    students = [
        ("S101", "Hana Tesfaye", "female", "kg", "A", "Tesfaye Alemu", "0911000001", "0911000011"),
        ("S102", "Nahom Girma", "male", "kg", "A", "Girma Bekele", "0911000002", "0911000012"),
        ("S103", "Selam Bekele", "female", "grade_1", "A", "Bekele Tadesse", "0911000003", "0911000013"),
        ("S104", "Dawit Alemu", "male", "grade_2", "A", "Alemu Kebede", "0911000004", "0911000014"),
        ("S105", "Bethlehem Assefa", "female", "grade_3", "A", "Assefa Desta", "0911000005", "0911000015"),
        ("S106", "Yonas Tadesse", "male", "grade_4", "A", "Tadesse Girma", "0911000006", "0911000016"),
        ("S107", "Lidya Mekonnen", "female", "grade_5", "B", "Mekonnen Alemu", "0911000007", "0911000017"),
        ("S108", "Samuel Getachew", "male", "grade_6", "A", "Getachew Bekele", "0911000008", "0911000018"),
        ("S109", "Rahel Solomon", "female", "grade_7", "A", "Solomon Girma", "0911000009", "0911000019"),
        ("S110", "Abel Desta", "male", "grade_8", "A", "Desta Alemu", "0911000010", "0911000020"),
    ]
    by_num = {}
    for row in students:
        st = ensure_student(*row)
        if st:
            by_num[row[0]] = st
            print(f"student {st['full_name']} ({row[3]}) ready")

    # ---------- parents (linked) ----------
    for num, username, pname in [("S101", "parent-hana", "Tesfaye Alemu"),
                                 ("S107", "parent-lidya", "Mekonnen Alemu")]:
        st = by_num.get(num)
        if not st:
            continue
        pid = ensure_user(username, pname, "parent", "parent123")
        g = (st.get("guardians") or [None])[0]
        if pid and g:
            call("PUT", f"/api/students/{st['id']}/guardians/{g['id']}", {"user_id": pid})
        print(f"parent {username} linked to {st['full_name']}")

    # ---------- exams ----------
    print("Exams:")
    lidya = by_num.get("S107", {}).get("id")
    samuel = by_num.get("S108", {}).get("id")
    abel = by_num.get("S110", {}).get("id")
    if lidya:
        make_exam("grade_5", "Math", "Term 1", [lidya], MATH_Q, release=True)
    if samuel:
        make_exam("grade_6", "English", "Term 1", [samuel], ENGLISH_Q, release=True)
    if abel:
        make_exam("grade_8", "Math", "Term 1", [abel], MATH_Q, release=False)  # left unreleased

    # ---------- comments ----------
    print("Comments:")
    for num, body, vis in [
        ("S101", "Hana participated happily in today's singing activity.", "parents"),
        ("S101", "She is learning to share toys with friends. (internal note)", "admin"),
        ("S107", "Lidya is improving with fractions — keep practising.", "both"),
        ("S108", "Samuel should revise irregular past tense verbs.", "parents"),
        ("S110", "Abel needs more practice on word problems.", "both"),
    ]:
        st = by_num.get(num)
        if st:
            s, d = call("POST", f"/api/students/{st['id']}/comments", {"body": body, "visibility": vis})
            print("  ", "ok" if ok(s) else d)

    # ---------- attendance ----------
    print("Attendance:")
    for grade, sec, ids in [
        ("kg", "A", [by_num.get("S101", {}).get("id"), by_num.get("S102", {}).get("id")]),
        ("grade_1", "A", [by_num.get("S103", {}).get("id")]),
        ("grade_5", "B", [by_num.get("S107", {}).get("id")]),
        ("grade_6", "A", [by_num.get("S108", {}).get("id")]),
    ]:
        ids = [i for i in ids if i]
        if not ids:
            continue
        entries = [{"student_id": ids[0], "status": "present"}]
        for i in ids[1:]:
            entries.append({"student_id": i, "status": "absent"})
        s, d = call("POST", f"/api/attendance/mark?grade_level={grade}&section={sec}",
                    {"date": TODAY, "entries": entries})
        print(f"  {grade} {sec}:", "ok" if ok(s) else d)

    # ---------- KG daily reports + observations ----------
    print("Kindergarten:")
    for num, mood, notes in [("S101", "happy", "Great day — sang songs and shared toys."),
                             ("S102", "calm", "Nap time was 45 minutes; ate all lunch.")]:
        st = by_num.get(num)
        if not st:
            continue
        s, d = call("POST", "/api/kg/reports", {
            "student_id": st["id"], "date": TODAY, "mood": mood,
            "meals": [{"meal": "breakfast", "status": "all"}, {"meal": "lunch", "status": "all"},
                      {"meal": "snack", "status": "some"}],
            "nap_minutes": 45, "toileting": "normal",
            "notes": notes, "visible_to_parent": True,
        })
        print(f"  report {st['full_name']}:", "ok" if ok(s) else d)
        s, d = call("POST", "/api/kg/observations", {
            "student_id": st["id"], "domain": "language", "note": "Sang a full song in Amharic.",
            "level": "developing", "observed_on": TODAY, "visible_to_parent": True,
        })
        print(f"  observation {st['full_name']}:", "ok" if ok(s) else d)

    # ---------- announcements ----------
    print("Announcements:")
    for title, body, urgent in [
        ("Parent–Teacher Meeting",
         "The parent–teacher meeting is on Saturday at 10:00 in the school hall. All parents are welcome.", False),
        ("School closed tomorrow",
         "Due to heavy rain, the school will be closed tomorrow. Classes resume the day after.", True),
    ]:
        s, d = call("POST", "/api/announcements/", {
            "title": title, "body": body, "audience": "parents", "is_urgent": urgent,
        })
        print(f"  {title}:", "ok" if ok(s) else d)

    # ---------- fees ----------
    print("Fees:")
    s, structs = call("GET", "/api/fees/structures")
    fs = next((x for x in (structs or []) if x["name"] == "Term 2 Tuition"), None)
    if not fs:
        s, fs = call("POST", "/api/fees/structures", {
            "name": "Term 2 Tuition", "amount": 1500, "grade_level": "grade_6",
            "academic_year": YEAR, "due_date": "2027-01-15",
        })
        print("  structure:", "ok" if ok(s) else fs)
    if fs:
        s, gen = call("POST", f"/api/fees/structures/{fs['id']}/generate", {})
        print("  generate:", gen if ok(s) else gen)
        s, invs = call("GET", "/api/fees/invoices?grade_level=grade_6")
        if ok(s) and invs:
            inv = invs[0]
            s, pay = call("POST", f"/api/fees/invoices/{inv['id']}/payments",
                          {"amount": 500, "method": "cash"})
            print("  payment:", "ok (partial 500)" if ok(s) else pay)

    print("\nDONE.")
    print("Accounts:")
    print("  admin          bfa-admin / admin123")
    print("  teacher KG     teacher-kg / teacher123")
    print("  teacher 1-4    teacher-junior / teacher123")
    print("  teacher 5-8    teacher-senior / teacher123")
    print("  parent Hana    parent-hana / parent123")
    print("  parent Lidya   parent-lidya / parent123")
    print("  school code    " + SCHOOL_CODE)


if __name__ == "__main__":
    main()