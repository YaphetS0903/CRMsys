from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class LoginIn(BaseModel):
    username: str
    password: str


class UserIn(BaseModel):
    display_name: str
    username: str
    email: str = ""
    dept_id: Optional[int] = None
    role: str = "manager"
    password: Optional[str] = None
    status: int = 1


class UserTransferIn(BaseModel):
    target_user_id: int


class PrimaryContactIn(BaseModel):
    name: Optional[str] = None
    title: Optional[str] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    email: Optional[str] = None


class CustomerIn(BaseModel):
    name: str = ""
    type: str = "B"
    follow_status: str = "初访"
    source: Optional[str] = None
    industry: Optional[str] = None
    legal_representative: Optional[str] = None
    credit_code: Optional[str] = None
    area: float = 0
    next_follow_at: Optional[date] = None
    latest_follow: Optional[str] = None
    primary_contact: Optional[PrimaryContactIn] = None

    @field_validator("next_follow_at", mode="before")
    @classmethod
    def blank_next_follow_at_as_none(cls, value):
        # 兼容旧版页面保存过的空日期，空字符串不能被日期字段直接解析。
        return None if value == "" else value


class ContactIn(BaseModel):
    customer_id: int
    name: str
    title: Optional[str] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    email: Optional[str] = None
    is_primary: int = 0


class FollowupIn(BaseModel):
    customer_id: int
    type: str = "电话"
    content: Optional[str] = None
    follow_time: Optional[datetime] = None
    next_at: Optional[date] = None

    @field_validator("next_at", mode="before")
    @classmethod
    def blank_next_at_as_none(cls, value):
        return None if value == "" else value


class ContractIn(BaseModel):
    customer_id: Optional[int] = None
    title: str = ""
    amount: Decimal = Field(default=Decimal("0"), ge=0, max_digits=14, decimal_places=2)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: str = "未开始"
    latest: Optional[str] = None
    payment_template: str = "manual"

    @field_validator("start_date", "end_date", mode="before")
    @classmethod
    def blank_contract_dates_as_none(cls, value):
        return None if value == "" else value


class RejectIn(BaseModel):
    reason: Optional[str] = ""


class PaymentPlanIn(BaseModel):
    contract_id: int
    phase: Optional[str] = None
    plan_date: Optional[date] = None
    plan_amount: Decimal = Field(default=Decimal("0"), ge=0, max_digits=14, decimal_places=2)
    note: Optional[str] = None


class PaymentRecordIn(BaseModel):
    plan_id: int
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    received_at: Optional[date] = None
    method: str = "银行转账"
    reference: Optional[str] = None
    note: Optional[str] = None


class VisitIn(BaseModel):
    customer_id: int
    visit_type: str = "客户"
    sign_time: Optional[datetime] = None
    sign_address: Optional[str] = None
    content: Optional[str] = None


class WorkReportIn(BaseModel):
    type: str = "日报"
    content: Optional[str] = None
    submit_time: Optional[datetime] = None


class ClaimIn(BaseModel):
    ids: list[int]


class RecallSettingIn(BaseModel):
    days: int = Field(ge=1, le=365)


class RecallEmailSettingIn(BaseModel):
    enabled: bool = False
    recipients: str = ""
    reminder_days: int = Field(default=3, ge=1, le=30)


class SMTPSettingIn(BaseModel):
    enabled: bool = False
    sender_name: str = ""
    from_email: str = ""
    host: str = ""
    port: int = Field(default=465, ge=1, le=65535)
    username: str = ""
    password: Optional[str] = None
    use_ssl: bool = True


class SMTPTestIn(BaseModel):
    recipient: Optional[str] = None


class AssignCustomerIn(BaseModel):
    user_id: int
