from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Request, status
import jwt
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_admin
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    login_rate_limiter,
    verify_password,
)
from app.core.timezone import utc_now
from app.db.session import get_db
from app.models import AdminUser, BusinessSetting, FinancialTransaction
from app.schemas import (
    AdminOut,
    AdminSetupRequest,
    LoginRequest,
    PasswordChangeRequest,
    RefreshRequest,
)
from app.services.audit import log_audit

router = APIRouter(prefix="/auth", tags=["Admin Authentication"])


@router.get("/setup-status")
def get_setup_status(db: Session = Depends(get_db)):
    has_admin = db.query(AdminUser).count() > 0
    return {"needs_setup": not has_admin}


@router.post("/setup", status_code=status.HTTP_201_CREATED)
def setup_first_admin(payload: AdminSetupRequest, request: Request, db: Session = Depends(get_db)):
    if db.query(AdminUser).count() > 0:
        raise HTTPException(status_code=409, detail="Admin account is already configured. Please sign in.")

    admin = AdminUser(
        email=payload.email.lower().strip(),
        full_name=payload.full_name.strip(),
        business_name=payload.business_name.strip(),
        phone=payload.phone.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
        last_login_at=utc_now(),
    )
    db.add(admin)
    db.flush()

    biz_setting = db.query(BusinessSetting).filter(BusinessSetting.setting_key == "business_name").first()
    if biz_setting:
        biz_setting.setting_value = admin.business_name

    if payload.initial_capital > Decimal("0.00"):
        db.add(
            FinancialTransaction(
                transaction_code="TXN-CAP-00001",
                category="capital_initial",
                direction="inflow",
                amount=payload.initial_capital,
                description="Opening Business Capital",
                reference_type="capital",
            )
        )

    log_audit(
        db,
        actor=admin,
        action="admin.setup",
        entity_type="admin_user",
        entity_id=admin.id,
        summary=f"Initialized owner account {admin.email}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(admin)

    return {
        "access_token": create_access_token(admin.id),
        "refresh_token": create_refresh_token(admin.id),
        "token_type": "bearer",
        "user": AdminOut.model_validate(admin),
    }


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ip = get_client_ip(request)
    if not login_rate_limiter.check(f"login:{ip}:{payload.email.lower()}"):
        raise HTTPException(status_code=429, detail="Too many login attempts. Try again in a minute.")

    admin = db.query(AdminUser).filter(AdminUser.email == payload.email.lower().strip()).first()
    if not admin or not verify_password(payload.password, admin.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not admin.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled.")

    admin.last_login_at = utc_now()
    log_audit(
        db,
        actor=admin,
        action="admin.login",
        entity_type="admin_user",
        entity_id=admin.id,
        summary=f"Signed in from {ip or 'local'}",
        ip_address=ip,
    )
    db.commit()
    db.refresh(admin)

    return {
        "access_token": create_access_token(admin.id),
        "refresh_token": create_refresh_token(admin.id),
        "token_type": "bearer",
        "user": AdminOut.model_validate(admin),
    }


@router.post("/refresh")
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    try:
        data = decode_token(payload.refresh_token)
        if data.get("type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid refresh token.")
        admin_id = int(data["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")

    admin = db.query(AdminUser).filter(AdminUser.id == admin_id, AdminUser.is_active.is_(True)).first()
    if not admin:
        raise HTTPException(status_code=401, detail="Admin account unavailable.")

    return {
        "access_token": create_access_token(admin.id),
        "refresh_token": create_refresh_token(admin.id),
        "token_type": "bearer",
        "user": AdminOut.model_validate(admin),
    }


@router.get("/me", response_model=AdminOut)
def get_me(admin: AdminUser = Depends(get_current_admin)):
    return AdminOut.model_validate(admin)


@router.post("/change-password")
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, admin.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    admin.password_hash = hash_password(payload.new_password)
    log_audit(
        db,
        actor=admin,
        action="admin.change_password",
        entity_type="admin_user",
        entity_id=admin.id,
        summary="Updated admin password",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Password updated successfully."}
