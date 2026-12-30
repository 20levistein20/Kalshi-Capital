#!/usr/bin/env python3
"""P7 SCORING KIT: KXOILRIGS-26 (Baker Hughes US OIL rigs 'at the end of 2026', rungs 'at least K'; close 12-30 17:59Z) and the INVENTORY-707 forecast.  READ-ONLY.

  python3 -I research/notes/code/p7_scorekit_rigs1230.py [--print <Baker Hughes oil rig count of the print that settles it, typed with its source>]
  python3 -I research/notes/code/p7_scorekit_rigs1230.py --dry 1223        # reproduces the frozen conditional-fair numbers and the 12-23 K1 score

WHAT WAS FROZEN (INVENTORY-707 + research/notes/p7-rigs-scored-2026-12-23.md + research/notes/inventory-weekly-census-2026-12-22.md):
  * K3: 'the final print is logged against the pre-registered 478 and fair P(>=480); a single outcome neither confirms nor kills' (census: 'Final 2026 print:
    point 478 (comparator 476), ladder-implied median 476.6').
  * K1: 12/23 forecast 477, 80% interval 472-481, comparator no-change 476; 'two consecutive misses outside the interval (12/23 and the last 2026 print)
    reject the calm-regime noise assumption'.  The 12/23 print was 477 (inside), so K1 cannot fire on any 12/30 outcome.
  * K4: if the settlement row cannot be identified (final 2026 AOGR row is not the 12-30 print), void the probe rule.
  * The 12-23 scored note, section 5: with X = 477 and one print left, fair P(final >= 480) = 0.133 (2026 weekly noise, drift 0) and 0.216 (2024 noise, drift +1.17);
    (not in the rule) 0.200 / 0.157.  The probe rule did NOT fire, no probe was taken.
Only the 480 rung had a frozen probability.  Other rungs are scored with the SAME method (cond_fair with the same noise samples) and labelled DERIVED.
The print is not in the ledger: pass --print; the rung results alone give a 10-rig bracket.
"""
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p7_scorekit_common as C  # noqa: E402

EVENT = "KXOILRIGS-26"
SRC = {
    "research/ideas/INVENTORY-707.md": "1f4fa1eeae7e5bf9bb9ac2ebc78599ff9e0ce74660aa2c5c34b82d59ad11232c",
    "research/notes/p7-rigs-scored-2026-12-23.md": "ec179d44b20a87f839a9c9e2fccc553becf882e21bcb3aa1c6bfe9a2b63d6e05",
    "research/notes/inventory-weekly-census-2026-12-22.md": "1c66c45069934930a21815f48d997379a63c996c56b9f5853ffe75aa7a59b069",
    "research/notes/code/p7_rigs_postprint_fair.py": "bc4ebf83e21d17275c498f75121697145e12ad7f3ee837158a9054dc9f7f19c9",
}
# copied from research/notes/code/p7_rigs_postprint_fair.py (the sha above makes a change to the original visible)
Y2024_CHG = [1, -2, -2, 2, 0, 0, -2, 6, 3, -2, 6, -1, -3, 2, -2, 5, -5, -7, -3, 1, 0, -1, -4, -4, -3, -6, 0, -1, -1, 5, 0, 3, -2, 0, 0, 0, 5, 0, -4, -5, 2, 1, -2, -1, 0, -1, 1, -2, 5, 0, 1, 0][1:]
C26 = [1, -3, -5, 2, 1, 2, 3, 1, 6, 0, 6, 1, 0, 2, 4]
W24 = [c - st.mean(Y2024_CHG) for c in Y2024_CHG]
W26 = [c - st.mean(C26) for c in C26]
X1223 = 477
FROZEN = dict(point=478, comparators={"last print 477 (no-change from the 12-23 print)": 477, "census-note comparator 476": 476},
              interval=(472, 481), fair={"2026 noise, drift 0 (rule: c_buy)": 0.133, "2024 noise, drift +1.17 (rule: c_sell)": 0.216,
                                          "2026 noise, drift +1.17 (NOT in the rule)": 0.200, "2024 noise, drift 0 (NOT in the rule)": 0.157})


def cond_fair(X, noise, drift, K=480):
    """Same function as the frozen script, with the strike a parameter."""
    return sum(X + c + drift >= K for c in noise) / len(noise)


