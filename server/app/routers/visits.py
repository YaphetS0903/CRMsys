from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import record_action
from ..database import get_db
from ..security import apply_data_scope, get_current_user
from ..utils import can_manage, fmt_dt
from ..tencent_services import reverse_geocode

router = APIRouter(prefix="/api/crm/visits", tags=["visits"])


def visit_dict(x: models.Visit, db: Session) -> dict:
    cust = db.get(models.Customer, x.customer_id)
    owner = db.get(models.User, x.owner_id) if x.owner_id else None
    return {
        "id": x.id, "customer_id": x.customer_id,
        "customer_name": cust.name if cust else "",
        "visit_type": x.visit_type, "sign_time": fmt_dt(x.sign_time),
        "sign_address": x.sign_address, "content": x.content,
        "owner_name": owner.display_name if owner else "",
    }


@router.get("")
def list_visits(search: str = "", db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    q = db.query(models.Visit).join(models.Customer, models.Customer.id == models.Visit.customer_id)
    q = apply_data_scope(q, models.Customer, user)
    rows = q.order_by(models.Visit.sign_time.desc()).all()
    if search:
        rows = [r for r in rows if search in (r.content or "") or search in (r.sign_address or "")]
    return [visit_dict(x, db) for x in rows]


@router.post("")
def create_visit(data: schemas.VisitIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    cust = db.get(models.Customer, data.customer_id)
    if not cust:
        raise HTTPException(status_code=404, detail="客户不存在")
    if not can_manage(cust.owner_id, user, cust.dept_id):
        raise HTTPException(status_code=403, detail="你没有为该客户登记拜访的权限")
    x = models.Visit(customer_id=data.customer_id, visit_type=data.visit_type,
                     sign_time=data.sign_time or datetime.now(), sign_address=data.sign_address,
                     content=data.content, owner_id=user.id, dept_id=cust.dept_id)
    db.add(x)
    record_action(db, user, "拜访签到", "新增拜访", target=cust.name, detail=(data.sign_address or "")[:200])
    db.commit()
    db.refresh(x)
    return visit_dict(x, db)


@router.get("/reverse-geocode")
def resolve_visit_address(latitude: float, longitude: float,
                          user: models.User = Depends(get_current_user)):
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise HTTPException(status_code=400, detail="GPS 坐标不合法")
    return reverse_geocode(latitude, longitude)


@router.put("/{vid}")
def update_visit(vid: int, data: schemas.VisitIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    x = db.get(models.Visit, vid)
    if not x:
        raise HTTPException(status_code=404, detail="拜访记录不存在")
    if not can_manage(x.owner_id, user, x.dept_id):
        raise HTTPException(status_code=403, detail="无权限")
    cust = db.get(models.Customer, data.customer_id)
    if not cust:
        raise HTTPException(status_code=404, detail="客户不存在")
    if not can_manage(cust.owner_id, user, cust.dept_id):
        raise HTTPException(status_code=403, detail="你没有为该客户登记拜访的权限")
    x.customer_id = data.customer_id
    x.dept_id = cust.dept_id
    x.visit_type = data.visit_type
    x.sign_time = data.sign_time or x.sign_time
    x.sign_address = data.sign_address
    x.content = data.content
    record_action(db, user, "拜访签到", "编辑拜访", target=str(x.id))
    db.commit()
    return visit_dict(x, db)


@router.delete("/{vid}")
def delete_visit(vid: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    x = db.get(models.Visit, vid)
    if not x:
        raise HTTPException(status_code=404, detail="拜访记录不存在")
    if not can_manage(x.owner_id, user, x.dept_id):
        raise HTTPException(status_code=403, detail="无权限")
    record_action(db, user, "拜访签到", "删除拜访", target=str(x.id))
    db.delete(x)
    db.commit()
    return {"ok": True}
