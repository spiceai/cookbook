"""Compares Spice's answers with ones computed from the recipe's JSON files. check.py <before|after>"""
import collections, json, pathlib, sys, time, urllib.request
D = pathlib.Path("data"); Q = pathlib.Path("queries"); phase = sys.argv[1]; fail = 0
products = json.loads((D / "products.json").read_text()); orders = json.loads((D / "orders.json").read_text())
if phase == "after": orders += json.loads((D / "new-orders.json").read_text())
def sql(q):
    r = urllib.request.Request("http://localhost:8090/v1/sql", q.strip().rstrip(";").encode(), {"Cache-Control": "no-cache", "Accept": "application/json"})
    return [list(x.values()) for x in json.load(urllib.request.urlopen(r, timeout=60))]
norm = lambda rows: [[round(float(v), 6) if isinstance(v, (int, float)) and not isinstance(v, bool) else v for v in r] for r in rows]
def check(name, got, want):
    global fail
    same = len(want) > 0 and norm(got) == norm(want)
    print("ok  " if same else "FAIL", name, f"({len(want)} rows)"); fail |= not same
    if not same: print("  got ", got, "\n  want", want)
price = {p["id"]: p for p in products}; rev = collections.Counter()
for o in orders:
    for i in o["items"]: rev[price[i["product_id"]]["category"]] += i["quantity"] * price[i["product_id"]]["price"]
if phase == "after":
    t = time.time()
    while len(sql("SELECT id FROM orders")) != len(orders) and time.time() - t < 40: time.sleep(1)
    print(f"new orders visible after {time.time() - t:.0f} s")
sel = lambda *k: sql(f"SELECT {', '.join(k)} FROM products ORDER BY id")
check("products", sql((Q / "1-products.sql").read_text()), [[p["id"], p["name"], p["price"], p.get("size", {}).get("weight_kg")] for p in products])
check("other columns", sel("category", "in_stock", "size['length_cm']"), [[p["category"], p["in_stock"], p.get("size", {}).get("length_cm")] for p in products])
check("filter", sql((Q / "2-filter.sql").read_text()), sorted(([p["name"], p["price"]] for p in products if p["category"] == "cycling" and p["price"] < 100), key=lambda r: r[1]))
check("orders", sql("SELECT id, customer, ordered_at FROM orders ORDER BY id"), [[o["id"], o["customer"], o["ordered_at"]] for o in orders])
check("revenue", sql((Q / "4-revenue.sql").read_text()), sorted(([k, v] for k, v in rev.items()), key=lambda r: -r[1]))
sys.exit(fail)
