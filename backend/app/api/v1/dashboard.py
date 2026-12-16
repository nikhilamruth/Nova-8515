from datetime import timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_client_ip, get_current_admin
from app.core.timezone import ist_today, to_ist
from app.db.session import get_db
from app.models import AdminUser, AuditLog, BusinessSetting, Customer, Instalment, Loan, Payment
from app.schemas import SettingsUpdate
from app.services.audit import log_audit
from app.services.capital_service import compute_capital_summary
from app.services.pricing_engine import q2

router = APIRouter(tags=["Dashboard, Alerts & System"])


@router.get("/dashboard/summary")
def get_dashboard_summary(
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    today = ist_today()
    week_start = today - timedelta(days=today.weekday())

    # Dynamically update overdue instalments based on IST date + grace period
    pending_insts = (
        db.query(Instalment)
        .join(Loan, Instalment.loan_id == Loan.id)
        .options(joinedload(Instalment.loan))
        .filter(
            Instalment.is_active.is_(True),
            Loan.status.in_(["active", "overdue"]),
            Instalment.status.in_(["pending", "partially_paid"]),
        )
        .all()
    )
    changed = False
    for inst in pending_insts:
        if inst.due_date + timedelta(days=inst.loan.grace_period_days) < today:
            inst.status = "overdue"
            if inst.loan.status == "active":
                inst.loan.status = "overdue"
            changed = True
    if changed:
        db.commit()

    capital = compute_capital_summary(db)
    loans = db.query(Loan).options(joinedload(Loan.customer)).all()
    payments = db.query(Payment).filter(Payment.is_reversal.is_(False), Payment.status != "reversed").all()
    customers_count = db.query(Customer).count()

    active_loans = [l for l in loans if l.status in ("active", "overdue", "closure_eligible")]
    closed_loans = [l for l in loans if l.status == "closed"]

    today_col = Decimal("0.00")
    week_col = Decimal("0.00")
    for p in payments:
        pd = to_ist(p.payment_date).date()
        if pd == today:
            today_col += p.amount_received
        if pd >= week_start:
            week_col += p.amount_received

    # Live Person-by-Person Due Date Notifications Feed
    upcoming_alerts = []
    overdue_alerts = []
    due_instalments = (
        db.query(Instalment)
        .join(Loan, Instalment.loan_id == Loan.id)
        .options(joinedload(Instalment.loan).joinedload(Loan.customer))
        .filter(
            Instalment.is_active.is_(True),
            Loan.status.in_(["active", "overdue"]),
            Instalment.status.in_(["pending", "partially_paid", "overdue"]),
        )
        .order_by(Instalment.due_date.asc())
        .all()
    )

    for inst in due_instalments:
        bal = q2(inst.total_due - inst.amount_paid)
        item = {
            "instalment_id": inst.id,
            "loan_id": inst.loan_id,
            "loan_account_number": inst.loan.loan_account_number,
            "customer_id": inst.loan.customer_id,
            "customer_name": inst.loan.customer.full_name if inst.loan.customer else "",
            "customer_phone": inst.loan.customer.mobile_number if inst.loan.customer else "",
            "instalment_number": inst.instalment_number,
            "duration_count": inst.loan.duration_count,
            "repayment_unit": inst.loan.repayment_unit,
            "due_date": inst.due_date,
            "amount_due": float(bal),
            "days_overdue": max(0, (today - inst.due_date).days),
        }
        if inst.status == "overdue" or inst.due_date < today:
            overdue_alerts.append(item)
        elif inst.due_date <= today + timedelta(days=7):
            upcoming_alerts.append(item)

    # Daily collection & disbursement chart (last 14 days)
    daily_trends = []
    for d_off in range(13, -1, -1):
        d = today - timedelta(days=d_off)
        col_d = sum((p.amount_received for p in payments if to_ist(p.payment_date).date() == d), Decimal("0.00"))
        disb_d = sum((l.actual_disbursed_amount for l in loans if l.disbursement_date == d), Decimal("0.00"))
        daily_trends.append({"day": d.strftime("%d %b"), "collected": float(q2(col_d)), "disbursed": float(q2(disb_d))})

    # Weekly collection trend (last 8 weeks)
    weekly_trends = []
    for w_off in range(7, -1, -1):
        ws = week_start - timedelta(days=7 * w_off)
        we = ws + timedelta(days=6)
        col_w = sum((p.amount_received for p in payments if ws <= to_ist(p.payment_date).date() <= we), Decimal("0.00"))
        weekly_trends.append({"period": ws.strftime("%d %b"), "collected": float(q2(col_w))})

    return {
        "kpis": {
            "total_business_capital": float(capital["total_business_capital"]),
            "available_capital": float(capital["available_capital"]),
            "capital_currently_deployed": float(capital["capital_currently_deployed"]),
            "total_disbursed": float(capital["total_disbursed"]),
            "total_collected": float(capital["total_collected"]),
            "principal_recovered": float(capital["principal_recovered"]),
            "financing_income_collected": float(capital["financing_income_collected"]),
            "net_income": float(capital["net_income"]),
            "total_outstanding": float(capital["total_outstanding"]),
            "customers_count": customers_count,
            "active_loans": len(active_loans),
            "closed_loans": len(closed_loans),
            "today_collections": float(q2(today_col)),
            "week_collections": float(q2(week_col)),
            "overdue_count": len({a["loan_id"] for a in overdue_alerts}),
            "due_soon_count": len(upcoming_alerts),
        },
        "alerts": {
            "overdue": overdue_alerts[:25],
            "upcoming": upcoming_alerts[:25],
        },
        "charts": {
            "daily_trends": daily_trends,
            "weekly_trends": weekly_trends,
            "frequency_split": [
                {"name": "Daily (Days)", "value": sum(1 for l in loans if l.repayment_unit == "days")},
                {"name": "Weekly (Weeks)", "value": sum(1 for l in loans if l.repayment_unit == "weeks")},
            ],
            "outstanding_vs_collected": [
                {"name": "Collected", "value": float(capital["total_collected"])},
                {"name": "Outstanding", "value": float(capital["total_outstanding"])},
            ],
        },
    }


@router.get("/alerts/due-dates")
def get_due_date_notifications(
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    today = ist_today()
    insts = (
        db.query(Instalment)
        .join(Loan, Instalment.loan_id == Loan.id)
        .options(joinedload(Instalment.loan).joinedload(Loan.customer))
        .filter(
            Instalment.is_active.is_(True),
            Loan.status.in_(["active", "overdue"]),
            Instalment.status.in_(["pending", "partially_paid", "overdue"]),
        )
        .order_by(Instalment.due_date.asc())
        .limit(60)
        .all()
    )
    alerts = []
    for inst in insts:
        bal = q2(inst.total_due - inst.amount_paid)
        days_diff = (inst.due_date - today).days
        if days_diff < 0:
            urgency = "overdue"
            label = f"{abs(days_diff)} day(s) overdue"
        elif days_diff == 0:
            urgency = "due_today"
            label = "Due today"
        elif days_diff <= 3:
            urgency = "due_soon"
            label = f"Due in {days_diff} day(s)"
        else:
            urgency = "scheduled"
            label = f"Due {inst.due_date.strftime('%d %b %Y')}"

        alerts.append({
            "instalment_id": inst.id,
            "loan_id": inst.loan_id,
            "loan_account_number": inst.loan.loan_account_number,
            "customer_id": inst.loan.customer_id,
            "customer_name": inst.loan.customer.full_name if inst.loan.customer else "",
            "customer_phone": inst.loan.customer.mobile_number if inst.loan.customer else "",
            "instalment_number": inst.instalment_number,
            "due_date": inst.due_date,
            "amount_due": float(bal),
            "urgency": urgency,
            "label": label,
        })
    return {
        "urgent_count": sum(1 for a in alerts if a["urgency"] in ("overdue", "due_today")),
        "items": alerts,
    }


@router.get("/search")
def global_search(
    q: str = Query(..., min_length=2, max_length=100),
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    term = f"%{q.strip()}%"
    customers = (
        db.query(Customer)
        .filter(or_(Customer.full_name.ilike(term), Customer.mobile_number.ilike(term), Customer.customer_code.ilike(term)))
        .limit(8)
        .all()
    )
    loans = (
        db.query(Loan)
        .options(joinedload(Loan.customer))
        .filter(Loan.loan_account_number.ilike(term))
        .limit(8)
        .all()
    )
    payments = (
        db.query(Payment)
        .filter(or_(Payment.payment_code.ilike(term), Payment.receipt_number.ilike(term)))
        .limit(8)
        .all()
    )
    return {
        "customers": [{"id": c.id, "code": c.customer_code, "name": c.full_name, "phone": c.mobile_number} for c in customers],
        "loans": [{"id": l.id, "loan_account_number": l.loan_account_number, "customer_name": l.customer.full_name if l.customer else "", "status": l.status} for l in loans],
        "payments": [{"id": p.id, "payment_code": p.payment_code, "receipt_number": p.receipt_number, "amount_received": float(p.amount_received)} for p in payments],
    }


@router.get("/settings")
def get_settings(admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    rows = db.query(BusinessSetting).order_by(BusinessSetting.setting_key).all()
    return [
        {"setting_key": r.setting_key, "setting_value": r.setting_value, "description": r.description}
        for r in rows
    ]


@router.put("/settings")
def update_settings(
    payload: SettingsUpdate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    for item in payload.items:
        row = db.query(BusinessSetting).filter(BusinessSetting.setting_key == item.setting_key).first()
        if row:
            row.setting_value = item.setting_value
        else:
            db.add(BusinessSetting(setting_key=item.setting_key, setting_value=item.setting_value))
    log_audit(
        db,
        actor=admin,
        action="settings.update",
        entity_type="business_setting",
        entity_id="batch",
        summary=f"Updated {len(payload.items)} settings",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"status": "updated"}


@router.get("/audit-logs")
def list_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog).order_by(desc(AuditLog.created_at), desc(AuditLog.id))
    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "items": [
            {
                "id": a.id,
                "actor_email": a.actor_email,
                "action": a.action,
                "entity_type": a.entity_type,
                "entity_id": a.entity_id,
                "summary": a.summary,
                "ip_address": a.ip_address,
                "created_at": a.created_at,
            }
            for a in items
        ],
    }
