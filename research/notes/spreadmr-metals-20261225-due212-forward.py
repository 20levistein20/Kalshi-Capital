"""SPREADMR-211 pre-registered forward test: platinum/palladium ln-ratio after the weekly Thursday halt.
Run from the repo root after `bash scripts/sync_data.sh`:   python3 -I research/notes/spreadmr211_forward.py
Reads data/cache/perp_candles.json and data/meta/perp_tape.json (read-only); WRITES ONLY under research/notes/
(spreadmr211_thu_archive.json = the Thursday candle windows, kept because the candle cache holds only 30 days,
 and reopen-slices/<date>-thu.json = the 2-min tape around the reopen, kept because the tape holds only 24 h).
Rule (fixed 2026-12-24 before any forward episode exists):
  episode = a Thursday where BOTH legs have no candle ending 09:00 or 10:00Z and have candles ending 08:00 and 11:00..15:00Z;
  m = ln(Pt/Pd) at the 11:00Z candle close minus at the 08:00Z close (bps); trade only if |m| >= 30 bps;
  fade: if m > 0 short Pt / long Pd, else the reverse, equal dollar legs, enter at the 11:00Z close, exit at the 15:00Z close;
  gross = -sign(m) * (ln ratio at 15 - ln ratio at 11) in bps of one leg's notional;
  WALL = 48 bps fees (4 fills x 12) + the two quoted spreads (6.5 bps measured on the 12-24 03:00Z books, Pt 2.2 + Pd 4.3) = 54.5 bps.
  IN-SAMPLE = Thursdays up to and including 2026-12-17; FORWARD = every Thursday from 2026-12-24."""
import json, math, os, datetime as dt, random, statistics as st
UTC = dt.UTC; WALL = 54.5; THR = 30.0
ARCH = "research/notes/spreadmr-metals-20261225-thu-archive.json"
C = json.load(open("data/cache/perp_candles.json"))["candles"]
arch = json.load(open(ARCH)) if os.path.exists(ARCH) else {}
for leg in ("KXPLATINUMPERP", "KXPALLADIUMPERP"):
    a = arch.setdefault(leg, {})
    for r in C[leg]:
        t = int(r[0]); d = dt.datetime.fromtimestamp(t, UTC)
        if d.weekday() == 3 and 6 <= d.hour <= 16: a[str(t)] = r[1:]        # Thursday 06:00-16:00Z labels
json.dump(arch, open(ARCH, "w"), sort_keys=True)
pt = {int(k): v for k, v in arch["KXPLATINUMPERP"].items()}; pdm = {int(k): v for k, v in arch["KXPALLADIUMPERP"].items()}
days = sorted({dt.datetime.fromtimestamp(t, UTC).date() for t in pt})
def lr(t): return math.log(pt[t][3] / pdm[t][3]) * 1e4
rows = []; print("episode screen (Thursdays present in the archive):")
for d in days:
    t0 = int(dt.datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp()); H = lambda h: t0 + h * 3600
    halt = all(H(h) not in pt and H(h) not in pdm for h in (9, 10)) and all(H(h) in pt and H(h) in pdm for h in (8, 11, 12, 13, 14, 15))
    if not halt: print(f"  {d} VOID (no 09-10Z halt on both legs, or candles missing)"); continue
    m = lr(H(11)) - lr(H(8)); d4 = lr(H(15)) - lr(H(11)); g = (-1 if m > 0 else 1) * d4
    fwd = d >= dt.date(2026, 12, 24); trade = abs(m) >= THR
    print(f"  {d} {'FORWARD ' if fwd else 'in-sample'} m {m:+7.1f} bps  d4 {d4:+7.1f}  fade gross {g:+7.1f}  {'TRADE' if trade else 'no signal (|m|<30)'}")
    if trade: rows.append((d, fwd, g))
