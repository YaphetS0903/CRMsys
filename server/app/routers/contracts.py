from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import PurePosixPath
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import record_action
from ..database import get_db
from ..security import apply_data_scope, get_current_user
from ..utils import next_no
from ..property_sync import queue_customer_snapshot, prevent_handoff_deletion, lock_customer

router = APIRouter(prefix="/api/crm/contracts", tags=["contracts"])
PAYMENT_TEMPLATES = {
    "50_50": [("首付款", Decimal("0.50"), "start"), ("尾款", Decimal("0.50"), "end")],
    "30_70": [("首付款", Decimal("0.30"), "start"), ("尾款", Decimal("0.70"), "end")],
    "100": [("全款", Decimal("1.00"), "start")],
    "manual": [],
}
MAX_ATTACHMENT_SIZE = 10 * 1024 * 1024
ATTACHMENT_EXTENSIONS = {'.pdf', '.doc', '.docx', '.xls', '.xlsx', '.jpg', '.jpeg', '.png', '.zip'}


def attachment_dict(attachment: models.ContractAttachment) -> dict:
    return {"id": attachment.id, "filename": attachment.filename, "size": attachment.size,
            "create_time": str(attachment.create_time or "")}


def get_managed_contract(cid: int, db: Session, user: models.User) -> models.Contract:
    contract = db.get(models.Contract, cid)
    if not contract:
        raise HTTPException(status_code=404, detail="合同不存在")
    if not can_manage(contract, user):
        raise HTTPException(status_code=403, detail="你没有操作该合同附件的权限")
    return contract


def contract_dict(x: models.Contract, db: Session) -> dict:
    cust = db.get(models.Customer, x.customer_id)
    owner = db.get(models.User, x.owner_id) if x.owner_id else None
    return {
        "id": x.id, "contract_no": x.contract_no, "customer_id": x.customer_id,
        "customer_name": cust.name if cust else "", "title": x.title,
        "amount": float(x.amount or 0),
        "start_date": str(x.start_date or ""), "end_date": str(x.end_date or ""),
        "status": x.status, "approval_status": x.approval_status,
        "owner_id": x.owner_id, "owner_name": owner.display_name if owner else "",
        "latest": x.latest, "rejection_reason": x.rejection_reason,
        "payment_template": x.payment_template or "50_50",
        "attachments": [attachment_dict(a) for a in db.query(models.ContractAttachment)
                        .filter(models.ContractAttachment.contract_id == x.id)
                        .order_by(models.ContractAttachment.id).all()],
    }


def can_manage(x: models.Contract, user: models.User) -> bool:
    return user.role == "admin" or x.owner_id == user.id


def validate_contract_input(data: schemas.ContractIn):
    missing = []
    if not data.customer_id:
        missing.append("客户")
    if not data.title.strip():
        missing.append("合同标题")
    if not data.status:
        missing.append("合同状态")
    if not data.start_date:
        missing.append("开始日期")
    if missing:
        raise HTTPException(status_code=400, detail="请填写：" + "、".join(missing))


