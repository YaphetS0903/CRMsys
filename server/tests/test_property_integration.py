import asyncio
import hashlib
import json
import unittest
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy.orm import sessionmaker
from starlette.requests import Request
from app import config, models, property_sync, schemas
from app.property_models import PropertyHandoff, PropertyOutbox, PropertyFinanceMirror, PropertyInbox
from app.property_sync import queue_customer_snapshot, dispatch_pending, signature, verify_request, require_crm_finance_write
from app.routers.property_integration import receive_finance, property_finance, save_selection, SelectionIn, resynchronize
from app.routers.payments import create_record, create_plan
from app.routers.contracts import create_contract, delete_contract
import test_admin_deletion as fixtures


class PropertyIntegrationTests(unittest.TestCase):
    setUp = fixtures.AdminDeletionTests.setUp
    tearDown = fixtures.AdminDeletionTests.tearDown

    def won(self):
        self.customer.follow_status = "成交"
        self.contract.amount = Decimal("1000.00")
        self.db.get(models.PaymentPlan, 30).plan_amount = Decimal("1000.00")
        self.db.get(models.PaymentPlan, 30).paid_amount = Decimal("100.00")
        self.db.get(models.PaymentPlan, 30).owner_id = self.manager.id
        self.db.commit()

    def test_deal_without_contract_is_still_queued(self):
        self.won()
        self.db.query(models.Contract).filter_by(customer_id=10).delete()
        queue_customer_snapshot(self.db, 10)
        self.db.commit()
        event = json.loads(self.db.query(PropertyOutbox).one().payload)
        self.assertEqual(event["data"]["customer"]["id"], "10")
        self.assertEqual(event["data"]["contracts"], [])

    def test_rollback_removes_business_and_event(self):
        self.customer.follow_status = "成交"
        queue_customer_snapshot(self.db, 10)
        self.db.rollback()
        self.assertEqual(self.db.get(models.Customer, 10).follow_status, "初访")
        self.assertEqual(self.db.query(PropertyOutbox).count(), 0)
        self.assertEqual(self.db.query(PropertyHandoff).count(), 0)

    def test_unchanged_snapshot_is_not_requeued_but_financial_change_is(self):
        self.won()
        queue_customer_snapshot(self.db, 10)
        self.db.commit()
        queue_customer_snapshot(self.db, 10)
        self.db.commit()
        self.assertEqual(self.db.query(PropertyOutbox).count(), 1)
        self.db.get(models.PaymentPlan, 30).plan_date = date(2026, 12, 1)
        queue_customer_snapshot(self.db, 10)
        self.db.commit()
        self.assertEqual(self.db.get(PropertyHandoff, 10).revision, 2)
        self.assertEqual(self.db.query(PropertyOutbox).count(), 2)

    def test_actual_historical_records_not_cached_paid_total_are_sent(self):
        self.won()
        self.db.get(models.PaymentPlan, 30).paid_amount = 999
        queue_customer_snapshot(self.db, 10)
        self.db.commit()
        c = json.loads(self.db.query(PropertyOutbox).one().payload)["data"]["contracts"][0]
        self.assertEqual(c["historical_receipts"][0]["amount"], "100.00")
        self.assertNotIn("paid_amount", c["plans"][0])

    def test_handed_off_contract_cannot_be_deleted_even_by_admin(self):
        self.won()
        queue_customer_snapshot(self.db, 10)
        self.db.commit()
        with self.assertRaises(HTTPException) as caught:
            delete_contract(20, self.db, self.admin)
        self.assertEqual(caught.exception.status_code, 409)

    def test_new_contract_defaults_to_manual_stages(self):
        result = create_contract(schemas.ContractIn(customer_id=10, title="自定阶段", amount="100.01", start_date=date(2026, 12, 1)), self.db, self.manager)
        self.assertEqual(result["payment_plans_created"], 0)
        self.assertEqual(result["payment_template"], "manual")

    def test_decimal_partial_payments_do_not_accumulate_float_error(self):
        self.won()
        plan = self.db.get(models.PaymentPlan, 30)
        plan.plan_amount, plan.paid_amount = Decimal("100.30"), Decimal("100.00")
        self.db.commit()
        for _ in range(3):
            create_record(schemas.PaymentRecordIn(plan_id=30, amount="0.10"), self.db, self.manager)
        self.assertEqual(self.db.get(models.PaymentPlan, 30).paid_amount, Decimal("100.30"))
        with self.assertRaises(HTTPException):
            create_record(schemas.PaymentRecordIn(plan_id=30, amount="0.01"), self.db, self.manager)

    def test_finance_cutover_blocks_old_writes_and_can_be_configured(self):
        with patch.object(config, "PROPERTY_FINANCE_AUTHORITY", True):
            require_crm_finance_write(date(2026, 11, 30))
            with self.assertRaises(HTTPException):
                require_crm_finance_write(date(2026, 12, 1))
            with patch("app.property_sync.date") as clock:
                clock.today.return_value = date(2026, 12, 1)
                with self.assertRaises(HTTPException):
                    create_record(schemas.PaymentRecordIn(plan_id=30, amount="0.10"), self.db, self.manager)

    def test_failed_delivery_is_persisted_and_retried(self):
        self.won()
        queue_customer_snapshot(self.db, 10)
        self.db.commit()
        factory = sessionmaker(bind=self.engine, autoflush=False)
        with patch.object(config, "PROPERTY_SYNC_ENABLED", True), patch.object(config, "PROPERTY_SYNC_SECRET", "s" * 32):
            def offline(_): raise TimeoutError("must not log credentials")
            self.assertEqual(dispatch_pending(factory, sender=offline), 0)
            self.db.expire_all()
            item = self.db.query(PropertyOutbox).one()
            self.assertEqual(item.status, "FAILED")
            self.assertNotIn("credentials", item.last_error)
            item.available_at = datetime.utcnow() - timedelta(seconds=1)
            self.db.commit()
            received = []
            self.assertEqual(dispatch_pending(factory, sender=lambda payload: received.append(json.loads(payload))), 1)
            self.assertEqual(len(received), 1)
            self.db.expire_all()
            self.assertEqual(self.db.query(PropertyOutbox).one().attempts, 2)
            self.assertEqual(dispatch_pending(factory, sender=lambda _: self.fail("already delivered")), 0)

    def test_abandoned_lease_recovers_with_same_event_id(self):
        self.won()
        queue_customer_snapshot(self.db, 10)
        self.db.commit()
        item = self.db.query(PropertyOutbox).one()
        item.status, item.available_at = "SENDING", datetime.utcnow() - timedelta(minutes=1)
        self.db.commit()
        with patch.object(config, "PROPERTY_SYNC_ENABLED", True), patch.object(config, "PROPERTY_SYNC_SECRET", "s" * 32):
            sent=[]
            dispatch_pending(sessionmaker(bind=self.engine), sender=lambda payload: sent.append(json.loads(payload)))
            self.assertEqual(sent[0]["event_id"], item.event_id)

    def test_authentication_checks_path_timestamp_body_and_disabled_state(self):
        body = '{"name":"合成客户"}'.encode()
        headers = {"x-integration-key": "crm-main", "x-integration-timestamp": "1794451200"}
        headers["x-integration-signature"] = signature("s" * 32, headers["x-integration-timestamp"], "POST", "/test", body)
        with patch.object(config, "PROPERTY_SYNC_ENABLED", True), patch.object(config, "PROPERTY_SYNC_SECRET", "s" * 32):
            verify_request(headers, "POST", "/test", body, now=1794451200)
            for path, value, now in [("/other",body,1794451200),("/test",b"changed",1794451200),("/test",body,1794451501)]:
                with self.assertRaises(HTTPException):verify_request(headers,"POST",path,value,now=now)
        with patch.object(config,"PROPERTY_SYNC_ENABLED",False):
            with self.assertRaises(HTTPException):verify_request(headers,"POST","/test",body,now=1794451200)

    def finance_event(self, revision=1):
        return dict(schema_version=1, source="property-main", event_id=str(uuid.uuid4()), type="contract.finance_snapshot", aggregate_id="20", revision=revision,
                    occurred_at="2026-11-12T00:00:00Z", data=dict(customer_id="10", contract_id="20", property_contract_id="200", as_of="2026-11-12", period="2026-11",
                    summary=dict(contract_total="1000.00", current_due="100.00", cumulative_due="100.00", received="50.00", unpaid="50.00", overdue="0.00", deposit_due="100.00", deposit_received="0.00")))

    def receive(self, event):
        body=json.dumps(event).encode()
        delivered=False
        async def receive():
            nonlocal delivered
            if delivered:return {"type":"http.disconnect"}
            delivered=True
            return {"type":"http.request","body":body,"more_body":False}
        request=Request({"type":"http","method":"POST","path":"/api/integration/property/events","headers":[]},receive)
        with patch("app.routers.property_integration.verify_request"):
            return asyncio.run(receive_finance(request,self.db))

    def test_duplicate_and_out_of_order_finance_snapshots_do_not_double_count(self):
        event=self.finance_event(2)
        self.assertEqual(self.receive(event)["status"],"APPLIED")
        self.assertEqual(self.receive(event)["status"],"DUPLICATE")
        self.assertEqual(self.receive(self.finance_event(1))["status"],"STALE")
        self.assertEqual(self.db.get(PropertyFinanceMirror,20).revision,2)
        self.assertEqual(self.db.query(PropertyInbox).count(),2)
        self.assertEqual(self.db.query(models.PaymentRecord).count(),2) # original history untouched

    def test_conflicting_event_payload_and_mismatched_customer_rejected(self):
        event=self.finance_event()
        self.receive(event)
        event["data"]["summary"]["received"]="51.00"
        with self.assertRaises(HTTPException):self.receive(event)
        event=self.finance_event(2);event["data"]["customer_id"]="11"
        with self.assertRaises(HTTPException):self.receive(event)
        self.assertEqual(self.db.get(PropertyFinanceMirror,20).revision,1)

    def test_salesperson_cannot_read_another_contracts_financials(self):
        self.receive(self.finance_event())
        self.assertEqual(len(property_finance(self.db,self.manager)),1)
        self.manager.id=99
        self.assertEqual(property_finance(self.db,self.manager),[])

    def test_existing_won_customer_can_be_bootstrapped_without_duplicate_events(self):
        self.won()
        result=resynchronize(10,self.db,self.admin)
        self.assertEqual(result["status"],"PENDING")
        resynchronize(10,self.db,self.admin)
        self.assertEqual(self.db.query(PropertyOutbox).count(),1)

    def test_resync_delivers_notes_missing_from_existing_snapshot(self):
        self.won()
        notes = "首期租金：254901.86 元\n末三个月免租金及物业费"
        self.contract.latest = notes
        self.contract.amount = Decimal("0.00")
        self.db.get(models.PaymentPlan, 30).plan_amount = Decimal("0.00")
        snapshot = property_sync.snapshot

        def legacy_snapshot(db, customer):
            data = snapshot(db, customer)
            for contract in data["contracts"]:
                contract.pop("notes", None)
            return data

        with patch.object(property_sync, "snapshot", legacy_snapshot):
            first = resynchronize(10, self.db, self.admin)
        updated = resynchronize(10, self.db, self.admin)
        self.assertNotEqual(first["event_id"], updated["event_id"])
        previous = json.loads(self.db.get(PropertyOutbox, first["event_id"]).payload)["data"]["contracts"][0]
        current = json.loads(self.db.get(PropertyOutbox, updated["event_id"]).payload)["data"]["contracts"][0]
        self.assertEqual(previous["amount"], "0.00")
        self.assertEqual(current, {**previous, "notes": notes})
        self.assertEqual(resynchronize(10, self.db, self.admin)["event_id"], updated["event_id"])

    def test_selection_rejects_foreign_park_rooms_and_respects_contract_owner(self):
        self.won()
        remote={"parks":[{"id":"13","name":"天瑞"}],"rooms":[{"id":"101","park_id":"13"},{"id":"102","park_id":"14"}]}
        with patch("app.routers.property_integration.catalog_data",return_value=remote):
            with self.assertRaises(HTTPException):
                save_selection(20,SelectionIn(park_id=13,business_model="LEASE",party_type="COMPANY",room_ids=[102]),self.db,self.manager)
            save_selection(20,SelectionIn(park_id=13,business_model="LEASE",party_type="COMPANY",room_ids=[101]),self.db,self.manager)
            event=json.loads(self.db.query(PropertyOutbox).one().payload)
            self.assertEqual(event["data"]["contracts"][0]["selection"]["room_ids"],["101"])
            with self.assertRaises(HTTPException):
                save_selection(21,SelectionIn(park_id=13,business_model="SALE",party_type="PERSON"),self.db,self.manager)

    def test_financial_callback_cannot_rebind_existing_property_contract(self):
        self.receive(self.finance_event())
        event=self.finance_event(2);event["data"]["property_contract_id"]="201"
        with self.assertRaises(HTTPException):self.receive(event)
        self.assertEqual(self.db.get(PropertyFinanceMirror,20).revision,1)


if __name__ == "__main__": unittest.main()
