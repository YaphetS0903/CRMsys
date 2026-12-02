import base64
import hashlib
import logging
import smtplib
import ssl
from email.message import EmailMessage

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from . import models
from .config import JWT_SECRET, SMTP_FROM, SMTP_HOST, SMTP_PASSWORD, SMTP_PORT, SMTP_USE_SSL, SMTP_USER

logger = logging.getLogger("crm.mailer")

SMTP_SETTING_KEYS = {
    "enabled": "smtp_enabled",
    "sender_name": "smtp_sender_name",
    "from_email": "smtp_from_email",
    "host": "smtp_host",
    "port": "smtp_port",
    "username": "smtp_username",
    "password": "smtp_password",
    "use_ssl": "smtp_use_ssl",
}


def _cipher() -> Fernet:
    key = base64.urlsafe_b64encode(hashlib.sha256(JWT_SECRET.encode("utf-8")).digest())
    return Fernet(key)


def encrypt_password(value: str) -> str:
    return _cipher().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_password(value: str) -> str:
    try:
        return _cipher().decrypt(value.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError):
        return ""


def _setting(db: Session, key: str, default: str = "") -> str:
    item = db.get(models.SystemSetting, key)
    return item.value if item else default


def get_smtp_config(db: Session) -> dict:
    """Read admin-managed settings, with existing .env values as a backwards-compatible fallback."""
    has_saved_config = any(db.get(models.SystemSetting, key) for key in SMTP_SETTING_KEYS.values())
    if has_saved_config:
        encrypted = _setting(db, SMTP_SETTING_KEYS["password"])
        return {
            "enabled": _setting(db, SMTP_SETTING_KEYS["enabled"], "false").lower() == "true",
            "sender_name": _setting(db, SMTP_SETTING_KEYS["sender_name"]),
            "from_email": _setting(db, SMTP_SETTING_KEYS["from_email"]),
            "host": _setting(db, SMTP_SETTING_KEYS["host"]),
            "port": int(_setting(db, SMTP_SETTING_KEYS["port"], "465") or 465),
            "username": _setting(db, SMTP_SETTING_KEYS["username"]),
            "password": decrypt_password(encrypted) if encrypted else "",
            "password_configured": bool(encrypted),
            "use_ssl": _setting(db, SMTP_SETTING_KEYS["use_ssl"], "true").lower() == "true",
        }
    return {
        "enabled": bool(SMTP_HOST and SMTP_USER and SMTP_PASSWORD),
        "sender_name": "",
        "from_email": SMTP_FROM or SMTP_USER,
        "host": SMTP_HOST,
        "port": SMTP_PORT,
        "username": SMTP_USER,
        "password": SMTP_PASSWORD,
        "password_configured": bool(SMTP_PASSWORD),
        "use_ssl": SMTP_USE_SSL,
    }


def smtp_config_for_client(db: Session) -> dict:
    config = get_smtp_config(db)
    config.pop("password", None)
    return config


def save_smtp_config(db: Session, data) -> dict:
    values = {
        "enabled": "true" if data.enabled else "false",
        "sender_name": data.sender_name.strip(),
        "from_email": data.from_email.strip(),
        "host": data.host.strip(),
        "port": str(data.port),
        "username": data.username.strip(),
        "use_ssl": "true" if data.use_ssl else "false",
    }
    if data.enabled:
        missing = [label for key, label in {
            "from_email": "发件邮箱", "host": "SMTP服务器", "username": "SMTP账号"
        }.items() if not values[key]]
        if missing:
            raise ValueError("请填写：" + "、".join(missing))
        existing_password = _setting(db, SMTP_SETTING_KEYS["password"])
        if not (data.password or existing_password):
            raise ValueError("请填写 SMTP 密码或授权码")
    for field, value in values.items():
        key = SMTP_SETTING_KEYS[field]
        item = db.get(models.SystemSetting, key)
        if item:
            item.value = value
        else:
            db.add(models.SystemSetting(key=key, value=value))
    if data.password:
        key = SMTP_SETTING_KEYS["password"]
        item = db.get(models.SystemSetting, key)
        encrypted = encrypt_password(data.password)
        if item:
            item.value = encrypted
        else:
            db.add(models.SystemSetting(key=key, value=encrypted))
    db.flush()
    return smtp_config_for_client(db)


def send_message(config: dict, recipients: list[str], subject: str, content: str) -> tuple[bool, str]:
    recipients = list(dict.fromkeys(address.strip() for address in recipients if address and address.strip()))
    missing = [label for key, label in {
        "host": "SMTP服务器", "username": "SMTP账号", "password": "SMTP密码或授权码", "from_email": "发件邮箱"
    }.items() if not config.get(key)]
    if not recipients:
        missing.append("收件邮箱")
    if missing:
        return False, "邮件配置不完整：" + "、".join(missing)
    message = EmailMessage()
    message["Subject"] = subject
    sender = config.get("from_email") or config["username"]
    sender_name = config.get("sender_name", "").strip()
    message["From"] = f"{sender_name} <{sender}>" if sender_name else sender
    message["To"] = ", ".join(recipients)
    message.set_content(content)
    try:
        if config.get("use_ssl"):
            with smtplib.SMTP_SSL(config["host"], int(config["port"]), context=ssl.create_default_context(), timeout=15) as server:
                server.login(config["username"], config["password"])
                server.send_message(message)
        else:
            with smtplib.SMTP(config["host"], int(config["port"]), timeout=15) as server:
                server.login(config["username"], config["password"])
                server.send_message(message)
        return True, "邮件发送成功"
    except Exception as exc:
        logger.error("SMTP 邮件发送失败: %s", exc)
        return False, f"发送失败：{str(exc)[:180]}"


def send_recall_alert(db: Session, recipients: list[str], customers: list[dict]) -> bool:
    config = get_smtp_config(db)
    if not config["enabled"]:
        return False
    rows = [
        f"- {item['name']}（{item['customer_no']}）：原负责人 {item['owner_name'] or '未分配'}，"
        f"已连续 {item['days_since']} 天未跟进，已于 {item['recalled_on']} 回流公海"
        for item in customers
    ]
    ok, message = send_message(
        config,
        recipients,
        f"[天瑞CRM] {len(customers)} 个客户已自动回流公海",
        "以下客户因超过设定时间未跟进，系统已自动回流到公海：\n\n"
        + "\n".join(rows)
        + "\n\n请登录天瑞CRM查看并及时处理。",
    )
    if not ok:
        logger.error("客户回流提醒邮件发送失败: %s", message)
    return ok


def send_recall_warning(db: Session, recipient: str, cc_recipients: list[str], customer: dict) -> tuple[bool, str]:
    """Send a single owner warning before a customer returns to the public pool."""
    config = get_smtp_config(db)
    if not config["enabled"]:
        return False, "SMTP 邮件服务未启用"
    recipients = [recipient, *cc_recipients]
    return send_message(
        config,
        recipients,
        f"[天瑞CRM] 客户即将回流公海：{customer['name']}",
        f"您好，{customer['owner_name'] or '负责人'}：\n\n"
        f"您负责的客户“{customer['name']}”（{customer['customer_no']}）已连续 {customer['days_since']} 天未新增跟进记录。\n"
        f"该客户预计将在 {customer['due_date']} 自动回流至客户公海（剩余 {customer['days_left']} 天）。\n\n"
        "请及时登录天瑞CRM补充跟进记录；新增跟进后，系统将按新的跟进日期重新计算回流时间。",
    )
