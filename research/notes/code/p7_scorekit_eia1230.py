#!/usr/bin/env python3
"""P7 SCORING KIT: KXEIACRUDEW-26DEC30 (EIA weekly commercial crude, week ending 2026-12-25; close 12-30 15:29Z).  READ-ONLY.

  python3 -I research/notes/code/p7_scorekit_eia1230.py --api <API weekly commercial crude change, M bbl, signed, Tue 12-29 ~21:30Z>
  python3 -I research/notes/code/p7_scorekit_eia1230.py --dry 1223        # same scorer on the settled 12-23 event and its four frozen means

FROZEN SOURCE (everything in FROZEN below is typed from it, nothing else): research/notes/p7-eia1230-freeze-2026-12-26.md (section 2 and 3).
The note froze: the ladder fit at the 12-26 16:15:53Z frame (mu0 421.95, sd 3.60), the API model M0(b) = 423.309 + b * API (b 0.40, 0.486, 0.76; sd 3.9),
and three falsifiable statements (decided by the print L and the post-API ladder move).  It froze NO per-rung probability and NO single verdict string;
the per-rung probabilities below are the normal CDFs of the frozen (mean, sd), and every verdict line is a quote of the note's own wording.
The API number is NOT in the ledger: it must be typed in with --api (source and time to be recorded by whoever runs it); without it the M0 rows print 'API NOT SUPPLIED'.
Brier / log loss (probabilities clipped to [0.01, 0.99]) per rung, against the frozen probability AND against the market's last two-sided mid before the close;
the event is ONE independent observation (n_eff = 1): the rung means are a summary of that one print, not a sample.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p7_scorekit_common as C  # noqa: E402

EVENT = "KXEIACRUDEW-26DEC30"
NOTE = "research/notes/p7-eia1230-freeze-2026-12-26.md"
NOTE_SHA = "b6d74a4ebf95990e85cb2ca6b1cd7bcff3a274d45188dee4a43b4b2622a3a1e5"
FROZEN = dict(
    freeze_frame_ts="2026-12-26T16:15:53.111057Z",
    mids={418: 0.865, 420: 0.715, 421: 0.600, 422: 0.475, 423: 0.395},        # note section 2
    spreads={418: 0.01, 420: 0.03, 421: 0.08, 422: 0.09, 423: 0.05},
    mu0=421.95, sd0=3.60, rss=0.0006, base=423.309, betas=(0.40, 0.486, 0.76), sd_m0=3.9,
    band=7.2,                  # statement 1: 421.95 +/- 7.2 (2 sd of the fit)
    lo_frac=0.2, hi_frac=0.6, api_min=2.0, beta_ref=0.486,    # statement 2
    post_api_after="2026-12-29T22:00:00Z", print_utc="2026-12-30T15:30:00Z",
)
# dry-run spec: the four means the 12-23 notes froze (p7-eia-spr-scored-2026-12-23.md section 1) and the numbers that note REPORTED
DRY = {
    "1223": dict(
        event="KXEIACRUDEW-26DEC23", note="research/notes/p7-eia-spr-scored-2026-12-23.md", note_sha="895a907acd32bb1fac738beb779b852d38da5196103728f32c986bef70fe2a81",
        models={"judg 0.4": (423.49, 4.0), "hold 0.486": (423.71, 3.9), "pool 0.76": (424.39, 3.9), "frozen 0.79": (424.46, 3.9)},
        reported_brier4={"judg 0.4": 0.142, "hold 0.486": 0.136, "pool 0.76": 0.128, "frozen 0.79": 0.128},
        reported_brier3={"judg 0.4": 0.122, "hold 0.486": 0.120, "pool 0.76": 0.127, "frozen 0.79": 0.128},
        reported_market4=0.065, reported_market3=0.024, reported_last={420: 0.99, 422: 0.98, 423: 0.57, 424: 0.27},
        reported_L=423.309, strikes4=(420, 422, 423, 424), strikes3=(420, 422, 424)),
}


def fit(rungs):
    """The freeze script's own fit: least squares on mids of P(L > K), grid mean 400..460 step .05, sd 0.5..8.4 step .1."""
    best = None
    for mu in (x / 20.0 for x in range(8000, 9201)):
        for j in range(80):
            sd = 0.5 + 0.1 * j
            e = sum((1.0 - C.ncdf((k - mu) / sd) - p) ** 2 for k, p in rungs)
            if best is None or e < best[0]:
                best = (e, mu, sd)
    return best


