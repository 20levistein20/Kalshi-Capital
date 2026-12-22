"""BASISMR-303 measurement 5: HH perp discount as a funding-carry object (python3 -I). Arithmetic for the idea file.
(1) HH gap and REAL-rule premium by UTC block on the one full US session in the tape (12-21); (2) realised HH daily vol from hourly candles (price risk of holding);
(3) break-even holding days and the t-statistic a P&L test could reach; (4) paper-engine vs real-rule funding on the same day."""
import json, gzip, datetime as dt, math
import numpy as np
T = json.load(gzip.open("research/notes/basismr303_tape_merged.json.gz")); B = json.load(open("data/meta/perp_bars.json"))
C = json.load(open("data/cache/perp_candles.json"))["candles"]["KXHHGASFUTURE"]
k = "KXHHGASFUTURE"
rows = np.array(T[k], float); ts, bid, ask, last, ref = rows.T
mid = (bid + ask) / 2; spr = (ask - bid) / ref * 1e4; gap = (mid - ref) / ref * 1e4
prem = (np.maximum(0, bid - ref) - np.maximum(0, ref - ask)) / ref * 1e4
bts = np.array([b[0] for b in B[k]]); bop = np.array([b[4] for b in B[k]])
idx = np.searchsorted(bts, ts, side="right") - 1
opn = np.where(idx >= 0, bop[np.clip(idx, 0, None)], 0) == 1
ok = opn & (spr <= max(4 * np.median(spr[opn & (spr < 60)]), 15))
def Z(d, h, m=0): return dt.datetime(2026, 12, d, h, m, tzinfo=dt.UTC).timestamp()
print("(1) HH on 12-21 (Mon), valid rows only; premium = real-rule proxy (touch prices; upper bound on |premium|)")
blocks = [("00:00-11:30Z (ET 19:00-06:30, overnight)", Z(21,0), Z(21,11,30)), ("11:30-19:30Z (ET 06:30-14:30, to the funding mark)", Z(21,11,30), Z(21,19,30)),
          ("19:30-24:00Z (after the mark)", Z(21,19,30), Z(22,0))]
for name, a, b in blocks:
    m = ok & (ts >= a) & (ts < b)
    print(f"  {name}: {int(m.sum())} rows, mean gap {gap[m].mean():+.1f} bps (sd {gap[m].std():.1f}), mean premium {prem[m].mean():+.1f}, half spread {np.median(spr[m])/2:.1f}")
w = ok & (ts > Z(20,19,30)) & (ts <= Z(21,19,30))
print(f"  REAL funding window ending 12-21 19:30Z: {int(w.sum())} valid rows ({w.sum()*2/60:.1f} h); mean premium {prem[w].mean():+.2f} bps; "
      f"minimum over the window of the 2-h trailing mean premium {min(np.convolve(prem[w], np.ones(60)/60, 'valid')):+.1f}, max {max(np.convolve(prem[w], np.ones(60)/60, 'valid')):+.1f}")
px = mid[w][-1]; dl = abs(prem[w].mean()) / 1e4 * px
print(f"  funding in dollars per contract at mark {px:.4f}: {dl:.5f} (hard deadband $0.0001, cap $0.01) -> paid to LONGS (negative rate)")
print("(2) HH price risk from hourly perp candles (close of the 22:00Z candle each day, return day over day)")
c = np.array(C, float); tsc, cl = c[:, 0], c[:, 4]
sel = [(t, x) for t, x in zip(tsc, cl) if dt.datetime.fromtimestamp(t, dt.UTC).hour == 22]
r = np.diff(np.log([x for _, x in sel])) * 1e4
print(f"  {len(r)} daily returns, sd {r.std(ddof=1):.0f} bps, mean {r.mean():+.0f} bps, first {dt.datetime.fromtimestamp(sel[0][0],dt.UTC):%m-%d} last {dt.datetime.fromtimestamp(sel[-1][0],dt.UTC):%m-%d}")
sd = r.std(ddof=1)
fee, half = 24.0, np.median(spr[ok])
carry = abs(prem[w].mean())
print(f"(3) cost per round trip = 2x12 + full spread {half:.1f} = {fee+half:.1f} bps ; carry/day {carry:.1f} bps (n=1 window)")
for H in (1, 2, 3, 5, 10):
    net = carry * H - (fee + half)
    print(f"  hold {H:2d} funding day(s): net carry {net:+6.1f} bps/cycle ({net/H:+5.1f}/day); price sd {sd*math.sqrt(H):.0f} bps -> per-cycle mean/sd {net/(sd*math.sqrt(H)):+.3f}")
for days in (21, 60, 250):
    mu = (carry - (fee + half) / 3) * days   # 3-day cycles
    print(f"  expected total over {days} days (3-day holds): {mu:+.0f} bps vs s.d. {sd*math.sqrt(days):.0f} bps -> t = {mu/(sd*math.sqrt(days)):.2f}")
print("(4) paper engine on 12-21 (engine/perps.py: 3 instants/day 05:00,13:00,21:00Z, rate=(mid-ref)/ref at the first tick after, 1 bp deadband):")
tot = 0
for t in (Z(21,5), Z(21,13), Z(21,21)):
    j = int(np.searchsorted(ts, t)); g = gap[j]; tot += g
    print(f"   instant {dt.datetime.fromtimestamp(t,dt.UTC):%H:%MZ}: row {dt.datetime.fromtimestamp(ts[j],dt.UTC):%H:%M:%S} gap {g:+.1f} bps (valid {bool(ok[j])})")
print(f"   sum {tot:+.1f} bps/day credited to a long held all day, vs REAL {prem[w].mean():+.1f}: paper/real = {tot/prem[w].mean():.2f}x")
