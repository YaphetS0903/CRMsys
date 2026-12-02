from sqlalchemy import (BigInteger, Column, Date, DateTime, Integer, LargeBinary, Numeric,
                        String, Text, UniqueConstraint, func)
from sqlalchemy.dialects.mysql import LONGBLOB
from sqlalchemy.orm import deferred

from .database import Base


class NumberSequence(Base):
    __tablename__ = "sys_number_sequence"
    prefix = Column(String(16), primary_key=True)
    current_value = Column(BigInteger, nullable=False, default=0)


class SystemSetting(Base):
    __tablename__ = "sys_setting"
    key = Column(String(64), primary_key=True)
    value = Column(String(255), nullable=False)
    update_time = Column(DateTime, server_default=func.now(), onupdate=func.now())


class AuditLog(Base):
    __tablename__ = "sys_audit_log"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger)
    username = Column(String(64))
    display_name = Column(String(64))
    module = Column(String(32), nullable=False)
    action = Column(String(64), nullable=False)
    target = Column(String(255))
    detail = Column(Text)
    ip_address = Column(String(64))
    create_time = Column(DateTime, server_default=func.now())


class RecallWarningLog(Base):
    __tablename__ = "crm_recall_warning_log"
    __table_args__ = (UniqueConstraint("customer_id", "due_date", "recipient", name="uq_recall_warning"),)
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    customer_id = Column(BigInteger, nullable=False)
    due_date = Column(Date, nullable=False)
    recipient = Column(String(128), nullable=False)
    sent_at = Column(DateTime, server_default=func.now())


class Dept(Base):
    __tablename__ = "sys_dept"
    id = Column(BigInteger, primary_key=True)
    name = Column(String(64), nullable=False)
    status = Column(Integer, default=1)


class User(Base):
    __tablename__ = "sys_user"
    id = Column(BigInteger, primary_key=True)
    username = Column(String(64), unique=True, nullable=False)
    password = Column(String(128), nullable=False)
    display_name = Column(String(64), nullable=False)
    dept_id = Column(BigInteger, default=0)
    role = Column(String(16), default="manager")  # admin / manager
    phone = Column(String(32))
    email = Column(String(128))
    status = Column(Integer, default=1)
    create_time = Column(DateTime, server_default=func.now())


class Customer(Base):
    __tablename__ = "crm_customer"
    id = Column(BigInteger, primary_key=True)
    customer_no = Column(String(32), unique=True)
    name = Column(String(128), nullable=False)
    type = Column(String(8), default="B")
    follow_status = Column(String(16), default="初访")
    source = Column(String(32))
    industry = Column(String(64))
    legal_representative = Column(String(64))
    credit_code = Column(String(18))
    area = Column(Numeric(10, 2), default=0)
    owner_id = Column(BigInteger)
    dept_id = Column(BigInteger)
    in_pool = Column(Integer, default=0)
    latest_follow = Column(String(255))
    next_follow_at = Column(Date)
    approval_status = Column(String(16), default="已通过")
    create_time = Column(DateTime, server_default=func.now())


class Contact(Base):
    __tablename__ = "crm_contact"
    id = Column(BigInteger, primary_key=True)
    customer_id = Column(BigInteger, nullable=False)
    name = Column(String(64), nullable=False)
    title = Column(String(64))
    phone = Column(String(32))
    mobile = Column(String(32))
    email = Column(String(128))
    is_primary = Column(Integer, default=0)
    owner_id = Column(BigInteger)
    dept_id = Column(BigInteger)
    create_time = Column(DateTime, server_default=func.now())


class Followup(Base):
    __tablename__ = "crm_followup"
    id = Column(BigInteger, primary_key=True)
    customer_id = Column(BigInteger, nullable=False)
    type = Column(String(16), default="电话")
    content = Column(Text)
    follow_time = Column(DateTime)
    next_at = Column(Date)
    owner_id = Column(BigInteger)
    dept_id = Column(BigInteger)
    create_time = Column(DateTime, server_default=func.now())


class Contract(Base):
    __tablename__ = "crm_contract"
    id = Column(BigInteger, primary_key=True)
    contract_no = Column(String(32), unique=True)
    customer_id = Column(BigInteger, nullable=False)
    title = Column(String(128), nullable=False)
    amount = Column(Numeric(14, 2), default=0)
    start_date = Column(Date)
    end_date = Column(Date)
    status = Column(String(16), default="未开始")
    approval_status = Column(String(16), default="草稿")
    owner_id = Column(BigInteger)
    dept_id = Column(BigInteger)
    latest = Column(String(255))
    rejection_reason = Column(String(255))
    payment_template = Column(String(32), default="manual")
    create_time = Column(DateTime, server_default=func.now())


class ContractAttachment(Base):
    __tablename__ = "crm_contract_attachment"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    contract_id = Column(BigInteger, nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    size = Column(Integer, nullable=False)
    content = deferred(Column(LargeBinary().with_variant(LONGBLOB(), "mysql"), nullable=False))
    uploaded_by = Column(BigInteger, nullable=False)
    create_time = Column(DateTime, server_default=func.now())


class PaymentPlan(Base):
    __tablename__ = "crm_payment_plan"
    id = Column(BigInteger, primary_key=True)
    plan_no = Column(String(32), unique=True)
    contract_id = Column(BigInteger, nullable=False)
    customer_id = Column(BigInteger, nullable=False)
    phase = Column(String(32))
    plan_date = Column(Date)
    plan_amount = Column(Numeric(14, 2), default=0)
    paid_amount = Column(Numeric(14, 2), default=0)
    status = Column(String(16), default="未回款")
    overdue_days = Column(Integer, default=0)
    note = Column(String(255))
    owner_id = Column(BigInteger)
    dept_id = Column(BigInteger)
    create_time = Column(DateTime, server_default=func.now())


class PaymentRecord(Base):
    __tablename__ = "crm_payment_record"
    id = Column(BigInteger, primary_key=True)
    record_no = Column(String(32), unique=True)
    plan_id = Column(BigInteger)
    contract_id = Column(BigInteger)
    customer_id = Column(BigInteger)
    amount = Column(Numeric(14, 2), nullable=False)
    received_at = Column(Date)
    method = Column(String(32), default="银行转账")
    reference = Column(String(128))
    note = Column(String(255))
    handler_id = Column(BigInteger)
    create_time = Column(DateTime, server_default=func.now())


class Visit(Base):
    __tablename__ = "crm_visit"
    id = Column(BigInteger, primary_key=True)
    customer_id = Column(BigInteger)
    visit_type = Column(String(16), default="客户")
    sign_time = Column(DateTime)
    sign_address = Column(String(255))
    content = Column(Text)
    owner_id = Column(BigInteger)
    dept_id = Column(BigInteger)
    create_time = Column(DateTime, server_default=func.now())


class WorkReport(Base):
    __tablename__ = "crm_work_report"
    id = Column(BigInteger, primary_key=True)
    type = Column(String(8))
    content = Column(Text)
    submit_time = Column(DateTime)
    status = Column(String(16), default="已提交")
    owner_id = Column(BigInteger)
    dept_id = Column(BigInteger)
    create_time = Column(DateTime, server_default=func.now())
