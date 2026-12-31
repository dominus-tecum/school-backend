import json
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.dependencies import (
    get_current_user, get_current_school,
    require_role, require_active_subscription,
)
from app.models.student import Student, Guardian, GradeLevel
from app.models.school import School
from app.models.user import User, UserRole
from app.models.fee import FeeStructure, Invoice, Payment, FeeReminder
from app.schemas.fee import (
    FeeStructureCreate, FeeStructureUpdate, FeeStructureResponse,
    InvoiceGenerateRequest, InvoiceGenerateResponse, InvoiceResponse,
    PaymentCreate, PaymentResponse, ChapaInitResponse, ChapaVerifyResponse,
    SummaryResponse, ReminderRunResponse,
)
from app.utils import chapa
from app.utils.notify import notify_student_parents

router = APIRouter()

ADMIN_ROLES = (UserRole.ADMIN, UserRole.FINANCE)


# ---------- helpers ----------

def _grade_enum(value):
    try:
        return GradeLevel(value)
    except (ValueError, TypeError):
        return None


def _invoice_status(inv: Invoice) -> str:
    if inv.status == "void":
        return "void"
    if inv.status == "paid" or (inv.amount_paid or 0) >= (inv.amount or 0):
        return "paid"
    if inv.due_date and inv.due_date < date.today():
        return "overdue"
    return inv.status  # unpaid | partial


def _invoice_out(inv: Invoice) -> dict:
    amt = inv.amount or Decimal("0")
    paid = inv.amount_paid or Decimal("0")
    return {
        "id": inv.id,
        "student_id": inv.student_id,
        "student_name": inv.student.full_name if inv.student else "",
        "student_number": inv.student.student_number if inv.student else "",
        "fee_structure_id": inv.fee_structure_id,
        "fee_name": inv.fee_structure.name if inv.fee_structure else "",
        "amount": float(amt),
        "amount_paid": float(paid),
        "balance": float(amt - paid),
        "status": _invoice_status(inv),
        "due_date": inv.due_date,
        "academic_year": inv.academic_year,
    }


def _apply_payment(inv: Invoice, amount: Decimal):
    inv.amount_paid = (inv.amount_paid or Decimal("0")) + amount
    if inv.amount_paid >= inv.amount:
        inv.amount_paid = inv.amount
        inv.status = "paid"
    else:
        inv.status = "partial"


def _parent_children_ids(db: Session, school_id: int, user: User):
    rows = db.query(Guardian.student_id).join(
        Student, Student.id == Guardian.student_id
    ).filter(
        Guardian.user_id == user.id,
        Guardian.is_active == True,
        Student.school_id == school_id,
        Student.is_active == True,
    ).all()
    return [r[0] for r in rows]


# ---------- fee structures ----------