def ladder_at(L, event, ts_sel, close, max_spread=None):
    """{K: (mid, spread)} for the frame chosen by ts_sel (a function over the sorted frame times), two-sided rungs only."""
    per = {}
    for i in L.rungs(event):
        for r in L.two_sided(i, close):
            per.setdefault(r[0], {})[C.strike_of(i)] = ((r[1] + r[2]) / 2.0, r[2] - r[1])
    cand = sorted(t for t, d in per.items() if len(d) >= 3)
    t = ts_sel(cand)
    if t is None:
        return None, None
    d = per[t]
    if max_spread is not None:
        d = {k: v for k, v in d.items() if v[1] <= max_spread}
    return t, d


EIA_CHANGE = None      # typed --eia-change: INFORMATION ONLY (cross-check of the ledger print L), never used in a score


def main():
    argv = sys.argv[1:]
    dry = None
    if "--dry" in argv:     # a missing or unknown dry-run key falls back to 1223, the only one defined
        nxt = argv[argv.index("--dry") + 1] if argv.index("--dry") + 1 < len(argv) else ""
        dry = nxt if nxt in DRY else "1223"
    api = C.typed(argv, "--api", "API weekly commercial crude change, M bbl", -30.0, 30.0, thousand_above=50.0)    # a bad value = NOT SUPPLIED, never a crash
    global EIA_CHANGE
    EIA_CHANGE = C.typed(argv, "--eia-change", "EIA Table 1 commercial crude (excl. SPR) change, M bbl", -30.0, 30.0, thousand_above=50.0)
    if dry:
        return dry_run(dry)
    if "--rehearse" in argv:      # the full live code path (statements 1-3, fits, rung scores) on the settled 12-23 event
        return run(REHEARSE, 2.484, rehearsal=True)
    return run(None, api)


# the 12-23 analogue of the 12-30 freeze: SAME code path, but mu0/sd0 are NOT frozen numbers (they are fitted to the last frame before the
# Tue 12-22 ~21:30Z API release) and the base is the 12-11 level 422.5 the 12-23 notes used; API +2.484 (p7-eia-crude-preregistered-2026-12-23.md)
REHEARSE = dict(event="KXEIACRUDEW-26DEC23", base=422.5, pre_api_before="2026-12-22T21:30:00Z", post_api_after="2026-12-22T22:00:00Z")


