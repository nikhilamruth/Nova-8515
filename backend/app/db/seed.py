from sqlalchemy.orm import Session

from app.models import BusinessSetting

DEFAULT_SETTINGS = [
    ("business_name", "Nova 8515", "Business name shown on receipts and PDFs."),
    ("business_tagline", "A New Way to Move Money", "Business tagline."),
    ("karnataka_licence_number", "", "Karnataka Money Lenders / Business registration number (optional)."),
    ("default_upfront_percent", "15.00", "Default upfront deduction percentage (85:15 model = 15.00%)."),
    ("default_grace_period_days", "0", "Days after due date before marking an instalment overdue."),
    ("capital_reserve_ratio_percent", "0.00", "Optional reserve % held back from deployable cash."),
    ("require_kyc_before_loan", "false", "If true, customer KYC must be verified before issuing a loan."),
]


def ensure_default_settings(db: Session) -> None:
    """Seeds only neutral configuration settings—zero hardcoded customers, loans, or figures."""
    for key, val, desc in DEFAULT_SETTINGS:
        if not db.query(BusinessSetting).filter(BusinessSetting.setting_key == key).first():
            db.add(BusinessSetting(setting_key=key, setting_value=val, description=desc))
    db.commit()
