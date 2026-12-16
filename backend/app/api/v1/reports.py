from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
import tempfile

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_admin, get_setting_value
from app.core.timezone import format_ist, ist_today, to_ist
from app.db.session import get_db
from app.models import AdminUser, Customer, Expense, Instalment, Loan, Payment
from app.services.capital_service import compute_capital_summary
from app.services.excel_service import build_excel_report
from app.services.pdf_service import generate_report_pdf
from app.services.pricing_engine import q2

router = APIRouter(prefix="/reports", tags=["Reports & Exports"])

REPORT_TYPES = [
    ("daily_collection", "Daily Collection Report"),
    ("weekly_collection", "Weekly Collection Report"),
    ("customer_outstanding", "Customer-wise Outstanding Report"),
    ("loan_repayment", "Loan-wise Repayment Report"),
    ("active_loans", "Active Loan Report"),
    ("closed_loans", "Closed Loan Report"),
    ("overdue", "Overdue Accounts Report"),
    ("disbursements", "Disbursement Report (85% Cash Payouts)"),
    ("capital_utilization", "Capital Utilization Report"),
    ("income_expense", "Income & Expense Report"),
]


def _build_report_data(db: Session, report_type: str, target_date: date | None = None) -> tuple[str, list[str], list[list]]:
    today = target_date or ist_today()

    if report_type in ("daily_collection", "weekly_collection"):
        if report_type == "daily_collection":
            title = f"Daily Collection Report ({today.strftime('%d %b %Y')})"
            start_d, end_d = today, today
        else:
            start_d = today - timedelta(days=today.weekday())
            end_d = start_d + timedelta(days=6)
            title = f"Weekly Collection Report ({start_d.strftime('%d %b')} - {end_d.strftime('%d %b %Y')})"

        payments = (
            db.query(Payment)
            .options(joinedload(Payment.loan).joinedload(Loan.customer))
            .filter(Payment.is_reversal.is_(False), Payment.status != "reversed")
            .order_by(Payment.payment_date.desc())
            .all()
        )
        headers = ["Receipt #", "Date (IST)", "Loan #", "Customer", "Method", "Principal", "15% Charge", "Total"]
        rows = []
        for p in payments:
            pd = to_ist(p.payment_date).date()
            if start_d <= pd <= end_d:
                rows.append([
                    p.receipt_number,
                    format_ist(p.payment_date, "%d %b %Y %H:%M"),
                    p.loan.loan_account_number if p.loan else "",
                    p.loan.customer.full_name if (p.loan and p.loan.customer) else "",
                    p.payment_method.upper(),
                    float(p.principal_allocated),
                    float(p.charge_allocated),
                    float(p.amount_received),
                ])
        return title, headers, rows

    if report_type == "customer_outstanding":
        customers = db.query(Customer).options(joinedload(Customer.loans)).all()
        headers = ["Customer ID", "Name", "Mobile", "Active Loans", "Principal Out.", "Charge Out.", "Total Outstanding"]
        rows = []
        for c in customers:
            act = [l for l in c.loans if l.status in ("active", "overdue", "closure_eligible")]
            p_out = sum((l.principal_outstanding for l in act), Decimal("0.00"))
            c_out = sum((l.charge_outstanding for l in act), Decimal("0.00"))
            tot = sum((l.total_outstanding for l in act), Decimal("0.00"))
            if act or tot > 0:
                rows.append([c.customer_code, c.full_name, c.mobile_number, len(act), float(p_out), float(c_out), float(tot)])
        return "Customer-wise Outstanding Report", headers, rows

    if report_type == "loan_repayment":
        loans = db.query(Loan).options(joinedload(Loan.customer)).all()
        headers = ["Loan #", "Customer", "Plan", "85% Cash Given", "Repayable", "Collected", "Outstanding", "Completion Date", "Status"]
        rows = [
            [
                l.loan_account_number,
                l.customer.full_name if l.customer else "",
                f"{l.duration_count} {l.repayment_unit}",
                float(l.actual_disbursed_amount),
                float(l.total_repayable),
                float(l.total_collected),
                float(l.total_outstanding),
                l.completion_date.strftime("%d %b %Y"),
                l.status,
            ]
            for l in loans
        ]
        return "Loan-wise Repayment Report", headers, rows

    if report_type == "active_loans":
        loans = db.query(Loan).options(joinedload(Loan.customer)).filter(Loan.status.in_(["active", "overdue", "closure_eligible"])).all()
        headers = ["Loan #", "Customer", "Plan", "85% Given", "Collected", "Outstanding", "Completion Date", "Status"]
        rows = [
            [
                l.loan_account_number,
                l.customer.full_name if l.customer else "",
                f"{l.duration_count} {l.repayment_unit}",
                float(l.actual_disbursed_amount),
                float(l.total_collected),
                float(l.total_outstanding),
                l.completion_date.strftime("%d %b %Y"),
                l.status,
            ]
            for l in loans
        ]
        return "Active Loan Report", headers, rows

    if report_type == "closed_loans":
        loans = db.query(Loan).options(joinedload(Loan.customer)).filter(Loan.status == "closed").all()
        headers = ["Loan #", "Customer", "85% Given", "Total Repaid", "15% Fee Earned", "Closed Date"]
        rows = [
            [
                l.loan_account_number,
                l.customer.full_name if l.customer else "",
                float(l.actual_disbursed_amount),
                float(l.total_collected),
                float(l.charge_recovered),
                format_ist(l.closed_at, "%d %b %Y") if l.closed_at else "",
            ]
            for l in loans
        ]
        return "Closed Loan Report", headers, rows

    if report_type == "overdue":
        insts = (
            db.query(Instalment)
            .join(Loan, Instalment.loan_id == Loan.id)
            .options(joinedload(Instalment.loan).joinedload(Loan.customer))
            .filter(Instalment.is_active.is_(True), Loan.status.in_(["active", "overdue"]), Instalment.status == "overdue")
            .all()
        )
        headers = ["Loan #", "Customer", "Mobile", "Instalment #", "Due Date", "Days Overdue", "Balance Due"]
        rows = [
            [
                i.loan.loan_account_number,
                i.loan.customer.full_name if i.loan.customer else "",
                i.loan.customer.mobile_number if i.loan.customer else "",
                i.instalment_number,
                i.due_date.strftime("%d %b %Y"),
                max(0, (today - i.due_date).days),
                float(q2(i.total_due - i.amount_paid)),
            ]
            for i in insts
        ]
        return "Overdue Accounts Report", headers, rows

    if report_type == "disbursements":
        loans = db.query(Loan).options(joinedload(Loan.customer)).all()
        headers = ["Loan #", "Customer", "Method", "Requested", "15% Deducted", "85% Given", "Date Given"]
        rows = [
            [
                l.loan_account_number,
                l.customer.full_name if l.customer else "",
                l.disbursement_method.upper(),
                float(l.requested_amount),
                float(l.upfront_deduction_amount),
                float(l.actual_disbursed_amount),
                l.disbursement_date.strftime("%d %b %Y"),
            ]
            for l in loans
        ]
        return "Disbursement Report (85% Cash Payouts)", headers, rows

    if report_type == "capital_utilization":
        cap = compute_capital_summary(db)
        headers = ["Capital Metric", "Amount (INR)"]
        rows = [
            ["Total Business Capital", float(cap["total_business_capital"])],
            ["Total 85% Cash Disbursed", float(cap["total_disbursed"])],
            ["Principal Recovered", float(cap["principal_recovered"])],
            ["15% Financing Income Collected", float(cap["financing_income_collected"])],
            ["Operating Expenses", float(cap["operating_expenses"])],
            ["Available Cash", float(cap["available_capital"])],
            ["Capital Currently Deployed (Principal Out.)", float(cap["capital_currently_deployed"])],
        ]
        return "Capital Utilization Report", headers, rows

    if report_type == "income_expense":
        cap = compute_capital_summary(db)
        expenses = db.query(Expense).order_by(Expense.expense_date.desc()).all()
        headers = ["Date", "Category", "Description", "Type", "Amount (INR)"]
        rows = [
            ["Summary", "15% Financing Income", "Collected financing fees (excludes principal)", "INCOME", float(cap["financing_income_collected"])],
            ["Summary", "Operating Expenses", "Recorded business expenses", "EXPENSE", float(cap["operating_expenses"])],
            ["Summary", "Net Profit", "Financing Income - Expenses", "NET", float(cap["net_income"])],
        ]
        for e in expenses:
            rows.append([e.expense_date.strftime("%d %b %Y"), e.category, e.description, "EXPENSE", float(e.amount)])
        return "Income & Expense Report", headers, rows

    raise HTTPException(status_code=400, detail="Unknown report type.")