def derived(K):
    return {"2026 noise, drift 0 (rule: c_buy)": cond_fair(X1223, W26, 0.0, K), "2024 noise, drift +1.17 (rule: c_sell)": cond_fair(X1223, W24, 1.17, K),
            "2026 noise, drift +1.17 (NOT in the rule)": cond_fair(X1223, W26, 1.17, K), "2024 noise, drift 0 (NOT in the rule)": cond_fair(X1223, W24, 0.0, K)}


def reproduce():
    d = derived(480)
    ok = True
    print("  REPRODUCTION of the frozen fair P(final >= 480 | X = 477) from the embedded noise samples:")
    for k, v in FROZEN["fair"].items():
        good = abs(d[k] - v) < 0.0005
        ok &= good
        print(f"    {k:<44} frozen {v:.3f}  kit {d[k]:.3f}  {'REPRODUCED' if good else '!!! NOT REPRODUCED'}")
    return ok


def main():
    argv = sys.argv[1:]
    if "--dry" in argv:
        return dry()
    pr = C.typed(argv, "--print", "Baker Hughes US oil rig count", 100, 900, kind="int")      # a bad value = NOT SUPPLIED, never a crash
    C.banner("P7 SCORE KIT  KXOILRIGS-26  (Baker Hughes oil rigs, final 2026 print; INVENTORY-707 K1/K3/K4)")
    print("FROZEN FORECAST (hard-coded from the sources)")
    for p, h in SRC.items():
        C.check_note(p, h)
    print(f"  point forecast {FROZEN['point']} (K3); comparators {FROZEN['comparators']}; K1 80% interval {FROZEN['interval']} (stated for the 12/23 print)")
    reproduce()
    L = C.Ledger([EVENT])
    close = L.close_ts(EVENT)
    print(f"  close {C.utc(close)}; the print: Baker Hughes Wed 2026-12-30 about 18:00Z (13:00 ET; ONE third-party calendar only, finviz, per the 12-23 note; the 2025 table ends 12/30/2025)")
    print("  SETTLEMENT TIMING IS AMBIGUOUS (both readings): (a) the 12-30 print settles it, results appear shortly after 18:00Z; (b) the venue's expected expiration is 2027-01-07T15:00Z and the rules only say 'reported at the end of 2026':")
    print("  the settling row may be a later AOGR row (12/31 or the first 2027 week), in which case the 12-30 print is NOT the settle print (K4: void the probe rule).")
    print("\nSETTLEMENT")
    st_ = C.settled_status(L, EVENT, "12-30 ~18:00Z+ if the 12-30 print settles it; otherwise by 2027-01-07T15:00Z (venue expected expiration)")
    info = C.readiness(L, EVENT, close, "KXOILRIGS-26 (all rungs)")
    print("  NOTE: only rungs that trade are recorded; the 480 rung is the frozen one:", "RECORDED two-sided" if any(i.endswith("-480") and v[1] > 0 for i, v in info.items()) else "NOT two-sided")
    y = {C.strike_of(i): L.result(i) for i in L.rungs(EVENT) if L.result(i) is not None}
    if st_ == "NONE":
        print("\n  VERDICT: NOT YET SETTLED")
        return
    hi_yes, lo_no = L.bracket(EVENT)
    print(f"\n  RUNG BRACKET: highest YES 'at least' strike {hi_yes}, lowest NO strike {lo_no}  => final count in [{hi_yes}, {lo_no})")
    print("  K3 ('print vs the pre-registered 478'):")
    if pr is None:
        print("    --print not supplied: the point forecast cannot be scored from rung results alone (10-rig bracket)")
    else:
        inside = (hi_yes is None or pr >= hi_yes) and (lo_no is None or pr < lo_no)
        print(f"    print {pr} (typed by the runner; NOT from the ledger){'' if inside else '   !!! INCONSISTENT with the rung results: the ladder settled on a DIFFERENT print than the one typed (K4)'}")
        print(f"    error vs 478: {pr - FROZEN['point']:+d} (abs {abs(pr - FROZEN['point'])}); " + "; ".join(f"vs comparator {k}: abs error {abs(pr - v)} -> forecast {'BEAT' if abs(pr - 478) < abs(pr - v) else 'TIED' if abs(pr - 478) == abs(pr - v) else 'LOST TO'} it" for k, v in FROZEN["comparators"].items()))
        lo, hi = FROZEN["interval"]
        print(f"    K1: print inside 80% interval {FROZEN['interval']}: {'yes' if lo <= pr <= hi else 'NO (a miss)'}; K1 needs TWO consecutive misses and the 12/23 print (477) was inside, so K1 CANNOT fire (both readings of which interval applies)")
        print("    K3 verdict (frozen wording): 'a single outcome neither confirms nor kills' (n_eff = 1)")
    # rung scoring
    ks = sorted(y)
    fc = {}
    fc["FROZEN c_buy 0.133 @480"] = {480: 0.133} if 480 in y else {}
    fc["FROZEN c_sell 0.216 @480"] = {480: 0.216} if 480 in y else {}
    d_all = {k: derived(k) for k in ks}
    fc["DERIVED 2026 d0"] = {k: d_all[k]["2026 noise, drift 0 (rule: c_buy)"] for k in ks}
    fc["DERIVED 2024 d+1.17"] = {k: d_all[k]["2024 noise, drift +1.17 (rule: c_sell)"] for k in ks}
    mk, lines = C.market_benchmarks(L, EVENT, ks, close)
    print("\n  MARKET BEFORE THE CLOSE (per rung)")
    print("\n".join(lines))
    fc.update(mk)
    benches = tuple(m for m in mk if mk[m])
    if 480 in y:
        C.score_block("RUNG SCORES, the FROZEN rung T480 (P(final >= 480): frozen c_buy 0.133 / c_sell 0.216, derived columns and the market)", [480], y,
                      {k: {480: v[480]} for k, v in fc.items() if 480 in v}, {"T480 alone": [480]}, bench=benches)
    der = {k: v for k, v in fc.items() if k.startswith("DERIVED") or k in mk}
    C.score_block("RUNG SCORES, every rung with a result (DERIVED probabilities only: the frozen note has a probability for T480 only; far-from-the-print rungs score ~0 for everybody and flatter every mean)",
                  ks, y, {k: v for k, v in der.items() if v}, {"all rungs with a result": ks, "bracketing four": C.bracketing(ks, y)}, bench=benches)
    print("\n  VERDICT: K3 line above; no scalar pre-registered; the probe rule did not fire on 12-23, so there is no P&L to score.")


