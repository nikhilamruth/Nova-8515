from decimal import Decimal
from pathlib import Path
from typing import Iterable, Sequence

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.timezone import format_ist, utc_now

NAVY = colors.HexColor("#0F172A")
SLATE = colors.HexColor("#475569")
LIGHT_BG = colors.HexColor("#F8FAFC")
ACCENT = colors.HexColor("#1A73E8")
BORDER = colors.HexColor("#CBD5E1")


def fmt_inr(amount: Decimal | float | int | str) -> str:
    val = Decimal(str(amount)).quantize(Decimal("0.01"))
    sign = "-" if val < 0 else ""
    val = abs(val)
    whole, frac = f"{val:.2f}".split(".")
    if len(whole) <= 3:
        formatted = whole
    else:
        last3 = whole[-3:]
        rest = whole[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        formatted = ",".join(reversed(groups)) + "," + last3
    return f"{sign}INR {formatted}.{frac}"


def _header_block(title: str, subtitle: str, business_name: str, licence_no: str) -> list:
    styles = getSampleStyleSheet()
    brand_style = ParagraphStyle("Brand", parent=styles["Heading1"], fontSize=18, textColor=NAVY, spaceAfter=2)
    tagline_style = ParagraphStyle("Tagline", parent=styles["Normal"], fontSize=9, textColor=ACCENT, spaceAfter=6)
    meta_style = ParagraphStyle("Meta", parent=styles["Normal"], fontSize=8.5, textColor=SLATE, spaceAfter=4)
    title_style = ParagraphStyle("DocTitle", parent=styles["Heading2"], fontSize=13, textColor=NAVY, spaceBefore=6, spaceAfter=8)

    elems = [
        Paragraph(f"<b>{business_name}</b>", brand_style),
        Paragraph("A New Way to Move Money", tagline_style),
    ]
    if licence_no:
        elems.append(Paragraph(f"Registration Ref: {licence_no}", meta_style))
    elems.append(Paragraph(f"Generated: {format_ist(utc_now())}", meta_style))
    elems.append(Spacer(1, 4 * mm))
    elems.append(Paragraph(f"<b>{title}</b>", title_style))
    if subtitle:
        elems.append(Paragraph(subtitle, meta_style))
    elems.append(Spacer(1, 3 * mm))
    return elems


def generate_payment_receipt_pdf(
    output_path: Path,
    *,
    business_name: str,
    licence_no: str,
    receipt_number: str,
    customer_name: str,
    customer_code: str,
    loan_account_number: str,
    payment_amount: Decimal,
    payment_date_ist: str,
    payment_method: str,
    transaction_reference: str,
    instalment_number: int | None,
    remaining_outstanding: Decimal,
    next_due_date: str,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(output_path), pagesize=A4, topMargin=16 * mm, bottomMargin=16 * mm)
    styles = getSampleStyleSheet()
    story = _header_block("PAYMENT RECEIPT", f"Receipt No: {receipt_number}", business_name, licence_no)

    rows = [
        ["Particulars", "Details"],
        ["Receipt Number", receipt_number],
        ["Customer", f"{customer_name} ({customer_code})"],
        ["Loan Account", loan_account_number],
        ["Instalment", str(instalment_number) if instalment_number else "General / Settlement"],
        ["Amount Received", fmt_inr(payment_amount)],
        ["Date & Time", payment_date_ist],
        ["Payment Method", payment_method.replace("_", " ").upper()],
        ["Reference", transaction_reference or "N/A"],
        ["Remaining Balance", fmt_inr(remaining_outstanding)],
        ["Next Due Date", next_due_date or "Fully Paid"],
    ]
    t = Table(rows, colWidths=[65 * mm, 105 * mm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("PADDING", (0, 0), (-1, -1), 7),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 8 * mm))
    note_style = ParagraphStyle("Note", parent=styles["Normal"], fontSize=8.5, textColor=SLATE)
    story.append(Paragraph("Electronically generated receipt by Nova 8515.", note_style))
    doc.build(story)
    return output_path


def generate_loan_agreement_pdf(
    output_path: Path,
    *,
    business_name: str,
    licence_no: str,
    customer_name: str,
    customer_code: str,
    customer_address: str,
    customer_phone: str,
    loan_account_number: str,
    requested_amount: Decimal,
    upfront_deduction: Decimal,
    actual_disbursed_amount: Decimal,
    total_repayable: Decimal,
    repayment_unit: str,
    duration_count: int,
    disbursement_date: str,
    completion_date: str,
    schedule_rows: Sequence[tuple[int, str, Decimal, Decimal, Decimal]],
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(output_path), pagesize=A4, topMargin=15 * mm, bottomMargin=15 * mm)
    styles = getSampleStyleSheet()
    story = _header_block(
        "LOAN SUMMARY & REPAYMENT SCHEDULE",
        f"Loan Account: {loan_account_number}",
        business_name,
        licence_no,
    )

    summary_rows = [
        ["Loan Terms (85:15 Upfront Plan)", "Value"],
        ["Borrower", f"{customer_name} ({customer_code})"],
        ["Mobile", customer_phone],
        ["Address", customer_address or "On Record"],
        ["Approved Loan Amount (Nominal)", fmt_inr(requested_amount)],
        ["Upfront Deduction (15%)", fmt_inr(upfront_deduction)],
        ["Actual Amount Disbursed (85%)", fmt_inr(actual_disbursed_amount)],
        ["Total Scheduled Repayment", fmt_inr(total_repayable)],
        ["Repayment Schedule", f"{duration_count} {repayment_unit.title()}"],
        ["Disbursement Date", disbursement_date],
        ["Target Completion Date", completion_date],
    ]
    t1 = Table(summary_rows, colWidths=[72 * mm, 98 * mm])
    t1.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
            ]
        )
    )
    story.append(t1)
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("<b>Collection Schedule</b>", styles["Heading3"]))

    sched_data = [["#", "Due Date", "Principal (85%)", "Charge (15%)", "Total Due"]]
    for num, d_str, prin, chg, tot in schedule_rows:
        sched_data.append([str(num), d_str, fmt_inr(prin), fmt_inr(chg), fmt_inr(tot)])

    t2 = Table(sched_data, colWidths=[14 * mm, 34 * mm, 40 * mm, 40 * mm, 42 * mm], repeatRows=1)
    t2.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(t2)
    doc.build(story)
    return output_path


