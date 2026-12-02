import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import record_action
from ..database import get_db
from ..mailer import get_smtp_config, save_smtp_config, send_message, smtp_config_for_client
from ..security import get_current_user, hash_password, require_admin
from .auth import user_dict

router = APIRouter(prefix="/api/system", tags=["system"])
VALID_ROLES = ("admin", "manager")
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def normalize_email(value: str) -> str:
    email = (value or "").strip().lower()
    if not email:
        raise HTTPException(status_code=400, detail="请填写邮箱")
    if not EMAIL_PATTERN.fullmatch(email):
        raise HTTPException(status_code=400, detail="邮箱格式不正确")
    return email


@router.get("/depts")
def list_depts(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return [{"id": d.id, "name": d.name} for d in db.query(models.Dept).filter(models.Dept.status == 1).all()]


@router.get("/users")
def list_users(db: Session = Depends(get_db), admin: models.User = Depends(require_admin)):
    return [user_dict(u, db) for u in db.query(models.User).all()]


@router.get("/audit-logs")
def list_audit_logs(
    keyword: str = "",
    module: str = "",
    page: int = 1,
    size: int = 50,
    db: Session = Depends(get_db),
    admin: models.User = Depends(require_admin),
):
    q = db.query(models.AuditLog)
    if module:
        q = q.filter(models.AuditLog.module == module)
    if keyword:
        like = f"%{keyword}%"
        q = q.filter(
            models.AuditLog.username.like(like)
            | models.AuditLog.display_name.like(like)
            | models.AuditLog.action.like(like)
            | models.AuditLog.target.like(like)
            | models.AuditLog.detail.like(like)
        )
    total = q.count()
    rows = q.order_by(models.AuditLog.id.desc()).offset((max(page, 1) - 1) * size).limit(min(max(size, 1), 200)).all()
    return {
        "total": total,
        "list": [{
            "id": row.id,
            "username": row.username or "系统",
            "display_name": row.display_name or "系统",
            "module": row.module,
            "action": row.action,
            "target": row.target or "",
            "detail": row.detail or "",
            "ip_address": row.ip_address or "",
            "create_time": str(row.create_time or ""),
        } for row in rows],
    }


@router.get("/smtp-setting")
def get_smtp_setting(db: Session = Depends(get_db), admin: models.User = Depends(require_admin)):
    return smtp_config_for_client(db)


@router.put("/smtp-setting")
def update_smtp_setting(data: schemas.SMTPSettingIn, db: Session = Depends(get_db), admin: models.User = Depends(require_admin)):
    try:
        result = save_smtp_config(db, data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    record_action(db, admin, "系统设置", "保存SMTP邮件服务", target=data.from_email or data.username)
    db.commit()
    return result


@router.post("/smtp-setting/test")
def test_smtp_setting(data: schemas.SMTPTestIn, db: Session = Depends(get_db), admin: models.User = Depends(require_admin)):
    config = get_smtp_config(db)
    recipient = (data.recipient or config.get("username") or config.get("from_email") or "").strip()
    ok, message = send_message(
        config,
        [recipient],
        "[天瑞CRM] SMTP 邮件服务测试",
        "这是一封来自天瑞CRM的测试邮件。若您收到此邮件，说明 SMTP 邮件服务配置正常。",
    )
    record_action(db, admin, "系统设置", "测试SMTP邮件服务", target=recipient, detail="成功" if ok else message)
    db.commit()
    if not ok:
        raise HTTPException(status_code=400, detail=message)
    return {"ok": True, "message": f"测试邮件已发送至 {recipient}"}


@router.post("/users")
def create_user(data: schemas.UserIn, db: Session = Depends(get_db), admin: models.User = Depends(require_admin)):
    if db.query(models.User).filter(models.User.username == data.username).first():
        raise HTTPException(status_code=400, detail="账号已存在")
    if not data.password:
        raise HTTPException(status_code=400, detail="请设置初始密码")
    if len(data.password) < 8:
        raise HTTPException(status_code=400, detail="初始密码至少需要 8 位")
    if data.role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="角色不合法")
    if data.dept_id and not db.get(models.Dept, data.dept_id):
        raise HTTPException(status_code=400, detail="所属部门不存在")
    email = normalize_email(data.email)
    u = models.User(
        username=data.username,
        display_name=data.display_name,
        email=email,
        dept_id=data.dept_id or 0,
        role=data.role,
        status=data.status,
        password=hash_password(data.password),
    )
    db.add(u)
    record_action(db, admin, "用户管理", "新增用户", target=f"{u.display_name}（{u.username}）")
    db.commit()
    db.refresh(u)
    return user_dict(u, db)


@router.put("/users/{uid}")
def update_user(uid: int, data: schemas.UserIn, db: Session = Depends(get_db), admin: models.User = Depends(require_admin)):
    u = db.get(models.User, uid)
    if not u:
        raise HTTPException(status_code=404, detail="用户不存在")
    if data.role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="角色不合法")
    if data.dept_id and not db.get(models.Dept, data.dept_id):
        raise HTTPException(status_code=400, detail="所属部门不存在")
    email = normalize_email(data.email)
    u.display_name = data.display_name
    u.email = email
    u.dept_id = data.dept_id or 0
    if u.username != admin.username:  # 不降级/停用当前管理员自己
        u.role = data.role
        u.status = data.status
    if data.password:
        if len(data.password) < 8:
            raise HTTPException(status_code=400, detail="新密码至少需要 8 位")
        u.password = hash_password(data.password)
    record_action(db, admin, "用户管理", "编辑用户", target=f"{u.display_name}（{u.username}）")
    db.commit()
    return user_dict(u, db)


