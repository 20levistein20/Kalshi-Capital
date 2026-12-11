"""P6-04 rule audit of P3's live bots (read-only: data/snaps, data/cache, engine code). PM P3, 2026-12-11 bell C.

LESSONS (P6-04): "a safety guard must deny when it cannot evaluate ... take a market your parser rejects but your
admission accepts, and assert it cannot trade." This runs P3-06's OWN candidates() and manage() (seated PARAMS) on
real snapshots with planted conditions, and prints how many orders each fail-open path would let through.

  T1  P3-06 model guard.  candidates() applies the spot/vol 1-sd check only `if mdl is not None` (:198). A BTC/ETH
      bucket whose Coinbase model is missing therefore trades on the ladder-tail check alone. Each snapshot is run
      twice: models = proxy (spot = the KXBTCD/KXETHD ladder's 50% crossing, sigma = max(20%, DVOL now)) and
      models = {} (feed missing). Extra BTC/ETH candidates in the second run = what the hole admits.
  T2  P3-06 fade guard.  manage() fades a resting NO bid only `elif y0 is not None` (:153), y0 = memory["post"].
      A planted resting bid whose YES ask rose 5c is run with post = {token: y0} and with post = {} (memory lost).
  T3  engine/adapters/ext.py (:59) sets ts = now on a FAILED fetch and keeps the old data, so every bot's
      `now - ts > max_age` check is blind to a feed outage. Printed: data/cache/ext.json ts vs the payload's own
      exchange timestamp (Coinbase `time`, Deribit `usOut`), which a strategy could check instead.
Usage: python3 pods/P3/research/failopen_p3.py [hours back, default 48]
"""
import datetime, glob, gzip, json, sys, time

sys.path.insert(0, ".")
from types import SimpleNamespace as NS
from engine.model import Market
from engine.sdk import _fee
from fund.subjects import subject_key
from strategies.p3_ranges.p3_tail_maker import BracketTailMaker

CFG = json.load(open("config/fund.json"))
T = BracketTailMaker.__new__(BracketTailMaker)
T.p = NS(**BracketTailMaker.PARAMS)
CACHE = json.load(open("data/cache/ext.json"))
DVOL = {u: float(((CACHE.get(f"deribit_dvol_{u.lower()}") or {}).get("data") or {}).get("result", {}).get("index_price") or 0) / 100
        for u in ("BTC", "ETH")}


class Ctx:
    def __init__(self, ts, ms):
        self.now, self.markets = ts, ms
        self.by_id = {m["id"]: m for m in ms}

    def subject(self, m):
        return subject_key(m)

    def pos(self, tok):
        return 0.0

    def get(self, mid):
        return self.by_id.get(mid.rsplit(":", 1)[0] if mid.endswith((":Y", ":N")) else mid)

    def cost_per(self, mid, px, maker=False):
        m = self.get(mid)
        return px + (_fee(CFG, m, px, 100, maker) / 100.0 if m is not None else 0.0)


def proxy_spot(ms, und, close):
    """Strike where the threshold ladder's YES mid crosses 0.5 (same close if listed, else the nearest close)."""
    lad = [m for m in ms if m.get("series") == f"KX{und}D" and (m.get("strike") or {}).get("type") in ("greater", "greater_or_equal")
           and m.get("yb") is not None and m.get("ya") is not None]
    if not lad:
        return None
    c = min({m["close"] for m in lad}, key=lambda x: abs(x - close))
    rows = sorted(((float(m["strike"]["floor"]), (m["yb"] + m["ya"]) / 2) for m in lad if m["close"] == c))
    for (k0, p0), (k1, p1) in zip(rows, rows[1:]):
        if p0 >= 0.5 >= p1 and p0 > p1:
            return k0 + (p0 - 0.5) / (p0 - p1) * (k1 - k0)
    return None


