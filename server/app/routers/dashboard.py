from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..security import apply_data_scope, get_current_user

router = APIRouter(prefix="/api/crm", tags=["dashboard"])


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    cust_q = apply_data_scope(db.query(models.Customer).filter(models.Customer.in_pool == 0), models.Customer, user)
    customer_count = cust_q.count()
    deal_count = cust_q.filter(models.Customer.follow_status == "成交").count()
    pool_count = db.query(models.Customer).filter(models.Customer.in_pool == 1).count()

    contract_q = apply_data_scope(
        db.query(models.Contract).join(models.Customer, models.Customer.id == models.Contract.customer_id),
        models.Customer, user)
    contracts = contract_q.all()
    contract_amount = sum(float(c.amount or 0) for c in contracts)
    pending = [c for c in contracts if c.approval_status == "待审批"]

    plan_q = apply_data_scope(
        db.query(models.PaymentPlan).join(models.Customer, models.Customer.id == models.PaymentPlan.customer_id),
        models.Customer, user)
    plans = plan_q.all()
    paid_amount = sum(float(p.paid_amount or 0) for p in plans)
    today = date.today()
    overdue = [p for p in plans if float(p.paid_amount or 0) < float(p.plan_amount or 0)
               and p.plan_date and p.plan_date < today]

    follow_count = apply_data_scope(
        db.query(models.Followup).join(models.Customer, models.Customer.id == models.Followup.customer_id),
        models.Customer, user).count()
    visit_count = apply_data_scope(
        db.query(models.Visit).join(models.Customer, models.Customer.id == models.Visit.customer_id),
        models.Customer, user).count()

    return {
        "customer_count": customer_count,
        "pool_count": pool_count,
        "deal_count": deal_count,
        "contract_count": len(contracts),
        "contract_amount": round(contract_amount, 2),
        "paid_amount": round(paid_amount, 2),
        "unpaid_amount": round(max(0.0, contract_amount - paid_amount), 2),
        "followup_count": follow_count,
        "visit_count": visit_count,
        "pending_count": len(pending),
        "overdue_count": len(overdue),
        "pending_contracts": [
            {"id": c.id, "title": c.title,
             "customer": (db.get(models.Customer, c.customer_id).name if db.get(models.Customer, c.customer_id) else "")}
            for c in pending[:5]
        ],
        "target_amount": 2000000,
    }


@router.get("/dashboard/trend")
def dashboard_trend(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """近 6 个月签约金额与回款金额趋势，用于移动端图表。"""
    def shift(y, m, delta):
        idx = (m - 1) + delta
        y += idx // 12
        m = idx % 12 + 1
        return y, m

    months = [shift(date.today().year, date.today().month, -k) for k in range(5, -1, -1)]
    month_set = set(months)

    contract_q = apply_data_scope(
        db.query(models.Contract).join(models.Customer, models.Customer.id == models.Contract.customer_id),
        models.Customer, user)
    contracts = contract_q.filter(models.Contract.approval_status == "已通过").all()

    paid_q = apply_data_scope(
        db.query(models.PaymentRecord).join(models.Customer, models.Customer.id == models.PaymentRecord.customer_id),
        models.Customer, user)
    records = paid_q.all()

    contract_series = [0.0] * 6
    paid_series = [0.0] * 6
    for c in contracts:
        ct = c.create_time
        if ct and (ct.year, ct.month) in month_set:
            contract_series[months.index((ct.year, ct.month))] += float(c.amount or 0)
    for r in records:
        rd = r.received_at
        if rd and (rd.year, rd.month) in month_set:
            paid_series[months.index((rd.year, rd.month))] += float(r.amount or 0)

    return {
        "months": [f"{y}-{m:02d}" for (y, m) in months],
        "contract": [round(x, 2) for x in contract_series],
        "paid": [round(x, 2) for x in paid_series],
    }
