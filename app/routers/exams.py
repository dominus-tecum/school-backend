from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status, File, UploadFile
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

from app.database import get_db
from app.dependencies import get_current_user, require_role, get_current_school, require_active_subscription
from app.models.user import User, UserRole
from app.models.school import School
from app.models.student import Student, Guardian, GradeLevel
from app.models.staff import Staff, ClassAssignment
from app.models.exam import Exam, Question, StudentScore, QuestionType
from app.models.topic import Topic
from app.schemas.exam import (
    ExamCreate, ExamResponse, QuestionCreate, QuestionUpdate, QuestionResponse,
    ScoresBulkSubmit, DiagnosticReleaseUpdate,
    StudentResult, DiagnosticResponse, TopicBreakdown, MissedQuestion,
)

from app.utils.storage import upload_file, delete_file

router = APIRouter()


def _teacher_owns_class(db, school_id, user, grade_level, section=None):
    """Exams are per grade: a teacher owns an exam if assigned to any section of that grade."""
    if user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
        return True
    staff = db.query(Staff).filter(
        Staff.school_id == school_id, Staff.user_id == user.id,
        Staff.is_active == True,
    ).first()
    if not staff:
        return False
    return db.query(ClassAssignment).filter(
        ClassAssignment.school_id == school_id,
        ClassAssignment.staff_id == staff.id,
        ClassAssignment.grade_level == grade_level,
    ).first() is not None


def _teacher_owns_section(db, school_id, user, grade_level, section):
    """True if the teacher is assigned to exactly this (grade, section)."""
    if user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
        return True
    staff = db.query(Staff).filter(
        Staff.school_id == school_id, Staff.user_id == user.id,
        Staff.is_active == True,
    ).first()
    if not staff:
        return False
    q = db.query(ClassAssignment).filter(
        ClassAssignment.school_id == school_id,
        ClassAssignment.staff_id == staff.id,
        ClassAssignment.grade_level == grade_level,
    )
    if section is None:
        q = q.filter(ClassAssignment.section.is_(None))
    else:
        q = q.filter(ClassAssignment.section == section)
    return q.first() is not None


def _correct_answer_display(q: Question):
    """The 'correct answer' to show on the report, per type."""
    if q.type == QuestionType.MATCHING:
        return {"matching_pairs": q.matching_pairs}
    if q.type == QuestionType.EXPLAIN:
        return {"marking_guide": q.marking_guide}
    return {"correct_answer": q.correct_answer}

def _grade_enum(value):
    try:
        return GradeLevel(value)
    except (ValueError, TypeError):
        return None    


