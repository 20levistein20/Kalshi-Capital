"""BASISMR-303 measurement 2: what funding would a perp holder have received, REAL rule vs the PAPER engine's estimate.
REAL (help.kalshi.com/en/articles/15357613-how-funding-works, opened 2026-12-22): premium_t=[max(0,impact_bid-ref)-max(0,ref-impact_ask)]/ref,
 equal-weighted mean over open seconds since the previous funding time (metals: 10:00 ET = 15:00Z in EST; energy: 14:30 ET = 19:30Z; one payment per day),
 hard deadband (metals 0.002%; energy $0.0001/contract), cap (metals 2%; energy $0.01/contract); positive rate: longs pay shorts.
 Best bid/ask are used for the impact prices: the $1,000-impact price is never better than the touch, so |premium| here is an UPPER bound.
PAPER (engine/perps.py funding_rate/apply_funding, read): 3 instants/day at 0,8,16 ET (05:00,13:00,21:00Z), rate=(mid-ref)/ref at that tick,
 zero if |rate|<=1 bp, clamped at 2%, longs pay a positive rate. No funding-rate field exists in the public market object (get_perps_market), so 'fr' is absent.
Valid-row rule as in basismr303_gap_tape.py."""
import json, gzip, datetime as dt
import numpy as np
T = json.load(gzip.open("research/notes/basismr303_tape_merged.json.gz"))
B = json.load(open("data/meta/perp_bars.json"))
CLS = {"KXGOLDPERP":"M","KXSILVERPERP":"M","KXPLATINUMPERP":"M","KXPALLADIUMPERP":"M","KXCOPPERPERP":"M","KXALUMINUMPERP":"M",
       "KXWTIFUTURE":"E","KXBRENTFUTURE":"E","KXRBOBFUTURE":"E","KXDIESELFUTURE":"E","KXHHGASFUTURE":"E"}
def z(m, d, h, mi=0): return dt.datetime(2026, 12, d, h, mi, tzinfo=dt.UTC).timestamp()
def iso(t): return dt.datetime.fromtimestamp(t, dt.UTC).strftime("%m-%d %H:%M")
EV = {"M": [z(12,20,15), z(12,21,15)], "E": [z(12,21,19,30)]}   # completed real funding instants inside the tape (EST: ET+5h)
PAPER = [z(12,20,5), z(12,20,13), z(12,20,21), z(12,21,5), z(12,21,13), z(12,21,21), z(12,22,5)]  # apply at first tick after
print("real funding events inside tape: metals", [iso(t) for t in EV["M"]], "energy", [iso(t) for t in EV["E"]])
for k in sorted(T):
    rows = np.array(T[k], float); ts, bid, ask, last, ref = rows.T
    mid = (bid + ask) / 2; spr = (ask - bid) / ref * 1e4
    bts = np.array([b[0] for b in B[k]]); bop = np.array([b[4] for b in B[k]])
    idx = np.searchsorted(bts, ts, side="right") - 1
    opn = np.where(idx >= 0, bop[np.clip(idx, 0, None)], 0) == 1
    med = np.median(spr[opn & (spr < 60)]); ok = opn & (spr <= max(4 * med, 15))
    prem = (np.maximum(0, bid - ref) - np.maximum(0, ref - ask)) / ref * 1e4   # bps
    c = CLS[k]
    print(f"\n{k} ({'metals' if c=='M' else 'energy'})  median mid-ref gap {np.median(((mid-ref)/ref*1e4)[ok]):.1f} bps, share of valid rows with book wholly on one side of ref: {100*np.mean(prem[ok]!=0):.0f}%")
    prev = None
    for ev in EV[c]:
        lo = ev - 86400
        m = ok & (ts > lo) & (ts <= ev)
        if m.sum() < 20: print(f"  window ending {iso(ev)}: only {int(m.sum())} valid rows"); continue
        avg = prem[m].mean(); mk = mid[m][-1]
        if c == "E":
            db, cap = 0.0001, 0.01; lim = avg / 1e4 * mk
            lim = 0.0 if abs(lim) < db else max(-cap, min(cap, lim)); rate = lim / mk * 1e4
        else:
            db, cap = 0.2, 200.0; rate = 0.0 if abs(avg) < db else max(-cap, min(cap, avg))
        print(f"  REAL window ending {iso(ev)}: {int(m.sum())} valid rows ({m.sum()*2/60:.1f} h), mean premium {avg:+.2f} bps -> funding rate {rate:+.2f} bps/day (positive: longs pay)")
    pp = []
    for t in PAPER:
        j = np.searchsorted(ts, t)
        if j < len(ts) and ok[j] and ts[j] - t < 600:
            g = (mid[j] - ref[j]) / ref[j] * 1e4
            r = 0.0 if abs(g) <= 1.0 else max(-200.0, min(200.0, g)); pp.append((iso(t), round(r, 1)))
    print("  PAPER rate at instants it could be evaluated (bps; positive: longs pay):", pp)
