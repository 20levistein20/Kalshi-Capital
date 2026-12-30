#!/usr/bin/env python3
"""P7 KXEIACRUDEW history study, part (3): the real close time, the last hour, and how thin the book is.
Pre-registration: research/notes/p7-eia-history-2026-12-30.md section 2 (3). Run: python3 -I research/notes/code/p7_eia_hist_lasthour.py
Sources, stated per number: 'hist' = hourly CANDLE frames (yb/ya = CLOSING best bid/ask of the hour, sizes 0, no depth; the newest frame of a 14:29/15:29 close
is the :00 candle, 29 minutes before the close, so the last 29 minutes are NOT in them); 'rec' = recorded frames (30-minute frames; DEC30 also every ~2 minutes
in its last 3 h) with DISPLAYED sizes. Read-only, deterministic."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p7_eia_hist_common as C  # noqa: E402

MARKS = (120, 60, 30, 10, 3)       # minutes before the close (recorded books)


def q(xs, p):
    xs = sorted(xs)
    return xs[int(p * (len(xs) - 1))] if xs else None


def main():
    weeks, series_file, prints = C.load()
    hm_vol = {}
    from engine import panel
    for mid, r in panel.history_markets(C.DATA).items():
        if r["m"].get("series") == C.SERIES:
            hm_vol[r["m"]["event"]] = hm_vol.get(r["m"]["event"], 0.0) + (r.get("vol") or 0.0)
    print("P7 KXEIACRUDEW history study, part 3: close time, last hour, thin book  (pre-registration research/notes/p7-eia-history-2026-12-30.md)\n")

    print("== A. THE REAL CLOSE TIME (market `close` field), the venue's settle time, and the release")
    print("   EIA publishes Wednesdays 10:30 ET = 14:30Z in EDT weeks and 15:30Z in EST weeks (from 2026-11-01). The `close` field is one minute earlier. `exp` in the ledger is the contract's LATEST expiry")
    print("   (7 days later), NOT the release (the pre-registration's remark 'exp = close + 1 min' was wrong; it is corrected here). settle = the venue's settle time of the rungs.")
    print(f"   {'event':<8} {'weekday':<4} {'close field':<12} {'settle':<12} {'settle-close':>12}  note")
    for w in weeks:
        import datetime
        wd = datetime.datetime.fromtimestamp(w.close, datetime.timezone.utc).strftime("%a")
        gap = (w.settle_ts - w.close) / 3600.0
        note = "DELAYED: ladder closed a day before the release" if w.delayed else ("Thursday close" if wd == "Thu" else "")
        print(f"   {w.label:<8} {wd:<4} {C.utc(w.close):<12} {C.utc(w.settle_ts):<12} {gap:>10.2f} h  {note}")
    print()

    print("== B. LAST HOUR ON THE CANDLE FRAMES (hist): the newest frame before the close, its quotes, and the volume")
    print("   usable = both sides quoted and spread <= 12c; 'tight' = spread <= 5c; vol = contracts: last frame's hour (volh), the last 3 frames, and the week (sum over rungs of lifetime volume, history markets file)")
    print(f"   {'event':<8} {'last ttc h':>10} {'rungs':>5} {'two-sided':>9} {'usable':>6} {'tight':>5} {'med spr':>7} {'max spr':>7} {'vol last h':>10} {'vol 3 h':>8} {'vol week':>9}")
    for w in weeks:
        if not w.frames["hist"]:
            continue
        ts = sorted(w.frames["hist"])
        last = [t for t in ts if t <= w.close]
        if not last:
            continue
        t = last[-1]
        rows = w.frames["hist"][t]
        two = [(k, r) for k, r in rows.items() if r["yb"] is not None and r["ya"] is not None]
        sp = sorted(r["ya"] - r["yb"] for _, r in two)
        use = [x for x in C.usable(rows)]
        tight = [x for x in use if x[2] <= 0.05 + 1e-9]
        v1 = sum((r.get("volh") or 0.0) for r in rows.values())
        v3 = sum((r.get("volh") or 0.0) for tt in last[-3:] for r in w.frames["hist"][tt].values())
        print(f"   {w.label:<8} {w.ttc(t):>10.2f} {len(rows):>5} {len(two):>9} {len(use):>6} {len(tight):>5} {C.fmt(sp[len(sp) // 2] if sp else None, '{:.2f}'):>7} {C.fmt(sp[-1] if sp else None, '{:.2f}'):>7} {v1:>10.0f} {v3:>8.0f} {hm_vol.get(w.ev, 0.0):>9.0f}")
    print("   (a frame lists only rungs that have a candle row that hour; 'rungs' = rungs present, not rungs listed on the venue.)\n")

    print("== C. THE CENTRE IN THE LAST HOURS (hist weeks): fit at 2 h, 6 h and at `last`, move between them, print")
    print(f"   {'event':<8} {'mu 6h':>8} {'mu 2h':>8} {'mu last':>8} {'|2h-6h|':>8} {'|last-2h|':>9} {'print':>8}  (usable fits only, spread <= 12c, >= 4 rungs)")
    mv1, mv2 = [], []
    for w in weeks:
        if not w.frames["hist"]:
            continue
        f6, f2, f0 = (C.fit_at(w, "hist", h) for h in (6, 2, 0))
        a = abs(f2["mu"] - f6["mu"]) if f2 and f6 else None
        b = abs(f0["mu"] - f2["mu"]) if f0 and f2 else None
        if a is not None:
            mv1.append(a)
        if b is not None:
            mv2.append(b)
        print(f"   {w.label:<8} {C.fmt(f6 and f6['mu'], '{:.2f}'):>8} {C.fmt(f2 and f2['mu'], '{:.2f}'):>8} {C.fmt(f0 and f0['mu'], '{:.2f}'):>8} {C.fmt(a, '{:.2f}'):>8} {C.fmt(b, '{:.2f}'):>9} {C.fmt(w.print_all, '{:.2f}'):>8}")
    print(f"   mean |move| 6h->2h {C.fmt(C.mean(mv1), '{:.2f}')} (n {len(mv1)}); 2h->last {C.fmt(C.mean(mv2), '{:.2f}')} (n {len(mv2)}) M bbl\n")

    print("== D. RECORDED BOOKS (DEC23: 30-minute frames; DEC30: also every ~2 minutes): displayed size and two-sided counts at fixed minutes before the close")
    print("   newest recorded frame at or before the mark, accepted if within 45 minutes before it (DEC23 has only the 30-minute frames: 'frame ttc min' shows how stale the frame is); size = displayed contracts at the best bid / best ask of rungs quoted on both sides;")
    print("   'tight' = spread <= 5c; 'deep10' = both displayed sizes >= 10 contracts; 'both>=1' = both displayed sizes >= 1 contract (a displayed size of 0.01 is dust: a rested fraction of a contract); 'mid band' = rungs with YES mid 10-90c")
    for w in weeks:
        if not w.frames["rec"]:
            continue
        print(f"-- {w.label} (close {C.utc(w.close)}; recorded frames {len(w.frames['rec'])}; print {C.fmt(w.print_all, '{:.1f}')})")
        print(f"   {'min':>4} {'frame ttc min':>13} {'rungs':>5} {'two-sided':>9} {'tight':>5} {'deep10':>6} {'both>=1':>7} {'mid band':>8} {'med spr':>7} {'bid size med/p10':>17} {'ask size med/p10':>17} {'fit mu (n,sd)':>18}")
        for mk in MARKS:
            cand = [t for t in w.frames["rec"] if t <= w.close - mk * 60 + 1e-6 and (w.close - mk * 60) - t <= 45 * 60]
            if not cand:
                print(f"   {mk:>4} {'no frame within 45 min before the mark':>13}")
                continue
            t = max(cand)
            rows = w.frames["rec"][t]
            two = {k: r for k, r in rows.items() if r["yb"] is not None and r["ya"] is not None and r["yb"] < r["ya"]}
            sp = sorted(r["ya"] - r["yb"] for r in two.values())
            tight = sum(1 for r in two.values() if r["ya"] - r["yb"] <= 0.05 + 1e-9)
            deep = sum(1 for r in two.values() if r["ybs"] >= 10 and r["yas"] >= 10)
            b1 = sum(1 for r in two.values() if r["ybs"] >= 1 and r["yas"] >= 1)
            band = sum(1 for r in two.values() if 0.10 <= (r["yb"] + r["ya"]) / 2 <= 0.90)
            bs = [r["ybs"] for r in two.values()]
            as_ = [r["yas"] for r in two.values()]
            u = C.usable(rows)
            fit = "-"
            if len(u) >= C.MIN_RUNGS:
                _, mu, sd = C.ladder_fit([(k, m) for k, m, _ in u])
                fit = f"{mu:.2f} ({len(u)},{sd:.1f})"
            print(f"   {mk:>4} {(w.close - t) / 60.0:>13.1f} {len(rows):>5} {len(two):>9} {tight:>5} {deep:>6} {b1:>7} {band:>8} {C.fmt(sp[len(sp) // 2] if sp else None, '{:.2f}'):>7} "
                  f"{(format(q(bs, 0.5), '.0f') + '/' + format(q(bs, 0.1), '.2f')) if bs else 'n/a':>17} {(format(q(as_, 0.5), '.0f') + '/' + format(q(as_, 0.1), '.2f')) if as_ else 'n/a':>17} {fit:>18}")
        ts = sorted(t for t in w.frames["rec"] if t <= w.close)
        lastt = ts[-1]
        rows = w.frames["rec"][lastt]
        print(f"   newest recorded frame at or before the close: {C.utc(lastt, '%H:%M:%SZ')} = {(w.close - lastt):.0f} s before the close, {len(rows)} rungs listed")
        tot = sum((r.get("vol") or 0.0) for r in rows.values())
        print(f"   lifetime volume over the rungs at that frame: {tot:.0f} contracts")
        # quotes by rung at the last frame
        print("   last frame rungs (strike: bid/ask, size bid x ask): " + "; ".join(
            f"{int(k)}: {r['yb'] if r['yb'] is not None else '-'}/{r['ya'] if r['ya'] is not None else '-'} {r['ybs']:g}x{r['yas']:g}" for k, r in sorted(rows.items())))
    print()
    print("== E. WHAT THESE SAY (read with the numbers above)")
    print("   The history frames are hourly CLOSING quotes with no size: they can show a spread and a mid, never what could be bought. The recorded frames are the only source of displayed size and cover two weeks.")


if __name__ == "__main__":
    main()
