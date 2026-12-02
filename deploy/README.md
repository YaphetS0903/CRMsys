# 天瑞 CRM — 腾讯云部署指南

> **目标服务器**：腾讯云 CVM Ubuntu / `139.199.2.79` / 2核1.9G
> **访问地址**：`http://139.199.2.79:8080`
> **现有服务**：`tianrui-property`（端口 13001）— **本部署完全不影响**

---

## 一、服务器现状

| 项目 | 值 |
|------|-----|
| 公网 IP | 139.199.2.79 |
| 系统 | Ubuntu（通过 FinalShell 连接） |
| CPU | 2 核 |
| 内存 | ~1.9 GB（已用 39%） |
| 磁盘 | 220M/190G（非常充裕） |
| 已有服务 | tianrui-property → 端口 13001 |

**隔离保证**：
- CRM 的 MySQL 只在 Docker 容器内部监听，**不占用宿主机 3306**
- CRM 后端只在容器内部监听，**不占用宿主机 8000**
- CRM 前端对外用 **8080 端口**，与 13001 完全独立
- 所有容器/卷/网络以 `crm_` 前缀命名，与宿主机其他内容隔离

## 本版本业务能力

- 三类角色：系统管理员、招商经理、招商人员
- 招商经理查看本部门数据并审批本部门合同
- 新增客户时同步录入主要联系人
- 支持腾讯云名片 OCR（可选配置）
- 客户详情可直接写跟进、拜访签到、创建合同、查看回款
- 合同审批后可按 50/50、30/70 或全款模板自动生成回款计划
- 根据当天客户、跟进、拜访和合同自动生成日报草稿
- 手机拜访支持 GPS；浏览器定位必须通过 HTTPS 使用

### 可选的腾讯云配置

在 `deploy/.env` 中追加：

```bash
TENCENT_SECRET_ID=你的SecretId
TENCENT_SECRET_KEY=你的SecretKey
TENCENT_OCR_REGION=ap-guangzhou
TENCENT_MAP_KEY=你的腾讯位置服务WebServiceKey
```

未配置时系统仍可正常使用，只是名片需要手工录入，拜访地点保存为坐标或手工地址。

> SecretKey 只能保存在服务器 `deploy/.env`，不要放进前端代码、截图或部署压缩包。

---

## 二、操作步骤（5 分钟搞定）

### 第 1 步：上传代码

在你本地电脑打开终端（PowerShell / Git Bash），执行：

```bash
# 打包（排除 node_modules、venv、.git 等大目录）
cd E:/codex/客户管理系统
tar --exclude='node_modules' \
    --exclude='server/venv' \
    --exclude='.git' \
    --exclude='*.png' \
    -czvf crm-deploy.tar.gz .

# 上传到服务器
scp crm-deploy.tar.gz ubuntu@139.199.2.79:~/
```

> 如果没有 `scp`，用 FinalShell 的文件上传功能也行——把整个 `客户管理系统` 文件夹上传到 `/home/ubuntu/crm/`。

### 第 2 步：SSH 登录服务器

```bash
ssh ubuntu@139.199.2.79
```

或直接在 FinalShell 里操作（你已经连上了）。

### 第 3 步：解压 + 进入部署目录

```bash
cd ~
mkdir -p crm && cd crm
tar -xzvf ../crm-deploy.tar.gz
cd deploy
```

### 第 4 步：一键部署

```bash
chmod +x deploy.sh
./deploy.sh
```

脚本会自动完成：
1. 检查 Docker 环境
2. 生成 `.env` 配置（JWT 密钥自动随机化）
3. 构建 MySQL + 后端镜像并启动
4. 初始化数据库（建表 + 创建管理员，初始密码由部署脚本随机生成）
5. 构建前端 Nginx 并启动

### 第 5 步：验证

浏览器打开 **http://139.199.2.79:8080**，使用部署完成时输出的管理员初始密码登录。

---

## 三、手动分步操作（如果脚本有问题）

```bash
# 1. 进入部署目录
cd ~/crm/deploy

# 2. 复制环境变量配置
cp .env.example .env
# 编辑 .env，修改 MYSQL_ROOT_PASSWORD 和 CRM_PORT（可选）

# 3. 先起数据库和后端
docker compose up -d --build mysql backend

# 等 MySQL 就绪后初始化数据库
docker compose exec backend python init_db.py

# 4. 再起前端
docker compose up -d --build frontend

# 5. 查看状态
docker compose ps
```

---

## 四、常用运维命令

```bash
cd ~/crm/deploy

# 查看所有容器状态
docker compose ps

# 查看日志（实时跟踪）
docker compose logs -f

# 只看后端日志
docker compose logs -f backend

# 重启某个服务
docker compose restart backend

# 全部停止
docker compose down

# 停止并删除数据（⚠️ 会清空数据库）
docker compose down -v

# 更新代码后重新构建部署
git pull ../   # 或重新上传
docker compose up -d --build
```

---

## 五、防火墙 / 安全组

确保腾讯云安全组放行了 **TCP 8080** 入站规则：

1. 登录 [腾讯云控制台](https://console.cloud.tencent.com/cvm/securitygroup)
2. 找到这台 CVM 绑定的安全组
3. 添加入站规则：**TCP / 8080 / 0.0.0.0/0**
4. 保存

> 22（SSH）应该已经开了。MySQL 3306 和后端 8000 **不需要开**（它们只在容器内部通信）。

---

## 六、后续升级（加域名 HTTPS）

等你有域名了，只需：

1. 域名 A 记录指向 `139.199.2.79`
2. 修改 `.env`：`CRM_PORT=80`，`CORS_ORIGINS=https://你的域名`
3. 在 `docker-compose.yml` 里把 `frontend.ports` 改为 `"80:80" "443:443"`
4. 加回 certbot 服务和 SSL nginx 配置（原 `default.conf.template`）
5. `./deploy.sh` 重新部署即可

---

## 七、故障排查

| 问题 | 排查方法 |
|------|---------|
| 页面打不开 | `curl http://localhost:8080` 在服务器上测试；检查安全组 8080 是否开放 |
| 接口 500 错误 | `docker compose logs backend` 看后端报错 |
| 数据库连不上 | `docker compose logs mysql`；确认 MySQL 容器是 healthy 状态 |
| 内存不够 | `free -h`；可降低 MySQL innodb-buffer-pool-size（当前已设 128M） |
| 端口被占 | `ss -tlnp \| grep 8080`；改 `.env` 里的 `CRM_PORT` 为别的端口 |
| 前端空白 | `docker compose logs frontend`；确认 build 成功无报错 |

---

## 文件清单

```
deploy/
├── README.md                 ← 本文档
├── deploy.sh                 ← 一键部署脚本
├── docker-compose.yml        ← 编排文件（mysql/backend/frontend）
├── .env.example              ← 环境变量模板
├── Dockerfile.backend        ← Python 3.11 + gunicorn 镜像
├── Dockerfile.frontend       ← Node 构建 + Nginx 托管
└── nginx/
    └── default.conf          ← Nginx 反代配置（/api → backend:8000）
```
