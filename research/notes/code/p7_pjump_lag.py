"""P7 perp-jump study, part 2: how fast does the next daily ladder's centre follow a perp jump?
Run from the repo root:  python3 -I research/notes/code/p7_pjump_lag.py > research/notes/p7-perp-jump-lag.out.txt
No settlement outcome and no P&L is read here (panel.outcomes is not called).  Deterministic.

Definitions (fixed before the run):
  event      = the FIRST member of a single-linkage cluster (<= 6 h apart) of candle ends with |1 h move| or |2 h move| >= J (J = 1.5%).
  T, w, m    = its candle end, the window (1 or 2 h) that qualified, the signed log move; sgn = sign(m); T0 = T - w (the move starts).
  ladder     = the daily ladder of the underlying that settles next (within 24 h of T; none on file for Fridays/holidays), quotes
               at hour grid H (closing quotes), centre S* from p7_pjump_lib.centre (needs >= 4 usable rungs).
  perp(H)    = candle close ENDING at H - 1 h, divided by the contract size (the previous frame's perp, never the same frame's).
  off(H)     = 1e4 * ln(centre(H) / perp(H))                                       [bp; the raw "ladder minus perp"]
  base       = off(T0)                                                             [the ladder's basis before the move, a frame whose perp is >= 1 h older than T0]
  raw_k      = sgn * off(T + k h)           (k = 0 is the jump hour itself: quote at T, perp at T - 1 h)
  adj_k      = sgn * (off(T + k h) - base)  (< 0: the ladder has not yet moved with the perp; 0 = fully caught up)
  converged  = first k >= 1 with |off(T + k h)| <= 50 bp (raw, the 0.5% ask) / |off - base| <= 50 bp (basis-adjusted).
"""
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p7_pjump_lib as L  # noqa: E402
import math  # noqa: E402

J = 0.015
KS = [0, 1, 2, 3, 6]
MAXK = 12
TOL_BP = 50.0


def off_at(cand, cs, ladder_id, e, H):
    c = L.centre(ladder_id, e, H)
    p = cand.get(H - L.H1)
    if not c or not p:
        return None
    return 1e4 * math.log(c[0] / (p[3] / cs))


def med(x):
    x = [v for v in x if v is not None]
    return st.median(x) if x else None


def fmt(x, d=0):
    return "n/a" if x is None else f"{x:+.{d}f}"


