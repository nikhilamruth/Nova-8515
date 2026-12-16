from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
from typing import List, Optional

TWO_PLACES = Decimal("0.01")
HUNDRED = Decimal("100")


def q2(value: Decimal | int | float | str) -> Decimal:
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


@dataclass
class ScheduleRow:
    instalment_number: int
    due_date: date
    principal_component: Decimal
    charge_component: Decimal
    total_due: Decimal


@dataclass
class Fixed8515Result:
    requested_amount: Decimal
    upfront_deduction_percent: Decimal
    upfront_deduction_amount: Decimal
    actual_disbursed_amount: Decimal
    total_repayable: Decimal
    repayment_unit: str
    duration_count: int
    disbursement_date: date
    first_collection_date: date
    completion_date: date
    regular_instalment_amount: Decimal
    schedule: List[ScheduleRow]


def calculate_8515_loan(
    *,
    requested_amount: Decimal,
    repayment_unit: str,  # "days" | "weeks"
    duration_count: Optional[int] = None,
    disbursement_date: date,
    first_collection_date: Optional[date] = None,
    upfront_deduction_percent: Decimal = Decimal("15.00"),
    first_instalment_amount: Optional[Decimal] = None,
    subsequent_instalment_amount: Optional[Decimal] = None,
    collection_interval: int = 1,
) -> Fixed8515Result:
    """
    Pure Decimal 85:15 Upfront Financing Engine.
    - No flat interest or reducing balance interest.
    - No monthly mode: strictly 'days' or 'weeks'.
    - Automatically derives duration_count from instalment amounts if omitted.
    """
    req = q2(requested_amount)
    if req <= Decimal("0.00"):
        raise ValueError("Requested loan amount must be greater than zero.")
    if repayment_unit not in ("days", "weeks"):
        raise ValueError("Repayment schedule only supports 'days' or 'weeks'.")
    if collection_interval < 1 or collection_interval > 30:
        raise ValueError("Collection interval must be between 1 and 30.")

    if duration_count is None:
        if first_instalment_amount is None and subsequent_instalment_amount is None:
            raise ValueError("Provide either instalment amount(s) or duration count.")
        first_amt = q2(first_instalment_amount if first_instalment_amount is not None else subsequent_instalment_amount)
        sub_amt = q2(subsequent_instalment_amount if subsequent_instalment_amount is not None else first_amt)
        if first_amt <= Decimal("0.00") or sub_amt <= Decimal("0.00"):
            raise ValueError("Instalment amounts must be greater than zero.")
        if first_amt >= req:
            duration_count = 1
        else:
            rem_after_first = q2(req - first_amt)
            sub_periods = int((rem_after_first / sub_amt).to_integral_value(rounding=ROUND_CEILING))
            duration_count = 1 + sub_periods

    if duration_count < 1 or duration_count > 730:
        raise ValueError("Calculated duration must be between 1 and 730 periods.")

    pct = q2(upfront_deduction_percent)
    if pct < Decimal("0.00") or pct >= Decimal("100.00"):
        raise ValueError("Upfront deduction percent must be between 0 and 99.99%.")

    upfront_amt = q2((req * pct) / HUNDRED)
    actual_disbursed = q2(req - upfront_amt)
    total_repayable = req

    step_days = collection_interval if repayment_unit == "days" else (7 * collection_interval)
    start_col = first_collection_date or (disbursement_date + timedelta(days=step_days))
    if start_col < disbursement_date:
        raise ValueError("First collection date cannot be before disbursement date.")

    due_dates = [start_col + timedelta(days=step_days * i) for i in range(duration_count)]

    # Determine per-instalment amounts (custom first/subsequent or even split)
    amounts: List[Decimal] = []
    if first_instalment_amount is not None or subsequent_instalment_amount is not None:
        first_amt = q2(first_instalment_amount if first_instalment_amount is not None else subsequent_instalment_amount)
        sub_amt = q2(subsequent_instalment_amount if subsequent_instalment_amount is not None else first_amt)
        if first_amt <= Decimal("0.00") or sub_amt <= Decimal("0.00"):
            raise ValueError("Custom instalment amounts must be positive.")

        running = Decimal("0.00")
        for idx in range(duration_count):
            if idx == duration_count - 1:
                rem = q2(total_repayable - running)
                if rem < Decimal("0.00"):
                    raise ValueError("Configured instalment amounts exceed total repayable before final period.")
                amounts.append(rem)
            elif idx == 0:
                amt = min(first_amt, q2(total_repayable - running))
                amounts.append(amt)
                running = q2(running + amt)
            else:
                amt = min(sub_amt, q2(total_repayable - running))
                amounts.append(amt)
                running = q2(running + amt)
    else:
        base = (total_repayable / Decimal(duration_count)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        running = Decimal("0.00")
        for idx in range(duration_count):
            if idx == duration_count - 1:
                amounts.append(q2(total_repayable - running))
            else:
                amounts.append(base)
                running = q2(running + base)

    # Split each instalment cleanly between principal (85%) and financing charge (15%)
    rows: List[ScheduleRow] = []
    prin_acc = Decimal("0.00")
    chg_acc = Decimal("0.00")
    chg_ratio = (upfront_amt / total_repayable) if total_repayable > Decimal("0.00") else Decimal("0")

    for idx, (d_date, amt) in enumerate(zip(due_dates, amounts), start=1):
        if idx == duration_count:
            p_part = q2(actual_disbursed - prin_acc)
            c_part = q2(upfront_amt - chg_acc)
            diff = q2(amt - (p_part + c_part))
            p_part = q2(p_part + diff)
        else:
            c_part = q2(amt * chg_ratio)
            if c_part > q2(upfront_amt - chg_acc):
                c_part = q2(upfront_amt - chg_acc)
            p_part = q2(amt - c_part)
            if p_part > q2(actual_disbursed - prin_acc):
                p_part = q2(actual_disbursed - prin_acc)
                c_part = q2(amt - p_part)

        prin_acc = q2(prin_acc + p_part)
        chg_acc = q2(chg_acc + c_part)
        rows.append(
            ScheduleRow(
                instalment_number=idx,
                due_date=d_date,
                principal_component=p_part,
                charge_component=c_part,
                total_due=amt,
            )
        )

    regular_amt = rows[1].total_due if len(rows) > 1 else rows[0].total_due

    return Fixed8515Result(
        requested_amount=req,
        upfront_deduction_percent=pct,
        upfront_deduction_amount=upfront_amt,
        actual_disbursed_amount=actual_disbursed,
        total_repayable=total_repayable,
        repayment_unit=repayment_unit,
        duration_count=duration_count,
        disbursement_date=disbursement_date,
        first_collection_date=due_dates[0],
        completion_date=due_dates[-1],
        regular_instalment_amount=regular_amt,
        schedule=rows,
    )
