from sqlalchemy import and_, or_
from app.models.staff import Staff, ClassAssignment
import csv
import io
import json
import re
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import (
    require_role, get_current_school, require_active_subscription
)
from app.models.user import User, UserRole
from app.models.school import School
from app.models.student import Student, Guardian, Enrollment, GradeLevel

from app.schemas.student import (
    StudentCreate,
    StudentResponse,
    StudentUpdate,
    GuardianCreate,
    GuardianUpdate,
    GuardianResponse,
    EnrollmentCreate,
    EnrollmentResponse,
    EnrollmentHistoryResponse,
)
from app.utils.phone import normalize_phone
from app.utils.security import hash_password
from app.utils.storage import upload_file, delete_file

from pydantic import BaseModel


class StudentBulkDelete(BaseModel):
    student_ids: list[int]


router = APIRouter()

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/jpg"}
MAX_PHOTO_BYTES = 5 * 1024 * 1024  # 5 MB


def _validate_guardian_user(db: Session, school_id: int, user_id):
    """A linked user must be a parent in the same school. None means no link."""
    if user_id is None:
        return
    user = db.query(User).filter(
        User.id == user_id, User.school_id == school_id
    ).first()
    if not user:
        raise HTTPException(status_code=422, detail="Linked user not found in this school")
    if user.role != UserRole.PARENT:
        raise HTTPException(status_code=422, detail="Linked user must have the parent role")


def _link_parent_account(db: Session, school_id: int, guardian: Guardian,
                         username: str | None, password: str | None):
    """Create (or reuse) the parent login the admin chose and link it to the guardian."""
    username = (username or "").strip()
    if not username:
        return None
    user = db.query(User).filter(User.username == username).first()
    if user:
        if user.role != UserRole.PARENT or user.school_id != school_id:
            raise HTTPException(status_code=422,
                                detail=f"Username '{username}' is already taken")
    else:
        if not password or len(password) < 6:
            raise HTTPException(status_code=422,
                                detail="Parent password must be at least 6 characters")
        user = User(
            school_id=school_id,
            username=username,
            full_name=guardian.full_name,
            hashed_password=hash_password(password),
            role=UserRole.PARENT,
            is_active=True,
        )
        db.add(user)
        db.flush()
    guardian.user_id = user.id
    return user


def _student_out(student: Student) -> StudentResponse:
    """Serialize a student, dropping soft-deleted guardians."""
    out = StudentResponse.model_validate(student)
    active_ids = {g.id for g in student.guardians if g.is_active}
    out.guardians = [g for g in out.guardians if g.id in active_ids]
    return out


def _teacher_class_pairs(db: Session, school_id: int, user_id: int) -> set[tuple[str, str]]:
    """(grade_level, section) pairs a teacher is assigned to, via their linked staff record."""
    staff = (
        db.query(Staff)
        .filter(
            Staff.school_id == school_id,
            Staff.user_id == user_id,
            Staff.is_active == True,
        )
        .first()
    )
    if not staff:
        return set()

    rows = (
        db.query(ClassAssignment)
        .filter(
            ClassAssignment.school_id == school_id,
            ClassAssignment.staff_id == staff.id,
        )
        .all()
    )
    return {(r.grade_level, r.section) for r in rows if r.grade_level and r.section}


# ---------- create / list ----------