def create_payment_plans(db: Session, contract: models.Contract) -> int:
    if db.query(models.PaymentPlan).filter(models.PaymentPlan.contract_id == contract.id).count():
        return 0
    template = PAYMENT_TEMPLATES.get(contract.payment_template or "50_50", [])
    total = Decimal(str(contract.amount or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if total <= 0 or not template:
        return 0
    allocated = Decimal("0.00")
    for index, (phase, ratio, date_kind) in enumerate(template):
        amount = total - allocated if index == len(template) - 1 else (
            total * ratio
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        allocated += amount
        plan_date = contract.end_date if date_kind == "end" else contract.start_date
        plan = models.PaymentPlan(
            plan_no=next_no(db, models.PaymentPlan, models.PaymentPlan.plan_no, "HK"),
            contract_id=contract.id,
            customer_id=contract.customer_id,
            phase=phase,
            plan_date=plan_date or date.today(),
            plan_amount=amount,
            paid_amount=0,
            status="未回款",
            overdue_days=0,
            note=f"合同自动通过后按模板 {contract.payment_template} 自动生成",
            owner_id=contract.owner_id,
            dept_id=contract.dept_id,
        )
        db.add(plan)
    return len(template)


@router.get("/customer-options")
def contract_customer_options(search: str = "", limit: int = Query(50, ge=1, le=200),
                              db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    q = apply_data_scope(db.query(models.Customer), models.Customer, user).filter(models.Customer.in_pool == 0)
    if search.strip():
        q = q.filter(models.Customer.name.contains(search.strip(), autoescape=True))
    return [{"id": c.id, "name": c.name, "follow_status": c.follow_status}
            for c in q.order_by(models.Customer.id.desc()).limit(limit).all()]


@router.post("/{cid}/attachments")
async def upload_attachment(cid: int, file: UploadFile = File(...), db: Session = Depends(get_db),
                            user: models.User = Depends(get_current_user)):
    try:
        contract = get_managed_contract(cid, db, user)
        filename = PurePosixPath((file.filename or '').replace('\\', '/')).name
        filename = ''.join(char for char in filename if ord(char) >= 32 and ord(char) != 127)
        if not filename or len(filename) > 255 or PurePosixPath(filename).suffix.lower() not in ATTACHMENT_EXTENSIONS:
            raise HTTPException(status_code=400, detail="附件仅支持 PDF、Word、Excel、图片和 ZIP 文件，文件名不能超过255个字符")
        content = await file.read(MAX_ATTACHMENT_SIZE + 1)
        if not content:
            raise HTTPException(status_code=400, detail="不能上传空文件")
        if len(content) > MAX_ATTACHMENT_SIZE:
            raise HTTPException(status_code=400, detail="单个附件不能超过10MB")
        attachment = models.ContractAttachment(contract_id=cid, filename=filename, size=len(content),
                                               content=content, uploaded_by=user.id)
        db.add(attachment)
        record_action(db, user, "合同", "上传合同附件", target=f"{contract.title}（{contract.contract_no}）", detail=filename)
        db.commit()
        db.refresh(attachment)
        return attachment_dict(attachment)
    finally:
        await file.close()


@router.get("/{cid}/attachments/{aid}")
def download_attachment(cid: int, aid: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    contract = get_managed_contract(cid, db, user)
    attachment = db.query(models.ContractAttachment).filter_by(id=aid, contract_id=cid).first()
    if not attachment:
        raise HTTPException(status_code=404, detail="合同附件不存在")
    content = attachment.content
    record_action(db, user, "合同", "下载合同附件", target=f"{contract.title}（{contract.contract_no}）", detail=attachment.filename)
    db.commit()
    return Response(content=content, media_type="application/octet-stream", headers={
        "Content-Disposition": "attachment; filename*=UTF-8''" + quote(attachment.filename, safe=''),
        "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
    })


@router.delete("/{cid}/attachments/{aid}")
def delete_attachment(cid: int, aid: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    contract = get_managed_contract(cid, db, user)
    attachment = db.query(models.ContractAttachment).filter_by(id=aid, contract_id=cid).first()
    if not attachment:
        raise HTTPException(status_code=404, detail="合同附件不存在")
    record_action(db, user, "合同", "删除合同附件", target=f"{contract.title}（{contract.contract_no}）", detail=attachment.filename)
    db.delete(attachment)
    db.commit()
    return {"ok": True}


@router.get("")
def list_contracts(search: str = "", approval: str = "", db: Session = Depends(get_db),
                   user: models.User = Depends(get_current_user)):
    # 合同权限以合同负责人为准，不能借由客户历史归属看到他人的合同。
    q = apply_data_scope(db.query(models.Contract), models.Contract, user)
    if approval:
        q = q.filter(models.Contract.approval_status == approval)
    rows = q.order_by(models.Contract.id.desc()).all()
    if search:
        rows = [r for r in rows if search in (r.title or "") or search in (r.contract_no or "")]
    return [contract_dict(x, db) for x in rows]


@router.post("")
def create_contract(data: schemas.ContractIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    validate_contract_input(data)
    cust = db.get(models.Customer, data.customer_id)
    if not cust:
        raise HTTPException(status_code=404, detail="客户不存在")
    lock_customer(db, cust.id)
    db.refresh(cust)
    if not (user.role == "admin" or cust.owner_id == user.id):
        raise HTTPException(status_code=403, detail="你没有为该客户创建合同的权限")
    if cust.in_pool == 1:
        raise HTTPException(status_code=400, detail="公海客户需先领取或分配后再创建合同")
    if data.start_date and data.end_date and data.end_date < data.start_date:
        raise HTTPException(status_code=400, detail="合同结束日期不能早于开始日期")
    if data.payment_template not in PAYMENT_TEMPLATES:
        raise HTTPException(status_code=400, detail="回款模板不合法")
    x = models.Contract(
        contract_no=next_no(db, models.Contract, models.Contract.contract_no, "HT"),
        customer_id=data.customer_id, title=data.title, amount=data.amount,
        start_date=data.start_date, end_date=data.end_date, status=data.status,
        approval_status="已通过", owner_id=cust.owner_id, dept_id=cust.dept_id,
        latest=data.latest, payment_template=data.payment_template)
    db.add(x)
    db.flush()
    created = create_payment_plans(db, x)
    x.latest = f"合同已自动通过，生成 {created} 期回款计划" if created else (data.latest or "合同已自动通过")
    record_action(db, user, "合同", "创建合同并自动通过", target=f"{x.title}（{x.contract_no}）", detail=f"客户：{cust.name}")
    queue_customer_snapshot(db, cust.id)
    db.commit()
    db.refresh(x)
    result = contract_dict(x, db)
    result["payment_plans_created"] = created
    return result


@router.put("/{cid}")
def update_contract(cid: int, data: schemas.ContractIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    validate_contract_input(data)
    x = db.get(models.Contract, cid)
    if not x:
        raise HTTPException(status_code=404, detail="合同不存在")
    lock_customer(db, x.customer_id)
    db.refresh(x)
    if not can_manage(x, user):
        raise HTTPException(status_code=403, detail="无权限")
    if x.approval_status == "待审批" and user.role != "admin":
        raise HTTPException(status_code=400, detail="待审批合同不能修改，请等待管理员处理")
    locked = x.approval_status == "已通过"
    if not locked:
        x.title = data.title
        x.amount = data.amount
        x.start_date = data.start_date
        x.end_date = data.end_date
        if data.payment_template not in PAYMENT_TEMPLATES:
            raise HTTPException(status_code=400, detail="回款模板不合法")
        x.payment_template = data.payment_template
    x.status = data.status
    x.latest = data.latest
    record_action(db, user, "合同", "编辑合同", target=f"{x.title}（{x.contract_no}）")
    queue_customer_snapshot(db, x.customer_id)
    db.commit()
    return contract_dict(x, db)


@router.delete("/{cid}")
def delete_contract(cid: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    x = db.get(models.Contract, cid)
    if not x:
        raise HTTPException(status_code=404, detail="合同不存在")
    if not can_manage(x, user):
        raise HTTPException(status_code=403, detail="你没有删除该合同的权限")
    prevent_handoff_deletion(db, x.customer_id)
    if user.role != "admin" and x.approval_status not in ("草稿", "已驳回"):
        raise HTTPException(status_code=403, detail="只有草稿或已驳回的合同可以删除")
    record_action(db, user, "合同", "删除合同", target=f"{x.title}（{x.contract_no}）",
                  detail="同时删除该合同的回款计划和到账记录")
    db.query(models.PaymentRecord).filter(models.PaymentRecord.contract_id == cid).delete()
    db.query(models.PaymentPlan).filter(models.PaymentPlan.contract_id == cid).delete()
    db.query(models.ContractAttachment).filter(models.ContractAttachment.contract_id == cid).delete()
    db.delete(x)
    db.commit()
    return {"ok": True}


@router.post("/{cid}/submit")
def submit_contract(cid: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    x = db.get(models.Contract, cid)
    if not x:
        raise HTTPException(status_code=404, detail="合同不存在")
    lock_customer(db, x.customer_id)
    db.refresh(x)
    if not can_manage(x, user) or x.approval_status == "已通过":
        raise HTTPException(status_code=400, detail="该合同已经自动通过，无需再次处理")
    x.approval_status = "已通过"
    x.rejection_reason = ""
    created = create_payment_plans(db, x)
    x.latest = f"合同已自动通过，生成 {created} 期回款计划" if created else "合同已自动通过"
    record_action(db, user, "合同", "合同自动通过", target=f"{x.title}（{x.contract_no}）")
    queue_customer_snapshot(db, x.customer_id)
    db.commit()
    result = contract_dict(x, db)
    result["payment_plans_created"] = created
    return result


@router.post("/{cid}/approve")
def approve_contract(cid: int, user: models.User = Depends(get_current_user)):
    raise HTTPException(status_code=410, detail="合同已改为自动通过，不需要人工审批")


@router.post("/{cid}/reject")
def reject_contract(cid: int, data: schemas.RejectIn, user: models.User = Depends(get_current_user)):
    raise HTTPException(status_code=410, detail="合同已改为自动通过，不支持人工驳回")
