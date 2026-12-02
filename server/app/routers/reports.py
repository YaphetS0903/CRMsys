from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import record_action
from ..database import get_db
from ..security import apply_data_scope, get_current_user
from ..utils import can_manage, fmt_dt

router = APIRouter(prefix="/api/crm/reports", tags=["reports"])


def report_dict(x: models.WorkReport, db: Session) -> dict:
    owner = db.get(models.User, x.owner_id) if x.owner_id else None
    return {
        "id": x.id, "type": x.type, "content": x.content, "status": x.status,
        "submit_time": fmt_dt(x.submit_time),
        "owner_name": owner.display_name if owner else "",
    }


@router.get("")
def list_reports(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    q = apply_data_scope(db.query(models.WorkReport), models.WorkReport, user)
    rows = q.order_by(models.WorkReport.submit_time.desc()).all()
    return [report_dict(x, db) for x in rows]


@router.post("")
def create_report(data: schemas.WorkReportIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    x = models.WorkReport(type=data.type, content=data.content,
                          submit_time=data.submit_time or datetime.now(),
                          status="已提交", owner_id=user.id, dept_id=user.dept_id)
    db.add(x)
    record_action(db, user, "工作报告", "提交工作报告", target=data.type)
    db.commit()
    db.refresh(x)
    return report_dict(x, db)


@router.get("/daily-draft")
def daily_draft(report_date: date | None = None, db: Session = Depends(get_db),
                user: models.User = Depends(get_current_user)):
    target = report_date or date.today()
    start = datetime.combine(target, time.min)
    end = start + timedelta(days=1)

    customers = db.query(models.Customer).filter(
        models.Customer.owner_id == user.id,
        models.Customer.create_time >= start,
        models.Customer.create_time < end,
    ).order_by(models.Customer.id).all()
    followups = db.query(models.Followup).filter(
        models.Followup.owner_id == user.id,
        models.Followup.follow_time >= start,
        models.Followup.follow_time < end,
    ).order_by(models.Followup.follow_time).all()
    visits = db.query(models.Visit).filter(
        models.Visit.owner_id == user.id,
        models.Visit.sign_time >= start,
        models.Visit.sign_time < end,
    ).order_by(models.Visit.sign_time).all()
    contracts = db.query(models.Contract).filter(
        models.Contract.owner_id == user.id,
        models.Contract.create_time >= start,
        models.Contract.create_time < end,
    ).order_by(models.Contract.id).all()

    lines = [f"{target.strftime('%Y年%m月%d日')} 招商工作日报", ""]
    lines.append(f"一、新增客户（{len(customers)}家）")
    lines.extend([f"- {item.name}" for item in customers] or ["- 无"])
    lines.append("")
    lines.append(f"二、客户跟进（{len(followups)}次）")
    for item in followups:
        customer = db.get(models.Customer, item.customer_id)
        lines.append(f"- {customer.name if customer else '未知客户'}｜{item.type}｜{item.content or '未填写内容'}")
    if not followups:
        lines.append("- 无")
    lines.append("")
    lines.append(f"三、客户拜访（{len(visits)}次）")
    for item in visits:
        customer = db.get(models.Customer, item.customer_id)
        lines.append(f"- {customer.name if customer else '未知客户'}｜{item.sign_address or '未填写地点'}｜{item.content or '未填写结果'}")
    if not visits:
        lines.append("- 无")
    lines.append("")
    lines.append(f"四、新增合同（{len(contracts)}份）")
    for item in contracts:
        customer = db.get(models.Customer, item.customer_id)
        lines.append(f"- {customer.name if customer else '未知客户'}｜{item.title}｜{float(item.amount or 0):.2f}元｜{item.approval_status}")
    if not contracts:
        lines.append("- 无")
    lines.extend(["", "五、问题与明日计划", "- 请补充今日问题和明日重点工作。"])
    return {"date": str(target), "content": "\n".join(lines)}


@router.put("/{rid}")
def update_report(rid: int, data: schemas.WorkReportIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    x = db.get(models.WorkReport, rid)
    if not x:
        raise HTTPException(status_code=404, detail="报告不存在")
    if not can_manage(x.owner_id, user, x.dept_id):
        raise HTTPException(status_code=403, detail="无权限")
    x.type = data.type
    x.content = data.content
    x.submit_time = data.submit_time or x.submit_time
    record_action(db, user, "工作报告", "编辑工作报告", target=x.type)
    db.commit()
    return report_dict(x, db)


@router.delete("/{rid}")
def delete_report(rid: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    x = db.get(models.WorkReport, rid)
    if not x:
        raise HTTPException(status_code=404, detail="报告不存在")
    if not can_manage(x.owner_id, user, x.dept_id):
        raise HTTPException(status_code=403, detail="无权限")
    record_action(db, user, "工作报告", "删除工作报告", target=x.type)
    db.delete(x)
    db.commit()
    return {"ok": True}
