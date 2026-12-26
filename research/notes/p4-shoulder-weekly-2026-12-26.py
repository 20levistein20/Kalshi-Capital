#!/usr/bin/env python3
"""P4 shoulder replication on the AAA WEEKLY ladders (KXAAAGASW, KXDIESELW), 2026-12-26.

Read-only (data/ through engine.panel; scripts/cell.py imported, never edited). Writes only the four cell.md files
next to this script, through cell.py's own --out. Run from the repo root:
    python3 research/notes/p4-shoulder-weekly-2026-12-26.py > research/notes/p4-shoulder-weekly-2026-12-26.out.txt
Nothing here is tuned: band 10-25c, NO, spread <= 5c, windows 0.5-1.5 h and 1.5-3 h, fixed before the first run.
"""
import collections
import math
import statistics
import sys
import time

sys.path.insert(0, "scripts")
sys.path.insert(0, ".")
import cell                      # noqa: E402  (scripts/cell.py, read only)
from _common import DATA         # noqa: E402
from engine import panel         # noqa: E402

NOTE = "research/notes/p4-shoulder-weekly-2026-12-26"
DAILY = ["KXAAAGASD", "KXDIESELD"]
WEEKLY = ["KXAAAGASW", "KXDIESELW"]
BAND = (10.0, 25.0)


def hr(t):
    print("\n" + "=" * 100 + "\n" + t + "\n" + "=" * 100)


def verdict_of(argv):
    """Run cell.py exactly as the CLI would (it writes --out), return the study dict, print its verdict line whole."""
    res = cell.main(argv)
    return res


# ---------------------------------------------------------------- (1) and (2): cell.py runs, quoted whole
def part_cell_runs():
    runs = [
        ("1a WEEKLY, 0.5-1.5 h (pre-registered #1; the mirror YES 75-90 is in the same report)",
         ["--series", "KXAAAGASW,KXDIESELW", "--band", "10-25", "--side", "no", "--h", "0.5-1.5", "--placebo", "KXWTI",
          "--tried", "4", "--out", NOTE + ".h05-15.cell.md"]),
        ("1b WEEKLY, 1.5-3 h (pre-registered #2; horizons table 2,3,6 because 1 h is outside this window)",
         ["--series", "KXAAAGASW,KXDIESELW", "--band", "10-25", "--side", "no", "--h", "1.5-3", "--horizons", "2,3,6",
          "--placebo", "KXWTI", "--tried", "4", "--out", NOTE + ".h15-3.cell.md"]),
        ("2a POOLED daily+weekly, 0.5-1.5 h (tried 5: the four above + this pool)",
         ["--series", "KXAAAGASD,KXDIESELD,KXAAAGASW,KXDIESELW", "--band", "10-25", "--side", "no", "--h", "0.5-1.5",
          "--placebo", "KXWTI", "--tried", "5", "--out", NOTE + ".pooled-h05-15.cell.md"]),
        ("2b POOLED daily+weekly, 1.5-3 h (tried 6)",
         ["--series", "KXAAAGASD,KXDIESELD,KXAAAGASW,KXDIESELW", "--band", "10-25", "--side", "no", "--h", "1.5-3",
          "--horizons", "2,3,6", "--placebo", "KXWTI", "--tried", "6", "--out", NOTE + ".pooled-h15-3.cell.md"]),
    ]
    import io
    import contextlib
    out = {}
    for title, argv in runs:
        hr(title)
        print("python3 scripts/cell.py " + " ".join(argv))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            res = cell.main(argv)
        txt = buf.getvalue()
        for ln in txt.splitlines():
            if ln.startswith("**Verdict"):
                print(ln)
        keep = False
        for ln in txt.splitlines():
            if ln.startswith("## Per series") or ln.startswith("## The pool by") or ln.startswith("## The same pool"):
                keep = True
            elif ln.startswith("## Recorded") or ln.startswith("## Entry"):
                keep = False
            if keep:
                print(ln)
        r = res["recorded"]
        print(f"recorded books: {r['events']} events on {r['n']} close days (cell.py recorded-books section)")
        out[title[:2]] = res
    return out


# ---------------------------------------------------------------- helpers over the same cell, event level
def cell_events(series, window, side="no", band=BAND, max_spread=5.0, mirror=False):
    results = cell.binary(panel.outcomes(DATA))
    wins = {"main": window}
    hist = cell.collect(panel.history_frames(DATA), results, series, wins)
    return cell.events_of(hist["main"], band, side, max_spread, mirror=mirror)