def run(R, api, rehearsal=False):
    F = dict(FROZEN)
    ev_id = EVENT if R is None else R["event"]
    C.banner(f"P7 SCORE KIT  {ev_id}  " + ("REHEARSAL on the settled 12-23 event (mu0 is FITTED, not frozen)" if rehearsal else "(EIA weekly commercial crude, week ending 2026-12-25)"))
    print("FROZEN FORECAST (hard-coded from the note; read-only kit, no value below is recomputed from outcomes)")
    C.check_note(NOTE, NOTE_SHA)
    print(f"  ladder at freeze {F['freeze_frame_ts']}: mids " + ", ".join(f"T{k} {p:.3f} ({F['spreads'][k]:.2f})" for k, p in F['mids'].items()))
    e, mu, sd = fit(sorted(F["mids"].items()))
    print(f"  fit of the frozen mids -> mean {mu:.2f} sd {sd:.2f} rss {e:.4f}   (note: mean {F['mu0']} sd {F['sd0']} rss {F['rss']})  "
          f"{'REPRODUCED' if abs(mu - F['mu0']) < 0.005 and abs(sd - F['sd0']) < 0.05 else '!!! NOT REPRODUCED'}")
    print(f"  frozen: mu0 {F['mu0']} (sd {F['sd0']}) = ladder-implied change {F['mu0'] - F['base']:+.2f} from {F['base']} (the 12-23 level, a sum of the author's, not a Table 1 read)")
    print(f"  M0(b) = {F['base']} + b x API, b in {F['betas']}, sd {F['sd_m0']}")
    L = C.Ledger([ev_id])
    close = L.close_ts(ev_id)
    print(f"  close {C.utc(close)}; print 2026-12-30 15:30Z; EXPECTED SETTLE about 16:20Z (the 12-23 event settled 16:18Z, 49 min after its 15:29Z close)")
    if R is not None:
        F["base"] = R["base"]
        t, dd = ladder_at(L, ev_id, lambda c: max([x for x in c if x <= C.ts_of(R["pre_api_before"])], default=None), close)
        _, F["mu0"], F["sd0"] = fit(sorted((k, v[0]) for k, v in dd.items()))
        F["band"] = 2 * F["sd0"]
        print(f"  REHEARSAL overrides: base {F['base']}, mu0 {F['mu0']:.2f} sd {F['sd0']:.2f} fitted on frame {C.utc(t)} rungs {sorted(dd)}; band +/-{F['band']:.2f}; post-API frames after {R['post_api_after']}")
        F["post_api_after"] = R["post_api_after"]
    else:
        t0 = C.ts_of(F["freeze_frame_ts"])
        tt, d = ladder_at(L, ev_id, lambda c: max([t for t in c if t <= t0 + 1e-6], default=None), close)
        if d:
            same = {k: round(v[0], 3) for k, v in d.items()} == F["mids"]
            e2, mu2, sd2 = fit(sorted((k, v[0]) for k, v in d.items()))
            print(f"  LEDGER CHECK: frame {C.utc(tt)} ({tt:.3f}) holds rungs {sorted(d)}; mids {'IDENTICAL to the note' if same else '!!! DIFFER from the note'}; refit mean {mu2:.2f} sd {sd2:.2f}")
        else:
            print("  LEDGER CHECK: no frame at or before the freeze time with 3 two-sided rungs (!!)")
    print("\nSETTLEMENT")
    st = C.settled_status(L, ev_id, "EIA WPSR 2026-12-30 15:30Z; ledger settle about 16:20Z")
    C.readiness(L, ev_id, close)
    if api is None:
        print("\n  API NOT SUPPLIED (--api): the M0 rows below are skipped; statement 2 cannot be evaluated.")
    else:
        print(f"\n  API supplied by the runner: {api:+.3f} M bbl (NOT from the ledger: record the source and release time next to the result)")
    tA, dA = ladder_at(L, ev_id, lambda c: min([t for t in c if t >= C.ts_of(F["post_api_after"])], default=None), close)
    tB, dB = ladder_at(L, ev_id, lambda c: max([t for t in c if t <= close], default=None), close)
    fits = {}
    for lab, t, dd in (("A first frame >= 12-29 22:00Z", tA, dA), ("B last frame <= close", tB, dB)):
        if dd:
            fits[lab] = (t, fit(sorted((k, v[0]) for k, v in dd.items())), dd)
    print("\n  LADDER FITS (the freeze script's own unfiltered rule: every rung with both sides quoted)")
    for lab, (t, (e, m, s), dd) in fits.items():
        print(f"    {lab}: frame {C.utc(t)}  rungs {sorted(dd)}  mean {m:.2f} sd {s:.2f} rss {e:.4f}  max spread {max(v[1] for v in dd.values()):.2f}")
        ok3 = sorted((k, v[0]) for k, v in dd.items() if v[1] <= 0.10)
        m3 = s3 = None
        if len(ok3) >= 3:
            _, m3, s3 = fit(ok3)
        print("       alt reading (only rungs with spread <= 0.10, NOT the frozen rule): " + ("too few rungs" if m3 is None else f"mean {m3:.2f} sd {s3:.2f}"))
    if st == "NONE":
        print("\n  VERDICT: NOT YET SETTLED")
        return
    ev = L.settle_value(ev_id)
    hi_yes, lo_no = L.bracket(ev_id)
    print(f"\n  PRINT L: settle_values 'v' = {ev}  (resolution 0.1); rung bracket: highest YES strike {hi_yes}, lowest NO strike {lo_no}  => L in ({hi_yes}, {lo_no}]")
    if ev is not None:
        print(f"  implied change from the author's 12-23 base {F['base']}: {ev - F['base']:+.3f} M bbl (the base is a sum of the author's, not a Table 1 read)")
        if EIA_CHANGE is not None:
            gap = (ev - F["base"]) - EIA_CHANGE
            print(f"  CROSS-CHECK (information only, not scored): typed EIA Table 1 change {EIA_CHANGE:+.3f} M bbl vs ledger-implied {ev - F['base']:+.3f}; difference {gap:+.3f} -> "
                  + ("consistent within 0.15 (the ledger print has 0.1 resolution)" if abs(gap) <= 0.15 else "!!! DIFFERENT by more than 0.15: check that the ledger print and the typed number are the same week and first print (the base 423.309 is the author's sum)"))
    elif EIA_CHANGE is not None:
        print(f"  typed EIA Table 1 change {EIA_CHANGE:+.3f} M bbl recorded (information only); the ledger holds no print value (settle_values) to cross-check yet")
    Lv = ev if ev is not None else (None if hi_yes is None or lo_no is None else (hi_yes + lo_no) / 2.0)
    if Lv is None:
        print("  no usable L yet")
        return
    lo, hi = F["mu0"] - F["band"], F["mu0"] + F["band"]
    s1 = lo <= Lv <= hi
    print(f"\n  STATEMENT 1 (note: 'If L is outside 421.95 +/- 7.2 the ladder centre was wrong by more than its own width'): band [{lo:.2f}, {hi:.2f}], L {Lv} -> "
          f"{'INSIDE: not falsified (one print cannot do better)' if s1 else 'OUTSIDE: the ladder centre was wrong by more than its own width'}")
    print("\n  STATEMENT 2 (note: if |mu_post - mu0| < 0.2 x |0.486 x API| on |API| >= 2.0 the ladder does NOT price the API quickly; if >= 0.6 x the lag is closed and 'the idea INVENTORY-704' is retired)")
    if api is None:
        print("    cannot be evaluated: --api missing")
    elif abs(api) < F["api_min"]:
        print(f"    |API| {abs(api):.3f} < {F['api_min']}: the note's test does not apply (no verdict)")
    else:
        ref = abs(F["beta_ref"] * api)
        lo_t, hi_t = F["lo_frac"] * ref, F["hi_frac"] * ref
        m0 = F["base"] + F["beta_ref"] * api
        sgn_m0 = 1 if m0 - F["mu0"] > 0 else -1
        print(f"    thresholds: 0.2 x |0.486 x API| = {lo_t:.3f}; 0.6 x = {hi_t:.3f}; M0(0.486) = {m0:.2f}, mu0 = {F['mu0']:.2f}")
        for lab, (t, (e, m, s), dd) in fits.items():
            d = m - F["mu0"]
            readings = (("ABSOLUTE |d|", abs(d)), ("SIGNED toward M0(0.486)", d * sgn_m0), ("SIGNED in the sign of API", d * (1 if api > 0 else -1)))
            for rl, mv in readings:
                v = ("LADDER DOES NOT PRICE THE API QUICKLY (a bot buying the M0 side has something to test; n=1)" if mv < lo_t
                     else "LAG CLOSED: the idea is retired" if mv >= hi_t else "BETWEEN 0.2x and 0.6x: no verdict")
                print(f"    frame {lab[:1]}: mu_post {m:.2f}, d = {d:+.2f}; reading {rl}: move {mv:+.3f} -> {v}")
        print("    AMBIGUITIES (all readings printed, none preferred): (i) 'mu_post' = first frame after 12-29 ~22:00Z (A) or the last frame before the print (B);")
        print("    (ii) 'moves by' = absolute, signed toward M0, or signed with the API's sign; (iii) the note says INVENTORY-704 is retired, but research/ideas/INVENTORY-704.md is the SPR-persistence idea")
        print("    (status: rejected); no idea file about the API lag was found, so the kit cannot say which idea 'retired' refers to.")
    print("\n  STATEMENT 3 (note: score |L - mu_post| versus |L - M0(b)| for each b; one print separates nothing, n_eff = 1)")
    for lab, (t, (e, m, s), dd) in fits.items():
        print(f"    |L - mu_post({lab[:1]})| = {abs(Lv - m):.2f}")
    if api is not None:
        for b in F["betas"]:
            m0 = F["base"] + b * api
            print(f"    |L - M0(b={b})| = {abs(Lv - m0):.2f}   (M0 {m0:.2f}, sd {F['sd_m0']})")
    print(f"    |L - mu0 (pre-API ladder)| = {abs(Lv - F['mu0']):.2f}")
    y = {}
    for i in L.rungs(ev_id):
        r = L.result(i)
        if r is not None:
            y[C.strike_of(i)] = r
    ks = sorted(y)
    fc = {"pre-API mu0": {k: C.p_above(k, F["mu0"], F["sd0"]) for k in ks}}
    if api is not None:
        for b in F["betas"]:
            fc[f"M0 b={b}"] = {k: C.p_above(k, F["base"] + b * api, F["sd_m0"]) for k in ks}
    for lab, (t, (e, m, s), dd) in fits.items():
        fc[f"ladder fit {lab[:1]}"] = {k: C.p_above(k, m, s) for k in ks}
    mk, lines = C.market_benchmarks(L, ev_id, ks, close)
    print("\n  MARKET BEFORE THE CLOSE (per rung)")
    print("\n".join(lines))
    fc.update(mk)
    C.score_block("RUNG SCORES (per rung, then event means)", ks, y, fc, bench=tuple(mk))
    print("\n  VERDICT (frozen wording): statements 1-3 above. The note pre-registered NO single scalar verdict, no seat and no trade; n_eff = 1: this is 'a data point toward the >= 8 live pairs the 12-23 note asked for, not a verdict'.")


