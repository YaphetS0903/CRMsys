"""
初始化数据库：建库 + 建表 + 种子数据（部门 / 管理员）
"""
import os
import secrets
import sys

# Windows 控制台 UTF-8 输出
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

from dotenv import load_dotenv
load_dotenv()

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME
from app.database import Base, engine
from app import models
from app.security import hash_password


def init():
    # 1. 建库（如果不存在）
    root_url = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}?charset=utf8mb4"
    root_engine = create_engine(root_url)
    with root_engine.connect() as conn:
        conn.execute(text(f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci"))
        conn.commit()
    root_engine.dispose()
    print(f"[OK] 数据库 `{DB_NAME}` 已就绪")

    # 2. 建表
    Base.metadata.create_all(bind=engine)
    print("[OK] 数据表已创建")

    # 轻量迁移：兼容已部署数据库，不删除任何业务数据。
    with engine.begin() as conn:
        contract_columns = {
            row[0]
            for row in conn.execute(text(
                "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA=:schema AND TABLE_NAME='crm_contract'"
            ), {"schema": DB_NAME})
        }
        if "payment_template" not in contract_columns:
            conn.execute(text(
                "ALTER TABLE crm_contract ADD COLUMN payment_template VARCHAR(32) DEFAULT '50_50'"
            ))
        customer_columns = {
            row[0]
            for row in conn.execute(text(
                "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA=:schema AND TABLE_NAME='crm_customer'"
            ), {"schema": DB_NAME})
        }
        if "legal_representative" not in customer_columns:
            conn.execute(text("ALTER TABLE crm_customer ADD COLUMN legal_representative VARCHAR(64) NULL"))
        if "credit_code" not in customer_columns:
            conn.execute(text("ALTER TABLE crm_customer ADD COLUMN credit_code VARCHAR(18) NULL"))
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS sys_setting ("
            "`key` VARCHAR(64) PRIMARY KEY, "
            "`value` VARCHAR(255) NOT NULL, "
            "update_time DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        ))
        conn.execute(text("UPDATE sys_user SET role='manager' WHERE role IN ('user', 'staff')"))
    print("[OK] 数据库兼容迁移已完成")

    # 3. 种子数据
    Session = sessionmaker(bind=engine)
    db = Session()

    # 部门
    dept_names = ["管理部", "销售部", "市场部", "技术部", "财务部", "生产部", "招商部"]
    existing = {d.name for d in db.query(models.Dept).all()}
    for name in dept_names:
        if name not in existing:
            db.add(models.Dept(name=name, status=1))
    db.commit()

    # 业务编号序列。next_no 会对序列行加锁，避免并发生成重复编号。
    sequence_models = {
        "C": (models.Customer, models.Customer.customer_no),
        "HT": (models.Contract, models.Contract.contract_no),
        "HK": (models.PaymentPlan, models.PaymentPlan.plan_no),
        "SK": (models.PaymentRecord, models.PaymentRecord.record_no),
    }
    for prefix, (model, field) in sequence_models.items():
        if db.get(models.NumberSequence, prefix) is None:
            max_no = db.query(field).order_by(model.id.desc()).limit(1).scalar()
            digits = "".join(ch for ch in str(max_no or "") if ch.isdigit())
            db.add(models.NumberSequence(prefix=prefix, current_value=int(digits or 0)))
    db.commit()

    # 管理员
    admin_dept = db.query(models.Dept).filter(models.Dept.name == "管理部").first()
    if not db.query(models.User).filter(models.User.username == "admin").first():
        configured_password = os.getenv("ADMIN_INITIAL_PASSWORD", "").strip()
        admin_password = configured_password or secrets.token_urlsafe(12)
        admin = models.User(
            username="admin",
            password=hash_password(admin_password),
            display_name="管理员",
            dept_id=admin_dept.id if admin_dept else 0,
            role="admin",
            status=1,
        )
        db.add(admin)
        db.commit()
        print(f"[OK] 管理员已创建：admin / {admin_password}")
        if not configured_password:
            print("[WARN] 以上为随机初始密码，请首次登录后妥善保管并尽快重置")
    else:
        print("[INFO] 管理员账号已存在，跳过")

    db.close()
    print("[DONE] 初始化完成！运行 python run.py 启动服务")


if __name__ == "__main__":
    init()
