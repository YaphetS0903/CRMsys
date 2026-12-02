import io
import re
from datetime import date, datetime, timedelta

import openpyxl
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import record_action
from ..config import POOL_RECALL_DAYS
from ..database import get_db
from ..mailer import send_recall_warning
from ..security import apply_data_scope, get_current_user, require_admin
from ..tencent_services import business_card_ocr
from ..utils import can_manage, can_view, customer_dict, next_no
from ..property_sync import queue_customer_snapshot, prevent_handoff_deletion, lock_customer

router = APIRouter(prefix="/api/crm/customers", tags=["customers"])
RECALL_DAYS_SETTING_KEY = "pool_recall_days"
RECALL_EMAIL_ENABLED_SETTING_KEY = "pool_recall_email_enabled"
RECALL_EMAIL_RECIPIENTS_SETTING_KEY = "pool_recall_email_recipients"
RECALL_EMAIL_REMINDER_DAYS_SETTING_KEY = "pool_recall_email_reminder_days"


def get_customer_or_404(db: Session, cid: int) -> models.Customer:
    c = db.get(models.Customer, cid)
    if not c:
        raise HTTPException(status_code=404, detail="客户不存在")
    return c


def upsert_primary_contact(db: Session, customer: models.Customer, data: schemas.PrimaryContactIn | None):
    if not data:
        return
    values = data.model_dump()
    if not any(values.values()):
        return
    contact = (
        db.query(models.Contact)
        .filter(models.Contact.customer_id == customer.id, models.Contact.is_primary == 1)
        .first()
    )
    if not contact:
        contact = models.Contact(
            customer_id=customer.id,
            is_primary=1,
            owner_id=customer.owner_id,
            dept_id=customer.dept_id,
            name=data.name or "未命名联系人",
        )
        db.add(contact)
    for field in ["name", "title", "phone", "mobile", "email"]:
        value = getattr(data, field)
        if value is not None:
            setattr(contact, field, value or ("未命名联系人" if field == "name" else None))


def validate_customer_input(data: schemas.CustomerIn):
    missing = []
    if not data.name.strip():
        missing.append("客户名称")
    contact = data.primary_contact
    if not contact or not (contact.name or "").strip():
        missing.append("主要联系人")
    if not contact or not (contact.mobile or "").strip():
        missing.append("手机号")
    if missing:
        raise HTTPException(status_code=400, detail="请填写：" + "、".join(missing))
    mobile = (contact.mobile or "").strip()
    if len(mobile) != 11 or not mobile.isdigit() or mobile[0] != "1" or mobile[1] not in "3456789":
        raise HTTPException(status_code=400, detail="主要联系人手机号必须为 11 位中国大陆手机号")
    if data.credit_code:
        data.credit_code = data.credit_code.strip().upper()
        if not re.fullmatch(r"[0-9A-Z]{18}", data.credit_code):
            raise HTTPException(status_code=400, detail="统一社会信用代码应为 18 位数字或大写字母")
    if data.legal_representative:
        data.legal_representative = data.legal_representative.strip()


def normalized_customer_name(name: str | None) -> str:
    """Normalize a company name for duplicate checks without changing the saved value."""
    return "".join((name or "").split()).lower()


def find_same_name_customers(db: Session, name: str | None, exclude_id: int | None = None):
    normalized = normalized_customer_name(name)
    if not normalized:
        return []
    # 成交客户是独立的客户资产，不阻止再次录入新的招商机会。
    q = db.query(models.Customer).filter(models.Customer.follow_status != "成交")
    if exclude_id is not None:
        q = q.filter(models.Customer.id != exclude_id)
    return [customer for customer in q.all() if normalized_customer_name(customer.name) == normalized]


