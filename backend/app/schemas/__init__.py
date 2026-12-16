from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class AdminSetupRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    business_name: str = Field(default="Nova 8515", min_length=2, max_length=160)
    email: EmailStr
    phone: str = Field(default="", max_length=20)
    password: str = Field(min_length=8, max_length=128)
    initial_capital: Decimal = Field(default=Decimal("0.00"), ge=0)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=6, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class AdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    business_name: str
    phone: str
    last_login_at: Optional[datetime] = None


class CustomerCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=140)
    mobile_number: str = Field(min_length=8, max_length=20)
    email: Optional[EmailStr] = None
    date_of_birth: Optional[date] = None
    residential_address: str = ""
    occupation: str = ""
    monthly_income: Decimal = Field(default=Decimal("0.00"), ge=0)
    emergency_contact_name: str = ""
    emergency_contact_phone: str = ""
    kyc_status: str = Field(default="pending", pattern="^(pending|verified|documents_required|rejected)$")
    kyc_notes: str = ""


class CustomerUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=140)
    mobile_number: Optional[str] = Field(default=None, min_length=8, max_length=20)
    email: Optional[EmailStr] = None
    date_of_birth: Optional[date] = None
    residential_address: Optional[str] = None
    occupation: Optional[str] = None
    monthly_income: Optional[Decimal] = Field(default=None, ge=0)
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    kyc_status: Optional[str] = Field(default=None, pattern="^(pending|verified|documents_required|rejected)$")
    kyc_notes: Optional[str] = None


class CustomerNoteCreate(BaseModel):
    note_type: str = Field(default="internal_note", pattern="^(internal_note|communication_log)$")
    channel: str = Field(default="in_person", pattern="^(in_person|phone|email|sms|whatsapp)$")
    content: str = Field(min_length=2, max_length=2000)


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_code: str
    full_name: str
    mobile_number: str
    email: Optional[str]
    date_of_birth: Optional[date]
    residential_address: str
    occupation: str
    monthly_income: Decimal
    emergency_contact_name: str
    emergency_contact_phone: str
    kyc_status: str
    kyc_notes: str
    registration_date: datetime


class LoanPreviewRequest(BaseModel):
    requested_amount: Decimal = Field(gt=0, le=100000000)
    repayment_unit: str = Field(pattern="^(days|weeks)$")
    duration_count: Optional[int] = Field(default=None, ge=1, le=730)
    disbursement_date: date
    first_collection_date: Optional[date] = None
    upfront_deduction_percent: Decimal = Field(default=Decimal("15.00"), ge=0, le=99)
    first_instalment_amount: Optional[Decimal] = Field(default=None, gt=0)
    subsequent_instalment_amount: Optional[Decimal] = Field(default=None, gt=0)
    collection_interval: int = Field(default=1, ge=1, le=30)


class LoanIssueRequest(BaseModel):
    customer_id: int
    requested_amount: Decimal = Field(gt=0, le=100000000)
    repayment_unit: str = Field(pattern="^(days|weeks)$")
    duration_count: Optional[int] = Field(default=None, ge=1, le=730)
    disbursement_date: date
    first_collection_date: Optional[date] = None
    upfront_deduction_percent: Decimal = Field(default=Decimal("15.00"), ge=0, le=99)
    first_instalment_amount: Optional[Decimal] = Field(default=None, gt=0)
    subsequent_instalment_amount: Optional[Decimal] = Field(default=None, gt=0)
    collection_interval: int = Field(default=1, ge=1, le=30)
    grace_period_days: int = Field(default=0, ge=0, le=30)
    disbursement_method: str = Field(default="cash", pattern="^(cash|upi|bank_transfer|cheque)$")
    disbursement_reference: str = ""
    purpose: str = ""
    notes: str = ""


class LoanRestructureRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)
    repayment_unit: str = Field(pattern="^(days|weeks)$")
    duration_count: int = Field(ge=1, le=730)
    first_collection_date: date
    first_instalment_amount: Optional[Decimal] = Field(default=None, gt=0)
    subsequent_instalment_amount: Optional[Decimal] = Field(default=None, gt=0)


class PaymentCreateRequest(BaseModel):
    loan_id: int
    instalment_id: Optional[int] = None
    instalment_ids: list[int] = Field(default_factory=list)
    is_early_payment: bool = False
    amount_received: Decimal = Field(gt=0, le=100000000)
    payment_method: str = Field(pattern="^(upi|bank_transfer|cash|other)$")
    transaction_reference: str = ""
    idempotency_key: Optional[str] = Field(default=None, max_length=80)
    notes: str = ""


class PaymentReversalRequest(BaseModel):
    reversal_reason: str = Field(min_length=4, max_length=500)


class CapitalEntryCreate(BaseModel):
    category: str = Field(pattern="^(capital_initial|capital_addition|capital_withdrawal)$")
    amount: Decimal = Field(gt=0, le=1000000000)
    description: str = Field(min_length=2, max_length=500)


class ExpenseCreate(BaseModel):
    category: str = Field(min_length=2, max_length=64)
    amount: Decimal = Field(gt=0, le=100000000)
    expense_date: date
    description: str = Field(min_length=2, max_length=500)
    payment_method: str = Field(default="upi", pattern="^(upi|bank_transfer|cash|other)$")
    reference: str = ""


class SettingItem(BaseModel):
    setting_key: str
    setting_value: str


class SettingsUpdate(BaseModel):
    items: list[SettingItem]
