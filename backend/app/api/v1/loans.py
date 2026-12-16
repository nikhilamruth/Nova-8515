from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_client_ip, get_current_admin, get_setting_value
from app.core.config import settings
from app.core.timezone import format_ist, ist_today, utc_now
from app.db.session import get_db
from app.models import AdminUser, Customer, FinancialTransaction, Instalment, Loan
from app.schemas import LoanIssueRequest, LoanPreviewRequest, LoanRestructureRequest
from app.services.audit import log_audit
from app.services.capital_service import compute_capital_summary
from app.services.pdf_service import generate_closure_certificate_pdf, generate_loan_agreement_pdf
from app.services.pricing_engine import calculate_8515_loan, q2

router = APIRouter(prefix="/loans", tags=["Loans (85:15 Direct)"])


def _next_loan_code(db: Session) -> str:
    n = (db.query(Loan).count() or 0) + 1
    code = f"N85-LN-{n:04d}"
    while db.query(Loan).filter(Loan.loan_account_number == code).first():
        n += 1
        code = f"N85-LN-{n:04d}"
    return code


@router.post("/preview")
def preview_8515_schedule(
    payload: LoanPreviewRequest,
    admin: AdminUser = Depends(get_current_admin),
):
    try:
        res = calculate_8515_loan(
            requested_amount=payload.requested_amount,
            repayment_unit=payload.repayment_unit,
            duration_count=payload.duration_count,
            disbursement_date=payload.disbursement_date,
            first_collection_date=payload.first_collection_date,
            upfront_deduction_percent=payload.upfront_deduction_percent,
            first_instalment_amount=payload.first_instalment_amount,
            subsequent_instalment_amount=payload.subsequent_instalment_amount,
            collection_interval=payload.collection_interval,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {
        "requested_amount": float(res.requested_amount),
        "upfront_deduction_percent": float(res.upfront_deduction_percent),
        "upfront_deduction_amount": float(res.upfront_deduction_amount),
        "actual_disbursed_amount": float(res.actual_disbursed_amount),
        "total_repayable": float(res.total_repayable),
        "repayment_unit": res.repayment_unit,
        "duration_count": res.duration_count,
        "disbursement_date": res.disbursement_date,
        "first_collection_date": res.first_collection_date,
        "completion_date": res.completion_date,
        "regular_instalment_amount": float(res.regular_instalment_amount),
        "schedule": [
            {
                "instalment_number": r.instalment_number,
                "due_date": r.due_date,
                "principal_component": float(r.principal_component),
                "charge_component": float(r.charge_component),
                "total_due": float(r.total_due),
            }
            for r in res.schedule
        ],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def issue_direct_loan(
    payload: LoanIssueRequest,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    customer = db.query(Customer).filter(Customer.id == payload.customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    require_kyc = get_setting_value(db, "require_kyc_before_loan", "false").lower() == "true"
    if require_kyc and customer.kyc_status != "verified":
        raise HTTPException(status_code=400, detail="Customer KYC must be verified before issuing a loan.")

    try:
        calc = calculate_8515_loan(
            requested_amount=payload.requested_amount,
            repayment_unit=payload.repayment_unit,
            duration_count=payload.duration_count,
            disbursement_date=payload.disbursement_date,
            first_collection_date=payload.first_collection_date,
            upfront_deduction_percent=payload.upfront_deduction_percent,
            first_instalment_amount=payload.first_instalment_amount,
            subsequent_instalment_amount=payload.subsequent_instalment_amount,
            collection_interval=payload.collection_interval,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    cap = compute_capital_summary(db)
    if calc.actual_disbursed_amount > cap["deployable_capital"]:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Insufficient deployable capital. Available: ₹{cap['deployable_capital']:,.2f}, "
                f"Required cash payout (85%): ₹{calc.actual_disbursed_amount:,.2f}. Add capital first."
            ),
        )

    loan_code = _next_loan_code(db)
    loan = Loan(
        loan_account_number=loan_code,
        customer_id=customer.id,
        requested_amount=calc.requested_amount,
        upfront_deduction_percent=calc.upfront_deduction_percent,
        upfront_deduction_amount=calc.upfront_deduction_amount,
        actual_disbursed_amount=calc.actual_disbursed_amount,
        total_repayable=calc.total_repayable,
        principal_outstanding=calc.actual_disbursed_amount,
        charge_outstanding=calc.upfront_deduction_amount,
        total_outstanding=calc.total_repayable,
        repayment_unit=calc.repayment_unit,
        duration_count=calc.duration_count,
        collection_interval=payload.collection_interval,
        disbursement_date=calc.disbursement_date,
        first_collection_date=calc.first_collection_date,
        completion_date=calc.completion_date,
        grace_period_days=payload.grace_period_days,
        disbursement_method=payload.disbursement_method,
        disbursement_reference=payload.disbursement_reference.strip(),
        purpose=payload.purpose.strip(),
        notes=payload.notes.strip(),
        status="active",
        schedule_version=1,
    )
    db.add(loan)
    db.flush()

    today = ist_today()
    pdf_rows = []
    any_overdue = False
    for row in calc.schedule:
        is_od = row.due_date + timedelta(days=loan.grace_period_days) < today
        if is_od:
            any_overdue = True
        db.add(
            Instalment(
                loan_id=loan.id,
                schedule_version=1,
                is_active=True,
                instalment_number=row.instalment_number,
                due_date=row.due_date,
                principal_component=row.principal_component,
                charge_component=row.charge_component,
                total_due=row.total_due,
                status="overdue" if is_od else "pending",
            )
        )
        pdf_rows.append(
            (row.instalment_number, row.due_date.strftime("%d %b %Y"), row.principal_component, row.charge_component, row.total_due)
        )
    if any_overdue:
        loan.status = "overdue"

    # Record actual 85% cash outflow in Financial Ledger
    db.add(
        FinancialTransaction(
            transaction_code=f"TXN-DISB-{loan.id:05d}",
            category="loan_disbursement",
            direction="outflow",
            amount=loan.actual_disbursed_amount,
            description=f"Disbursed 85% cash (₹{loan.actual_disbursed_amount:,.2f}) for {loan.loan_account_number} ({customer.full_name})",
            reference_type="loan",
            reference_id=loan.id,
        )
    )

    agr_path = settings.storage_root / "agreements" / f"{loan.loan_account_number}-V1.pdf"
    generate_loan_agreement_pdf(
        agr_path,
        business_name=get_setting_value(db, "business_name", admin.business_name or "Nova 8515"),
        licence_no=get_setting_value(db, "karnataka_licence_number", ""),
        customer_name=customer.full_name,
        customer_code=customer.customer_code,
        customer_address=customer.residential_address,
        customer_phone=customer.mobile_number,
        loan_account_number=loan.loan_account_number,
        requested_amount=loan.requested_amount,
        upfront_deduction=loan.upfront_deduction_amount,
        actual_disbursed_amount=loan.actual_disbursed_amount,
        total_repayable=loan.total_repayable,
        repayment_unit=loan.repayment_unit,
        duration_count=loan.duration_count,
        disbursement_date=loan.disbursement_date.strftime("%d %b %Y"),
        completion_date=loan.completion_date.strftime("%d %b %Y"),
        schedule_rows=pdf_rows,
    )
    loan.agreement_pdf_path = str(agr_path)

    log_audit(
        db,
        actor=admin,
        action="loan.issue",
        entity_type="loan",
        entity_id=loan.id,
        summary=(
            f"Issued {loan.loan_account_number} to {customer.full_name}: "
            f"Nominal ₹{loan.requested_amount}, Cash Given ₹{loan.actual_disbursed_amount}, "
            f"{loan.duration_count} {loan.repayment_unit} until {loan.completion_date}"
        ),
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(loan)
    return {
        "id": loan.id,
        "loan_account_number": loan.loan_account_number,
        "actual_disbursed_amount": float(loan.actual_disbursed_amount),
        "total_repayable": float(loan.total_repayable),
        "completion_date": loan.completion_date,
        "status": loan.status,
    }


@router.get("")
def list_loans(
    status_filter: str = "",
    repayment_unit: str = "",
    search: str = "",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=200),
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    q = db.query(Loan).options(joinedload(Loan.customer), joinedload(Loan.instalments))
    if status_filter:
        q = q.filter(Loan.status == status_filter)
    if repayment_unit:
        q = q.filter(Loan.repayment_unit == repayment_unit)
    if search.strip():
        term = f"%{search.strip()}%"
        q = q.join(Customer, isouter=True).filter(
            (Loan.loan_account_number.ilike(term))
            | (Customer.full_name.ilike(term))
            | (Customer.customer_code.ilike(term))
            | (Customer.mobile_number.ilike(term))
        )

    q = q.order_by(desc(Loan.disbursement_date), desc(Loan.id))
    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()

    serialized = []
    for l in items:
        active_insts = sorted([i for i in l.instalments if i.is_active], key=lambda x: x.instalment_number)
        paid_count = sum(1 for i in active_insts if i.status == "paid")
        unpaid_insts = [i for i in active_insts if q2(i.total_due - i.amount_paid) > Decimal("0.00")]
        nxt = unpaid_insts[0] if unpaid_insts else None
        serialized.append(
            {
                "id": l.id,
                "loan_account_number": l.loan_account_number,
                "customer_id": l.customer_id,
                "customer_name": l.customer.full_name if l.customer else "",
                "customer_code": l.customer.customer_code if l.customer else "",
                "customer_phone": l.customer.mobile_number if l.customer else "",
                "requested_amount": float(l.requested_amount),
                "upfront_deduction_amount": float(l.upfront_deduction_amount),
                "actual_disbursed_amount": float(l.actual_disbursed_amount),
                "total_repayable": float(l.total_repayable),
                "total_collected": float(l.total_collected),
                "total_outstanding": float(l.total_outstanding),
                "repayment_unit": l.repayment_unit,
                "duration_count": l.duration_count,
                "disbursement_date": l.disbursement_date,
                "completion_date": l.completion_date,
                "status": l.status,
                "paid_instalments_count": paid_count,
                "total_instalments_count": len(active_insts),
                "next_instalment": (
                    {
                        "id": nxt.id,
                        "instalment_number": nxt.instalment_number,
                        "due_date": nxt.due_date,
                        "balance_due": float(q2(nxt.total_due - nxt.amount_paid)),
                        "status": nxt.status,
                    }
                    if nxt
                    else None
                ),
            }
        )

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": serialized,
    }


@router.get("/{loan_id}")
def get_loan_detail(
    loan_id: int,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    loan = (
        db.query(Loan)
        .options(joinedload(Loan.customer), joinedload(Loan.instalments), joinedload(Loan.payments))
        .filter(Loan.id == loan_id)
        .first()
    )
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found.")

    active_insts = [i for i in loan.instalments if i.is_active]
    return {
        "loan": {
            "id": loan.id,
            "loan_account_number": loan.loan_account_number,
            "customer_id": loan.customer_id,
            "customer_name": loan.customer.full_name if loan.customer else "",
            "customer_code": loan.customer.customer_code if loan.customer else "",
            "customer_phone": loan.customer.mobile_number if loan.customer else "",
            "requested_amount": float(loan.requested_amount),
            "upfront_deduction_percent": float(loan.upfront_deduction_percent),
            "upfront_deduction_amount": float(loan.upfront_deduction_amount),
            "actual_disbursed_amount": float(loan.actual_disbursed_amount),
            "total_repayable": float(loan.total_repayable),
            "principal_outstanding": float(loan.principal_outstanding),
            "charge_outstanding": float(loan.charge_outstanding),
            "total_outstanding": float(loan.total_outstanding),
            "principal_recovered": float(loan.principal_recovered),
            "charge_recovered": float(loan.charge_recovered),
            "total_collected": float(loan.total_collected),
            "repayment_unit": loan.repayment_unit,
            "duration_count": loan.duration_count,
            "collection_interval": loan.collection_interval,
            "disbursement_date": loan.disbursement_date,
            "first_collection_date": loan.first_collection_date,
            "completion_date": loan.completion_date,
            "grace_period_days": loan.grace_period_days,
            "disbursement_method": loan.disbursement_method,
            "disbursement_reference": loan.disbursement_reference,
            "purpose": loan.purpose,
            "notes": loan.notes,
            "status": loan.status,
            "schedule_version": loan.schedule_version,
            "closed_at": loan.closed_at,
        },
        "instalments": [
            {
                "id": i.id,
                "instalment_number": i.instalment_number,
                "due_date": i.due_date,
                "principal_component": float(i.principal_component),
                "charge_component": float(i.charge_component),
                "total_due": float(i.total_due),
                "amount_paid": float(i.amount_paid),
                "balance_due": float(q2(i.total_due - i.amount_paid)),
                "status": i.status,
                "paid_at": i.paid_at,
            }
            for i in sorted(active_insts, key=lambda x: x.instalment_number)
        ],
        "payments": [
            {
                "id": p.id,
                "payment_code": p.payment_code,
                "receipt_number": p.receipt_number,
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
            for p in sorted(loan.payments, key=lambda x: x.payment_date, reverse=True)
        ],
    }


@router.get("/{loan_id}/agreement/download")
def download_loan_agreement(
    loan_id: int,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    loan = db.query(Loan).options(joinedload(Loan.customer), joinedload(Loan.instalments)).filter(Loan.id == loan_id).first()
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found.")

    path = Path(loan.agreement_pdf_path) if loan.agreement_pdf_path else settings.storage_root / "agreements" / f"{loan.loan_account_number}-V{loan.schedule_version}.pdf"
    if not path.exists():
        rows = [
            (i.instalment_number, i.due_date.strftime("%d %b %Y"), i.principal_component, i.charge_component, i.total_due)
            for i in sorted([x for x in loan.instalments if x.is_active], key=lambda x: x.instalment_number)
        ]
        generate_loan_agreement_pdf(
            path,
            business_name=get_setting_value(db, "business_name", "Nova 8515"),
            licence_no=get_setting_value(db, "karnataka_licence_number", ""),
            customer_name=loan.customer.full_name,
            customer_code=loan.customer.customer_code,
            customer_address=loan.customer.residential_address,
            customer_phone=loan.customer.mobile_number,
            loan_account_number=loan.loan_account_number,
            requested_amount=loan.requested_amount,
            upfront_deduction=loan.upfront_deduction_amount,
            actual_disbursed_amount=loan.actual_disbursed_amount,
            total_repayable=loan.total_repayable,
            repayment_unit=loan.repayment_unit,
            duration_count=loan.duration_count,
            disbursement_date=loan.disbursement_date.strftime("%d %b %Y"),
            completion_date=loan.completion_date.strftime("%d %b %Y"),
            schedule_rows=rows,
        )
        loan.agreement_pdf_path = str(path)
        db.commit()
    return FileResponse(path=path, media_type="application/pdf", filename=f"{loan.loan_account_number}-Schedule.pdf")


@router.post("/{loan_id}/restructure")
def restructure_loan(
    loan_id: int,
    payload: LoanRestructureRequest,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    loan = db.query(Loan).options(joinedload(Loan.customer), joinedload(Loan.instalments)).filter(Loan.id == loan_id).first()
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found.")
    if loan.status not in ("active", "overdue"):
        raise HTTPException(status_code=400, detail="Only active or overdue loans can be rescheduled.")

    remaining_total = loan.total_outstanding
    if remaining_total <= Decimal("0.00"):
        raise HTTPException(status_code=400, detail="No balance remaining.")

    rem_charge_pct = q2((loan.charge_outstanding / remaining_total) * Decimal("100"))
    try:
        calc = calculate_8515_loan(
            requested_amount=remaining_total,
            repayment_unit=payload.repayment_unit,
            duration_count=payload.duration_count,
            disbursement_date=loan.disbursement_date,
            first_collection_date=payload.first_collection_date,
            upfront_deduction_percent=rem_charge_pct,
            first_instalment_amount=payload.first_instalment_amount,
            subsequent_instalment_amount=payload.subsequent_instalment_amount,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    for inst in loan.instalments:
        inst.is_active = False

    new_ver = loan.schedule_version + 1
    loan.schedule_version = new_ver
    loan.repayment_unit = payload.repayment_unit
    loan.duration_count = payload.duration_count
    loan.first_collection_date = calc.first_collection_date
    loan.completion_date = calc.completion_date
    loan.status = "active"

    for row in calc.schedule:
        db.add(
            Instalment(
                loan_id=loan.id,
                schedule_version=new_ver,
                is_active=True,
                instalment_number=row.instalment_number,
                due_date=row.due_date,
                principal_component=row.principal_component,
                charge_component=row.charge_component,
                total_due=row.total_due,
                status="pending",
            )
        )

    log_audit(
        db,
        actor=admin,
        action="loan.restructure",
        entity_type="loan",
        entity_id=loan.id,
        summary=f"Rescheduled {loan.loan_account_number} (v{new_ver}): {payload.reason}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"loan_id": loan.id, "schedule_version": new_ver, "completion_date": loan.completion_date}


@router.post("/{loan_id}/close")
def close_loan(
    loan_id: int,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    loan = db.query(Loan).options(joinedload(Loan.customer)).filter(Loan.id == loan_id).first()
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found.")
    if loan.status == "closed":
        raise HTTPException(status_code=400, detail="Loan is already closed.")
    if loan.total_outstanding > Decimal("0.00"):
        raise HTTPException(status_code=400, detail=f"Remaining balance ₹{loan.total_outstanding:,.2f} must be paid before closing.")

    loan.status = "closed"
    loan.closed_at = utc_now()
    cert_path = settings.storage_root / "agreements" / f"NOC-{loan.loan_account_number}.pdf"
    generate_closure_certificate_pdf(
        cert_path,
        business_name=get_setting_value(db, "business_name", "Nova 8515"),
        licence_no=get_setting_value(db, "karnataka_licence_number", ""),
        customer_name=loan.customer.full_name,
        customer_code=loan.customer.customer_code,
        loan_account_number=loan.loan_account_number,
        disbursed_amount=loan.actual_disbursed_amount,
        total_repaid=loan.total_collected,
        closed_at_ist=format_ist(loan.closed_at),
    )
    loan.closure_certificate_path = str(cert_path)

    log_audit(
        db,
        actor=admin,
        action="loan.close",
        entity_type="loan",
        entity_id=loan.id,
        summary=f"Closed {loan.loan_account_number} and generated No-Dues Certificate",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"status": "closed", "closed_at": loan.closed_at}


@router.get("/{loan_id}/closure-certificate/download")
def download_closure_certificate(
    loan_id: int,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    loan = db.query(Loan).filter(Loan.id == loan_id).first()
    if not loan or loan.status != "closed" or not loan.closure_certificate_path:
        raise HTTPException(status_code=404, detail="Closure certificate available only after loan closure.")
    path = Path(loan.closure_certificate_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Certificate file not found.")
    return FileResponse(path=path, media_type="application/pdf", filename=f"NOC-{loan.loan_account_number}.pdf")