def part_overlap(window=(0.5, 1.5)):
    hr(f"2c. Is the weekly day an independent day? window {window[0]}-{window[1]} h, NO 10-25c")
    d = cell_events(DAILY, window)
    w = cell_events(WEEKLY, window)
    dd = {}
    for e in d:
        dd.setdefault(e["day"], []).append(e)
    print("weekly events in the cell (event, close day, rungs, mean mid, net c, daily events the same close day):")
    wdays = []
    for e in w:
        same = dd.get(e["day"], [])
        wdays.append(e["day"])
        print(f"  {e['event']:<24} {e['day']} rungs {e['rungs']} mid {e['mid']:.1f}c net {e['net']:+.2f}c | "
              f"daily same day: {[(x['series'], round(x['net'], 2)) for x in same] or 'none'}")
    wd = sorted(set(wdays))
    shared = [x for x in wd if x in dd]
    print(f"weekly close days in the cell: {len(wd)}; of them also a DAILY cell day: {len(shared)}; "
          f"weekly-only days: {len(wd) - len(shared)} ({[x for x in wd if x not in dd]})")
    print("The weekly and the daily that close on the same Monday 04:59Z settle on the SAME AAA print, so a shared "
          "day is the same bet seen twice, not a second sample.")
    days_d = cell.by_day(d)
    days_all = cell.by_day(d + w)
    print(f"daily alone      : {cell.stats([v for _, v in days_d])['n']} days, mean "
          f"{cell.stats([v for _, v in days_d])['mean']:+.2f}c, t {cell.stats([v for _, v in days_d])['t']:.2f}")
    sa = cell.stats([v for _, v in days_all])
    print(f"daily + weekly   : {sa['n']} days, mean {sa['mean']:+.2f}c, t {sa['t']:.2f}  (the pool cell.py prints)")
    only = [v for dday, v in cell.by_day(w) if dday not in dd]
    print(f"weekly-only days : {len(only)} days, values {[round(v, 2) for v in only]}")
    # what the pooled mean on shared days looks like when the weekly is averaged into the daily
    for day in shared:
        a = [round(x["net"], 2) for x in dd[day]]
        b = [round(x["net"], 2) for x in w if x["day"] == day]
        print(f"  shared day {day}: daily nets {a} vs weekly nets {b}")
    return d, w