@router.put("/users/{uid}/status")
def toggle_user(uid: int, db: Session = Depends(get_db), admin: models.User = Depends(require_admin)):
    u = db.get(models.User, uid)
    if not u:
        raise HTTPException(status_code=404, detail="用户不存在")
    if u.username == admin.username:
        raise HTTPException(status_code=400, detail="不能停用当前账号")
    u.status = 0 if u.status == 1 else 1
    record_action(db, admin, "用户管理", "停用用户" if u.status == 0 else "启用用户", target=f"{u.display_name}（{u.username}）")
    db.commit()
    return {"id": u.id, "status": u.status}


@router.post("/users/{uid}/transfer")
def transfer_user_business(
    uid: int,
    data: schemas.UserTransferIn,
    db: Session = Depends(get_db),
    admin: models.User = Depends(require_admin),
):
    """将离岗招商经理名下全部业务一键移交给另一名招商经理。"""
    source = db.get(models.User, uid)
    target = db.get(models.User, data.target_user_id)
    if not source:
        raise HTTPException(status_code=404, detail="待移交账号不存在")
    if source.role != "manager":
        raise HTTPException(status_code=400, detail="只能移交招商经理名下的业务数据")
    if not target or target.role != "manager" or target.status != 1:
        raise HTTPException(status_code=400, detail="请选择启用中的招商经理接收业务")
    if source.id == target.id:
        raise HTTPException(status_code=400, detail="接收人员不能选择原招商经理本人")

    ownership = {"owner_id": target.id, "dept_id": target.dept_id}
    transfer_targets = (
        ("客户", models.Customer, models.Customer.owner_id),
        ("联系人", models.Contact, models.Contact.owner_id),
        ("跟进记录", models.Followup, models.Followup.owner_id),
        ("合同", models.Contract, models.Contract.owner_id),
        ("回款计划", models.PaymentPlan, models.PaymentPlan.owner_id),
        ("拜访记录", models.Visit, models.Visit.owner_id),
        ("工作报告", models.WorkReport, models.WorkReport.owner_id),
    )
    summary = {}
    for label, model, field in transfer_targets:
        count = db.query(model).filter(field == source.id).update(ownership, synchronize_session=False)
        summary[label] = count
    summary["到账记录"] = db.query(models.PaymentRecord).filter(
        models.PaymentRecord.handler_id == source.id
    ).update({"handler_id": target.id}, synchronize_session=False)
    db.commit()
    total = sum(summary.values())
    record_action(db, admin, "用户管理", "一键移交业务", target=f"{source.display_name} -> {target.display_name}", detail=f"共移交 {total} 条业务数据")
    db.commit()
    return {
        "ok": True,
        "summary": summary,
        "message": f"已将 {total} 条业务数据移交给 {target.display_name}",
    }


@router.delete("/users/{uid}")
def delete_user(uid: int, db: Session = Depends(get_db), admin: models.User = Depends(require_admin)):
    """删除无业务归属的账号，避免误删后造成客户数据无人负责。"""
    u = db.get(models.User, uid)
    if not u:
        raise HTTPException(status_code=404, detail="用户不存在")
    if u.id == admin.id:
        raise HTTPException(status_code=400, detail="不能删除当前登录的系统管理员账号")

    owned_fields = (
        (models.Customer, models.Customer.owner_id),
        (models.Contact, models.Contact.owner_id),
        (models.Followup, models.Followup.owner_id),
        (models.Contract, models.Contract.owner_id),
        (models.PaymentPlan, models.PaymentPlan.owner_id),
        (models.PaymentRecord, models.PaymentRecord.handler_id),
        (models.Visit, models.Visit.owner_id),
        (models.WorkReport, models.WorkReport.owner_id),
    )
    if any(db.query(model).filter(field == uid).first() for model, field in owned_fields):
        raise HTTPException(
            status_code=400,
            detail="该账号仍有业务数据，请先在客户管理中重新分配或删除其业务数据后再删除账号",
        )
    record_action(db, admin, "用户管理", "删除账号", target=f"{u.display_name}（{u.username}）")
    db.delete(u)
    db.commit()
    return {"ok": True}
