from decimal import Decimal
from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_admin
from app.core.config import settings
from app.core.security import sanitize_filename
from app.db.session import get_db
from app.models import AdminUser, Customer, CustomerDocument, CustomerNote, Instalment, Loan, Payment
from app.schemas import CustomerCreate, CustomerNoteCreate, CustomerOut, CustomerUpdate
from app.services.audit import log_audit
from app.services.pricing_engine import q2

router = APIRouter(prefix="/customers", tags=["Customers & KYC"])

ALLOWED_EXTS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def _next_customer_code(db: Session) -> str:
    n = (db.query(Customer).count() or 0) + 1
    code = f"N85-CUST-{n:04d}"
    while db.query(Customer).filter(Customer.customer_code == code).first():
        n += 1
        code = f"N85-CUST-{n:04d}"
    return code


@router.get("")
def list_customers(
    search: str = "",
    kyc_status: str = "",
    sort_by: str = Query(default="created_at", pattern="^(created_at|full_name|customer_code|monthly_income)$"),
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    q = db.query(Customer)
    if search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Customer.full_name.ilike(term),
                Customer.mobile_number.ilike(term),
                Customer.customer_code.ilike(term),
                Customer.email.ilike(term),
            )
        )
    if kyc_status:
        q = q.filter(Customer.kyc_status == kyc_status)

    col = getattr(Customer, sort_by)
    q = q.order_by(desc(col) if sort_dir == "desc" else asc(col))
    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()

    enriched = []
    for c in items:
        active_loans = [l for l in c.loans if l.status in ("active", "overdue", "closure_eligible")]
        outstanding = sum((l.total_outstanding for l in active_loans), Decimal("0.00"))
        enriched.append(
            {
                **CustomerOut.model_validate(c).model_dump(),
                "active_loans_count": len(active_loans),
                "total_loans_count": len(c.loans),
                "total_outstanding": float(q2(outstanding)),
            }
        )

    return {"total": total, "page": page, "page_size": page_size, "items": enriched}


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    customer = Customer(
        customer_code=_next_customer_code(db),
        full_name=payload.full_name.strip(),
        mobile_number=payload.mobile_number.strip(),
        email=payload.email.lower().strip() if payload.email else None,
        date_of_birth=payload.date_of_birth,
        residential_address=payload.residential_address.strip(),
        occupation=payload.occupation.strip(),
        monthly_income=payload.monthly_income,
        emergency_contact_name=payload.emergency_contact_name.strip(),
        emergency_contact_phone=payload.emergency_contact_phone.strip(),
        kyc_status=payload.kyc_status,
        kyc_notes=payload.kyc_notes.strip(),
    )
    db.add(customer)
    db.flush()
    log_audit(
        db,
        actor=admin,
        action="customer.create",
        entity_type="customer",
        entity_id=customer.id,
        summary=f"Added customer {customer.customer_code} ({customer.full_name})",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(customer)
    return CustomerOut.model_validate(customer)


@router.get("/{customer_id}")
def get_customer_profile(
    customer_id: int,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    c = db.query(Customer).filter(Customer.id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found.")

    docs = db.query(CustomerDocument).filter(CustomerDocument.customer_id == c.id).order_by(desc(CustomerDocument.created_at)).all()
    notes = db.query(CustomerNote).filter(CustomerNote.customer_id == c.id).order_by(desc(CustomerNote.created_at)).all()
    loans = db.query(Loan).filter(Loan.customer_id == c.id).order_by(desc(Loan.disbursement_date), desc(Loan.id)).all()
    payments = db.query(Payment).filter(Payment.customer_id == c.id).order_by(desc(Payment.payment_date)).all()
    overdue_insts = (
        db.query(Instalment)
        .join(Loan, Instalment.loan_id == Loan.id)
        .filter(Loan.customer_id == c.id, Instalment.is_active.is_(True), Instalment.status == "overdue")
        .all()
    )

    outstanding_total = sum(
        (l.total_outstanding for l in loans if l.status in ("active", "overdue", "closure_eligible")),
        Decimal("0.00"),
    )

    return {
        "customer": CustomerOut.model_validate(c),
        "documents": [
            {
                "id": d.id,
                "document_type": d.document_type,
                "document_number_masked": d.document_number_masked,
                "original_filename": d.original_filename,
                "mime_type": d.mime_type,
                "file_size_bytes": d.file_size_bytes,
                "verification_status": d.verification_status,
                "remarks": d.remarks,
                "created_at": d.created_at,
            }
            for d in docs
        ],
        "notes": [
            {
                "id": n.id,
                "note_type": n.note_type,
                "channel": n.channel,
                "content": n.content,
                "created_at": n.created_at,
            }
            for n in notes
        ],
        "loans": [
            {
                "id": l.id,
                "loan_account_number": l.loan_account_number,
                "requested_amount": float(l.requested_amount),
                "actual_disbursed_amount": float(l.actual_disbursed_amount),
                "upfront_deduction_amount": float(l.upfront_deduction_amount),
                "total_repayable": float(l.total_repayable),
                "total_collected": float(l.total_collected),
                "total_outstanding": float(l.total_outstanding),
                "repayment_unit": l.repayment_unit,
                "duration_count": l.duration_count,
                "disbursement_date": l.disbursement_date,
                "completion_date": l.completion_date,
                "status": l.status,
            }
            for l in loans
        ],
        "payments": [
            {
                "id": p.id,
                "payment_code": p.payment_code,
                "receipt_number": p.receipt_number,
                "loan_id": p.loan_id,
                "amount_received": float(p.amount_received),
                "payment_method": p.payment_method,
                "transaction_reference": p.transaction_reference,
                "payment_date": p.payment_date,
                "status": p.status,
                "is_reversal": p.is_reversal,
            }
            for p in payments
        ],
        "overdue_instalments_count": len(overdue_insts),
        "outstanding_balance": float(q2(outstanding_total)),
    }


@router.patch("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    c = db.query(Customer).filter(Customer.id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(c, k, v)
    log_audit(
        db,
        actor=admin,
        action="customer.update",
        entity_type="customer",
        entity_id=c.id,
        summary=f"Updated customer {c.customer_code}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(c)
    return CustomerOut.model_validate(c)


@router.delete("/{customer_id}")
def delete_customer(
    customer_id: int,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    c = db.query(Customer).filter(Customer.id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found.")

    has_loans = db.query(Loan).filter(Loan.customer_id == c.id).count() > 0
    has_payments = db.query(Payment).filter(Payment.customer_id == c.id).count() > 0
    if has_loans or has_payments:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete a customer with existing loans or payment history. Close all loans to archive instead.",
        )

    # Remove stored document files safely
    for doc in c.documents:
        try:
            p = Path(doc.stored_path).resolve()
            if p.exists() and str(p).startswith(str(settings.storage_root.resolve())):
                p.unlink()
        except Exception:
            pass

    code, name = c.customer_code, c.full_name
    db.delete(c)
    log_audit(
        db,
        actor=admin,
        action="customer.delete",
        entity_type="customer",
        entity_id=customer_id,
        summary=f"Deleted customer {code} ({name})",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": f"Customer {name} ({code}) deleted."}


@router.post("/{customer_id}/documents", status_code=201)
async def upload_document(
    customer_id: int,
    request: Request,
    document_type: str = Form(...),
    document_number_masked: str = Form(""),
    remarks: str = Form(""),
    file: UploadFile = File(...),
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    c = db.query(Customer).filter(Customer.id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found.")

    clean_name = sanitize_filename(file.filename or "document.pdf")
    ext = Path(clean_name).suffix.lower()
    if ext not in ALLOWED_EXTS:
        raise HTTPException(status_code=400, detail=f"Allowed file types: {', '.join(sorted(ALLOWED_EXTS))}")

    data = await file.read()
    if not data or len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="File size must be between 1 byte and 10 MB.")

    cust_dir = settings.storage_root / "documents" / f"cust_{c.id}"
    cust_dir.mkdir(parents=True, exist_ok=True)
    stored_path = cust_dir / f"{uuid.uuid4().hex}_{clean_name}"
    stored_path.write_bytes(data)

    doc = CustomerDocument(
        customer_id=c.id,
        document_type=document_type,
        document_number_masked=document_number_masked.strip(),
        original_filename=clean_name,
        stored_path=str(stored_path),
        mime_type=file.content_type or "application/octet-stream",
        file_size_bytes=len(data),
        verification_status="verified",
        remarks=remarks.strip(),
    )
    db.add(doc)
    db.flush()
    log_audit(
        db,
        actor=admin,
        action="customer.document_upload",
        entity_type="customer_document",
        entity_id=doc.id,
        summary=f"Uploaded {document_type} for {c.customer_code}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"id": doc.id, "original_filename": doc.original_filename, "document_type": doc.document_type}


@router.get("/{customer_id}/documents/{doc_id}/download")
def download_document(
    customer_id: int,
    doc_id: int,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    doc = db.query(CustomerDocument).filter(CustomerDocument.id == doc_id, CustomerDocument.customer_id == customer_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    path = Path(doc.stored_path).resolve()
    if not path.exists() or not str(path).startswith(str(settings.storage_root.resolve())):
        raise HTTPException(status_code=404, detail="File not found on storage.")
    return FileResponse(path=path, media_type=doc.mime_type or "application/octet-stream", filename=doc.original_filename)


@router.post("/{customer_id}/notes", status_code=201)
def add_note(
    customer_id: int,
    payload: CustomerNoteCreate,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    c = db.query(Customer).filter(Customer.id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found.")
    note = CustomerNote(
        customer_id=c.id,
        note_type=payload.note_type,
        channel=payload.channel,
        content=payload.content.strip(),
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return {"id": note.id, "content": note.content, "created_at": note.created_at}
