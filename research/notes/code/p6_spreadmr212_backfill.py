"""P6 quant, 2026-12-27: SPREADMR-212 rule, UNCHANGED, on every Thursday of the permanent perp-candle archive.
Rule (fixed 2026-12-24 in research/notes/spreadmr211_forward.py, copied here without change; nothing tuned):
  episode = Thursday where BOTH legs lack candles ending 09:00Z and 10:00Z and have candles ending 08:00Z and 11..15Z;
  m = ln(Pt/Pd) at 11:00Z close - at 08:00Z close (bps); trade only if |m| >= 30; fade, enter 11:00Z close, exit 15:00Z close;
  gross = -sign(m) * (ln ratio at 15 - at 11); WALL = 54.5 bps.
Groups: A = the idea's 4 in-sample Thursdays (11-26..12-17); B = EARLIER Thursdays (before 11-26: never looked at by the idea,
  out-of-sample for it); C = forward (12-24 on).  Placebo: same fade, same 08->11 / 11->15 clock hours, on every non-Thursday weekday.
Run: python3 -I research/notes/code/p6_spreadmr212_backfill.py   (read-only; stdlib + engine.panel)"""
import sys, math, random, statistics as st, datetime as dt
sys.path.insert(0, ".")
from engine import panel
UTC = dt.UTC; WALL = 54.5; THR = 30.0
C = panel.perp_candles("data")
pt = {int(r[0]): r[4] for r in C["KXPLATINUMPERP"]}; pd_ = {int(r[0]): r[4] for r in C["KXPALLADIUMPERP"]}
lr = lambda t: math.log(pt[t] / pd_[t]) * 1e4
days = sorted({dt.datetime.fromtimestamp(t, UTC).date() for t in pt})
print(f"archive: Pt {len(pt)} candles, Pd {len(pd_)}; days {days[0]}..{days[-1]}")
def ep(d, need_halt):
    # DST map (added 2026-12-27 after the first run showed 7 earlier Thursdays void): Kalshi's halt is 3-5 AM ET, so before
    # 2026-11-01 (EDT) the whole rule sits one UTC hour earlier (hole 08,09; pre 07; entry 10; exit 14). Same ET clock times; nothing else changed.
    sh = -1 if d < dt.date(2026, 11, 1) else 0
    t0 = int(dt.datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp()); H = lambda h: t0 + (h + sh) * 3600
    ok = all(H(h) in pt and H(h) in pd_ for h in (8, 11, 12, 13, 14, 15))
    halt = all(H(h) not in pt and H(h) not in pd_ for h in (9, 10))
    if not ok or (need_halt and not halt): return None
    m = lr(H(11)) - lr(H(8)); d4 = lr(H(15)) - lr(H(11))
    return m, d4, (-1 if m > 0 else 1) * d4
rows = []
print("\nTHURSDAYS")
for d in days:
    if d.weekday() != 3: continue
    r = ep(d, True)
    grp = "A in-sample" if dt.date(2026,11,26) <= d <= dt.date(2026,12,17) else ("C forward" if d >= dt.date(2026,12,24) else ("D EDT-shift" if d < dt.date(2026,11,1) else "B earlier"))
    if r is None: print(f"  {d} {grp:11s} VOID (no 09-10Z hole on both legs, or candles missing)"); continue
    m, d4, g = r; tr = abs(m) >= THR
    print(f"  {d} {grp:11s} m {m:+7.1f}  d4 {d4:+7.1f}  fade gross {g:+7.1f}  {'TRADE' if tr else 'no signal'}")
    if tr: rows.append((d, grp[0], g, m))
def summ(name, x):
    if not x: print(f"{name}: n 0"); return
    n = len(x); mu = st.mean(x); sd = st.stdev(x) if n > 1 else float('nan'); t = mu / (sd / n ** .5) if n > 1 and sd > 0 else float('nan')
    print(f"{name}: n {n}  mean gross {mu:+.1f}  net of wall {mu-WALL:+.1f}  t(gross>0) {t:+.2f}  gross>0 {sum(g>0 for g in x)}/{n}  gross>wall {sum(g>WALL for g in x)}/{n}")
print("\nSUMMARY (qualifying |m|>=30 episodes)")
for k, nm in (("A", "A in-sample (the 4 it was found on)"), ("B", "B earlier Thursdays (out-of-sample)"), ("C", "C forward"), ("D", "D earlier Thursdays under EDT (ET-clock map)")):
    summ(nm, [g for _, gg, g, _ in rows if gg == k])
summ("B+C+D (everything the idea had not seen)", [g for _, gg, g, _ in rows if gg in "BCD"])
summ("ALL", [g for _, _, g, _ in rows])
# Placebo: same clock hours on every non-Thursday weekday where both legs are open the whole window, |m|>=30
pl = []
for d in days:
    if d.weekday() >= 5 or d.weekday() == 3: continue
    r = ep(d, False)
    if r and abs(r[0]) >= THR: pl.append(r[2])
summ("PLACEBO non-Thursday weekdays, same hours, |m|>=30", pl)
# Does the Thursday move m just have a larger size? sizes
th_all = [ep(d, True) for d in days if d.weekday() == 3]; th_all = [r for r in th_all if r]
print(f"mean |m| Thursdays (halt) {st.mean(abs(r[0]) for r in th_all):.1f} bps (n {len(th_all)}); non-Thursday weekdays {st.mean(abs(ep(d,False)[0]) for d in days if d.weekday()<5 and d.weekday()!=3 and ep(d,False)):.1f}")
# exact sign test on B+C
bc = [g for _, gg, g, _ in rows if gg in "BCD"]
if bc:
    k = sum(g > 0 for g in bc); n = len(bc)
    p = sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n
    print(f"sign test B+C+D (gross>0): {k}/{n} one-sided p {p:.4f}")
r = random.Random(212)
allg = [g - WALL for _, _, g, _ in rows]
if len(allg) >= 4:
    bs = sorted(st.mean([r.choice(allg) for _ in allg]) for _ in range(4000)); print(f"bootstrap 10th pct of the pooled mean NET: {bs[400]:+.1f} bps (seed 212)")