hours = float(sys.argv[1]) if len(sys.argv) > 1 else 48.0
print("T1  P3-06 model guard: BTC/ETH candidates with a model vs with models = {} (feed missing)")
print(f"{'snapshot':<12} {'with model':>10} {'no model':>9} {'extra':>6}  extra markets (ya, |c-spot|/sd)")
tot_w = tot_n = snaps = 0
for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
    s = json.load(gzip.open(f))
    if not s.get("ok") or s["ts"] < time.time() - 3600 * hours:
        continue
    ms = [Market(d) for d in s["markets"] if (d.get("series") or "").startswith(("KXBTC", "KXETH"))
          and d.get("status", "active") == "active"]
    ctx = Ctx(s["ts"], ms)
    models = {}
    for und in ("BTC", "ETH"):
        sp = proxy_spot(ms, und, s["ts"] + 86400)
        if sp:
            models[und] = (sp, max(T.p.vol_floor, DVOL[und]))
    w = {r[1]: r for r in T.candidates(ctx, models, {}, set()) if r[2].get("und") in ("BTC", "ETH")}
    n = {r[1]: r for r in T.candidates(ctx, {}, {}, set()) if r[2].get("und") in ("BTC", "ETH")}
    extra = sorted(set(n) - set(w))
    desc = []
    for mid in extra[:4]:
        m = n[mid][2]
        sp, sig = models.get(m["und"], (None, None))
        if sp:
            from strategies.p3_ranges.p3_tail_maker import centre
            sd = sp * sig * ((m["close"] - s["ts"]) / (365.0 * 86400)) ** 0.5
            desc.append(f"{mid[2:]} ya={m['ya']:.2f} {abs(centre(m) - sp) / sd:.2f}sd")
    snaps += 1
    tot_w += len(w)
    tot_n += len(n)
    print(f"{time.strftime('%m-%d %H:%MZ', time.gmtime(s['ts'])):<12} {len(w):>10} {len(n):>9} {len(extra):>6}  {'; '.join(desc)}")
print(f"snapshots {snaps}: candidate-snaps with model {tot_w}, without {tot_n}, admitted only by the hole {tot_n - tot_w}")

print("\nT2  P3-06 fade guard (planted): resting NO bid posted at YES 0.06, YES ask now 0.11 (+5c > fade_up 3c)")
mk = Market({"id": "K:PLANT-B1", "series": "KXBTC", "und": "BTC", "close": time.time() + 86400, "ya": 0.11, "yb": 0.10,
             "strike": {"type": "between", "floor": 1, "cap": 2}})


class C2(Ctx):
    resting = [NS(side="buy", inst="K:PLANT-B1:N", id="o1")]

    def __init__(self):
        super().__init__(time.time(), [mk])
        self.cancelled = []

    def cancel(self, oid):
        self.cancelled.append(oid)

    def trades(self, mid):
        return []


for label, post in (("post = {tok: 0.06}", {"K:PLANT-B1:N": 0.06}), ("post = {} (memory lost)", {})):
    c = C2()
    live = T.manage(c, post, {})
    print(f"  {label:<26} -> cancelled {c.cancelled or 'NONE'}; still resting {sorted(live) or 'none'}")

print("\nT3  engine ext.py: cache ts vs the payload's own exchange time")
for k in ("coinbase_btc", "coinbase_eth", "deribit_dvol_btc", "deribit_dvol_eth"):
    v = CACHE.get(k) or {}
    d = v.get("data") or {}
    if "time" in d:
        own = datetime.datetime.fromisoformat(d["time"][:26].rstrip("Z") + "+00:00").timestamp()
    else:
        own = (d.get("usOut") or 0) / 1e6
    print(f"  {k:<18} cache ts {v.get('ts'):.0f}  payload {own:.0f}  payload - ts {own - v.get('ts', 0):+.0f}s  err {v.get('err')}")

acct = json.load(open("data/accounts/P3-06.json"))
post = (acct.get("mem") or {}).get("post") or {}
rest = [o.get("inst") for o in acct.get("orders", []) if o.get("side", "buy") == "buy"]
unarmed = [t for t in rest if t not in post]
print(f"\nLIVE  P3-06 resting buys {len(rest)}, fade guard armed {len(rest) - len(unarmed)}, UNARMED {unarmed or 'none'}")
