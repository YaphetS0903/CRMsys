"""Transactional handoff and leased, at-least-once delivery. No network in CRM writes."""
import hashlib
import hmac
import json
import logging
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

from fastapi import HTTPException
from sqlalchemy import select, update
from . import config, models
from .property_models import PropertyContractSelection, PropertyHandoff, PropertyOutbox, PropertyFinanceMirror

logger = logging.getLogger("crm.property")
EVENT_PATH = "/integration/crm/events"


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def money(value):
    return format(Decimal(str(value or 0)).quantize(Decimal("0.01")), "f")


def iso(value):
    return value.isoformat() if value else None


def snapshot(db, customer):
    contracts = []
    for c in db.query(models.Contract).filter_by(customer_id=customer.id).order_by(models.Contract.id).populate_existing().with_for_update():
        selection = db.execute(select(PropertyContractSelection).where(PropertyContractSelection.contract_id == c.id).with_for_update().execution_options(populate_existing=True)).scalar_one_or_none()
        contract = {
            "id": str(c.id), "number": c.contract_no, "title": c.title,
            "amount": money(c.amount), "start_date": iso(c.start_date), "end_date": iso(c.end_date),
            "status": c.status, "approval_status": c.approval_status,
            "selection": None if selection is None else {
                "park_id": str(selection.park_id), "business_model": selection.business_model,
                "party_type": selection.party_type, "room_ids": json.loads(selection.room_ids_json)},
            "plans": [{"id": str(p.id), "number": p.plan_no, "phase": p.phase,
                       "due_date": iso(p.plan_date), "amount": money(p.plan_amount)}
                      for p in db.query(models.PaymentPlan).filter_by(contract_id=c.id).order_by(models.PaymentPlan.id).populate_existing().with_for_update()],
            # Actual records, not cached plan.paid_amount, are the historical source of truth.
            "historical_receipts": [{"id": str(r.id), "number": r.record_no, "plan_id": str(r.plan_id) if r.plan_id else None,
                                     "amount": money(r.amount), "received_at": iso(r.received_at),
                                     "method": r.method, "reference": r.reference}
                                    for r in db.query(models.PaymentRecord).filter_by(contract_id=c.id).order_by(models.PaymentRecord.id).populate_existing().with_for_update()]}
        if c.latest:
            contract["notes"] = c.latest
        contracts.append(contract)
    return {"customer": {"id": str(customer.id), "number": customer.customer_no, "name": customer.name,
                         "credit_code": customer.credit_code, "owner_id": str(customer.owner_id) if customer.owner_id else None,
                         "status": customer.follow_status}, "contracts": contracts}


def queue_customer_snapshot(db, customer_id):
    """Called before commit, including when no contract exists yet. Rollback removes both."""
    db.flush()
    customer = db.execute(select(models.Customer).where(models.Customer.id == customer_id).with_for_update().execution_options(populate_existing=True)).scalar_one_or_none()
    if not customer:
        return
    handoff = db.execute(select(PropertyHandoff).where(PropertyHandoff.customer_id == customer_id).with_for_update().execution_options(populate_existing=True)).scalar_one_or_none()
    if customer.follow_status != "成交" and not handoff:
        return
    payload = snapshot(db, customer)
    digest = hashlib.sha256(encode(payload).encode()).hexdigest()
    if handoff and handoff.payload_hash == digest:
        return
    if not handoff:
        handoff = PropertyHandoff(customer_id=customer_id, revision=0)
        db.add(handoff)
    handoff.revision += 1
    event_id = str(uuid.uuid4())
    event = {"schema_version": 1, "source": config.PROPERTY_SOURCE_ID, "event_id": event_id,
             "type": "customer.snapshot", "aggregate_id": str(customer_id), "revision": handoff.revision,
             "occurred_at": utcnow().isoformat(timespec="seconds") + "Z", "data": payload}
    db.add(PropertyOutbox(event_id=event_id, customer_id=customer_id, revision=handoff.revision,
                          payload=encode(event), available_at=utcnow()))
    handoff.payload_hash, handoff.last_event_id = digest, event_id


def prevent_handoff_deletion(db, customer_id):
    lock_customer(db, customer_id)
    if db.execute(select(PropertyHandoff).where(PropertyHandoff.customer_id == customer_id).with_for_update()).scalar_one_or_none() or db.query(PropertyFinanceMirror).filter_by(customer_id=customer_id).first():
        raise HTTPException(409, "该客户已进入物业交接，请通过合同终止或财务调整保留历史，不能直接删除")


def lock_customer(db, customer_id):
    # All financial writers acquire the aggregate lock before any child-row locks.
    return db.execute(select(models.Customer).where(models.Customer.id == customer_id).with_for_update()).scalar_one_or_none()