@router.get("")
def list_customers(pool: int = 0, search: str = "", page: int = 1, size: int = 20,
                   db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    q = db.query(models.Customer).filter(models.Customer.in_pool == pool)
    if pool == 0:
        q = apply_data_scope(q, models.Customer, user)
        q = q.filter(models.Customer.follow_status != "成交")
    if search:
        like = f"%{search}%"
        q = q.filter(or_(models.Customer.name.like(like), models.Customer.industry.like(like)))
    total = q.count()
    rows = q.order_by(models.Customer.id.desc()).offset((page - 1) * size).limit(size).all()
    return {"total": total, "list": [customer_dict(c, db) for c in rows]}


@router.get("/won")
def list_won_customers(
    search: str = "",
    page: int = 1,
    size: int = 20,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    """Completed customers are kept separately from active opportunities and the public pool."""
    q = db.query(models.Customer).filter(
        models.Customer.in_pool == 0,
        models.Customer.follow_status == "成交",
    )
    q = apply_data_scope(q, models.Customer, user)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(models.Customer.name.like(like), models.Customer.industry.like(like)))
    total = q.count()
    rows = q.order_by(models.Customer.id.desc()).offset((page - 1) * size).limit(size).all()
    return {"total": total, "list": [customer_dict(c, db) for c in rows]}


@router.get("/name-check")
def customer_name_check(
    name: str = "",
    exclude_id: int | None = None,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    # Do not disclose another manager's customer details; only report whether it exists.
    matches = find_same_name_customers(db, name, exclude_id)
    return {"exists": bool(matches), "count": len(matches)}


@router.get("/dup-check")
def dup_check(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    rows = apply_data_scope(db.query(models.Customer), models.Customer, user).all()
    groups = []
    by_name = {}
    for c in rows:
        key = (c.name or "").strip().lower().replace(" ", "")
        by_name.setdefault(key, []).append(c)
    for arr in by_name.values():
        if len(arr) > 1:
            groups.append({"field": "客户名称", "value": arr[0].name,
                           "items": [{"id": x.id, "name": x.name} for x in arr]})
    return {"groups": groups, "count": len(groups)}


@router.get("/recall-setting")
def get_recall_setting(
    db: Session = Depends(get_db),
    admin: models.User = Depends(require_admin),
):
    return {"days": get_pool_recall_days(db)}


@router.put("/recall-setting")
def update_recall_setting(
    data: schemas.RecallSettingIn,
    db: Session = Depends(get_db),
    admin: models.User = Depends(require_admin),
):
    setting = db.get(models.SystemSetting, RECALL_DAYS_SETTING_KEY)
    if not setting:
        setting = models.SystemSetting(key=RECALL_DAYS_SETTING_KEY, value=str(data.days))
        db.add(setting)
    else:
        setting.value = str(data.days)
    record_action(db, admin, "系统设置", "设置客户自动回流天数", detail=f"{data.days} 天")
    db.commit()
    return {"days": data.days, "message": f"自动回流时间已设置为 {data.days} 天"}


def get_recall_email_setting_value(db: Session) -> dict:
    enabled = db.get(models.SystemSetting, RECALL_EMAIL_ENABLED_SETTING_KEY)
    recipients = db.get(models.SystemSetting, RECALL_EMAIL_RECIPIENTS_SETTING_KEY)
    reminder_days = db.get(models.SystemSetting, RECALL_EMAIL_REMINDER_DAYS_SETTING_KEY)
    try:
        days = min(30, max(1, int(reminder_days.value))) if reminder_days else 3
    except (TypeError, ValueError):
        days = 3
    return {
        "enabled": (enabled.value.lower() == "true") if enabled else False,
        "recipients": recipients.value if recipients else "",
        "reminder_days": days,
    }


@router.get("/recall-email-setting")
def get_recall_email_setting(
    db: Session = Depends(get_db),
    admin: models.User = Depends(require_admin),
):
    return get_recall_email_setting_value(db)


@router.put("/recall-email-setting")
def update_recall_email_setting(
    data: schemas.RecallEmailSettingIn,
    db: Session = Depends(get_db),
    admin: models.User = Depends(require_admin),
):
    recipients = ",".join(part.strip() for part in data.recipients.replace(";", ",").split(",") if part.strip())
    for key, value in {
        RECALL_EMAIL_ENABLED_SETTING_KEY: "true" if data.enabled else "false",
        RECALL_EMAIL_RECIPIENTS_SETTING_KEY: recipients,
        RECALL_EMAIL_REMINDER_DAYS_SETTING_KEY: str(data.reminder_days),
    }.items():
        setting = db.get(models.SystemSetting, key)
        if setting:
            setting.value = value
        else:
            db.add(models.SystemSetting(key=key, value=value))
    record_action(db, admin, "系统设置", "设置回流预警邮件", detail=f"{'开启' if data.enabled else '关闭'}；提前 {data.reminder_days} 天提醒；抄送邮箱：{recipients or '未设置'}")
    db.commit()
    return {"enabled": data.enabled, "recipients": recipients, "reminder_days": data.reminder_days, "message": "回流预警邮件设置已保存"}


@router.get("/export")
def export_customers(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    q = apply_data_scope(
        db.query(models.Customer).filter(models.Customer.in_pool == 0, models.Customer.follow_status != "成交"),
        models.Customer,
        user,
    )
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "客户"
    ws.append(["客户编号", "客户名称", "客户类型", "跟进状态", "客户来源", "所属行业", "面积", "负责人", "所属部门", "创建时间"])
    for c in q.all():
        d = customer_dict(c, db)
        ws.append([d["customer_no"], d["name"], d["type"], d["follow_status"], d["source"], d["industry"], d["area"], d["owner_name"], d["dept_name"], d["create_time"]])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": "attachment; filename=customers.xlsx"})


@router.post("/import")
def import_customers(file: UploadFile = File(...), db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    try:
        wb = openpyxl.load_workbook(io.BytesIO(file.file.read()))
    except Exception:
        raise HTTPException(status_code=400, detail="文件解析失败，请上传 xlsx")
    ws = wb.active
    added, skipped = 0, 0
    for idx, row in enumerate(ws.iter_rows(values_only=True)):
        if idx == 0 or not row or not row[0]:
            continue
        name = str(row[0]).strip()
        ctype = str(row[1]).strip() if len(row) > 1 and row[1] else "B"
        status = str(row[2]).strip() if len(row) > 2 and row[2] else "初访"
        source = str(row[3]).strip() if len(row) > 3 and row[3] else None
        industry = str(row[4]).strip() if len(row) > 4 and row[4] else None
        area = row[5] if len(row) > 5 and row[5] else 0
        contact_name = str(row[6]).strip() if len(row) > 6 and row[6] else ""
        mobile = str(row[7]).strip() if len(row) > 7 and row[7] else ""
        dup = db.query(models.Customer).filter(
            models.Customer.name == name,
            models.Customer.follow_status != "成交",
        ).first()
        if not dup and mobile:
            dup = (db.query(models.Customer).join(models.Contact, models.Contact.customer_id == models.Customer.id)
                   .filter(models.Contact.mobile == mobile).first())
        if dup:
            skipped += 1
            continue
        c = models.Customer(
            customer_no=next_no(db, models.Customer, models.Customer.customer_no, "C"),
            name=name, type=ctype, follow_status=status, source=source, industry=industry,
            area=area or 0, owner_id=user.id, dept_id=user.dept_id, in_pool=0, approval_status="已通过")
        db.add(c)
        db.flush()
        if contact_name or mobile:
            db.add(models.Contact(customer_id=c.id, name=contact_name, mobile=mobile, phone=mobile,
                                  is_primary=1, owner_id=user.id, dept_id=user.dept_id))
        added += 1
    db.commit()
    return {"added": added, "skipped": skipped}


@router.get("/import-template")
def import_template():
    """下载 xlsx 导入模板，列顺序与 /import 解析一致。"""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "客户导入模板"
    ws.append(["客户名称", "客户类型", "跟进状态", "客户来源", "所属行业", "面积", "联系人", "手机号"])
    ws.append(["示例科技有限公司", "A", "初访", "展会获客", "汽车内饰", 500, "张三", "13800000000"])
    for col in range(1, 9):
        ws.column_dimensions[openpyxl.utils.get_column_letter(col)].width = 16
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=customer_import_template.xlsx"})


@router.post("/business-card-ocr")
def recognize_business_card(file: UploadFile = File(...), user: models.User = Depends(get_current_user)):
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(status_code=400, detail="请上传名片照片")
    image = file.file.read(8 * 1024 * 1024 + 1)
    if not image:
        raise HTTPException(status_code=400, detail="照片内容为空")
    if len(image) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="名片照片不能超过 8MB")
    try:
        return business_card_ocr(image)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/{cid}")
def customer_detail(cid: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    c = get_customer_or_404(db, cid)
    if not can_view(c.owner_id, c.dept_id, user):
        raise HTTPException(status_code=403, detail="你没有查看该客户的权限")
    data = customer_dict(c, db)
    data["contacts"] = [{"id": x.id, "name": x.name, "title": x.title, "mobile": x.mobile, "phone": x.phone,
                         "email": x.email, "is_primary": x.is_primary}
                        for x in db.query(models.Contact).filter(models.Contact.customer_id == cid).all()]
    data["contracts"] = [{"id": x.id, "contract_no": x.contract_no, "title": x.title, "amount": float(x.amount or 0),
                          "approval_status": x.approval_status, "status": x.status}
                         for x in db.query(models.Contract).filter(models.Contract.customer_id == cid).all()]
    data["payments"] = [{"id": x.id, "phase": x.phase, "plan_amount": float(x.plan_amount or 0),
                         "paid_amount": float(x.paid_amount or 0), "status": x.status}
                        for x in db.query(models.PaymentPlan).filter(models.PaymentPlan.customer_id == cid).all()]
    data["followups"] = [{"id": x.id, "type": x.type, "content": x.content, "follow_time": str(x.follow_time or "")}
                         for x in db.query(models.Followup).filter(models.Followup.customer_id == cid)
                         .order_by(models.Followup.id.desc()).all()]
    return data


@router.post("")
def create_customer(data: schemas.CustomerIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    validate_customer_input(data)
    if data.follow_status != "成交" and find_same_name_customers(db, data.name):
        raise HTTPException(status_code=409, detail="客户名称已存在，请勿重复新增")
    c = models.Customer(
        customer_no=next_no(db, models.Customer, models.Customer.customer_no, "C"),
        name=data.name, type=data.type, follow_status=data.follow_status, source=data.source,
        industry=data.industry, legal_representative=data.legal_representative,
        credit_code=data.credit_code, area=data.area, owner_id=user.id, dept_id=user.dept_id,
        next_follow_at=None, latest_follow=data.latest_follow or "新客户已创建",
        in_pool=0, approval_status="已通过")
    db.add(c)
    db.flush()
    upsert_primary_contact(db, c, data.primary_contact)
    record_action(db, user, "客户", "新增客户", target=f"{c.name}（{c.customer_no}）")
    queue_customer_snapshot(db, c.id)
    db.commit()
    db.refresh(c)
    return customer_dict(c, db)


@router.put("/{cid}")
def update_customer(cid: int, data: schemas.CustomerIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    validate_customer_input(data)
    c = get_customer_or_404(db, cid)
    lock_customer(db, cid)
    db.refresh(c)
    if not can_manage(c.owner_id, user, c.dept_id):
        raise HTTPException(status_code=403, detail="你没有编辑该客户的权限")
    if data.follow_status != "成交" and find_same_name_customers(db, data.name, exclude_id=cid):
        raise HTTPException(status_code=409, detail="客户名称已存在，请勿重复保存")
    for f in ["name", "type", "follow_status", "source", "industry", "legal_representative", "credit_code", "area", "latest_follow"]:
        setattr(c, f, getattr(data, f))
    c.next_follow_at = None
    upsert_primary_contact(db, c, data.primary_contact)
    record_action(db, user, "客户", "编辑客户", target=f"{c.name}（{c.customer_no}）")
    queue_customer_snapshot(db, c.id)
    db.commit()
    return customer_dict(c, db)


@router.post("/{cid}/assign")
def assign_customer(
    cid: int,
    data: schemas.AssignCustomerIn,
    db: Session = Depends(get_db),
    admin: models.User = Depends(require_admin),
):
    """管理员可直接重新分配任意客户（含非公海客户）。"""
    customer = get_customer_or_404(db, cid)
    lock_customer(db, cid)
    db.refresh(customer)
    assignee = db.get(models.User, data.user_id)
    if not assignee or assignee.status != 1:
        raise HTTPException(status_code=400, detail="请选择启用中的接收人员")
    customer.owner_id = assignee.id
    customer.dept_id = assignee.dept_id
    customer.in_pool = 0
    customer.latest_follow = f"系统管理员已分配给 {assignee.display_name}"
    ownership = {"owner_id": assignee.id, "dept_id": assignee.dept_id}
    db.query(models.Contact).filter(models.Contact.customer_id == cid).update(ownership)
    db.query(models.Contract).filter(models.Contract.customer_id == cid).update(ownership)
    db.query(models.PaymentPlan).filter(models.PaymentPlan.customer_id == cid).update(ownership)
    record_action(db, admin, "客户", "重新分配客户", target=customer.name, detail=f"分配给 {assignee.display_name}")
    queue_customer_snapshot(db, cid)
    db.commit()
    db.refresh(customer)
    return customer_dict(customer, db)


@router.delete("/{cid}")
def delete_customer(cid: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    c = get_customer_or_404(db, cid)
    if (c.in_pool == 1 or c.follow_status == "成交") and user.role != "admin":
        raise HTTPException(status_code=403, detail="只有系统管理员可以删除成交客户或公海客户")
    if not can_manage(c.owner_id, user, c.dept_id):
        raise HTTPException(status_code=403, detail="你没有删除该客户的权限")
    prevent_handoff_deletion(db, cid)
    record_action(db, user, "客户", "删除客户", target=f"{c.name}（{c.customer_no}）",
                  detail="同时删除该客户的联系人、跟进、拜访、合同、回款计划、到账记录和回流预警记录")
    db.query(models.Contact).filter(models.Contact.customer_id == cid).delete()
    db.query(models.Followup).filter(models.Followup.customer_id == cid).delete()
    db.query(models.Visit).filter(models.Visit.customer_id == cid).delete()
    db.query(models.PaymentRecord).filter(models.PaymentRecord.customer_id == cid).delete()
    db.query(models.PaymentPlan).filter(models.PaymentPlan.customer_id == cid).delete()
    contract_ids = db.query(models.Contract.id).filter(models.Contract.customer_id == cid)
    db.query(models.ContractAttachment).filter(models.ContractAttachment.contract_id.in_(contract_ids)).delete(synchronize_session=False)
    db.query(models.Contract).filter(models.Contract.customer_id == cid).delete()
    db.query(models.RecallWarningLog).filter(models.RecallWarningLog.customer_id == cid).delete()
    db.delete(c)
    db.commit()
    return {"ok": True}


@router.post("/{cid}/to-pool")
def to_pool(cid: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    c = get_customer_or_404(db, cid)
    if not can_manage(c.owner_id, user, c.dept_id):
        raise HTTPException(status_code=403, detail="无权限")
    if c.follow_status == "成交":
        raise HTTPException(status_code=400, detail="成交客户不会回流公海")
    c.in_pool = 1
    record_action(db, user, "客户", "客户放入公海", target=c.name)
    db.commit()
    return {"ok": True}


@router.post("/claim")
def claim(data: schemas.ClaimIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    count = 0
    for cid in data.ids:
        c = (
            db.query(models.Customer)
            .filter(models.Customer.id == cid, models.Customer.in_pool == 1)
            .with_for_update()
            .first()
        )
        if c:
            c.in_pool = 0
            c.owner_id = user.id
            c.dept_id = user.dept_id
            c.latest_follow = "已从公海领取，等待首次跟进"
            db.query(models.Contact).filter(models.Contact.customer_id == cid).update(
                {"owner_id": user.id, "dept_id": user.dept_id})
            count += 1
    if count:
        record_action(db, user, "客户", "领取公海客户", detail=f"共领取 {count} 个客户")
    db.commit()
    return {"claimed": count}


def get_pool_recall_days(db: Session) -> int:
    setting = db.get(models.SystemSetting, RECALL_DAYS_SETTING_KEY)
    if not setting:
        setting = models.SystemSetting(key=RECALL_DAYS_SETTING_KEY, value=str(POOL_RECALL_DAYS))
        db.add(setting)
        db.commit()
        return POOL_RECALL_DAYS
    try:
        return min(365, max(1, int(setting.value)))
    except (TypeError, ValueError):
        return POOL_RECALL_DAYS


def check_and_recall_customers(db: Session) -> int:
    """检查所有非公海客户，超过管理员设置天数未跟进的自动回流到公海。"""
    today = date.today()
    recall_days = get_pool_recall_days(db)
    email_setting = get_recall_email_setting_value(db)
    cc_recipients = email_setting["recipients"].split(",")
    customers = db.query(models.Customer).filter(
        models.Customer.in_pool == 0,
        models.Customer.follow_status != "成交",
    ).all()
    recalled = []
    for c in customers:
        # 查找最新跟进记录
        latest_followup = (
            db.query(models.Followup)
            .filter(models.Followup.customer_id == c.id)
            .order_by(models.Followup.follow_time.desc())
            .first()
        )
        # 基准时间：有跟进取最新跟进时间，否则取创建时间
        if latest_followup and latest_followup.follow_time:
            base_date = latest_followup.follow_time.date() if isinstance(latest_followup.follow_time, datetime) else latest_followup.follow_time
        elif c.create_time:
            base_date = c.create_time.date() if isinstance(c.create_time, datetime) else c.create_time
        else:
            continue

        days_since = (today - base_date).days
        due_date = base_date + timedelta(days=recall_days)
        days_left = (due_date - today).days
        if (
            email_setting["enabled"]
            and 0 < days_left <= email_setting["reminder_days"]
            and c.owner_id
        ):
            owner = db.get(models.User, c.owner_id)
            recipient = (owner.email or "").strip() if owner else ""
            if recipient:
                already_sent = db.query(models.RecallWarningLog).filter(
                    models.RecallWarningLog.customer_id == c.id,
                    models.RecallWarningLog.due_date == due_date,
                    models.RecallWarningLog.recipient == recipient,
                ).first()
                if not already_sent:
                    sent, message = send_recall_warning(db, recipient, cc_recipients, {
                        "name": c.name,
                        "customer_no": c.customer_no or "-",
                        "owner_name": owner.display_name or "负责人",
                        "days_since": days_since,
                        "due_date": str(due_date),
                        "days_left": days_left,
                    })
                    if sent:
                        db.add(models.RecallWarningLog(customer_id=c.id, due_date=due_date, recipient=recipient))
                        record_action(db, None, "客户", "发送回流预警邮件", target=c.name, detail=f"发送给 {recipient}；{days_left} 天后回流")
        if days_since >= recall_days:
            owner = db.get(models.User, c.owner_id) if c.owner_id else None
            c.in_pool = 1
            c.latest_follow = f"超时{days_since}天未跟进，已自动回流到公海"
            recalled.append({
                "name": c.name,
                "customer_no": c.customer_no or "-",
                "owner_name": owner.display_name if owner else "",
                "days_since": days_since,
                "recalled_on": str(today),
            })
    if recalled:
        record_action(db, None, "客户", "系统自动回流公海", detail=f"共回流 {len(recalled)} 个客户")
        db.commit()
    else:
        db.commit()
    return len(recalled)


@router.post("/recall-check")
def recall_check(db: Session = Depends(get_db), admin: models.User = Depends(require_admin)):
    """手动触发回流检查（管理员权限）。"""
    count = check_and_recall_customers(db)
    return {"recalled": count, "message": f"已将 {count} 个超时未跟进的客户回流到公海"}
