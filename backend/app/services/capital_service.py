from decimal import Decimal
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import BusinessSetting, FinancialTransaction, Loan
from app.services.pricing_engine import q2


def _sum_cat(db: Session, cat: str) -> Decimal:
    val = (
        db.query(func.coalesce(func.sum(FinancialTransaction.amount), 0))
        .filter(FinancialTransaction.category == cat)
        .scalar()
    )
    return q2(val or 0)


def compute_capital_summary(db: Session) -> dict:
    initial_capital = _sum_cat(db, "capital_initial")
    additional_capital = _sum_cat(db, "capital_addition")
    capital_withdrawn = _sum_cat(db, "capital_withdrawal")
    total_business_capital = q2(initial_capital + additional_capital - capital_withdrawn)

    total_disbursed = _sum_cat(db, "loan_disbursement")
    principal_recovered = q2(_sum_cat(db, "principal_recovery") - _sum_cat(db, "principal_reversal"))
    financing_income = q2(_sum_cat(db, "charge_income") - _sum_cat(db, "charge_reversal"))
    operating_expenses = _sum_cat(db, "operating_expense")
    write_offs = _sum_cat(db, "write_off")

    available_cash = q2(
        total_business_capital
        - total_disbursed
        + principal_recovered
        + financing_income
        - operating_expenses
    )

    reserve_row = (
        db.query(BusinessSetting)
        .filter(BusinessSetting.setting_key == "capital_reserve_ratio_percent")
        .first()
    )
    reserve_pct = Decimal(reserve_row.setting_value) if reserve_row else Decimal("0.00")
    reserve_amount = q2(total_business_capital * (reserve_pct / Decimal("100")))
    deployable_capital = max(Decimal("0.00"), q2(available_cash - reserve_amount))

    outstanding_principal = q2(
        db.query(func.coalesce(func.sum(Loan.principal_outstanding), 0))
        .filter(Loan.status.in_(["active", "overdue", "closure_eligible"]))
        .scalar()
        or 0
    )
    outstanding_charges = q2(
        db.query(func.coalesce(func.sum(Loan.charge_outstanding), 0))
        .filter(Loan.status.in_(["active", "overdue", "closure_eligible"]))
        .scalar()
        or 0
    )
    total_outstanding = q2(outstanding_principal + outstanding_charges)
    net_income = q2(financing_income - operating_expenses - write_offs)

    return {
        "initial_capital": initial_capital,
        "additional_capital": additional_capital,
        "capital_withdrawn": capital_withdrawn,
        "total_business_capital": total_business_capital,
        "available_capital": available_cash,
        "reserve_ratio_percent": reserve_pct,
        "reserve_amount": reserve_amount,
        "deployable_capital": deployable_capital,
        "capital_currently_deployed": outstanding_principal,
        "total_disbursed": total_disbursed,
        "principal_recovered": principal_recovered,
        "financing_income_collected": financing_income,
        "operating_expenses": operating_expenses,
        "write_offs": write_offs,
        "net_income": net_income,
        "outstanding_principal": outstanding_principal,
        "outstanding_charges": outstanding_charges,
        "total_outstanding": total_outstanding,
        "total_collected": q2(principal_recovered + financing_income),
    }
