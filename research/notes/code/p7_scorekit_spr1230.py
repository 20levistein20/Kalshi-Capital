#!/usr/bin/env python3
"""P7 SCORING KIT: KXSPRLVL-26DEC30 (EIA Table 1 'Strategic Petroleum Reserve', week ending 2026-12-25; close 12-30 15:29Z).  READ-ONLY.

  python3 -I research/notes/code/p7_scorekit_spr1230.py [--level <Table 1 SPR level, M bbl, first print, typed by the runner with its source>]
  python3 -I research/notes/code/p7_scorekit_spr1230.py --dry 1223         # same scorer on the settled KXSPRLVL-26DEC23 and its 12-21 pre-registration

WHAT WAS FROZEN (and what was NOT).  No note froze per-rung probabilities for the 12-30 SPR ladder.  What the notes froze for it:
  * p7-eia-spr-scored-2026-12-23.md section 4: INVENTORY-704's full kill condition 'also requires the next two weekly levels to sit within 0.3 of
    last-draw persistence: next test the week ending 12-25 (KXSPRLVL-26DEC30)'; section 7.4: 'the persistence view of ~3.7 draw/wk to January then a taper ...
    A ladder bot needs a prior sd of 0.35, not 0.8'.  Last level 259.4; the EIA 12-23 print's draw was 3.66 (the DOE Monday figure 3.708).
  * research/ideas/INVENTORY-704.md kill: 'Rejected if the 12-23 SPR print is in (259, 260] and the next two weekly levels also sit within 0.3 of last-draw
    persistence; or if draws are not persistent (changes of draw > 1.0M in 3 of 6 weeks)'.   (Leg 1 = week ending 12-25, leg 2 = week ending 01-01, EIA 01-06.)
  * p7-spr-draw-series-2026-12-23.md section 1-2: the weekly draw series and 'since the 11-06 regime shift sd of the change of draw 0.35'.
Rung probabilities below are therefore DERIVED by this kit (normal around the persistence centre), printed under every centre/sd reading; they are not a frozen
forecast.  The level L is NOT in the ledger for SPR (settle_values holds only the EIA crude print): pass --level, else the rung results give a bracket only.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p7_scorekit_common as C  # noqa: E402

EVENT = "KXSPRLVL-26DEC30"
SRC = {
    "research/notes/p7-eia-spr-scored-2026-12-23.md": "895a907acd32bb1fac738beb779b852d38da5196103728f32c986bef70fe2a81",
    "research/notes/p7-spr-draw-series-2026-12-23.md": "02250073d4e9a3d63b7e027c9263e2aea3631131dd80983c6381976fdde3de55",
    "research/ideas/INVENTORY-704.md": "04ab5a4043383429f49c05bd7340424bb1f644bc2edcd3cf4842e325e4c80104",
}
LAST_LEVEL = 259.4            # week ending 12-18, EIA 12-23 print (note section 0; level rounded to 0.1)
LEVEL_1211 = 263.1            # week ending 12-11 (note section 0 cross-check)
CENTRES = {                   # the readings of 'last-draw persistence' (A is primary: the 12-23 note calls the EIA print's draw 3.66 'the print')
    "A  259.4 - 3.66  (EIA 12-23 print draw)": LAST_LEVEL - 3.66,
    "B  259.4 - 3.708 (DOE Monday figure)": LAST_LEVEL - 3.708,
    "C  259.4 - 3.7   (12-21 pre-registered draw)": LAST_LEVEL - 3.7,
    "D  263.1 - 2 x 3.66 (avoids the rounded 259.4)": LEVEL_1211 - 2 * 3.66,
}
SDS = {"0.35 (note 7.4: the prior to use)": 0.35, "0.8 (the superseded 12-21 value)": 0.8}
BAND = 0.3
DRAWS = [("11-06", 2.65), ("11-13", 3.17), ("11-20", 2.90), ("11-27", 3.01), ("12-04", 3.39), ("12-11", 3.96), ("12-18", 3.71)]   # draw-series note section 1
DRAW_1218_EIA = 3.66
DRY = {"1223": dict(event="KXSPRLVL-26DEC23", note="research/notes/p7-spr-eia-ladders-2026-12-21.md", note_sha="434914b4c16b0a336271eb6b1e3db70e4498965d15c07b5f3783e733ed827d73", mean=259.4, sd=0.8,
                    typed={259: 0.67, 260: 0.21}, level=259.4,
                    reported={"model T259 (0.69)": 0.095, "model T259 (0.67)": 0.109, "model T260 (0.23)": 0.051, "model T260 (0.21)": 0.044,
                              "market T259": 0.008, "market T260": 0.001}, reported_last={259: 0.91, 260: 0.03})}


def band_verdict(lo, hi, centre):
    a, b = centre - BAND, centre + BAND
    if lo is not None and hi is not None and lo >= a and hi <= b:
        return "WITHIN"
    if hi is not None and hi <= a or lo is not None and lo >= b:
        return "OUTSIDE"
    return "UNDECIDABLE"


def main():
    argv = sys.argv[1:]
    if "--dry" in argv:
        nxt = argv[argv.index("--dry") + 1] if argv.index("--dry") + 1 < len(argv) else ""
        return dry(nxt if nxt in DRY else "1223")
    global EVENT
    level = C.typed(argv, "--level", "SPR level, M bbl (Table 1)", 150.0, 450.0, thousand_above=1000.0)     # a bad value = NOT SUPPLIED, never a crash
    if "--rehearse" in argv:       # exercise the full live code path on the settled 12-23 event (frozen centres are the 12-30 ones: numbers are NOT a score)
        EVENT, level = "KXSPRLVL-26DEC23", 259.4
        print("REHEARSAL: live code path on KXSPRLVL-26DEC23 with level 259.4; the centres/bands below are the 12-30 ones, so verdict lines are mechanics only")
    C.banner(f"P7 SCORE KIT  {EVENT}  (SPR level, week ending 2026-12-25; EIA 12-30 15:30Z)")
    print("FROZEN SOURCES")
    for p, h in SRC.items():
        C.check_note(p, h)
    print("  PERSISTENCE CENTRES (last level 259.4 minus the last draw; NOT stored as rung probabilities by any note):")
    for k, v in CENTRES.items():
        print(f"    {k}: {v:.3f}   leg-1 band [{v - BAND:.3f}, {v + BAND:.3f}]")
    print("  sd readings:", ", ".join(SDS))
    print("  CAUTION (not blind vs the market): DOE publishes the SPR level the Monday BEFORE the EIA print (12-28 ~14:40Z; p7-spr-draw-series note section 3), so the ladder's last quotes already contain it.")
    L = C.Ledger([EVENT])
    close = L.close_ts(EVENT)
    print(f"  close {C.utc(close)}; EXPECTED SETTLE about 16:20Z 12-30 (the 12-23 SPR event settled 16:19Z); the venue lists expected expiration 2027-01-06T17:00Z")
    print("\nSETTLEMENT")
    st = C.settled_status(L, EVENT, "EIA WPSR 2026-12-30 15:30Z; ledger settle about 16:20Z")
    info = C.readiness(L, EVENT, close)
    print("  SPARSE-LADDER WARNING: the recorder keeps only the rungs that trade; 12 rungs T254-T265 are listed, the ledger holds " + ", ".join(i.rsplit('-', 1)[1] for i in info) + ". Rung scores below rest on THOSE rungs and on their last two-sided frame, not on a path.")
    if st == "NONE":
        print("\n  VERDICT: NOT YET SETTLED")
        return
    ks_all = [(i, C.strike_of(i)) for i in L.rungs(EVENT)]
    y = {k: L.result(i) for i, k in ks_all if L.result(i) is not None}
    hi_yes, lo_no = L.bracket(EVENT)
    print(f"\n  RUNG BRACKET from results: highest YES strike {hi_yes}, lowest NO strike {lo_no}  => L in ({hi_yes}, {lo_no}]   (rungs with a result: {sorted(y)})")
    if level is not None:
        print(f"  LEVEL supplied by the runner: {level} (NOT from the ledger: record the source, 'Table 1 current week column', next to the result)")
        if (hi_yes is not None and level <= hi_yes) or (lo_no is not None and level > lo_no):
            print("  !!! the supplied level is INCONSISTENT with the rung results (the ledger and the runner disagree): do not score until resolved")
        lo = hi = level
    else:
        lo, hi = hi_yes, lo_no
        print("  no --level given: the persistence band can only be judged from the bracket above")
    print("\n  LEG 1 of the INVENTORY-704 persistence clause: 'level within 0.3 of last-draw persistence'")
    verdicts = {}
    for k, c in CENTRES.items():
        v = band_verdict(lo, hi, c)
        verdicts[k] = v
        print(f"    centre {k[0]} {c:.3f}: {v}" + (f"  (|L - centre| = {abs(level - c):.3f})" if level is not None else ""))
    vs = set(verdicts.values())
    if len(vs) == 1:
        v = vs.pop()
        print("    ALL CENTRE READINGS AGREE: " + {"WITHIN": "WITHIN 0.3 -> leg 1 MET (the persistence half of INVENTORY-704's rejection holds for one of two weeks; leg 2, week ending 01-01, EIA 01-06, still to come)",
                                                   "OUTSIDE": "OUTSIDE 0.3 -> leg 1 NOT MET (INVENTORY-704's persistence clause fails this week; the idea file already says status: rejected, the 12-23 note called its rejection provisional on this clause)",
                                                   "UNDECIDABLE": "UNDECIDABLE from the rung bracket: rerun with --level"}[v])
    else:
        print("    !!! READINGS DISAGREE (" + ", ".join(f"{k[0]}={v}" for k, v in verdicts.items()) + "): report all of them, none is preferred")
    # change-of-draw clause
    print("\n  CLAUSE 2 of INVENTORY-704: 'draws are not persistent (changes of draw > 1.0M in 3 of 6 weeks)'")
    if level is None:
        print("    needs --level (the new draw = 259.4 - L)")
    else:
        newd = LAST_LEVEL - level
        for lab, d1218 in (("12-18 draw 3.71 (series note)", 3.71), ("12-18 draw 3.66 (EIA print)", DRAW_1218_EIA)):
            seq = [d for _, d in DRAWS[:-1]] + [d1218, newd]
            ch = [seq[i] - seq[i - 1] for i in range(1, len(seq))][-6:]
            n = sum(1 for c in ch if abs(c) > 1.0)
            print(f"    [{lab}] new draw {newd:.3f}; last six changes of draw " + " ".join(f"{c:+.2f}" for c in ch) + f" -> {n} of 6 exceed 1.0: " + ("NOT PERSISTENT (clause fires)" if n >= 3 else "persistent (clause does not fire)"))
    # rung scoring
    ks = sorted(y)
    fc = {}
    for ck, c in CENTRES.items():
        fc[f"{ck[0]} sd0.35"] = {k: C.p_above(k, c, 0.35) for k in ks}
    fc["A sd0.8"] = {k: C.p_above(k, list(CENTRES.values())[0], 0.8) for k in ks}
    mk, lines = C.market_benchmarks(L, EVENT, ks, close)
    print("\n  MARKET BEFORE THE CLOSE (per rung)")
    print("\n".join(lines))
    fc.update(mk)
    C.score_block("RUNG SCORES (derived persistence probabilities vs market; n_eff = 1 event)", ks, y, fc, bench=tuple(mk))
    print("\n  VERDICT STRINGS: the leg-1 line and clause-2 line above. The notes pre-registered NO Brier threshold for this event and NO seat: n_eff = 1.")


def dry(key):
    S = DRY[key]
    C.banner(f"P7 SCORE KIT DRY RUN: {S['event']} against the 12-21 pre-registration (mean {S['mean']}, sd {S['sd']}; typed P(>259) 0.67, P(>260) 0.21)")
    C.check_note(S["note"], S["note_sha"])
    L = C.Ledger([S["event"]])
    close = L.close_ts(S["event"])
    C.settled_status(L, S["event"], "n/a (dry run)")
    C.readiness(L, S["event"], close)
    print(f"  settlement print in settle_values: {L.settle_value(S['event'])}  (SPR level prints are NOT stored by the engine; the level 259.4 comes from the 12-23 note)")
    y = {C.strike_of(i): L.result(i) for i in L.rungs(S["event"]) if L.result(i) is not None}
    ks = sorted(y)
    fc = {"normal(259.4,0.8)": {k: C.p_above(k, S["mean"], S["sd"]) for k in ks}}
    fc["typed 0.67/0.21"] = {k: v for k, v in S["typed"].items() if k in ks}
    mk, lines = C.market_benchmarks(L, S["event"], ks, close)
    print("\n".join(lines))
    fc.update(mk)
    sets = {"T259,T260 (the note's two rungs)": [259, 260], "all scored rungs": ks}
    out = C.score_block("RUNG SCORES", ks, y, fc, sets, bench=tuple(mk))
    print("\n  REPRODUCTION CHECK against the 12-23 note (section 4):")
    p = fc["normal(259.4,0.8)"]
    chk = [("model T259 (0.69)", C.brier(p[259], y[259])), ("model T260 (0.23)", C.brier(p[260], y[260])),
           ("model T259 (0.67)", C.brier(0.67, y[259])), ("model T260 (0.21)", C.brier(0.21, y[260]))]
    ok = True
    for n, v in chk:
        r = S["reported"][n]
        good = abs(v - r) <= 0.0015
        ok &= good
        print(f"    {n:<20} reported {r:.3f}  kit {v:.4f}  {'REPRODUCED' if good else '!!! DISCREPANCY ' + format(v - r, '+.4f')}")
    for k in (259, 260):
        lt = mk["MARKET last"].get(k)
        rep = S["reported_last"][k]
        b = C.brier(rep, y[k])
        print(f"    note's market T{k} last {rep}: Brier {b:.3f} (reported {S['reported']['market T%d' % k]:.3f}); ledger last-trade field in the last frame holding the rung: {lt}  (mid before close: {mk['MARKET mid'].get(k)})")
    print(f"  DRY RUN RESULT: model rows {'REPRODUCED' if ok else 'DISCREPANCY'}; the MARKET rows cannot be reproduced from the ledger when the last frame holding the rung is older than the print (see the age printed above)")


if __name__ == "__main__":
    main()
