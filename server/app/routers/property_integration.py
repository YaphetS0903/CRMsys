"""Authenticated service callbacks and owner-scoped synchronization status."""
import hashlib
import json
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from .. import config, models
from ..database import get_db
from ..security import apply_data_scope, get_current_user, require_admin
from ..property_models import PropertyHandoff, PropertyOutbox, PropertyInbox, PropertyFinanceMirror, PropertyContractSelection
from ..property_sync import encode, queue_customer_snapshot, verify_request, property_request, lock_customer
from ..property_models import PropertyOriginContract

router = APIRouter(tags=["property-integration"])
from ..property_origin import router as origin_router
router.include_router(origin_router)


class SelectionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    park_id: int = Field(gt=0, le=9223372036854775807)
    business_model: Literal["LEASE", "SALE"]
    party_type: Literal["PERSON", "COMPANY"]
    room_ids: list[int] = Field(default_factory=list, max_length=500)


def catalog_data():
    try:
        result = property_request("GET", "/integration/crm/catalog").get("data")
        if not isinstance(result, dict) or not isinstance(result.get("parks"), list) or not isinstance(result.get("rooms"), list):
            raise ValueError()
        return result
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "暂时无法读取物业园区与房源，请检查连接后重试")


@router.get("/api/crm/property/catalog")
def catalog(user: models.User = Depends(get_current_user)):
    return catalog_data()


