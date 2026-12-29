"""Measure the SharePoint connector against graph.py. usage: probe.py SPICED CADIR OUTDIR [scenario...]"""
import sys, os, json, time, subprocess, urllib.request, threading, concurrent.futures as cf
SPICED, CA, OUT = map(os.path.abspath, sys.argv[1:4]); ONLY = sys.argv[4:]; HERE = os.path.dirname(os.path.abspath(__file__))
CC = "{sharepoint_client_id: 11111111-2222-4333-8444-555555555555, sharepoint_tenant_id: 99999999-2222-4333-8444-555555555555, sharepoint_client_secret: s3cret}"; BT = "{sharepoint_bearer_token: tok}"
class Env:
    def __init__(s, name, port):
        s.name, s.p, s.d, s.lines = name, port, f"{OUT}/{name}", []; os.makedirs(s.d, exist_ok=True); s.spiced = None
        s.mock = subprocess.Popen([sys.executable, f"{HERE}/graph.py", str(port), f"{CA}/s.pem", f"{CA}/s.key", f"{s.d}/req.log"] + ([f"{HERE}/a.parquet"] if os.path.exists(f"{HERE}/a.parquet") else []), stdout=open(f"{s.d}/mock.out", "w"), stderr=subprocess.STDOUT)
        for _ in range(100):
            try: s.ctl(); break
            except OSError: time.sleep(.1)
    def say(s, *a): print(" ".join(map(str, a))[:2600], flush=True)
    def ctl(s, **k): return json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.p}/_ctl", json.dumps(k).encode()), timeout=5))
    def start(s, datasets, wait=20):
        open(f"{s.d}/spicepod.yaml", "w").write("version: v1\nkind: Spicepod\nname: sp\nruntime: {telemetry: {enabled: false}}\ndatasets:\n" + datasets)
        e = dict(os.environ, SSL_CERT_FILE=f"{CA}/ca.pem", HTTPS_PROXY=f"http://127.0.0.1:{s.p}"); e.pop("SSL_CERT_DIR", 0)
        s.spiced = subprocess.Popen([SPICED, "--http", f"127.0.0.1:{s.p+1}", "--flight", f"127.0.0.1:{s.p+2}", "--metrics", f"127.0.0.1:{s.p+3}"], cwd=s.d, env=e, stdout=open(f"{s.d}/spiced.log", "w"), stderr=subprocess.STDOUT)
        t = time.time()
        while time.time() - t < wait and s.get("/v1/ready")[0] != 200: time.sleep(.3)
        s.say(f"[start] /v1/ready {s.get('/v1/ready')} after {time.time()-t:.0f}s")
    def get(s, path, t=5):
        try: r = urllib.request.urlopen(f"http://127.0.0.1:{s.p+1}{path}", timeout=t); return r.status, r.read().decode()[:300].strip()
        except urllib.error.HTTPError as e: return e.code, e.read().decode()[:300].strip()
        except Exception as e: return 0, repr(e)
    def sql(s, q, t=20, n=700):
        r = urllib.request.Request(f"http://127.0.0.1:{s.p+1}/v1/sql", q.encode(), {"Cache-Control": "no-cache"})
        try: x = urllib.request.urlopen(r, timeout=t); return x.status, x.read().decode()[:n].strip()
        except urllib.error.HTTPError as e: return e.code, e.read().decode()[:n].strip()
        except Exception as e: return 0, repr(e)
    def reqs(s):
        try: return [json.loads(l) for l in open(f"{s.d}/req.log")]
        except OSError: return []
    def q(s, q, label="", **k):
        a = len(s.reqs()); t = time.time(); r = s.sql(q, **k); d = time.time() - t; new = s.reqs()[a:]
        kinds = {}
        for x in new:
            key = x[1] if x[1] != "GET" else ("content" if x[2].endswith("/content") else "children" if x[2].endswith("/children") else "metadata") + ("" if x[-1] in (200, 206) else f" {x[-1]}")
            kinds[key] = kinds.get(key, 0) + 1
        s.say(f"[{label or q}] {r} {d:.1f}s requests {kinds}"); return r, new
    def status(s): s.say("[datasets]", s.get("/v1/datasets?status=true"))
    def until(s, q, want, t=60):
        a = time.time()
        while time.time() - a < t:
            r = s.sql(q)
            if want(r): s.say(f"[until {q}] {r} after {time.time()-a:.1f}s"); return True
            time.sleep(.5)
        s.say(f"[until {q}] NOT within {t}s, last {r}"); return False
    def logs(s, *w, n=6):
        for l in [l.strip()[:420] for l in open(f"{s.d}/spiced.log") if any(x in l for x in w)][:n]: s.say("   log:", l)
    def rss(s): return int(open(f"/proc/{s.spiced.pid}/status").read().split("VmHWM:")[1].split()[0]) // 1024
    def stop(s):
        for p in (s.spiced, s.mock):
            if p: p.kill()
