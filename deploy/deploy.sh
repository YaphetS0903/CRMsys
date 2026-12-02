#!/bin/bash
# ============================================================
#  客户管理系统 - 一键部署脚本
#  适用：腾讯云 Ubuntu / Docker Compose
#  用法：chmod +x deploy.sh && ./deploy.sh
# ============================================================
set -e

echo "============================================"
echo "  天瑞 CRM 客户管理系统 - 一键部署"
echo "============================================"

# ---- 0. 检查环境 ----
echo ""
echo "[1/6] 检查运行环境..."
if ! command -v docker &>/dev/null; then
    echo "❌ Docker 未安装，请先执行: curl -fsSL https://get.docker.com | sh"
    exit 1
fi
if ! docker compose version &>/dev/null; then
    echo "❌ Docker Compose 未安装"
    exit 1
fi
echo "✅ Docker $(docker --version | awk '{print $3}') + Compose 已就绪"

# ---- 1. 准备 .env ----
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

if [ ! -f .env ]; then
    echo ""
    echo "[2/6] 首次部署，生成 .env 配置..."
    cp .env.example .env
    # 自动生成随机 JWT_SECRET 和管理员初始密码
    RANDOM_SECRET=$(openssl rand -hex 24 2>/dev/null || python3 -c "import secrets;print(secrets.token_hex(24))")
    RANDOM_ADMIN_PASSWORD=$(openssl rand -hex 8 2>/dev/null || python3 -c "import secrets;print(secrets.token_hex(8))")
    RANDOM_MYSQL_PASSWORD=$(openssl rand -hex 16 2>/dev/null || python3 -c "import secrets;print(secrets.token_hex(16))")
    sed -i "s/change-me-to-a-random-string-at-least-32-chars-long!!/$RANDOM_SECRET/" .env
    sed -i "s/change-me-admin-initial-password/$RANDOM_ADMIN_PASSWORD/" .env
    sed -i "s/change-me-mysql-root-password/$RANDOM_MYSQL_PASSWORD/" .env
    echo "✅ .env 已生成（数据库、JWT 和管理员初始密码已随机化）"
    echo "   ⚠️  请按需检查 CRM_PORT 和 CORS_ORIGINS"
else
    echo "[2/6] .env 已存在，跳过"
fi

set -a
source .env
set +a

# ---- 2. 构建并启动 MySQL + 后端 ----
echo ""
echo "[3/6] 构建 & 启动 MySQL + 后端..."
docker compose up -d --build mysql backend

echo "⏳ 等待 MySQL 就绪（约 15-30 秒）..."
for i in $(seq 1 30); do
    if docker compose exec -T mysql mysqladmin ping -p"${MYSQL_ROOT_PASSWORD}" &>/dev/null; then
        echo "✅ MySQL 就绪"
        break
    fi
    sleep 1
done

# ---- 3. 初始化数据库与兼容迁移 ----
echo ""
echo "[4/6] 初始化数据库与兼容迁移（保留已有业务数据）..."
docker compose exec -T backend python init_db.py
echo "✅ 数据库初始化与兼容迁移完成"

# ---- 4. 构建并启动前端 Nginx ----
echo ""
echo "[5/6] 构建 & 启动前端..."
docker compose up -d --build frontend

# ---- 5. 完成 ----
echo ""
echo "[6/6] ✨ 部署完成！"
echo "============================================"
echo ""
PORT=$(grep '^CRM_PORT=' .env | cut -d= -f2)
SERVER_IP="${DEPLOY_HOST:-$(hostname -I 2>/dev/null | awk '{print $1}')}"
SERVER_IP="${SERVER_IP:-请使用本机 IP}"
echo "  🌐 前端地址：http://${SERVER_IP}:${PORT:-8080}"
echo "  📡 API 文档：http://${SERVER_IP}:${PORT:-8080}/api/docs"
echo "  👤 管理员账号：admin / ${ADMIN_INITIAL_PASSWORD}"
echo ""
echo "  常用命令："
echo "    查看状态：docker compose ps"
echo "    查看日志：docker compose logs -f"
echo "    停止服务：docker compose down"
echo "    重启服务：docker compose restart"
echo "============================================"
