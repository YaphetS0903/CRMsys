#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
release=/home/yuankewei/kehu-install/crm-release
stage=$(cd "$(dirname "$0")/.." && pwd)
stamp=$(date +%Y%m%d-%H%M%S)
backup=/home/yuankewei/kehu-install/backups/contract-attachments-$stamp
mkdir -p "$backup"
cd "$release/deploy"
docker compose ps
docker tag "$(docker inspect crm-backend-1 --format '{{.Image}}')" "crm-backend:rollback-contract-$stamp"
docker tag "$(docker inspect crm-frontend-1 --format '{{.Image}}')" "crm-frontend:rollback-contract-$stamp"
docker compose exec -T mysql sh -c 'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; exec mysqldump -uroot --single-transaction --routines --triggers --hex-blob --no-tablespaces "$MYSQL_DATABASE"' > "$backup/database.sql"
test -s "$backup/database.sql"
tail -n 5 "$backup/database.sql" | grep -q 'Dump completed'
tar -czf "$backup/source.tar.gz" -C "$release" server/app web/src deploy
counts() {
    docker compose exec -T mysql sh -c 'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; exec mysql -N -uroot "$MYSQL_DATABASE" -e "SELECT '\''customers'\'',COUNT(*) FROM crm_customer UNION ALL SELECT '\''contracts'\'',COUNT(*) FROM crm_contract UNION ALL SELECT '\''contacts'\'',COUNT(*) FROM crm_contact UNION ALL SELECT '\''users'\'',COUNT(*) FROM sys_user;"'
}
counts > "$backup/counts-before.tsv"
printf '%s\n' "$backup" > "$stage/backup-path.txt"
cat > "$backup/rollback.sh" <<EOF
#!/usr/bin/env bash
set -euo pipefail
cd '$release/deploy'
docker tag 'crm-backend:rollback-contract-$stamp' crm-backend:latest
docker tag 'crm-frontend:rollback-contract-$stamp' crm-frontend:latest
tar -xzf '$backup/source.tar.gz' -C '$release' server/app web/src deploy/nginx
docker compose up -d --no-build --no-deps backend frontend
EOF
chmod 700 "$backup/rollback.sh"
activated=0
on_error() {
    code=$?
    trap - ERR
    if [ "$activated" = 1 ]; then
        bash "$backup/rollback.sh" || true
    else
        docker tag "crm-backend:rollback-contract-$stamp" crm-backend:latest || true
        docker tag "crm-frontend:rollback-contract-$stamp" crm-frontend:latest || true
    fi
    exit "$code"
}
trap on_error ERR
printf 'FROM crm-backend:rollback-contract-%s\nCOPY server/app/ /app/app/\n' "$stamp" > "$stage/backend.Dockerfile"
printf 'FROM crm-frontend:rollback-contract-%s\nCOPY static/ /usr/share/nginx/html/\nCOPY deploy/nginx/default.conf /etc/nginx/conf.d/default.conf\n' "$stamp" > "$stage/frontend.Dockerfile"
docker build --network=none --pull=false -t crm-backend:latest -f "$stage/backend.Dockerfile" "$stage"
docker build --network=none --pull=false -t crm-frontend:latest -f "$stage/frontend.Dockerfile" "$stage"
docker run --rm --network=none -e JWT_SECRET=deployment-import-check-only-no-production-access --entrypoint python crm-backend:latest -c 'from app.routers.contracts import upload_attachment, contract_customer_options; from app.models import ContractAttachment; print("Backend imports OK")'
activated=1
cp -a "$stage/server/app/." "$release/server/app/"
cp -a "$stage/web/src/." "$release/web/src/"
cp -a "$stage/deploy/nginx/default.conf" "$release/deploy/nginx/default.conf"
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
docker compose exec -T backend python -c 'from app.database import SessionLocal; from app.models import ContractAttachment; db=SessionLocal(); print("Attachment table OK:",db.query(ContractAttachment).count()); db.close()'
curl -fsS --max-time 10 http://127.0.0.1:4015/ > "$backup/index-after.html"
counts > "$backup/counts-after.tsv"
docker compose ps
printf '\nBACKUP=%s\n' "$backup"
cat "$backup/counts-before.tsv" "$backup/counts-after.tsv"
printf '\nDEPLOYMENT_SUCCESS\n'
trap - ERR
