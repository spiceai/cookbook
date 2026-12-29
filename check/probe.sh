#!/usr/bin/env bash
# What the emulator needs to be reached at a host port other than 8081.
set -uo pipefail
IMG=mcr.microsoft.com/cosmosdb/linux/azure-cosmos-emulator:vnext-EN20261123; H=18081; P=8081; N=cosmos-probe
case $1 in mapped) A=(-p $H:8081);; gateway) A=(-p $H:8081 -e GATEWAY_PUBLIC_ENDPOINT=127.0.0.1:$H);; port) P=$H; A=(-p $H:$H -e PORT=$H);; esac
docker pull -q $IMG; docker run -d --name $N "${A[@]}" $IMG --enable-explorer false || exit 1
up() { local s=$SECONDS; for _ in $(seq 30); do curl -sf -m 2 localhost:$H/ >/dev/null && { echo "## up after $((SECONDS-s))s"; return; }; sleep 1; done; echo "## not up"; docker logs --tail 40 $N; exit 1; }
up; curl -s -m 5 -i localhost:$H/; echo
docker exec $N sh -c 'for t in curl python3 openssl bash jq perl node psql; do command -v $t; done; id'
cat > /tmp/seed.sh <<'S'
P=$1
c() { m=$1; u=$2; shift 2; curl -s -m 10 -w ' [%{http_code}]\n' -X $m "http://localhost:$P$u" -H 'x-ms-date: Tue, 29 Dec 2026 20:00:00 GMT' -H 'x-ms-version: 2018-12-31' -H 'authorization: type%3dmaster%26ver%3d1.0%26sig%3dspice' "$@"; }
for i in $(seq 10); do r=$(c POST /dbs -H 'content-type: application/json' -d '{"id":"db"}'); case $r in *201*|*409*) break;; esac; sleep 1; done; echo "$r"
c POST /dbs/db/colls -H 'content-type: application/json' -d '{"id":"people","partitionKey":{"paths":["/pk"],"kind":"Hash"}}'
for d in '{"id":"1","pk":"a","age":30,"o":{"x":1.5},"t":["x","y"]}' '{"id":"2","pk":"a","age":null}' '{"id":"3","pk":"b","name":"élan"}'; do pk=$(echo "$d" | sed 's/.*"pk":"\([^"]*\)".*/["\1"]/'); c POST /dbs/db/colls/people/docs -H 'content-type: application/json' -H "x-ms-documentdb-partitionkey: $pk" -d "$d"; done
c POST /dbs/db/colls -H 'content-type: application/json' -d '{"id":"many","partitionKey":{"paths":["/pk"],"kind":"Hash"}}' >/dev/null
s=$(date +%s); for i in $(seq 1200); do printf 'next\nurl = "http://localhost:%s/dbs/db/colls/many/docs"\nrequest = POST\nheader = "x-ms-date: Tue, 29 Dec 2026 20:00:00 GMT"\nheader = "x-ms-version: 2018-12-31"\nheader = "authorization: type%%3dmaster%%26ver%%3d1.0%%26sig%%3dspice"\nheader = "content-type: application/json"\nheader = "x-ms-documentdb-partitionkey: [\\"p%s\\"]"\ndata = "{\\"id\\":\\"%s\\",\\"pk\\":\\"p%s\\",\\"n\\":%s}"\noutput = /dev/null\nwrite-out = "%%{http_code}\\n"\n' $P $((i%7)) $i $((i%7)) $i; done | sed 1d > /tmp/k; curl -s -m 60 -K /tmp/k | sort | uniq -c; echo "1200 documents in $(( $(date +%s) - s ))s"
S
docker cp -q /tmp/seed.sh $N:/tmp/seed.sh; docker exec $N sh /tmp/seed.sh $P
KEY='C2y6yDjf5/R+ob0N8A7Cgv30VRDJIWEHLM+4QDU5DE2nQ9nDuVTqobD4b8mGGyPMbIZnqyMsEcaGQy67XIw/Jw=='
mkdir -p /tmp/s; cd /tmp/s; cat > spicepod.yaml <<S
version: v1
kind: Spicepod
name: s
runtime: { caching: { sql_results: { enabled: false } } }
datasets:
  - from: cosmosdb:db.people
    name: people
    params: &c { cosmosdb_account_endpoint: 'http://127.0.0.1:$H/', cosmosdb_account_key: '$KEY' }
  - from: cosmosdb:db.many
    name: many
    params: *c
S
q() { echo "> $1"; curl -s -m 15 -w ' [%{http_code} %{time_total}s]\n' localhost:8090/v1/sql -d "$1"; }
(~/.spice/bin/spiced > log 2>&1 &); for _ in $(seq 20); do curl -fs -m 2 localhost:8090/v1/ready >/dev/null && break; sleep 1; done
q "SELECT * FROM people ORDER BY id"; q "SELECT id FROM people WHERE age > 10"; q "SELECT count(*) AS n, sum(n) AS s FROM many"; q "SELECT count(*) AS n, sum(n) AS s FROM many WHERE n > 1000"; q "EXPLAIN SELECT n FROM many WHERE n > 1000"
grep -E 'WARN|ERROR' log | head -5
s=$SECONDS; docker stop -t 5 $N >/dev/null; echo "## stopped in $((SECONDS-s))s"; q "SELECT count(*) AS stopped FROM people"
docker start $N >/dev/null; up; q "SELECT count(*) AS started FROM people"; sleep 3; q "SELECT count(*) AS started FROM people"
