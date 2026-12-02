"""Synthetic cross-language fixture producer/receiver. Never connects to the CRM DB."""
import asyncio
import json
import sys
import time
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import BigInteger, create_engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from starlette.requests import Request
from app import config, models
from app.database import Base
from app.property_models import PropertyOutbox, PropertyContractSelection, PropertyFinanceMirror
from app.property_sync import queue_customer_snapshot, signature
from app.routers.property_integration import receive_finance


@compiles(BigInteger, "sqlite")
def integer_on_sqlite(element, compiler, **kw): return "INTEGER"


engine = create_engine("sqlite:///:memory:")
Base.metadata.create_all(engine)
with sessionmaker(bind=engine, autoflush=False)() as db:
    db.add_all([
        models.Customer(id=10, name="合成制造有限公司", customer_no="QA-C10", follow_status="成交", owner_id=2),
        models.Contract(id=20, customer_id=10, contract_no="QA-HT20", title="合成厂房租赁", amount=1000, start_date=date(2026,11,1), approval_status="已通过"),
        models.PaymentPlan(id=30, customer_id=10, contract_id=20, phase="自定第一阶段", plan_date=date(2026,11,1), plan_amount=1000, paid_amount=100),
        models.PaymentRecord(id=40, customer_id=10, contract_id=20, plan_id=30, amount=100, received_at=date(2026,11,5), reference="SYNTHETIC-ONLY"),
        PropertyContractSelection(contract_id=20, park_id=13, business_model="LEASE", party_type="COMPANY", room_ids_json='["101"]', updated_by=2),
    ])
    db.commit()
    if sys.argv[1] == "emit":
        with patch.object(config, "PROPERTY_SOURCE_ID", "crm-main"):
            queue_customer_snapshot(db,10)
        db.commit()
        Path(sys.argv[2]).write_text(db.query(PropertyOutbox).one().payload,encoding="utf-8")
        print("Synthetic CRM payload exported")
    elif sys.argv[1] == "receive":
        body=Path(sys.argv[2]).read_bytes();stamp=str(int(time.time()));secret="synthetic-cross-language-credential-20261112"
        headers={"x-integration-key":"crm-main","x-integration-timestamp":stamp,
                 "x-integration-signature":signature(secret,stamp,"POST","/api/integration/property/events",body)}
        consumed=False
        async def stream():
            global consumed
            if consumed:return {"type":"http.disconnect"}
            consumed=True
            return {"type":"http.request","body":body,"more_body":False}
        request=Request({"type":"http","method":"POST","path":"/api/integration/property/events","headers":[(k.encode(),v.encode()) for k,v in headers.items()]},stream)
        with patch.object(config,"PROPERTY_SYNC_ENABLED",True),patch.object(config,"PROPERTY_SYNC_SECRET",secret),patch.object(config,"PROPERTY_KEY_ID","crm-main"),patch.object(config,"PROPERTY_REMOTE_SOURCE_ID","property-main"):
            assert asyncio.run(receive_finance(request,db))["status"] == "APPLIED"
        data=json.loads(db.get(PropertyFinanceMirror,20).payload)
        assert data["summary"]["received"] == "100.00"
        assert data["summary"]["unpaid"] == "200.00"
        assert data["summary"]["deposit_received"] == "10.00"
        assert db.query(models.PaymentRecord).count() == 1
        print("Java finance payload authenticated and received; historical ledger untouched")
    else:
        raise ValueError("Use emit or receive")
engine.dispose()