def ds(frm, name, params=CC, extra=""): return f"  - from: {frm}\n    name: {name}\n    params: {params}\n" + "".join("    " + l + "\n" for l in extra.splitlines())
def basic(e):
    e.start(ds("sharepoint:me/path:/docs", "d") + ds("sharepoint://me/tab/", "t", CC[:-1] + ", file_format: csv}", "access: read_write") + ds("sharepoint:drive:Documents/path:/docs", "byname"))
    e.say("[token requests]", [x for x in e.reqs() if x[1] == "TOKEN"])
    e.q("DESCRIBE d", n=2500); e.q("SELECT name, content, size, folder_child_count, created_at, created_by_name FROM d ORDER BY name", n=1500)
    e.q("SELECT name FROM d"); e.q("SELECT count(*) FROM d"); e.q("SELECT content FROM d WHERE name = 'f1.md'"); e.q("SELECT name, content FROM d LIMIT 2"); e.q("SELECT count(*) FROM byname")
    _, new = e.q("SELECT * FROM t ORDER BY id"); e.say("   ", new)
    e.q("SELECT count(*) FROM t"); e.q("INSERT INTO t VALUES (9, 'z')"); e.q("SELECT * FROM t ORDER BY id"); e.say("[token requests]", len([x for x in e.reqs() if x[1] == "TOKEN"]))
    e.say("[metrics]", sorted({l.split("{")[0].split(" ")[0] for l in urllib.request.urlopen(f"http://127.0.0.1:{e.p+3}/metrics").read().decode().splitlines() if "sharepoint" in l.lower() or "graph" in l.lower()}))
def renew(e):
    e.ctl(expires=8); e.start(ds("sharepoint:me/path:/docs", "d")); e.q("SELECT count(*) FROM d"); time.sleep(10); e.q("SELECT count(*) FROM d", "after the token expired")
    e.ctl(expires=3600); time.sleep(9); e.q("SELECT count(*) FROM d", "new token for an hour"); last = [x[4] for x in e.reqs() if x[1] == "TOKEN"][-1]
    e.ctl(reject_tokens=[last]); e.q("SELECT count(*) FROM d", "token refused before it expires"); e.q("SELECT count(*) FROM d", "again")
def bearer(e):
    e.start(ds("sharepoint:me/path:/docs", "d", BT) + ds("sharepoint:me/path:/docs", "acc", BT, "acceleration: {enabled: true, refresh_check_interval: 3s}"))
    e.ctl(reject_tokens=["tok"], put={"docs/new.md": ["n", "2026-02-01T00:00:00Z"]}); e.q("SELECT count(*) FROM d", "expired bearer token, direct"); time.sleep(8); e.q("SELECT count(*) FROM acc", "accelerated"); e.status(); e.say("[ready]", e.get("/v1/ready")); e.logs("WARN", "ERROR", n=5)
    e.ctl(reject_tokens=[]); e.until("SELECT count(*) n FROM acc", lambda r: '"n":7' in r[1])
def throttle(e):
    e.start(ds("sharepoint:me/path:/docs", "d") + ds("sharepoint://me/tab/", "t", CC[:-1] + ", file_format: csv}"))
    e.ctl(mode="429"); e.q("SELECT name FROM d", "429 with Retry-After: 2, listing"); e.q("SELECT * FROM t", "429, sharepoint://"); e.ctl(mode="429content"); e.q("SELECT name, content FROM d ORDER BY name LIMIT 2", "429 on downloads"); e.q("SELECT * FROM t", "429 on downloads, sharepoint://")
    e.ctl(mode="503"); e.q("SELECT name FROM d", "503"); e.ctl(mode="ok"); e.q("SELECT count(*) FROM d", "after")
