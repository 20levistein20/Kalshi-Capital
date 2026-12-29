#!/usr/bin/env python3
"""P7 SCORING KIT: INVENTORY-717 pre-registered 'decided rung' test for monthly power ladders (KXERCOTHOUM, Houston Hub).  READ-ONLY.

  python3 -I research/notes/code/p7_scorekit_inv717.py [--rlohi <json {"R_lo":..,"R_hi":..,"source":..}>] [--months 2026-11,2026-12,2027-01,2027-02]

FROZEN (research/ideas/INVENTORY-717.md 'Pre-registered test' and 'Kill condition'):
  2. For each monthly power event, from day 22 on, once a day at the first tick after 14:00Z, compute MTD, f = d/N, and the worst case of the remaining days
     R_lo / R_hi = the hub's 5th and 95th percentile DAILY mean over the previous 12 months (fetched by the quant; NOT in the ledger).  A rung K is DECIDED YES if
     f*MTD + (1-f)*R_lo > K, DECIDED NO if f*MTD + (1-f)*R_hi < K.
  3. Score: for every decided rung the quote at that tick against 1.00 / 0.00 and, at settlement, the hit rate; count EVENTS, not rungs; report n_events, how many
     decided rungs were quoted at 0.90 or worse for the decided side, and the net of fee at the touch.
  4. Seat only if >= 5 independent hub-months show >= 3c net carry on decided rungs with 0 misses (a miss = the decided side losing).  One miss kills it.
  Kill: by January and February combined (six hub-months) fewer than 3 decided rungs are quoted 2c or more away from certainty, or any decided rung fails to settle as decided.
INPUT GAP: the 12-month R_lo/R_hi are not in the ledger (data/meta/power_spp.json starts 2026-10-18).  Without --rlohi this script uses a PROXY (5th/95th percentile of the
daily means the ledger holds before the month starts) and says so on every line: the proxy run is a dry run of the mechanics, NOT the registered test.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p7_scorekit_common as C  # noqa: E402

SRC = {"research/ideas/INVENTORY-717.md": "c729c94d4cc1469edc425f1d5f71487fd19b56941554fe89c79c76c8ebf0d9ed"}
MONTHS = {"2026-11": ("KXERCOTHOUM-01NOV26", 30 * 96 + 4), "2026-12": ("KXERCOTHOUM-01DEC26", 31 * 96),
          "2027-01": ("KXERCOTHOUM-01JAN27", 31 * 96), "2027-02": ("KXERCOTHOUM-01FEB27", 28 * 96)}
NDAYS = {"2026-11": 30, "2026-12": 31, "2027-01": 31, "2027-02": 28}
COL = "HB_HOUSTON"
EXPECT = {"2026-11": "settled 2026-12-01 16:15Z", "2026-12": "2027-01-01 ~06:00Z per the freeze note, ~16:15Z by the Nov precedent", "2027-01": "about 2027-02-01 16:15Z (Nov precedent)",
          "2027-02": "about 2027-03-01 16:15Z (Nov precedent)"}


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, max(0, int(math.ceil(q * len(xs))) - 1))]


def fee_pc(p, c=100):
    return math.ceil(round(0.07 * c * p * (1 - p) * 100, 9)) / 100 / c


def daily_means(doc, i):
    out = {}
    for d, rows in doc["days"].items():
        v = [r[i] for r in rows.values() if r[i] is not None]
        if len(rows) >= 92 and v:
            out[d] = sum(v) / len(v)
    return out


def quotes(event, month):
    """{rung id: [(ts, yb, ya, src)]}: recorded frames plus Kalshi's hourly history frames (closing quotes) for the part before the first recorded frame."""
    rows = {}
    pre = "K:" + event + "-"
    t0 = C.ts_of(month + "-01T00:00:00Z")
    first_rec = None
    for fr in C.panel.frames(C.DATA, start=t0 - 86400):
        first_rec = first_rec or fr["ts"]
        for m in fr["markets"]:
            if m["id"].startswith(pre) and m.get("yb") is not None and m.get("ya") is not None:
                rows.setdefault(m["id"], []).append((fr["ts"], m["yb"], m["ya"], "recorded"))
    for fr in C.panel.history_frames(C.DATA, start=t0, end=(first_rec or t0 + 40 * 86400)):
        for m in fr["markets"]:
            if m["id"].startswith(pre) and m.get("yb") is not None and m.get("ya") is not None and (first_rec is None or fr["ts"] < first_rec):
                rows.setdefault(m["id"], []).append((fr["ts"], m["yb"], m["ya"], "history (hourly closing quote)"))
    for v in rows.values():
        v.sort()
    return rows


