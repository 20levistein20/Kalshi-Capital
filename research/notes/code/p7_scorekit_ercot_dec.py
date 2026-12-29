#!/usr/bin/env python3
"""P7 SCORING KIT: KXERCOTHOUM-01DEC26 (ERCOT Houston Hub, all-hours real-time average, December 2026; close 2027-01-01 05:59Z) and INVENTORY-717.  READ-ONLY.

  python3 -I research/notes/code/p7_scorekit_ercot_dec.py
  python3 -I research/notes/code/p7_scorekit_ercot_dec.py --dry nov     # the same scorer on the settled KXERCOTHOUM-01NOV26 (recorded mean vs the venue's print)

FROZEN (research/notes/p7-ercot-dec-mtd-freeze-2026-12-27.md, section 4, written 2026-12-27 ~12:20Z before any Dec 28-31 interval existed):
  1. T20 YES; T30, T35, T40, T50, T65, T100 all NO ('The Dec average will be above 20 and not above 30').
  2. Expected final Houston Hub mean 22-25.
  3. P(T30 YES) about 1%, P(T35) < 0.5%, P(T40) < 0.3% (judgement).  NO probability was stated for T20, T50, T65, T100.
  4. 'Score on settlement: one miss on any rung kills INVENTORY-717 per its own rule; also record the final recorded mean against Kalshi's settlement value.'
Rules (rules.json): simple average of all 2,976 15-min RT SPPs of Dec 1-31 (CPT), negatives count, equality -> No, first-published prices, resolves from >= 95% of intervals.
The recorder is engine/powerspp.py -> data/meta/power_spp.json (HB_HOUSTON column); this script only reads it.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p7_scorekit_common as C  # noqa: E402

SRC = {
    "research/notes/p7-ercot-dec-mtd-freeze-2026-12-27.md": "3bb354ea22479be9b7d56876c6e6a9f39624cba8754d76d3001277b0e46426fe",
    "research/notes/p7-ercot-dec-mtd-freeze-2026-12-27.out.txt": "8b00bd3cc3ee319e258b1a4263860ed3a20b8df6b2732781c29c74766b7ff454",
    "research/notes/code/p7_ercot_dec_mtd_freeze.py": "2b44e3783d59f5587c8a8aa779ea5c4daef2445fa4b547b62d02b19a577321d9",
    "research/ideas/INVENTORY-717.md": "c729c94d4cc1469edc425f1d5f71487fd19b56941554fe89c79c76c8ebf0d9ed",
}
COL = "HB_HOUSTON"
RUNGS = (20, 30, 35, 40, 50, 65, 100)
CALL = {20: 1, 30: 0, 35: 0, 40: 0, 50: 0, 65: 0, 100: 0}                  # frozen point calls (YES = 1)
P_FROZEN = {30: 0.01, 35: 0.005, 40: 0.003}                              # 'about 1%', '< 0.5%', '< 0.3%': the bounds are used as the probabilities (see READINGS)
EXPECTED_MEAN = (22.0, 25.0)
FREEZE_STATE = dict(days_from="2026-12-03", last_day="2026-12-27", last_label="0530", n=2326, total=56780.8, mean=24.411,
                    need={20: 4.21, 30: 50.00, 35: 72.89, 40: 95.78, 50: 141.57, 65: 210.24, 100: 370.49})     # the freeze .out.txt
EVENTS = {"dec": dict(event="KXERCOTHOUM-01DEC26", prefix="2026-12-", n_total=31 * 96),
          "nov": dict(event="KXERCOTHOUM-01NOV26", prefix="2026-11-", n_total=30 * 96 + 4)}      # Nov 1 2026 is the fall-back day (25 h = 100 intervals)


def month_values(prefix, i_col, maxday=None, minday=None, maxlabel=None):
    doc = json.load(open(C.DATA / "meta" / "power_spp.json"))
    vals, per_day, nulls = [], {}, 0
    for d in sorted(k for k in doc["days"] if k.startswith(prefix)):
        if (minday and d < minday) or (maxday and d > maxday):
            continue
        rows = doc["days"][d]
        got = []
        for lab in sorted(rows):
            if maxlabel and d == maxday and lab > maxlabel:
                continue
            v = rows[lab][i_col]
            if v is None:
                nulls += 1
            else:
                got.append(v)
        per_day[d] = len(got)
        vals += got
    return vals, per_day, nulls, doc


def main():
    argv = sys.argv[1:]
    key = argv[argv.index("--dry") + 1] if "--dry" in argv else "dec"
    S = EVENTS[key]
    dry = key != "dec"
    C.banner(f"P7 SCORE KIT  KXERCOTHOUM-01DEC26 (ERCOT Houston Hub Dec 2026)" if not dry else "P7 SCORE KIT DRY RUN: KXERCOTHOUM-01NOV26 (recorded month mean vs the venue's settlement print)")
    print("FROZEN FORECAST (hard-coded from the note)")
    for p, h in SRC.items():
        C.check_note(p, h)
    print("  calls: T20 YES; T30 T35 T40 T50 T65 T100 NO.  Expected final mean 22-25.  P(T30) ~0.01, P(T35) <0.005, P(T40) <0.003 (judgement; no probability stated for T20/T50/T65/T100)")
    doc0 = json.load(open(C.DATA / "meta" / "power_spp.json"))
    i = doc0["cols"].index(COL)
    if not dry:
        # reproduce the freeze state from the ledger (labels up to Dec 27 05:30, Dec 3 onward) and compare to the frozen output
        F = FREEZE_STATE
        v, pd, nl, _ = month_values("2026-12-", i, maxday=F["last_day"], minday=F["days_from"], maxlabel=F["last_label"])
        n, s = len(v), sum(v)
        miss = 2976 - n
        print(f"\n  FREEZE-STATE REPRODUCTION (Dec 3..Dec 27 up to label {F['last_label']}): ledger now holds n {n}, sum {s:.2f}, mean {s / n:.3f}; frozen output: n {F['n']}, sum {F['total']}, mean {F['mean']}")
        print(f"    {'REPRODUCED (no revision of those intervals)' if n == F['n'] and abs(s - F['total']) < 0.06 else '!!! DISCREPANCY: n or sum differs -> the recorder revised or re-read those intervals (the note flagged revision risk)'}")
        bad = False
        for K, nd in F["need"].items():
            got = (K * 2976 - s) / miss
            ok = abs(got - nd) < 0.006
            bad |= not ok
            print(f"    T{K:<4} missing-interval mean needed: frozen {nd:8.2f}  kit {got:8.2f}  {'REPRODUCED' if ok else '!!! DISCREPANCY'}")
        print(f"    rung-table reproduction: {'ALL REPRODUCED' if not bad else 'DISCREPANCY (see lines above)'}")
    # live month-to-date
    v, per_day, nulls, doc = month_values(S["prefix"], i)
    n, s = len(v), sum(v)
    N = S["n_total"]
    print(f"\n  RECORDER (data/meta/power_spp.json, {COL}; fetched {C.utc(doc['fetched'])}): {len(per_day)} days {min(per_day)}..{max(per_day)}, intervals {n}/{N} ({n / N:.2%}), nulls {nulls}, sum {s:.2f}, MTD mean {s / n:.4f}")
    short = {d: c for d, c in per_day.items() if c != 96}
    print(f"    days with other than 96 intervals: {short}")
    print(f"    rule: resolves from >= 95% of intervals = {0.95 * N:.0f}; coverage {'OK' if n >= 0.95 * N else 'BELOW 95%'}")
    miss = N - n
    if miss and not dry:
        print("    mean the MISSING intervals must average for each rung to be YES (frozen call in brackets):")
        for K in RUNGS:
            need = (K * N - s) / miss
            print(f"      T{K:<4} needs > {need:9.2f}   [{'YES' if CALL[K] else 'NO '}]")
    L = C.Ledger([S["event"]])
    close = L.close_ts(S["event"])
    print(f"\n  close {C.utc(close) if close else 'n/a'}; EXPECTED SETTLE: freeze note says 2027-01-01 ~06:00Z; precedent (KXERCOTHOUM-01NOV26: close 12-01 05:59Z, settled 12-01 16:15Z, +10.3 h) => about 2027-01-01 16:15Z. Run after 17:00Z.")
    print("\nSETTLEMENT")
    st = C.settled_status(L, S["event"], "2027-01-01 ~06:00Z (freeze note) or ~16:15Z (Nov precedent)")
    C.readiness(L, S["event"], close if close else 0, S["event"])
    if st == "NONE" and not dry:
        print("\n  VERDICT: NOT YET SETTLED")
        return
    y = {C.strike_of(j): L.result(j) for j in L.rungs(S["event"]) if L.result(j) is not None}
    pv = L.settle_value(S["event"])
    mean = s / n
    print(f"\n  KALSHI SETTLEMENT PRINT (panel.prints / settle_values): {pv}")
    print(f"  FINAL RECORDED MEAN (first-day check the note asked for): {mean:.4f} over {n}/{N} intervals" + ("" if n >= 0.95 * N else "   !!! BELOW the 95% rule: NOT a usable final mean, wait for the recorder to back-fill"))
    if pv is not None:
        d = mean - pv
        print(f"    recorded - print = {d:+.4f}  ({d / pv:+.3%}); the print has 2-dp resolution (+/-0.005): a gap above 0.005 is NOT rounding (RT reliability adders, true-up, DST or missing intervals are the candidates; the kit cannot say which)")
    print("  rung results vs the recorded mean (strictly above):")
    mism = False
    for K in sorted(y):
        impl = 1 if mean > K else 0
        flag = "" if impl == y[K] else "   !!! RECORDED MEAN IMPLIES THE OTHER SIDE"
        mism |= impl != y[K]
        print(f"    T{K:g}: venue {'YES' if y[K] else 'NO '}; recorded mean implies {'YES' if impl else 'NO '}{flag}")
    if dry:
        print(f"\n  DRY RUN RESULT: recorded Nov mean {mean:.4f} vs print {pv}: " + ("rung results all consistent" if not mism else "RUNG MISMATCH") + f"; the difference of {mean - (pv or mean):+.4f} is NOT reproduced to the cent")
        return
    ks = sorted(y)
    print("\n  SCORE A: the frozen point calls (the kill rule as written in the freeze note, section 4.4)")
    misses = []
    for K in RUNGS:
        if K not in y:
            print(f"    T{K}: no settlement result in the ledger (rung never recorded?)  call {'YES' if CALL[K] else 'NO'}")
            continue
        hit = y[K] == CALL[K]
        if not hit:
            misses.append(K)
        print(f"    T{K:<4} call {'YES' if CALL[K] else 'NO '}  result {'YES' if y[K] else 'NO '}  {'HIT' if hit else '*** MISS'}")
    lo, hi = EXPECTED_MEAN
    print(f"    expected final mean {lo}-{hi}: recorded {mean:.3f} -> {'INSIDE' if lo <= mean <= hi else 'OUTSIDE'}  (a forecast statement, not a kill rule)")
    unscored = [K for K in RUNGS if K not in y]
    print("\n  VERDICT READING 1 (freeze note 4.4, 'one miss on any rung kills INVENTORY-717'): " +
          (f"KILLED: miss on {misses}" if misses else ("ALL CALLS HIT -> INVENTORY-717 not killed by this event (n_eff = 1; alive)" if not unscored else f"no miss on the {len(y)} settled rungs; {unscored} have no result in the ledger: INCOMPLETE")))
    print("  VERDICT READING 2 (INVENTORY-717's own kill: a DECIDED rung that fails to settle as decided; 'decided' needs R_lo/R_hi = the hub's 5th/95th percentile daily mean over the previous 12 months, from day 22 on): "
          "the 12-month daily means are NOT in the ledger (power_spp.json starts 2026-10-18), so no Dec rung was ever formally 'decided' -> this event cannot kill 717 under its own rule; see p7_scorekit_inv717.py for the proxy dry run")
    print("  (both readings printed; reading 1 is the stricter and is the headline)")
    fc = {"FROZEN p (T30,T35,T40: bounds used as P)": {K: P_FROZEN[K] for K in P_FROZEN if K in y}}
    print("\n  SCORE B: Brier / log loss per rung (P(YES))")
    mk, lines = C.market_benchmarks(L, S["event"], ks, close)
    print("  MARKET BEFORE THE CLOSE (per rung)")
    print("\n".join(lines))
    fc.update(mk)
    sets = {"rungs with a frozen probability (T30,T35,T40)": [K for K in P_FROZEN if K in y]}
    C.score_block("RUNG SCORES", ks, y, {k: v for k, v in fc.items() if v}, sets, bench=tuple(m for m in mk if mk[m]))
    print("  READING of the frozen probabilities: '< 0.5%' and '< 0.3%' are UPPER BOUNDS and the bounds are used as the probabilities. On a NO outcome the bound is the least favourable value the note allows; on a YES outcome it is the most favourable (a YES on any NO call is a Reading-1 MISS regardless).")
    print("  no probability was frozen for T20, T50, T65, T100: those rungs are scored by Score A only.")


if __name__ == "__main__":
    main()
