from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class FeeStructureCreate(BaseModel):
    name: str
    amount: float = Field(gt=0)
    grade_level: Optional[str] = None
    section: Optional[str] = None
    academic_year: str
    term: Optional[str] = None
    due_date: date


class FeeStructureUpdate(BaseModel):
    name: Optional[str] = None
    amount: Optional[float] = Field(default=None, gt=0)
    grade_level: Optional[str] = None
    section: Optional[str] = None
    academic_year: Optional[str] = None
    term: Optional[str] = None
    due_date: Optional[date] = None
    is_active: Optional[bool] = None


class FeeStructureResponse(BaseModel):
    id: int
    school_id: int
    name: str
    amount: float
    grade_level: Optional[str]
    section: Optional[str]
    academic_year: str
    term: Optional[str]
    due_date: date
    is_active: bool

    class Config:
        from_attributes = True


class InvoiceGenerateRequest(BaseModel):
    grade_level: Optional[str] = None
    section: Optional[str] = None


class InvoiceGenerateResponse(BaseModel):
    created: int
    skipped: int


class InvoiceResponse(BaseModel):
    id: int
    student_id: int
    student_name: str
    student_number: str
    fee_structure_id: int
    fee_name: str
    amount: float
    amount_paid: float
    balance: float
    status: str
    due_date: date
    academic_year: str


class PaymentCreate(BaseModel):
    amount: float = Field(gt=0)
    method: Literal["cash", "bank"] = "cash"


class PaymentResponse(BaseModel):
    id: int
    invoice_id: int
    amount: float
    method: str
    status: str
    provider_ref: Optional[str]
    paid_at: Optional[datetime]

    class Config:
        from_attributes = True


class ChapaInitResponse(BaseModel):
    tx_ref: str
    checkout_url: str


class ChapaVerifyResponse(BaseModel):
    tx_ref: str
    status: str
    invoice_id: int
    invoice_status: str


class SummaryResponse(BaseModel):
    billed: float
    collected: float
    outstanding: float
    invoices: int


class ReminderRunResponse(BaseModel):
    created: int