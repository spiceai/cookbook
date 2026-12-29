#!/usr/bin/env bash
# Follows the recipe's README on Linux.
set -uo pipefail
cd cosmosdb; fail=0
spice version
docker compose up --wait -d || { docker compose logs; exit 1; }
docker compose run --rm load products=products.json orders=orders.json || exit 1
cp .env.example .env
(nohup spice run > spice.log 2>&1 &)
for _ in $(seq 90); do curl -fs localhost:8090/v1/ready >/dev/null && break; sleep 1; done
echo "### log"; cat spice.log
for f in queries/*.sql; do echo "### $f"; cat "$f"; printf '%s\n' "$(cat "$f")" | spice sql 2>&1; done
echo "### schema"; printf 'DESCRIBE products;\n' | spice sql; printf 'DESCRIBE orders;\n' | spice sql
echo "### check"; python3 -I check.py before || fail=1
docker compose run --rm load orders=new-orders.json || fail=1
python3 -I check.py after || fail=1
echo "### after"; printf '%s\n' "$(cat queries/4-revenue.sql)" | spice sql
echo "### wrong key"; pkill spiced; sleep 2
timeout 15 env COSMOSDB_CONNECTION_STRING='AccountEndpoint=http://localhost:8081/;AccountKey=d3Jvbmc=;' spice run > wrong.log 2>&1; grep -E 'WARN|ERROR' wrong.log | head
echo "### stopped emulator"; docker compose stop -t 2 >/dev/null 2>&1
timeout 15 spice run > down.log 2>&1; grep -E 'WARN|ERROR' down.log | head
docker compose --profile tools down --volumes --rmi local; docker ps -a --format '{{.Names}}' | grep cosmos && fail=1
[ $fail = 0 ] && echo "RECIPE OK" || echo "RECIPE FAILED"; exit $fail
