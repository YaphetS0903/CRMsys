import re
from datetime import date, datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from . import models
from .config import POOL_RECALL_DAYS

RECALL_DAYS_SETTING_KEY = "pool_recall_days"
RECALL_WARNING_DAYS_SETTING_KEY = "pool_recall_email_reminder_days"


def next_no(db: Session, model, field, prefix: str, width: int = 4) -> str:
    seq = (
        db.query(models.NumberSequence)
        .filter(models.NumberSequence.prefix == prefix)
        .with_for_update()
        .first()
    )
    if seq is None:
        maxv = db.query(func.max(field)).scalar()
        n = 0
        if maxv:
            match = re.search(r"(\d+)$", str(maxv))
            n = int(match.group(1)) if match else 0
        seq = models.NumberSequence(prefix=prefix, current_value=n)
        db.add(seq)
        db.flush()
    seq.current_value += 1
    db.flush()
    return f"{prefix}{str(seq.current_value).zfill(width)}"


def can_manage(owner_id, user: models.User, dept_id=None) -> bool:
    return user.role == "admin" or owner_id == user.id


def can_view(owner_id, dept_id, user: models.User) -> bool:
    return user.role == "admin" or owner_id == user.id


def fmt_dt(dt) -> str:
    return dt.strftime("%Y-%m-%d %H:%M") if dt else ""


def fmt_d(d) -> str:
    return d.strftime("%Y-%m-%d") if d else ""


def get_active_recall_days(db: Session) -> int:
    """Use the administrator's saved recall rule, falling back to the deployment default."""
    setting = db.get(models.SystemSetting, RECALL_DAYS_SETTING_KEY)
    try:
        return min(365, max(1, int(setting.value))) if setting else POOL_RECALL_DAYS
    except (TypeError, ValueError):
        return POOL_RECALL_DAYS


def get_active_recall_warning_days(db: Session) -> int:
    setting = db.get(models.SystemSetting, RECALL_WARNING_DAYS_SETTING_KEY)
    try:
        return min(30, max(1, int(setting.value))) if setting else 3
    except (TypeError, ValueError):
        return 3


def customer_dict(c: models.Customer, db: Session) -> dict:
    owner = db.get(models.User, c.owner_id) if c.owner_id else None
    dept = db.get(models.Dept, c.dept_id) if c.dept_id else None
    primary = (
        db.query(models.Contact)
        .filter(models.Contact.customer_id == c.id, models.Contact.is_primary == 1)
        .first()
    )
    recall = get_customer_recall_status(c, db)
    return {
        "id": c.id,
        "customer_no": c.customer_no,
        "name": c.name,
        "type": c.type,
        "follow_status": c.follow_status,
        "source": c.source,
        "industry": c.industry,
        "legal_representative": c.legal_representative,
        "credit_code": c.credit_code,
        "area": float(c.area or 0),
        "owner_id": c.owner_id,
        "owner_name": owner.display_name if owner else "",
        "dept_id": c.dept_id,
        "dept_name": dept.name if dept else "",
        "in_pool": c.in_pool,
        "latest_follow": c.latest_follow,
        "next_follow_at": fmt_d(c.next_follow_at),
        "approval_status": c.approval_status,
        "contact": primary.name if primary else "",
        "phone": (primary.mobile or primary.phone) if primary else "",
        "create_time": fmt_dt(c.create_time),
        "recall_status": recall["status"],
        "recall_days_left": recall["days_left"],
    }


def get_customer_recall_status(c: models.Customer, db: Session) -> dict:
    """计算客户回流状态：正常 / 即将超时 / 已超时，以及剩余天数。"""
    if c.in_pool == 1:
        return {"status": "已入公海", "days_left": None}
    if c.follow_status == "成交":
        return {"status": "已成交", "days_left": None}

    recall_days = get_active_recall_days(db)
    warning_days = get_active_recall_warning_days(db)
    today = date.today()
    # 查找最新跟进记录
    latest_followup = (
        db.query(models.Followup)
        .filter(models.Followup.customer_id == c.id)
        .order_by(models.Followup.follow_time.desc())
        .first()
    )

    # 基准时间：有跟进记录取最新跟进时间，否则取创建时间
    if latest_followup and latest_followup.follow_time:
        base_date = latest_followup.follow_time.date() if isinstance(latest_followup.follow_time, datetime) else latest_followup.follow_time
    elif c.create_time:
        base_date = c.create_time.date() if isinstance(c.create_time, datetime) else c.create_time
    else:
        return {"status": "正常", "days_left": recall_days}

    days_since = (today - base_date).days
    days_left = recall_days - days_since

    if days_left <= 0:
        return {"status": "已超时", "days_left": days_left}
    elif days_left <= warning_days:
        return {"status": "即将超时", "days_left": days_left}
    else:
        return {"status": "正常", "days_left": days_left}
