#!/usr/bin/env bash
# Mode développement SANS Docker pour les services (étape 1) :
# PostgreSQL et Redis doivent tourner en local (ou : docker compose up -d postgres redis
# avec docker-compose.dev.yml pour publier leurs ports).
#   ./scripts/dev_local.sh        puis   cd frontend && npm run dev   →  http://localhost:5173
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] && set -a && . ./.env && set +a

export POSTGRES_HOST=${POSTGRES_HOST_LOCAL:-localhost} REDIS_URL=${REDIS_URL_LOCAL:-redis://localhost:6379/0}
export CORS_ORIGINS=http://localhost:5173 SIMULATOR_INTERVAL_SECONDS=${SIMULATOR_INTERVAL_SECONDS:-15}
i=1
for s in auth admin employee project monitoring incident notification reporting; do
  export "$(echo $s | tr a-z A-Z)_SERVICE_URL=http://localhost:800$i"; i=$((i+1))
done
mkdir -p .logs
i=1
for s in auth admin employee project monitoring incident notification reporting; do
  (cd "services/$s" && SERVICE_NAME=$s DB_SCHEMA=$s nohup uvicorn app.main:app --reload --port "800$i" \
     > "../../.logs/$s.log" 2>&1 &)
  echo "  $s  → http://localhost:800$i/docs   (logs : .logs/$s.log)"
  i=$((i+1))
done
echo "Arrêt : pkill -f 'uvicorn app.main:app'"
