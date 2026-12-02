from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import record_action
from ..database import get_db
from ..security import apply_data_scope, get_current_user
from ..utils import can_manage, fmt_d, fmt_dt, next_no
from ..property_sync import queue_customer_snapshot, require_crm_finance_write, prevent_handoff_deletion, lock_customer


def amount(value):
    return Decimal(str(value or 0))

router = APIRouter(prefix="/api/crm/payments", tags=["payments"])


def refresh_plan_status(plan: models.PaymentPlan):
    plan_amt = amount(plan.plan_amount)
    paid = min(plan_amt, amount(plan.paid_amount))
    remaining = plan_amt - paid
    today = date.today()
    if remaining <= 0 and plan_amt > 0:
        plan.status, plan.overdue_days = "已回款", 0
    elif plan.plan_date and plan.plan_date < today:
        plan.status = "逾期"
        plan.overdue_days = (today - plan.plan_date).days
    elif paid > 0:
        plan.status, plan.overdue_days = "部分回款", 0
    else:
        plan.status, plan.overdue_days = "未回款", 0


def plan_dict(x: models.PaymentPlan, db: Session) -> dict:
    contract = db.get(models.Contract, x.contract_id)
    cust = db.get(models.Customer, x.customer_id)
    return {
        "id": x.id, "plan_no": x.plan_no, "contract_id": x.contract_id,
        "customer_id": x.customer_id,
        "contract_title": contract.title if contract else "",
        "customer_name": cust.name if cust else "", "phase": x.phase,
        "plan_date": fmt_d(x.plan_date), "plan_amount": float(x.plan_amount or 0),
        "paid_amount": float(x.paid_amount or 0),
        "unpaid": float(x.plan_amount or 0) - float(x.paid_amount or 0),
        "status": x.status, "overdue_days": x.overdue_days, "note": x.note,
    }


def record_dict(x: models.PaymentRecord, db: Session) -> dict:
    plan = db.get(models.PaymentPlan, x.plan_id) if x.plan_id else None
    handler = db.get(models.User, x.handler_id) if x.handler_id else None
    return {
        "id": x.id, "record_no": x.record_no, "plan_id": x.plan_id,
        "customer_id": x.customer_id, "contract_id": x.contract_id,
        "phase": plan.phase if plan else "", "amount": float(x.amount or 0),
        "received_at": fmt_d(x.received_at), "method": x.method,
        "reference": x.reference, "note": x.note,
        "handler_name": handler.display_name if handler else "",
        "create_time": fmt_dt(x.create_time),
    }


