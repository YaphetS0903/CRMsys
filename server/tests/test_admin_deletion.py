import unittest
from datetime import date

from fastapi import HTTPException
from sqlalchemy import BigInteger, create_engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker

from app import models
from app.database import Base
from app.routers.contracts import delete_contract
from app.routers.customers import delete_customer


@compiles(BigInteger, "sqlite")
def sqlite_big_integer(element, compiler, **kw):
    # SQLite requires INTEGER for automatically generated audit-log identifiers.
    return "INTEGER"


class AdminDeletionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine, autoflush=False)()
        self.admin = models.User(id=1, username="admin", display_name="Admin", role="admin")
        self.manager = models.User(id=2, username="manager", display_name="Manager", role="manager")
        self.customer = models.Customer(id=10, name="Target", owner_id=2, in_pool=0)
        self.other_customer = models.Customer(id=11, name="Unrelated", owner_id=3)
        self.contract = models.Contract(id=20, customer_id=10, title="Target contract", owner_id=2,
                                        approval_status="已通过")
        self.other_contract = models.Contract(id=21, customer_id=11, title="Unrelated contract", owner_id=3)
        self.db.add_all([
            self.customer, self.other_customer, self.contract, self.other_contract,
            models.PaymentPlan(id=30, customer_id=10, contract_id=20),
            models.PaymentPlan(id=31, customer_id=11, contract_id=21),
            models.PaymentRecord(id=40, customer_id=10, contract_id=20, plan_id=30, amount=100),
            models.PaymentRecord(id=41, customer_id=11, contract_id=21, plan_id=31, amount=200),
            models.Contact(id=50, customer_id=10, name="Target contact"),
            models.Contact(id=51, customer_id=11, name="Unrelated contact"),
            models.Followup(id=60, customer_id=10), models.Followup(id=61, customer_id=11),
            models.Visit(id=70, customer_id=10), models.Visit(id=71, customer_id=11),
            models.RecallWarningLog(id=80, customer_id=10, due_date=date(2026, 10, 28), recipient="a@example.com"),
            models.RecallWarningLog(id=81, customer_id=11, due_date=date(2026, 10, 28), recipient="b@example.com"),
        ])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def assert_customer_deleted(self):
        self.db.expire_all()
        for model, target_id, other_id in [
            (models.Customer, 10, 11), (models.Contract, 20, 21),
            (models.PaymentPlan, 30, 31), (models.PaymentRecord, 40, 41),
            (models.Contact, 50, 51), (models.Followup, 60, 61),
            (models.Visit, 70, 71), (models.RecallWarningLog, 80, 81),
        ]:
            self.assertIsNone(self.db.get(model, target_id))
            self.assertIsNotNone(self.db.get(model, other_id))
        log = self.db.query(models.AuditLog).one()
        self.assertEqual(log.user_id, 1)
        self.assertEqual(log.action, "删除客户")

    def test_admin_deletes_won_customer_and_related_data(self):
        self.customer.follow_status = "成交"
        self.db.commit()
        self.assertEqual(delete_customer(10, self.db, self.admin), {"ok": True})
        self.assert_customer_deleted()

    def test_admin_deletes_pool_customer_and_related_data(self):
        self.customer.in_pool = 1
        self.db.commit()
        delete_customer(10, self.db, self.admin)
        self.assert_customer_deleted()

    def test_manager_cannot_delete_own_won_or_pool_customer(self):
        for in_pool, status in [(0, "成交"), (1, "初访")]:
            with self.subTest(in_pool=in_pool, status=status):
                self.customer.in_pool = in_pool
                self.customer.follow_status = status
                self.db.commit()
                with self.assertRaises(HTTPException) as caught:
                    delete_customer(10, self.db, self.manager)
                self.assertEqual(caught.exception.status_code, 403)
                self.assertIsNotNone(self.db.get(models.Customer, 10))
                self.assertIsNotNone(self.db.get(models.PaymentRecord, 40))
                self.assertEqual(self.db.query(models.AuditLog).count(), 0)

    def test_manager_can_still_delete_own_active_customer(self):
        self.assertEqual(delete_customer(10, self.db, self.manager), {"ok": True})
        self.assertIsNone(self.db.get(models.Customer, 10))

    def test_manager_cannot_delete_another_managers_customer(self):
        with self.assertRaises(HTTPException) as caught:
            delete_customer(11, self.db, self.manager)
        self.assertEqual(caught.exception.status_code, 403)

    def test_admin_deletes_approved_contract_and_only_its_payments(self):
        self.assertEqual(delete_contract(20, self.db, self.admin), {"ok": True})
        self.db.expire_all()
        for model, target_id, other_id in [
            (models.Contract, 20, 21), (models.PaymentPlan, 30, 31), (models.PaymentRecord, 40, 41),
        ]:
            self.assertIsNone(self.db.get(model, target_id))
            self.assertIsNotNone(self.db.get(model, other_id))
        self.assertIsNotNone(self.db.get(models.Customer, 10))
        self.assertIsNotNone(self.db.get(models.Contact, 50))
        self.assertEqual(self.db.query(models.AuditLog).one().action, "删除合同")

    def test_manager_cannot_delete_own_approved_contract(self):
        with self.assertRaises(HTTPException) as caught:
            delete_contract(20, self.db, self.manager)
        self.assertEqual(caught.exception.status_code, 403)
        self.assertIsNotNone(self.db.get(models.PaymentRecord, 40))

    def test_manager_can_still_delete_own_draft_or_rejected_contract(self):
        for contract_id, status in [(20, "草稿"), (21, "已驳回")]:
            with self.subTest(status=status):
                contract = self.db.get(models.Contract, contract_id)
                contract.owner_id = 2
                contract.approval_status = status
                self.db.commit()
                self.assertEqual(delete_contract(contract_id, self.db, self.manager), {"ok": True})

    def test_manager_cannot_delete_another_managers_draft_contract(self):
        self.other_contract.approval_status = "草稿"
        self.db.commit()
        with self.assertRaises(HTTPException) as caught:
            delete_contract(21, self.db, self.manager)
        self.assertEqual(caught.exception.status_code, 403)

    def test_missing_records_return_not_found(self):
        for delete in [delete_customer, delete_contract]:
            with self.subTest(delete=delete.__name__):
                with self.assertRaises(HTTPException) as caught:
                    delete(999, self.db, self.admin)
                self.assertEqual(caught.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
