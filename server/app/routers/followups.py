from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import record_action
from ..database import get_db
from ..security import apply_data_scope, get_current_user
from ..utils import can_manage, fmt_dt

router = APIRouter(prefix="/api/crm/followups", tags=["followups"])


def validate_follow_time(follow_time: datetime | None):
    if follow_time and follow_time.date() < date.today():
        raise HTTPException(status_code=400, detail="跟进时间不能早于今天")


def followup_dict(x: models.Followup, db: Session) -> dict:
    cust = db.get(models.Customer, x.customer_id)
    owner = db.get(models.User, x.owner_id) if x.owner_id else None
    return {
        "id": x.id, "customer_id": x.customer_id,
        "customer_name": cust.name if cust else "",
        "type": x.type, "content": x.content,
        "follow_time": fmt_dt(x.follow_time),
        "owner_name": owner.display_name if owner else "",
    }


def sync_customer_latest(db: Session, customer_id: int):
    cust = db.get(models.Customer, customer_id)
    if not cust:
        return
    latest = (db.query(models.Followup).filter(models.Followup.customer_id == customer_id)
              .order_by(models.Followup.follow_time.desc()).first())
    cust.latest_follow = (latest.content[:200] if latest and latest.content else "暂无跟进记录")
    # 回流只依据最新真实跟进时间；旧字段清空以兼容历史数据。
    cust.next_follow_at = None


@router.get("")
def list_followups(search: str = "", db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    q = db.query(models.Followup).join(models.Customer, models.Customer.id == models.Followup.customer_id)
    q = apply_data_scope(q, models.Customer, user)
    rows = q.order_by(models.Followup.follow_time.desc()).all()
    if search:
        rows = [r for r in rows if search in (r.content or "")]
    return [followup_dict(x, db) for x in rows]


@router.post("")
def create_followup(data: schemas.FollowupIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    validate_follow_time(data.follow_time)
    cust = db.get(models.Customer, data.customer_id)
    if not cust:
        raise HTTPException(status_code=404, detail="客户不存在")
    if not can_manage(cust.owner_id, user, cust.dept_id):
        raise HTTPException(status_code=403, detail="你没有为该客户添加跟进的权限")
    x = models.Followup(customer_id=data.customer_id, type=data.type, content=data.content,
                        follow_time=data.follow_time or datetime.now(), next_at=None,
                        owner_id=user.id, dept_id=cust.dept_id)
    db.add(x)
    db.flush()
    sync_customer_latest(db, data.customer_id)
    record_action(db, user, "跟进记录", "新增跟进", target=cust.name, detail=(data.content or "")[:200])
    db.commit()
    db.refresh(x)
    return followup_dict(x, db)


@router.put("/{fid}")
def update_followup(fid: int, data: schemas.FollowupIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    validate_follow_time(data.follow_time)
    x = db.get(models.Followup, fid)
    if not x:
        raise HTTPException(status_code=404, detail="跟进记录不存在")
    if not can_manage(x.owner_id, user, x.dept_id):
        raise HTTPException(status_code=403, detail="无权限")
    x.type = data.type
    x.content = data.content
    x.follow_time = data.follow_time or x.follow_time
    x.next_at = None
    sync_customer_latest(db, x.customer_id)
    record_action(db, user, "跟进记录", "编辑跟进", target=str(x.id))
    db.commit()
    return followup_dict(x, db)


@router.delete("/{fid}")
def delete_followup(fid: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    x = db.get(models.Followup, fid)
    if not x:
        raise HTTPException(status_code=404, detail="跟进记录不存在")
    if not can_manage(x.owner_id, user, x.dept_id):
        raise HTTPException(status_code=403, detail="无权限")
    cid = x.customer_id
    db.delete(x)
    db.flush()
    sync_customer_latest(db, cid)
    record_action(db, user, "跟进记录", "删除跟进", target=str(fid))
    db.commit()
    return {"ok": True}
