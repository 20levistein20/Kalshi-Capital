"""SPREADMR-212 forward episode 1 (Thu 2026-12-24), scored on the 2-minute TAPE because the candle cache ends 2026-12-24 00:00Z
(data/cache/perp_candles.json ts 1798073729 = 12-24 00:15Z), so spreadmr211_forward.py (candle rule, run unmodified, see
spreadmr-20261225-212-forward-unmodified.out.txt) cannot see the 12-24 halt. THIS IS A PROXY OF THE PRE-REGISTERED RULE, NOT THE RULE:
 - episode: both legs' tape rows frozen (one distinct (bid,ask,last) triple) over 08:01-09:59Z, i.e. the halt, with live rows at <=08:00Z and 10:01Z+.
 - m = ln(Pt/Pd) at the last tick <= 11:00Z minus at the last tick <= 08:00Z, price = tape `last` (candle close analogue). trade if |m| >= 30 bps.
 - fade: m>0 short Pt / long Pd. d4 = ratio(<=15:00Z) - ratio(<=11:00Z) on `last`; gross = -sign(m)*d4 (bps of one leg).
 - WALL (rule) 54.5 bps; tape-priced: enter/exit at the executable side (bid for sells, ask for buys) of the first tick >= 11:00Z / >= 15:00Z, fees 4 x 12 bps.
Run: python3 -I research/notes/spreadmr-20261225-212-thu-1224-tape.py   (read-only on data/)"""
import json, math, datetime as dt
UTC = dt.UTC
T = json.load(open("data/meta/perp_tape.json"))
D = dt.date(2026, 12, 24); t0 = int(dt.datetime(2026, 12, 24, tzinfo=UTC).timestamp())
H = lambda h: t0 + int(h * 3600)
def rows(k): return [r for r in T[k] if r[0] >= t0 - 600]
pt, pdm = rows("KXPLATINUMPERP"), rows("KXPALLADIUMPERP")
def frozen(rs, a, b):
    s = {(r[1], r[2], r[3]) for r in rs if H(a) < r[0] < H(b)}
    return len(s), len([r for r in rs if H(a) < r[0] < H(b)])
for n, rs in (("Pt", pt), ("Pd", pdm)):
    print(f"{n}: distinct (bid,ask,last) over 08:00-10:00Z = {frozen(rs, 8, 10)[0]} on {frozen(rs, 8, 10)[1]} rows; live at <=08:00 ({[r[0] for r in rs if r[0] <= H(8)][-1] - H(8)} s) and 10:0x ({[r[0] for r in rs if r[0] >= H(10)][0] - H(10)} s)")
halt = frozen(pt, 8, 10)[0] == 1 and frozen(pdm, 8, 10)[0] == 1
print("halt on both legs (frozen book 08-10Z):", halt)
def at(rs, t, col):  # last tick at or before t
    return [r for r in rs if r[0] <= t][-1][col]
def first(rs, t): return next(r for r in rs if r[0] >= t)
def lr(t, col=3): return math.log(at(pt, t, col) / at(pdm, t, col)) * 1e4
for col, nm in ((3, "last"), (None, "mid")):
    if col is None:
        f = lambda t: math.log(((at(pt, t, 1) + at(pt, t, 2)) / 2) / ((at(pdm, t, 1) + at(pdm, t, 2)) / 2)) * 1e4
    else: f = lambda t: lr(t, col)
    m = f(H(11)) - f(H(8)); d4 = f(H(15)) - f(H(11)); g = (-1 if m > 0 else 1) * d4
    print(f"[{nm}] ratio 08:00 {f(H(8)):.1f}  11:00 {f(H(11)):.1f}  15:00 {f(H(15)):.1f} (bps of ln); m {m:+.1f}  d4 {d4:+.1f}  fade gross {g:+.1f}  signal(|m|>=30): {abs(m) >= 30}")
# same on `ref` (index) for context
mr = lr(H(11), 4) - lr(H(8), 4); dr = lr(H(15), 4) - lr(H(11), 4)
print(f"[ref index] m {mr:+.1f} d4 {dr:+.1f} (context: the halted book froze while the ref index kept moving)")
# tape-priced executable trade
m = lr(H(11)) - lr(H(8))
ep, ed, xp, xd = first(pt, H(11)), first(pdm, H(11)), first(pt, H(15)), first(pdm, H(15))
print("entry ticks", [dt.datetime.fromtimestamp(r[0], UTC).strftime("%H:%M:%S") for r in (ep, ed)], "exit ticks", [dt.datetime.fromtimestamp(r[0], UTC).strftime("%H:%M:%S") for r in (xp, xd)])
sp = lambda r: (r[2] - r[1]) / ((r[1] + r[2]) / 2) * 1e4
print(f"quoted spreads (bps): entry Pt {sp(ep):.1f} Pd {sp(ed):.1f}; exit Pt {sp(xp):.1f} Pd {sp(xd):.1f}")
if m > 0:   # short Pt (hit bid) / long Pd (lift ask); exit buy Pt at ask, sell Pd at bid
    pnl_pt = (ep[1] - xp[2]) / ep[1]; pnl_pd = (xd[1] - ed[2]) / ed[2]
else:       # long Pt, short Pd
    pnl_pt = (xp[1] - ep[2]) / ep[2]; pnl_pd = (ed[1] - xd[2]) / ed[1]
gross_exec = (pnl_pt + pnl_pd) * 1e4
print(f"executable gross (crossing both books, before fees) {gross_exec:+.1f} bps of one leg; fees 48.0 -> tape-priced net {gross_exec - 48:+.1f} bps")
print(f"rule wall 54.5 vs tape wall {48 + (sp(ep) + sp(ed)) / 2 + (sp(xp) + sp(xd)) / 2:.1f} bps")