def main():
    cand, _ = L.load_candles()
    ladders = L.load_ladders()
    cs = L.cs_by_ticker()
    rows = []
    for t in L.ORDER:
        ser = L.PERP_LADDER[t]
        if not ser:
            continue
        for c in L.clusters(L.jumps(cand[t], J)):
            T, m, w = c[0]
            nl = L.next_ladder(ladders, ser, T)
            if not nl:
                continue
            lid, e = nl
            T0 = T - w * L.H1
            sg = 1.0 if m > 0 else -1.0
            if T + L.H1 >= e["st"] or not L.centre(lid, e, T + L.H1):
                continue
            b0 = off_at(cand[t], cs[t], lid, e, T0)
            offs = {k: (off_at(cand[t], cs[t], lid, e, T + k * L.H1) if T + k * L.H1 < e["st"] else None) for k in range(0, MAXK + 1)}
            conv_raw = conv_adj = None
            for k in range(1, MAXK + 1):
                o = offs[k]
                if o is None:
                    continue
                if conv_raw is None and abs(o) <= TOL_BP:
                    conv_raw = k
                if conv_adj is None and b0 is not None and abs(o - b0) <= TOL_BP:
                    conv_adj = k
            rows.append(dict(t=t, T=T, m=m, w=w, sg=sg, lid=lid, st=e["st"], b0=b0, offs=offs, conv_raw=conv_raw, conv_adj=conv_adj,
                             hts=(e["st"] - T) / L.H1, series=ser))
    print(f"PART 2  ladder centre vs perp after independent jumps >= {J*100:.1f}% (n = {len(rows)} jumps with a next daily ladder fitted at T + 1 h)")
    print("perp(H) = the candle that ENDED at H - 1 h (previous frame's perp). off = 1e4 ln(ladder centre / perp), raw_k = sign(jump) * off(T+k h), adj_k = sign * (off - off at the hour the move started).\n")
    print("| perp | event T | move | w | ladder | h to settle | base off (bp) | raw k=0 | raw k=1 | raw k=2 | raw k=3 | raw k=6 | adj k=0 | adj k=1 | adj k=2 | adj k=3 | adj k=6 | frames to |off|<=50bp | frames to |adj|<=50bp |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in sorted(rows, key=lambda r: r["T"]):
        raw = [fmt(r["sg"] * r["offs"][k]) if r["offs"][k] is not None else "n/a" for k in KS]
        adj = [fmt(r["sg"] * (r["offs"][k] - r["b0"])) if (r["offs"][k] is not None and r["b0"] is not None) else "n/a" for k in KS]
        print(f"| {L.NAME[r['t']]} | {L.utc(r['T'])} | {r['m']*100:+.2f}% | {r['w']} | {r['lid'].split('K:')[-1]} | {r['hts']:.1f} | {fmt(r['b0'])} | "
              + " | ".join(raw) + " | " + " | ".join(adj) + f" | {r['conv_raw'] if r['conv_raw'] else 'never (<=%d)' % MAXK} | {r['conv_adj'] if r['conv_adj'] else 'never/NA'} |")
    print()
    print("SUMMARY by underlying (medians; n = jumps with a value at that k)")
    print("| group | jumps | median |move| | n base | median base off | raw k=0 | raw k=1 | raw k=2 | raw k=3 | raw k=6 | adj k=0 | adj k=1 | adj k=2 | adj k=3 | adj k=6 | converged within 1 h / 2 h / 3 h / 6 h (raw) | within 1/2/3/6 h (adj) | median frames to conv (raw / adj) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")

    def summ(label, rs):
        if not rs:
            return
        raw = {k: [r["sg"] * r["offs"][k] for r in rs if r["offs"][k] is not None] for k in KS}
        adj = {k: [r["sg"] * (r["offs"][k] - r["b0"]) for r in rs if r["offs"][k] is not None and r["b0"] is not None] for k in KS}
        cv = lambda key, kk: sum(1 for r in rs if r[key] is not None and r[key] <= kk)
        nb = [r for r in rs if r["b0"] is not None]
        mr = med([r["conv_raw"] for r in rs if r["conv_raw"]])
        ma = med([r["conv_adj"] for r in rs if r["conv_adj"]])
        print(f"| {label} | {len(rs)} | {st.median(abs(r['m']) for r in rs)*100:.2f}% | {len(nb)} | {fmt(med([r['b0'] for r in nb]))} | "
              + " | ".join(f"{fmt(med(raw[k]))} (n{len(raw[k])})" for k in KS) + " | "
              + " | ".join(f"{fmt(med(adj[k]))} (n{len(adj[k])})" for k in KS)
              + f" | {cv('conv_raw',1)} / {cv('conv_raw',2)} / {cv('conv_raw',3)} / {cv('conv_raw',6)} | {cv('conv_adj',1)} / {cv('conv_adj',2)} / {cv('conv_adj',3)} / {cv('conv_adj',6)} | {mr} / {ma} |")

    for t in L.ORDER:
        summ(L.NAME[t], [r for r in rows if r["t"] == t])
    summ("ALL", rows)
    summ("ALL, >= 6 h to settle", [r for r in rows if r["hts"] >= 6])
    summ("ALL, < 6 h to settle", [r for r in rows if r["hts"] < 6])
    summ("ALL, up jumps", [r for r in rows if r["sg"] > 0])
    summ("ALL, down jumps", [r for r in rows if r["sg"] < 0])
    print()
    print("MEAN AND STANDARD ERROR of the signed basis-adjusted lag adj_k (bp; negative = the ladder has not followed the perp; n = jumps; heavy tails: read the medians above too)")
    print("| k | n | mean adj_k | sd | s.e. of the mean | t | median |")
    print("|---|---|---|---|---|---|---|")
    for k in KS:
        v = [r["sg"] * (r["offs"][k] - r["b0"]) for r in rows if r["offs"][k] is not None and r["b0"] is not None]
        if len(v) > 2:
            sd = st.stdev(v)
            print(f"| {k} | {len(v)} | {st.fmean(v):+.0f} | {sd:.0f} | {sd / math.sqrt(len(v)):.0f} | {st.fmean(v) / (sd / math.sqrt(len(v))):+.2f} | {st.median(v):+.0f} |")
    print()
    print("SAME-HOUR CO-MOVEMENT (descriptive, NOT a tradable pairing: the quote at T and the candle that ENDS at T are the same instant): "
          "sign * 1e4 ln(centre(T) / centre(T0)) against the perp's own sign * 1e4 ln(c_T / c_T0), T0 = T - w")
    num, den, shares, n2 = [], [], [], 0
    for r in rows:
        t = r["t"]
        e = ladders[r["lid"]]
        c_T, c_0 = L.centre(r["lid"], e, r["T"]), L.centre(r["lid"], e, r["T"] - r["w"] * L.H1)
        pT, p0 = cand[t].get(r["T"]), cand[t].get(r["T"] - r["w"] * L.H1)
        if c_T and c_0 and pT and p0:
            dl = r["sg"] * 1e4 * math.log(c_T[0] / c_0[0])
            dp = r["sg"] * 1e4 * math.log(pT[3] / p0[3])
            num.append(dl)
            den.append(dp)
            shares.append(dl / dp)
            n2 += 1
    if n2:
        print(f"n = {n2} jumps; sum of ladder-centre moves / sum of perp moves = {sum(num) / sum(den):.2f}; median per-jump ratio {st.median(shares):.2f}; "
              f"median perp move {st.median(den):.0f} bp, median ladder-centre move {st.median(num):.0f} bp; ladder moved at least half the perp's move in {sum(1 for x in shares if x >= 0.5)} of {n2}")
    print()
    # noise floor: the same statistic at hours with no jump (|1 h move| < 0.5% in the 6 candles before and at H), signed by a RANDOM-free rule: absolute change
    print("NOISE FLOOR: sd of the 2 h change of off(H) over non-jump hours (no |r1| >= 0.5% and no |r2| >= 1% within 6 h before H), by underlying; the ladder-minus-perp number jitters this much with NO move")
    print("| perp | n hour pairs | sd of off(H) - off(H-2h) (bp) | sd of off(H) levels (bp) | median off (bp) | share of non-jump hours with abs(off) <= 50 bp |")
    print("|---|---|---|---|---|---|")
    mv = {t: {T: (r1, r2) for T, r1, r2 in L.moves(cand[t])} for t in L.ORDER}
    for t in L.ORDER:
        ser = L.PERP_LADDER[t]
        if not ser:
            continue
        ds, lv = [], []
        for lid, e in sorted(ladders.items()):
            if e["series"] != ser:
                continue
            for H in sorted(e["q"]):
                if H >= e["st"] or H - 2 * L.H1 not in e["q"]:
                    continue
                quiet = True
                for k in range(0, 8):
                    a = mv[t].get(H - L.H1 - k * L.H1)
                    if a and ((a[0] is not None and abs(a[0]) >= 0.005) or (a[1] is not None and abs(a[1]) >= 0.01)):
                        quiet = False
                if not quiet:
                    continue
                o1 = off_at(cand[t], cs[t], lid, e, H)
                o0 = off_at(cand[t], cs[t], lid, e, H - 2 * L.H1)
                if o1 is not None:
                    lv.append(o1)
                if o1 is not None and o0 is not None:
                    ds.append(o1 - o0)
        if len(ds) > 2:
            print(f"| {L.NAME[t]} | {len(ds)} | {st.pstdev(ds):.0f} | {st.pstdev(lv):.0f} | {fmt(med(lv))} | {sum(1 for v in lv if abs(v) <= TOL_BP) / len(lv):.2f} (n {len(lv)}) |")


if __name__ == "__main__":
    main()