# ---------------------------------------------------------------- (3) minimum detectable effect
def phi_inv(p):
    # Acklam-free: bisection on erf
    lo, hi = -10.0, 10.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if 0.5 * (1 + math.erf(mid / math.sqrt(2))) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def t_crit(df, p=0.95):
    """One-sided t critical value by bisection on the t CDF (numerical integration free: use incomplete beta)."""
    def cdf(x):
        v = df
        xx = v / (v + x * x)
        ib = betainc(v / 2, 0.5, xx)
        return 1 - 0.5 * ib if x > 0 else 0.5 * ib
    lo, hi = 0.0, 50.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if cdf(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def betainc(a, b, x):
    # regularised incomplete beta by continued fraction (Numerical Recipes)
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    front = math.exp(lbeta + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * _cf(a, b, x) / a
    return 1 - front * _cf(b, a, 1 - x) / b


def _cf(a, b, x):
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 400):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
    return h


def binom_pmf(n, k, p):
    return math.comb(n, k) * p ** k * (1 - p) ** (n - k)


def part_mde(d, w):
    hr("3. Minimum detectable effect, and what a null here would mean")
    days_d = [v for _, v in cell.by_day(d)]
    sd = statistics.stdev(days_d)
    mean_d = statistics.fmean(days_d)
    print(f"Daily cell (55 close days on candles): mean {mean_d:+.2f}c, sd of the day {sd:.1f}c (this sd is what a "
          f"weekly day is assumed to have: the same trade, the same -85c loss, the same +15c win).")
    za, zb = phi_inv(0.95), phi_inv(0.80)
    print(f"One-sided test, alpha 0.05, power 0.80. MDE = (t_crit + z_power) * sd / sqrt(n); t_crit with n-1 d.f.")
    cases = [("weekly cell as it is: close days in the cell, 0.5-1.5 h", len({e['day'] for e in w})),
             ("weekly cell as it is: events, 0.5-1.5 h", len(w)),
             ("ceiling: every weekly event of one series has a rung (17)", 17),
             ("ceiling if the weekly ladders trade 34 events (both series, independent): not credible, same prints", 34)]
    for name, n in cases:
        tc = t_crit(n - 1) if n > 1 else float("inf")
        mde = (tc + zb) * sd / math.sqrt(n)
        z_power = 1 - 0.5 * (1 + math.erf((tc - mean_d / (sd / math.sqrt(n))) / math.sqrt(2)))
        print(f"  n = {n:>2} ({name}): t_crit {tc:.2f}, MDE {mde:5.1f}c a contract; power to detect the DAILY point "
              f"estimate {mean_d:+.2f}c = {z_power:.0%}")
    # the loss is a rare event: a count-based reading is more honest than the t of 5 numbers
    h = [e for e in d]
    hit = sum(e["hit"] * e["rungs"] for e in h) / sum(e["rungs"] for e in h)
    mid = sum(e["mid"] * e["rungs"] for e in h) / sum(e["rungs"] for e in h) / 100
    print(f"\nCount reading. The trade loses when the rung hits. Daily cell: YES hit rate {hit:.3f} vs the mid {mid:.3f} "
          f"(that gap is the whole claimed edge: H1 hit ~{hit:.2f}, H0 hit ~{mid:.2f}).")
    p1, p0 = hit, mid
    n_w = len(w)
    k_w = sum(1 for e in w if e["hit"] > 0)
    print(f"Weekly cell: {n_w} events ({sum(e['rungs'] for e in w)} rungs), {k_w} with a rung that hit.")
    lr = binom_pmf(n_w, k_w, p1) / binom_pmf(n_w, k_w, p0)
    print(f"  likelihood ratio H1:H0 for {k_w} hit(s) in {n_w} events = {lr:.2f} (1 = no information; "
          f"P(0 hits in {n_w}) is {binom_pmf(n_w, 0, p1):.2f} under H1 and {binom_pmf(n_w, 0, p0):.2f} under H0)")
    for n in (7, 17, 34, 60, 100):
        best = None
        for k in range(n + 1):
            alpha = sum(binom_pmf(n, j, p0) for j in range(0, k + 1))
            if alpha <= 0.05:
                best = k
        pw = sum(binom_pmf(n, j, p1) for j in range(0, (best if best is not None else -1) + 1))
        print(f"  n = {n:>3} events: reject H0 (hit rate {p0:.2f}) if hits <= {best}; power if the true rate is {p1:.2f}: "
              f"{pw:.0%}")
    # simulate the day-level t from the actual two-point shape
    return sd


# ---------------------------------------------------------------- (4) tradability of the weekly ladder
def last_frames(series, wins):
    """{series,event: {window: (ts, rows)}} newest frame in each window; rows = every market of the event in it
    (no result needed: this is about quotes, not outcomes)."""
    got = {}
    for fr in panel.history_frames(DATA):
        ts = fr["ts"]
        per = {}
        for m in fr["markets"]:
            if m.get("series") in series and (m.get("strike") or {}).get("type") == "greater":
                c = m["close"]
                if c > ts:
                    per.setdefault((m["series"], m["event"], c), []).append(m)
        for (s, ev, c), rows in per.items():
            h = (c - ts) / 3600.0
            for w, (lo, hi) in wins.items():
                if lo <= h <= hi:
                    cur = got.setdefault((s, ev), {}).get(w)
                    if cur is None or ts > cur[0]:
                        got[(s, ev)][w] = (ts, rows, c)
    return got


def tradability(series, label):
    wins = {"0.5-1.5h": (0.5, 1.5), "1.5-3h": (1.5, 3.0)}
    got = last_frames(series, wins)
    events = sorted({(s, e) for (s, e) in got})
    allev = collections.defaultdict(set)
    for fr in panel.history_markets(DATA).values():
        m = fr["m"]
        if m["series"] in series and (m.get("strike") or {}).get("type") == "greater":
            allev[m["series"]].add(m["event"])
    print(f"\n{label}: events ever listed in history: " + ", ".join(f"{s} {len(v)}" for s, v in sorted(allev.items())))
    for wn in wins:
        listed, quoted, band, band5, spreads_b, spreads_all = [], [], [], [], [], []
        ev_q = ev_b = ev_b5 = ev_tot = 0
        for (s, e), dd in got.items():
            if wn not in dd:
                continue
            ev_tot += 1
            rows = dd[wn][1]
            q = [m for m in rows if m.get("yb") is not None and m.get("ya") is not None and 0 < m["yb"] < m["ya"] < 1]
            b = [m for m in q if 10 <= (m["yb"] + m["ya"]) * 50 < 25]
            b5 = [m for m in b if round((m["ya"] - m["yb"]) * 100, 6) <= 5 + 1e-9]
            listed.append(len(rows)); quoted.append(len(q)); band.append(len(b)); band5.append(len(b5))
            spreads_b += [round((m["ya"] - m["yb"]) * 100) for m in b]
            spreads_all += [round((m["ya"] - m["yb"]) * 100) for m in q]
            ev_q += bool(q); ev_b += bool(b); ev_b5 += bool(b5)
        med = lambda x: statistics.median(x) if x else float("nan")
        print(f"  window {wn}: events with a frame {ev_tot}; with >=1 two-sided quoted rung {ev_q}; with >=1 rung in "
              f"10-25c {ev_b}; with >=1 in band AND spread<=5c {ev_b5}")
        print(f"     per event median: rungs in the frame {med(listed):.0f}, two-sided quoted {med(quoted):.0f} "
              f"(max {max(quoted) if quoted else 0}); total band rungs {sum(band)}, of which spread<=5c {sum(band5)}")
        if spreads_b:
            s = sorted(spreads_b)
            print(f"     band-rung spreads (c): n {len(s)}, median {statistics.median(s):.0f}, mean {statistics.fmean(s):.1f}, "
                  f"min {s[0]}, max {s[-1]}, share >5c {sum(1 for x in s if x > 5) / len(s):.0%}; all quoted rungs "
                  f"(any price) median spread {statistics.median(spreads_all):.0f}c")
    return got


def part_tradable():
    hr("4. Is the weekly ladder tradable in the last hour? (hourly candle closes; size unknown)")
    tradability(WEEKLY, "WEEKLY KXAAAGASW + KXDIESELW")
    tradability(["KXAAAGASW"], "  of which gas weekly")
    tradability(["KXDIESELW"], "  of which diesel weekly")
    tradability(DAILY, "DAILY KXAAAGASD + KXDIESELD (for scale)")
    # the weekly ladder at the last frame: where are the quoted rungs?
    got = last_frames(WEEKLY, {"w": (0.5, 1.5)})
    mids = []
    for (s, e), dd in got.items():
        for m in dd["w"][1]:
            if m.get("yb") is not None and m.get("ya") is not None and 0 < m["yb"] < m["ya"] < 1:
                mids.append((m["yb"] + m["ya"]) * 50)
    if mids:
        ext = sum(1 for x in mids if x < 10 or x >= 90)
        print(f"\nWeekly two-sided quoted rungs at the last hourly frame: {len(mids)}; {ext} of them ({ext / len(mids):.0%}) "
              f"sit at <10c or >=90c (already decided); {sum(1 for x in mids if 10 <= x < 25)} in 10-25c; "
              f"{sum(1 for x in mids if 75 < x <= 90)} in 75-90c.")


# ---------------------------------------------------------------- (5) recorded frames
def part_recorded():
    hr("5. Recorded frames only (panel.frames, fine=True): AAA weekly + daily rungs, last 1.5 h, NO-able 10-25c")
    A = WEEKLY + DAILY
    nf = n = 0
    days = set()
    seen_fine_days = set()
    perm = {}          # market id -> best row info
    ev_close = {}
    best = {}          # (series, event) -> newest frame in the window
    anyrung = collections.defaultdict(list)
    first = last = None
    for fr in panel.frames(DATA, fine=True):
        n += 1
        ts = fr["ts"]
        first = first or ts
        last = ts
        days.add(time.strftime("%Y-%m-%d", time.gmtime(ts)))
        if fr.get("fine"):
            nf += 1
            seen_fine_days.add(time.strftime("%Y-%m-%d", time.gmtime(ts)))
        for m in fr["markets"]:
            if m.get("series") not in A or (m.get("strike") or {}).get("type") != "greater":
                continue
            c = m["close"]
            h = (c - ts) / 3600.0
            ev_close[(m["series"], m["event"])] = c
            if not 0 < h <= 1.5:
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or not 0 < yb < ya < 1:
                continue
            mid = (yb + ya) * 50
            spread = (ya - yb) * 100
            rec = {"ts": ts, "h": h, "id": m["id"], "mid": mid, "spread": spread, "ybs": m.get("ybs") or 0.0,
                   "yas": m.get("yas") or 0.0, "fine": bool(fr.get("fine")), "event": m["event"], "series": m["series"]}
            anyrung[(m["series"], m["event"])].append(rec)
    print(f"frames read: {n} (fine frames: {nf}; days with fine frames: {sorted(seen_fine_days) or 'NONE'}); recorded days "
          f"{sorted(days)[0]}..{sorted(days)[-1]}; first {time.strftime('%F %TZ', time.gmtime(first))}, "
          f"last {time.strftime('%F %TZ', time.gmtime(last))}")
    if not nf:
        print("!! NO near-close (fine) frames exist in this checkout of data/ (data/fine absent, status.py says 0 days). "
              "Everything below is the 30-minute recorded frames only, so 'the last 1.5 h' holds about 3 frames per event "
              "at best and the minute of an entry cannot be named.")
    print("events of these series closing inside the recorded span (last close seen):")
    spanend = last
    ev_rows = []
    for (s, e), c in sorted(ev_close.items(), key=lambda kv: kv[1]):
        recs = anyrung.get((s, e), [])
        inb = [r for r in recs if 10 <= r["mid"] < 25]
        inb5 = [r for r in inb if r["spread"] <= 5 + 1e-9]
        ev_rows.append((s, e, c, recs, inb, inb5))
    byser = collections.defaultdict(lambda: [0, 0, 0, 0, 0])
    for s, e, c, recs, inb, inb5 in ev_rows:
        closed = c <= spanend
        st = byser[s]
        st[0] += 1
        st[1] += closed
        st[2] += bool(recs)
        st[3] += bool(inb)
        st[4] += bool(inb5)
    print("| series | events seen | already closed | with a two-sided quote in the last 1.5 h | with a 10-25c rung | with a 10-25c rung, spread<=5c |")
    print("|---|---|---|---|---|---|")
    for s in A:
        st = byser[s]
        print(f"| {s} | {st[0]} | {st[1]} | {st[2]} | {st[3]} | {st[4]} |")
    print("\nPer event with a 10-25c rung in the last 1.5 h (frames are ~30 min apart; `ybs` = contracts bid on YES = "
          "offered to a NO taker at 1-yb; the paper engine fills about half of what is displayed):")
    print("| series | event | closed? | frames in band | rungs | mid range | spread c (min/max) | NO size displayed (min/median/max) |")
    print("|---|---|---|---|---|---|---|---|")
    sizes_all = []
    for s, e, c, recs, inb, inb5 in ev_rows:
        if not inb:
            continue
        sz = [r["ybs"] for r in inb]
        sizes_all += sz
        print(f"| {s} | {e} | {'yes' if c <= spanend else 'no'} | {len({r['ts'] for r in inb})} | {len({r['id'] for r in inb})} | "
              f"{min(r['mid'] for r in inb):.1f}-{max(r['mid'] for r in inb):.1f}c | "
              f"{min(r['spread'] for r in inb):.0f}/{max(r['spread'] for r in inb):.0f} | "
              f"{min(sz):.0f}/{statistics.median(sz):.0f}/{max(sz):.0f} |")
    if sizes_all:
        so = sorted(sizes_all)
        print(f"\nAll band observations: {len(so)}; displayed NO size median {statistics.median(so):.0f}, p10 {so[int(.1 * (len(so) - 1))]:.0f}, "
              f"min {so[0]:.0f}, max {so[-1]:.0f}.")
    for fam, ser in (("WEEKLY", WEEKLY), ("DAILY", DAILY)):
        rr = [(s, e, c, recs, inb, inb5) for (s, e, c, recs, inb, inb5) in ev_rows if s in ser]
        ne = len(rr)
        nb = sum(1 for x in rr if x[4])
        nb5 = sum(1 for x in rr if x[5])
        sz5 = sorted(r["ybs"] for x in rr for r in x[5])
        print(f"{fam}: {ne} events seen, {nb} with a 10-25c rung quoted in the last 1.5 h, {nb5} of them with spread<=5c"
              + (f"; displayed size at those quotes median {statistics.median(sz5):.0f}, min {sz5[0]:.0f}, max {sz5[-1]:.0f}"
                 if sz5 else ""))
    print("\nSettled recorded events with a 10-25c <=5c rung (so a recorded result exists) are in cell.py's recorded-books "
          "section; see the .cell.md files: it prints the number of events and the size.")


def main():
    print(f"P4 weekly shoulder replication, run {time.strftime('%F %TZ', time.gmtime())}; data tip: "
          f"{time.strftime('%F %TZ', time.gmtime(max(fr['ts'] for fr in panel.frames(DATA, start=None, end=None))))}"
          if False else f"P4 weekly shoulder replication, run {time.strftime('%F %TZ', time.gmtime())}")
    part_cell_runs()
    d, w = part_overlap()
    part_mde(d, w)
    part_tradable()
    part_recorded()


if __name__ == "__main__":
    main()
