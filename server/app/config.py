import os
from datetime import date
from dotenv import load_dotenv

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "crm_db")

DATABASE_URL = (
    f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"
)

JWT_SECRET = os.getenv("JWT_SECRET", "").strip()
if not JWT_SECRET:
    raise RuntimeError("缺少 JWT_SECRET，请在 .env 中配置随机密钥")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:5174,http://localhost:5174",
    ).split(",")
    if origin.strip()
]

POOL_RECALL_DAYS = int(os.getenv("POOL_RECALL_DAYS", "15"))

TENCENT_SECRET_ID = os.getenv("TENCENT_SECRET_ID", "").strip()
TENCENT_SECRET_KEY = os.getenv("TENCENT_SECRET_KEY", "").strip()
TENCENT_OCR_REGION = os.getenv("TENCENT_OCR_REGION", "ap-guangzhou").strip()
TENCENT_MAP_KEY = os.getenv("TENCENT_MAP_KEY", "").strip()

# 客户自动回流邮件提醒（可选）。账号密码只保存在服务器 .env，不会返回给前端。
SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))
SMTP_USER = os.getenv("SMTP_USER", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "").strip()
SMTP_USE_SSL = os.getenv("SMTP_USE_SSL", "true").strip().lower() in {"1", "true", "yes", "on"}

# Separate installation identity and service credentials; never returned to the browser.
PROPERTY_SOURCE_ID = os.getenv("PROPERTY_SOURCE_ID", "crm-main").strip()
PROPERTY_REMOTE_SOURCE_ID = os.getenv("PROPERTY_REMOTE_SOURCE_ID", "property-main").strip()
PROPERTY_SYNC_ENABLED = os.getenv("PROPERTY_SYNC_ENABLED", "false").lower() == "true"
PROPERTY_API_URL = os.getenv("PROPERTY_API_URL", "").strip()
PROPERTY_KEY_ID = os.getenv("PROPERTY_KEY_ID", "crm-main").strip()
PROPERTY_SYNC_SECRET = os.getenv("PROPERTY_SYNC_SECRET", "")
PROPERTY_ALLOW_HTTP = os.getenv("PROPERTY_ALLOW_HTTP", "false").lower() == "true"
PROPERTY_FINANCE_AUTHORITY = os.getenv("PROPERTY_FINANCE_AUTHORITY", "false").lower() == "true"
PROPERTY_FINANCE_CUTOVER = date.fromisoformat(os.getenv("PROPERTY_FINANCE_CUTOVER", "2026-12-01"))
