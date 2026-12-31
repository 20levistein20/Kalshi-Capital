"""P7 blind audit: buy-the-favourite on KXHORMUZ* ladders ~24 h before close, YES at the ask, held to settlement.

Written independently (no import of p7_hormuz_* or scripts/cell.py). Reads ONLY through
`from engine import panel` default readers (in-sample window; no holdout argument is ever passed) plus the raw
`data/snaps/` frames and `data/meta/settled.json` for the hand-verification section (never data/meta/panel/history).
Run: python3 -I research/notes/code/p7_hormuz_fav_blind.py
"""
import gzip
import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))          # python3 -I drops the script dir / cwd from sys.path
from engine import panel               # noqa: E402

DATA = ROOT / "data"
SERIES = ("KXHORMUZWEEKLY", "KXHORMUZPEAK")
HORIZONS = (6, 24, 72)
HALF_WIDTH = 0.5                       # window [h-0.5, h+0.5] hours to close
MID_LO, MID_HI, MAX_SPREAD = 85, 97, 5  # cents
FEE_K = 0.07


def utc(t):
    return time.strftime("%Y-%m-%d %H:%M", time.gmtime(t))


def cents(x):
    return int(round(x * 100))


# ---------------------------------------------------------------- 1. collect candidate frames
# For (series, horizon, event): remember, per frame ts, the target-series rows whose time to close is in the window.
# Sources: the hourly candle frames (history_frames) and the engine's own ~31-min frames (frames); default readers.
cand = defaultdict(lambda: defaultdict(list))        # (series, h, event) -> frame ts -> [market rows]
rung_best = {}                                        # (series, h, market id) -> (ts, row)   (per-rung newest, sensitivity)
src_of = {}                                           # event -> source


def scan(frames_iter, source):
    for fr in frames_iter:
        ts = fr["ts"]
        for m in fr.get("markets") or []:
            s = m.get("series")
            if s not in SERIES or m.get("close") is None:
                continue
            ttc = (m["close"] - ts) / 3600.0
            if ttc <= 0:
                continue
            for h in HORIZONS:
                if h - HALF_WIDTH - 1e-9 <= ttc <= h + HALF_WIDTH + 1e-9:
                    cand[(s, h, m["event"])][ts].append(m)
                    key = (s, h, m["id"])
                    if key not in rung_best or ts > rung_best[key][0]:
                        rung_best[key] = (ts, m)
                    src_of.setdefault(m["event"], source)


scan(panel.history_frames(str(DATA)), "hourly-candle")
scan(panel.frames(str(DATA)), "engine-frame")
OUT = panel.outcomes(str(DATA))
PRINTS = panel.prints(str(DATA))
SERIES_OF_EVENT = {}


def picks_for(series, h, per_rung=False):
    """list of dicts, one per qualifying rung: event, close, id, ts, bid, ask, mid, spread, res."""
    rows = []
    if per_rung:
        sel = defaultdict(list)
        for (s, hh, mid), (ts, m) in rung_best.items():
            if s == series and hh == h:
                sel[m["event"]].append((ts, m))
    else:
        sel = {}
        for (s, hh, ev), byts in cand.items():
            if s == series and hh == h:
                t = max(byts)                                  # newest frame in the window
                sel[ev] = [(t, m) for m in byts[t]]
    for ev, lst in sel.items():
        seen = set()
        for ts, m in lst:
            if m["id"] in seen:
                continue
            seen.add(m["id"])
            if m["id"] not in OUT or m.get("yb") is None or m.get("ya") is None:
                continue                                       # unsettled, or one side of the book is empty
            bid, ask = cents(m["yb"]), cents(m["ya"])
            mid, spr = (bid + ask) / 2.0, ask - bid
            if MID_LO <= mid <= MID_HI and spr <= MAX_SPREAD:
                res = OUT[m["id"]][0]
                p = ask / 100.0
                fee_c = 100 * FEE_K * p * (1 - p)
                rows.append(dict(event=ev, close=m["close"], id=m["id"], ts=ts, ttc=(m["close"] - ts) / 3600.0,
                                 bid=bid, ask=ask, mid=mid, spr=spr, res=res, fee=fee_c,
                                 net=100 * res - ask - fee_c, net_ceilfee=100 * res - ask - math.ceil(fee_c - 1e-9)))
    return rows


