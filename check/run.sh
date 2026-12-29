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
echo "### the README's queries are the ones above"
for q in 1-products 2-filter 4-revenue; do python3 -I -c 'import sys; sys.exit(open(sys.argv[1]).read().strip() not in open("README.md").read())' queries/$q.sql && echo "ok   $q" || { echo "FAIL $q"; fail=1; }; done
echo "### an empty container"
pkill spiced; sleep 1
echo '[]' > data/none.json; sed -i 's|"orders": "/customer"|&, "empty": "/id"|' loader/load.py
docker compose build -q load; docker compose run --rm load empty=none.json
mkdir -p /tmp/empty; cp .env /tmp/empty/; sed 's/store.products/store.empty/' spicepod.yaml > /tmp/empty/spicepod.yaml
(cd /tmp/empty; timeout 12 spice run > out.log 2>&1); grep -E 'WARN|ERROR' /tmp/empty/out.log | grep -v rmcp | head -4
echo "### a used port"
docker compose stop -t 2 >/dev/null 2>&1; (python3 -m http.server 8081 --bind 127.0.0.1 >/dev/null 2>&1 & echo $! > /tmp/p); sleep 1
docker compose up --wait -d 2>&1 | tail -1; kill "$(cat /tmp/p)"
echo "### a stopped emulator"; docker compose stop -t 2 >/dev/null 2>&1
timeout 15 spice run > down.log 2>&1; grep -E 'WARN|ERROR' down.log | grep -v rmcp | head -3
echo "### ...started again, with Spice restarted"; docker compose up --wait -d >/dev/null 2>&1; docker compose run --rm load products=products.json orders=orders.json
timeout 12 spice run > again.log 2>&1; grep -E 'Loaded|ready!' again.log | head -3
docker compose --profile tools down --volumes --rmi local; docker ps -a --format '{{.Names}}' | grep cosmos && fail=1
[ $fail = 0 ] && echo "RECIPE OK" || echo "RECIPE FAILED"; exit $fail
