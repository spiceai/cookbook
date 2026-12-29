#!/usr/bin/env bash
# What the emulator needs to be reached at a host port other than 8081.
set -uo pipefail
IMG=mcr.microsoft.com/cosmosdb/linux/azure-cosmos-emulator:vnext-EN20261123
docker pull -q $IMG; docker image inspect $IMG --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}} user={{.Config.User}} {{json .RepoDigests}}'
docker run -d --name a -p 18081:8081 $IMG --enable-explorer false >/dev/null
docker run -d --name b -p 18082:8081 -e GATEWAY_PUBLIC_ENDPOINT=127.0.0.1:18082 $IMG --enable-explorer false >/dev/null
docker run -d --name c -p 18083:18083 -e PORT=18083 $IMG --enable-explorer false >/dev/null
for i in 1 2 3; do p=1808$i; s=$(date +%s); for _ in $(seq 60); do curl -sf -m 2 localhost:$p/ >/dev/null && break; sleep 1; done; echo "## $p after $(( $(date +%s) - s ))s"; curl -s -m 5 -i localhost:$p/ | head -40; echo; done
echo "## tools"; docker exec a sh -c 'for t in curl python3 openssl bash jq perl node psql; do command -v $t; done; id; ls /'
echo "## seed with curl and no signature"
cat > /tmp/seed.sh <<'S'
P=$1
D='x-ms-date: Tue, 29 Dec 2026 20:00:00 GMT'
c() { m=$1; u=$2; shift 2; curl -s -m 20 -w ' [%{http_code}]\n' -X $m "http://localhost:$P$u" -H "$D" -H 'x-ms-version: 2018-12-31' -H 'authorization: type%3dmaster%26ver%3d1.0%26sig%3dspice' "$@"; }
for i in $(seq 20); do r=$(c POST /dbs -H 'content-type: application/json' -d '{"id":"db"}'); case $r in *201*|*409*) break;; esac; sleep 1; done; echo "$r"
c POST /dbs/db/colls -H 'content-type: application/json' -d '{"id":"people","partitionKey":{"paths":["/pk"],"kind":"Hash"}}'
for d in '{"id":"1","pk":"a","age":30,"o":{"x":1.5},"t":["x","y"]}' '{"id":"2","pk":"a","age":null}' '{"id":"3","pk":"b","name":"élan"}'; do pk=$(echo "$d" | sed 's/.*"pk":"\([^"]*\)".*/["\1"]/'); c POST /dbs/db/colls/people/docs -H 'content-type: application/json' -H "x-ms-documentdb-partitionkey: $pk" -d "$d"; done
c POST /dbs/db/colls/people/docs -H 'content-type: application/query+json' -H 'x-ms-documentdb-isquery: true' -H 'x-ms-documentdb-query-enablecrosspartition: true' -d '{"query":"SELECT * FROM c","parameters":[]}'
S
docker cp -q /tmp/seed.sh a:/tmp/seed.sh; docker cp -q /tmp/seed.sh b:/tmp/seed.sh; docker cp -q /tmp/seed.sh c:/tmp/seed.sh
docker exec a sh /tmp/seed.sh 8081; docker exec b sh /tmp/seed.sh 8081 | tail -1 | cut -c1-200; docker exec c sh /tmp/seed.sh 18083 | tail -1 | cut -c1-200
KEY='C2y6yDjf5/R+ob0N8A7Cgv30VRDJIWEHLM+4QDU5DE2nQ9nDuVTqobD4b8mGGyPMbIZnqyMsEcaGQy67XIw/Jw=='
for i in 1 2 3; do mkdir -p /tmp/s$i; cat > /tmp/s$i/spicepod.yaml <<S
version: v1
kind: Spicepod
name: s
datasets:
  - from: cosmosdb:db.people
    name: people
    params: { cosmosdb_account_endpoint: 'http://127.0.0.1:1808$i/', cosmosdb_account_key: '$KEY' }
S
(cd /tmp/s$i && (~/.spice/bin/spiced > log 2>&1 & echo $! > pid); for _ in $(seq 30); do curl -fs localhost:8090/v1/ready >/dev/null && break; sleep 1; done
echo "## spiced through 1808$i"; curl -s -m 20 localhost:8090/v1/sql -d "SELECT * FROM people ORDER BY id"; echo; curl -s -m 20 localhost:8090/v1/sql -d "SELECT id FROM people WHERE age > 10"; echo; grep -E 'WARN|ERROR' log | head -5
if [ $i = 1 ]; then echo "## stop and start"; docker stop -t 5 a >/dev/null; curl -s -m 60 -w ' [%{http_code} %{time_total}s]\n' localhost:8090/v1/sql -d "SELECT count(*) AS stopped FROM people"; docker start a >/dev/null; for _ in $(seq 40); do curl -sf -m 2 localhost:18081/ >/dev/null && break; sleep 1; done; sleep 2; curl -s -m 60 -w ' [%{http_code}]\n' localhost:8090/v1/sql -d "SELECT count(*) AS started FROM people"; fi
kill $(cat pid); sleep 2); done
