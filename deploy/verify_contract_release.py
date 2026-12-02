"""Exercise deployed attachment endpoints with a temporary, zero-value contract."""
import json
import secrets
from datetime import date, datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from jose import jwt

from app import models
from app.config import JWT_ALGORITHM, JWT_SECRET
from app.database import SessionLocal


def token(user):
    return jwt.encode({'sub': str(user.id), 'role': user.role,
                       'exp': datetime.now(timezone.utc) + timedelta(minutes=3)}, JWT_SECRET, algorithm=JWT_ALGORITHM)


def call(path, bearer, method='GET', body=None, content_type=None):
    headers = {'Authorization': 'Bearer ' + bearer}
    if content_type:
        headers['Content-Type'] = content_type
    req = Request('http://frontend/api' + path, data=body, headers=headers, method=method)
    with urlopen(req, timeout=30) as response:
        result = response.read()
        return json.loads(result) if 'application/json' in response.headers.get('Content-Type', '') else result


with SessionLocal() as db:
    admin = db.query(models.User).filter_by(role='admin', status=1).first()
    assert admin
    admin_token = token(admin)
    options = call('/crm/contracts/customer-options?limit=200', admin_token)
    won_ids = {row['id'] for row in options if row['follow_status'] == '成交'}
    assert won_ids, 'Expected deployed won customers in contract selection'
    print('Admin customer selector includes won customers: OK')
    manager = db.query(models.User).filter_by(role='manager', status=1).first()
    if manager:
        rows = call('/crm/contracts/customer-options?limit=200', token(manager))
        for row in rows:
            customer = db.get(models.Customer, row['id'])
            assert customer.owner_id == manager.id and customer.in_pool == 0
        print('Manager customer selector ownership: OK')
    baseline = [db.query(model).count() for model in (models.Customer, models.Contract, models.Contact, models.User)]
    cid = -secrets.randbelow(2_000_000_000) - 1
    assert db.get(models.Contract, cid) is None
    customer = db.get(models.Customer, next(iter(won_ids)))
    db.add(models.Contract(id=cid, contract_no='VERIFY-' + secrets.token_hex(6), customer_id=customer.id,
                           title='部署验证临时合同（自动清理）', amount=0, start_date=date.today(),
                           status='未开始', approval_status='已通过', owner_id=customer.owner_id,
                           dept_id=customer.dept_id, payment_template='manual'))
    db.commit()
    try:
        payload = b'%PDF-1.4\nDeployment attachment verification\n%%EOF\n'
        boundary = 'crm-deployment-' + secrets.token_hex(8)
        body = ('--' + boundary + '\r\nContent-Disposition: form-data; name="file"; filename="deployment-check.pdf"\r\nContent-Type: application/pdf\r\n\r\n').encode() + payload + ('\r\n--' + boundary + '--\r\n').encode()
        saved = call(f'/crm/contracts/{cid}/attachments', admin_token, 'POST', body, 'multipart/form-data; boundary=' + boundary)
        aid = saved['id']
        assert saved['size'] == len(payload)
        assert call(f'/crm/contracts/{cid}/attachments/{aid}', admin_token) == payload
        db.expire_all()
        assert db.get(models.ContractAttachment, aid).content == payload
        print('Actual upload, MySQL persistence and download bytes: OK')
        foreign = db.query(models.User).filter(models.User.role == 'manager', models.User.status == 1,
                                             models.User.id != customer.owner_id).first()
        if foreign:
            try:
                call(f'/crm/contracts/{cid}/attachments/{aid}', token(foreign))
                raise AssertionError('Foreign attachment download should be denied')
            except HTTPError as error:
                assert error.code == 403
            print('Foreign manager attachment access denied: OK')
        assert call(f'/crm/contracts/{cid}/attachments/{aid}', admin_token, 'DELETE')['ok']
        assert call(f'/crm/contracts/{cid}', admin_token, 'DELETE')['ok']
        print('Attachment and temporary contract deletion: OK')
    finally:
        db.rollback()
        db.expire_all()
        if db.get(models.Contract, cid):
            db.query(models.ContractAttachment).filter_by(contract_id=cid).delete(synchronize_session=False)
            db.query(models.Contract).filter_by(id=cid).delete(synchronize_session=False)
            db.commit()
    assert baseline == [db.query(model).count() for model in (models.Customer, models.Contract, models.Contact, models.User)]
    print('Business data counts unchanged:', baseline)
print('DEPLOYED_API_VERIFICATION_SUCCESS')