def dry():
    C.banner("P7 SCORE KIT DRY RUN: KXOILRIGS-26 frozen numbers and the 12-23 K1 score")
    for p, h in SRC.items():
        C.check_note(p, h)
    ok = reproduce()
    out = (C.ROOT / "research/notes/code/p7_rigs_postprint_fair.out.txt").read_text()
    line = next(ln for ln in out.splitlines() if ln.startswith("  477 "))
    print(f"  frozen output line for X = 477: '{line.strip()}'")
    g = [float(x) for x in line.replace("|", " ").split()[1:5]]
    d = derived(480)
    print(f"  kit  X = 477: {d['2026 noise, drift 0 (rule: c_buy)']:.3f} {d['2024 noise, drift +1.17 (rule: c_sell)']:.3f}  (frozen grid columns: 2026-noise d0, 2024-noise d+1.17, lower, higher)")
    print(f"  K1 on the 12/23 print: forecast 477, print 477 (Baker Hughes, 8 sources in the 12-23 note; NOT in the ledger), comparator 476: abs error 0 vs 1; inside 472-481: yes -> reproduces the note's 'beat no-change by 1 rig (exact hit)'")
    L = C.Ledger([EVENT])
    close = L.close_ts(EVENT)
    C.readiness(L, EVENT, close)
    print(f"  DRY RUN RESULT: frozen numbers {'REPRODUCED' if ok else 'DISCREPANCY'}; the ladder itself has no settled past event to rehearse on (first settlement is the one this kit scores)")
    print("  NOTE: the 12-23 note says the 480 rung is absent from data/snaps after 12-20 22:29Z (recorder gap); the ledger now holds it two-sided through the last frame (see readiness above)")


if __name__ == "__main__":
    main()
