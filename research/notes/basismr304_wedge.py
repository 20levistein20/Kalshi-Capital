"""BASISMR-304 step 3: paper-engine funding vs the real once-a-day rule, all 11 perps, by UTC-day cluster. Read-only, python3 -I.
Inputs: research/notes/basismr304_tape_merged.json.gz (rows [ts,bid,ask,last,ref], one per engine tick, 12-19 23:36Z .. 12-22 10:14Z),
        data/meta/perp_bars.json (30-min bars; col 4 = open flag), engine/perps.py (funding_rate, funding_instants, imported unchanged).
PAPER (engine): at each of 3 instants a day (05,13,21Z in EST) a holder pays q*px*rate, rate = (mid-ref)/ref at the first tick after the instant,
  0 inside 1 bp, clamped at 2%; longs pay a positive rate. A day of holding = SUM of the three rates ("paper_day").
REAL (stored copy of help.kalshi.com/en/articles/15357613 as quoted in BASISMR-303; I could NOT open the page myself, WebFetch was refused): one payment a day
  at the mark (energy 19:30Z = 14:30 ET in EST, metals 15:00Z = 10:00 ET), rate = equal-weighted mean over open seconds of
  [max(0,impact_bid-ref)-max(0,ref-impact_ask)]/ref; deadband energy $0.0001 per contract / metals 0.002%; cap energy $0.01 (RBOB/diesel $0.05) / metals 2% (connector get_perps_market,
  10-22 10:19Z, read by me). Touch prices stand in for $1,000 impact prices, so |real| is an UPPER bound.
Valid row = bar open flag 1 and spread <= max(4 x median spread, 15 bps) (same as basismr303_gap_tape.py).
Units: bps of price per day of holding; positive = the LONG pays.  Clusters = UTC calendar days (3, the first and last partial): no CI is attainable at n=3 and none is claimed."""
import sys, os, json, gzip, datetime as dt, math
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
import engine.perps as P
T = json.load(gzip.open(os.path.join(ROOT, "research/notes/basismr304_tape_merged.json.gz")))
B = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
PC = json.load(open(os.path.join(ROOT, "config/fund.json")))["perps"]
CLS = {"KXGOLDPERP": "M", "KXSILVERPERP": "M", "KXPLATINUMPERP": "M", "KXPALLADIUMPERP": "M", "KXCOPPERPERP": "M", "KXALUMINUMPERP": "M",
       "KXWTIFUTURE": "E", "KXBRENTFUTURE": "E", "KXRBOBFUTURE": "E", "KXDIESELFUTURE": "E", "KXHHGASFUTURE": "E"}
CAP_E = {"KXRBOBFUTURE": 0.05, "KXDIESELFUTURE": 0.05}   # dollars per contract; others 0.01
iso = lambda t: dt.datetime.fromtimestamp(t, dt.UTC).strftime("%m-%d %H:%M")
def z(m, d, h, mi=0): return dt.datetime(2026, m, d, h, mi, tzinfo=dt.UTC).timestamp()
t0 = min(T[k][0][0] for k in T); t1 = max(T[k][-1][0] for k in T)
INST = P.funding_instants(t0 - 1, t1, PC)
print("tape", iso(t0), "->", iso(t1), "(%.1f h)" % ((t1 - t0) / 3600), "| engine instants:", [iso(i) for i in INST])

def real_rate(c, avg_bps, px):
    """real rule: bps/day (positive: long pays) from the window-mean premium in bps at price px"""
    if c == "M":
        return 0.0 if abs(avg_bps) < 0.2 else max(-200.0, min(200.0, avg_bps))
    return None

D = {}
for k in sorted(T):
    rows = np.array(T[k], float); ts, bid, ask, last, ref = rows.T
    mid = (bid + ask) / 2; spr = (ask - bid) / ref * 1e4; gap = (mid - ref) / ref * 1e4
    bts = np.array([b[0] for b in B[k]]); bop = np.array([b[4] for b in B[k]])
    idx = np.searchsorted(bts, ts, side="right") - 1
    opn = np.where(idx >= 0, bop[np.clip(idx, 0, None)], 0) == 1
    med = np.median(spr[opn & (spr < 60)]); ok = opn & (spr <= max(4 * med, 15))
    prem = (np.maximum(0, bid - ref) - np.maximum(0, ref - ask)) / ref * 1e4            # real-rule proxy, bps
    eng = np.array([P.funding_rate({"bid": b, "ask": a, "ref": r}, PC) * 1e4 for b, a, r in zip(bid, ask, ref)])  # engine rate, bps
    D[k] = dict(ts=ts, ok=ok, prem=prem, eng=eng, gap=gap, spr=spr, ref=ref, mid=mid, bid=bid, ask=ask, c=CLS[k])

