"""CRACK-211 measurements: the RBOB perp index rolls in five 20% steps (5th-9th business day of each month).
Run from the repo root:  python3 -I research/notes/crack_211_rbob_roll.py
Reads only: data/cache/perp_candles.json, data/meta/perp_bars.json, data/meta/perp_tape.json (read-only).
Constants typed in below come from pages opened on 2026-12-24 (see the idea file Sources): the two TradingView
stored copies of the NYMEX RBOB curve and the CFTC filing ptc12092666588 (roll rule). Nothing else is assumed.
"""
import json, math, statistics as st, datetime as dt

UTC = dt.timezone.utc

# ---- 1. roll calendar (rule: weight moves 20 pts per step at 5:30 PM ET on business days 5..9 of the month) ----
HOL = {dt.date(2027, 1, 1), dt.date(2027, 1, 18), dt.date(2027, 2, 15), dt.date(2027, 3, 26), dt.date(2027, 5, 31)}

def bdays(y, m):
    d, out = dt.date(y, m, 1), []
    while d.month == m:
        if d.weekday() < 5 and d not in HOL:
            out.append(d)
        d += dt.timedelta(1)
    return out

print("== 1. roll steps (business days 5-9; the filing's own Feb-2027 example lists Feb 5, 8, 9, 10, 11)")
for (y, m, a, b) in [(2027, 1, "Feb", "Mar"), (2027, 2, "Mar", "Apr"), (2027, 3, "Apr", "May"), (2027, 4, "May", "Jun")]:
    bd = bdays(y, m)
    print(f"  {y}-{m:02d}: front {a} -> next {b}; steps on", [d.isoformat() for d in bd[4:9]])
bd_feb = [d.isoformat() for d in bdays(2027, 2)[4:9]]
assert bd_feb == ["2027-02-05", "2027-02-08", "2027-02-09", "2027-02-10", "2027-02-11"], bd_feb
print("  CHECK: my Feb-2027 calendar reproduces the filing's example dates exactly: OK")

# ---- 2. expected step sizes from two stored curve copies (TradingView, no quote time shown) ----
CURVES = {
    "copy A (retrieved 2026-12-15 05:09Z)": {"Jan": 2.3541, "Feb": 2.3549, "Mar": 2.3686, "Apr": 2.5718},
    "copy B (retrieved 2026-12-16 06:56Z)": {"Jan": 2.3392, "Feb": 2.3371, "Mar": 2.3447, "Apr": 2.5439, "May": 2.5414, "Jun": 2.5061},
}
print("\n== 2. total roll move of the index = next - front (each of 5 steps = 20% of it), $/gal")
tot = {}
for name, c in CURVES.items():
    print(" ", name)
    for m, (a, b) in {"Jan": ("Feb", "Mar"), "Feb": ("Mar", "Apr"), "Mar": ("Apr", "May"), "Apr": ("May", "Jun")}.items():
        if a in c and b in c:
            s = c[b] - c[a]
            tot[(name[:6], m)] = s
            print(f"    roll month {m}: {a}->{b} spread {s*100:+.2f} c/gal = {100*s/c[a]:+.2f}% of the front; per step {20*s:+.3f} c")

# ---- 3. the wall: paper broker 12 bps per fill, two fills, plus the quoted spread, from the recorded data ----
tape = json.load(open("data/meta/perp_tape.json"))
rows = tape["KXRBOBFUTURE"]            # [ts, bid, ask, last, ref]
sp = [(r[2] - r[1]) for r in rows if r[1] and r[2] and r[2] > r[1]]
mid = [(r[1] + r[2]) / 2 for r in rows if r[1] and r[2]]
px = st.median(mid)
open_sp = [s for s in sp if s / px < 0.003]
fee = 2 * 0.0012 * px
print("\n== 3. cost wall of one RBOB perp round trip (one leg)")
print(f"  tape rows {len(rows)}, median mid {px:.4f}; spread median {st.median(sp)*100:.3f} c/gal, p90 {sorted(sp)[int(.9*len(sp))]*100:.3f} c; open-book (<30 bp) median {st.median(open_sp)*100:.3f} c")
print(f"  fee 2 x 12 bps = {fee*100:.3f} c/gal; round trip crossing the whole median spread: {(fee+st.median(open_sp))*100:.3f} c/gal = {1e4*(fee+st.median(open_sp))/px:.1f} bps")
wall = fee + st.median(open_sp)

