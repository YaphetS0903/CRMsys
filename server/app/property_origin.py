"""Reviewed property-origin contracts. Original CRM payments and contacts are retained."""
import hashlib
import json
from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from . import config, models
from .database import get_db
from .property_models import (PropertyContractSelection, PropertyFinanceMirror, PropertyHandoff,
                              PropertyOriginContract, PropertyOriginCustomer, PropertyOutbox)
from .property_sync import encode, lock_customer, queue_customer_snapshot, verify_request
from .utils import next_no
from .security import apply_data_scope, get_current_user

router = APIRouter()
BASE = "/api/integration/property/contracts"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Party(Strict):
    type: Literal["PERSON", "COMPANY"]
    name: str = Field(min_length=1, max_length=100)
    document_no: str = Field(default="", max_length=50)
    contact_name: str = Field(min_length=1, max_length=64)
    phone: str = Field(min_length=1, max_length=32)
    address: str = Field(default="", max_length=255)
    legal_representative: str = Field(default="", max_length=64)


class OriginData(Strict):
    property_contract_id: int = Field(gt=0)
    property_customer_id: int = Field(gt=0)
    owner_id: int = Field(gt=0)
    customer_id: int | None = Field(default=None, gt=0)
    contract_id: int | None = Field(default=None, gt=0)
    park_id: int = Field(gt=0)
    room_ids: list[int] = Field(min_length=1, max_length=500)
    business_model: Literal["LEASE", "SALE"]
    title: str = Field(min_length=1, max_length=100)
    number: str = Field(default="", max_length=100)
    amount: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    start_date: date
    end_date: date | None = None
    party: Party
    reviewed_by: str = Field(min_length=1, max_length=64)
    confirmed: Literal[True]


class OriginEvent(Strict):
    schema_version: Literal[1]
    source: str = Field(min_length=1, max_length=64)
    event_id: UUID
    type: Literal["contract.archive"]
    aggregate_id: str
    revision: Literal[1]
    occurred_at: datetime
    data: OriginData


async def signed_body(request, path):
    body = bytearray()
    async for part in request.stream():
        body.extend(part)
        if len(body) > 1024 * 1024:
            raise HTTPException(413, "对接内容过大")
    raw = bytes(body)
    verify_request(request.headers, "POST", path, raw)
    return raw


@router.post(BASE + "/context")
async def origin_context(request: Request, db: Session = Depends(get_db)):
    raw = await signed_body(request, BASE + "/context")
    try:
        data = json.loads(raw)
        owner_id = int(data.get("owner_id") or 0)
        search = str(data.get("search") or "").strip()
        if len(search) > 100:
            raise ValueError()
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(422, "请选择负责人并输入客户名称")
    owners = db.query(models.User).filter_by(status=1).order_by(models.User.id).all()
    customers, contracts = [], []
    if owner_id:
        if owner_id not in {u.id for u in owners}:
            raise HTTPException(409, "CRM负责人已停用，请重新选择")
        if search:
            rows = db.query(models.Customer).filter(models.Customer.owner_id == owner_id,
                    models.Customer.in_pool == 0, models.Customer.name.contains(search, autoescape=True)).order_by(models.Customer.id).limit(31).all()
            for c in rows[:30]:
                customers.append({"id": str(c.id), "name": c.name, "number": c.customer_no,
                                  "credit_code": c.credit_code or ""})
            ids = [c.id for c in rows[:30]]
            for c in db.query(models.Contract).filter(models.Contract.customer_id.in_(ids), models.Contract.owner_id == owner_id).order_by(models.Contract.id).all():
                linked = db.query(PropertyOriginContract).filter_by(contract_id=c.id).first()
                mirror = db.get(PropertyFinanceMirror, c.id)
                contracts.append({"id": str(c.id), "customer_id": str(c.customer_id), "number": c.contract_no,
                    "title": c.title, "amount": str(c.amount), "start_date": str(c.start_date or ""),
                    "end_date": str(c.end_date or ""), "linked": bool(linked or mirror)})
    return {"owners": [{"id": str(u.id), "name": u.display_name} for u in owners],
            "customers": customers, "contracts": contracts}


