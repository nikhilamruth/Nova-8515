from datetime import date, timedelta
import os
from pathlib import Path
import tempfile

import pytest
from fastapi.testclient import TestClient

_tmp = Path(tempfile.mkdtemp(prefix="nova8515_v2_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_tmp / 'test.db').as_posix()}"
os.environ["STORAGE_DIR"] = str(_tmp / "storage")

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_single_admin_end_to_end_varsha_workflow(client: TestClient):
    # 1. Fresh DB needs setup (no hardcoded users)
    assert client.get("/api/v1/auth/setup-status").json()["needs_setup"] is True

    setup = client.post(
        "/api/v1/auth/setup",
        json={
            "full_name": "Amruth",
            "business_name": "Nova 8515",
            "email": "owner@nova8515.in",
            "phone": "+919845008515",
            "password": "StrongPassword8515!",
            "initial_capital": 500000,
        },
    )
    assert setup.status_code == 201, setup.text
    hdr = {"Authorization": f"Bearer {setup.json()['access_token']}"}
    assert client.get("/api/v1/auth/setup-status").json()["needs_setup"] is False

    # 2. Add Varsha + KYC + Document
    cust = client.post(
        "/api/v1/customers",
        headers=hdr,
        json={
            "full_name": "Varsha",
            "mobile_number": "+919900112233",
            "residential_address": "Indiranagar, Bengaluru",
            "occupation": "Boutique Owner",
            "monthly_income": 45000,
            "kyc_status": "verified",
        },
    )
    assert cust.status_code == 201, cust.text
    cust_id = cust.json()["id"]

    doc = client.post(
        f"/api/v1/customers/{cust_id}/documents",
        headers=hdr,
        data={"document_type": "identity_proof", "document_number_masked": "XXXX-8515"},
        files={"file": ("varsha_id.pdf", b"%PDF-1.4 varsha id", "application/pdf")},
    )
    assert doc.status_code == 201, doc.text

    # 3. Preview & Issue 85:15 ₹50,000 Weekly Loan (₹42,500 given, ₹7,500 upfront)
    today = date.today()
    prev = client.post(
        "/api/v1/loans/preview",
        headers=hdr,
        json={
            "requested_amount": 50000,
            "repayment_unit": "weeks",
            "duration_count": 14,
            "disbursement_date": today.isoformat(),
            "first_collection_date": (today + timedelta(days=7)).isoformat(),
            "first_instalment_amount": 4500,
            "subsequent_instalment_amount": 3500,
        },
    )
    assert prev.status_code == 200, prev.text
    assert prev.json()["actual_disbursed_amount"] == 42500.0
    assert prev.json()["upfront_deduction_amount"] == 7500.0

    loan = client.post(
        "/api/v1/loans",
        headers=hdr,
        json={
            "customer_id": cust_id,
            "requested_amount": 50000,
            "repayment_unit": "weeks",
            "duration_count": 14,
            "disbursement_date": today.isoformat(),
            "first_collection_date": (today + timedelta(days=7)).isoformat(),
            "first_instalment_amount": 4500,
            "subsequent_instalment_amount": 3500,
            "disbursement_method": "cash",
            "purpose": "Shop inventory",
        },
    )
    assert loan.status_code == 201, loan.text
    loan_id = loan.json()["id"]

    # 4. Agreement PDF + Due Date Alerts + Payment + Receipt PDF
    assert client.get(f"/api/v1/loans/{loan_id}/agreement/download", headers=hdr).status_code == 200
    alerts = client.get("/api/v1/alerts/due-dates", headers=hdr).json()
    assert len(alerts["items"]) == 14
    assert alerts["items"][0]["customer_name"] == "Varsha"

    pay1 = client.post(
        "/api/v1/payments",
        headers=hdr,
        json={"loan_id": loan_id, "amount_received": 4500, "payment_method": "upi", "transaction_reference": "UPI-01", "idempotency_key": "k1"},
    )
    assert pay1.status_code == 201, pay1.text
    assert pay1.json()["remaining_outstanding"] == 45500.0
    assert client.get(f"/api/v1/payments/{pay1.json()['payment_id']}/receipt/download", headers=hdr).status_code == 200

    # Settle rest & close
    pay_rest = client.post(
        "/api/v1/payments",
        headers=hdr,
        json={"loan_id": loan_id, "amount_received": 45500, "payment_method": "bank_transfer"},
    )
    assert pay_rest.status_code == 201
    assert pay_rest.json()["loan_status"] == "closure_eligible"
    assert client.post(f"/api/v1/loans/{loan_id}/close", headers=hdr).status_code == 200
    assert client.get(f"/api/v1/loans/{loan_id}/closure-certificate/download", headers=hdr).status_code == 200

    # Capital separation & reports
    cap = client.get("/api/v1/capital/summary", headers=hdr).json()
    assert cap["principal_recovered"] == 42500.0
    assert cap["financing_income_collected"] == 7500.0
    assert client.get("/api/v1/reports/loan_repayment/export/pdf", headers=hdr).status_code == 200
    assert client.get("/api/v1/reports/loan_repayment/export/excel", headers=hdr).status_code == 200

    # Customer deletion protection & deletion when no loans exist
    assert client.delete(f"/api/v1/customers/{cust_id}", headers=hdr).status_code == 400
    temp_cust = client.post(
        "/api/v1/customers",
        headers=hdr,
        json={"full_name": "Temp Person", "mobile_number": "+919000000000"},
    )
    assert temp_cust.status_code == 201
    assert client.delete(f"/api/v1/customers/{temp_cust.json()['id']}", headers=hdr).status_code == 200

    # Early payment skips selected future instalment and jumps next_instalment cleanly
    kavya = client.post("/api/v1/customers", headers=hdr, json={"full_name": "Kavya", "mobile_number": "+919111111111"}).json()
    k_loan = client.post(
        "/api/v1/loans",
        headers=hdr,
        json={
            "customer_id": kavya["id"],
            "requested_amount": 10000,
            "repayment_unit": "weeks",
            "disbursement_date": today.isoformat(),
            "first_collection_date": (today + timedelta(days=7)).isoformat(),
            "first_instalment_amount": 2500,
            "subsequent_instalment_amount": 2500,
        },
    ).json()
    k_detail = client.get(f"/api/v1/loans/{k_loan['id']}", headers=hdr).json()
    inst1, inst2, inst3 = k_detail["instalments"][0], k_detail["instalments"][1], k_detail["instalments"][2]

    # Pay #1 normally, then pay #2 early -> next unpaid must jump to #3
    assert client.post("/api/v1/payments", headers=hdr, json={"loan_id": k_loan["id"], "instalment_id": inst1["id"], "amount_received": 2500, "payment_method": "upi"}).status_code == 201
    assert client.post("/api/v1/payments", headers=hdr, json={"loan_id": k_loan["id"], "instalment_ids": [inst2["id"]], "is_early_payment": True, "amount_received": 2500, "payment_method": "upi"}).status_code == 201

    loans_list = client.get("/api/v1/loans?search=Kavya", headers=hdr).json()["items"]
    assert loans_list[0]["paid_instalments_count"] == 2
    assert loans_list[0]["next_instalment"]["instalment_number"] == inst3["instalment_number"]
