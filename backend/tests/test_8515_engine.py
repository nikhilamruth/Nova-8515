from datetime import date
from decimal import Decimal
import pytest

from app.services.pricing_engine import calculate_8515_loan


def test_varsha_8515_weekly_example():
    res = calculate_8515_loan(
        requested_amount=Decimal("50000.00"),
        repayment_unit="weeks",
        duration_count=14,
        disbursement_date=date(2026, 1, 1),
        first_collection_date=date(2026, 1, 8),
        first_instalment_amount=Decimal("4500.00"),
        subsequent_instalment_amount=Decimal("3500.00"),
    )
    assert res.requested_amount == Decimal("50000.00")
    assert res.upfront_deduction_amount == Decimal("7500.00")
    assert res.actual_disbursed_amount == Decimal("42500.00")
    assert res.total_repayable == Decimal("50000.00")
    assert res.schedule[0].total_due == Decimal("4500.00")
    assert res.schedule[1].total_due == Decimal("3500.00")
    assert res.completion_date == date(2026, 4, 9)
    assert sum(r.total_due for r in res.schedule) == Decimal("50000.00")
    assert sum(r.principal_component for r in res.schedule) == Decimal("42500.00")
    assert sum(r.charge_component for r in res.schedule) == Decimal("7500.00")


def test_daily_collection_schedule():
    res = calculate_8515_loan(
        requested_amount=Decimal("20000.00"),
        repayment_unit="days",
        duration_count=40,
        disbursement_date=date(2026, 3, 1),
    )
    assert res.actual_disbursed_amount == Decimal("17000.00")
    assert res.upfront_deduction_amount == Decimal("3000.00")
    assert res.first_collection_date == date(2026, 3, 2)
    assert res.completion_date == date(2026, 4, 10)
    assert sum(r.total_due for r in res.schedule) == Decimal("20000.00")


def test_monthly_unit_rejected():
    with pytest.raises(ValueError):
        calculate_8515_loan(
            requested_amount=Decimal("10000.00"),
            repayment_unit="months",
            duration_count=6,
            disbursement_date=date(2026, 1, 1),
        )


def test_auto_duration_500_per_day_for_50000():
    res = calculate_8515_loan(
        requested_amount=Decimal("50000.00"),
        repayment_unit="days",
        duration_count=None,
        disbursement_date=date(2026, 1, 1),
        first_instalment_amount=Decimal("500.00"),
        subsequent_instalment_amount=Decimal("500.00"),
    )
    assert res.duration_count == 100
    assert len(res.schedule) == 100
    assert res.completion_date == date(2026, 4, 11)
    assert sum(r.total_due for r in res.schedule) == Decimal("50000.00")


def test_auto_duration_weekly_custom_4500_then_3500():
    res = calculate_8515_loan(
        requested_amount=Decimal("50000.00"),
        repayment_unit="weeks",
        duration_count=None,
        disbursement_date=date(2026, 1, 1),
        first_instalment_amount=Decimal("4500.00"),
        subsequent_instalment_amount=Decimal("3500.00"),
    )
    assert res.duration_count == 14
    assert sum(r.total_due for r in res.schedule) == Decimal("50000.00")