def main():
    argv = sys.argv[1:]
    months = argv[argv.index("--months") + 1].split(",") if "--months" in argv else list(MONTHS)
    rl = json.load(open(argv[argv.index("--rlohi") + 1])) if "--rlohi" in argv else None
    C.banner("P7 SCORE KIT  INVENTORY-717 decided-rung test (Houston Hub monthly ladders)")
    for p, h in SRC.items():
        C.check_note(p, h)
    doc = json.load(open(C.DATA / "meta" / "power_spp.json"))
    i = doc["cols"].index(COL)
    dm = daily_means(doc, i)
    print(f"  power_spp.json: {len(dm)} complete days {min(dm)}..{max(dm)} (fetched {C.utc(doc['fetched'])})")
    if rl:
        print(f"  R_lo/R_hi SUPPLIED: {rl} (sha256 of the file: {C.hashlib.sha256(Path(argv[argv.index('--rlohi') + 1]).read_bytes()).hexdigest()})  -> REGISTERED INPUT (if the source is the previous-12-month daily means)")
    else:
        print("  R_lo/R_hi: NOT SUPPLIED -> PROXY from the ledger's own daily means before each month (NOT the registered 12-month input): every number below is a dry run of the mechanics")
    outc = C.panel.outcomes(C.DATA)
    summ = []
    for month in months:
        if month not in MONTHS:
            continue
        event, N = MONTHS[month]
        nd = NDAYS[month]
        prior = [v for d, v in dm.items() if d < month + "-01"]
        if rl:
            R_lo, R_hi, tag = rl["R_lo"], rl["R_hi"], "registered input"
        elif len(prior) >= 10:
            R_lo, R_hi, tag = pct(prior, 0.05), pct(prior, 0.95), f"PROXY from {len(prior)} prior daily means"
        else:
            print(f"\n  {month}: only {len(prior)} prior daily means in the ledger: R_lo/R_hi cannot even be proxied")
            continue
        days = sorted(d for d in dm if d.startswith(month))
        allv = {d: [r[i] for r in doc["days"][d].values() if r[i] is not None] for d in doc["days"] if d.startswith(month)}
        rungs = sorted((k for k in outc if k.startswith("K:" + event + "-")), key=C.strike_of)
        q = quotes(event, month)
        rungs_q = sorted(set(rungs) | set(q), key=C.strike_of)
        settled = {k: int(round(outc[k][0])) for k in rungs}
        print(f"\n  === {month}  {event}  N {N}  R_lo {R_lo:.2f} R_hi {R_hi:.2f} ({tag}); rungs {[C.strike_of(k) for k in rungs_q]}; settled rungs {len(settled)}; quoted rungs {len(q)}")
        decided = {}
        for dd in range(22, nd):
            day = f"{month}-{dd:02d}"
            known = [d for d in allv if d < day and len(allv[d]) >= 92]
            n_known = sum(len(allv[d]) for d in known)
            if not n_known:
                continue
            mtd = sum(sum(allv[d]) for d in known) / n_known
            f = n_known / N
            t14 = C.ts_of(day + "T14:00:00Z")
            line = f"    day {dd:>2}: MTD {mtd:6.2f} f {f:.3f}  "
            for k in rungs_q:
                K = C.strike_of(k)
                lo_f, hi_f = f * mtd + (1 - f) * R_lo, f * mtd + (1 - f) * R_hi
                st = "Y" if lo_f > K else ("N" if hi_f < K else "-")
                qq = next((r for r in q.get(k, []) if r[0] >= t14 and r[0] < t14 + 86400), None)
                if st != "-" and qq:
                    price = qq[2] if st == "Y" else 1 - qq[1]
                    line += f" T{K:g}:{st}@{price:.2f}"
                    decided.setdefault(k, []).append((day, st, price, qq[3]))
                elif st != "-":
                    line += f" T{K:g}:{st}@n/q"
                    decided.setdefault(k, []).append((day, st, None, None))
                else:
                    line += f" T{K:g}:-"
            print(line)
        n_dec = len(decided)
        miss = [k for k, v in decided.items() if k in settled and any((s == "Y") != bool(settled[k]) for _, s, _, _ in v)]
        far2 = [k for k, v in decided.items() if any(p is not None and 1 - p >= 0.02 - 1e-9 for _, _, p, _ in v)]
        le90 = [k for k, v in decided.items() if any(p is not None and p <= 0.90 + 1e-9 for _, _, p, _ in v)]
        carry3 = [k for k, v in decided.items() if any(p is not None and (1 - p) - fee_pc(p) >= 0.03 - 1e-9 for _, _, p, _ in v)]
        done = len(settled) > 0
        print(f"    SUMMARY {month}: rungs ever decided {n_dec}; quoted >= 2c from certainty on a decided day {sorted(C.strike_of(k) for k in far2)}; quoted at 0.90 or worse {sorted(C.strike_of(k) for k in le90)}; "
              f">= 3c net of the 100-lot fee at the touch {sorted(C.strike_of(k) for k in carry3)}; settled: {'yes' if done else 'NOT YET SETTLED (expected ' + EXPECT[month] + ')'}; "
              f"decided rungs that settled the other way (MISS): {sorted(C.strike_of(k) for k in miss) if done else 'n/a'}")
        summ.append((month, done, n_dec, len(far2), len(carry3), len(miss), bool(rl)))
    print("\n  VERDICT STRINGS (pre-registered):")
    ev_ok = [s for s in summ if s[1] and s[4] > 0 and s[5] == 0]
    misses = sum(s[5] for s in summ if s[1])
    print(f"    Seat clause ('>= 5 independent hub-months with >= 3c net carry and 0 misses'): {len(ev_ok)} of 5 so far -> " + ("NOT MET" if len(ev_ok) < 5 else "MET") + "  [months counted: " + ", ".join(s[0] for s in ev_ok) + ("" if rl else "; counted on the PROXY R, not the registered input") + "]")
    print(f"    One-miss clause ('one miss kills it'): misses so far {misses} -> " + ("KILLED" if misses else "no kill yet"))
    far = sum(s[3] for s in summ if s[0] in ("2027-01", "2027-02") and s[1])
    print(f"    Kill clause 1 ('by January and February combined (six hub-months) fewer than 3 decided rungs quoted 2c+ from certainty'): Jan+Feb decided rungs quoted 2c+ away: {far}")
    print("      READING (a) literal: six hub-months can never exist (the fund records only the Houston monthly ladder), so the clause is not evaluable; READING (b): evaluate on Jan+Feb Houston only, once both have settled.")
    print("    ALL of the above rest on " + ("the registered R_lo/R_hi input." if rl else "the PROXY R_lo/R_hi: this run is NOT the registered test."))


if __name__ == "__main__":
    main()