def refresh(e):
    e.start(ds("sharepoint:me/path:/docs", "d", CC, "acceleration: {enabled: true, refresh_check_interval: 4s}") + ds("sharepoint://me/tab/", "t", CC[:-1] + ", file_format: csv}", "acceleration: {enabled: true, refresh_check_interval: 4s}"))
    a = len(e.reqs()); time.sleep(9); new = e.reqs()[a:]; e.say("[9 s of unchanged refreshes] downloads: listing dataset", sum("ID" in x[2] and x[2].endswith("/content") for x in new), "sharepoint://", sum("tab" in x[2] and x[2].endswith("/content") for x in new))
    e.ctl(mode="429"); time.sleep(6); e.q("SELECT count(*) FROM d", "accelerated while throttled"); e.status(); e.ctl(mode="ok", put={"docs/new.md": ["n", "2026-02-01T00:00:00Z"]}); e.until("SELECT count(*) n FROM d", lambda r: '"n":7' in r[1]); e.logs("WARN", "ERROR", n=4)
def content_error(e):
    e.start(ds("sharepoint:me/path:/docs", "d", CC, "acceleration: {enabled: true, refresh_check_interval: 4s}")); e.ctl(mode="429content"); time.sleep(6); e.q("SELECT name, content FROM d ORDER BY name LIMIT 2", "accelerated content after downloads were throttled"); e.status()
def append(e):
    acc = "time_column: last_modified_at\ntime_format: timestamp\nacceleration:\n  enabled: true\n  refresh_mode: append\n  refresh_check_interval: 4s\n  primary_key: id\n  on_conflict: {id: upsert}"
    e.start(ds("sharepoint:me/path:/docs", "d", CC, acc)); e.q("SELECT count(*) FROM d"); a = len(e.reqs())
    e.ctl(put={"docs/f1.md": ["edited", "2026-02-01T00:00:00Z"], "docs/new.md": ["n", "2026-02-02T00:00:00Z"]}); e.until("SELECT name, content FROM d WHERE name IN ('f1.md','new.md') ORDER BY name", lambda r: "edited" in r[1] and "new.md" in r[1], 30); time.sleep(8)
    e.say("[downloads during appends]", sum(x[2].endswith("/content") for x in e.reqs()[a:]), "listings", sum(x[2].endswith("/children") for x in e.reqs()[a:])); e.q("SELECT name, last_modified_at FROM d ORDER BY name"); e.logs("WARN", "ERROR", n=4)
def silent(e):
    e.start(ds("sharepoint:me/path:/docs", "d")); e.ctl(mode="silent"); e.q("SELECT name FROM d", "server never answers, client waits 30 s", t=30)
    ts = [threading.Thread(target=e.sql, args=("SELECT name FROM d", 25)) for _ in range(12)]; [t.start() for t in ts]; time.sleep(3)
    e.q("SELECT 1", "SELECT 1 beside 12 waiting queries", t=5); e.say("[health]", e.get("/health")); [t.join() for t in ts]; e.ctl(mode="ok"); e.q("SELECT count(*) FROM d", "server answers again")
def down(e):
    e.ctl(mode="503"); e.start(ds("sharepoint:me/path:/docs", "d") + ds("sharepoint:drive:Documents/path:/docs", "byname") + ds("sharepoint://me/tab/", "t", CC[:-1] + ", file_format: csv}") + ds("sharepoint:me/path:/docs", "acc", CC, "acceleration: {enabled: true}"), wait=12)
    e.status(); e.q("SELECT count(*) FROM d"); e.q("SELECT count(*) FROM acc"); e.ctl(mode="ok")
    for n in ("d", "acc", "byname", "t"): e.until(f"SELECT count(*) n FROM {n}", lambda r: r[0] == 200, 60)
    e.say("[ready]", e.get("/v1/ready")); e.logs("WARN", "ERROR", n=8)
def big(e):
    e.ctl(many=400, size=1000000, delay=0.02); e.start(ds("sharepoint:me/path:/many", "m")); b = e.rss()
    e.ctl(reset=1); e.q("SELECT count(*) n FROM m WHERE content IS NOT NULL", "400 files of 1 MB", t=120); e.say("[most downloads at once]", e.ctl()["peak"], "[peak RSS MB] before", b, "after", e.rss())
    ls = [x for x in e.reqs() if "/children" in x[2]]; e.say("[listing pages]", [x[3] for x in ls][-3:])
