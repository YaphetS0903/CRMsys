"""Actual MySQL concurrency and large snapshot checks; only an isolated QA URL is allowed."""
import json
import os
import re
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from app import models, schemas
from app.database import Base
from app.property_models import PropertyOutbox, PropertyHandoff
from app.property_sync import queue_customer_snapshot
from app.routers.payments import create_record


@unittest.skipUnless(os.getenv("CRM_PROPERTY_TEST_MYSQL_URL"), "isolated MySQL QA URL required")
class PropertyMySQLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        url=make_url(os.environ["CRM_PROPERTY_TEST_MYSQL_URL"])
        if url.host != "127.0.0.1" or url.port != 3317 or not re.fullmatch(r"qa_crm_[0-9]+_source",url.database or ""):
            raise RuntimeError("Refusing non-isolated database")
        cls.engine=create_engine(url,pool_pre_ping=True)
        Base.metadata.create_all(cls.engine)
        cls.factory=sessionmaker(bind=cls.engine,autoflush=False)

    @classmethod
    def tearDownClass(cls): cls.engine.dispose()

    def setUp(self):
        with self.engine.begin() as connection:
            for table in reversed(Base.metadata.sorted_tables):connection.execute(table.delete())
        with self.factory() as db:
            db.add_all([
                models.User(id=2,username="synthetic-manager",password="not-a-login-credential",display_name="合成招商",role="manager"),
                models.Customer(id=10,name="合成并发客户",follow_status="成交",owner_id=2),
                models.Contract(id=20,customer_id=10,title="合成合同",amount=10000,owner_id=2,approval_status="已通过"),
            ]);db.commit()

    def test_two_partial_receipts_preserve_both_records_in_latest_event(self):
        with self.factory() as db:
            db.add(models.PaymentPlan(id=30,customer_id=10,contract_id=20,plan_amount=1,paid_amount=0,owner_id=2,plan_date=date(2026,11,1)));db.commit()
        def pay(_):
            with self.factory() as db:
                return create_record(schemas.PaymentRecordIn(plan_id=30,amount="0.10"),db,db.get(models.User,2))
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(len(list(pool.map(pay,range(2)))),2)
        with self.factory() as db:
            self.assertEqual(db.get(models.PaymentPlan,30).paid_amount,Decimal("0.20"))
            handoff=db.get(PropertyHandoff,10)
            self.assertEqual(handoff.revision,2)
            event=json.loads(db.get(PropertyOutbox,handoff.last_event_id).payload)
            self.assertEqual(len(event["data"]["contracts"][0]["historical_receipts"]),2)

    def test_snapshot_larger_than_mysql_text_limit_is_not_lost(self):
        with self.factory() as db:
            db.add_all([models.PaymentPlan(id=1000+i,customer_id=10,contract_id=20,phase="合成付款阶段"+str(i),plan_amount=10,paid_amount=0,owner_id=2,plan_date=date(2026,11,1)) for i in range(1000)])
            queue_customer_snapshot(db,10);db.commit()
            payload=db.query(PropertyOutbox).one().payload
            self.assertGreater(len(payload.encode()),65535)
            self.assertEqual(len(json.loads(payload)["data"]["contracts"][0]["plans"]),1000)

    def test_concurrent_origin_replay_creates_one_contract_and_outbox(self):
        from unittest.mock import patch
        from app.property_origin import OriginEvent, apply_origin
        from app.property_models import PropertyOriginContract, PropertyOriginCustomer
        import uuid
        body={"schema_version":1,"source":"property-main","event_id":str(uuid.uuid4()),"type":"contract.archive","aggregate_id":"200","revision":1,"occurred_at":"2026-11-13T00:00:00Z","data":{"property_contract_id":200,"property_customer_id":100,"owner_id":2,"park_id":13,"room_ids":[101],"business_model":"LEASE","title":"合成反向归档合同","amount":"1234.56","start_date":"2026-12-01","end_date":"2027-11-30","party":{"type":"PERSON","name":"合成新签约人","contact_name":"合成联系人","phone":"synthetic-only"},"reviewed_by":"1","confirmed":True}}
        raw=json.dumps(body,ensure_ascii=False).encode()
        event=OriginEvent.model_validate(body)
        def archive(_):
            with self.factory() as db:
                result=apply_origin(db,event,raw);db.commit();return result
        with patch("app.config.PROPERTY_REMOTE_SOURCE_ID","property-main"):
            with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(archive,range(2)))
        self.assertEqual({r["status"] for r in results},{"APPLIED","DUPLICATE"})
        self.assertEqual(results[0]["contract_id"],results[1]["contract_id"])
        with self.factory() as db:
            self.assertEqual(db.query(PropertyOriginContract).count(),1)
            self.assertEqual(db.query(PropertyOriginCustomer).count(),1)
            self.assertEqual(db.query(PropertyOutbox).count(),1)
            self.assertEqual(db.query(models.PaymentRecord).count(),0)



if __name__=="__main__": unittest.main()
