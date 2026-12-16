from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_client_ip, get_current_admin, get_setting_value
from app.core.config import settings
from app.core.timezone import format_ist, ist_today, to_ist, utc_now
from app.db.session import get_db
from app.models import AdminUser, Customer, FinancialTransaction, Instalment, Loan, Payment
from app.schemas import PaymentCreateRequest, PaymentReversalRequest
from app.services.audit import log_audit
from app.services.pdf_service import generate_payment_receipt_pdf
from app.services.pricing_engine import q2

router = APIRouter(prefix="/payments", tags=["Payments & Collections"])


def _next_payment_codes(db: Session) -> tuple[str, str]:
    n = (db.query(Payment).count() or 0) + 1
    code = f"N85-PAY-{n:04d}"
    rcpt = f"RCPT-8515-{n:05d}"
    while db.query(Payment).filter((Payment.payment_code == code) | (Payment.receipt_number == rcpt)).first():
        n += 1
        code = f"N85-PAY-{n:04d}"
        rcpt = f"RCPT-8515-{n:05d}"
    return code, rcpt


def _ensure_receipt_pdf(db: Session, pay: Payment, loan: Loan, customer: Customer) -> Path:
    path = Path(pay.receipt_path) if pay.receipt_path else settings.storage_root / "receipts" / f"{pay.receipt_number}.pdf"
    if path.exists():
        return path

    pending = [
        i
        for i in loan.instalments
        if i.is_active and i.status in ("pending", "partially_paid", "overdue")
    ]
    next_inst = sorted(pending, key=lambda x: x.due_date)[0] if pending else None

    generate_payment_receipt_pdf(
        path,
        business_name=get_setting_value(db, "business_name", "Nova 8515"),
        licence_no=get_setting_value(db, "karnataka_licence_number", ""),
        receipt_number=pay.receipt_number,
        customer_name=customer.full_name,
        customer_code=customer.customer_code,
        loan_account_number=loan.loan_account_number,
        payment_amount=pay.amount_received,
        payment_date_ist=format_ist(pay.payment_date),
        payment_method=pay.payment_method,
        transaction_reference=pay.transaction_reference,
        instalment_number=pay.instalment_number,
        remaining_outstanding=loan.total_outstanding,
        next_due_date=next_inst.due_date.strftime("%d %b %Y") if next_inst else "Fully Paid",
    )
    pay.receipt_path = str(path)
    return path


