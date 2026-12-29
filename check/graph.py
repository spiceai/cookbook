"""Stand-in for Microsoft Graph and the Entra token endpoint, behind an HTTPS proxy.
usage: graph.py PORT CERT KEY LOG   (state is changed with POST http://127.0.0.1:PORT/_ctl)"""
import sys, ssl, json, threading, time, re, urllib.parse, http.server
PORT, CERT, KEY, LOG = int(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
S = dict(etag="{},1", mode="ok", expires=3600, page=200, delay=0.0, reject_tokens=[])
L = threading.Lock(); T0 = time.time(); N = dict(tok=0, inflight=0, peak=0)
FILES = {}   # path -> (bytes, mtime)
def put(p, b, m="2026-01-02T03:04:05Z"): FILES[p] = (b, m)
for i in range(5): put(f"docs/f{i}.md", f"body {i}".encode())
put("docs/sub/deep.md", b"deep"); put("tab/a.csv", b"id,v\n1,a\n2,b\n"); put("tab/b.csv", b"id,v\n3,c\n"); put("js/a.json", b'[{"id":1,"v":"a"},{"id":2,"v":"b"}]'); put("nd/a.jsonl", b'{"id":1,"v":"a"}\n{"id":2,"v":"b"}\n')
if len(sys.argv) > 5: put("pq/a.parquet", open(sys.argv[5], "rb").read())
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(CERT, KEY)
def log(*a):
    with L, open(LOG, "a") as f: f.write(json.dumps([round(time.time()-T0, 2), *a]) + "\n")
def item(p):
    u = {"user": {"id": "u1", "displayName": "Ann"}}
    d = dict(createdBy=u, lastModifiedBy=u, createdDateTime="2026-01-01T00:00:00Z", id="ID" + p.replace("/", "~"),
             name=p.rsplit("/", 1)[-1], webUrl="https://contoso.sharepoint.com/" + p)
    if p in FILES:
        b, m = FILES[p]; e = str(hash((b, m)) & 0xffff)
        d.update(size=len(b), eTag='"' + S["etag"].format("{" + e + "}") + '"', cTag=f'"c:{e},1"', lastModifiedDateTime=m, file={"mimeType": "text/plain"})
    else:
        kids = children(p); d.update(size=0, eTag='"d,1"', lastModifiedDateTime="2026-01-01T00:00:00Z", folder={"childCount": len(kids)})
    return d
def children(p):
    pre = p + "/" if p else ""
    return sorted({pre + f[len(pre):].split("/")[0] for f in FILES if f.startswith(pre)})
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"; host = ""
    def log_message(self, *a): pass
    def out(self, code, body=b"", **h):
        if not isinstance(body, bytes): body = json.dumps(body).encode(); h.setdefault("Content_Type", "application/json")
        self.send_response(code)
        for k, v in h.items(): self.send_header(k.replace("_", "-"), v)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_CONNECT(self):
        self.send_response(200); self.end_headers()
        host = self.path.split(":")[0]
        try: s = ctx.wrap_socket(self.connection, server_side=True)
        except Exception as e: log("TLS", host, repr(e)); self.close_connection = True; return
        self.connection = s; self.rfile = s.makefile("rb"); self.wfile = s.makefile("wb", 0); self.host = host
        self.close_connection = False
    def do_POST(self):
        b = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.path == "/_ctl":
            c = json.loads(b)
            for p, v in c.pop("put", {}).items(): put(p, v[0].encode(), v[1])
            if d := c.pop("drop", 0): FILES.pop(d, 0)
            if n := c.pop("many", 0):
                for i in range(n): put(f"many/m{i:04}.md", b"x" * c.get("size", 10))
            if c.pop("reset", 0): N.update(peak=0)
            S.update({k: v for k, v in c.items() if k in S}); return self.out(200, dict(S, **N))
        f = dict(urllib.parse.parse_qsl(b.decode())); 
        if self.path.endswith("/token"):
            if S["mode"] == "badsecret":
                log("TOKEN", f.get("grant_type"), 401); return self.out(401, dict(error="invalid_client", error_description="AADSTS7000215: Invalid client secret provided."))
            with L: N["tok"] += 1; t = f"T{N['tok']}"
            log("TOKEN", f.get("grant_type"), 200, t)
            return self.out(200, dict(token_type="Bearer", expires_in=S["expires"], ext_expires_in=S["expires"], access_token=t))
        log("POST", self.host + self.path); self.out(404, {})
    def do_PUT(self):
        b = self.rfile.read(int(self.headers.get("Content-Length") or 0)); p = urllib.parse.unquote(self.path)
        log("PUT", p, len(b)); m = re.search(r"root:/?(.*?):?/content", p); put(m[1], b, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())); self.out(201, item(m[1]))
    def do_GET(self):
        with L: N["inflight"] += 1; N["peak"] = max(N["peak"], N["inflight"])
        try: self.get()
        finally:
            with L: N["inflight"] -= 1
    def get(self):
        u = urllib.parse.urlsplit(self.path); p = urllib.parse.unquote(u.path); q = dict(urllib.parse.parse_qsl(u.query))
        tok = (self.headers.get("Authorization") or "").replace("Bearer ", "")
        isc = p.endswith("/content"); m = S["mode"]
        rec = lambda c: log("GET", self.host + p, u.query, self.headers.get("Range") or "", tok, c)
        if m == "silent": rec("silent"); time.sleep(600); return
        if m == "429" or (m == "429content" and isc):
            rec(429); return self.out(429, dict(error=dict(code="TooManyRequests", message="The request has been throttled")), Retry_After="2")
        if m == "503": rec(503); return self.out(503, dict(error=dict(code="serviceNotAvailable", message="down")))
        if m == "403": rec(403); return self.out(403, dict(error=dict(code="accessDenied", message="Access denied")))
        if tok in S["reject_tokens"]: rec(401); return self.out(401, dict(error=dict(code="InvalidAuthenticationToken", message="Lifetime validation failed, the token is expired.")))
        time.sleep(S["delay"] if isc else 0)
        if p.rstrip("/").endswith("/drives"): rec(200); return self.out(200, dict(value=[dict(id="b!d1", name="Documents")]))
        x = re.search(r"/items/ID([^/]*)(/content|/children)?$", p)
        if x: path, tail = x[1].replace("~", "/"), x[2] or ""
        else:
            x = re.search(r"/root:?/?(.*?):?/?(/?content|/?children)?$", p)
            if not x: rec(404); return self.out(404, dict(error=dict(code="itemNotFound", message="?")))
            path, tail = x[1].strip("/:"), "/" + (x[2] or "").strip("/")
        if tail == "/children":
            k = children(path)
            if not k: rec(404); return self.out(404, dict(error=dict(code="itemNotFound", message="The resource could not be found.")))
            n = min(int(q.get("$top", S["page"])), S["page"]) if int(q.get("$top", 1)) > 0 else S["page"]; a = int(q.get("$skiptoken", 0)); rec(200)
            r = dict(value=[item(c) for c in k[a:a+n]])
            if a + n < len(k): r["@odata.nextLink"] = f"https://{self.host}{u.path}?$skiptoken={a+n}" + (f"&$top={q['$top']}" if "$top" in q else "")
            return self.out(200, r)
        if path not in FILES and not children(path): rec(404); return self.out(404, dict(error=dict(code="itemNotFound", message="The resource could not be found.")))
        if tail == "/content":
            b = FILES[path][0]; r = self.headers.get("Range"); y = r and re.match(r"bytes=(\d*)-(\d*)$", r)
            if y:
                a = int(y[1]) if y[1] else len(b) - int(y[2]); z = int(y[2]) + 1 if y[1] and y[2] else len(b); z = min(z, len(b)); rec(206)
                return self.out(206, b[a:z], Content_Range=f"bytes {a}-{z-1}/{len(b)}")
            rec(200); return self.out(200, b)
        rec(200); self.out(200, item(path))
class Srv(http.server.ThreadingHTTPServer): daemon_threads = True; request_queue_size = 256
Srv(("127.0.0.1", PORT), H).serve_forever()