# ---------- Exams ----------
@router.post("/", response_model=ExamResponse, status_code=status.HTTP_201_CREATED)
def create_exam(
    payload: ExamCreate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    if not _teacher_owns_class(db, school.id, current_user, payload.grade_level, payload.section):
        raise HTTPException(status_code=403, detail="Not your class")
    if _grade_enum(payload.grade_level) is None:
        raise HTTPException(status_code=422, detail=f"Invalid grade_level: {payload.grade_level}")
    exam = Exam(
        school_id=school.id,
        grade_level=payload.grade_level,
        section=None,  # exams are per grade; all sections share one exam
        subject=payload.subject,
        term=payload.term,
        academic_year=payload.academic_year,
        date=payload.date,
        created_by=current_user.id,
    )
    db.add(exam)
    db.commit()
    db.refresh(exam)
    return exam


@router.get("/", response_model=list[ExamResponse])
def list_exams(
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER, UserRole.FINANCE)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    q = db.query(Exam).filter(Exam.school_id == school.id, Exam.is_active == True)
    if current_user.role == UserRole.TEACHER:
        staff = db.query(Staff).filter(
            Staff.user_id == current_user.id, Staff.school_id == school.id,
            Staff.is_active == True,
        ).first()
        if not staff:
            return []
        assigned = db.query(ClassAssignment).filter(
            ClassAssignment.school_id == school.id, ClassAssignment.staff_id == staff.id
        ).all()
        if not assigned:
            return []
        q = q.filter(Exam.grade_level.in_({a.grade_level for a in assigned}))
    return q.order_by(Exam.created_at.desc()).all()


# ---------- Questions ----------
@router.post("/{exam_id}/questions", response_model=list[QuestionResponse],
             status_code=status.HTTP_201_CREATED)
def add_questions(
    exam_id: int,
    payload: list[QuestionCreate],
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    exam = db.query(Exam).filter(Exam.id == exam_id, Exam.school_id == school.id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    if not _teacher_owns_class(db, school.id, current_user, exam.grade_level, exam.section):
        raise HTTPException(status_code=403, detail="Not your class")
    created = []
    for item in payload:
        t = QuestionType(item.type)

        # validate topic exists in this school
        if item.topic_id is not None:
            t_exists = db.query(Topic).filter(
                Topic.id == item.topic_id, Topic.school_id == school.id
            ).first()
            if not t_exists:
                raise HTTPException(status_code=422,
                    detail=f"Question order {item.order}: topic {item.topic_id} not found")

        # type-specific validation
        if t == QuestionType.MULTIPLE_CHOICE:
            if not item.options or not isinstance(item.options, list) or len(item.options) < 2:
                raise HTTPException(status_code=422,
                    detail=f"Question order {item.order}: multiple_choice requires at least 2 options")
            if not item.correct_answer:
                raise HTTPException(status_code=422,
                    detail=f"Question order {item.order}: multiple_choice requires correct_answer")
            keys = [o.get("key") for o in item.options if isinstance(o, dict)]
            if item.correct_answer not in keys:
                raise HTTPException(status_code=422,
                    detail=f"Question order {item.order}: correct_answer must be one of the option keys")
        elif t == QuestionType.TRUE_FALSE:
            if item.correct_answer not in ("true", "false"):
                raise HTTPException(status_code=422,
                    detail=f"Question order {item.order}: true_false requires correct_answer 'true' or 'false'")
        elif t == QuestionType.MATCHING:
            if not item.matching_pairs or not isinstance(item.matching_pairs, list) or len(item.matching_pairs) < 2:
                raise HTTPException(status_code=422,
                    detail=f"Question order {item.order}: matching requires at least 2 matching_pairs")
            for p in item.matching_pairs:
                if not isinstance(p, dict) or "left" not in p or "right" not in p:
                    raise HTTPException(status_code=422,
                        detail=f"Question order {item.order}: each matching pair needs 'left' and 'right'")
        elif t == QuestionType.EXPLAIN:
            if not item.marking_guide:
                raise HTTPException(status_code=422,
                    detail=f"Question order {item.order}: explain requires marking_guide")

        q = Question(
            exam_id=exam.id,
            order=item.order,
            type=t,
            text=item.text,
            topic_id=item.topic_id,
            marks=item.marks,
            correct_answer=item.correct_answer,
            options=item.options,
            matching_pairs=item.matching_pairs,
            marking_guide=item.marking_guide,
        )
        db.add(q)
        created.append(q)


    db.flush()
    from sqlalchemy import func
    exam.total_marks = db.query(func.coalesce(func.sum(Question.marks), 0)).filter(
        Question.exam_id == exam.id
    ).scalar() or 0
    db.commit()
    for q in created:
        db.refresh(q)
    return created


@router.get("/{exam_id}/questions", response_model=list[QuestionResponse])
def list_questions(
    exam_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    exam = db.query(Exam).filter(Exam.id == exam_id, Exam.school_id == school.id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    if not _teacher_owns_class(db, school.id, current_user, exam.grade_level, exam.section):
        raise HTTPException(status_code=403, detail="Not your class")
    return db.query(Question).filter(Question.exam_id == exam.id).order_by(Question.order).all()



@router.put("/{exam_id}/questions/{question_id}", response_model=QuestionResponse)
def update_question(
    exam_id: int,
    question_id: int,
    payload: QuestionUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    exam = db.query(Exam).filter(Exam.id == exam_id, Exam.school_id == school.id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    if not _teacher_owns_class(db, school.id, current_user, exam.grade_level, exam.section):
        raise HTTPException(status_code=403, detail="Not your class")

    q = db.query(Question).filter(
        Question.id == question_id, Question.exam_id == exam.id
    ).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")

    # if there are already scores for this question, do not allow changing marks or type-specific answer key
    has_scores = db.query(StudentScore).filter(StudentScore.question_id == q.id).first() is not None
    if has_scores and ("marks" in payload.model_dump(exclude_unset=True)
                       or "correct_answer" in payload.model_dump(exclude_unset=True)
                       or "matching_pairs" in payload.model_dump(exclude_unset=True)
                       or "options" in payload.model_dump(exclude_unset=True)):
        raise HTTPException(
            status_code=400,
            detail="Scores already entered for this question; cannot change marks or answer key"
        )

    data = payload.model_dump(exclude_unset=True)
    t = q.type

    # type-specific validation on the merged result
    merged_correct = data.get("correct_answer", q.correct_answer)
    merged_options = data.get("options", q.options)
    merged_pairs = data.get("matching_pairs", q.matching_pairs)
    merged_guide = data.get("marking_guide", q.marking_guide)

    if t == QuestionType.MULTIPLE_CHOICE:
        if not merged_options or len(merged_options) < 2:
            raise HTTPException(status_code=422, detail="multiple_choice requires at least 2 options")
        keys = [o.get("key") for o in merged_options if isinstance(o, dict)]
        if merged_correct not in keys:
            raise HTTPException(status_code=422, detail="correct_answer must be one of the option keys")
    elif t == QuestionType.TRUE_FALSE:
        if merged_correct not in ("true", "false"):
            raise HTTPException(status_code=422, detail="true_false requires correct_answer 'true' or 'false'")
    elif t == QuestionType.MATCHING:
        if not merged_pairs or len(merged_pairs) < 2:
            raise HTTPException(status_code=422, detail="matching requires at least 2 matching_pairs")
    elif t == QuestionType.EXPLAIN:
        if not merged_guide:
            raise HTTPException(status_code=422, detail="explain requires marking_guide")

    for field, value in data.items():
        setattr(q, field, value)
    db.commit()
    db.refresh(q)
    return q


@router.delete("/{exam_id}/questions/{question_id}")
def delete_question(
    exam_id: int,
    question_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    exam = db.query(Exam).filter(Exam.id == exam_id, Exam.school_id == school.id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    if not _teacher_owns_class(db, school.id, current_user, exam.grade_level, exam.section):
        raise HTTPException(status_code=403, detail="Not your class")

    q = db.query(Question).filter(
        Question.id == question_id, Question.exam_id == exam.id
    ).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")

    has_scores = db.query(StudentScore).filter(StudentScore.question_id == q.id).first() is not None
    if has_scores:
        raise HTTPException(
            status_code=400,
            detail="Scores already entered for this question; delete the scores first"
        )

    db.delete(q)
    db.flush()
    from sqlalchemy import func
    exam.total_marks = db.query(func.coalesce(func.sum(Question.marks), 0)).filter(
        Question.exam_id == exam.id
    ).scalar() or 0
    db.commit()
    return {"message": "Question deleted", "total_marks": exam.total_marks}



# ---------- Scores (the wrong-questions-only bulk entry) ----------
@router.post("/{exam_id}/scores")
def submit_scores(
    exam_id: int,
    payload: ScoresBulkSubmit,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    exam = db.query(Exam).filter(Exam.id == exam_id, Exam.school_id == school.id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    if not _teacher_owns_class(db, school.id, current_user, exam.grade_level, exam.section):
        raise HTTPException(status_code=403, detail="Not your class")

    questions = db.query(Question).filter(Question.exam_id == exam.id).all()
    qmap = {q.id: q for q in questions}
    now = datetime.now(timezone.utc)
    saved = 0

    for sub in payload.students:
        student = db.query(Student).filter(
          Student.id == sub.student_id, Student.school_id == school.id
        ).first()
        if not student:
            raise HTTPException(status_code=404, detail=f"Student {sub.student_id} not found")
        if current_user.role == UserRole.TEACHER and not _teacher_owns_section(
            db, school.id, current_user, student.grade_level, student.section
        ):
            raise HTTPException(status_code=403,
                                detail=f"Student {sub.student_id} is not in your section")
        wrong_map = {}
        for w in sub.wrong_questions:
            if w.question_id not in qmap:
                raise HTTPException(status_code=422, detail=f"Question {w.question_id} not in exam")
            wrong_map[w.question_id] = w

        for q in questions:
            w = wrong_map.get(q.id)
            is_correct = w is None
            marks = q.marks if is_correct else 0.0
            existing = db.query(StudentScore).filter(
                StudentScore.student_id == student.id,
                StudentScore.question_id == q.id,
            ).first()
            if existing:
                existing.is_correct = is_correct
                existing.marks_awarded = marks
                existing.student_answer = w.student_answer if w else None
                existing.notes = w.notes if w else None
                existing.marked_by = current_user.id
                existing.marked_at = now
            else:
                db.add(StudentScore(
                    school_id=school.id,
                    student_id=student.id,
                    question_id=q.id,
                    is_correct=is_correct,
                    marks_awarded=marks,
                    student_answer=w.student_answer if w else None,
                    notes=w.notes if w else None,
                    marked_by=current_user.id,
                    marked_at=now,
                ))
            saved += 1
    db.commit()
    return {"saved": saved, "students": len(payload.students)}


# ---------- Results (computed) ----------
@router.get("/{exam_id}/results", response_model=list[StudentResult])
def exam_results(
    exam_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    exam = db.query(Exam).filter(Exam.id == exam_id, Exam.school_id == school.id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")

    # all students in the exam's class
    sq = db.query(Student).filter(Student.school_id == school.id)
    gl = _grade_enum(exam.grade_level)
    if gl is not None:
        sq = sq.filter(Student.grade_level == gl)
    if exam.section:
        sq = sq.filter(Student.section == exam.section)
    students = sq.order_by(Student.full_name).all()
    if current_user.role == UserRole.TEACHER:
        students = [
            s for s in students
            if _teacher_owns_section(db, school.id, current_user, s.grade_level, s.section)
        ]

    rows = []
    for st in students:
        obtained = db.query(StudentScore).join(Question).filter(
            StudentScore.student_id == st.id,
            Question.exam_id == exam.id,
        ).with_entities(StudentScore.marks_awarded).all()
        if not obtained:
            continue  # not marked yet — no score to show
        obt = sum(r[0] or 0 for r in obtained)
        pct = (obt / exam.total_marks * 100) if exam.total_marks else 0
        rows.append({
            "student_id": st.id,
            "student_name": st.full_name,
            "obtained_marks": round(obt, 2),
            "total_marks": exam.total_marks,
            "percentage": round(pct, 2),
        })
    rows.sort(key=lambda r: r["student_name"])
    return rows


# ---------- Diagnostic (parent-gated by release date) ----------
@router.delete("/{exam_id}")
def delete_exam(
    exam_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    """Permanently delete an exam together with its questions and scores."""
    exam = db.query(Exam).filter(Exam.id == exam_id, Exam.school_id == school.id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    db.delete(exam)
    db.commit()
    return {"message": "Exam deleted"}


@router.post("/{exam_id}/questions/{question_id}/image", response_model=QuestionResponse)
async def upload_question_image(
    exam_id: int,
    question_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.TEACHER)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    """Attach an image (graph / diagram) to a question."""
    q = db.query(Question).join(Exam).filter(
        Question.id == question_id,
        Question.exam_id == exam_id,
        Exam.school_id == school.id,
    ).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")
    if current_user.role == UserRole.TEACHER and not _teacher_owns_class(
        db, school.id, current_user, q.exam.grade_level
    ):
        raise HTTPException(status_code=403, detail="Not your class")

    if file.content_type not in ("image/jpeg", "image/png", "image/jpg"):
        raise HTTPException(status_code=400, detail="Only JPG/PNG images are allowed")
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image must be ≤ 5 MB")

    old = q.image_url
    try:
        q.image_url = upload_file(
            school_id=school.id,
            category="question-images",
            filename=file.filename,
            content=content,
            content_type=file.content_type,
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Upload failed: {e}")
    db.commit()
    db.refresh(q)
    if old:
        delete_file(old)
    return q


@router.get("/{exam_id}/diagnostic/{student_id}", response_model=DiagnosticResponse)
def diagnostic(
    exam_id: int,
    student_id: int,
    current_user: User = Depends(get_current_user),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    exam = db.query(Exam).filter(Exam.id == exam_id, Exam.school_id == school.id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    student = db.query(Student).filter(
        Student.id == student_id, Student.school_id == school.id
    ).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    # parent gate
    if current_user.role == UserRole.PARENT:
        link = db.query(Guardian).filter(
            Guardian.user_id == current_user.id, Guardian.student_id == student.id
        ).first()
        if not link:
            raise HTTPException(status_code=403, detail="Not your child")
                
        release = exam.diagnostic_release_date
        if release is not None and release.tzinfo is None:
            release = release.replace(tzinfo=timezone.utc)
        if not release or datetime.now(timezone.utc) < release:
            raise HTTPException(status_code=403, detail="Diagnostic report not yet released")
    elif current_user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN, UserRole.TEACHER):
        raise HTTPException(status_code=403, detail="Not allowed")
    elif current_user.role == UserRole.TEACHER and not _teacher_owns_section(
        db, school.id, current_user, student.grade_level, student.section
    ):
        raise HTTPException(status_code=403, detail="Not your student")

    questions = db.query(Question).filter(Question.exam_id == exam.id).order_by(Question.order).all()
    scores = {s.question_id: s for s in db.query(StudentScore).filter(
        StudentScore.student_id == student.id,
        StudentScore.question_id.in_([q.id for q in questions]),
    ).all()}

    obtained = sum((scores[q.id].marks_awarded if q.id in scores else 0) for q in questions)

    # topic breakdown
    topic_map = {}
    for q in questions:
        key = q.topic_id
        topic_map.setdefault(key, {"total_q": 0, "correct_q": 0, "total_m": 0.0, "obt_m": 0.0})
        t = topic_map[key]
        t["total_q"] += 1
        t["total_m"] += q.marks
        sc = scores.get(q.id)
        if sc and sc.is_correct:
            t["correct_q"] += 1
        t["obt_m"] += (sc.marks_awarded if sc else 0)

    topics = {t.id: t for t in db.query(Topic).filter(Topic.school_id == school.id).all()}
    breakdown = []
    for tid, agg in topic_map.items():
        tname = topics[tid].name if tid and tid in topics else "Unassigned"
        breakdown.append(TopicBreakdown(
            topic_id=tid,
            topic_name=tname,
            total_questions=agg["total_q"],
            correct_questions=agg["correct_q"],
            total_marks=round(agg["total_m"], 2),
            obtained_marks=round(agg["obt_m"], 2),
            lost_marks=round(agg["total_m"] - agg["obt_m"], 2),
        ))

    # missed questions (any is_correct == False; absent score => not yet entered => treat as missed?
    # We treat only explicitly false scores as missed; if no score row, default to full marks per Twist 1.)
    missed = []
    for q in questions:
        sc = scores.get(q.id)
        if sc and not sc.is_correct:
            ca = _correct_answer_display(q)
            missed.append(MissedQuestion(
                question_id=q.id,
                order=q.order,
                text=q.text,
                type=q.type.value,
                marks=q.marks,
                options=q.options,
                image_url=q.image_url,
                correct_answer=ca.get("correct_answer"),
                matching_pairs=ca.get("matching_pairs"),
                marking_guide=ca.get("marking_guide"),
                student_answer=sc.student_answer,
                teacher_note=sc.notes,
            ))

    rec = None
    if breakdown:
        worst = max(breakdown, key=lambda b: b.lost_marks)
        if worst.lost_marks > 0:
            rec = f"Focus on {worst.topic_name}."

    return DiagnosticResponse(
        exam_id=exam.id,
        student_id=student.id,
        student_name=student.full_name,
        obtained_marks=round(obtained, 2),
        total_marks=exam.total_marks,
        percentage=round((obtained / exam.total_marks * 100) if exam.total_marks else 0, 2),
        
        topic_breakdown=breakdown,
        missed_questions=missed,
        recommendation=rec,
    )


# ---------- Superadmin release-date gate ----------
@router.patch("/{exam_id}/diagnostic-release", response_model=ExamResponse)
def set_diagnostic_release(
    exam_id: int,
    payload: DiagnosticReleaseUpdate,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    exam = db.query(Exam).filter(
        Exam.id == exam_id, Exam.school_id == school.id
    ).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    exam.diagnostic_release_date = payload.diagnostic_release_date
    db.commit()
    db.refresh(exam)
    return exam