def generate_closure_certificate_pdf(
    output_path: Path,
    *,
    business_name: str,
    licence_no: str,
    customer_name: str,
    customer_code: str,
    loan_account_number: str,
    disbursed_amount: Decimal,
    total_repaid: Decimal,
    closed_at_ist: str,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(output_path), pagesize=A4, topMargin=18 * mm, bottomMargin=18 * mm)
    styles = getSampleStyleSheet()
    story = _header_block("NO-DUES & LOAN CLOSURE CERTIFICATE", f"Loan Account: {loan_account_number}", business_name, licence_no)
    body_style = ParagraphStyle("Body", parent=styles["Normal"], fontSize=10.5, leading=16)
    story.append(
        Paragraph(
            f"This certifies that <b>{customer_name}</b> ({customer_code}) has completed all scheduled repayments for Loan Account <b>{loan_account_number}</b>.",
            body_style,
        )
    )
    story.append(Spacer(1, 5 * mm))
    rows = [
        ["Closure Summary", "Details"],
        ["Loan Account", loan_account_number],
        ["Borrower", f"{customer_name} ({customer_code})"],
        ["Cash Disbursed (85%)", fmt_inr(disbursed_amount)],
        ["Total Repaid", fmt_inr(total_repaid)],
        ["Remaining Balance", fmt_inr(Decimal("0.00"))],
        ["Closed On", closed_at_ist],
        ["Status", "CLOSED — NO DUES"],
    ]
    t = Table(rows, colWidths=[68 * mm, 102 * mm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("PADDING", (0, 0), (-1, -1), 7),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
            ]
        )
    )
    story.append(t)
    doc.build(story)
    return output_path


def generate_report_pdf(
    output_path: Path,
    *,
    business_name: str,
    licence_no: str,
    report_title: str,
    headers: list[str],
    rows: Iterable[list[str]],
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(output_path), pagesize=A4, topMargin=14 * mm, bottomMargin=14 * mm)
    story = _header_block(report_title, "Generated from Live Database Records", business_name, licence_no)
    data = [headers] + [list(r) for r in rows]
    if len(data) == 1:
        data.append(["No records found."] + [""] * (len(headers) - 1))
    col_width = (176 * mm) / max(len(headers), 1)
    t = Table(data, colWidths=[col_width] * len(headers), repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t)
    doc.build(story)
    return output_path
