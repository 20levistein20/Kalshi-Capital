#!/usr/bin/env python3
"""P7 KXEIACRUDEW history study, part (1) + the print table: ladder-implied mean/sd vs the print, per horizon; z; weekly change vs naive.
Pre-registration: research/notes/p7-eia-history-2026-12-30.md (section 1 and 2 (1)). Run: python3 -I research/notes/code/p7_eia_hist_centre.py
Read-only, deterministic, no clock. Sources: 'hist' = hourly CANDLE closing quotes (size 0), 'rec' = recorded frames (displayed size)."""
import datetime
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p7_eia_hist_common as C  # noqa: E402
from scipy.stats import chi2  # noqa: E402

HS = list(C.HORIZONS) + [0]          # 0 = `last`
# `--maxspread 0.25` = a NOT pre-registered robustness run (wider quotes allowed into the fit); the default 0.12 is the pre-registered rule
if "--maxspread" in sys.argv:
    C.MAX_SPREAD_FIT = float(sys.argv[sys.argv.index("--maxspread") + 1])
CONFIGS = (("MAIN SET (ledger prints)", "print_M", False),
           ("MAIN SET excluding the delayed-release week (settle > 12 h after the close field; not pre-registered)", "print_M", True),
           ("SENSITIVITY SET (main + 4 file-filled prints)", "print_all", False))


def hname(h):
    return "last" if h == 0 else f"{h}h"


def zstats(label, rows):
    """rows = [(err, sd)] -> printed summary line."""
    n = len(rows)
    if n == 0:
        print(f"  {label:<10} n=0")
        return None
    errs = [e for e, _ in rows]
    zs = [e / s for e, s in rows]
    bias = C.mean(errs)
    rmse = math.sqrt(C.mean([e * e for e in errs]))
    msd = C.mean([s for _, s in rows])
    zm, zsd = C.mean(zs), C.sdev(zs)
    tb = C.tstat(errs)
    ci = ""
    if zsd is not None and n >= 3:
        lo = zsd * math.sqrt((n - 1) / chi2.ppf(0.975, n - 1))
        hi = zsd * math.sqrt((n - 1) / chi2.ppf(0.025, n - 1))
        ci = f" [{lo:.2f},{hi:.2f}]"
    in1 = sum(1 for z in zs if abs(z) < 1) / n
    in2 = sum(1 for z in zs if abs(z) < 2) / n
    print(f"  {label:<10} n={n:>2} bias {bias:+.2f} (t {C.fmt(tb)}) RMSE {rmse:.2f} mean sd {msd:.2f} RMSE/sd {rmse / msd:.2f} | z mean {zm:+.2f} z std {C.fmt(zsd, '{:.2f}')}{ci} "
          f"| |z|<1 {in1:.0%} |z|<2 {in2:.0%}")
    return dict(n=n, bias=bias, rmse=rmse, msd=msd, zm=zm, zsd=zsd)