def dry_run(key):
    S = DRY[key]
    C.banner(f"P7 SCORE KIT DRY RUN: {S['event']} against the four frozen means of the 12-23 notes")
    C.check_note(S["note"], S["note_sha"])
    L = C.Ledger([S["event"]])
    close = L.close_ts(S["event"])
    st = C.settled_status(L, S["event"], "n/a (dry run on a past event)")
    C.readiness(L, S["event"], close)
    ev = L.settle_value(S["event"])
    hi_yes, lo_no = L.bracket(S["event"])
    print(f"  print (settle_values v) {ev}; the 12-23 note's own sum {S['reported_L']}; bracket ({hi_yes}, {lo_no}]")
    y = {C.strike_of(i): L.result(i) for i in L.rungs(S["event"]) if L.result(i) is not None}
    ks = sorted(y)
    fc = {n: {k: C.p_above(k, mu, sd) for k in ks} for n, (mu, sd) in S["models"].items()}
    mk, lines = C.market_benchmarks(L, S["event"], ks, close)
    print("\n".join(lines))
    fc.update(mk)
    trade = mk["MARKET last"]
    sets = {"note's 4 rungs T420/422/423/424": list(S["strikes4"]), "note's 3 rungs T420/422/424": list(S["strikes3"]), "all scored rungs": ks}
    out = C.score_block("RUNG SCORES", ks, y, fc, sets, bench=tuple(mk))
    print("\n  REPRODUCTION CHECK against the numbers the 12-23 note REPORTED (tolerance 0.0015 on a 3-dp figure):")
    ok_all = True
    for lab, rep in (("note's 4 rungs T420/422/423/424", S["reported_brier4"]), ("note's 3 rungs T420/422/424", S["reported_brier3"])):
        for n, v in rep.items():
            got = out[(lab, "MARKET last")][n][0]
            ok = abs(got - v) <= 0.0015
            ok_all &= ok
            print(f"    {lab:<34} {n:<12} reported {v:.3f}  kit {got:.4f}  {'REPRODUCED' if ok else '!!! DISCREPANCY ' + format(got - v, '+.4f')}")
    for lab, v in (("note's 4 rungs T420/422/423/424", S["reported_market4"]), ("note's 3 rungs T420/422/424", S["reported_market3"])):
        for nm in ("MARKET last", "MARKET mid", "MARKET mid<=10c"):
            if nm not in out.get((lab, nm), {}):
                print(f"    {lab:<34} {nm:<15} not scorable on this set (no two-sided mid with spread <= 10c on every rung)")
                continue
            got = out[(lab, nm)][nm][0]
            note = "" if nm == "MARKET last" else "  (NOT the note's metric: the note scored the connector's LAST TRADE, not a mid; shown because the kit's pre-registered benchmark is the last two-sided mid)"
            print(f"    {lab:<34} {nm:<15} reported {v:.3f} (connector 'last' at 22:25Z)  kit {got:.4f}  " + (('REPRODUCED' if abs(got - v) <= 0.0015 else '!!! DISCREPANCY ' + format(got - v, '+.4f')) if nm == "MARKET last" else 'differs ' + format(got - v, '+.4f')) + note)
    print("    the note's last prices vs the ledger's last frame `last` field:", {k: (S['reported_last'][k], trade.get(k)) for k in S['reported_last']})
    print(f"  DRY RUN RESULT: model Brier rows {'ALL REPRODUCED' if ok_all else 'HAVE A DISCREPANCY (see above)'}")


if __name__ == "__main__":
    main()
