"""Runs a spicescript's own steps without its runner: steps.py <script> <spiced>. PostgreSQL is the oracle."""
import json, os, re, subprocess, sys, time, urllib.request, urllib.error, yaml
script = yaml.safe_load(open(sys.argv[1])); spiced = sys.argv[2]
NS = "i0_default"; PORT = "18081"
def sub(v):
    if isinstance(v, str): return v.replace("${sources.cosmos.namespace}", NS).replace("${sources.cosmos.port.8081}", PORT)
    if isinstance(v, dict): return {k: sub(x) for k, x in v.items()}
    if isinstance(v, list): return [sub(x) for x in v]
    return v
def sh(*a, inp=None): return subprocess.run(a, input=inp, capture_output=True, text=True, timeout=120)
src = script["sources"]["cosmos"]
sh("docker", "run", "-d", "--name", "cosmos", "-p", PORT + ":8081", src["image"], *src["command"])
sh("docker", "run", "-d", "--name", "ref", "-e", "POSTGRES_PASSWORD=pw", "postgres:18")
def up(name, cmd):
    for _ in range(60):
        if sh("docker", "exec", name, "sh", "-c", cmd).returncode == 0: return
        time.sleep(1)
    sys.exit(name + " is not up")
up("cosmos", src["ready"]); up("ref", "pg_isready -h 127.0.0.1 -U postgres")
def pg(sql):
    r = sh("docker", "exec", "-i", "ref", "psql", "-h", "127.0.0.1", "-U", "postgres", "-v", "ON_ERROR_STOP=1", "-qAt", inp=sql)
    if r.returncode: raise Exception(r.stderr)
    return r.stdout
def http(path, body, method="POST"):
    try: return 200, urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8090" + path, data=body.encode(), method=method, headers={"content-type": "application/json" if body == "{}" else "text/plain"}), timeout=30).read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
def norm(v):
    if isinstance(v, bool) or v is None: return v
    if isinstance(v, (int, float)): return float(v)
    if isinstance(v, str):
        try: return float(v)
        except ValueError: return v
    return v
def rows_spice(sql):
    code, out = http("/v1/sql", sql)
    if code != 200: raise Exception(out)
    return [[norm(x) for x in r.values()] for r in json.loads(out or "[]")]
key = lambda r: json.dumps(r, sort_keys=True)
bad = n = 0
def check(i, what, ok, detail=""):
    global bad, n; n += 1; bad += not ok
    print(("ok   " if ok else "FAIL ") + f"{i:2} {what[:110]} {'' if ok else detail}", flush=True)
for i, step in enumerate(sub(script["steps"]), 1):
    t = time.time()
    if "source-exec" in step:
        (s, cmd), = step["source-exec"].items()
        if s == "ref": pg(cmd); check(i, "source-exec ref", True)
        else:
            r = sh("docker", "exec", "cosmos", "sh", "-c", cmd); check(i, f"source-exec cosmos {time.time()-t:.1f}s", r.returncode == 0, r.stdout[-400:] + r.stderr[-400:])
    elif "start" in step:
        os.makedirs("/tmp/run", exist_ok=True); yaml.safe_dump(sub(script["spicepod"]), open("/tmp/run/spicepod.yaml", "w"), sort_keys=False)
        subprocess.Popen([spiced], cwd="/tmp/run", stdout=open("/tmp/run/log", "w"), stderr=subprocess.STDOUT)
        ok = False
        for _ in range(60):
            try: ok = http("/v1/ready", "", "GET")[0] == 200
            except Exception: ok = False
            if ok: break
            time.sleep(0.5)
        check(i, f"ready after {time.time()-t:.1f}s", ok, open("/tmp/run/log").read()[-3000:])
    elif "query" in step:
        q = step["query"]; end = t + int(str(step.get("eventually", "0s"))[:-1])
        while True:
            try:
                if "expect-error" in step:
                    code, out = http("/v1/sql", q); ok = code != 200 and step["expect-error"] in out; detail = out
                else:
                    got = rows_spice(q)
                    want = [[norm(x) for x in r] for r in step["expect"]["rows"]] if "expect" in step else [[norm(x) for x in r] for r in json.loads(pg("SELECT coalesce(json_agg(a), '[]') FROM (SELECT (SELECT json_agg(value) FROM json_each(row_to_json(x))) a FROM (" + q + ") x) y"))]
                    ok = sorted(got, key=key) == sorted(want, key=key) and len(got) > 0; detail = f"\n     got  {got[:12]}\n     want {want[:12]}"
            except Exception as e: ok, detail = False, repr(e)[:600]
            if ok or time.time() > end: break
            time.sleep(1)
        check(i, q, ok, detail)
    elif "explain" in step:
        out = http("/v1/sql", "EXPLAIN " + step["explain"])[1]; plan = " ".join(r["plan"] for r in json.loads(out)); check(i, "explain " + step["explain"], all(c in plan for c in step["contains"]), plan)
    elif "refresh" in step:
        code, out = http(f"/v1/datasets/{step['refresh']}/acceleration/refresh", "{}"); time.sleep(3); check(i, "refresh " + step["refresh"], code < 300 or code == 201, out)
    elif "stop-source" in step: sh("docker", "stop", "-t", "5", "cosmos"); check(i, "stop-source", True)
    elif "start-source" in step: sh("docker", "start", "cosmos"); up("cosmos", src["ready"]); check(i, "start-source", True)
    else: sys.exit(f"step {i}: {step}")
print(f"{n} checks, {bad} failed")
sys.exit(1 if bad else 0)