@router.get("/structures", response_model=list[FeeStructureResponse])
def list_structures(
    current_user: User = Depends(require_role(*ADMIN_ROLES)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    return db.query(FeeStructure).filter(
        FeeStructure.school_id == school.id
    ).order_by(FeeStructure.due_date.desc()).all()


@router.post("/structures", response_model=FeeStructureResponse, status_code=201)
def create_structure(
    payload: FeeStructureCreate,
    current_user: User = Depends(require_role(*ADMIN_ROLES)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    gl = None
    if payload.grade_level:
        gl = _grade_enum(payload.grade_level)
        if gl is None:
            raise HTTPException(status_code=422,
                                detail=f"Invalid grade_level: {payload.grade_level}")
    fs = FeeStructure(
        school_id=school.id,
        name=payload.name,
        amount=Decimal(str(payload.amount)),
        grade_level=gl,
        section=payload.section,
        academic_year=payload.academic_year,
        term=payload.term,
        due_date=payload.due_date,
    )
    db.add(fs)
    db.commit()
    db.refresh(fs)
    return fs


@router.put("/structures/{structure_id}", response_model=FeeStructureResponse)
def update_structure(
    structure_id: int,
    payload: FeeStructureUpdate,
    current_user: User = Depends(require_role(*ADMIN_ROLES)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    fs = db.query(FeeStructure).filter(
        FeeStructure.id == structure_id, FeeStructure.school_id == school.id
    ).first()
    if not fs:
        raise HTTPException(status_code=404, detail="Fee structure not found")

    data = payload.model_dump(exclude_unset=True)

    if "amount" in data:
        new_amount = Decimal(str(data["amount"]))
        if new_amount != fs.amount:
            used = db.query(Invoice).filter(Invoice.fee_structure_id == fs.id).count()
            if used:
                raise HTTPException(status_code=409,
                    detail="Invoices already exist for this fee; amount cannot be changed")
        data["amount"] = new_amount

    if "grade_level" in data:
        if data["grade_level"]:
            gl = _grade_enum(data["grade_level"])
            if gl is None:
                raise HTTPException(status_code=422,
                                    detail=f"Invalid grade_level: {data['grade_level']}")
            data["grade_level"] = gl
        else:
            data["grade_level"] = None

    for field, value in data.items():
        setattr(fs, field, value)
    db.commit()
    db.refresh(fs)
    return fs


@router.delete("/structures/{structure_id}")
def deactivate_structure(
    structure_id: int,
    current_user: User = Depends(require_role(*ADMIN_ROLES)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    fs = db.query(FeeStructure).filter(
        FeeStructure.id == structure_id, FeeStructure.school_id == school.id
    ).first()
    if not fs:
        raise HTTPException(status_code=404, detail="Fee structure not found")
    fs.is_active = False
    db.commit()
    return {"message": "Fee structure deactivated"}


@router.post("/structures/{structure_id}/generate", response_model=InvoiceGenerateResponse)
def generate_invoices(
    structure_id: int,
    payload: InvoiceGenerateRequest,
    current_user: User = Depends(require_role(*ADMIN_ROLES)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    fs = db.query(FeeStructure).filter(
        FeeStructure.id == structure_id,
        FeeStructure.school_id == school.id,
        FeeStructure.is_active == True,
    ).first()
    if not fs:
        raise HTTPException(status_code=404, detail="Fee structure not found")

    q = db.query(Student).filter(
        Student.school_id == school.id, Student.is_active == True
    )

    grade = payload.grade_level or (fs.grade_level.value if fs.grade_level else None)
    if grade:
        gl = _grade_enum(grade)
        if gl is None:
            raise HTTPException(status_code=422, detail=f"Invalid grade_level: {grade}")
        q = q.filter(Student.grade_level == gl)

    section = payload.section if payload.section is not None else fs.section
    if section:
        q = q.filter(Student.section == section)

    existing = {r[0] for r in db.query(Invoice.student_id).filter(
        Invoice.fee_structure_id == fs.id
    ).all()}

    created = skipped = 0
    for st in q.all():
        if st.id in existing:
            skipped += 1
            continue
        db.add(Invoice(
            school_id=school.id,
            student_id=st.id,
            fee_structure_id=fs.id,
            amount=fs.amount,
            amount_paid=Decimal("0"),
            status="unpaid",
            due_date=fs.due_date,
            academic_year=fs.academic_year,
        ))
        created += 1
    db.commit()
    return {"created": created, "skipped": skipped}


# ---------- invoices ----------

@router.get("/invoices", response_model=list[InvoiceResponse])
def list_invoices(
    grade_level: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    academic_year: Optional[str] = None,
    q: Optional[str] = None,
    current_user: User = Depends(require_role(*ADMIN_ROLES)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    iq = db.query(Invoice).join(Student, Student.id == Invoice.student_id).filter(
        Invoice.school_id == school.id
    )
    if grade_level:
        gl = _grade_enum(grade_level)
        if gl is None:
            raise HTTPException(status_code=422, detail=f"Invalid grade_level: {grade_level}")
        iq = iq.filter(Student.grade_level == gl)
    if academic_year:
        iq = iq.filter(Invoice.academic_year == academic_year)
    if q:
        like = f"%{q}%"
        iq = iq.filter(or_(Student.full_name.ilike(like),
                           Student.student_number.ilike(like)))

    rows = iq.order_by(Invoice.due_date, Invoice.id).all()
    if status_filter:
        rows = [r for r in rows if _invoice_status(r) == status_filter]
    return [_invoice_out(r) for r in rows]


@router.post("/invoices/{invoice_id}/payments", response_model=PaymentResponse, status_code=201)
def record_payment(
    invoice_id: int,
    payload: PaymentCreate,
    current_user: User = Depends(require_role(*ADMIN_ROLES)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    inv = db.query(Invoice).filter(
        Invoice.id == invoice_id, Invoice.school_id == school.id
    ).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if inv.status == "void":
        raise HTTPException(status_code=409, detail="Invoice is void")
    if inv.status == "paid":
        raise HTTPException(status_code=409, detail="Invoice is already paid")

    amount = Decimal(str(payload.amount))
    balance = (inv.amount or Decimal("0")) - (inv.amount_paid or Decimal("0"))
    if amount > balance:
        raise HTTPException(status_code=422, detail=f"Amount exceeds balance ({balance})")

    pay = Payment(
        school_id=school.id,
        invoice_id=inv.id,
        amount=amount,
        method=payload.method,
        status="success",
        recorded_by=current_user.id,
        paid_at=datetime.now(timezone.utc),
    )
    db.add(pay)
    _apply_payment(inv, amount)
    db.commit()
    db.refresh(pay)
    return pay


@router.post("/invoices/{invoice_id}/void")
def void_invoice(
    invoice_id: int,
    current_user: User = Depends(require_role(*ADMIN_ROLES)),
    school: School = Depends(get_current_school),
    _sub = Depends(require_active_subscription),
    db: Session = Depends(get_db),
):
    inv = db.query(Invoice).filter(
        Invoice.id == invoice_id, Invoice.school_id == school.id
    ).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if inv.amount_paid and inv.amount_paid > 0:
        raise HTTPException(status_code=409, detail="Invoice has payments; cannot void")
    inv.status = "void"
    db.commit()
    return {"message": "Invoice voided"}


@router.get("/summary", response_model=SummaryResponse)
def fee_summary(
    current_user: User = Depends(require_role(*ADMIN_ROLES)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    rows = db.query(Invoice).filter(
        Invoice.school_id == school.id, Invoice.status != "void"
    ).all()
    billed = sum((r.amount or Decimal("0")) for r in rows)
    collected = sum((r.amount_paid or Decimal("0")) for r in rows)
    return {
        "billed": float(billed),
        "collected": float(collected),
        "outstanding": float(billed - collected),
        "invoices": len(rows),
    }


# ---------- parent side ----------

@router.get("/my", response_model=list[InvoiceResponse])
def my_invoices(
    current_user: User = Depends(require_role(UserRole.PARENT)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    ids = _parent_children_ids(db, school.id, current_user)
    if not ids:
        return []
    rows = db.query(Invoice).filter(
        Invoice.school_id == school.id,
        Invoice.student_id.in_(ids),
        Invoice.status != "void",
    ).order_by(Invoice.due_date, Invoice.id).all()
    return [_invoice_out(r) for r in rows]


@router.post("/invoices/{invoice_id}/chapa", response_model=ChapaInitResponse)
def init_chapa(
    invoice_id: int,
    current_user: User = Depends(require_role(UserRole.PARENT)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    inv = db.query(Invoice).filter(
        Invoice.id == invoice_id, Invoice.school_id == school.id
    ).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")

    if inv.student_id not in _parent_children_ids(db, school.id, current_user):
        raise HTTPException(status_code=403, detail="Not your child")
    if inv.status == "void":
        raise HTTPException(status_code=409, detail="Invoice is void")
    if inv.status == "paid":
        raise HTTPException(status_code=409, detail="Invoice is already paid")

    balance = (inv.amount or Decimal("0")) - (inv.amount_paid or Decimal("0"))
    if balance <= 0:
        raise HTTPException(status_code=409, detail="Nothing to pay")

    if not school.chapa_secret_key:
        raise HTTPException(status_code=503,
                            detail="This school has not set up online payment yet")

    guardian = db.query(Guardian).filter(
        Guardian.user_id == current_user.id,
        Guardian.student_id == inv.student_id,
        Guardian.is_active == True,
    ).first()
    email = current_user.email or (guardian.email if guardian else None)
    if not email:
        raise HTTPException(status_code=422,
                            detail="Add an email to your profile before paying")

    names = (current_user.full_name or current_user.username).split(" ", 1)
    first_name = names[0]
    last_name = names[1] if len(names) > 1 else "Parent"

    tx_ref = f"INV-{inv.id}-{uuid.uuid4().hex[:10]}"
    pay = Payment(
        school_id=school.id,
        invoice_id=inv.id,
        amount=balance,
        method="chapa",
        status="pending",
        provider_ref=tx_ref,
        recorded_by=current_user.id,
    )
    db.add(pay)
    db.commit()

    try:
        checkout_url = chapa.initialize_transaction(
            secret_key=school.chapa_secret_key,
            tx_ref=tx_ref,
            amount=float(balance),
            email=email,
            first_name=first_name,
            last_name=last_name,
            callback_url=f"{settings.APP_BASE_URL}/api/fees/chapa/webhook",
            return_url=f"{settings.APP_BASE_URL}/api/fees/chapa/return",
            title=(inv.fee_structure.name if inv.fee_structure else "School fee"),
        )
    except chapa.ChapaError as e:
        pay.status = "failed"
        db.commit()
        raise HTTPException(status_code=502, detail=str(e))

    return {"tx_ref": tx_ref, "checkout_url": checkout_url}


def _apply_chapa_result(db: Session, pay: Payment, data: dict) -> bool:
    """Idempotent: applies the Chapa result only the first time it turns success."""
    if pay.status == "success":
        return False
    payload = data.get("data") or {}
    pstatus = str(payload.get("status") or "").lower()
    if pstatus in ("failed", "cancelled"):
        pay.status = "failed"
        db.commit()
        return False
    if pstatus != "success":
        return False

    try:
        paid_amount = Decimal(str(payload.get("amount")))
    except Exception:
        paid_amount = pay.amount
    if paid_amount < pay.amount:
        # underpaid — leave as pending/failed for manual review
        pay.provider_payload = json.dumps(payload)
        db.commit()
        return False

    pay.status = "success"
    pay.provider_payload = json.dumps(payload)
    pay.paid_at = datetime.now(timezone.utc)
    inv = pay.invoice
    if inv and inv.status != "void":
        _apply_payment(inv, pay.amount)
    db.commit()
    return True


@router.get("/payments/{tx_ref}/verify", response_model=ChapaVerifyResponse)
def verify_payment(
    tx_ref: str,
    current_user: User = Depends(get_current_user),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    pay = db.query(Payment).filter(
        Payment.provider_ref == tx_ref, Payment.school_id == school.id
    ).first()
    if not pay:
        raise HTTPException(status_code=404, detail="Payment not found")
    if current_user.role == UserRole.PARENT and pay.recorded_by != current_user.id:
        raise HTTPException(status_code=403, detail="Not your payment")
    if current_user.role not in (UserRole.PARENT, UserRole.ADMIN, UserRole.FINANCE):
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    if pay.status != "success":
        if not school.chapa_secret_key:
            raise HTTPException(status_code=503,
                                detail="This school has not set up online payment yet")
        try:
            data = chapa.verify_transaction(tx_ref, school.chapa_secret_key)
        except chapa.ChapaError as e:
            raise HTTPException(status_code=502, detail=str(e))
        _apply_chapa_result(db, pay, data)

    return {
        "tx_ref": tx_ref,
        "status": pay.status,
        "invoice_id": pay.invoice_id,
        "invoice_status": _invoice_status(pay.invoice) if pay.invoice else "",
    }


@router.post("/chapa/webhook")
async def chapa_webhook(request: Request, db: Session = Depends(get_db)):
    body = await request.body()
    signature = request.headers.get("x-chapa-signature", "")

    try:
        event = json.loads(body.decode("utf-8") or "{}")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid payload")

    tx_ref = event.get("tx_ref") or (event.get("data") or {}).get("tx_ref")
    if not tx_ref:
        raise HTTPException(status_code=400, detail="Missing tx_ref")

    pay = db.query(Payment).filter(Payment.provider_ref == tx_ref).first()
    if not pay:
        return {"received": True}

    payer_school = db.query(School).filter(School.id == pay.school_id).first()
    secret = ""
    if payer_school:
        secret = payer_school.chapa_webhook_secret or payer_school.chapa_secret_key or ""
    if not chapa.verify_webhook(body, signature, secret):
        raise HTTPException(status_code=401, detail="Invalid signature")

    if pay.status != "success" and payer_school and payer_school.chapa_secret_key:
        try:
            data = chapa.verify_transaction(tx_ref, payer_school.chapa_secret_key)
            _apply_chapa_result(db, pay, data)
        except chapa.ChapaError:
            pass  # Chapa retries; we'll confirm on the next callback or via /verify
    return {"received": True}


@router.get("/chapa/return", response_class=HTMLResponse)
def chapa_return():
    return (
        "<html><body style='font-family:sans-serif;padding:40px'>"
        "<h3>Payment received.</h3>"
        "<p>You can close this page and return to the app.</p>"
        "</body></html>"
    )


# ---------- reminders ----------

def _reminder_buckets(inv: Invoice):
    if inv.status in ("paid", "void"):
        return []
    days = (inv.due_date - date.today()).days
    if days in (7, 3, 0):
        return [f"{days}d"]
    if days < 0:
        return [f"overdue-w{(-days - 1) // 7 + 1}"]
    return []


@router.post("/reminders/run", response_model=ReminderRunResponse)
def run_reminders(
    current_user: User = Depends(require_role(*ADMIN_ROLES)),
    school: School = Depends(get_current_school),
    db: Session = Depends(get_db),
):
    open_invs = db.query(Invoice).filter(
        Invoice.school_id == school.id,
        Invoice.status.in_(["unpaid", "partial"]),
    ).all()

    already = {
        (r.invoice_id, r.bucket)
        for r in db.query(FeeReminder).filter(FeeReminder.school_id == school.id).all()
    }

    created = 0
    for inv in open_invs:
        for bucket in _reminder_buckets(inv):
            if (inv.id, bucket) in already:
                continue
            db.add(FeeReminder(school_id=school.id, invoice_id=inv.id, bucket=bucket))
            created += 1
            notify_student_parents(
                db, school.id, inv.student_id,
                "School fee due",
                f"{inv.fee_structure.name if inv.fee_structure else 'Fee'} — {inv.amount} ETB due {inv.due_date}",
                {"invoice_id": inv.id, "type": "fee_reminder"},
            )
    db.commit()
    return {"created": created}