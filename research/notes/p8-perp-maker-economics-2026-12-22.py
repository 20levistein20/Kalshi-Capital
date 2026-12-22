"""P8 maker research: perp taker-vs-maker economics and a touch-fill markout proxy on the recorded 2-min perp tape.
Read-only. Run: python3 -I research/notes/p8-perp-maker-economics-2026-12-22.py   (repo root)
Inputs: data/meta/perp_tape.json ([ts,bid,ask,last,ref], 2-min, last 24h), data/meta/perp_bars.json ([slot,mid,ref,spread,open], 30-min),
        data/snaps/*/*.json.gz (30-min frames with perps bid/ask/sizes/tick/vol24n), config/fund.json (fee bps).
Fill rules (no look-ahead; decision at row i uses only row i; fill/markout read from rows > i):
  quote  = post-only bid at bid_i (and symmetric ask at ask_i), live for one row-interval (i -> i+1).
  THROUGH fill (queue-independent, certain): ask_{i+1} <= bid_i  or  last_{i+1} < bid_i   (price traded below our bid).
  TOUCH fill (queue unknown, upper bound): last_{i+1} <= bid_i.
  markout (bps, long from bid_i): (mid_{i+k} - bid_i)/bid_i with k=3 rows (6 min) and k=16 rows (32 min) after the quote row; net = markout - maker_bps.
"""
import json, gzip, glob, math, os, statistics as st
os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/../..")
cfg = json.load(open("config/fund.json"))["perps"]
TK, MK = cfg["fees"]["taker_bps"], cfg["fees"]["maker_bps"]
tape = json.load(open("data/meta/perp_tape.json")); tape.pop("_spread", None)
bars = json.load(open("data/meta/perp_bars.json"))
snaps = sorted(glob.glob("data/snaps/*/*.json.gz"))
tick, vol24 = {}, {}
for f in snaps[-1:]:
    d = json.load(gzip.open(f, "rt"))
    for pid, q in d["perps"].items():
        tick[q["ticker"]] = q.get("tick"); vol24[q["ticker"]] = q.get("vol24n")