@router.get("/api/crm/property/contracts/{contract_id}/selection")
def get_selection(contract_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    contract = apply_data_scope(db.query(models.Contract), models.Contract, user).filter_by(id=contract_id).first()
    if not contract:
        raise HTTPException(404, "合同不存在或无权查看")
    row = db.get(PropertyContractSelection, contract_id)
    return None if row is None else {"park_id": str(row.park_id), "business_model": row.business_model,
                                    "party_type": row.party_type, "room_ids": json.loads(row.room_ids_json)}


@router.put("/api/crm/property/contracts/{contract_id}/selection")
def save_selection(contract_id: int, data: SelectionIn, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    contract = apply_data_scope(db.query(models.Contract), models.Contract, user).filter_by(id=contract_id).first()
    if not contract:
        raise HTTPException(404, "合同不存在或无权操作")
    if db.query(PropertyOriginContract).filter_by(contract_id=contract_id).first():
        raise HTTPException(409, "该合同由物业建档，园区与房源请先在物业核对")
    remote = catalog_data()
    if str(data.park_id) not in {str(p["id"]) for p in remote["parks"]}:
        raise HTTPException(409, "园区已变更，请重新选择")
    eligible = {str(r["id"]) for r in remote["rooms"] if str(r["park_id"]) == str(data.park_id)}
    if len(data.room_ids) != len(set(data.room_ids)) or any(str(r) not in eligible for r in data.room_ids):
        raise HTTPException(409, "房源不属于所选园区或已变更，请重新选择")
    lock_customer(db, contract.customer_id)
    db.refresh(contract, with_for_update=True)
    if user.role != "admin" and contract.owner_id != user.id:
        raise HTTPException(403, "合同负责人已变更，请刷新后重试")
    row = db.get(PropertyContractSelection, contract_id)
    if row is None:
        row = PropertyContractSelection(contract_id=contract_id)
        db.add(row)
    row.park_id, row.business_model, row.party_type = data.park_id, data.business_model, data.party_type
    row.room_ids_json, row.updated_by = encode([str(i) for i in data.room_ids]), user.id
    queue_customer_snapshot(db, contract.customer_id)
    db.commit()
    return {"ok": True}


class FinanceSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    contract_total: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    current_due: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    cumulative_due: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    received: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    unpaid: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    overdue: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    deposit_due: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    deposit_received: Decimal = Field(ge=0, max_digits=18, decimal_places=2)


class FinanceData(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer_id: str = Field(pattern=r"^[1-9][0-9]{0,18}$")
    contract_id: str = Field(pattern=r"^[1-9][0-9]{0,18}$")
    property_contract_id: str = Field(pattern=r"^[1-9][0-9]{0,18}$")
    as_of: date
    period: str = Field(pattern=r"^20[0-9]{2}-(0[1-9]|1[0-2])$")
    summary: FinanceSummary


class FinanceEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1]
    source: str = Field(min_length=1, max_length=64)
    event_id: UUID
    type: Literal["contract.finance_snapshot"]
    aggregate_id: str
    revision: int = Field(gt=0)
    occurred_at: datetime
    data: FinanceData


@router.post("/api/integration/property/events")
async def receive_finance(request: Request, db: Session = Depends(get_db)):
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > 1024 * 1024:
            raise HTTPException(413, "对接内容过大")
    body = bytes(raw)
    verify_request(request.headers, "POST", "/api/integration/property/events", body)
    try:
        event = FinanceEvent.model_validate_json(body)
    except ValidationError:
        raise HTTPException(422, "回款事件格式不正确")
    if event.source != config.PROPERTY_REMOTE_SOURCE_ID or event.aggregate_id != event.data.contract_id:
        raise HTTPException(409, "回款来源或关联不正确")
    digest = hashlib.sha256(body).hexdigest()
    # Serialize all callbacks for this CRM contract, even its first one.
    contract = db.execute(select(models.Contract).where(models.Contract.id == int(event.data.contract_id)).with_for_update()).scalar_one_or_none()
    if not contract or str(contract.customer_id) != event.data.customer_id:
        raise HTTPException(409, "合同与客户尚未建立关联")
    prior = db.get(PropertyInbox, str(event.event_id))
    if prior:
        if prior.payload_hash != digest:
            raise HTTPException(409, "同一事件编号对应不同内容")
        return {"event_id": str(event.event_id), "status": "DUPLICATE"}
    mirror = db.get(PropertyFinanceMirror, contract.id)
    if mirror and json.loads(mirror.payload)["property_contract_id"] != event.data.property_contract_id:
        raise HTTPException(409, "已关联的物业合同不能通过回款事件直接换绑")
    status = "STALE" if mirror and mirror.revision >= event.revision else "APPLIED"
    if mirror and mirror.revision == event.revision and json.loads(mirror.payload) != event.data.model_dump(mode="json"):
        raise HTTPException(409, "同一版本对应不同回款结果")
    if status == "APPLIED":
        if mirror is None:
            mirror = PropertyFinanceMirror(contract_id=contract.id, customer_id=contract.customer_id)
            db.add(mirror)
        mirror.revision = event.revision
        mirror.payload = encode(event.data.model_dump(mode="json"))
    db.add(PropertyInbox(event_id=str(event.event_id), payload_hash=digest))
    db.commit()
    return {"event_id": str(event.event_id), "status": status}


@router.get("/api/crm/property/status")
def synchronization_status(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    customers = apply_data_scope(db.query(models.Customer), models.Customer, user).filter(models.Customer.follow_status == "成交").all()
    rows = []
    for customer in customers:
        handoff = db.get(PropertyHandoff, customer.id)
        item = db.get(PropertyOutbox, handoff.last_event_id) if handoff else None
        rows.append({"customer_id": str(customer.id), "customer_name": customer.name,
                     "revision": handoff.revision if handoff else 0,
                     "status": item.status if item else "NOT_QUEUED", "attempts": item.attempts if item else 0,
                     "last_error": item.last_error if item else None,
                     "delivered_at": str(item.delivered_at) if item and item.delivered_at else None})
    return {"enabled": config.PROPERTY_SYNC_ENABLED, "finance_authority": config.PROPERTY_FINANCE_AUTHORITY,
            "finance_readonly": config.PROPERTY_FINANCE_AUTHORITY and date.today() >= config.PROPERTY_FINANCE_CUTOVER,
            "cutover": str(config.PROPERTY_FINANCE_CUTOVER), "items": rows}


@router.get("/api/crm/property/finance")
def property_finance(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    query = db.query(PropertyFinanceMirror).join(models.Contract, models.Contract.id == PropertyFinanceMirror.contract_id)
    query = apply_data_scope(query, models.Contract, user)
    rows = []
    for row in query.order_by(PropertyFinanceMirror.contract_id).all():
        contract = db.get(models.Contract, row.contract_id)
        customer = db.get(models.Customer, row.customer_id)
        rows.append({**json.loads(row.payload), "contract_title": contract.title,
                     "customer_name": customer.name if customer else ""})
    return rows


@router.post("/api/crm/property/resynchronize/{customer_id}")
def resynchronize(customer_id: int, db: Session = Depends(get_db), user: models.User = Depends(require_admin)):
    customer = db.get(models.Customer, customer_id)
    if not customer or customer.follow_status != "成交":
        raise HTTPException(404, "成交客户不存在")
    queue_customer_snapshot(db, customer_id)
    db.flush()
    handoff = db.get(PropertyHandoff, customer_id)
    item = db.get(PropertyOutbox, handoff.last_event_id)
    if item.status != "SENDING":
        item.status, item.available_at = "PENDING", datetime.utcnow()
    db.commit()
    return {"event_id": item.event_id, "status": item.status}
from .property_contract_catalog import router as contract_catalog_router
router.include_router(contract_catalog_router)
