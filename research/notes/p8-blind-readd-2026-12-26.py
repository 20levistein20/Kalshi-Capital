#!/usr/bin/env python3
"""Blind re-add of desk P8 from the raw ledger only (read-only).  Run: cd <repo> && PYTHONPATH=. python3 research/notes/p8-blind-readd-2026-12-26.py
Reads: data/fills/*.jsonl, data/accounts/P8-*.json, data/equity/*.csv, data/fund/state.json, panel.frames / panel.outcomes.
Writes nothing but stdout."""
import glob, json, time
from collections import defaultdict
from engine import panel
from fund.perf import period_stats

D = "data"
BOTS = ["P8-01", "P8-02", "P8-03", "P8-04", "P8-05"]
fm = lambda ts: time.strftime("%m-%d %H:%M:%S", time.gmtime(ts))
split = lambda tok: tok.rsplit(":", 1)
mid_of = lambda tok: tok.rsplit(":", 1)[0]

fills = []
for f in sorted(glob.glob(f"{D}/fills/*.jsonl")):
    for ln in open(f):
        r = json.loads(ln)
        if r.get("bot") in BOTS:
            r["_file"] = f.split("/")[-1]
            fills.append(r)
fills.sort(key=lambda r: (r["ts"], r["bot"]))
out = panel.outcomes(D)                      # {market id: [yes payout, settle ts]}
acct = {b: json.load(open(f"{D}/accounts/{b}.json")) for b in BOTS}
state = json.load(open(f"{D}/fund/state.json"))
pod8 = state["pods"]["P8"]

print("=== (1a) every P8-01..05 fill row (settle rows included) ===")
print("ts(UTC)       bot    side   inst                                 qty    px    fee  mkr  pnl   fair")
for r in fills:
    print(f"{fm(r['ts'])} {r['bot']} {r['side']:6s} {r['inst']:36s} {r['qty']:5g} {r['px']:5.2f} {r['fee']:5.2f} {int(r['maker'])}  {r.get('pnl','')!s:8} {r.get('fair','')}")

# replay each bot's rows with average-cost accounting exactly as engine/broker.py (_apply, settle)
def replay(rows):
    pos = {}; real = 0.0; per_inst = defaultdict(float); fees = 0.0
    for r in rows:
        t, q, px, fee = r["inst"], r["qty"], r["px"], r["fee"]
        p = pos.setdefault(t, {"q": 0.0, "avg": 0.0})
        if r["side"] == "buy":
            p["avg"] = (p["q"] * p["avg"] + q * px) / (p["q"] + q); p["q"] += q
            real -= fee; per_inst[t] -= fee; fees += fee
        elif r["side"] == "sell":
            g = (px - p["avg"]) * q - fee; real += g; per_inst[t] += g; p["q"] -= q; fees += fee
        elif r["side"] == "settle":
            g = (px - p["avg"]) * p["q"]; real += g; per_inst[t] += g; p["q"] = 0.0
        if p["q"] < 1e-9: p["q"] = 0.0
    return real, per_inst, {t: p for t, p in pos.items() if p["q"] > 1e-9}, fees

print("\n=== (1b) per bot (counts exclude settle rows; account fields from data/accounts/<bot>.json) ===")
print("bot    fills buys sells settles lots_bought lots_sold gross_cost  fees(fills) fees(acct) real(fills) real(acct) diff   open_pos open_mark_val acct_cash acct_start n_fills(acct)")
bot_res = {}
for b in BOTS:
    rows = [r for r in fills if r["bot"] == b]
    bu = [r for r in rows if r["side"] == "buy"]; se = [r for r in rows if r["side"] == "sell"]; st = [r for r in rows if r["side"] == "settle"]
    cost = sum(r["qty"] * r["px"] for r in bu); fe = sum(r["fee"] for r in rows)
    real, per_inst, openpos, _ = replay(rows)
    a = acct[b]
    mv = sum(p["q"] * p["mk"] for p in a["pos"].values())
    bot_res[b] = dict(real=real, per_inst=per_inst, openpos=openpos, acct=a, mv=mv)
    print(f"{b} {len(bu)+len(se):5d} {len(bu):4d} {len(se):5d} {len(st):7d} {sum(r['qty'] for r in bu):11g} {sum(r['qty'] for r in se):9g} {cost:10.2f} {fe:11.2f} {a['fees']:10.2f} {real:11.4f} {a['real']:10.4f} {real-a['real']:+.4f} {len(a['pos']):8d} {mv:13.4f} {a['cash']:9.2f} {a['start']:10.2f} {a['n_fills']:6d}")

