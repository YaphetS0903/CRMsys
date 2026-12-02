from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..property_models import PropertyContractSelection
from ..property_sync import verify_request

router = APIRouter()
CATALOG_PATH = '/api/integration/property/contract-catalog'


class CatalogQuery(BaseModel):
    model_config = ConfigDict(extra='forbid')

    park_ids: list[int] = Field(max_length=2000)
    include_unassigned: bool = False
    search: str = Field(default='', max_length=128)
    page: int = Field(default=1, ge=1, le=100000)


def contract_catalog(db: Session, scope: CatalogQuery):
    contract = models.Contract
    customer = models.Customer
    selection = PropertyContractSelection
    attachment = models.ContractAttachment
    parked = selection.park_id.in_(scope.park_ids)
    if scope.include_unassigned:
        parked = or_(parked, selection.contract_id.is_(None))
    query = (db.query(contract, customer.name, selection.park_id, selection.business_model)
             .outerjoin(customer, customer.id == contract.customer_id)
             .outerjoin(selection, selection.contract_id == contract.id)
             .filter(parked))
    if scope.search:
        query = query.filter(or_(*(field.contains(scope.search, autoescape=True)
                                  for field in (contract.contract_no, contract.title, customer.name))))
    total = query.count()
    rows = query.order_by(contract.id.desc()).offset((scope.page - 1) * 20).limit(20).all()
    attachments = {}
    if rows:
        for contract_id, filename in (db.query(attachment.contract_id, attachment.filename)
                                      .filter(attachment.contract_id.in_([row[0].id for row in rows]))
                                      .order_by(attachment.id)):
            attachments.setdefault(contract_id, []).append(filename)
    return {'total': total, 'items': [
        {'id': str(row.id), 'number': row.contract_no, 'title': row.title,
         'customerName': customer_name, 'amount': str(row.amount) if row.amount is not None else None,
         'startDate': str(row.start_date or ''), 'endDate': str(row.end_date or ''),
         'createdDate': row.create_time.date().isoformat() if row.create_time else None,
         'status': row.status, 'approvalStatus': row.approval_status,
         'parkId': str(park_id) if park_id is not None else None, 'businessModel': business_model,
         'notes': row.latest, 'attachments': attachments.get(row.id, [])}
        for row, customer_name, park_id, business_model in rows]}


@router.post(CATALOG_PATH)
async def read_contract_catalog(request: Request, db: Session = Depends(get_db)):
    body = await request.body()
    if len(body) > 64000:
        raise HTTPException(413, '查询范围过大')
    verify_request(request.headers, 'POST', CATALOG_PATH, body)
    try:
        scope = CatalogQuery.model_validate_json(body)
    except ValidationError as exc:
        raise HTTPException(422, '合同查询参数无效') from exc
    # Use a worker thread for the synchronous SQLAlchemy session.
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(contract_catalog, db, scope)
