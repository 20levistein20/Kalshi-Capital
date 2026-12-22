"""BASISMR-304 step 4: what the paper engine charges at funding instants when the perp's market is CLOSED (weekend / holiday), and who is exposed. Read-only, python3 -I.
Evidence: tape rows at the 12-20 closed instants (the weekend before the tape's first open tick), the engine's own funding_rate (imported), open perp positions in data/accounts.
Closure assumption for the holiday (NOT in the data): connector get_perps_market at 2026-12-22 10:19Z gave schedule.next_close_ts = 1798137900 (12-24 18:45Z) for HH, RBOB,
 diesel, copper, aluminium; 1798236000 (12-25 22:00Z) for platinum and palladium; gold and silver schedule null (24/7). Brent and WTI showed next_close 1797976800 (12-22 22:00Z, the
 daily break), so THEIR holiday close is not visible and is ASSUMED equal to the other energy perps (marked 'assumed' below). next_open_ts is null for all, so the REOPEN is ASSUMED
 12-27 22:59Z (the Sunday pattern in the tape); change REOPEN to test."""
import sys, os, json, gzip, glob, datetime as dt
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
import engine.perps as P
T = json.load(gzip.open(os.path.join(ROOT, "research/notes/basismr304_tape_merged.json.gz")))
PC = json.load(open(os.path.join(ROOT, "config/fund.json")))["perps"]
B = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
z = lambda m, d, h, mi=0: dt.datetime(2026, m, d, h, mi, tzinfo=dt.UTC).timestamp()
iso = lambda t: dt.datetime.fromtimestamp(t, dt.UTC).strftime("%m-%d %H:%M")
CLOSE = {k: z(12, 24, 18, 45) for k in ["KXHHGASFUTURE", "KXBRENTFUTURE", "KXWTIFUTURE", "KXRBOBFUTURE", "KXDIESELFUTURE", "KXCOPPERPERP", "KXALUMINUMPERP"]}
CLOSE.update({"KXPLATINUMPERP": z(12, 25, 22), "KXPALLADIUMPERP": z(12, 25, 22)})
REOPEN = z(12, 27, 22, 59)
inst = P.funding_instants(z(12, 22, 0), z(12, 28, 0), PC)
print("engine instants 12-22..12-28:", [iso(i) for i in inst])
print("\n== 1. the 12-20 closed weekend: what the engine's funding_rate returns at the three closed instants (bps, positive: longs pay) ==")
print("perp              bar open flag at instant  book spread bps  mid-ref bps   engine rate bps (per instant)   x3 instants/day")
W = {}
for k in sorted(T):
    rows = T[k]; bts = np.array([b[0] for b in B[k]]); bop = np.array([b[4] for b in B[k]])
    out = []
    for I in [z(12, 20, 5), z(12, 20, 13), z(12, 20, 21)]:
        j = next(i for i, r in enumerate(rows) if r[0] >= I)
        ts, b, a, l, ref = rows[j]
        bi = np.searchsorted(bts, ts, side="right") - 1
        op = int(bop[bi]) if bi >= 0 else -1
        r = P.funding_rate({"bid": b, "ask": a, "ref": ref}, PC) * 1e4
        out.append((op, (a - b) / ref * 1e4, ((a + b) / 2 - ref) / ref * 1e4, r))
    W[k] = out[0]
    print(f"{k:16s}  {[o[0] for o in out]}        {out[0][1]:8.1f}       {out[0][2]:+8.1f}        {[round(o[3],1) for o in out]}        {sum(o[3] for o in out):+8.1f}")
print("(same rows at all three instants for most perps: the closed book is a frozen template; gold and silver trade 24/7 and show real quotes)")

print("\n== 2. holiday closure (assumed reopen %s): closed engine instants per perp, and the charge per $1,000 of notional if the weekend template recurs ==" % iso(REOPEN))
ASSUMED = {"KXBRENTFUTURE", "KXWTIFUTURE"}
print("perp              closed instants   |charge| cap per instant 200 bps -> max per closure   weekend-template charge for a LONG over the closure (bps)  per $1,000")
for k in sorted(CLOSE):
    n = sum(1 for I in inst if CLOSE[k] < I < REOPEN)
    r0 = P.funding_rate({"bid": T[k][next(i for i, r in enumerate(T[k]) if r[0] >= z(12, 20, 13))][1], "ask": T[k][next(i for i, r in enumerate(T[k]) if r[0] >= z(12, 20, 13))][2],
                         "ref": T[k][next(i for i, r in enumerate(T[k]) if r[0] >= z(12, 20, 13))][4]}, PC) * 1e4
    print(f"{k:16s}{'*' if k in ASSUMED else ' '} {n:3d}              {n*200:6d} bps                                {n*r0:+9.1f}                                          ${n*r0/10:+8.2f}")
print("* = close time assumed (connector next_close was the 12-22 22:00Z daily break). gold, silver: schedule null (24/7): 0 closed instants assumed.")

print("\n== 3. perp positions open in the ledger now (data/accounts, read only) ==")
tot = 0
for f in sorted(glob.glob(os.path.join(ROOT, "data/accounts/*.json"))):
    a = json.load(open(f))
    for t, p in (a.get("perp") or {}).items():
        q = p["q"]; ref = T[t][-1][4]; nt = abs(q) * ref; tot += nt
        n = sum(1 for I in inst if t in CLOSE and CLOSE[t] < I < REOPEN)
        r0 = P.funding_rate({"bid": T[t][next(i for i, r in enumerate(T[t]) if r[0] >= z(12, 20, 13))][1], "ask": T[t][next(i for i, r in enumerate(T[t]) if r[0] >= z(12, 20, 13))][2],
                             "ref": T[t][next(i for i, r in enumerate(T[t]) if r[0] >= z(12, 20, 13))][4]}, PC) * 1e4
        print(f"{a['bot']}{' (Brent closure time ASSUMED)' if t in ASSUMED else ''}: {t} q {q:+.2f} notional ${nt:,.2f}; if still held: {n} closed instants x weekend-template rate {r0:+.1f} bps => dollars paid by the bot ${q*ref*r0/1e4*n:+.2f} (cap {n*200} bps => ${abs(q)*ref*0.02*n:,.2f})")
print(f"total open perp notional ${tot:,.2f}")
