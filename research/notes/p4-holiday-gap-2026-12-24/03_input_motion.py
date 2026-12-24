"""How the perp input moves over the closure: (1) quote/tape/bar freeze, (2) which of P4-06's wholesale lookups touch the frozen part,
(3) P4-05's model centre as a function of time since the last open bar (flat bars appended, ladders and anchor held at tick 233)."""
import copy, json
from h import *

frames = load_frames()
CLOSE = 1798137989
SLOT_CLOSE = int(CLOSE // 1800) * 1800          # 12-24 18:30 bar = first bar with open_flag 0

print("== 1. quotes in the ledger frames (ticks 224..233): bid ask last ref mark, mid; change of mid / ref vs the last open tick (225), in bp")
ref = {}
for f in frames:
    if f["tick"] < 224:
        continue
    row = []
    for t in ("KXRBOBFUTURE", "KXDIESELFUTURE"):
        q = f["perps"]["P:" + t]
        mid = (q["bid"] + q["ask"]) / 2
        if f["tick"] == 225:
            ref[t] = (mid, q["ref"])
        row.append((t[2:6], q["open"], q["bid"], q["ask"], q["last"], q["ref"], q["mark"], round(mid, 5)))
    print(f" tick {f['tick']} {T(f['ts'], '%H:%M:%S')}", *row)
for t in ("KXRBOBFUTURE", "KXDIESELFUTURE"):
    q = frames[-1]["perps"]["P:" + t]
    mid = (q["bid"] + q["ask"]) / 2
    print(f" {t}: tick 233 vs tick 225: mid {1e4 * (mid / ref[t][0] - 1):+.1f} bp, ref {1e4 * (q['ref'] / ref[t][1] - 1):+.1f} bp; closed-book spread {q['ask'] - q['bid']:.4f} vs last open spread {TAPE_ALL['_spread'][t]}")
    d = [r for r in TAPE_ALL[t] if CLOSE - 1200 <= r[0] <= CLOSE + 300]
    print("   tape rows 18:26..18:51 [ts, bid, ask, last, ref]:")
    for r in d[:: 1]:
        print("     ", T(r[0], "%H:%M:%S"), r[1:])
    bars = [r for r in BARS_ALL[t] if r[0] >= SLOT_CLOSE - 3600]
    print("   bars ts mid ref open_flag:", [(T(r[0], "%H:%M"), r[1], r[2], r[4]) for r in bars])
    ts = [r[0] for r in TAPE_ALL[t] if r[0] >= CLOSE]
    print(f"   tape rows since close: {len(ts)}; identical (bid,ask,last,ref) rows: {sum(1 for r in TAPE_ALL[t] if r[0] >= CLOSE and r[1:] == TAPE_ALL[t][-1][1:])}")

print("\n== 2. P4-06: which wholesale lookups touch the frozen part of the curve? (level_at(curve, day_ts(day) - lag_days*86400), engine Context at tick 233)")
f6 = fills_of("P4-06")
rep = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0)
ctx = rep.ctx_at(frames, len(frames) - 1, positions={}, cash=1250.0)
curve = G.wholesale_curve(ctx)
bot = G.GasLadderDrift({"margin": 0.75})
lag = bot.p.lag_days
print(f" curve: {len(curve[0])} points, {T(curve[0][0])}..{T(curve[0][-1])}, last point age {(ctx.now - curve[0][-1]) / 60:.1f} min (the live ref is appended at ctx.now, so max_bar_age_h={bot.p.max_bar_age_h} can never fire while a ref is quoted: lines 96-98, 320)")
print(f" first closed bar slot {T(SLOT_CLOSE)}; lag_days {lag}; lookups at/after the slot read frozen data")
first = None
print(" day        lookup ts    value used  point used     frozen?")
import datetime
for k in range(0, 18):
    d = datetime.date(2026, 12, 25) + datetime.timedelta(days=k)
    day = d.toordinal()
    lk = G.day_ts(day) - lag * 86400
    j = __import__("bisect").bisect_right(curve[0], lk) - 1
    froz = curve[0][j] >= SLOT_CLOSE
    if froz and first is None:
        first = d
    print(f" {d}  {T(lk)}   {curve[1][j]:.4f}     {T(curve[0][j])}   {'FROZEN' if froz else 'real'}")