print("\n=== (1c) settlements: rows vs data/meta/settled.json + panel.outcomes ===")
settled_json = json.load(open(f"{D}/meta/settled.json"))
for r in fills:
    if r["side"] == "settle":
        m = mid_of(r["inst"]); side = r["inst"].rsplit(":", 1)[1]
        o = out.get(m); sj = settled_json.get(m)
        pay = None if o is None else (o[0] if side == "Y" else 1 - o[0])
        print(f"{r['bot']} {r['inst']} qty {r['qty']:g} row_px {r['px']} row_pnl {r.get('pnl')} | outcomes yes={o} settled.json={sj} -> side payout {pay} match={pay==r['px']}")
print("open positions (all P8 bots) whose market already has an outcome:")
n_open = 0
for b in BOTS:
    for t in acct[b]["pos"]:
        n_open += 1
        if mid_of(t) in out: print("  SETTLED-BUT-OPEN", b, t, out[mid_of(t)])
print(f"  ({n_open} open positions checked)")

print("\n=== (1d) P8 pod equity ===")
rows = defaultdict(list)
for f in sorted(glob.glob(f"{D}/equity/*.csv")):
    for ln in open(f):
        p = ln.strip().split(",")
        if len(p) >= 4: rows[p[1]].append((float(p[0]), float(p[2]), float(p[3])))
pr = rows["POD:P8"]; ts_l, eq_l, fl_l = pr[-1]
print(f"file data/equity/<day>.csv, id POD:P8: first row {fm(pr[0][0])} eq {pr[0][1]} flows {pr[0][2]}; last row {fm(ts_l)} eq {eq_l:.2f} flows {fl_l:.2f}")
life_eq = eq_l - fl_l
print(f"LIFE P&L (equity file) = {eq_l:.2f} - {fl_l:.2f} = {life_eq:.2f}")
t0 = 1797811200 + 0  # Mon 2026-12-21 00:00 UTC, start of the current ISO week (W52); fund.allocator.week_bounds
import datetime
d = datetime.datetime.fromtimestamp(ts_l, datetime.timezone.utc); wk0 = (datetime.datetime(d.year, d.month, d.day, tzinfo=datetime.timezone.utc) - datetime.timedelta(days=d.weekday())).timestamp()
prior = [r for r in pr if r[0] < wk0][-1]
wk_pnl = (eq_l - fl_l) - (prior[1] - prior[2])
ps = period_stats(pr, wk0, wk0 + 7 * 86400, 100000.0)
print(f"WEEK P&L (week from {fm(wk0)}; last row before = {fm(prior[0])} eq {prior[1]:.2f} flows {prior[2]:.2f}) = {wk_pnl:.2f}; fund.perf.period_stats pnl = {ps['pnl']:.2f}")
print(f"data/fund/state.json pods.P8: cash {pod8['cash']:.4f} flows {pod8['flows']:.4f} hwm {pod8['hwm']:.4f} week_capital {pod8['week_capital']:.4f} state {pod8['state']}")
print("bot rows in equity file, last row each:", {b: (fm(rows[b][-1][0]), rows[b][-1][1], rows[b][-1][2]) for b in BOTS if rows.get(b)})