def require_crm_finance_write(today=None):
    if config.PROPERTY_FINANCE_AUTHORITY and (today or date.today()) >= config.PROPERTY_FINANCE_CUTOVER:
        raise HTTPException(409, "已切换为物业统一收款，请由财务在物业系统确认到账；CRM仅展示回款结果")


def signature(secret, timestamp, method, path, body):
    message = f"{timestamp}\n{method}\n{path}\n{hashlib.sha256(body).hexdigest()}".encode()
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def verify_request(headers, method, path, body, now=None):
    if not config.PROPERTY_SYNC_ENABLED or len(config.PROPERTY_SYNC_SECRET) < 32:
        raise HTTPException(503, "物业对接尚未启用")
    stamp = headers.get("x-integration-timestamp", "")
    try:
        valid_time = abs((now if now is not None else time.time()) - int(stamp)) <= 300
    except ValueError:
        valid_time = False
    expected = signature(config.PROPERTY_SYNC_SECRET, stamp, method, path, body)
    if not valid_time or headers.get("x-integration-key") != config.PROPERTY_KEY_ID or not hmac.compare_digest(
            expected, headers.get("x-integration-signature", "")):
        raise HTTPException(401, "系统对接认证失败")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def send_event(payload):
    result = property_request("POST", EVENT_PATH, payload.encode("utf-8"))
    ack = result.get("data", result)
    if ack.get("event_id") != json.loads(payload)["event_id"] or ack.get("status") not in {"APPLIED", "DUPLICATE", "STALE"}:
        raise ValueError("Invalid property acknowledgement")


def property_request(method, path, body=b""):
    if not config.PROPERTY_SYNC_ENABLED or len(config.PROPERTY_SYNC_SECRET) < 32:
        raise HTTPException(503, "物业对接尚未配置启用")
    base = config.PROPERTY_API_URL.rstrip("/")
    target = urlsplit(base)
    if target.scheme not in {"http", "https"} or not target.hostname or target.path not in {"", "/"} or target.query or target.fragment or target.username:
        raise ValueError("PROPERTY_API_URL must be a server origin")
    if target.scheme == "http" and not config.PROPERTY_ALLOW_HTTP:
        raise ValueError("HTTPS required unless the private-network HTTP option is explicitly enabled")
    stamp = str(int(time.time()))
    request = Request(base + path, data=body if method != "GET" else None, method=method, headers={
        "Content-Type": "application/json", "X-Integration-Key": config.PROPERTY_KEY_ID,
        "X-Integration-Timestamp": stamp,
        "X-Integration-Signature": signature(config.PROPERTY_SYNC_SECRET, stamp, method, path, body)})
    with build_opener(NoRedirect).open(request, timeout=15) as response:
        raw = response.read(4 * 1024 * 1024 + 1)
        if len(raw)>4 * 1024 * 1024:
            raise ValueError("Property response exceeds limit")
        result = json.loads(raw)
    if result.get("code", 0) != 0:
        raise ValueError("Property service rejected request")
    return result


def dispatch_pending(session_factory, sender=send_event, limit=20):
    if not config.PROPERTY_SYNC_ENABLED:
        return 0
    if len(config.PROPERTY_SYNC_SECRET) < 32:
        logger.error("物业对接缺少专用密钥，停止发送")
        return 0
    delivered = 0
    for _ in range(limit):
        token, now = str(uuid.uuid4()), utcnow()
        with session_factory() as db:
            item = db.execute(select(PropertyOutbox).where(
                PropertyOutbox.status.in_(("PENDING", "FAILED", "SENDING")),
                PropertyOutbox.available_at <= now).order_by(PropertyOutbox.available_at, PropertyOutbox.created_at)
                              .limit(1).with_for_update(skip_locked=True)).scalar_one_or_none()
            if not item:
                break
            item.status, item.lease_token = "SENDING", token
            item.available_at, item.attempts = now + timedelta(minutes=2), item.attempts + 1
            event_id, payload, attempts = item.event_id, item.payload, item.attempts
            db.commit()
        try:
            sender(payload)
            values = dict(status="DELIVERED", last_error=None, delivered_at=utcnow())
            delivered += 1
        except Exception:
            # Never expose network credentials/headers or full personal information in errors.
            values = dict(status="FAILED", last_error="发送未获确认，将自动重试", available_at=utcnow() + timedelta(seconds=min(3600, 2 ** min(attempts, 11))))
        with session_factory() as db:
            db.execute(update(PropertyOutbox).where(PropertyOutbox.event_id == event_id,
                                                    PropertyOutbox.lease_token == token).values(**values))
            db.commit()
    return delivered
