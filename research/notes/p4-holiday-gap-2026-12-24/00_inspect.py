"""What a bot sees for a CLOSED perp: quote fields, tape, bars (and their open flag), hourly candles; and every perp read in P4-05/P4-06."""
import re
from h import *

print("== A. every perp read in the two strategies (line numbers in the files as they are today)")
for name, path in (("P4-05", "strategies/p4_fuel/p4_diesel_passthrough_m2.py"), ("P4-06", "strategies/p4_fuel/p4_gas_ladder_drift.py")):
    for n, line in enumerate(open(ROOT / path), 1):
        if re.search(r"perp|ctx\.perp|\.ref\b|WHOLESALE|max_bar_age|\.open\b|next_open|ref_ts|bars\b", line) and not line.lstrip().startswith("#"):
            print(f"  {name} {path.split('/')[-1]}:{n}: {line.rstrip()[:150]}")

frames = load_frames()
print(f"\n== B. ledger frames: {len(frames)} ok frames, ticks 1..{frames[-1]['tick']}, last {T(frames[-1]['ts'], '%m-%d %H:%M:%SZ')}")
last = frames[-1]
for pid in ("P:KXRBOBFUTURE", "P:KXDIESELFUTURE"):
    print(" quote fields recorded in the ledger frame:", pid, sorted(last["perps"][pid]))
print(" fields the live adapter also carries but the ledger drops (engine/runner.py _compact pkeep): ref_ts, next_open, status, fcap, fdead, funit")

print("\n== C. what ctx gives a bot for the closed perps at the last frame (engine Context)")
rep = Rep(DM.DieselPassThroughM2, "P4-05", [], 5000.0)
ctx = rep.ctx_at(frames, len(frames) - 1, positions={}, cash=5000.0)
for t in ("KXRBOBFUTURE", "KXDIESELFUTURE"):
    q = ctx.perp(t)
    print(f" ctx.perp({t}): open={q.open} bid={q.bid} ask={q.ask} last={q.last} ref={q.ref} mark={q.mark} cs={q.cs}  perp_mid={ctx.perp_mid(t)}")
    print("   truthy (the only test P4-05 does at line 216):", bool(q))
    for res in ("tape", "bars", "hourly"):
        s = ctx.perp_hist(t, res=res)
        print(f"   perp_hist(res={res}): n={len(s)} last_ts={T(s[-1][0], '%m-%d %H:%M:%S')} age_min={(ctx.now - s[-1][0]) / 60:.1f} last_val={s[-1][1]}")

print("\n== D. tape (2-min) freeze: first row whose [bid,ask,last,ref] equals the final row and stays equal")
for t in ("KXRBOBFUTURE", "KXDIESELFUTURE"):
    a = TAPE_ALL[t]
    k = len(a)
    while k > 0 and a[k - 1][1:] == a[-1][1:]:
        k -= 1
    first_frozen = a[k][0]
    print(f" {t}: tape rows {len(a)}, last differing row {T(a[k - 1][0], '%H:%M:%S')} {a[k - 1][1:]}, first frozen row {T(first_frozen, '%H:%M:%S')}, "
          f"frozen rows {len(a) - k}, spacing of frozen rows min/max s = {min(b[0] - c[0] for c, b in zip(a[k:], a[k + 1:]))}/{max(b[0] - c[0] for c, b in zip(a[k:], a[k + 1:]))}")
    print(f"   frozen quote: {a[-1][1:]}  (open flag is NOT in the tape row; tape rows keep arriving every ~2 min)")
CLOSE = next(r[0] for r in TAPE_ALL["KXDIESELFUTURE"] if r[0] >= 1798137869 + 1 and r[1:] == TAPE_ALL["KXDIESELFUTURE"][-1][1:])
print(f" CLOSE (first frozen tape row, diesel) = {CLOSE} = {T(CLOSE, '%m-%d %H:%M:%SZ')}")

print("\n== E. 30-min bars: rows [slot_ts, mid, ref, spread, open_flag]; perp_hist(res='bars') returns only ts/mid/ref/basis/spread, NOT the open flag")
for t in ("KXRBOBFUTURE", "KXDIESELFUTURE"):
    print(" ", t)
    for r in BARS_ALL[t][-12:]:
        print(f"   {T(r[0])}  mid={r[1]}  ref={r[2]}  spread={None if r[3] is None else round(r[3], 4)}  open_flag={r[4] if len(r) > 4 else '-'}")
    nclosed = sum(1 for r in BARS_ALL[t] if len(r) > 4 and r[4] == 0)
    print(f"   bars with open_flag 0 in the whole 30-day store: {nclosed} of {len(BARS_ALL[t])} (first bar {T(BARS_ALL[t][0][0])})")
    closed = [r for r in BARS_ALL[t] if len(r) > 4 and r[4] == 0]
    # are closed bars flat blocks? count blocks
    blocks, cur = [], []
    for r in BARS_ALL[t]:
        if len(r) > 4 and r[4] == 0:
            cur.append(r)
        elif cur:
            blocks.append(cur); cur = []
    if cur: blocks.append(cur)
    print("   closed blocks (start, n bars, all mids identical?):", [(T(b[0][0]), len(b), len({x[1] for x in b}) == 1) for b in blocks])

print("\n== F. hourly candles (data/cache/perp_candles.json): fetched", T(CAND_ALL['ts'], '%m-%d %H:%M:%SZ'))
for t in ("KXRBOBFUTURE", "KXDIESELFUTURE"):
    c = CAND_ALL["candles"][t]
    gaps = [(T(a[0]), T(b[0]), int((b[0] - a[0]) / 3600) - 1) for a, b in zip(c, c[1:]) if b[0] - a[0] > 3600]
    print(f" {t}: {len(c)} candles {T(c[0][0])}..{T(c[-1][0])}; zero-volume candles: {sum(1 for r in c if not r[5])}; missing-hour gaps (closed periods leave NO candle):")
    print("   ", gaps[:12], "..." if len(gaps) > 12 else "")
print(" candles stop at the daily refresh (12-24 00:55Z): they hold nothing about today's closure.")