def stats(rows, label, only_print=False, min_week=None):
    byw = defaultdict(list)
    for r in rows:
        if only_print and r["event"] not in PRINTS:
            continue
        byw[r["event"]].append(r)
    wk = sorted(((v[0]["close"], ev, v) for ev, v in byw.items()))
    n = len(wk)
    print(f"  [{label}]")
    if n == 0:
        print("    no weeks")
        return
    wnet = [sum(r["net"] for r in v) / len(v) for _, _, v in wk]
    wnet_cf = [sum(r["net_ceilfee"] for r in v) / len(v) for _, _, v in wk]
    mean = sum(wnet) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in wnet) / (n - 1)) if n > 1 else float("nan")
    t = mean / (sd / math.sqrt(n)) if n > 1 and sd > 0 else float("nan")
    lost_w = [(ev, x) for (_, ev, _), x in zip(wk, wnet) if x < 0]
    anyl = [ev for _, ev, v in wk if any(r["res"] < 1 for r in v)]
    allr = [r for _, _, v in wk for r in v]
    lost_r = [r for r in allr if r["res"] < 1]
    k = n // 2
    h1, h2 = wnet[:k], wnet[k:]
    worst = min(range(n), key=lambda i: wnet[i])
    mean_ask = sum(r["ask"] for r in allr) / len(allr)
    mean_fee = sum(r["fee"] for r in allr) / len(allr)
    be = 100 - mean_ask - mean_fee                      # break-even loss rate (%): win 100-ask-fee vs lose ask+fee
    print(f"    weeks={n} rungs={len(allr)} mean net c/contract/week={mean:+.3f}  sd={sd:.3f}  t(clustered by week)={t:.3f}")
    print(f"    weeks lost (week-avg net<0)={len(lost_w)} {[e.split('-')[-1] for e, _ in lost_w]};  weeks with any losing rung={len(anyl)}")
    print(f"    worst week={wk[worst][1].split('-')[-1]} {wnet[worst]:+.2f}c;  best week={max(wnet):+.2f}c")
    print(f"    first half ({k} wks, to {utc(wk[k - 1][0]) if k else '-'}) mean={sum(h1) / len(h1):+.2f}c; "
          f"second half ({n - k} wks) mean={sum(h2) / len(h2):+.2f}c" if k else "    (too few weeks for halves)")
    print(f"    rungs lost={len(lost_r)}/{len(allr)} = {100 * len(lost_r) / len(allr):.1f}%  "
          f"{[r['id'].split('-', 1)[1] + ' ask' + str(r['ask']) for r in lost_r]}")
    print(f"    cheapest ask paid={min(r['ask'] for r in allr)}c; mean ask={mean_ask:.2f}c; mean fee={mean_fee:.3f}c; "
          f"mean frame ttc={sum(r['ttc'] for r in allr) / len(allr):.2f}h")
    print(f"    break-even loss rate (EV=0 at mean ask {mean_ask:.2f}c + fee {mean_fee:.2f}c: lose ask+fee, win 100-ask-fee) = {be:.2f}% of bets; "
          f"observed rung loss rate {100 * len(lost_r) / len(allr):.1f}%, weekly loss rate {100 * len(lost_w) / n:.1f}%")
    print(f"    sensitivity: fee rounded UP to whole cent -> mean {sum(wnet_cf) / n:+.2f}c")
    losses = len(lost_w)
    if losses == 0:
        print(f"    95% one-sided upper bound on weekly loss rate after 0 losses in {n} weeks: "
              f"exact 1-0.05^(1/n)={100 * (1 - 0.05 ** (1.0 / n)):.1f}%  (rule of three 3/n={300.0 / n:.1f}%)")
    else:
        # exact Clopper-Pearson upper bound by bisection
        lo, hi = losses / n, 1.0
        for _ in range(100):
            mid = (lo + hi) / 2
            cdf = sum(math.comb(n, i) * mid ** i * (1 - mid) ** (n - i) for i in range(losses + 1))
            lo, hi = (mid, hi) if cdf > 0.05 else (lo, mid)
        print(f"    95% one-sided upper bound on weekly loss rate after {losses} losses in {n} weeks: {100 * hi:.1f}%")
    print("    per week (close, source, rungs, ttc h, week-avg net c, rungs lost):")
    for (c, ev, v), x in zip(wk, wnet):
        print(f"      {ev.split('-')[-1]:7s} {utc(c)} {src_of.get(ev, '?'):13s} n={len(v):2d} ttc={v[0]['ttc']:5.2f} "
              f"asks={[r['ask'] for r in sorted(v, key=lambda r: r['id'])]} net={x:+6.2f}"
              f"{'  print=' + str(PRINTS[ev]['v']) if ev in PRINTS else '  (no print)'}"
              f"{'  LOSS rungs ' + str([r['id'].rsplit('-', 1)[1] for r in v if r['res'] < 1]) if any(r['res'] < 1 for r in v) else ''}")


print("P7 blind audit — favourites bought at the ask ~h hours before close, held to settlement")
print(f"filters: YES mid {MID_LO}-{MID_HI}c inclusive, spread <= {MAX_SPREAD}c, taker fee {FEE_K}*p*(1-p) per contract; "
      f"frame window [h-{HALF_WIDTH}, h+{HALF_WIDTH}] h to close, newest frame in the window")
print(f"holdout boundary (config, excluded by default readers): {utc(panel.holdout_before())}; panel.outcomes n={len(OUT)}")
for series in SERIES:
    for h in ([24] if series == "KXHORMUZPEAK" else HORIZONS):
        print(f"\n=== {series}  h={h}")
        rows = picks_for(series, h)
        stats(rows, "all settled weeks with a result")
        stats(rows, "only weeks that also have a settlement print", only_print=True)
        if series == "KXHORMUZWEEKLY":
            stats([r for r in rows if src_of[r["event"]] == "hourly-candle"], "hourly-candle weeks only (history, before the engine)")
            stats(picks_for(series, h, per_rung=True), "sensitivity: per-rung newest in-window frame")