@router.post("/", response_model=StudentResponse, status_code=status.HTTP_201_CREATED)
def create_student(
    payload: StudentCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    student = Student(
        school_id=school.id,
        student_number=payload.student_number,
        full_name=payload.full_name,
        gender=payload.gender,
        birth_date=payload.birth_date,
        grade_level=payload.grade_level,
        section=payload.section,
        emergency_contact_name=payload.emergency_contact_name,
        emergency_contact_phone=(normalize_phone(payload.emergency_contact_phone)
                                 if payload.emergency_contact_phone else None),
        full_name_arabic=payload.full_name_arabic,
        emirates_id=payload.emirates_id,
        nationality=payload.nationality,
        religion=payload.religion,
        place_of_birth=payload.place_of_birth,
        country_of_birth=payload.country_of_birth,
        passport_number=payload.passport_number,
        passport_expiry=payload.passport_expiry,
        address=payload.address,
        is_student_of_determination=bool(payload.is_student_of_determination),
        sen_category=payload.sen_category,
        sen_sub_category=payload.sen_sub_category,
        sen_severity=payload.sen_severity,
        has_iep=bool(payload.has_iep),
    )
    db.add(student)
    db.flush()

    for g in payload.guardians or []:
        guardian = Guardian(
            student_id=student.id,
            full_name=g.full_name,
            relationship_type=g.relationship_type,
            phone=normalize_phone(g.phone),
            email=g.email,
            emirates_id=g.emirates_id,
            nationality=g.nationality,
        )
        db.add(guardian)
        db.flush()
        _link_parent_account(db, school.id, guardian, payload.parent_username, payload.parent_password)

    # initial enrollment record
    db.add(Enrollment(
        student_id=student.id,
        grade_level=payload.grade_level,
        academic_year="current",
        is_current=True,
    ))

    db.commit()
    db.refresh(student)
    return _student_out(student)


@router.get("/", response_model=list[StudentResponse])
def list_students(
    current_user: User = Depends(require_role(
        UserRole.ADMIN, UserRole.TEACHER, UserRole.FINANCE, UserRole.SUPER_ADMIN
    )),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    q = db.query(Student).filter(Student.school_id == school.id).order_by(Student.full_name)

    if current_user.role == UserRole.TEACHER:
        pairs = _teacher_class_pairs(db, school.id, current_user.id)
        if not pairs:
            return []
        q = q.filter(
            Student.is_active == True,
            or_(*[
                and_(Student.grade_level == g, Student.section == s)
                for g, s in pairs
            ]),
        )

    return [_student_out(s) for s in q.all()]


# ---------- photo upload ----------

@router.post("/{student_id}/photo", response_model=StudentResponse)
async def upload_student_photo(
    student_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(
        Student.id == student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=400, detail="Only JPG/PNG images are allowed")

    content = await file.read()
    if len(content) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=400, detail="Image must be ≤ 5 MB")

    old_url = student.photo_url
    student.photo_url = upload_file(
        school_id=school.id,
        category="student-photos",
        filename=file.filename,
        content=content,
        content_type=file.content_type,
    )
    db.commit()
    db.refresh(student)

    if old_url:
        delete_file(old_url)  # best-effort cleanup

    return _student_out(student)


# ---------- enrollment history / promote ----------

@router.get("/{student_id}/enrollments", response_model=EnrollmentHistoryResponse)
def get_enrollment_history(
    student_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(
        Student.id == student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    return EnrollmentHistoryResponse(
        student_id=student.id,
        enrollments=student.enrollments,
    )


@router.post("/{student_id}/promote", response_model=StudentResponse)
def promote_student(
    student_id: int,
    payload: EnrollmentCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    """
    Promote a student: mark existing enrollments as not current,
    create a new one, and update the student's grade_level.
    """
    student = db.query(Student).filter(
        Student.id == student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    db.query(Enrollment).filter(
        Enrollment.student_id == student.id,
        Enrollment.is_current == True,
    ).update({"is_current": False})

    db.add(Enrollment(
        student_id=student.id,
        grade_level=payload.grade_level,
        academic_year=payload.academic_year,
        is_current=True,
    ))

    student.grade_level = payload.grade_level
    db.commit()
    db.refresh(student)
    return _student_out(student)

@router.put("/{student_id}", response_model=StudentResponse)
def update_student(
    student_id: int,
    payload: StudentUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(
        Student.id == student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    data = payload.model_dump(exclude_unset=True)
    if data.get("emergency_contact_phone"):
        data["emergency_contact_phone"] = normalize_phone(data["emergency_contact_phone"])
    for field, value in data.items():
        setattr(student, field, value)
    db.commit()
    db.refresh(student)
    return _student_out(student)


@router.delete("/{student_id}")
def deactivate_student(
    student_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(
        Student.id == student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    student.is_active = False
    db.commit()
    return {"message": "Student deactivated"}


@router.put("/{student_id}/guardians/{guardian_id}", response_model=GuardianResponse)
def update_guardian(
    student_id: int,
    guardian_id: int,
    payload: GuardianUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    g = db.query(Guardian).join(Student).filter(
        Guardian.id == guardian_id,
        Student.id == student_id,
        Student.school_id == school.id,
        Guardian.is_active == True,
    ).first()
    if not g:
        raise HTTPException(status_code=404, detail="Guardian not found")
    data = payload.model_dump(exclude_unset=True)
    if "user_id" in data:
        _validate_guardian_user(db, school.id, data["user_id"])
    if data.get("phone"):
        data["phone"] = normalize_phone(data["phone"])
    for field, value in data.items():
        setattr(g, field, value)
    db.commit()
    db.refresh(g)
    return g


@router.delete("/{student_id}/guardians/{guardian_id}")
def delete_guardian(
    student_id: int,
    guardian_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    g = db.query(Guardian).join(Student).filter(
        Guardian.id == guardian_id,
        Student.id == student_id,
        Student.school_id == school.id,
        Guardian.is_active == True,
    ).first()
    if not g:
        raise HTTPException(status_code=404, detail="Guardian not found")
    g.is_active = False
    db.commit()
    return {"message": "Guardian removed"}


@router.post("/{student_id}/guardians", response_model=GuardianResponse,
             status_code=status.HTTP_201_CREATED)
def add_guardian(
    student_id: int,
    payload: GuardianCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(
        Student.id == student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    _validate_guardian_user(db, school.id, payload.user_id)

    g = Guardian(
        student_id=student.id,
        full_name=payload.full_name,
        relationship_type=payload.relationship_type,
        phone=normalize_phone(payload.phone) if payload.phone else None,
        email=payload.email,
        user_id=payload.user_id,
        emirates_id=payload.emirates_id,
        nationality=payload.nationality,
    )
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


@router.post("/import")
async def import_students(
    file: UploadFile = File(...),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    """Bulk-create students (+ guardian + optional parent login) from a CSV file."""
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file")

    raw = await file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")

    reader = csv.DictReader(io.StringIO(text))
    fields = {(f or "").strip() for f in (reader.fieldnames or [])}
    if not {"student_number", "full_name", "grade_level"}.issubset(fields):
        raise HTTPException(status_code=422,
                            detail="CSV needs at least the columns: student_number, full_name, grade_level")

    existing = {r[0] for r in db.query(Student.student_number).filter(
        Student.school_id == school.id).all()}

    created = skipped = 0
    errors = []

    for i, raw_row in enumerate(reader, start=2):
        row = {(k or "").strip(): (v or "").strip() for k, v in raw_row.items()}

        num = row.get("student_number", "")
        name = row.get("full_name", "")
        grade_raw = row.get("grade_level", "").lower()

        if not num or not name:
            errors.append(f"Row {i}: student_number and full_name are required")
            continue
        if num in existing:
            skipped += 1
            continue
        try:
            grade = GradeLevel(grade_raw)
        except ValueError:
            errors.append(f"Row {i}: invalid grade_level '{grade_raw}'")
            continue

        student = Student(
            school_id=school.id,
            student_number=num,
            full_name=name,
            gender=row.get("gender") or None,
            grade_level=grade,
            section=row.get("section") or None,
            emergency_contact_name=row.get("emergency_contact_name") or None,
            emergency_contact_phone=(normalize_phone(row["emergency_contact_phone"])
                                     if row.get("emergency_contact_phone") else None),
        )
        db.add(student)
        db.flush()

        guardian = None
        g_name = row.get("guardian_name")
        g_phone = row.get("guardian_phone")
        if g_name and g_phone:
            guardian = Guardian(
                student_id=student.id,
                full_name=g_name,
                relationship_type=row.get("guardian_relationship") or "guardian",
                phone=normalize_phone(g_phone),
                email=row.get("guardian_email") or None,
            )
            db.add(guardian)
            db.flush()
        elif g_name and not g_phone:
            errors.append(f"Row {i}: guardian_name given without guardian_phone — guardian skipped")

        if guardian:
            _link_parent_account(db, school.id, guardian,
                                 row.get("parent_username"), row.get("parent_password"))

        db.add(Enrollment(
            student_id=student.id,
            grade_level=grade,
            academic_year="current",
            is_current=True,
        ))

        existing.add(num)
        created += 1

    db.commit()
    return {"created": created, "skipped": skipped, "errors": errors}


def _read_upload_table(filename: str, content: bytes):
    """Read a .csv / .xlsx / .docx table into rows of strings."""
    name = (filename or "").lower()
    if name.endswith(".xlsx") or name.endswith(".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
        ws = wb.worksheets[0]
        rows = [["" if c is None else str(c).strip() for c in r]
                for r in ws.iter_rows(values_only=True)]
        return rows, f"Excel sheet '{ws.title}'"
    if name.endswith(".docx"):
        from docx import Document
        doc = Document(io.BytesIO(content))
        if not doc.tables:
            return [], "no table found in the Word file"
        t = doc.tables[0]
        rows = [[c.text.strip() for c in r.cells] for r in t.rows]
        return rows, "Word table"
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1")
    return [list(r) for r in csv.reader(io.StringIO(text))], "CSV"


def _parse_date_value(v):
    v = (v or "").strip()
    if not v:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(v, fmt).date()
        except ValueError:
            continue
    return None


def _parse_grade_value(v):
    v = (v or "").strip().lower().replace(" ", "_")
    if not v:
        return None
    if v.isdigit():
        v = f"grade_{v}"
    try:
        return GradeLevel(v)
    except ValueError:
        return None


@router.post("/import-file")
async def import_students_file(
    file: UploadFile = File(...),
    mapping: str = Form(None),
    grade_default: str = Form(None),
    section_default: str = Form(None),
    parent_password: str = Form(None),
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    """Upload an Excel / Word / CSV student list.

    Called without `mapping` -> returns the columns + sample rows (preview).
    Called with `mapping` (JSON of column indexes) -> creates the students.
    """
    content = await file.read()
    rows, note = _read_upload_table(file.filename, content)
    rows = [r for r in rows if any(str(c or "").strip() for c in r)]
    if not rows:
        raise HTTPException(status_code=422, detail=f"No rows found ({note})")

    if not mapping:
        return {
            "mode": "preview",
            "note": note,
            "columns": [str(c) for c in rows[0]],
            "row_count": len(rows) - 1,
            "sample_rows": rows[1:6],
        }

    try:
        m = json.loads(mapping)
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid column mapping")

    def idx(key):
        v = m.get(key)
        try:
            v = int(v)
        except (TypeError, ValueError):
            return None
        return v if v >= 0 else None

    name_i = idx("name")
    if name_i is None:
        raise HTTPException(status_code=422, detail="Choose the column that holds the student name")

    gender_i, grade_i, section_i = idx("gender"), idx("grade"), idx("section")
    number_i, gname_i, gphone_i = idx("student_number"), idx("guardian_name"), idx("guardian_phone")
    second_i = idx("second_name")
    dob_i = idx("birth_date")
    ar_i = idx("full_name_arabic")
    eid_i = idx("emirates_id")
    nat_i = idx("nationality")
    rel_i = idx("religion")
    pob_i = idx("place_of_birth")
    cob_i = idx("country_of_birth")
    pp_i = idx("passport_number")
    ppx_i = idx("passport_expiry")
    addr_i = idx("address")
    sen_i = idx("is_student_of_determination")
    geid_i = idx("guardian_emirates_id")
    gnat_i = idx("guardian_nationality")

    if parent_password and len(parent_password) < 6:
        raise HTTPException(status_code=422, detail="Parent password must be at least 6 characters")

    existing_nums = {r[0] for r in db.query(Student.student_number).filter(
        Student.school_id == school.id).all()}
    max_num = 0
    for n in existing_nums:
        mm = re.search(r"(\d+)\s*$", n or "")
        if mm:
            max_num = max(max_num, int(mm.group(1)))

    created = skipped = 0
    errors = []

    for i, r in enumerate(rows[1:], start=2):
        def cell(j):
            if j is None or j >= len(r):
                return ""
            return str(r[j] or "").strip()

        name = " ".join(x for x in (cell(name_i), cell(second_i)) if x)
        if not name:
            continue

        grade = _parse_grade_value(cell(grade_i)) or _parse_grade_value(grade_default)
        if not grade:
            errors.append(f"Row {i}: no grade (map the grade column or pick a default grade)")
            continue
        section = cell(section_i) or (section_default or "").strip() or None

        num = cell(number_i)
        if not num or num in existing_nums:
            while True:
                max_num += 1
                candidate = f"S{max_num:03d}"
                if candidate not in existing_nums:
                    num = candidate
                    break

        dup = db.query(Student).filter(
            Student.school_id == school.id, Student.full_name == name,
            Student.grade_level == grade, Student.section == section,
        ).first()
        if dup:
            skipped += 1
            continue

        g_raw = cell(gender_i).lower()
        gender = None
        if g_raw:
            if g_raw in ("m", "male", "boy", "ወንድ") or g_raw.startswith("m"):
                gender = "male"
            elif g_raw in ("f", "female", "girl", "ሴት") or g_raw.startswith("f"):
                gender = "female"

        sen_raw = cell(sen_i).lower()
        is_sen = sen_raw in ("yes", "y", "1", "true", "student of determination")

        student = Student(
            school_id=school.id, student_number=num, full_name=name, gender=gender,
            grade_level=grade, section=section,
            birth_date=_parse_date_value(cell(dob_i)),
            full_name_arabic=cell(ar_i) or None,
            emirates_id=cell(eid_i) or None,
            nationality=cell(nat_i) or None,
            religion=cell(rel_i) or None,
            place_of_birth=cell(pob_i) or None,
            country_of_birth=cell(cob_i) or None,
            passport_number=cell(pp_i) or None,
            passport_expiry=_parse_date_value(cell(ppx_i)),
            address=cell(addr_i) or None,
            is_student_of_determination=is_sen,
        )
        db.add(student)
        db.flush()
        db.add(Enrollment(student_id=student.id, grade_level=grade,
                          academic_year="current", is_current=True))

        g_name = cell(gname_i) or cell(second_i)
        g_phone = cell(gphone_i)
        if g_name and g_phone:
            guardian = Guardian(student_id=student.id, full_name=g_name,
                                relationship_type="guardian", phone=normalize_phone(g_phone),
                                emirates_id=cell(geid_i) or None,
                                nationality=cell(gnat_i) or None)
            db.add(guardian)
            db.flush()
            if parent_password:
                _link_parent_account(db, school.id, guardian,
                                     f"parent-{num.lower()}", parent_password)

        existing_nums.add(num)
        created += 1

    db.commit()
    return {"mode": "done", "created": created, "skipped": skipped, "errors": errors}


@router.post("/bulk-delete")
def bulk_delete_students(
    payload: StudentBulkDelete,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    """Permanently delete the given students of this school."""
    ids = payload.student_ids or []
    students = db.query(Student).filter(
        Student.id.in_(ids), Student.school_id == school.id
    ).all()
    deleted = 0
    failed = []
    for s in students:
        try:
            db.delete(s)
            db.commit()
            deleted += 1
        except Exception:
            db.rollback()
            failed.append(s.id)

    from app.utils.audit import log_user
    log_user(db, current_user, "students_deleted", entity="student",
             entity_id=",".join(str(x) for x in ids)[:60],
             details={"deleted": deleted, "failed": len(failed)})
    return {"deleted": deleted, "failed": failed}
    

