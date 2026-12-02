import asyncio
import io
import unittest
from datetime import date

from fastapi import HTTPException, UploadFile
from sqlalchemy import inspect

from app import models, schemas
from app.routers.contracts import (MAX_ATTACHMENT_SIZE, contract_customer_options, create_contract,
                                  delete_attachment, delete_contract, download_attachment,
                                  list_contracts, upload_attachment)
from app.routers.customers import delete_customer
import test_admin_deletion as deletion_fixture


class ContractAttachmentTests(unittest.TestCase):
    setUp = deletion_fixture.AdminDeletionTests.setUp
    tearDown = deletion_fixture.AdminDeletionTests.tearDown

    def upload(self, cid=20, user=None, name='合同.pdf', content=b'%PDF-test-contract'):
        return asyncio.run(upload_attachment(cid, UploadFile(file=io.BytesIO(content), filename=name), self.db, user or self.manager))

    def test_customer_options_include_won_and_obey_owner_and_pool(self):
        self.customer.follow_status = '成交'
        self.db.add(models.Customer(id=12, name='Pool', in_pool=1, owner_id=2))
        self.db.commit()
        own = contract_customer_options('', 50, self.db, self.manager)
        self.assertEqual([row['id'] for row in own], [10])
        self.assertEqual(own[0]['follow_status'], '成交')
        all_rows = contract_customer_options('', 50, self.db, self.admin)
        self.assertEqual({row['id'] for row in all_rows}, {10, 11})
        self.assertEqual(contract_customer_options('Other', 50, self.db, self.manager), [])
        self.assertEqual(contract_customer_options('%', 50, self.db, self.admin), [])

    def test_can_create_contract_for_won_customer_but_not_foreign_or_pool(self):
        self.customer.follow_status = '成交'
        self.db.commit()
        data = schemas.ContractIn(customer_id=10, title='Won contract', start_date=date.today(), amount=0, status='未开始')
        created = create_contract(data, self.db, self.manager)
        self.assertEqual(created['customer_id'], 10)
        self.assertEqual(created['approval_status'], '已通过')
        data.customer_id = 11
        with self.assertRaises(HTTPException) as caught:
            create_contract(data, self.db, self.manager)
        self.assertEqual(caught.exception.status_code, 403)
        data.customer_id = 10
        self.customer.in_pool = 1
        self.db.commit()
        with self.assertRaises(HTTPException) as caught:
            create_contract(data, self.db, self.admin)
        self.assertEqual(caught.exception.status_code, 400)

    def test_optional_blank_contract_dates_are_normalized(self):
        data = schemas.ContractIn(start_date='', end_date='')
        self.assertIsNone(data.start_date)
        self.assertIsNone(data.end_date)

    def test_upload_list_download_unicode_filename_and_persistent_bytes(self):
        metadata = self.upload()
        aid = metadata['id']
        self.db.expunge_all()
        saved = self.db.get(models.ContractAttachment, aid)
        self.assertIn('content', inspect(saved).unloaded)
        self.assertEqual(list_contracts('', '', self.db, self.manager)[0]['attachments'][0]['filename'], '合同.pdf')
        self.assertIn('content', inspect(saved).unloaded)
        response = download_attachment(20, aid, self.db, self.manager)
        self.assertEqual(response.body, b'%PDF-test-contract')
        self.assertIn('filename*=UTF-8', response.headers['content-disposition'])
        self.assertEqual(response.headers['cache-control'], 'no-store')

    def test_manager_cannot_read_upload_or_delete_foreign_attachment(self):
        saved = self.upload(21, self.admin)
        for operation in (
            lambda: self.upload(21),
            lambda: download_attachment(21, saved['id'], self.db, self.manager),
            lambda: delete_attachment(21, saved['id'], self.db, self.manager),
        ):
            with self.assertRaises(HTTPException) as caught:
                operation()
            self.assertEqual(caught.exception.status_code, 403)

    def test_download_and_delete_cannot_cross_contract_ids(self):
        saved = self.upload(21, self.admin)
        for operation in (
            lambda: download_attachment(20, saved['id'], self.db, self.admin),
            lambda: delete_attachment(20, saved['id'], self.db, self.admin),
        ):
            with self.assertRaises(HTTPException) as caught:
                operation()
            self.assertEqual(caught.exception.status_code, 404)
        self.assertIsNotNone(self.db.get(models.ContractAttachment, saved['id']))

    def test_empty_unsupported_and_oversized_files_rejected(self):
        for name, content in [('empty.pdf', b''), ('bad.exe', b'bad'), ('big.pdf', b'x' * (MAX_ATTACHMENT_SIZE + 1))]:
            with self.subTest(name=name), self.assertRaises(HTTPException) as caught:
                self.upload(name=name, content=content)
            self.assertEqual(caught.exception.status_code, 400)
        self.assertEqual(self.db.query(models.ContractAttachment).count(), 0)

    def test_delete_attachment_keeps_contract_and_other_attachments(self):
        saved = self.upload()
        other = self.upload(name='other.docx', content=b'other')
        delete_attachment(20, saved['id'], self.db, self.manager)
        self.assertIsNone(self.db.get(models.ContractAttachment, saved['id']))
        self.assertIsNotNone(self.db.get(models.ContractAttachment, other['id']))
        self.assertIsNotNone(self.db.get(models.Contract, 20))

    def test_delete_contract_removes_only_its_attachments(self):
        saved = self.upload()
        other = self.upload(21, self.admin)
        delete_contract(20, self.db, self.admin)
        self.assertIsNone(self.db.get(models.ContractAttachment, saved['id']))
        self.assertIsNotNone(self.db.get(models.ContractAttachment, other['id']))

    def test_delete_customer_removes_contract_attachments(self):
        saved = self.upload()
        other = self.upload(21, self.admin)
        self.customer.follow_status = '成交'
        self.db.commit()
        delete_customer(10, self.db, self.admin)
        self.assertIsNone(self.db.get(models.ContractAttachment, saved['id']))
        self.assertIsNotNone(self.db.get(models.ContractAttachment, other['id']))
