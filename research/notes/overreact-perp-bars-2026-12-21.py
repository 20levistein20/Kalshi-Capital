"""OVERREACT-806 test A: does a perp mean-revert after a large hourly move, net of 12 bps/fill?
Read-only on data/cache/perp_candles.json (hourly OHLC, 30 days, label = hour END per p8-02 fill audit).
No look-ahead: the trigger uses the return of the hour just closed and a trailing (strictly earlier)
24-return std; the entry is the NEXT hour's CLOSE-to-CLOSE, i.e. the earliest fill is the close of the trigger
candle (a taker fill at the trigger candle's close, +half-spread ignored in 'gross', included in 'cost').
Run: python3 -I research/notes/overreact-perp-bars-2026-12-21.py
"""
import json, math, statistics as st
C = json.load(open("data/cache/perp_candles.json"))["candles"]
FEE = 12.0           # bps of notional per taker fill (config perps.fees)
SPREAD = {"KXGOLDPERP":5,"KXSILVERPERP":9,"KXALUMINUMPERP":25,"KXBRENTFUTURE":4,"KXCOPPERPERP":10,
          "KXDIESELFUTURE":11,"KXHHGASFUTURE":4,"KXPALLADIUMPERP":3,"KXPLATINUMPERP":5,"KXRBOBFUTURE":11,"KXWTIFUTURE":2}
# data/meta/perp_tape.json _spread values are fractions? (0.0005 gold) -> treat as relative full spread in bps*1e4/1
def tstat(x):
    n = len(x)
    if n < 3: return float("nan")
    s = st.pstdev(x) * math.sqrt(n/(n-1))
    return st.mean(x) / (s/math.sqrt(n)) if s > 0 else float("nan")

def series(tk):
    rows = C[tk]
    out = []
    for i in range(1, len(rows)):
        t0, t1 = rows[i-1][0], rows[i][0]
        if t1 - t0 != 3600: continue          # only consecutive hours (drop weekend / break gaps)
        o, h, l, c = rows[i][1:5]
        c0 = rows[i-1][4]
        if h == l == o == c: continue         # flat (closed-book) candle
        out.append((t1, math.log(c/c0)*1e4, rows[i][0]))
    return out

def run(k, H, lookback=24, fade=True, only=None):
    res = []
    for tk in C:
        if only and tk not in only: continue
        rows = C[tk]
        # index by ts for consecutive-hour checking
        idx = {r[0]: i for i, r in enumerate(rows)}
        rets = {}
        for i in range(1, len(rows)):
            if rows[i][0]-rows[i-1][0] == 3600 and not (rows[i][1]==rows[i][2]==rows[i][3]==rows[i][4]):
                rets[rows[i][0]] = math.log(rows[i][4]/rows[i-1][4])*1e4
        ts = sorted(rets)
        for j, t in enumerate(ts):
            prev = [rets[u] for u in (t-3600*m for m in range(1, lookback+1)) if u in rets]
            if len(prev) < 12: continue
            sd = st.pstdev(prev)
            if sd <= 0: continue
            z = rets[t]/sd
            if abs(z) < k: continue
            # forward H consecutive hours must all exist (no gap, no flat)
            fw = [rets.get(t+3600*m) for m in range(1, H+1)]
            if any(f is None for f in fw): continue
            f = sum(fw)
            sgn = -1 if fade else 1
            res.append((tk, t, z, sgn*math.copysign(1, z)*f, sd))
    return res

if __name__ == "__main__":
    print("n hourly returns per perp (consecutive, non-flat):", {tk: len(series(tk)) for tk in C})
    print("\nFADE after |z|>=k (trailing 24 h sd, strictly earlier). gross = signed next-H-hours return in bps; cost = 2 x 12 bps fees (taker in, taker out) + spread.")
    print(f"{'k':>4} {'H':>2} {'n':>5} {'mean_bps':>9} {'t':>6} {'hit%':>6} {'avg|z|':>7}  net_after_24bps_fee")
    for k in (1.5, 2, 2.5, 3):
        for H in (1, 2, 4):
            r = run(k, H)
            g = [x[3] for x in r]
            if len(g) < 3: print(k, H, len(g)); continue
            print(f"{k:>4} {H:>2} {len(g):>5} {st.mean(g):>9.2f} {tstat(g):>6.2f} {100*sum(1 for x in g if x>0)/len(g):>6.1f} {st.mean(abs(x[2]) for x in r):>7.2f}  {st.mean(g)-24:>8.2f}")
    print("\nSame, split by perp class (k=2, H=1 and H=2)")
    for grp, names in {"energy": ["KXWTIFUTURE","KXBRENTFUTURE","KXRBOBFUTURE","KXDIESELFUTURE","KXHHGASFUTURE"],
                       "precious": ["KXGOLDPERP","KXSILVERPERP","KXPLATINUMPERP","KXPALLADIUMPERP"],
                       "industrial": ["KXCOPPERPERP","KXALUMINUMPERP"]}.items():
        for H in (1, 2):
            r = run(2.0, H, only=set(names)); g = [x[3] for x in r]
            if len(g) >= 3: print(f"  {grp:11s} H={H} n={len(g):3d} mean={st.mean(g):7.2f} bps t={tstat(g):5.2f} hit={100*sum(1 for x in g if x>0)/len(g):4.1f}%")
    print("\nSplit by half of sample time (first vs second half of each series' triggers), k=2 H=1:")
    r = run(2.0, 1); r.sort(key=lambda x: x[1]); m = len(r)//2
    for nm, part in (("early", r[:m]), ("late", r[m:])):
        g = [x[3] for x in part]; print(f"  {nm}: n={len(g)} mean={st.mean(g):.2f} t={tstat(g):.2f}")
    print("\nMOMENTUM (continuation) check, k=2, H=1..2:")
    for H in (1, 2):
        g = [x[3] for x in run(2.0, H, fade=False)]; print(f"  H={H} n={len(g)} mean={st.mean(g):.2f} t={tstat(g):.2f}")
    print("\nUnconditional baseline: mean |next-hour return| of triggered hours vs all hours")
    allr = []
    for tk in C:
        rows=C[tk]
        for i in range(1,len(rows)):
            if rows[i][0]-rows[i-1][0]==3600 and not (rows[i][1]==rows[i][2]==rows[i][3]==rows[i][4]):
                allr.append(abs(math.log(rows[i][4]/rows[i-1][4])*1e4))
    print(f"  mean |hourly ret| all = {st.mean(allr):.1f} bps (n={len(allr)})")