@router.get("/catalog")
def get_report_catalog(admin: AdminUser = Depends(get_current_admin)):
    return [{"type": k, "title": v} for k, v in REPORT_TYPES]


@router.get("/{report_type}")
def get_report_json(
    report_type: str,
    target_date: date | None = None,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    title, headers, rows = _build_report_data(db, report_type, target_date)
    return {"report_type": report_type, "title": title, "headers": headers, "rows": rows}


@router.get("/{report_type}/export/pdf")
def export_report_pdf(
    report_type: str,
    target_date: date | None = None,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    title, headers, rows = _build_report_data(db, report_type, target_date)
    tmp_dir = Path(tempfile.gettempdir()) / "nova8515_owner_reports"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    out_path = tmp_dir / f"{report_type}.pdf"
    generate_report_pdf(
        out_path,
        business_name=get_setting_value(db, "business_name", "Nova 8515"),
        licence_no=get_setting_value(db, "karnataka_licence_number", ""),
        report_title=title,
        headers=headers,
        rows=[[str(c) for c in r] for r in rows],
    )
    return FileResponse(path=out_path, media_type="application/pdf", filename=f"nova8515_{report_type}.pdf")


@router.get("/{report_type}/export/excel")
def export_report_excel(
    report_type: str,
    target_date: date | None = None,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    title, headers, rows = _build_report_data(db, report_type, target_date)
    stream = build_excel_report(title, headers, rows)
    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="nova8515_{report_type}.xlsx"'},
    )