def creds(e):
    e.start(ds("sharepoint://me/tab/", "a", CC[:-1] + ", file_format: csv}") + ds("sharepoint://me/tab/a.csv", "same") .replace(CC, CC[:-1] + ", file_format: csv}") + ds("sharepoint://me/tab/", "b", "{sharepoint_bearer_token: other, file_format: csv}"), wait=15); e.status()
    for n in ("a", "same", "b"): e.q(f"SELECT count(*) FROM {n}")
    e.logs("WARN", "ERROR", n=5)
def badsecret(e):
    e.ctl(mode="badsecret"); e.start(ds("sharepoint:drive:Documents/path:/docs", "byname") + ds("sharepoint:me/path:/docs", "d"), wait=20); e.q("SELECT count(*) FROM d"); e.status(); e.logs("WARN", "ERROR", n=5); e.say("[token requests]", [x[0] for x in e.reqs() if x[1] == "TOKEN"])
def formats(e, tag="{},1"):
    e.ctl(etag=tag); e.say("[eTags look like]", tag)
    P = lambda f: CC[:-1] + f", file_format: {f}}}"
    e.start(ds("sharepoint://me/tab/", "csv", P("csv")) + ds("sharepoint://me/tab/a.csv", "csv1", P("csv")) + ds("sharepoint://me/js/", "js", P("json")) + ds("sharepoint://me/nd/", "nd", P("jsonl")) + ds("sharepoint://me/pq/", "pq", P("parquet")) + ds("sharepoint://me/tab/", "acc", P("csv"), "acceleration: {enabled: true}"), wait=8)
    for n in ("csv", "csv1", "js", "nd", "pq", "acc"): e.q(f"SELECT * FROM {n} ORDER BY id")
    e.q("INSERT INTO csv VALUES (9, 'z')"); e.logs("WARN runtime", "ERROR", n=5)
def control(e): formats(e, "{}-1")
def accounts(e):
    P = lambda t: f"{{sharepoint_bearer_token: {t}, file_format: json}}"
    seen = {}
    for i in range(12):
        e.start(ds("sharepoint://me/js/", "a", P("tokA")) + ds("sharepoint://me/js/", "b", P("tokB")), wait=2)
        for n in "ab":
            k = len(e.reqs()); r = e.sql(f"SELECT count(*) FROM {n}"); t = sorted({x[5] for x in e.reqs()[k:] if x[1] == "GET"}); key = (n, r[0], str(t)); seen[key] = seen.get(key, 0) + 1
        e.spiced.kill(); e.spiced.wait()
    for k, v in sorted(seen.items()): e.say(f"dataset {k[0]} (its own token is tok{k[0].upper()}): status {k[1]}, tokens sent {k[2]}, in {v} of 12 starts")
def workarounds(e):
    J = CC[:-1] + ", file_format: json}"; C = CC[:-1] + ", file_format: csv}"
    e.start(ds("sharepoint://me/js/", "js", J) + ds("sharepoint://me/pq/", "pq", CC[:-1] + ", file_format: parquet}") + ds("sharepoint://me/tab/", "csv", C, "access: read_write") + ds("sharepoint:me/path:/tab", "raw", CC, "acceleration: {enabled: true}") + ds("sharepoint:me/path:/docs", "one", "{sharepoint_bearer_token: tokA}") + ds("sharepoint:me/path:/docs", "two", "{sharepoint_bearer_token: tokB}")
            + "views:\n  - name: v\n    sql: SELECT * FROM js\n    acceleration: {enabled: true}\n", wait=10)
    e.q("SELECT * FROM js"); e.q("SELECT count(*) FROM pq"); e.q("SELECT * FROM pq LIMIT 1"); e.q("SELECT * FROM v"); e.q("SELECT name, content FROM raw ORDER BY name")
    for n in ("one", "two"): _, r = e.q(f"SELECT count(*) FROM {n}"); e.say("   tokens sent", sorted({x[5] for x in r if x[1] == "GET"}))
    e.q("SELECT * FROM js WHERE id = 2"); e.q("INSERT INTO csv VALUES (9, 'z')")
    e.q("COPY (SELECT 1 AS id) TO 'sharepoint://me/out/x.csv'"); e.q("SELECT sum(id) FROM js", "again"); e.logs("WARN runtime", "ERROR", n=6)
