from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import record_action
from ..database import get_db
from ..security import apply_data_scope, get_current_user
from ..utils import can_manage

router = APIRouter(prefix="/api/crm/contacts", tags=["contacts"])


def contact_dict(x: models.Contact, db: Session) -> dict:
    cust = db.get(models.Customer, x.customer_id)
    return {
        "id": x.id, "customer_id": x.customer_id,
        "customer_name": cust.name if cust else "",
        "name": x.name, "title": x.title, "phone": x.phone, "mobile": x.mobile,
        "email": x.email, "is_primary": x.is_primary, "owner_id": x.owner_id,
    }


def can_manage_customer(db: Session, cid: int, user: models.User) -> bool:
    cust = db.get(models.Customer, cid)
    return bool(cust and can_manage(cust.owner_id, user, cust.dept_id))


@router.get("")
def list_contacts(search: str = "", db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    q = db.query(models.Contact).join(models.Customer, models.Customer.id == models.Contact.customer_id)
    # Contact visibility follows its customer owner: managers see only their own records.
    q = apply_data_scope(q, models.Customer, user)
    rows = q.all()
    if search:
        rows = [r for r in rows if search in (r.name or "") or search in (r.mobile or "")]
    return [contact_dict(x, db) for x in rows]


@router.post("")
def create_contact(data: schemas.ContactIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    if not can_manage_customer(db, data.customer_id, user):
        raise HTTPException(status_code=403, detail="你没有维护该客户联系人的权限")
    cust = db.get(models.Customer, data.customer_id)
    if data.is_primary:
        db.query(models.Contact).filter(models.Contact.customer_id == data.customer_id).update({"is_primary": 0})
    x = models.Contact(customer_id=data.customer_id, name=data.name, title=data.title,
                       phone=data.phone, mobile=data.mobile, email=data.email,
                       is_primary=data.is_primary, owner_id=cust.owner_id, dept_id=cust.dept_id)
    db.add(x)
    record_action(db, user, "联系人", "新增联系人", target=f"{x.name} / {cust.name}")
    db.commit()
    db.refresh(x)
    return contact_dict(x, db)


@router.put("/{cid}")
def update_contact(cid: int, data: schemas.ContactIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    x = db.get(models.Contact, cid)
    if not x:
        raise HTTPException(status_code=404, detail="联系人不存在")
    if not can_manage_customer(db, x.customer_id, user):
        raise HTTPException(status_code=403, detail="无权限")
    if data.is_primary:
        db.query(models.Contact).filter(models.Contact.customer_id == x.customer_id).update({"is_primary": 0})
    for f in ["name", "title", "phone", "mobile", "email", "is_primary"]:
        setattr(x, f, getattr(data, f))
    record_action(db, user, "联系人", "编辑联系人", target=x.name)
    db.commit()
    return contact_dict(x, db)


@router.put("/{cid}/primary")
def set_primary(cid: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    x = db.get(models.Contact, cid)
    if not x:
        raise HTTPException(status_code=404, detail="联系人不存在")
    if not can_manage_customer(db, x.customer_id, user):
        raise HTTPException(status_code=403, detail="无权限")
    db.query(models.Contact).filter(models.Contact.customer_id == x.customer_id).update({"is_primary": 0})
    x.is_primary = 1
    record_action(db, user, "联系人", "设置主要联系人", target=x.name)
    db.commit()
    return {"ok": True}


@router.delete("/{cid}")
def delete_contact(cid: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    x = db.get(models.Contact, cid)
    if not x:
        raise HTTPException(status_code=404, detail="联系人不存在")
    if not can_manage_customer(db, x.customer_id, user):
        raise HTTPException(status_code=403, detail="无权限")
    record_action(db, user, "联系人", "删除联系人", target=x.name)
    db.delete(x)
    db.commit()
    return {"ok": True}
