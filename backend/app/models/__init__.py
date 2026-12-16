from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.timezone import utc_now
from app.db.session import Base


class AdminUser(Base):
    """Single-operator Admin / Business Owner account."""

    __tablename__ = "admin_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    business_name: Mapped[str] = mapped_column(String(160), default="Nova 8515")
    phone: Mapped[str] = mapped_column(String(20), default="")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(140), nullable=False, index=True)
    mobile_number: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    date_of_birth: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    residential_address: Mapped[str] = mapped_column(Text, default="")
    occupation: Mapped[str] = mapped_column(String(120), default="")
    monthly_income: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    emergency_contact_name: Mapped[str] = mapped_column(String(120), default="")
    emergency_contact_phone: Mapped[str] = mapped_column(String(20), default="")
    kyc_status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    kyc_notes: Mapped[str] = mapped_column(Text, default="")
    registration_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    documents: Mapped[list["CustomerDocument"]] = relationship(
        "CustomerDocument", back_populates="customer", cascade="all, delete-orphan"
    )
    notes: Mapped[list["CustomerNote"]] = relationship(
        "CustomerNote", back_populates="customer", cascade="all, delete-orphan"
    )
    loans: Mapped[list["Loan"]] = relationship("Loan", back_populates="customer")


class CustomerDocument(Base):
    __tablename__ = "customer_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type: Mapped[str] = mapped_column(String(50), nullable=False)
    document_number_masked: Mapped[str] = mapped_column(String(64), default="")
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), default="application/octet-stream")
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    verification_status: Mapped[str] = mapped_column(String(32), default="verified")
    remarks: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    customer: Mapped["Customer"] = relationship("Customer", back_populates="documents")


class CustomerNote(Base):
    __tablename__ = "customer_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    note_type: Mapped[str] = mapped_column(String(32), default="internal_note")
    channel: Mapped[str] = mapped_column(String(32), default="in_person")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    customer: Mapped["Customer"] = relationship("Customer", back_populates="notes")


class Loan(Base):
    """
    Direct Admin-issued 85:15 Loan.
    Requested / Nominal Amount = Total Repayable (e.g., 50,000)
    Upfront Financing Deduction = 15% (e.g., 7,500)
    Actual Cash Given to Customer = 85% (e.g., 42,500)
    Repayment Frequency = 'days' or 'weeks' ONLY (no monthly plans, no flat/reducing rates).
    """

    __tablename__ = "loans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    loan_account_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True
    )

    requested_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    upfront_deduction_percent: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("15.00"))
    upfront_deduction_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    actual_disbursed_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_repayable: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    principal_outstanding: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    charge_outstanding: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_outstanding: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    principal_recovered: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    charge_recovered: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    total_collected: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))

    repayment_unit: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # "days" | "weeks"
    duration_count: Mapped[int] = mapped_column(Integer, nullable=False)
    collection_interval: Mapped[int] = mapped_column(Integer, default=1)  # every N days or weeks (default 1)
    disbursement_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    first_collection_date: Mapped[date] = mapped_column(Date, nullable=False)
    completion_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    grace_period_days: Mapped[int] = mapped_column(Integer, default=0)

    disbursement_method: Mapped[str] = mapped_column(String(32), default="cash")
    disbursement_reference: Mapped[str] = mapped_column(String(120), default="")
    purpose: Mapped[str] = mapped_column(String(255), default="")
    notes: Mapped[str] = mapped_column(Text, default="")

    status: Mapped[str] = mapped_column(String(32), default="active", index=True)  # active, overdue, closure_eligible, closed, written_off
    schedule_version: Mapped[int] = mapped_column(Integer, default=1)
    agreement_pdf_path: Mapped[str] = mapped_column(String(500), default="")
    closure_certificate_path: Mapped[str] = mapped_column(String(500), default="")
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    customer: Mapped["Customer"] = relationship("Customer", back_populates="loans")
    instalments: Mapped[list["Instalment"]] = relationship(
        "Instalment",
        back_populates="loan",
        cascade="all, delete-orphan",
        order_by="Instalment.instalment_number",
    )
    payments: Mapped[list["Payment"]] = relationship("Payment", back_populates="loan")


class Instalment(Base):
    __tablename__ = "instalments"
    __table_args__ = (
        UniqueConstraint("loan_id", "schedule_version", "instalment_number", name="uq_loan_ver_inst"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    loan_id: Mapped[int] = mapped_column(
        ForeignKey("loans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    schedule_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    instalment_number: Mapped[int] = mapped_column(Integer, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    principal_component: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    charge_component: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_due: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    principal_paid: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    charge_paid: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    loan: Mapped["Loan"] = relationship("Loan", back_populates="instalments")


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    payment_code: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(80), unique=True, nullable=True)
    loan_id: Mapped[int] = mapped_column(
        ForeignKey("loans.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    instalment_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("instalments.id", ondelete="SET NULL"), nullable=True
    )
    instalment_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    payment_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    amount_received: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    principal_allocated: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    charge_allocated: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"))
    payment_method: Mapped[str] = mapped_column(String(32), nullable=False)
    transaction_reference: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(32), default="paid", index=True)
    is_reversal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reversed_payment_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("payments.id", ondelete="SET NULL"), nullable=True
    )
    reversal_reason: Mapped[str] = mapped_column(Text, default="")
    receipt_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    receipt_path: Mapped[str] = mapped_column(String(500), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    loan: Mapped["Loan"] = relationship("Loan", back_populates="payments")


class FinancialTransaction(Base):
    __tablename__ = "financial_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    transaction_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)  # inflow | outflow
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    reference_type: Mapped[str] = mapped_column(String(40), default="")
    reference_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    transaction_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Expense(Base):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    expense_code: Mapped[str] = mapped_column(String(36), unique=True, nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    payment_method: Mapped[str] = mapped_column(String(32), default="upi")
    reference: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class BusinessSetting(Base):
    __tablename__ = "business_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    setting_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    setting_value: Mapped[str] = mapped_column(Text, default="")
    description: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    actor_email: Mapped[str] = mapped_column(String(160), default="admin")
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    ip_address: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