print(f"fees from config: taker {TK} bps, maker {MK} bps (config says unverified: docs.kalshi.com examples are 12 / 5 bps, illustrative)")
print(f"snap frames {len(snaps)}: {snaps[0][11:26]} .. {snaps[-1][11:26]}")
def isopen(t, ts):
    slot = int(ts // 1800) * 1800
    for b in bars.get(t, []):
        if b[0] == slot: return bool(b[4]) if len(b) > 4 else True
    return None
def q(xs, p):
    xs = sorted(xs); return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else float("nan")
print("\n== A. spread and taker/maker cost per perp (open rows, 2-min tape, last 24h) ==")
print(f"{'perp':16}{'rows':>5}{'tick':>8}{'spr_med_bps':>12}{'p10':>6}{'p90':>6}{'spr_ticks':>10}{'taker_RT_bps':>13}{'maker_RT_bps':>13}{'vol24n$k':>9}")
rows_by = {}
for t, arr in tape.items():
    r = []
    for ts, b, a, l, ref in arr:
        if b and a and a > b and isopen(t, ts) in (True, None): r.append((ts, b, a, l, ref))
    # drop gaps: keep consecutive structure by ts
    rows_by[t] = r
    if len(r) < 50: print(t, "rows", len(r)); continue
    sp = [(a - b) / ((a + b) / 2) * 1e4 for _, b, a, _, _ in r]
    spt = [(a - b) / tick[t] for _, b, a, _, _ in r]
    med = st.median(sp)
    print(f"{t:16}{len(r):5}{tick[t]:8.4f}{med:12.2f}{q(sp,.1):6.1f}{q(sp,.9):6.1f}{st.median(spt):10.1f}{2*TK+med:13.1f}{2*MK:13.1f}{vol24[t]/1e3:9.0f}")
print("taker_RT = 2 x taker_bps + 1 full median spread (cross in, cross out). maker_RT = 2 x maker_bps, before spread capture / adverse selection.")
print("\n== B. touch-fill proxy and markout, per perp, bid side and ask side pooled (rows 2 min apart, only consecutive rows with gap<=300s) ==")
print(f"{'perp':16}{'quotes':>7}{'thru%':>7}{'touch%':>7}{'thru_n':>7}{'half_spr':>9}{'mk0':>7}{'mk+6m':>7}{'mk+32m':>8}{'net+6m':>8}{'net+32m':>8}  (bps, long from quote price; ask side sign-flipped)")
summary = {}
for t, r in rows_by.items():
    if len(r) < 50: continue
    n = th = tc = 0; mk0 = []; mk5 = []; mk30 = []; hs = []
    for i in range(len(r) - 1):
        ts, b, a, l, ref = r[i]
        if r[i + 1][0] - ts > 300: continue
        for side in (1, -1):
            n += 1
            px = b if side == 1 else a
            ts1, b1, a1, l1, ref1 = r[i + 1]
            thr = (a1 <= px or (l1 is not None and l1 < px)) if side == 1 else (b1 >= px or (l1 is not None and l1 > px))
            tch = thr or (l1 is not None and (l1 <= px if side == 1 else l1 >= px))
            tc += tch
            if thr:
                th += 1
                hs.append((a - b) / 2 / ((a + b) / 2) * 1e4)
                mid = lambda j: (r[j][1] + r[j][2]) / 2
                for k, lst in ((1, mk0), (3, mk5), (16, mk30)):
                    j = i + k
                    if j < len(r) and r[j][0] - ts <= 120 * k + 300:
                        lst.append(side * (mid(j) - px) / px * 1e4)
    f = lambda x: (sum(x) / len(x)) if x else float("nan")
    summary[t] = (n, th, tc, f(hs), f(mk0), f(mk5), f(mk30), len(mk30))
    print(f"{t:16}{n:7}{100*th/n:7.2f}{100*tc/n:7.2f}{th:7}{f(hs):9.2f}{f(mk0):7.2f}{f(mk5):7.2f}{f(mk30):8.2f}{f(mk5)-MK:8.2f}{f(mk30)-MK:8.2f}")
print("thru% = share of quote-intervals where price traded strictly through our level (certain fill regardless of queue). touch% adds prints exactly at our price (queue unknown, upper bound).")
print("half_spr = half the spread at quote time for through-filled quotes; mk0 = mid at the fill row minus our price (bps, sign: + good for us).")
print("\n== C. queue at the touch (latest snap frame, contracts shown at best bid / ask and in $ notional) ==")
d = json.load(gzip.open(snaps[-1], "rt"))
for pid, qq in d["perps"].items():
    if qq.get("bid") and qq.get("ask"):
        cs = qq["cs"]
        print(f"{qq['ticker']:16} bid {qq['bid']} size {qq['bs']:>12,.0f}  ask {qq['ask']} size {qq['as']:>12,.0f}   vol24n ${qq.get('vol24n',0):>11,.0f}  oi ${qq.get('oi',0)*qq['bid']:>11,.0f}")

print("\n== D. pooled by quoted spread bucket (all 11 perps, both sides; exploratory, buckets fixed before looking: <3, 3-6, 6-10, >10 bps) ==")
print(f"{'bucket':8}{'quotes':>7}{'thru_n':>7}{'thru%':>7}{'half_spr':>9}{'mk+6m':>7}{'mk+32m':>8}{'net+6m':>8}{'net+32m':>8}{'n30':>6}")
bk = {"<3": [], "3-6": [], "6-10": [], ">10": []}
for t, r in rows_by.items():
    if len(r) < 50: continue
    for i in range(len(r) - 1):
        ts, b, a, l, ref = r[i]
        if r[i + 1][0] - ts > 300: continue
        sp = (a - b) / ((a + b) / 2) * 1e4
        key = "<3" if sp < 3 else "3-6" if sp < 6 else "6-10" if sp < 10 else ">10"
        for side in (1, -1):
            px = b if side == 1 else a
            ts1, b1, a1, l1, _ = r[i + 1]
            thr = (a1 <= px or (l1 is not None and l1 < px)) if side == 1 else (b1 >= px or (l1 is not None and l1 > px))
            rec = [1, int(thr), sp / 2 if thr else None, None, None]
            if thr:
                mid = lambda j: (r[j][1] + r[j][2]) / 2
                for idx, k in ((3, 3), (4, 16)):
                    j = i + k
                    if j < len(r) and r[j][0] - ts <= 120 * k + 300: rec[idx] = side * (mid(j) - px) / px * 1e4
            bk[key].append(rec)
for key, v in bk.items():
    n = len(v); th = [x for x in v if x[1]]
    m4 = [x[3] for x in th if x[3] is not None]; m30 = [x[4] for x in th if x[4] is not None]
    f = lambda x: sum(x) / len(x) if x else float("nan")
    print(f"{key:8}{n:7}{len(th):7}{100*len(th)/max(n,1):7.1f}{f([x[2] for x in th]):9.2f}{f(m4):7.2f}{f(m30):8.2f}{f(m4)-MK:8.2f}{f(m30)-MK:8.2f}{len(m30):6}")
print("mk+6m = mid 3 rows (6 min) after the quote row, mk+32m = mid 16 rows (32 min) after it, both minus our fill price, bps; net = minus maker_bps.")
print("Overlapping 2-min intervals are serially dependent (one 24h path per perp): n is not the number of independent observations; read signs and scale only.")
