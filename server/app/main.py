import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from apscheduler.schedulers.background import BackgroundScheduler

from sqlalchemy import text

from .config import CORS_ORIGINS, DB_NAME
from .database import SessionLocal, engine
from . import models
from .property_models import ensure_tables as ensure_property_tables
from .property_sync import dispatch_pending
from .routers import (auth, contacts, contracts, customers, dashboard,
                      followups, payments, reports, users, visits, property_integration)

logger = logging.getLogger("crm")


def scheduled_recall_check():
    """定时任务：检查超时未跟进客户并回流到公海。"""
    db = SessionLocal()
    try:
        count = customers.check_and_recall_customers(db)
        if count > 0:
            logger.info(f"[定时任务] 已将 {count} 个超时未跟进的客户回流到公海")
    except Exception as e:
        logger.error(f"[定时任务] 回流检查失败: {e}")
    finally:
        db.close()


def normalize_user_roles():
    """将历史招商人员账号统一升级为招商经理，不改变账号、密码和业务数据。"""
    db = SessionLocal()
    try:
        changed = (
            db.query(models.User)
            .filter(models.User.role.in_(("staff", "user")))
            .update({"role": "manager"}, synchronize_session=False)
        )
        if changed:
            db.commit()
            logger.info("[启动] 已将 %s 个历史账号升级为招商经理", changed)
    except Exception as exc:
        db.rollback()
        logger.error("[启动] 用户角色迁移失败: %s", exc)
    finally:
        db.close()


def ensure_customer_verification_columns():
    """兼容已部署数据库：补充客户核验字段，不影响现有数据。"""
    db = SessionLocal()
    try:
        columns = {
            row[0]
            for row in db.execute(text(
                "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA=:schema AND TABLE_NAME='crm_customer'"
            ), {"schema": DB_NAME})
        }
        if "legal_representative" not in columns:
            db.execute(text("ALTER TABLE crm_customer ADD COLUMN legal_representative VARCHAR(64) NULL"))
        if "credit_code" not in columns:
            db.execute(text("ALTER TABLE crm_customer ADD COLUMN credit_code VARCHAR(18) NULL"))
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.error("[启动] 客户核验字段迁移失败: %s", exc)
    finally:
        db.close()


def ensure_system_management_tables():
    """Create post-release system tables for deployed databases without touching business data."""
    try:
        models.AuditLog.__table__.create(bind=engine, checkfirst=True)
        models.RecallWarningLog.__table__.create(bind=engine, checkfirst=True)
        models.ContractAttachment.__table__.create(bind=engine, checkfirst=True)
    except Exception as exc:
        logger.error("[启动] 系统管理表迁移失败: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时：创建并启动定时调度器
    ensure_customer_verification_columns()
    ensure_system_management_tables()
    ensure_property_tables(engine)
    normalize_user_roles()
    scheduler = BackgroundScheduler()
    scheduler.add_job(scheduled_recall_check, "interval", hours=1, id="recall_check")
    scheduler.add_job(dispatch_pending, "interval", seconds=20, args=[SessionLocal], id="property_sync", max_instances=1, coalesce=True)
    scheduler.start()
    logger.info("[启动] 客户超时回流定时任务已启动，每1小时检查一次")
    yield
    # 关闭时：停止调度器
    scheduler.shutdown(wait=False)
    logger.info("[关闭] 定时任务已停止")


app = FastAPI(
    title="天瑞客户管理系统 API",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials="*" not in CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


VALIDATION_FIELD_NAMES = {
    "name": "名称", "username": "账号", "password": "密码", "email": "邮箱",
    "customer_id": "客户", "contract_id": "合同", "plan_id": "回款计划",
    "follow_time": "跟进时间", "next_follow_at": "下次跟进日期", "next_at": "下次跟进日期",
    "start_date": "开始日期", "end_date": "结束日期", "plan_date": "计划日期",
    "amount": "金额", "area": "面积", "mobile": "手机号", "credit_code": "统一社会信用代码",
}


@app.exception_handler(RequestValidationError)
async def request_validation_error_handler(request: Request, exc: RequestValidationError):
    """将框架参数校验错误统一转换为面向业务人员的中文提示。"""
    messages = []
    for error in exc.errors():
        loc = error.get("loc", ())
        field = str(loc[-1]) if loc else ""
        field_name = VALIDATION_FIELD_NAMES.get(field, "填写内容")
        error_type = error.get("type", "")
        if "missing" in error_type:
            message = f"请填写{field_name}"
        elif "date" in error_type or "datetime" in error_type:
            message = f"{field_name}格式不正确"
        elif "number" in error_type or "int" in error_type or "float" in error_type:
            message = f"{field_name}必须填写数字"
        elif "string" in error_type:
            message = f"{field_name}格式不正确"
        else:
            message = f"{field_name}填写不正确"
        if message not in messages:
            messages.append(message)
    return JSONResponse(status_code=422, content={"detail": "；".join(messages) or "提交内容不正确，请检查后重试"})

for r in [auth, users, customers, contacts, followups, contracts, payments, visits, reports, dashboard, property_integration]:
    app.include_router(r.router)


@app.get("/")
def root():
    return {"name": "天瑞客户管理系统 API", "status": "ok", "docs": "/api/docs"}
