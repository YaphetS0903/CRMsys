import copy
import json
import unittest
import uuid
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from fastapi import HTTPException
from app import models
from app.property_origin import OriginEvent, apply_origin, party_profile
from app.property_models import PropertyOriginContract, PropertyOriginCustomer, PropertyOutbox, PropertyContractSelection
import test_admin_deletion as fixtures


class PropertyOriginTests(unittest.TestCase):
    def setUp(self):
        fixtures.AdminDeletionTests.setUp(self)
        self.db.add_all([models.User(id=2, username="synthetic-manager", display_name="合成负责人", password="test-only", status=1, role="manager"),
                         models.User(id=3, username="synthetic-other", display_name="其他负责人", password="test-only", status=1, role="manager")])
        self.db.commit()
    tearDown = fixtures.AdminDeletionTests.tearDown

    def event(self, **changes):
        body = {"schema_version": 1, "source": "property-main", "event_id": str(uuid.uuid4()),
            "type": "contract.archive", "aggregate_id": "200", "revision": 1,
            "occurred_at": "2026-11-13T00:00:00Z", "data": {
                "property_contract_id": 200, "property_customer_id": 100, "owner_id": 2,
                "park_id": 13, "room_ids": [101], "business_model": "LEASE", "title": "物业新增合同",
                "number": "WY200", "amount": "1234.56", "start_date": "2026-12-01", "end_date": "2027-11-30",
                "party": {"type": "PERSON", "name": "合成员工", "document_no": "synthetic-id-only",
                          "contact_name": "合成员工", "phone": "synthetic-phone", "address": "测试地址"},
                "reviewed_by": "1", "confirmed": True}}
        body["data"].update(changes)
        return body

    def apply(self, body):
        raw = json.dumps(body, ensure_ascii=False).encode()
        with patch("app.config.PROPERTY_REMOTE_SOURCE_ID", "property-main"):
            result = apply_origin(self.db, OriginEvent.model_validate(body), raw)
        self.db.commit()
        return result

    def test_new_person_archives_without_creating_payments_or_plans(self):
        old_receipts = self.db.query(models.PaymentRecord).count()
        result = self.apply(self.event())
        c = self.db.get(models.Customer, int(result["customer_id"]))
        self.assertEqual(c.follow_status, "成交")
        self.assertIsNone(c.credit_code)
        self.assertEqual(self.db.query(models.PaymentRecord).count(), old_receipts)
        self.assertEqual(self.db.query(models.PaymentPlan).count(), 2)
        self.assertEqual(json.loads(self.db.query(PropertyOriginCustomer).one().profile_json)["type"], "PERSON")
        event = json.loads(result["snapshot_payload"])
        self.assertEqual(event["data"]["contracts"][0]["amount"], "1234.56")
        self.assertEqual(event["data"]["contracts"][0]["selection"]["room_ids"], ["101"])

    def test_company_keeps_credit_and_legal_representative(self):
        body = self.event()
        body["data"]["party"].update(type="COMPANY", name="合成企业", document_no="TEST123", legal_representative="合成法人")
        result = self.apply(body)
        c = self.db.get(models.Customer, int(result["customer_id"]))
        self.assertEqual(c.credit_code, "TEST123")
        self.assertEqual(c.legal_representative, "合成法人")

    def test_lost_ack_replay_returns_same_ids_and_no_duplicate_archive(self):
        body = self.event()
        first = self.apply(body)
        again = self.apply(body)
        self.assertEqual(again["status"], "DUPLICATE")
        for key in ("contract_id", "customer_id", "snapshot_payload"):
            self.assertEqual(first[key], again[key])
        self.assertEqual(self.db.query(PropertyOriginContract).count(), 1)
        self.assertEqual(self.db.query(PropertyOutbox).count(), 1)

    def test_conflicting_replay_cannot_replace_archive(self):
        body = self.event(); self.apply(body)
        body["data"]["amount"] = "1000.00"
        with self.assertRaises(HTTPException): self.apply(body)
        self.db.rollback()
        self.assertEqual(self.db.query(PropertyOriginContract).count(), 1)

    def test_same_event_id_cannot_archive_another_contract(self):
        body = self.event(); self.apply(body)
        body["aggregate_id"] = "201"; body["data"]["property_contract_id"] = 201
        with self.assertRaises(HTTPException): self.apply(body)

    def test_existing_customer_must_be_explicit_and_same_owner(self):
        body = self.event(customer_id=11)
        with self.assertRaises(HTTPException): self.apply(body)
        self.assertEqual(self.db.query(PropertyOriginContract).count(), 0)

    def test_existing_customer_is_not_overwritten(self):
        body = self.event(customer_id=10)
        body["data"]["party"]["name"] = "Target"
        result = self.apply(body)
        self.assertEqual(result["customer_id"], "10")
        self.assertEqual(self.db.get(models.Contact, 50).name, "Target contact")
        self.assertEqual(self.db.query(models.Contact).count(), 2)

    def test_same_name_requires_explicit_matching(self):
        body = self.event(); body["data"]["party"]["name"] = "Target"
        with self.assertRaises(HTTPException): self.apply(body)

    def test_existing_contract_keeps_original_plan_and_receipt(self):
        c = self.contract
        c.start_date=date(2026,12,1); c.end_date=date(2027,11,30); c.amount=Decimal("1234.56")
        self.db.commit()
        body = self.event(customer_id=10, contract_id=20); body["data"]["party"]["name"]="Target"
        result = self.apply(body)
        self.assertEqual(result["contract_id"], "20")
        snapshot=json.loads(result["snapshot_payload"])["data"]["contracts"][0]
        self.assertEqual(len(snapshot["historical_receipts"]),1)
        self.assertEqual(snapshot["historical_receipts"][0]["amount"],"100.00")
        self.assertIsNotNone(self.db.get(models.PaymentPlan,30))

    def test_existing_contract_amount_conflict_rolls_back(self):
        body=self.event(customer_id=10,contract_id=20); body["data"]["party"]["name"]="Target"
        with self.assertRaises(HTTPException): self.apply(body)
        self.db.rollback()
        self.assertEqual(self.db.query(PropertyOriginCustomer).count(),0)
        self.assertEqual(self.db.query(PropertyOutbox).count(),0)

    def test_same_property_customer_is_reused_for_second_contract(self):
        first=self.apply(self.event())
        body=self.event(title="第二份合同"); body["aggregate_id"]="201";body["data"]["property_contract_id"]=201
        second=self.apply(body)
        self.assertEqual(first["customer_id"],second["customer_id"])
        self.assertNotEqual(first["contract_id"],second["contract_id"])

    def test_party_type_conflict_is_rejected(self):
        first=self.apply(self.event())
        body=self.event(title="第二份合同");body["aggregate_id"]="201";body["data"]["property_contract_id"]=201
        body["data"]["party"]["type"]="COMPANY"
        with self.assertRaises(HTTPException): self.apply(body)

    def test_later_error_rolls_back_all_new_business_and_outbox(self):
        body=self.event();raw=json.dumps(body).encode()
        with patch("app.config.PROPERTY_REMOTE_SOURCE_ID","property-main"):
            apply_origin(self.db,OriginEvent.model_validate(body),raw)
        self.db.rollback()
        self.assertEqual(self.db.query(PropertyOutbox).count(),0)
        self.assertEqual(self.db.query(PropertyOriginContract).count(),0)
        self.assertEqual(self.db.query(models.Contract).count(),2)

    def test_party_profile_follows_contract_owner_scope(self):
        first=self.apply(self.event());cid=int(first["contract_id"])
        self.assertEqual(party_profile(cid,self.db,self.manager)["type"],"PERSON")
        stranger=models.User(id=3,role="manager")
        with self.assertRaises(HTTPException):party_profile(cid,self.db,stranger)

    def test_invalid_room_or_period_does_not_archive(self):
        for changes in ({"room_ids":[101,101]}, {"end_date":"2025-01-01"}):
            with self.assertRaises(HTTPException): self.apply(self.event(**changes))
        self.assertEqual(self.db.query(PropertyOriginContract).count(),0)