def silentfile(e):
    e.start(ds("sharepoint://me/js/", "js", CC[:-1] + ", file_format: json}") + ds("sharepoint:me/path:/docs", "acc", CC, "acceleration: {enabled: true, refresh_check_interval: 3s}")); e.ctl(mode="silent"); e.q("SELECT * FROM js", "server never answers", t=15); time.sleep(6); e.q("SELECT count(*) FROM acc", "accelerated beside it"); e.ctl(mode="ok", put={"docs/new.md": ["n", "2026-02-01T00:00:00Z"]}); e.until("SELECT count(*) n FROM acc", lambda r: '"n":7' in r[1], 40)
def repair(e):
    acc = "time_column: last_modified_at\ntime_format: timestamp\nacceleration:\n  enabled: true\n  refresh_mode: append\n  refresh_check_interval: 3s\n  primary_key: id\n  on_conflict: {id: upsert}"
    e.ctl(mode="429content"); e.start(ds("sharepoint:me/path:/docs", "d", CC, acc)); Q = "SELECT name, content FROM d WHERE name = 'f1.md'"
    e.q(Q, "stored while downloads were refused"); e.ctl(mode="ok"); time.sleep(8); e.q(Q, "after 8 s of append refreshes with downloads working"); a = len(e.reqs()); time.sleep(4); e.say("   content requests in 4 s", sum(x[2].endswith("/content") for x in e.reqs()[a:]))
    r = urllib.request.Request(f"http://127.0.0.1:{e.p+1}/v1/datasets/d/acceleration/refresh", b'{"refresh_mode":"full"}', {"Content-Type": "application/json"}); x = urllib.request.urlopen(r, timeout=5); e.say("[full refresh requested]", x.status, x.read().decode()[:100]); e.until(Q, lambda r: "body 1" in r[1], 15)
def unkeyed(e):
    A = "time_column: last_modified_at\ntime_format: timestamp\nacceleration:\n  enabled: true\n  refresh_mode: append\n  refresh_check_interval: 3s"
    e.ctl(put={"docs/gone.md": ["bye", "2026-01-02T03:04:05Z"]}); e.start(ds("sharepoint:me/path:/docs", "plain", CC, A) + ds("sharepoint:me/path:/docs", "keyed", CC, A + "\n  primary_key: id\n  on_conflict: {id: upsert}") + ds("sharepoint:me/path:/docs", "whole", CC, "acceleration: {enabled: true, refresh_check_interval: 3s}"))
    e.ctl(put={"docs/f1.md": ["edited", "2026-02-01T00:00:00Z"]}, drop="docs/gone.md"); time.sleep(8)
    for n in ("plain", "keyed", "whole"): e.q(f"SELECT name, content FROM {n} WHERE name IN ('f1.md', 'gone.md') ORDER BY name, content")
def texts(e):
    P = lambda f: CC[:-1] + f", file_format: {f}}}"
    e.start(ds("sharepoint://me/docs/", "md", P("md")) + ds("sharepoint://me/docs/f1.md", "one", CC) + ds("sharepoint://me/js/", "js", P("json"), "has_metadata_table: true") + ds("sharepoint:me/path:/docs", "listing", CC, "has_metadata_table: true"), wait=8)
    for q in ("SELECT count(*) FROM md", "SELECT count(*) FROM one", "SELECT count(*) FROM js", "SELECT * FROM metadata.js", "SELECT count(*) FROM metadata.listing"): e.q(q)
    e.logs("WARN runtime", "ERROR", n=6)
ALL = [texts, unkeyed, repair, workarounds, silentfile, accounts, formats, control, basic, renew, bearer, throttle, refresh, content_error, append, silent, down, big, creds, badsecret]
def one(i, f):
    e = Env(f.__name__, 19000 + 10 * i)
    try: f(e)
    except Exception as x: e.say("PROBE ERROR", repr(x))
    finally: e.stop()
    return e
for i, f in enumerate(ALL):
    if not ONLY or f.__name__ in ONLY: print(f"\n===== {f.__name__}", flush=True); one(i, f)