print(f" earliest event day (D or W) whose centre would read the frozen value: {first}")
print(" events in the ledger frame at tick 233 (series, event, close):")
seen = {}
for m in ctx.markets:
    seen[(m.series, m.event, T(m.close))] = seen.get((m.series, m.event, T(m.close)), 0) + 1
for k, v in sorted(seen.items(), key=lambda kv: kv[0][2]):
    print("   ", k, v, "rungs  <- in P4-06 universe (D/W)" if k[0] in ("KXAAAGASD", "KXAAAGASW") else "")
print(" P4-06 judges only events with 0 < day - anchor_day <= max_days (10) -> in this frame: W-28 (days 12-26..12-28 -> lookups 12-20..12-22)")

print("\n== 3. P4-05: model centre vs time since the last open bar (ladders, anchor, margin, errors held at tick 233; only the clock and flat bars move)")
f5 = fills_of("P4-05")
rep5 = Rep(DM.DieselPassThroughM2, "P4-05", f5, 5000.0)
mem = {}
for i in range(next(i for i, f in enumerate(frames) if f["ts"] >= ACC5["born"] - 1), len(frames)):
    rep5.step(frames, i)
ctx5 = rep5.ctx_at(frames, len(frames) - 1)
b5 = DM.DieselPassThroughM2({})
bars = ctx5.perp_hist("KXDIESELFUTURE", res="bars", und=True)
book = rep5.mem["prints"]
ms = next(iter({m.event: [x for x in ctx5.markets if x.event == m.event] for m in ctx5.markets if m.series == "KXDIESELW" and m.event.endswith("26DEC28")}.values()))
settle = ms[0].close
anc = b5.ladder_anchor(ctx5)
b5.ladder_anchor = lambda _c: anc                       # hold the D25 anchor fixed through the projection
Wc = b5.ladder_centre([(m.strike["floor"], m) for m in ms])
print(f" tick 233: centre {b5.centre(ctx5, book, bars, settle)[0]:.5f}  sd {b5.centre(ctx5, book, bars, settle)[1]:.5f}  W28 crossing {Wc:.4f}  D25 anchor {anc[0]:.4f} (closes {T(anc[1])})  last bar {bars[-1][0]} {T(bars[-1][0])} = {bars[-1][1]:.5f}")
open_bars = [b for b in bars if b[0] <= SLOT_CLOSE]      # bars up to and including the 18:30 bar, which holds the last real quotes (what 'bars stop at the close' would leave)
print(f" last bar carrying real quotes {T(open_bars[-1][0])} = {open_bars[-1][1]:.5f}; every later bar = {bars[-1][1]:.5f} (flat copy of it)")
print("  hours since    now (Z)        bars written as the engine does (flat)        bars stop at the close (no new bars)")
print("  close 18:45                   target   centre   gap_vs_W28(c)               target   centre   gap_vs_W28(c)")
rows = []
t_last_open = open_bars[-1][0]
for hrs in (0.25, 1, 2, 3.5, 6, 12, 24, 36, 48, 72, 96):
    now = CLOSE + hrs * 3600 - 89
    ext = list(bars)
    t = bars[-1][0] + 1800
    while t <= now:
        ext.append((float(t), bars[-1][1]))
        t += 1800
    c2 = copy.copy(ctx5)
    c2.now = now
    tg_flat = b5.target(ext, now, settle)
    mu_flat, sd = b5.centre(c2, book, ext, settle)
    tg_stop = b5.target(open_bars, now, settle)
    mu_stop, _ = b5.centre(c2, book, open_bars, settle)
    rows.append((hrs, now, tg_flat, mu_flat, tg_stop, mu_stop))
    print(f"  {hrs:5.1f} h      {T(now)}      {tg_flat:.5f}  {mu_flat:.5f}  {100 * (mu_flat - Wc):+6.2f}                {tg_stop:.5f}  {mu_stop:.5f}  {100 * (mu_stop - Wc):+6.2f}")
r0 = rows[0]
print(f" centre drift from +0.25 h to +96 h with flat bars: {100 * (rows[-1][3] - r0[3]):+.3f} c/gal; 'bars stop' version: {100 * (rows[-1][5] - r0[5]):+.3f} c/gal")
print(" (centre hits max_age: ctx.now - t0 > max_age*86400 at", T(anc[1] + 0 + 6 * 86400), "if the anchor stayed D25's close)")
json.dump(rows, open("03_input_motion.json", "w"))