@router.get("/plans")
def list_plans(search: str = "", db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    q = db.query(models.PaymentPlan).join(models.Customer, models.Customer.id == models.PaymentPlan.customer_id)
    q = apply_data_scope(q, models.Customer, user)
    rows = q.order_by(models.PaymentPlan.plan_date).all()
    for p in rows:
        refresh_plan_status(p)
    db.commit()
    if search:
        rows = [r for r in rows if search in (r.phase or "") or search in (r.plan_no or "")]
    return [plan_dict(x, db) for x in rows]


@router.post("/plans")
def create_plan(data: schemas.PaymentPlanIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    contract = db.get(models.Contract, data.contract_id)
    if contract:
        lock_customer(db, contract.customer_id)
        db.refresh(contract, with_for_update=True)
    if not contract or contract.approval_status != "已通过":
        raise HTTPException(status_code=400, detail="只有审批通过的合同可创建回款计划")
    if not can_manage(contract.owner_id, user, contract.dept_id):
        raise HTTPException(status_code=403, detail="你没有为该合同创建回款计划的权限")
    if data.plan_amount <= 0:
        raise HTTPException(status_code=400, detail="金额不合法")
    existing = sum(amount(p.plan_amount) for p in
                   db.query(models.PaymentPlan).filter(models.PaymentPlan.contract_id == data.contract_id).all())
    if existing + data.plan_amount > amount(contract.amount):
        raise HTTPException(status_code=400, detail="各期计划合计不能超过合同总金额")
    x = models.PaymentPlan(
        plan_no=next_no(db, models.PaymentPlan, models.PaymentPlan.plan_no, "HK"),
        contract_id=data.contract_id, customer_id=contract.customer_id, phase=data.phase,
        plan_date=data.plan_date, plan_amount=data.plan_amount, paid_amount=0,
        note=data.note, owner_id=contract.owner_id, dept_id=contract.dept_id)
    refresh_plan_status(x)
    db.add(x)
    record_action(db, user, "回款", "新增回款计划", target=f"{x.phase} / {contract.title}")
    queue_customer_snapshot(db, x.customer_id)
    db.commit()
    db.refresh(x)
    return plan_dict(x, db)


@router.put("/plans/{pid}")
def update_plan(pid: int, data: schemas.PaymentPlanIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    x = db.get(models.PaymentPlan, pid)
    if not x:
        raise HTTPException(status_code=404, detail="回款计划不存在")
    lock_customer(db, x.customer_id)
    db.refresh(x, with_for_update=True)
    if not can_manage(x.owner_id, user, x.dept_id):
        raise HTTPException(status_code=403, detail="无权限")
    if data.plan_amount <= 0 or amount(x.paid_amount) > data.plan_amount:
        raise HTTPException(status_code=400, detail="计划金额不能小于已到账金额")
    contract = db.query(models.Contract).filter_by(id=x.contract_id).with_for_update().first()
    other_total = sum(
        amount(p.plan_amount)
        for p in db.query(models.PaymentPlan).filter(
            models.PaymentPlan.contract_id == x.contract_id,
            models.PaymentPlan.id != x.id,
        ).all()
    )
    if contract and other_total + data.plan_amount > amount(contract.amount):
        raise HTTPException(status_code=400, detail="各期计划合计不能超过合同总金额")
    x.phase = data.phase
    x.plan_date = data.plan_date
    x.plan_amount = data.plan_amount
    x.note = data.note
    refresh_plan_status(x)
    record_action(db, user, "回款", "编辑回款计划", target=x.plan_no or str(x.id))
    queue_customer_snapshot(db, x.customer_id)
    db.commit()
    return plan_dict(x, db)


@router.delete("/plans/{pid}")
def delete_plan(pid: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    x = db.get(models.PaymentPlan, pid)
    if not x:
        raise HTTPException(status_code=404, detail="回款计划不存在")
    if not can_manage(x.owner_id, user, x.dept_id):
        raise HTTPException(status_code=403, detail="无权限")
    require_crm_finance_write()
    prevent_handoff_deletion(db, x.customer_id)
    has_records = db.query(models.PaymentRecord).filter(models.PaymentRecord.plan_id == pid).count() > 0
    if has_records and user.role != "admin":
        raise HTTPException(status_code=403, detail="已有到账记录的计划只能由系统管理员删除")
    record_action(db, user, "回款", "删除回款计划", target=x.plan_no or str(x.id))
    db.query(models.PaymentRecord).filter(models.PaymentRecord.plan_id == pid).delete()
    db.delete(x)
    db.commit()
    return {"ok": True}


@router.get("/records")
def list_records(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    q = db.query(models.PaymentRecord).join(models.Customer, models.Customer.id == models.PaymentRecord.customer_id)
    q = apply_data_scope(q, models.Customer, user)
    rows = q.order_by(models.PaymentRecord.id.desc()).all()
    return [record_dict(x, db) for x in rows]


@router.post("/records")
def create_record(data: schemas.PaymentRecordIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    require_crm_finance_write()
    plan = db.get(models.PaymentPlan, data.plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="回款计划不存在")
    lock_customer(db, plan.customer_id)
    db.refresh(plan, with_for_update=True)
    if not can_manage(plan.owner_id, user, plan.dept_id):
        raise HTTPException(status_code=403, detail="你没有登记该合同回款的权限")
    if data.amount <= 0:
        raise HTTPException(status_code=400, detail="到账金额必须大于 0")
    remaining = amount(plan.plan_amount) - amount(plan.paid_amount)
    if data.amount > remaining:
        raise HTTPException(status_code=400, detail=f"到账金额不能超过剩余待收金额 {remaining:.2f} 元")
    rec = models.PaymentRecord(
        record_no=next_no(db, models.PaymentRecord, models.PaymentRecord.record_no, "SK"),
        plan_id=plan.id, contract_id=plan.contract_id, customer_id=plan.customer_id,
        amount=data.amount, received_at=data.received_at or date.today(),
        method=data.method, reference=data.reference, note=data.note, handler_id=user.id)
    db.add(rec)
    plan.paid_amount = amount(plan.paid_amount) + data.amount
    refresh_plan_status(plan)
    record_action(db, user, "回款", "登记到账", target=rec.record_no, detail=f"到账 {data.amount:.2f} 元")
    queue_customer_snapshot(db, plan.customer_id)
    db.commit()
    db.refresh(rec)
    return record_dict(rec, db)


@router.delete("/records/{rid}")
def delete_record(rid: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    require_crm_finance_write()
    x = db.get(models.PaymentRecord, rid)
    if not x:
        raise HTTPException(status_code=404, detail="到账记录不存在")
    lock_customer(db, x.customer_id)
    db.refresh(x, with_for_update=True)
    plan = db.get(models.PaymentPlan, x.plan_id) if x.plan_id else None
    if plan and not can_manage(plan.owner_id, user, plan.dept_id):
        raise HTTPException(status_code=403, detail="无权限")
    if not plan and user.role != "admin":
        raise HTTPException(status_code=403, detail="无权限")
    if plan:
        db.refresh(plan, with_for_update=True)
        plan.paid_amount = max(Decimal("0"), amount(plan.paid_amount) - amount(x.amount))
        refresh_plan_status(plan)
    record_action(db, user, "回款", "删除到账记录", target=x.record_no or str(x.id))
    db.delete(x)
    queue_customer_snapshot(db, x.customer_id)
    db.commit()
    return {"ok": True}