def main():
    weeks, series_file, prints = C.load()
    print("P7 KXEIACRUDEW history study, part 1: ladder centre vs the print  (pre-registration research/notes/p7-eia-history-2026-12-30.md)")
    print(f"fit filter: spread <= {C.MAX_SPREAD_FIT:.2f} ({'PRE-REGISTERED' if C.MAX_SPREAD_FIT == 0.12 else 'NOT PRE-REGISTERED robustness run'}), >= {C.MIN_RUNGS} rungs")
    print("sources: hist = hourly CANDLE closing bid/ask (sizes 0, one quote an hour); rec = engine recorded frames (displayed sizes). Fit = p7_scorekit_eia1230.fit on rungs with both sides quoted, spread <= 12c, >= 4 rungs.\n")

    # ---------------------------------------------------------------- print table
    print("== A. THE PRINT, NORMALISED (rule: ledger v > 5000 = thousand barrels, /1000), checked against the date rule, the rung bracket and the EIA series file")
    print(f"{'event':<8} {'close (field)':<12} {'exp (latest)':<12} {'settle ts':<12} {'raw v':>10} {'print M':>8} {'unit rule':<11} {'bracket (hi YES, lo NO]':<24} {'file M':>7} {'diff':>6} {'set':<6} src   frames")
    for w in weeks:
        if w.print_ledger is not None:
            rule = "thousand" if w.print_raw > 5000 else "million"
            date_rule = "thousand" if w.close < C.UNIT_CUTOFF else "million"
            rr = f"{rule}{'' if rule == date_rule else ' !!!'}"
        else:
            rr = "no print"
        br = f"({w.bracket[0]}, {w.bracket[1]}]"
        diff = None if (w.print_ledger is None or w.print_file is None) else w.print_ledger - w.print_file
        used = "main" if w.print_M is not None else ("sens" if w.print_all is not None else "none")
        nf = "+".join(f"{s}:{len(w.frames[s])}" for s in w.sources) or "no frames"
        print(f"{w.label:<8} {C.utc(w.close):<12} {C.utc(w.exp):<12} {C.utc(w.settle_ts):<12} {C.fmt(w.print_raw, '{:.1f}'):>10} {C.fmt(w.print_all, '{:.3f}'):>8} {rr:<11} {br:<24} {C.fmt(w.print_file, '{:.1f}'):>7} {C.fmt(diff, '{:+.2f}'):>6} {used:<6} {w.print_src or '-':<7}{nf}{'  DELAYED RELEASE (settle ' + format((w.settle_ts - w.close) / 3600, '.0f') + ' h after close)' if w.delayed else ''}")
        for n in w.notes:
            print("      NOTE", n)
    dd = [abs(w.print_ledger - w.print_file) for w in weeks if w.print_ledger is not None and w.print_file is not None]
    print(f"  ledger print vs EIA series file on {len(dd)} weeks: max |diff| {max(dd):.3f} M bbl (the ledger resolves 0.1 after 09-16; file values rounded to 0.1)")
    print(f"  weeks: {len(weeks)} events; main set (ledger print) {sum(1 for w in weeks if w.print_M is not None)}; sensitivity set (main + file-filled in the rung bracket) {sum(1 for w in weeks if w.print_all is not None)}")
    cl = sorted({C.utc(w.close, '%H:%MZ') for w in weeks})
    print(f"  close times seen (UTC): {cl}\n")

    # ---------------------------------------------------------------- fits
    fits = {}
    for w in weeks:
        for h in HS:
            for src in w.sources:
                f = C.fit_at(w, src, h)
                if f:
                    fits[(w.label, h)] = f
    print("== B. LADDER FITS per week and horizon  (mu, sd in M bbl; err = print - mu; z = err / sd)")
    for h in HS:
        print(f"-- horizon {hname(h)}")
        print(f"   {'event':<8} {'src':<5} {'ttc h':>6} {'rungs':>5} {'med spr':>7} {'mu':>8} {'sd':>5} {'rss':>7} {'print':>8} {'err':>7} {'z':>6}")
        for w in weeks:
            f = fits.get((w.label, h))
            if not f:
                why = "no frames" if not w.sources else "no frame in window or < 4 usable rungs"
                print(f"   {w.label:<8} {'-':<5} {'':>6} {'':>5} {'':>7} {'missing: ' + why}")
                continue
            L = w.print_all
            err = None if L is None else L - f["mu"]
            z = None if err is None else err / f["sd"]
            tag = "" if w.print_M is not None else ("  (file print)" if L is not None else "  (no print)")
            print(f"   {w.label:<8} {f['src']:<5} {f['ttc']:>6.2f} {f['n']:>5} {f['med_spread']:>7.2f} {f['mu']:>8.2f} {f['sd']:>5.1f} {f['rss']:>7.4f} {C.fmt(L, '{:.2f}'):>8} {C.fmt(err):>7} {C.fmt(z):>6}{tag}")
    print()

    # ---------------------------------------------------------------- summary
    print("== C. CENTRE ERROR SUMMARY per horizon (err = print - ladder mean; z std > 1 = ladder TOO NARROW, < 1 = too wide; [..] = 95% chi-square interval of z std)")
    for setname, attr, excl in CONFIGS:
        print(f"-- {setname}")
        for h in HS:
            rows = []
            for w in weeks:
                f = fits.get((w.label, h))
                L = getattr(w, attr)
                if f and L is not None and not (excl and w.delayed):
                    rows.append((L - f["mu"], f["sd"]))
            zstats(hname(h), rows)
        for src in ("hist", "rec"):
            print(f"   by source = {src}:")
            for h in (24, 6, 2, 0):
                rows = []
                for w in weeks:
                    f = fits.get((w.label, h))
                    L = getattr(w, attr)
                    if f and L is not None and f["src"] == src and not (excl and w.delayed):
                        rows.append((L - f["mu"], f["sd"]))
                if rows:
                    zstats("  " + hname(h), rows)
    # `open` row (descriptive)
    print("-- DESCRIPTIVE `open` row: first frame with >= 4 usable rungs (not a pre-registered horizon)")
    orows, ostat = [], []
    for w in weeks:
        for src in w.sources:
            fr = w.frames[src]
            for t in sorted(fr):
                u = C.usable(fr[t])
                if len(u) >= C.MIN_RUNGS and w.ttc(t) < 200:
                    e, mu, sd = C.ladder_fit([(k, m) for k, m, _ in u])
                    L = w.print_M
                    print(f"   {w.label:<8} first usable frame {C.utc(t)} ttc {w.ttc(t):6.1f} h rungs {len(u)} mu {mu:.2f} sd {sd:.1f}  print {C.fmt(L, '{:.2f}')}")
                    if L is not None:
                        orows.append((L - mu, sd))
                    break
    zstats("open(main)", orows)
    print()

    # ---------------------------------------------------------------- weekly change vs naive
    sf = series_file
    by_end = {w.week_end: w for w in weeks}

    def level_prev(d):
        pw = by_end.get(d)
        if pw is not None and pw.print_all is not None:
            return pw.print_all, "ledger" if pw.print_M is not None else "file"
        v = sf.get(d)
        return (None, None) if v is None else (round(v / 1000.0, 1), "file")

    def chg(d):
        a, b = sf.get(d), sf.get(d - datetime.timedelta(days=7))
        return None if a is None or b is None else (a - b) / 1000.0

    def n1(p):      # 52 weekly changes ending with the change at the previous week
        xs = [chg(p - datetime.timedelta(days=7 * i)) for i in range(52)]
        xs = [x for x in xs if x is not None]
        return C.mean(xs) if len(xs) == 52 else None

    def n2(w_end):  # same calendar week 2016..year-1
        xs = []
        for y in range(2016, w_end.year):
            try:
                tgt = w_end.replace(year=y)
            except ValueError:
                continue
            for dd_ in range(-3, 4):
                d = tgt + datetime.timedelta(days=dd_)
                if d in sf:
                    c = chg(d)
                    if c is not None:
                        xs.append(c)
                    break
        return C.mean(xs) if len(xs) >= 5 else None

    def ols(xs, ys):
        mx, my = C.mean(xs), C.mean(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        syy = sum((y - my) ** 2 for y in ys)
        if sxx == 0 or syy == 0:
            return None, None
        return sxy / sxx, sxy / math.sqrt(sxx * syy)

    print("== D. WEEKLY CHANGE: is the ladder centre better than the last print (+ mean change)?  D = print - previous print;  c = ladder mu - previous print")
    print("   benchmarks (all known before the week): N0 = last print; N1 = last print + mean of the 52 weekly changes of the EIA series ending the previous week;")
    print("   N2 = last print + mean change of the same calendar week 2016..year-1 of the EIA series (+-3 days). The previous level is the ledger print if there is one, else the series value (flag).")
    for setname, attr, excl in CONFIGS:
        setname = setname.split(" (")[0]
        for h in (24, 72, 6, 2, 0):
            tab = []
            for w in weeks:
                f = fits.get((w.label, h))
                L = getattr(w, attr)
                if not f or L is None or (excl and w.delayed):
                    continue
                p = w.week_end - datetime.timedelta(days=7)
                lp, lsrc = level_prev(p)
                if lp is None:
                    continue
                a, b = n1(p), n2(w.week_end)
                if a is None or b is None:
                    continue
                tab.append(dict(label=w.label, L=L, mu=f["mu"], lp=lp, lsrc=lsrc, N0=lp, N1=lp + a, N2=lp + b, a=a, b=b))
            if h == 24:
                print(f"-- {setname}{' excl delayed' if excl else ''}, horizon {hname(h)} (HEADLINE) per week")
                print(f"   {'event':<8} {'prev lvl':>9} {'src':<6} {'print':>7} {'D':>6} {'ladder mu':>9} {'c':>6} {'N1 mean chg':>11} {'N2 seas chg':>11} | err ladder {'':>0}{'N0':>7}{'N1':>7}{'N2':>7}")
                for r in tab:
                    print(f"   {r['label']:<8} {r['lp']:>9.1f} {r['lsrc']:<6} {r['L']:>7.2f} {r['L'] - r['lp']:>+6.2f} {r['mu']:>9.2f} {r['mu'] - r['lp']:>+6.2f} {r['a']:>+11.2f} {r['b']:>+11.2f} | {r['L'] - r['mu']:>+10.2f} {r['L'] - r['N0']:>+7.2f} {r['L'] - r['N1']:>+7.2f} {r['L'] - r['N2']:>+7.2f}")
            n = len(tab)
            if n < 3:
                print(f"-- {setname}{' excl delayed' if excl else ''}, h {hname(h)}: n={n} (too few)")
                continue
            D = [r["L"] - r["lp"] for r in tab]
            c = [r["mu"] - r["lp"] for r in tab]
            slope, corr = ols(c, D)
            sign = sum(1 for x, y in zip(c, D) if x != 0 and y != 0 and (x > 0) == (y > 0))
            nz = sum(1 for x, y in zip(c, D) if x != 0 and y != 0)
            print(f"-- {setname}{' excl delayed' if excl else ''}, h {hname(h)}: n={n}  corr(c,D) {C.fmt(corr)}  slope of D on c {C.fmt(slope)} (1 = ladder right on average)  sign agreement {sign}/{nz}  mean D {C.mean(D):+.2f}  mean c {C.mean(c):+.2f}")
            el = [r["L"] - r["mu"] for r in tab]
            line = f"   RMSE: ladder {math.sqrt(C.mean([e * e for e in el])):.2f}"
            for nm in ("N0", "N1", "N2"):
                en = [r["L"] - r[nm] for r in tab]
                dsq = [a * a - b * b for a, b in zip(el, en)]
                line += f" | {nm} {math.sqrt(C.mean([e * e for e in en])):.2f} (ladder-sq minus {nm}-sq mean {C.mean(dsq):+.2f}, t {C.fmt(C.tstat(dsq))})"
            print(line)
    print("\n   (negative 'ladder-sq minus N-sq' = the ladder centre is closer to the print than that benchmark. n is weeks; one week = one bet; nothing under 20 weeks is an edge.)")


if __name__ == "__main__":
    main()