n = len(rows); fw = [g for _, f, g in rows if f]; allg = [g for _, _, g in rows]
print(f"\nqualifying episodes n = {n} (in-sample {n-len(fw)}, forward {len(fw)}); need n = 10 for any seat request")
def boot_lb(x, seed=211, B=4000):
    r = random.Random(seed); m = sorted(st.mean([r.choice(x) for _ in x]) for _ in range(B)); return m[int(.10 * B)]
if n:
    print(f"all: mean gross {st.mean(allg):+.1f}  net of wall {st.mean(allg)-WALL:+.1f} bps; positive gross {sum(g>0 for g in allg)}/{n}; positive net {sum(g>WALL for g in allg)}/{n}")
if fw:
    print(f"forward only: mean gross {st.mean(fw):+.1f}  net {st.mean(fw)-WALL:+.1f}; positive net {sum(g>WALL for g in fw)}/{len(fw)}")
if n >= 4: print(f"bootstrap 10th pct of the mean NET (all, seed 211): {boot_lb([g-WALL for g in allg]):+.1f} bps")
# verdict, exactly as pre-declared
if len(fw) >= 4 and (st.mean(fw) < WALL or sum(g > WALL for g in fw) < 2):
    v = "KILL (interim): after 4 forward episodes the forward mean gross is under the wall or fewer than 2 of 4 clear it"
elif n >= 10:
    v = "PASS-TO-SEAT-REQUEST" if (len(fw) and st.mean(fw) > WALL and boot_lb([g - WALL for g in allg]) > 0) else "KILL (final): n >= 10 and forward mean not above the wall or bootstrap lower bound <= 0"
else:
    v = f"NOT YET: {n} of 10 qualifying episodes; next Thursdays 2026-12-24, 12-31, 2027-01-07, 01-14, 01-21, 01-28 (decision date 2027-03-04 if still short)"
print("VERDICT:", v)
# tape slice around the reopen, if the 24 h tape holds a Thursday window (saves it; tape-priced net when present)
tape = json.load(open("data/meta/perp_tape.json")); os.makedirs("research/notes/spreadmr-metals-20261225-reopen-slices", exist_ok=True)
tp, td = tape.get("KXPLATINUMPERP", []), tape.get("KXPALLADIUMPERP", [])
th = sorted({dt.datetime.fromtimestamp(r[0], UTC).date() for r in tp if dt.datetime.fromtimestamp(r[0], UTC).weekday() == 3})
for d in th:
    t0 = int(dt.datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp())
    sl = {k: [r for r in tape.get(k, []) if t0 + 7.5 * 3600 <= r[0] <= t0 + 15.5 * 3600] for k in ("KXPLATINUMPERP", "KXPALLADIUMPERP", "KXGOLDPERP", "KXSILVERPERP", "KXCOPPERPERP")}
    if len(sl["KXPLATINUMPERP"]) > 100:
        json.dump(sl, open(f"research/notes/spreadmr-metals-20261225-reopen-slices/{d}-thu.json", "w"))
        def at(rows, t):  # first tick at or after t
            return next((r for r in rows if r[0] >= t), None)
        a, b = at(sl["KXPLATINUMPERP"], t0 + 11 * 3600), at(sl["KXPALLADIUMPERP"], t0 + 11 * 3600)
        c, e = at(sl["KXPLATINUMPERP"], t0 + 15 * 3600), at(sl["KXPALLADIUMPERP"], t0 + 15 * 3600)
        print(f"tape slice saved for {d}: {len(sl['KXPLATINUMPERP'])} Pt ticks; first ticks after 11:00Z spreads Pt {(a[2]-a[1])/((a[1]+a[2])/2)*1e4:.1f} bps, Pd {(b[2]-b[1])/((b[1]+b[2])/2)*1e4:.1f} bps")
        print("  tape-priced trade (sign from the candle m above): see the saved slice; entry/exit ticks:", a[0], b[0], c[0] if c else None, e[0] if e else None)
if not th: print("tape: no Thursday rows in the 24 h tape right now (run again after 2026-12-24 12:00Z and before 12-25 02:00Z, then every Thursday after 11:30Z)")
