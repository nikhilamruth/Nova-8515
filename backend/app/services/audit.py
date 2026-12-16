from sqlalchemy.orm import Session

from app.models import AdminUser, AuditLog


def log_audit(
    db: Session,
    *,
    actor: AdminUser | None,
    action: str,
    entity_type: str,
    entity_id: str | int = "",
    summary: str = "",
    ip_address: str = "",
) -> AuditLog:
    entry = AuditLog(
        actor_email=actor.email if actor else "system",
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        summary=summary,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry
