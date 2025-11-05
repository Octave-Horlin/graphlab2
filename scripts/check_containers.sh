#!/bin/bash
# Script de vérification end-to-end de la stack
# Usage: ./check_containers.sh [container_mode]
# container_mode: si défini, utilise les DNS des services Docker (app, postgres)
#                 sinon, utilise localhost

set -e  # Exit on error

if [ -n "$1" ] && [ "$1" = "container" ]; then
    APP_URL="${APP_URL:-http://app:8000}"
    POSTGRES_HOST="${POSTGRES_HOST:-postgres}"
else
    APP_URL="${APP_URL:-http://localhost:8000}"
    POSTGRES_HOST="${POSTGRES_HOST:-localhost}"
fi

POSTGRES_USER="${POSTGRES_USER:-app}"
POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-password}"
POSTGRES_DB="${POSTGRES_DB:-shop}"

echo "=== FastAPI Health Check ==="
HEALTH_RESPONSE=$(curl -s "${APP_URL}/health")
echo "$HEALTH_RESPONSE"

if echo "$HEALTH_RESPONSE" | grep -q '"ok":true'; then
    echo "✔ FastAPI health OK"
else
    echo "✗ FastAPI health check failed"
    exit 1
fi

echo ""
echo "=== Postgres Sanity Checks ==="
echo ""
echo "› Postgres: SELECT * FROM orders LIMIT 5;"
if [ -n "$1" ] && [ "$1" = "container" ]; then
    # Mode container: utilise psql directement
    PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT * FROM orders LIMIT 5;"
else
    # Mode local: utilise docker compose
    docker compose exec -T postgres psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT * FROM orders LIMIT 5;"
fi

if [ $? -eq 0 ]; then
    echo ""
    echo "✔ Orders query OK"
else
    echo "✗ Orders query failed"
    exit 1
fi

echo ""
echo "› Postgres: SELECT now();"
if [ -n "$1" ] && [ "$1" = "container" ]; then
    PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT now();"
else
    docker compose exec -T postgres psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT now();"
fi

if [ $? -eq 0 ]; then
    echo ""
    echo "✔ now() query OK"
else
    echo "✗ now() query failed"
    exit 1
fi

echo ""
echo "=== ETL Execution ==="
echo "› ETL: python /work/app/etl.py"
if [ -n "$1" ] && [ "$1" = "container" ]; then
    ETL_OUTPUT=$(python /work/app/etl.py 2>&1 | tail -1)
else
    ETL_OUTPUT=$(docker compose exec -T app python /work/app/etl.py 2>&1 | tail -1)
fi

if echo "$ETL_OUTPUT" | grep -q "ETL done"; then
    echo "$ETL_OUTPUT"
    echo "✔ ETL output OK (ETL done.)"
else
    echo "$ETL_OUTPUT"
    echo "✗ ETL execution failed or didn't produce expected output"
    exit 1
fi

echo ""
echo "=== All checks passed! ==="