# ---- 4. does the perp price the roll in advance? mid - ref premium on the recorded open 30-min bars ----
bars = json.load(open("data/meta/perp_bars.json"))["KXRBOBFUTURE"]    # [ts, mid, ref, rel_spread, open]
prem = [(b[1] / b[2] - 1) * 1e4 for b in bars if b[4] == 1 and b[2]]
print("\n== 4. RBOB perp mid vs its index (open 30-min bars)")
sp_ = sorted(prem)
print(f"  n {len(prem)} bars, {dt.datetime.fromtimestamp(bars[0][0],UTC):%m-%d %H:%MZ}..{dt.datetime.fromtimestamp(bars[-1][0],UTC):%m-%d %H:%MZ}; median premium {st.median(prem):+.2f} bp, mean {st.mean(prem):+.2f} bp (a few thin-book outlier bars: min {sp_[0]:+.0f}, max {sp_[-1]:+.0f} bp), p5/p95 {sp_[int(.05*len(sp_))]:+.1f}/{sp_[int(.95*len(sp_))]:+.1f} bp")
print("  (a perp that priced a +8.6% roll step would sit hundreds of bp above its index weeks ahead; the funding clamp is $0.05/gal/day, 200 bp on 2.46)")

# ---- 5. outright and crack-hedged noise over a 5-trading-day hold, from 30 days... (RBOB/WTI candles: 14 days) ----
c = json.load(open("data/cache/perp_candles.json"))["candles"]
R = {int(r[0]): r[4] for r in c["KXRBOBFUTURE"]}
W = {int(r[0]): r[4] / 0.01 for r in c["KXWTIFUTURE"]}
ts = sorted(set(R) & set(W))
dr, dw = [], []
for a, b in zip(ts, ts[1:]):
    if b - a == 3600:
        dr.append(math.log(R[b] / R[a]))
        dw.append(math.log(W[b] / W[a]))
n = len(dr)
sr, sw = st.pstdev(dr), st.pstdev(dw)
mr, mw = st.mean(dr), st.mean(dw)
cov = sum((x - mr) * (y - mw) for x, y in zip(dr, dw)) / n
beta = cov / (sw ** 2)
res = [x - beta * y for x, y in zip(dr, dw)]
sres = st.pstdev(res)
H = 5 * 23   # one-hour candles in 5 trading days (23 open hours/day): Feb 4 close -> Feb 11 close
print("\n== 5. noise of the hold (hourly candles, consecutive-hour pairs only, 12-10..12-24)")
print(f"  n {n} hourly steps; RBOB hourly sd {sr*1e4:.1f} bp, WTI {sw*1e4:.1f} bp, beta of RBOB on WTI {beta:.2f}, residual sd {sres*1e4:.1f} bp")
print(f"  sqrt-time to {H} h: outright sd {sr*math.sqrt(H)*100:.1f}%  WTI-hedged sd {sres*math.sqrt(H)*100:.1f}%  (random-walk scaling; only ~2 non-overlapping 5-day windows exist in 14 days)")
front = 2.3371
for label, s in [("copy A Mar->Apr", tot[("copy A", "Feb")]), ("copy B Mar->Apr", tot[("copy B", "Feb")])]:
    pct = s / front
    print(f"  {label}: step total {s*100:+.2f} c = {pct*100:+.2f}%  => signal/noise outright {pct/(sr*math.sqrt(H)):.2f} sd, hedged {pct/(sres*math.sqrt(H)):.2f} sd")

# ---- 6. net edge arithmetic per episode (one leg, long RBOB perp, Feb 4 close -> Feb 11 close) ----
print("\n== 6. net of the paper wall, per gallon, Feb-2027 roll (conditional on the premise: perp tracks index and no pre-pricing)")
for name in ("copy A", "copy B"):
    s = tot[(name, "Feb")]
    print(f"  {name}: gross {s*100:+.2f} c, wall {wall*100:.2f} c, net {(s-wall)*100:+.2f} c/gal = {1e4*(s-wall)/front:+.0f} bps of notional;  Jan roll (Feb->Mar): gross {tot[(name,'Jan')]*100:+.2f} c -> net {(tot[(name,'Jan')]-wall)*100:+.2f} c")
print("  Mar roll (Apr->May, copy B): gross %+.2f c, net %+.2f c;  Apr roll (May->Jun, copy B): gross %+.2f c" % (tot[("copy B", "Mar")]*100, (tot[("copy B", "Mar")]-wall)*100, tot[("copy B", "Apr")]*100))

# ---- 7. detectability of ONE step through the nightly break (the observable the kill rule uses) ----
# across-break change of ln RBOB minus beta*ln WTI from the 21:00Z candle to the 00:00Z candle (WTI has no 23:00 candle; the step at 22:30Z falls inside the halt)
cross = []
for t in ts:
    d0 = dt.datetime.fromtimestamp(t, UTC)
    if d0.hour == 21 and d0.weekday() < 4 and (t + 10800) in R and (t + 10800) in W:
        cross.append(math.log(R[t + 10800] / R[t]) - beta * math.log(W[t + 10800] / W[t]))
