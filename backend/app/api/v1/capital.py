from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_admin
from app.db.session import get_db
from app.models import AdminUser, Expense, FinancialTransaction
from app.schemas import CapitalEntryCreate, ExpenseCreate
from app.services.audit import log_audit
from app.services.capital_service import compute_capital_summary

router = APIRouter(prefix="/capital", tags=["Capital & Cash Flow"])


@router.get("/summary")
def get_capital_summary(admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    return compute_capital_summary(db)


@router.get("/ledger")
def get_financial_ledger(
    category: str = "",
    direction: str = "",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=40, ge=1, le=200),
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    q = db.query(FinancialTransaction)
    if category:
        q = q.filter(FinancialTransaction.category == category)
    if direction:
        q = q.filter(FinancialTransaction.direction == direction)
    q = q.order_by(desc(FinancialTransaction.transaction_date), desc(FinancialTransaction.id))
    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "items": [
            {
                "id": t.id,
                "transaction_code": t.transaction_code,
                "category": t.category,
                "direction": t.direction,
                "amount": float(t.amount),
                "description": t.description,
                "transaction_date": t.transaction_date,
            }
            for t in items
        ],
    }


@router.post("/entries", status_code=201)
def add_capital_entry(
    payload: CapitalEntryCreate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if payload.category == "capital_withdrawal":
        cap = compute_capital_summary(db)
        if payload.amount > cap["available_capital"]:
            raise HTTPException(status_code=400, detail=f"Withdrawal exceeds available cash (₹{cap['available_capital']:,.2f}).")

    n = (db.query(FinancialTransaction).count() or 0) + 1
    txn = FinancialTransaction(
        transaction_code=f"TXN-CAP-{n:05d}",
        category=payload.category,
        direction="outflow" if payload.category == "capital_withdrawal" else "inflow",
        amount=payload.amount,
        description=payload.description.strip(),
        reference_type="capital",
    )
    db.add(txn)
    db.flush()
    log_audit(
        db,
        actor=admin,
        action="capital.entry",
        entity_type="financial_transaction",
        entity_id=txn.id,
        summary=f"Recorded {payload.category} of ₹{payload.amount}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"transaction_code": txn.transaction_code, "capital": compute_capital_summary(db)}


@router.get("/expenses")
def list_expenses(admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    rows = db.query(Expense).order_by(desc(Expense.expense_date), desc(Expense.id)).all()
    return [
        {
            "id": e.id,
            "expense_code": e.expense_code,
            "category": e.category,
            "amount": float(e.amount),
            "expense_date": e.expense_date,
            "description": e.description,
            "payment_method": e.payment_method,
            "reference": e.reference,
        }
        for e in rows
    ]


@router.post("/expenses", status_code=201)
def record_expense(
    payload: ExpenseCreate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    n = (db.query(Expense).count() or 0) + 1
    exp = Expense(
        expense_code=f"EXP-{n:05d}",
        category=payload.category.strip(),
        amount=payload.amount,
        expense_date=payload.expense_date,
        description=payload.description.strip(),
        payment_method=payload.payment_method,
        reference=payload.reference.strip(),
    )
    db.add(exp)
    db.flush()

    db.add(
        FinancialTransaction(
            transaction_code=f"TXN-EXP-{exp.id:05d}",
            category="operating_expense",
            direction="outflow",
            amount=exp.amount,
            description=f"{exp.category}: {exp.description}",
            reference_type="expense",
            reference_id=exp.id,
        )
    )
    log_audit(
        db,
        actor=admin,
        action="capital.expense",
        entity_type="expense",
        entity_id=exp.id,
        summary=f"Recorded expense {exp.expense_code} (₹{exp.amount})",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"expense_code": exp.expense_code, "capital": compute_capital_summary(db)}