print("\n=== (3) two independent sums of P8 life P&L ===")
# Sum A: fills + settlements (+ bid marks of open positions in the account files), plus pod-level cash residual
tot_real = sum(bot_res[b]["real"] for b in BOTS); tot_mv = sum(bot_res[b]["mv"] for b in BOTS)
tot_cost_open = sum(p["q"] * p["avg"] for b in BOTS for p in acct[b]["pos"].values())
open_unreal = tot_mv - tot_cost_open
perp_unreal = sum(len(acct[b].get("perp") or {}) for b in BOTS)
print(f"A: realised from fills+settles (replayed) = {tot_real:.4f}; open positions at bid: value {tot_mv:.4f} - cost {tot_cost_open:.4f} = unrealised {open_unreal:.4f}; perp positions in accounts: {perp_unreal}")
bot_pnl_A = tot_real + open_unreal
bot_flows = sum(acct[b].get("flows", acct[b]["start"]) for b in BOTS)
bot_eq = sum(acct[b]["cash"] + sum(p["q"] * p["mk"] for p in acct[b]["pos"].values()) for b in BOTS)
print(f"   sum of bot (realised+unrealised) = {bot_pnl_A:.4f}; sum bot eq - bot flows (accounts) = {bot_eq - bot_flows:.4f}")
pod_resid = pod8["cash"] + bot_flows - pod8["flows"]
print(f"   pod cash {pod8['cash']:.4f} + bot flows {bot_flows:.2f} - pod flows {pod8['flows']:.4f} = pod-level residual {pod_resid:.4f}")
A = bot_pnl_A + pod_resid
state_eq = pod8["cash"] + bot_eq
print(f"   A total = {A:.4f}; state.json-implied pod equity {state_eq:.4f}")
print(f"B: equity file life P&L = {life_eq:.4f} (row {fm(ts_l)}); equity-file POD eq {eq_l:.2f} vs state-implied {state_eq:.2f}")
print(f"   A - B = {A - life_eq:+.4f}  -> ties to the cent: {abs(round(A,2)-round(life_eq,2))<0.005}")
# cross-check at identical timestamp: bot rows vs pod row
last_ts = max(rows[b][-1][0] for b in BOTS if rows.get(b))
print("   (bot rows' latest ts", fm(last_ts), "; pod row ts", fm(ts_l), ")")

print("\n   P&L by position (realised + open at bid, fee included), largest |share| first; share of A:")
pp = []
for b in BOTS:
    for t, g in bot_res[b]["per_inst"].items():
        p = acct[b]["pos"].get(t)
        u = p["q"] * (p["mk"] - p["avg"]) if p else 0.0
        # open positions: the replayed realised part (buy fees) is in per_inst; add unrealised
        pp.append((b, t, g + u, g, u, p is not None))
for b, t, tot, g, u, op in sorted(pp, key=lambda x: -abs(x[2]))[:12]:
    print(f"   {b} {t:34s} total {tot:+9.4f} (realised {g:+9.4f} unreal {u:+8.4f}) {'OPEN' if op else 'closed/settled'}  share {tot / A * 100 if A else 0:6.1f}%")
print("   by bot: " + "; ".join(f"{b} {bot_res[b]['real'] + sum(p['q']*(p['mk']-p['avg']) for p in acct[b]['pos'].values()):+.4f}" for b in BOTS))

