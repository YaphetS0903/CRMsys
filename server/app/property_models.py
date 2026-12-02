"""Integration records are separate from CRM's historical financial ledger."""
from sqlalchemy import BigInteger, Column, DateTime, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.mysql import LONGTEXT
from .database import Base


class PropertyHandoff(Base):
    __tablename__ = "crm_property_handoff"
    customer_id = Column(BigInteger, primary_key=True)
    revision = Column(BigInteger, nullable=False, default=0)
    payload_hash = Column(String(64))
    last_event_id = Column(String(36))
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class PropertyContractSelection(Base):
    __tablename__ = "crm_property_contract_selection"
    contract_id = Column(BigInteger, primary_key=True)
    park_id = Column(BigInteger, nullable=False)
    business_model = Column(String(8), nullable=False)
    party_type = Column(String(10), nullable=False)
    room_ids_json = Column(Text, nullable=False)
    updated_by = Column(BigInteger, nullable=False)


class PropertyOutbox(Base):
    __tablename__ = "crm_property_outbox"
    event_id = Column(String(36), primary_key=True)
    customer_id = Column(BigInteger, nullable=False, index=True)
    revision = Column(BigInteger, nullable=False)
    payload = Column(Text().with_variant(LONGTEXT(), "mysql"), nullable=False)
    status = Column(String(16), nullable=False, default="PENDING", index=True)
    attempts = Column(Integer, nullable=False, default=0)
    available_at = Column(DateTime, nullable=False, index=True)
    lease_token = Column(String(36))
    last_error = Column(String(255))
    created_at = Column(DateTime, server_default=func.now())
    delivered_at = Column(DateTime)


class PropertyInbox(Base):
    __tablename__ = "crm_property_inbox"
    event_id = Column(String(36), primary_key=True)
    payload_hash = Column(String(64), nullable=False)
    received_at = Column(DateTime, server_default=func.now())


class PropertyFinanceMirror(Base):
    __tablename__ = "crm_property_finance_mirror"
    contract_id = Column(BigInteger, primary_key=True)
    customer_id = Column(BigInteger, nullable=False, index=True)
    revision = Column(BigInteger, nullable=False)
    payload = Column(Text().with_variant(LONGTEXT(), "mysql"), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class PropertyOriginCustomer(Base):
    __tablename__ = "crm_property_origin_customer"
    source = Column(String(64), primary_key=True)
    property_customer_id = Column(BigInteger, primary_key=True)
    customer_id = Column(BigInteger, nullable=False)
    profile_json = Column(Text().with_variant(LONGTEXT(), "mysql"), nullable=False)


class PropertyOriginContract(Base):
    __tablename__ = "crm_property_origin_contract"
    __table_args__ = (UniqueConstraint("contract_id", name="uq_property_origin_contract"),)
    source = Column(String(64), primary_key=True)
    property_contract_id = Column(BigInteger, primary_key=True)
    contract_id = Column(BigInteger, nullable=False)
    customer_id = Column(BigInteger, nullable=False)
    event_id = Column(String(36), nullable=False, unique=True)
    payload_hash = Column(String(64), nullable=False)
    response_json = Column(Text().with_variant(LONGTEXT(), "mysql"), nullable=False)
    received_at = Column(DateTime, server_default=func.now())


TABLES = (PropertyHandoff, PropertyContractSelection, PropertyOutbox, PropertyInbox, PropertyFinanceMirror,
          PropertyOriginCustomer, PropertyOriginContract)


def ensure_tables(engine):
    # Failure must stop startup: silently running without an outbox loses deals.
    for model in TABLES:
        model.__table__.create(bind=engine, checkfirst=True)