print("\n== 7. nightly-break residual (RBOB - beta*WTI, 21:00Z candle to 00:00Z candle, Mon-Thu), n =", len(cross))
if len(cross) > 2:
    print(f"  mean {st.mean(cross)*1e4:+.1f} bp, sd {st.pstdev(cross)*1e4:.1f} bp   (a Feb step is {1e4*tot[('copy B','Feb')]*0.2/front:.0f} bp; its z per night = {0.2*tot[('copy B','Feb')]/front/st.pstdev(cross):.2f})")
    print(f"  five nights, mean of residual sd/sqrt(5): {st.pstdev(cross)/math.sqrt(5)*1e4:.1f} bp vs expected mean step {1e4*tot[('copy B','Feb')]*0.2/front:.0f} bp")

# ---- 8. what the paper broker's funding line would have charged a LONG over the recorded week (engine/perps.py rule: instants 05/13/21Z in winter, rate = (mid-ref)/ref, zero inside 1 bp, clamp 2%) ----
print("\n== 8. paper funding replay on the recorded 30-min bars (RBOB perp, long pays +rate)")
tot_f, inst = 0.0, []
for b in bars:
    d0 = dt.datetime.fromtimestamp(b[0], UTC)
    if d0.minute == 0 and d0.hour in (5, 13, 21):
        r = b[1] / b[2] - 1 if b[2] else 0.0
        r = 0.0 if abs(r) < 1e-4 else max(-0.02, min(0.02, r))
        inst.append((d0, b[4], r))
        tot_f += r
for d0, op, r in inst:
    print(f"  {d0:%a %m-%d %H:%MZ} open={op} charge to a long {r*1e4:+.1f} bp")
wk = [r for d0, op, r in inst if op == 0]
print(f"  total over {len(inst)} instants {tot_f*1e4:+.1f} bp; instants on a closed book: {len(wk)}, their sum {sum(wk)*1e4:+.1f} bp (a weekend-spanning hold takes ~6 such instants)")

# ---- 9. the weekend-free design: enter after the Sun 23:00Z reopen (so no Sat/Sun funding instant is held), exit after the 5th step (Thu 23:00Z) ----
print("\n== 9. weekend-free hold Sun 2027-02-07 23:05Z -> Thu 2027-02-11 23:05Z (captures steps 2-5 = 80% of the roll; step 1 lands in the Sunday reopen gap and is NOT captured)")
H2 = 4 * 23
for name in ("copy A", "copy B"):
    s = 0.8 * tot[(name, "Feb")]
    pct = s / 2.3371
    print(f"  {name}: gross {s*100:+.2f} c/gal ({pct*100:+.2f}%), net of wall {(s-wall)*100:+.2f} c ({1e4*(s-wall)/2.3371:+.0f} bps); noise sd outright {sr*math.sqrt(H2)*100:.1f}% hedged {sres*math.sqrt(H2)*100:.1f}%  => S/N {pct/(sr*math.sqrt(H2)):.2f} / {pct/(sres*math.sqrt(H2)):.2f}")
print("  funding instants held on this design: Mon/Tue/Wed/Thu 05Z, 13Z, 21Z (open books; recorded open-book instants above are 0 to +3 bp) - none on a closed book")
print("  a $2,500 notional long (1,070 gal at 2.337): expected net ~ $%.0f, 1-sd outright ~ $%.0f, one 12%% crude-group stress shock = $%.0f" % (1070*(0.8*tot[('copy B','Feb')]-wall), 2500*sr*math.sqrt(H2), 2500*0.12))
print("  episodes behind the claim: 0 observed roll steps of useful size in the ledger (Dec 7-11 roll spread Jan->Feb was +0.08 c/gal on copy A and -0.21 c/gal on copy B); 1 expected Feb-2027 episode => UNPROVEN by construction (<10)")

# ---- 10. premise consistency check (weak): where did the perp trade near the two stored-copy times vs the curve? ----
print("\n== 10. perp RBOB hourly closes near the two curve copies (copy times are retrieval times; the quote time is not shown, so this can only be consistent, not a proof)")
for stamp in ["2026-12-14 21:00", "2026-12-15 05:00", "2026-12-15 21:00", "2026-12-16 06:00", "2026-12-16 21:00"]:
    t = int(dt.datetime.strptime(stamp, "%Y-%m-%d %H:%M").replace(tzinfo=UTC).timestamp())
    print(f"  {stamp}Z perp close {R.get(t, float('nan')):.4f}")
print("  curve copy A: Jan 2.3541 Feb 2.3549 Mar 2.3686 | copy B: Jan 2.3392 Feb 2.3371 Mar 2.3447 (Mar is 0.8-1.4 c above Feb, so a perp on Feb vs Mar differs by less than the hourly noise: NOT identified)")