print("\n=== (2) P8-05 fills vs recorded frames ===")
fr = list(panel.frames(D, start=min(r["ts"] for r in fills if r["bot"] == "P8-05") - 7200))
last = fr[-1]
byid = lambda f: {m["id"]: m for m in f["markets"]}
lastm = byid(last)
print(f"frames loaded {len(fr)}; latest frame {fm(last['ts'])}")
q = lambda m, k: None if m is None else m.get(k)
def yq(m): return "n/a" if m is None else f"{m.get('yb')}/{m.get('ya')}"
p05 = [r for r in fills if r["bot"] == "P8-05"]
tot = 0.0
print("fill(UTC)   inst side px   lots fee   fair | frame before(ts<fill) yb/ya | same-tick frame yb/ya | first frame>=fill+150s (ts) yb/ya | now bid(side) | P&L now | settled?")
for r in p05:
    m, side = split(r["inst"])
    before = [f for f in fr if f["ts"] < r["ts"] - 1e-6]; tick = [f for f in fr if abs(f["ts"] - r["ts"]) < 1e-6]
    after = [f for f in fr if f["ts"] >= r["ts"] + 150]
    fb = byid(before[-1]).get(m) if before else None; ft = byid(tick[0]).get(m) if tick else None
    fa = after[0] if after else None; fam = byid(fa).get(m) if fa else None
    nb = lastm.get(m, {}).get("yb" if side == "Y" else "nb")
    pnl = r["qty"] * (nb - r["px"]) - r["fee"] if nb is not None else None
    tot += pnl or 0
    print(f"{fm(r['ts'])} {m[2:]} {side} {r['px']:.2f} {r['qty']:g} {r['fee']:.2f} {r.get('fair')} | {fm(before[-1]['ts']) if before else '-'} {yq(fb)} | {yq(ft)} | {fm(fa['ts']) if fa else '-'} {yq(fam)} | {nb} | {pnl:+.2f} | {'YES '+str(out[m]) if m in out else 'no'}")
print(f"sum of bid-marked fill P&L now = {tot:+.4f}; account P8-05 open (value - cost) = " + f"{sum(p['q']*(p['mk']-p['avg']) for p in acct['P8-05']['pos'].values()):+.4f}; acct real {acct['P8-05']['real']}")
print("open P8-05 positions: " + "; ".join(f"{t[2:]} q{p['q']:g} avg {p['avg']:.4f} mk {p['mk']}" for t, p in acct["P8-05"]["pos"].items()))

print("\n=== (3b) top-3 P&L carriers: recorded frames around the rows (YES bid/ask, sizes; NO side = 1 - YES) ===")
for b, t in [("P8-03", "K:KXGOLDD-26DEC2117-T3618:N"), ("P8-02", "K:KXBRENTD-26DEC2117-T88:Y"), ("P8-01", "K:KXGOLDD-26DEC2117-T3648:Y")]:
    m = mid_of(t)
    rws = [r for r in fills if r["bot"] == b and r["inst"] == t]
    lo, hi = min(r["ts"] for r in rws) - 3600, max(r["ts"] for r in rws) + 3600
    print(f"{b} {t}: rows " + ", ".join(f"{r['side']} {r['qty']:g}@{r['px']} {fm(r['ts'])}" for r in rws[:6]) + (" ..." if len(rws) > 6 else ""))
    for f in panel.frames(D, start=lo, end=hi):
        mk_ = byid(f).get(m)
        if mk_: print(f"   frame {fm(f['ts'])} yb {mk_.get('yb')} x{mk_.get('ybs')} ya {mk_.get('ya')} x{mk_.get('yas')} nb {mk_.get('nb')} na {mk_.get('na')} last {mk_.get('last')}")

print("\n=== (3c) taker rows vs the recorded same-timestamp frame (held-side ask for buys / bid for sells; sizes of that level) ===")
allfr = list(panel.frames(D, start=min(r["ts"] for r in fills) - 60))
bts = {round(f["ts"], 3): f for f in allfr}
for r in fills:
    if r["side"] == "settle" or r["maker"]: continue
    f = bts.get(round(r["ts"], 3)); m, side = split(r["inst"])
    mk_ = byid(f).get(m) if f else None
    if mk_ is None: print(f"{r['bot']} {fm(r['ts'])} {r['side']} {r['inst']} {r['qty']:g}@{r['px']}: no same-ts frame"); continue
    if r["side"] == "buy": lvl, sz = (mk_.get("na"), mk_.get("ybs")) if side == "N" else (mk_.get("ya"), mk_.get("yas"))
    else: lvl, sz = (mk_.get("nb"), mk_.get("yas")) if side == "N" else (mk_.get("yb"), mk_.get("ybs"))
    print(f"{r['bot']} {fm(r['ts'])} {r['side']:4s} {r['inst'][2:]:28s} {r['qty']:6g}@{r['px']:.2f} | recorded held-side {'ask' if r['side']=='buy' else 'bid'} {lvl} size {sz}")