def real_window(k, T_end):
    d = D[k]; m = d["ok"] & (d["ts"] > T_end - 86400) & (d["ts"] <= T_end)
    if m.sum() < 360: return None                                    # < 12 valid hours (2-min rows)
    avg = d["prem"][m].mean(); px = d["mid"][m][-1]; c = d["c"]
    if c == "M": return int(m.sum()), avg, real_rate("M", avg, px)
    db = 0.0001; cap = CAP_E.get(k, 0.01); lim = avg / 1e4 * px
    lim = 0.0 if abs(lim) < db else max(-cap, min(cap, lim))
    return int(m.sum()), avg, lim / px * 1e4

print("\n=== A. COMPLETED REAL WINDOWS vs the engine's three instants inside the same 24 h (bps/day, positive: long pays) ===")
print("perp              window_end   valid_h  real_prem_mean  REAL_rate   PAPER_sum(3 instants)   [rates]   WEDGE(paper-real)   paper/real")
A = {}
for k in sorted(D):
    c = D[k]["c"]
    ends = [z(12, 20, 15), z(12, 21, 15), z(12, 22, 15)] if c == "M" else [z(12, 20, 19, 30), z(12, 21, 19, 30), z(12, 22, 19, 30)]
    for T_end in ends:
        if T_end > t1: continue
        w = real_window(k, T_end)
        if w is None:
            print(f"{k:16s} {iso(T_end)}    (fewer than 12 valid open hours in the window: skipped)"); continue
        n, avg, rr = w
        ins = [I for I in INST if T_end - 86400 < I <= T_end]
        rts = []
        for I in ins:
            j = int(np.searchsorted(D[k]["ts"], I))
            rts.append(round(float(D[k]["eng"][j]), 1) if j < len(D[k]["ts"]) and D[k]["ts"][j] - I < 600 else None)
        ps = sum(r for r in rts if r is not None)
        ratio = "n/a" if abs(rr) < 1e-9 else f"{ps / rr:.2f}x"
        A[(k, T_end)] = (rr, ps)
        print(f"{k:16s} {iso(T_end)}   {n*2/60:5.1f}   {avg:+8.2f}       {rr:+8.2f}    {ps:+8.1f}   {rts}   {ps-rr:+8.1f}   {ratio}")

print("\n=== B. EXPECTED daily wedge from ALL valid rows, by UTC-day cluster (3 x mean engine rate  vs  real rule on the day's mean touch premium) ===")
print("decomposition of the wedge: (i) definition = 3 x [mean engine rate - mean touch premium] (mid-ref beyond 1 bp vs book-outside-ref);")
print("  (ii) frequency = 2 x mean touch premium (three payments a day instead of one); (iii) real deadband = -(real rate - mean touch premium)")
print("perp              day     valid_h  gap_mean  prem_mean  eng_mean | REAL   PAPER(=3x eng)  WEDGE | (i)def  (ii)freq  (iii)dband")
B_ = {}
for k in sorted(D):
    d = D[k]; days = {}
    for i in np.where(d["ok"])[0]:
        days.setdefault(dt.datetime.fromtimestamp(d["ts"][i], dt.UTC).strftime("%m-%d"), []).append(i)
    rowsd = []
    for day, ii in sorted(days.items()):
        ii = np.array(ii)
        if len(ii) < 120: continue                                       # < 4 valid hours
        pm = d["prem"][ii].mean(); em = d["eng"][ii].mean(); gm = d["gap"][ii].mean(); px = d["mid"][ii][-1]
        if d["c"] == "M": rr = real_rate("M", pm, px)
        else:
            db = 0.0001; cap = CAP_E.get(k, 0.01); lim = pm / 1e4 * px
            lim = 0.0 if abs(lim) < db else max(-cap, min(cap, lim)); rr = lim / px * 1e4
        ps = 3 * em
        rowsd.append((day, len(ii) * 2 / 60, gm, pm, em, rr, ps, ps - rr, 3 * (em - pm), 2 * pm, rr - pm))
        print(f"{k:16s} {day}   {len(ii)*2/60:5.1f}   {gm:+7.2f}  {pm:+7.2f}  {em:+7.2f} | {rr:+7.2f}  {ps:+8.2f}   {ps-rr:+7.2f} | {3*(em-pm):+7.2f} {2*pm:+7.2f} {-(rr-pm):+7.2f}")
    B_[k] = rowsd

