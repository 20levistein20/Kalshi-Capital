"""Due check SPREADMR-212, forward episode Thu 2026-12-24, scored from the 2-minute tape because data/cache/perp_candles.json
(ts 2026-12-24 00:55Z, last candle labelled 2026-12-24 00:00Z) cannot contain the 08-15Z candles of that day.
This is a PROXY of the pre-registered rule (candle close -> tape `last`), NOT the pre-registered computation; the unmodified
script (spreadmr-metals-20261225-due212-forward.py) reports 0 forward episodes for the same reason. Rule constants copied from
spreadmr211_forward.py: |m|>=30 bps, fade, enter 11:00Z, exit 15:00Z, WALL 54.5 bps. Tape row = [ts,bid,ask,last,ref].
Run: python3 -I research/notes/spreadmr-metals-20261225-due212-tape-episode.py   (read-only on data/)"""
import json, math, datetime as dt, bisect
UTC = dt.UTC; WALL = 54.5; THR = 30.0; FEE = 48.0
tape = json.load(open("data/meta/perp_tape.json"))
t0 = int(dt.datetime(2026, 12, 24, tzinfo=UTC).timestamp())
H = lambda h: t0 + int(h * 3600)
Pt, Pd = tape["KXPLATINUMPERP"], tape["KXPALLADIUMPERP"]
def at_or_before(rows, t):  # last tick with ts <= t (a value public at t)
    ts = [r[0] for r in rows]; i = bisect.bisect_right(ts, t) - 1; return rows[i]
def at_or_after(rows, t):
    ts = [r[0] for r in rows]; i = bisect.bisect_left(ts, t); return rows[i]
# 1. halt evidence: book frozen (bid/ask identical across ticks) 08:01-10:00Z on both legs while ref moves
for name, rows in (("Pt", Pt), ("Pd", Pd)):
    w = [r for r in rows if H(8) <= r[0] < H(10)]
    nb = len({(r[1], r[2]) for r in w}); nr = len({r[4] for r in w}); nl = len({r[3] for r in w})
    print(f"{name} halt window 08:00-10:00Z: {len(w)} ticks, distinct (bid,ask) {nb}, distinct last {nl}, distinct ref {nr}; "
          f"first tick bid/ask {w[0][1]}/{w[0][2]} spread {(w[0][2]-w[0][1])/((w[0][1]+w[0][2])/2)*1e4:.0f} bps")
    post = [r for r in rows if H(10) <= r[0] < H(10.2)][0]
    print(f"   first tick after 10:00Z: ts {dt.datetime.fromtimestamp(post[0],UTC):%H:%M:%S} bid/ask {post[1]}/{post[2]}")
def lr(p, d, field, t, rule=at_or_before):
    a = rule(p, t)[field]; b = rule(d, t)[field]
    return math.log(a / b) * 1e4
print("\nproxy of the candle-close ln(Pt/Pd) (bps) by price field; m = (11:00Z) - (08:00Z); d4 = (15:00Z) - (11:00Z); gross fade = -sign(m)*d4")
res = {}
for label, f in (("last (trade, closest to candle close)", 3), ("ref (index)", 4)):
    r8, r11, r15 = (lr(Pt, Pd, f, H(h)) for h in (8, 11, 15))
    m = r11 - r8; d4 = r15 - r11; g = (-1 if m > 0 else 1) * d4
    res[label] = (m, d4, g)
    print(f"  {label:38s} m {m:+7.1f}  d4 {d4:+7.1f}  fade gross {g:+7.1f}  qualifies |m|>=30: {abs(m)>=THR}")
mids = lambda p, t: (at_or_before(p, t)[1] + at_or_before(p, t)[2]) / 2
r = [math.log(mids(Pt, H(h)) / mids(Pd, H(h))) * 1e4 for h in (8, 11, 15)]
print(f"  {'mid of bid/ask (frozen in 08-10Z)':38s} m {r[1]-r[0]:+7.1f}  d4 {r[2]-r[1]:+7.1f}")
# 2. tape-priced executable version using the 'last'-based sign of m
m, d4, g = res["last (trade, closest to candle close)"]
sgn = 1 if m > 0 else -1          # m>0: short Pt, long Pd (fade)
print("\ntape-priced taker round trip (first tick at/after 11:00Z entry, first tick at/after 15:00Z exit), equal dollar legs")
en_t, en_d = at_or_after(Pt, H(11)), at_or_after(Pd, H(11)); ex_t, ex_d = at_or_after(Pt, H(15)), at_or_after(Pd, H(15))
def sp(r): return (r[2]-r[1])/((r[1]+r[2])/2)*1e4
print(f"  entry ticks Pt {dt.datetime.fromtimestamp(en_t[0],UTC):%H:%M:%S} spread {sp(en_t):.1f} bps, Pd {dt.datetime.fromtimestamp(en_d[0],UTC):%H:%M:%S} spread {sp(en_d):.1f} bps; exit spreads {sp(ex_t):.1f}/{sp(ex_d):.1f}")
if sgn > 0:   # short Pt (sell at bid, buy back at ask), long Pd (buy at ask, sell at bid)
    pnl = math.log(en_t[1]/ex_t[2]) + math.log(ex_d[1]/en_d[2])
else:         # long Pt, short Pd
    pnl = math.log(ex_t[1]/en_t[2]) + math.log(en_d[1]/ex_d[2])
pnl_bps = pnl*1e4
print(f"  executable (bid/ask) gross round trip {pnl_bps:+.1f} bps of one leg's notional, less 48 bps fees = net {pnl_bps-FEE:+.1f} bps")
print(f"  pre-registered candle-wall version of the same sign (gross - 54.5): proxy gross {g:+.1f} -> {g-WALL:+.1f} bps")
print(f"  tape-spread tripwire (spread > 15 bps on either leg at the first tick after 11:00Z): Pt {sp(en_t):.1f}, Pd {sp(en_d):.1f} -> {'FIRED' if max(sp(en_t),sp(en_d))>15 else 'not fired'} (needs >= 2 forward episodes to kill)")
# 3. what moved during the halt: ref vs trade, to say whether m is index catch-up
print("\nhalt catch-up: ln(Pt/Pd) change in bps, last 07:55-ish -> 10:05 by ref vs by last")
for f, nm in ((4, "ref"), (3, "last")):
    print(f"  {nm}: 08:00 {lr(Pt,Pd,f,H(8)):.1f} -> 10:05 {lr(Pt,Pd,f,H(10)+300):.1f} -> 11:00 {lr(Pt,Pd,f,H(11)):.1f} -> 15:00 {lr(Pt,Pd,f,H(15)):.1f}")