@router.get("")
def list_payments(
    loan_id: int | None = None,
    payment_method: str = "",
    search: str = "",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=200),
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Payment)
        .join(Loan, Payment.loan_id == Loan.id)
        .join(Customer, Payment.customer_id == Customer.id)
        .options(joinedload(Payment.loan).joinedload(Loan.customer))
    )
    if loan_id:
        q = q.filter(Payment.loan_id == loan_id)
    if payment_method:
        q = q.filter(Payment.payment_method == payment_method)
    if search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Payment.payment_code.ilike(term),
                Payment.receipt_number.ilike(term),
                Payment.transaction_reference.ilike(term),
                Loan.loan_account_number.ilike(term),
                Customer.full_name.ilike(term),
            )
        )

    q = q.order_by(desc(Payment.payment_date))
    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "items": [
            {
                "id": p.id,
                "payment_code": p.payment_code,
                "receipt_number": p.receipt_number,
                "loan_id": p.loan_id,
                "loan_account_number": p.loan.loan_account_number if p.loan else "",
                "customer_id": p.customer_id,
                "customer_name": p.loan.customer.full_name if (p.loan and p.loan.customer) else "",
                "instalment_number": p.instalment_number,
                "amount_received": float(p.amount_received),
                "principal_allocated": float(p.principal_allocated),
                "charge_allocated": float(p.charge_allocated),
                "payment_method": p.payment_method,
                "transaction_reference": p.transaction_reference,
                "payment_date": p.payment_date,
                "status": p.status,
                "is_reversal": p.is_reversal,
            }
            for p in items
        ],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def record_payment(
    payload: PaymentCreateRequest,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if payload.idempotency_key:
        dup = db.query(Payment).filter(Payment.idempotency_key == payload.idempotency_key).first()
        if dup:
            raise HTTPException(status_code=409, detail=f"Duplicate payment prevented ({dup.payment_code}).")

    loan = (
        db.query(Loan)
        .options(joinedload(Loan.customer), joinedload(Loan.instalments))
        .filter(Loan.id == payload.loan_id)
        .first()
    )
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found.")
    if loan.status not in ("active", "overdue"):
        raise HTTPException(status_code=400, detail=f"Cannot record payment for loan in '{loan.status}' status.")

    amt = q2(payload.amount_received)
    if amt > loan.total_outstanding:
        raise HTTPException(
            status_code=400,
            detail=f"Amount (₹{amt:,.2f}) exceeds remaining balance (₹{loan.total_outstanding:,.2f}).",
        )

    unpaid = [
        i
        for i in sorted([x for x in loan.instalments if x.is_active], key=lambda x: x.instalment_number)
        if q2(i.total_due - i.amount_paid) > Decimal("0.00")
    ]
    if payload.instalment_ids:
        selected_set = set(payload.instalment_ids)
        selected = [i for i in unpaid if i.id in selected_set]
        if not selected:
            raise HTTPException(status_code=400, detail="Selected instalments are already paid or invalid.")
        unpaid = selected + [i for i in unpaid if i.id not in selected_set]
    elif payload.instalment_id:
        target = next((i for i in unpaid if i.id == payload.instalment_id), None)
        if target:
            unpaid = [target] + [i for i in unpaid if i.id != target.id]

    rem = amt
    p_alloc = Decimal("0.00")
    c_alloc = Decimal("0.00")
    primary_inst = unpaid[0] if unpaid else None
    now = utc_now()

    for inst in unpaid:
        if rem <= Decimal("0.00"):
            break
        bal = q2(inst.total_due - inst.amount_paid)
        apply_amt = min(rem, bal)

        rem_c = max(Decimal("0.00"), q2(inst.charge_component - inst.charge_paid))
        rem_p = max(Decimal("0.00"), q2(inst.principal_component - inst.principal_paid))

        c_part = min(apply_amt, rem_c)
        p_part = q2(apply_amt - c_part)
        if p_part > rem_p:
            p_part = rem_p
            c_part = q2(apply_amt - p_part)

        inst.amount_paid = q2(inst.amount_paid + apply_amt)
        inst.principal_paid = q2(inst.principal_paid + p_part)
        inst.charge_paid = q2(inst.charge_paid + c_part)
        if inst.amount_paid >= inst.total_due:
            inst.status = "paid"
            inst.paid_at = now
        else:
            inst.status = "partially_paid"

        p_alloc = q2(p_alloc + p_part)
        c_alloc = q2(c_alloc + c_part)
        rem = q2(rem - apply_amt)

    loan.principal_recovered = q2(loan.principal_recovered + p_alloc)
    loan.charge_recovered = q2(loan.charge_recovered + c_alloc)
    loan.total_collected = q2(loan.total_collected + amt)
    loan.principal_outstanding = max(Decimal("0.00"), q2(loan.principal_outstanding - p_alloc))
    loan.charge_outstanding = max(Decimal("0.00"), q2(loan.charge_outstanding - c_alloc))
    loan.total_outstanding = q2(loan.principal_outstanding + loan.charge_outstanding)

    today = ist_today()
    still_od = any(
        i.is_active and (i.status == "overdue" or (i.status in ("pending", "partially_paid") and i.due_date + timedelta(days=loan.grace_period_days) < today))
        for i in loan.instalments
    )
    if loan.total_outstanding == Decimal("0.00"):
        loan.status = "closure_eligible"
    elif still_od:
        loan.status = "overdue"
    else:
        loan.status = "active"

    pay_code, rcpt_no = _next_payment_codes(db)
    note_text = payload.notes.strip()
    if payload.is_early_payment and "early" not in note_text.lower():
        note_text = f"Early Payment{(' — ' + note_text) if note_text else ''}"

    pay = Payment(
        payment_code=pay_code,
        idempotency_key=payload.idempotency_key,
        loan_id=loan.id,
        customer_id=loan.customer_id,
        instalment_id=primary_inst.id if primary_inst else None,
        instalment_number=primary_inst.instalment_number if primary_inst else None,
        payment_date=now,
        amount_received=amt,
        principal_allocated=p_alloc,
        charge_allocated=c_alloc,
        payment_method=payload.payment_method,
        transaction_reference=payload.transaction_reference.strip(),
        status="partially_paid" if (primary_inst and primary_inst.status == "partially_paid" and amt < primary_inst.total_due) else "paid",
        receipt_number=rcpt_no,
        notes=note_text,
    )
    db.add(pay)
    db.flush()

    if p_alloc > Decimal("0.00"):
        db.add(
            FinancialTransaction(
                transaction_code=f"TXN-PREC-{pay.id:05d}",
                category="principal_recovery",
                direction="inflow",
                amount=p_alloc,
                description=f"Principal recovery {loan.loan_account_number} ({pay.payment_code})",
                reference_type="payment",
                reference_id=pay.id,
                transaction_date=now,
            )
        )
    if c_alloc > Decimal("0.00"):
        db.add(
            FinancialTransaction(
                transaction_code=f"TXN-CINC-{pay.id:05d}",
                category="charge_income",
                direction="inflow",
                amount=c_alloc,
                description=f"15% Financing income {loan.loan_account_number} ({pay.payment_code})",
                reference_type="payment",
                reference_id=pay.id,
                transaction_date=now,
            )
        )

    _ensure_receipt_pdf(db, pay, loan, loan.customer)
    log_audit(
        db,
        actor=admin,
        action="payment.record",
        entity_type="payment",
        entity_id=pay.id,
        summary=f"Collected ₹{amt} ({pay.receipt_number}) for {loan.loan_account_number} ({loan.customer.full_name})",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {
        "payment_id": pay.id,
        "payment_code": pay.payment_code,
        "receipt_number": pay.receipt_number,
        "amount_received": float(pay.amount_received),
        "remaining_outstanding": float(loan.total_outstanding),
        "loan_status": loan.status,
    }


@router.post("/{payment_id}/reverse")
def reverse_payment(
    payment_id: int,
    payload: PaymentReversalRequest,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    orig = (
        db.query(Payment)
        .options(joinedload(Payment.loan).joinedload(Loan.instalments))
        .filter(Payment.id == payment_id)
        .first()
    )
    if not orig:
        raise HTTPException(status_code=404, detail="Payment not found.")
    if orig.is_reversal or orig.status == "reversed":
        raise HTTPException(status_code=400, detail="Payment is already reversed.")
    loan = orig.loan
    if loan.status == "closed":
        raise HTTPException(status_code=400, detail="Cannot reverse payment on a closed loan.")

    orig.status = "reversed"
    orig.reversal_reason = payload.reversal_reason.strip()

    loan.principal_recovered = max(Decimal("0.00"), q2(loan.principal_recovered - orig.principal_allocated))
    loan.charge_recovered = max(Decimal("0.00"), q2(loan.charge_recovered - orig.charge_allocated))
    loan.total_collected = max(Decimal("0.00"), q2(loan.total_collected - orig.amount_received))
    loan.principal_outstanding = q2(loan.principal_outstanding + orig.principal_allocated)
    loan.charge_outstanding = q2(loan.charge_outstanding + orig.charge_allocated)
    loan.total_outstanding = q2(loan.principal_outstanding + loan.charge_outstanding)

    rem_rb = orig.amount_received
    paid_insts = [
        i
        for i in sorted([x for x in loan.instalments if x.is_active], key=lambda x: x.instalment_number, reverse=True)
        if i.amount_paid > Decimal("0.00")
    ]
    for inst in paid_insts:
        if rem_rb <= Decimal("0.00"):
            break
        take = min(rem_rb, inst.amount_paid)
        p_take = min(take, inst.principal_paid)
        c_take = q2(take - p_take)
        if c_take > inst.charge_paid:
            c_take = inst.charge_paid
            p_take = q2(take - c_take)
        inst.amount_paid = q2(inst.amount_paid - take)
        inst.principal_paid = q2(inst.principal_paid - p_take)
        inst.charge_paid = q2(inst.charge_paid - c_take)
        inst.status = "partially_paid" if inst.amount_paid > Decimal("0.00") else "pending"
        inst.paid_at = None if inst.amount_paid == Decimal("0.00") else inst.paid_at
        rem_rb = q2(rem_rb - take)

    loan.status = "active"
    rev_code, rev_rcpt = _next_payment_codes(db)
    rev = Payment(
        payment_code=rev_code,
        loan_id=loan.id,
        customer_id=orig.customer_id,
        instalment_id=orig.instalment_id,
        instalment_number=orig.instalment_number,
        amount_received=orig.amount_received,
        principal_allocated=orig.principal_allocated,
        charge_allocated=orig.charge_allocated,
        payment_method=orig.payment_method,
        transaction_reference=f"REV-{orig.payment_code}",
        status="reversed",
        is_reversal=True,
        reversed_payment_id=orig.id,
        reversal_reason=payload.reversal_reason.strip(),
        receipt_number=rev_rcpt,
    )
    db.add(rev)
    db.flush()

    if orig.principal_allocated > Decimal("0.00"):
        db.add(
            FinancialTransaction(
                transaction_code=f"TXN-PREV-{rev.id:05d}",
                category="principal_reversal",
                direction="outflow",
                amount=orig.principal_allocated,
                description=f"Principal reversal {orig.payment_code}: {payload.reversal_reason}",
                reference_type="payment",
                reference_id=rev.id,
            )
        )
    if orig.charge_allocated > Decimal("0.00"):
        db.add(
            FinancialTransaction(
                transaction_code=f"TXN-CREV-{rev.id:05d}",
                category="charge_reversal",
                direction="outflow",
                amount=orig.charge_allocated,
                description=f"Charge reversal {orig.payment_code}: {payload.reversal_reason}",
                reference_type="payment",
                reference_id=rev.id,
            )
        )

    log_audit(
        db,
        actor=admin,
        action="payment.reverse",
        entity_type="payment",
        entity_id=orig.id,
        summary=f"Reversed {orig.payment_code} (₹{orig.amount_received}): {payload.reversal_reason}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"reversed_payment": orig.payment_code, "loan_outstanding": float(loan.total_outstanding)}


@router.get("/{payment_id}/receipt/download")
def download_receipt(
    payment_id: int,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    pay = (
        db.query(Payment)
        .options(joinedload(Payment.loan).joinedload(Loan.customer), joinedload(Payment.loan).joinedload(Loan.instalments))
        .filter(Payment.id == payment_id)
        .first()
    )
    if not pay:
        raise HTTPException(status_code=404, detail="Payment not found.")
    path = _ensure_receipt_pdf(db, pay, pay.loan, pay.loan.customer)
    db.commit()
    return FileResponse(path=path, media_type="application/pdf", filename=f"{pay.receipt_number}.pdf")


@router.get("/collections-board")
def get_collections_board(
    repayment_unit: str = "",
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    today = ist_today()
    week_end = today + timedelta(days=7)

    q = (
        db.query(Instalment)
        .join(Loan, Instalment.loan_id == Loan.id)
        .options(joinedload(Instalment.loan).joinedload(Loan.customer))
        .filter(
            Instalment.is_active.is_(True),
            Loan.status.in_(["active", "overdue"]),
            Instalment.status.in_(["pending", "partially_paid", "overdue"]),
        )
    )
    if repayment_unit:
        q = q.filter(Loan.repayment_unit == repayment_unit)

    instalments = q.order_by(Instalment.due_date.asc()).all()
    due_today, upcoming, overdue, partial, calendar_events = [], [], [], [], []

    for inst in instalments:
        loan = inst.loan
        bal = q2(inst.total_due - inst.amount_paid)
        is_od = inst.status == "overdue" or (inst.due_date + timedelta(days=loan.grace_period_days) < today)
        row = {
            "instalment_id": inst.id,
            "loan_id": loan.id,
            "loan_account_number": loan.loan_account_number,
            "customer_id": loan.customer_id,
            "customer_name": loan.customer.full_name if loan.customer else "",
            "customer_phone": loan.customer.mobile_number if loan.customer else "",
            "instalment_number": inst.instalment_number,
            "duration_count": loan.duration_count,
            "due_date": inst.due_date,
            "total_due": float(inst.total_due),
            "amount_paid": float(inst.amount_paid),
            "balance_due": float(bal),
            "repayment_unit": loan.repayment_unit,
            "status": "overdue" if is_od else inst.status,
            "days_overdue": max(0, (today - inst.due_date).days) if is_od else 0,
        }
        calendar_events.append(row)
        if inst.status == "partially_paid":
            partial.append(row)
        if is_od:
            overdue.append(row)
        elif inst.due_date == today:
            due_today.append(row)
        elif today < inst.due_date <= week_end:
            upcoming.append(row)

    return {
        "due_today": due_today,
        "upcoming_7_days": upcoming,
        "overdue": overdue,
        "partially_paid": partial,
        "calendar_events": calendar_events[:150],
    }