def apply_origin(db, event, raw):
    d = event.data
    if event.source != config.PROPERTY_REMOTE_SOURCE_ID or event.aggregate_id != str(d.property_contract_id):
        raise HTTPException(409, "合同来源不正确")
    if len(set(d.room_ids)) != len(d.room_ids) or any(i <= 0 for i in d.room_ids) or d.end_date and d.end_date < d.start_date:
        raise HTTPException(422, "请核对房源和合同日期")
    # All initial origin requests serialize on an existing owner row, before creating mappings.
    owner = db.execute(select(models.User).where(models.User.id == d.owner_id).with_for_update()).scalar_one_or_none()
    digest = hashlib.sha256(raw).hexdigest()
    prior = db.get(PropertyOriginContract, (event.source, d.property_contract_id))
    if prior:
        if prior.event_id != str(event.event_id) or prior.payload_hash != digest:
            raise HTTPException(409, "该物业合同已归档，不能重复创建或改绑")
        return {**json.loads(prior.response_json), "status": "DUPLICATE"}
    if not owner or owner.status != 1:
        raise HTTPException(409, "CRM负责人已停用，请重新选择")
    if db.query(PropertyOriginContract).filter_by(event_id=str(event.event_id)).first():
        raise HTTPException(409, "事件编号已用于另一份合同")
    mapping = db.get(PropertyOriginCustomer, (event.source, d.property_customer_id))
    if mapping and d.customer_id is not None and mapping.customer_id != d.customer_id:
        raise HTTPException(409, "该物业客户已关联其他CRM客户")
    customer_id = mapping.customer_id if mapping else d.customer_id
    customer = lock_customer(db, customer_id) if customer_id else None
    if customer_id and (not customer or customer.owner_id != owner.id or customer.in_pool):
        raise HTTPException(409, "客户不属于所选负责人或已进入公海")
    p = d.party
    if customer:
        if customer.name.strip() != p.name or p.type == "COMPANY" and customer.credit_code and customer.credit_code != p.document_no:
            raise HTTPException(409, "签约主体名称或证件与CRM不一致，请先核对档案")
        if mapping:
            old_party = json.loads(mapping.profile_json)
            if old_party["type"] != p.type or old_party.get("document_no") and old_party["document_no"] != p.document_no:
                raise HTTPException(409, "个人／公司类型或证件与已关联档案不一致")
        for known in db.query(PropertyOriginCustomer).filter_by(customer_id=customer.id).all():
            profile = json.loads(known.profile_json)
            if profile["type"] != p.type or profile.get("document_no") and p.document_no != profile["document_no"]:
                raise HTTPException(409, "签约主体类型或证件与CRM已归档资料不一致")
    else:
        duplicate = db.query(models.Customer).filter(or_(models.Customer.name == p.name,
                    models.Customer.credit_code == p.document_no if p.type == "COMPANY" and p.document_no else models.Customer.id == -1)).first()
        if duplicate:
            raise HTTPException(409, "CRM已有同名或相同证件客户，请核对负责人并选择已有客户")
        if p.type == "COMPANY" and len(p.document_no) > 18:
            raise HTTPException(422, "统一信用代码最多18位")
        customer = models.Customer(customer_no=next_no(db, models.Customer, models.Customer.customer_no, "KH"),
            name=p.name, type="B", follow_status="成交", source="物业合同建档", owner_id=owner.id,
            dept_id=owner.dept_id, in_pool=0, approval_status="已通过",
            credit_code=p.document_no if p.type == "COMPANY" else None,
            legal_representative=p.legal_representative if p.type == "COMPANY" else None)
        db.add(customer)
        db.flush()
        db.add(models.Contact(customer_id=customer.id, name=p.contact_name, mobile=p.phone, phone=p.phone,
                              is_primary=1, owner_id=owner.id, dept_id=owner.dept_id))
    if mapping is None:
        mapping = PropertyOriginCustomer(source=event.source, property_customer_id=d.property_customer_id,
                                         customer_id=customer.id, profile_json=encode(p.model_dump()))
        db.add(mapping)
    if d.contract_id:
        contract = db.execute(select(models.Contract).where(models.Contract.id == d.contract_id).with_for_update()).scalar_one_or_none()
        if not contract or contract.customer_id != customer.id or contract.owner_id != owner.id:
            raise HTTPException(409, "合同不属于所选客户或负责人")
        if db.query(PropertyOriginContract).filter_by(contract_id=contract.id).first() or db.get(PropertyFinanceMirror, contract.id):
            raise HTTPException(409, "CRM合同已关联其他物业合同")
        if contract.amount != d.amount or contract.start_date != d.start_date or contract.end_date != d.end_date:
            raise HTTPException(409, "CRM合同金额或日期与物业不一致，请核对后再关联")
        old = db.get(PropertyContractSelection, contract.id)
        if old and (old.park_id != d.park_id or old.business_model != d.business_model or old.party_type != p.type or set(json.loads(old.room_ids_json)) != {str(i) for i in d.room_ids}):
            raise HTTPException(409, "CRM合同园区、租售类型或房源已指定且不一致")
    else:
        if db.query(models.Contract).filter_by(customer_id=customer.id, title=d.title).first():
            raise HTTPException(409, "该客户已有同名合同，请核对后选择已有合同")
        contract = models.Contract(contract_no=next_no(db, models.Contract, models.Contract.contract_no, "HT"),
            customer_id=customer.id, title=d.title, amount=d.amount, start_date=d.start_date, end_date=d.end_date,
            status="执行中", approval_status="已通过", owner_id=owner.id, dept_id=owner.dept_id,
            payment_template="manual", latest="物业合同建档")
        db.add(contract)
        db.flush()
    selection = db.get(PropertyContractSelection, contract.id)
    if not selection:
        selection = PropertyContractSelection(contract_id=contract.id)
        db.add(selection)
    selection.park_id, selection.business_model, selection.party_type = d.park_id, d.business_model, p.type
    selection.room_ids_json, selection.updated_by = encode([str(i) for i in d.room_ids]), owner.id
    customer.follow_status = "成交"
    queue_customer_snapshot(db, customer.id)
    db.flush()
    head = db.get(PropertyHandoff, customer.id)
    payload = db.get(PropertyOutbox, head.last_event_id).payload
    response = {"event_id": str(event.event_id), "status": "APPLIED", "customer_id": str(customer.id),
                "contract_id": str(contract.id), "snapshot_payload": payload, "party_profile": p.model_dump()}
    db.add(PropertyOriginContract(source=event.source, property_contract_id=d.property_contract_id,
        contract_id=contract.id, customer_id=customer.id, event_id=str(event.event_id), payload_hash=digest,
        response_json=encode(response)))
    db.flush()
    return response


@router.post(BASE)
async def receive_origin(request: Request, db: Session = Depends(get_db)):
    raw = await signed_body(request, BASE)
    try:
        event = OriginEvent.model_validate_json(raw)
    except ValidationError:
        raise HTTPException(422, "合同建档资料不完整，请核对签约主体、金额和日期")
    result = apply_origin(db, event, raw)
    db.commit()
    return result


@router.get("/api/crm/property/contracts/{contract_id}/party-profile")
def party_profile(contract_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    contract = apply_data_scope(db.query(models.Contract), models.Contract, user).filter_by(id=contract_id).first()
    if not contract:
        raise HTTPException(404, "合同不存在或无权查看")
    origin = db.query(PropertyOriginContract).filter_by(contract_id=contract.id).first()
    if not origin:
        return None
    return json.loads(origin.response_json).get("party_profile") or json.loads(db.query(PropertyOriginCustomer).filter_by(source=origin.source, customer_id=contract.customer_id).first().profile_json)
