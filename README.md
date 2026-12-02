# CRMsys 客户管理系统

基于 Vue 3、Element Plus、FastAPI、SQLAlchemy 和 MySQL 的客户管理系统，包含电脑端与手机端。

## 功能

- 客户、联系人、跟进记录、拜访、合同和回款管理。
- 系统管理员与招商经理权限隔离，客户公海、客户移交及成交客户管理。
- 公司名称查重、客户自动回流公海、SMTP 到期预警邮件和操作日志。
- 电脑端与手机端合同附件上传、下载和删除。
- 可选的腾讯云名片 OCR、地图服务和物业系统对接。

## 目录

| 目录 | 内容 |
| --- | --- |
| `server/app` | 后端业务代码及接口 |
| `server/tests` | 后端测试 |
| `web/src` | 电脑端和手机端前端代码 |
| `web/tests` | 浏览器验证脚本 |
| `deploy` | Docker Compose、镜像构建和部署脚本 |

## Docker 部署

服务器需要安装 Docker 和 Docker Compose。首次部署：

```bash
git clone https://github.com/YaphetS0903/CRMsys.git
cd CRMsys/deploy
cp .env.example .env
```

编辑 `.env`，设置数据库密码、JWT 密钥、管理员初始密码、访问地址和端口。模板中的密码占位符必须替换。随后运行：

```bash
docker compose up -d --build mysql backend
docker compose exec -T backend python init_db.py
docker compose up -d --build frontend
docker compose ps
```

通过配置的 `CRM_PORT` 访问系统。手机端入口为 `/m/login`。

已有部署更新前，应备份数据库及服务器 `.env`，保留现有数据库卷。`init_db.py` 提供建表和部分兼容迁移；真实业务数据需另行备份与迁移。本仓库不包含生产数据库、实际账号密码或邮件服务凭据。

`deploy` 中带日期的发布脚本用于特定历史发布目录，不能作为通用首次部署脚本使用。`deploy/README.md` 保留了早期部署说明，当前角色及功能以源码和本文为准。

## 本地开发

后端需要 Python 3.11 和可访问的 MySQL。复制 `server/.env.example` 为 `server/.env` 并配置数据库及 JWT 密钥后：

```bash
cd server
python -m venv venv
# Windows: venv\Scripts\activate
# Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
python init_db.py
python run.py
```

另开终端运行前端，Node.js 版本须符合安装的 Vite 要求：

```bash
cd web
npm ci
npm run dev
```

前端默认代理 `/api` 至 `http://127.0.0.1:8000`。本地配置、依赖、构建产物和数据库备份已通过 `.gitignore` 排除。