# ---------------------------------------------------------------- 2. hand verification from raw rows
print("\n=== HAND VERIFICATION (KXHORMUZWEEKLY-26DEC27, 24 h) — raw data/snaps frames + data/meta/settled.json, no panel reader")
settled = json.load(open(DATA / "meta" / "settled.json"))
EV = "K:KXHORMUZWEEKLY-26DEC27"
best = None
for p in sorted((DATA / "snaps").glob("*/*.json.gz")):
    try:
        with gzip.open(p, "rt") as f:
            fr = json.load(f)
    except Exception:
        continue
    mk = [m for m in fr.get("markets", []) if m.get("event") == EV]
    if not mk:
        continue
    ttc = (mk[0]["close"] - fr["ts"]) / 3600
    if 23.5 <= ttc <= 24.5 and (best is None or fr["ts"] > best[0]):
        best = (fr["ts"], p.name, p.parent.name, mk)
ts, fname, day, mk = best
print(f"raw file snaps/{day}/{fname}  frame ts {utc(ts)}  close {utc(mk[0]['close'])}  ttc {(mk[0]['close'] - ts) / 3600:.3f} h")
tot = []
for m in sorted(mk, key=lambda m: m["id"]):
    yb, ya = m.get("yb"), m.get("ya")
    res = settled.get(m["id"], [None])[0]
    line = f"  {m['id'].rsplit('-', 1)[1]:4s} yb={yb} ya={ya} result={res}"
    if yb is not None and ya is not None:
        mid = (yb + ya) * 50
        spr = (ya - yb) * 100
        ok = 85 <= round(mid, 6) <= 97 and round(spr, 6) <= 5
        line += f" mid={mid:.1f} spread={spr:.0f} qualifies={ok}"
        if ok and res is not None:
            fee = 7 * ya * (1 - ya)
            net = 100 * res - 100 * ya - fee
            tot.append(net)
            line += f" -> payout {100 * res:.0f} - ask {100 * ya:.0f} - fee {fee:.3f} = net {net:+.3f}c"
    print(line)
if tot:
    print(f"  week average over {len(tot)} rungs = {sum(tot) / len(tot):+.3f}c (compare with the reader-based table above)")

# ---------------------------------------------------------------- 3. hand verification of a history-era week (reader rows) + result integrity
print("\n=== HAND VERIFICATION 2 (KXHORMUZWEEKLY-26SEP27, 24 h) — hourly candle rows as the reader yields them")
EV2 = "K:KXHORMUZWEEKLY-26SEP27"
rows2 = []
for fr in panel.history_frames(str(DATA), start=1790467200, end=1790726400):
    for m in fr["markets"]:
        if m["event"] == EV2:
            rows2.append((fr["ts"], m))
c2 = rows2[0][1]["close"]
inw = sorted({ts for ts, m in rows2 if 23.5 <= (c2 - ts) / 3600 <= 24.5})
print(f"close {utc(c2)}; in-window hourly frames {[utc(t) for t in inw]} -> newest {utc(inw[-1])}")
tot2 = []
for ts, m in sorted(rows2, key=lambda x: x[1]["id"]):
    if ts != inw[-1]:
        continue
    yb, ya = m.get("yb"), m.get("ya")
    res = OUT[m["id"]][0]
    fl = m["strike"]["floor"]
    pv = PRINTS[EV2]["v"]
    line = f"  {m['id'].rsplit('-', 1)[1]:4s} floor {fl} yb={yb} ya={ya} result={res} (print {pv} > floor: {pv > fl})"
    if yb is not None and ya is not None:
        mid, spr = (yb + ya) * 50, (ya - yb) * 100
        ok = 85 <= round(mid, 6) <= 97 and round(spr, 6) <= 5
        line += f" mid={mid:.1f} spread={spr:.0f} qualifies={ok}"
        if ok:
            fee = 7 * ya * (1 - ya)
            tot2.append(100 * res - 100 * ya - fee)
            line += f" -> {100 * res:.0f} - {100 * ya:.0f} - fee {fee:.3f} = {tot2[-1]:+.3f}c"
    print(line)
print(f"  week average = {sum(tot2) / len(tot2):+.3f}c")
bad = 0
chk = 0
for ev, pr in PRINTS.items():
    if pr.get("series") not in SERIES:
        continue
    for mid_, o in OUT.items():
        pass
for series in SERIES:
    for h in ([24]):
        for r in picks_for(series, h):
            pr = PRINTS.get(r["event"])
            if not pr:
                continue
            fl = None
            for ts_m in cand[(series, h, r["event"])].values():
                for m in ts_m:
                    if m["id"] == r["id"]:
                        fl = m["strike"]["floor"]
            if fl is not None:
                chk += 1
                bad += int((pr["v"] > fl) != (r["res"] == 1.0))
print(f"\nresult integrity: {chk} picked rungs with a print checked (print > strike floor <=> YES payout 1); mismatches = {bad}")
