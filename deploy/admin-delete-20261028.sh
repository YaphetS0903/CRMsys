#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
release=/home/yuankewei/kehu-install/crm-release
stage=$(cd "$(dirname "$0")/.." && pwd)
stamp=$(date +%Y%m%d-%H%M%S)
backup=/home/yuankewei/kehu-install/backups/admin-delete-$stamp
mkdir -p "$backup"
cd "$release/deploy"
docker compose ps
docker tag "$(docker inspect crm-backend-1 --format '{{.Image}}')" "crm-backend:rollback-admin-delete-$stamp"
docker tag "$(docker inspect crm-frontend-1 --format '{{.Image}}')" "crm-frontend:rollback-admin-delete-$stamp"
docker compose exec -T mysql sh -c 'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; exec mysqldump -uroot --single-transaction --routines --triggers --hex-blob --no-tablespaces "$MYSQL_DATABASE"' > "$backup/database.sql"
test -s "$backup/database.sql"
tail -n 5 "$backup/database.sql" | grep -q 'Dump completed'
tar -czf "$backup/source.tar.gz" -C "$release" server/app web/src deploy
docker compose exec -T mysql sh -c 'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; exec mysql -N -uroot "$MYSQL_DATABASE" -e "SELECT '\''customers'\'', COUNT(*) FROM crm_customer UNION ALL SELECT '\''contracts'\'', COUNT(*) FROM crm_contract UNION ALL SELECT '\''contacts'\'', COUNT(*) FROM crm_contact UNION ALL SELECT '\''users'\'', COUNT(*) FROM sys_user;"' > "$backup/counts-before.tsv"
printf '%s\n' "$backup" > "$stage/backup-path.txt"
printf 'FROM crm-backend:rollback-admin-delete-%s\nCOPY server/app/routers/customers.py /app/app/routers/customers.py\nCOPY server/app/routers/contracts.py /app/app/routers/contracts.py\n' "$stamp" > "$stage/backend.Dockerfile"
printf 'FROM crm-frontend:rollback-admin-delete-%s\nCOPY static/ /usr/share/nginx/html/\n' "$stamp" > "$stage/frontend.Dockerfile"
docker build --network=none --pull=false -t crm-backend:latest -f "$stage/backend.Dockerfile" "$stage"
docker build --network=none --pull=false -t crm-frontend:latest -f "$stage/frontend.Dockerfile" "$stage"
docker run --rm --network=none -e JWT_SECRET=deployment-import-check-only-no-production-access --entrypoint python crm-backend:latest -c 'from app.routers.customers import delete_customer; from app.routers.contracts import delete_contract; print("Backend imports OK")'
cat > "$backup/rollback.sh" <<EOF
#!/usr/bin/env bash
set -euo pipefail
cd '$release/deploy'
docker tag 'crm-backend:rollback-admin-delete-$stamp' crm-backend:latest
docker tag 'crm-frontend:rollback-admin-delete-$stamp' crm-frontend:latest
tar -xzf '$backup/source.tar.gz' -C '$release' server/app web/src
docker compose up -d --no-build --no-deps backend frontend
EOF
chmod 700 "$backup/rollback.sh"
rollback_on_error() {
    code=$?
    trap - ERR
    bash "$backup/rollback.sh" || true
    exit "$code"
}
trap rollback_on_error ERR
cp -a "$stage/server/app/routers/"*.py "$release/server/app/routers/"
for path in views/WonCustomerList.vue views/CustomerPool.vue views/ContractList.vue mobile/WonCustomerList.vue mobile/Pool.vue mobile/ContractList.vue; do
    cp -a "$stage/web/src/$path" "$release/web/src/$path"
done
docker compose up -d --no-build --no-deps backend frontend
healthy=0
for attempt in $(seq 1 30); do
    if curl -fsS --max-time 5 http://127.0.0.1:4015/api/openapi.json > "$backup/openapi-after.json"; then
        healthy=1
        break
    fi
    sleep 2
done
test "$healthy" = 1
curl -fsS --max-time 10 http://127.0.0.1:4015/ > "$backup/index-after.html"
docker compose exec -T mysql sh -c 'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; exec mysql -N -uroot "$MYSQL_DATABASE" -e "SELECT '\''customers'\'', COUNT(*) FROM crm_customer UNION ALL SELECT '\''contracts'\'', COUNT(*) FROM crm_contract UNION ALL SELECT '\''contacts'\'', COUNT(*) FROM crm_contact UNION ALL SELECT '\''users'\'', COUNT(*) FROM sys_user;"' > "$backup/counts-after.tsv"
docker compose ps
printf '\nBACKUP=%s\n' "$backup"
cat "$backup/counts-before.tsv" "$backup/counts-after.tsv"
trap - ERR
