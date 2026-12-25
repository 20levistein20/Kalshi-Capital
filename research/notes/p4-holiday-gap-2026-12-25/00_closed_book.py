"""What the closed books look like in the ledger (tape / bars / quote), incl. the 12-25 RBOB bid drop; and every perp read in the two bots (line numbers as today)."""
import pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from h import *
print("== A. every perp read in the two strategies")
for name, path in (("P4-05", "strategies/p4_fuel/p4_diesel_passthrough_m2.py"), ("P4-06", "strategies/p4_fuel/p4_gas_ladder_drift.py")):
    for n, line in enumerate(open(ROOT / path), 1):
        if re.search(r"perp|\.ref\b|WHOLESALE|max_bar_age|\.open\b|next_open|next_close|ref_ts|open_only|stale", line) and not line.lstrip().startswith("#"):
            print(f"  {name}:{n}: {line.rstrip()[:170]}")
print("  (no file reads q.open, bar open/stale flags, open_only, perp_ref_age, next_open, next_close or ref_ts)")
print("\n== B. tape: rows where [bid, ask, last, ref] changed since the close (2-min tape, last 24 h)")
for t in ("KXRBOBFUTURE", "KXDIESELFUTURE"):
    a = TAPE_ALL[t]
    prev, ch = None, []
    for r in a:
        if r[0] >= CLOSE_TS - 1800 and r[1:] != prev:
            ch.append((T(r[0], "%m-%d %H:%M:%S"), r[1:]))
        prev = r[1:]
    print(f" {t}: rows {len(a)} ({T(a[0][0])}..{T(a[-1][0])}); changes since 18:16Z (time, [bid, ask, last, ref]):")
    for c in ch[-6:]:
        print("    ", c)
    print(f"   last row: mid {(a[-1][1]+a[-1][2])/2:.5f}  ref {a[-1][4]}  mid-ref {100*((a[-1][1]+a[-1][2])/2-a[-1][4]):+.3f}c  spread {100*(a[-1][2]-a[-1][1]):.2f}c  (last OPEN spread {TAPE_ALL['_spread'][t]})")
print("\n== C. bars [slot ts, mid, ref, spread, open] since 12-24 17:30Z, with the engine's open/stale flags (perptape.bar_flags)")
for t in ("KXRBOBFUTURE", "KXDIESELFUTURE"):
    rows = [r for r in BARS_ALL[t] if r[0] >= 1798133400]
    for r, (op, st) in zip(rows, perptape.bar_flags(rows)):
        print(f"  {t[2:6]} {T(r[0])}  mid {r[1]}  ref {r[2]}  spread {None if r[3] is None else round(r[3],4)}  open_flag {r[4]}  -> engine open={op} stale={st}   mid-ref {100*(r[1]-r[2]):+.2f}c")
print("\n== D. fields on the ledger quotes (newest frame) and the engine fields the new SDK offers")
fr = load_frames()[-1]
for pid in ("P:KXRBOBFUTURE", "P:KXDIESELFUTURE"):
    q = fr["perps"][pid]
    print(f"  {pid}: open={q.get('open')} ref_ts={q.get('ref_ts')} next_open={q.get('next_open')} next_close={q.get('next_close')} halt_sources={q.get('halt_sources')}  -> ctx.perp_ref_age = None")
nn = sum(1 for f in load_frames() if any(f['perps'][p].get('ref_ts') or f['perps'][p].get('next_close') for p in f['perps']))
print(f"  frames (of {len(load_frames())}) in which ANY perp carries ref_ts or next_close: {nn}")
