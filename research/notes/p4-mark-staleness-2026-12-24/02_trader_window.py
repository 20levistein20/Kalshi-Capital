"""Trader request 3: marks (0.14, 0.018, 0.47) vs the 17:47Z snapshot bids (0.13, none, 0.49).
Implied marks are solved from the ledger's per-tick equity (cash replayed from fills); nothing is assumed except that a
mark is one of: a 1c bid, or 0.9 x a 1c last (the engine's no-bid rule).  Also: age of the newest persisted snapshot at
every fast equity row (this is the 'lag' the trader saw: the SNAPSHOT is older than the account, not the mark).
Run: python3 02_trader_window.py > 02_trader_window.txt
"""
import statistics
from mark_lib import *

snaps = load_snaps(); fills = load_fills(); eq = load_equity()
snap_ts = [ts for ts, _ in snaps]
snap_by_int = {int(ts): i for i, (ts, _) in enumerate(snaps)}

# --- snapshot at 17:47
i = snap_by_int[1798134439]
print("17:47Z snapshot ts", snaps[i][0], utc(snaps[i][0]))
for mid in ("K:KXAAAGASW-26DEC28-3.3400", "K:KXAAAGASW-26DEC28-3.3600", "K:KXDIESELW-26DEC28-T4.92"):
    m = snaps[i][1][mid]
    print(f"  {mid}: yb={m.get('yb')} ya={m.get('ya')} last={m.get('last')} tick={m.get('tick')}  -> engine YES-mark "
          f"{engine_mark(m, 'Y', None, 0.5)}")

def window(bot, t0, t1):
    rows = eq[bot]
    rp = Replay(bot, fills, rows[0][1])
    out = []
    for (T, e, fl, n) in rows:
        rp.advance(T)
        if t0 <= T <= t1 and rp.pos:
            out.append((T, e, rp.cash, {t: p["q"] for t, p in rp.pos.items()}))
    return out

print("\nP4-06 equity rows 16:30Z-19:20Z. Implied (mark>3.34 YES, mark>3.36 YES) pairs from equity = cash + 118*m1 + 14*m2")
cand_m2 = sorted({0.0, 0.009, 0.018, 0.027, 0.036} | {round(k / 100, 2) for k in range(1, 6)})
for T, e, cash, pos in window("P4-06", 1798129800, 1798139999):
    sol = []
    for a in range(0, 100):
        m1 = a / 100
        for m2 in cand_m2:
            if abs(cash + 118 * m1 + 14 * m2 - e) <= 0.0051:
                sol.append((m1, m2))
    sn = max(ts for ts in snap_ts if int(ts) <= T)
    print(f"  {utc(T)} ts={T} equity={e:.2f} cash={cash:.2f}  implied={sol}  newest snapshot {utc(sn)} ({(T-sn)/60:.1f} min older)")

print("\nP4-05 (13 x YES diesel W-28 >4.92) rows 16:30Z-19:20Z, implied mark = (equity-cash)/13")
for T, e, cash, pos in window("P4-05", 1798129800, 1798139999):
    sn = max(ts for ts in snap_ts if int(ts) <= T)
    print(f"  {utc(T)} equity={e:.2f} implied mark={(e-cash)/13:.4f}  newest snapshot {utc(sn)} ({(T-sn)/60:.1f} min older)")

# --- age of the newest snapshot at every fast equity row of the two bots
print("\nAge of the newest persisted snapshot at each FAST equity row with a position (minutes): the account is fresher than the snapshot")
for bot in ("P4-06", "P4-05"):
    rows = eq[bot]; rp = Replay(bot, fills, rows[0][1]); ages = []
    for (T, e, fl, n) in rows:
        rp.advance(T)
        if rp.pos and int(T) not in snap_by_int:
            ages.append((T - max(ts for ts in snap_ts if int(ts) <= T)) / 60)
    q = statistics.quantiles(ages, n=20)
    print(f"  {bot}: n={len(ages)} min {min(ages):.1f} median {statistics.median(ages):.1f} p90 {q[17]:.1f} max {max(ages):.1f}; "
          f"mean {statistics.mean(ages):.1f}")
# --- tick spacing of the whole engine (a stalled engine WOULD give stale marks)
import json
t = [json.loads(l)["ts"] for l in open(D + "/ticks.jsonl")]
gaps = [(b - a, a) for a, b in zip(t, t[1:])]
print(f"\nengine ticks {len(t)}, ok=False ticks: {sum(1 for l in open(D+'/ticks.jsonl') if json.loads(l)['ok'] is False)}; "
      f"gap median {statistics.median(g for g,_ in gaps):.0f}s; gaps >400s: {[(round(g), utc(a)) for g,a in gaps if g>400]}")

# --- all fast+slow rows: can every equity value be explained by fresh 1c bids (and 0.9 x 1c last for the 3.36 leg)?
print("\nAll P4-06 rows while the two YES legs are held (since 12-23 13:42Z): is equity explained by m1 on the 1c grid and m2 = any 1c bid (0-60c) or 0.9 x a 1c last?")
cand_m2 = sorted({k / 100 for k in range(0, 61)} | {round(0.9 * k / 100, 4) for k in range(1, 61)})   # any 1c bid, or 0.9 x a 1c last
rows = eq["P4-06"]; rp = Replay("P4-06", fills, rows[0][1]); n = ok = amb = 0; m1s = []
for (T, e, fl, nn) in rows:
    rp.advance(T)
    if set(rp.pos) == {"K:KXAAAGASW-26DEC28-3.3400:Y", "K:KXAAAGASW-26DEC28-3.3600:Y"}:
        n += 1
        sol = [(a / 100, m2) for a in range(100) for m2 in cand_m2 if abs(rp.cash + 118 * a / 100 + 14 * m2 - e) <= 0.0051]
        ok += bool(sol); amb += len(sol) > 1
        if sol:
            m1s.append(sol[0][0])
print(f"  rows {n}; explained {ok}; ambiguous {amb}; implied >3.34 mark range {min(m1s):.2f}-{max(m1s):.2f}")
rows = eq["P4-05"]; rp = Replay("P4-05", fills, rows[0][1]); n = ok = 0; ms = []
for (T, e, fl, nn) in rows:
    rp.advance(T)
    if rp.pos:
        n += 1; v = (e - rp.cash) / 13; ms.append(v); ok += abs(v * 100 - round(v * 100)) < 0.05
print(f"P4-05 rows holding the 13 lots: {n}; implied mark within 0.0005 of a 1c grid point: {ok}; range {min(ms):.2f}-{max(ms):.2f}")