print("\n=== C. SUMMARY per perp over its valid day-clusters (n_days = clusters with >= 4 valid hours; the first and last are partial days) ===")
print("perp              n_days  mean_REAL  mean_PAPER  mean_WEDGE  min..max WEDGE   sign of wedge in every day?   |PAPER/REAL| (pooled)")
S = {}
for k in sorted(B_):
    r = B_[k]
    if not r: print(k, "no cluster"); continue
    rr = np.array([x[5] for x in r]); ps = np.array([x[6] for x in r]); w = ps - rr
    same = bool(np.all(w > 0) or np.all(w < 0))
    pr = "n/a" if abs(rr.sum()) < 1e-9 else f"{ps.sum()/rr.sum():.2f}x"
    S[k] = (len(r), rr.mean(), ps.mean(), w.mean(), w.min(), w.max())
    print(f"{k:16s} {len(r):3d}   {rr.mean():+8.2f}  {ps.mean():+9.2f}  {w.mean():+9.2f}  {w.min():+7.2f}..{w.max():+7.2f}   {'yes' if same else 'NO ':3s}     {pr}")

print("\n=== D. ENGINE INSTANTS: row quality at the instant (the engine charges whatever quote the tick has, open or not) ===")
for k in sorted(D):
    d = D[k]; out = []
    for I in INST:
        j = int(np.searchsorted(d["ts"], I))
        if j >= len(d["ts"]) or d["ts"][j] - I > 600: out.append("no-row"); continue
        out.append(f"{iso(I)[3:]}:{'ok' if d['ok'][j] else 'NOT-VALID'}({d['eng'][j]:+.1f})")
    print(f"{k:16s}", " ".join(out))

print("\n=== E. PAIRS the fund's bots trade: wedge for a dollar-neutral pair, per day held, in bps of ONE LEG's notional (positive: paper charges the pair MORE than real) ===")
print("pair (long A / short B)                       wedge(A long)  wedge(B short)  pair wedge/day   [uses the mean daily wedge of section C]")
PAIRS = [("KXSILVERPERP", "KXGOLDPERP"), ("KXGOLDPERP", "KXSILVERPERP"), ("KXBRENTFUTURE", "KXWTIFUTURE"), ("KXWTIFUTURE", "KXBRENTFUTURE"),
         ("KXDIESELFUTURE", "KXWTIFUTURE"), ("KXWTIFUTURE", "KXDIESELFUTURE"), ("KXRBOBFUTURE", "KXWTIFUTURE"), ("KXWTIFUTURE", "KXRBOBFUTURE"),
         ("KXCOPPERPERP", "KXGOLDPERP"), ("KXGOLDPERP", "KXCOPPERPERP"), ("KXALUMINUMPERP", "KXCOPPERPERP"), ("KXCOPPERPERP", "KXALUMINUMPERP")]
for a, b in PAIRS:
    if a in S and b in S:
        wa, wb = S[a][3], S[b][3]
        print(f"long {a[2:-4] if a.endswith('PERP') else a[2:-6]:9s} / short {b[2:-4] if b.endswith('PERP') else b[2:-6]:9s}   {wa:+9.2f}   {-wb:+9.2f}     {wa - wb:+9.2f}")

print("\n=== F. the pair wedge as a share of the gross reversion CRACK-205 measured (hold hours and gross bps are READ from research/ideas/CRACK-205.md section 3, z_in 1.5, jump rule for Brent-WTI; not computed here) ===")
print("|wedge per day| from section E x median hold / 24 = booked-but-not-real funding per trade, bps of one leg; the sign depends on which leg the bot is long")
PH = {("KXSILVERPERP", "KXGOLDPERP"): ("gold/silver", 12.0, 9.2, 8), ("KXBRENTFUTURE", "KXWTIFUTURE"): ("Brent-WTI(jump)", 11.0, 19.0, 5),
      ("KXRBOBFUTURE", "KXWTIFUTURE"): ("RBOB crack", 13.0, 40.6, 1), ("KXDIESELFUTURE", "KXWTIFUTURE"): ("diesel crack", 30.0, -0.7, 1),
      ("KXGOLDPERP", "KXCOPPERPERP"): ("copper/gold", 13.0, -20.8, 7), ("KXALUMINUMPERP", "KXCOPPERPERP"): ("aluminium/copper", 9.0, 68.4, 7)}
for (a, b), (nm, h, g, cl) in PH.items():
    if a in S and b in S:
        w = abs(S[a][3] - S[b][3]); wt = w * h / 24
        print(f"{nm:18s} |pair wedge| {w:5.2f} bps/day x {h:4.1f} h / 24 = {wt:5.2f} bps per trade; CRACK-205 gross {g:+6.1f} bps ({cl} clusters) -> wedge = {abs(wt/g)*100 if g else float('nan'):5.0f}% of gross")
