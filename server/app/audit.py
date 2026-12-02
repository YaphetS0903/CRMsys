from sqlalchemy.orm import Session

from . import models


def record_action(
    db: Session,
    user: models.User | None,
    module: str,
    action: str,
    target: str = "",
    detail: str = "",
    ip_address: str = "",
) -> None:
    """Add an audit row to the current transaction without interrupting the business flow."""
    db.add(models.AuditLog(
        user_id=user.id if user else None,
        username=user.username if user else "",
        display_name=user.display_name if user else "",
        module=module,
        action=action,
        target=(target or "")[:255],
        detail=detail or "",
        ip_address=(ip_address or "")[:64],
    ))
