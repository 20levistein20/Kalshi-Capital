"""Quant P4, 2026-12-31: Test 1 (identity lock) and Test 2 (stale book) of
research/notes/p4-dw-same-print-prereg-2026-12-31.txt on Kalshi's HOURLY HISTORY frames. One run, no variants.

Read-only: engine.panel (history_markets, prints, history_frames; default hold-out mode, so only markets that close on
or after 2026-08-22) and engine.fees.kalshi_fee. No hold-out mode argument is passed to any reader and no data/ path is opened here.
Run: python3 research/notes/code/p4_dw_history_2026-12-31.py | tee research/notes/code/p4_dw_history_2026-12-31.out.txt

STATE THIS WHEREVER THE NUMBERS ARE USED: every quote is an HOURLY CLOSING quote (yb/ya = the closing best bid and ask
of that hour, one quote an hour, nothing in between), sizes are 0 (no displayed size is known). A lock found here is a
lead, not a fill. Candle coverage is partial (only some rungs have candles), so the pair counts below are what exists.

Definitions fixed before the run (spec text in the prereg; choices where the prereg is silent are marked [choice]):
  pair        a D event and a W event of the same series family (KXAAAGASD/W, KXDIESELD/W) with the same date token.
  same strike [choice] same (type, floor) on both events; all these strikes are 'greater' with no cap.
  quote       [choice] two-sided = yb and ya both present and 0.01 <= yb, ya <= 0.99 on BOTH books; frame status active
              and frame ts <= the pair's earlier close. Frames with one-sided books are counted but never used.
  fee(p)      engine taker fee on a lot of 100 per contract: ceil_cent(100*0.07*p*(1-p))/100  (engine.fees.kalshi_fee).
  lock_net    1 - (ya_A + na_B) - fee(ya_A) - fee(na_B), A,B in {D,W} both ways, na_B = 1 - yb_B. (per contract, $)
  hours       hours from the frame ts to the pair's EARLIER close.
  Test 2      per (pair, strike): the last frame with ts <= close - 3 h at which both books are two-sided at that strike
              [choice]; fair = the OTHER book's mid (yb+ya)/2; candidate YES on book X at ya_X if fair - ya_X > fee(ya_X),
              candidate NO on book X at na_X if (1-fair) - na_X > fee(na_X) [choice: the NO ask is an ask too]. Band =
              the price paid [choice]: 5-25 = [0.05,0.25), 25-75 = [0.25,0.75), 75-95 = [0.75,0.95). Per (pair, band) ONE
              bet [choice]: the candidate with the largest decision-time edge (fair - price - fee; ties: lowest strike,
              then D before W). Payoff at the book's own result (res 1/0) minus price minus fee. Class by close day
              [choice: the date token = the Monday]: gas and diesel bets of one day are averaged into one day value.
"""
import collections
import datetime
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402
from engine.fees import kalshi_fee  # noqa: E402

DATA = ROOT / "data"
FAMILIES = {"GAS": ("KXAAAGASD", "KXAAAGASW"), "DIESEL": ("KXDIESELD", "KXDIESELW")}
LO, HI = 0.01, 0.99


def fee(p):
    return kalshi_fee(p, 100) / 100.0


def utc(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d %H:%MZ")


def two_sided(r):
    yb, ya = r.get("yb"), r.get("ya")
    return yb is not None and ya is not None and LO <= yb <= HI and LO <= ya <= HI


def pct(xs, q):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * q
    f = math.floor(k)
    c = min(f + 1, len(xs) - 1)
    return xs[f] + (xs[c] - xs[f]) * (k - f)


def desc(xs):
    if not xs:
        return "n=0"
    return "n=%d mean=%+.2f median=%+.2f p90=%+.2f min=%+.2f max=%+.2f (cents)" % (
        len(xs), 100 * st.mean(xs), 100 * st.median(xs), 100 * pct(xs, 0.9), 100 * min(xs), 100 * max(xs))


def pband(p):
    for lo, hi, nm in ((0, .05, "<5"), (.05, .25, "5-25"), (.25, .75, "25-75"), (.75, .95, "75-95"), (.95, 1.01, ">=95")):
        if lo <= p < hi:
            return nm


def hband(h):
    for hi, nm in ((3, "0-3h"), (6, "3-6h"), (12, "6-12h"), (24, "12-24h"), (48, "24-48h"), (96, "48-96h"), (1e9, ">96h")):
        if h < hi:
            return nm


def main():
    print("P4 D-vs-W same-print pairs, Test 1 and Test 2 on HOURLY HISTORY frames (Quant P4, one run, no variants)")
    print("CAVEAT: all quotes are hourly CLOSING quotes (yb/ya of that hour, sizes 0, one quote an hour). A lock here is a lead, not a fill.")
    hm = panel.history_markets(DATA)
    pr = panel.prints(DATA)

    # ---- pairs
    by_ev = collections.defaultdict(dict)       # event -> {(type, floor): market record line}
    ev_series = {}
    for mid, ln in hm.items():
        m = ln["m"]
        if m.get("series") in sum(FAMILIES.values(), ()):
            s = m["strike"]
            by_ev[m["event"]][(s.get("type"), round(s.get("floor"), 4), s.get("cap"))] = ln
            ev_series[m["event"]] = m["series"]
    tokens = collections.defaultdict(dict)
    for ev, s in ev_series.items():
        tokens[(s[:-1], ev.split("-", 1)[1])][s[-1]] = ev
    pairs = []
    for (fam, tok), d in sorted(tokens.items(), key=lambda kv: (kv[0][0], datetime.datetime.strptime(kv[0][1], "%y%b%d"))):
        if "D" in d and "W" in d:
            day = datetime.datetime.strptime(tok, "%y%b%d")
            pairs.append({"fam": fam, "tok": tok, "day": day.date(), "dow": day.strftime("%a"), "D": d["D"], "W": d["W"]})
    print("\n== PAIRS (D and W events with the same date token, markets closing on/after 2026-08-22) ==")
    bad = 0
    for p in pairs:
        eD, eW = p["D"], p["W"]
        cD = min(l["m"]["close"] for l in by_ev[eD].values())
        cW = min(l["m"]["close"] for l in by_ev[eW].values())
        p["close"] = min(cD, cW)
        common = sorted(set(by_ev[eD]) & set(by_ev[eW]))
        p["strikes"] = common
        pD, pW = pr.get(eD, {}).get("v"), pr.get(eW, {}).get("v")
        same = pD is not None and pD == pW
        bad += 0 if same else 1
        resdiff = [k for k in common if by_ev[eD][k].get("res") != by_ev[eW][k].get("res")]
        p["resdiff"] = resdiff
        print("%-7s %s %s  D=%s W=%s | print D=%s W=%s %s | rungs D=%d W=%d common=%d W-not-in-D=%d | close D=%s W=%s%s | result mismatch at common strikes: %d" % (
            p["fam"], p["tok"], p["dow"], eD.split(":")[1], eW.split(":")[1], pD, pW, "IDENTICAL" if same else "*** DIFFERENT ***",
            len(by_ev[eD]), len(by_ev[eW]), len(common), len(set(by_ev[eW]) - set(by_ev[eD])), utc(cD), utc(cW),
            "" if cD == cW else "  (CLOSES DIFFER by %.1f h)" % ((cW - cD) / 3600.0), len(resdiff)))
    print("pairs found: %d (gas %d, diesel %d); all Mondays: %s" % (
        len(pairs), sum(p["fam"] == "KXAAAGAS" for p in pairs), sum(p["fam"] == "KXDIESEL" for p in pairs),
        all(p["dow"] == "Mon" for p in pairs)))
    if bad:
        print("!!!!!! IDENTITY BROKEN: %d pair(s) have DIFFERENT settlement prints in panel.prints. Report loudly. !!!!!!" % bad)
    else:
        print("IDENTICAL-PRINT CHECK: all %d pairs have the same settlement print on D and W in panel.prints." % len(pairs))
    nres = sum(len(p["resdiff"]) for p in pairs)
    print("result (yes payout) mismatches at common strikes, all pairs: %d" % nres)
    print("W strikes not on D: %d total" % sum(len(set(by_ev[p["W"]]) - set(by_ev[p["D"]])) for p in pairs))

    # ---- collect quotes from the hourly history frames
    pair_of = {}
    for p in pairs:
        pair_of[p["D"]] = (p, "D")
        pair_of[p["W"]] = (p, "W")
    quotes = collections.defaultdict(dict)       # (pair idx, strike) -> {ts: {"D": rec, "W": rec}}
    idx = {id(p): i for i, p in enumerate(pairs)}
    nframes = 0
    for f in panel.history_frames(DATA):
        nframes += 1
        ts = f["ts"]
        for r in f["markets"]:
            ev = r.get("event")
            if ev not in pair_of:
                continue
            p, side = pair_of[ev]
            if ts > p["close"] or r.get("status") != "active":
                continue
            s = r["strike"]
            k = (s.get("type"), round(s.get("floor"), 4), s.get("cap"))
            if k not in p["strikes"]:
                continue
            quotes[(idx[id(p)], k)].setdefault(ts, {})[side] = r
    print("\nhourly history frames read: %d (all markets); (pair,strike) series with any candle on either book: %d" % (nframes, len(quotes)))

    # coverage
    per_pair = collections.defaultdict(lambda: [set(), set(), set(), 0, 0])  # frames either, frames both-listed, frames both two-sided, strike-frames both-listed, both two-sided
    tot_listed = tot_both = tot_two = 0
    rows = []        # one per (pair, strike, ts) with both books two-sided
    for (i, k), tsd in quotes.items():
        p = pairs[i]
        for ts, d in tsd.items():
            pp = per_pair[i]
            pp[0].add(ts)
            if "D" in d and "W" in d:
                tot_listed += 1
                pp[1].add(ts)
                if two_sided(d["D"]) and two_sided(d["W"]):
                    tot_two += 1
                    pp[2].add(ts)
                    rows.append((i, k, ts, d["D"], d["W"]))
    print("(pair,strike,hour) observations: with a candle on at least one book = %d; with a candle on BOTH books at the strike = %d; "
          "with BOTH books two-sided (yb and ya present, 1-99c) = %d" % (sum(len(t) for t in quotes.values()), tot_listed, tot_two))
    frames_both = sum(len(v[2]) for v in per_pair.values())
    print("distinct (pair, hourly frame) with >=1 common strike two-sided on both books = %d" % frames_both)
    print("\nper pair: frames with any candle | frames both-listed at a strike | frames with a two-sided common-strike pair | (pair,strike,hour) rows")
    cnt_rows = collections.Counter(r[0] for r in rows)
    for i, p in enumerate(pairs):
        v = per_pair[i]
        print("  %-7s %s  %4d | %4d | %4d | %5d   common strikes=%d" % (p["fam"], p["tok"], len(v[0]), len(v[1]), len(v[2]), cnt_rows[i], len(p["strikes"])))
    nfam = collections.Counter()
    for r in rows:
        nfam[pairs[r[0]]["fam"]] += 1
    print("rows by family:", dict(nfam))

    # ---- TEST 1
    print("\n================ TEST 1: identity lock (hourly closing quotes, sizes 0) ================")
    locks, grossgaps = [], []
    allgaps = []   # (gap, band, hband, dir)
    for (i, k, ts, rD, rW) in rows:
        p = pairs[i]
        h = (p["close"] - ts) / 3600.0
        band = pband(((rD["yb"] + rD["ya"]) / 2 + (rW["yb"] + rW["ya"]) / 2) / 2)
        for (nm, A, B) in (("A=D,B=W", rD, rW), ("A=W,B=D", rW, rD)):
            gap = A["ya"] - B["yb"]
            net = 1 - (A["ya"] + B["na"]) - fee(A["ya"]) - fee(B["na"])
            locks.append((net, i, k, ts, nm, A["ya"], B["na"], B["yb"], h))
            allgaps.append((gap, band, hband(h), nm))
    print("frame-strike quote pairs (both books two-sided): %d rows x 2 directions = %d direction-observations" % (len(rows), len(locks)))
    npos = sum(1 for l in locks if l[0] > 1e-12)
    ngross = sum(1 for l in locks if l[0] + fee(l[5]) + fee(l[6]) > 1e-12)
    print("gross locks (ya_A + na_B < 1, before fees): %d" % ngross)
    print("locks with lock_net > 0 after both fees: %d" % npos)
    if locks:
        best = max(locks)
        p = pairs[best[1]]
        print("best lock_net: %+.4f $/contract = %+.2f c  [%s %s strike %s at %s (%.1f h to close) %s: ya_A=%.2f na_B=%.2f (yb_B=%.2f) fee_A=%.4f fee_B=%.4f]" % (
            best[0], 100 * best[0], p["fam"], p["tok"], best[2][1], utc(best[3]), best[8], best[4], best[5], best[6], best[7], fee(best[5]), fee(best[6])))
        print("lock_net distribution (cents): " + desc([l[0] for l in locks]))
        print("top 5 lock_net rows:")
        for l in sorted(locks, reverse=True)[:5]:
            p = pairs[l[1]]
            print("   %+.2fc  %s %s K=%s %s %s h=%.1f ya_A=%.2f na_B=%.2f" % (100 * l[0], p["fam"], p["tok"], l[2][1], utc(l[3]), l[4], l[8], l[5], l[6]))
    print("\ngross gap = ya_A - yb_B (both directions pooled, cents; negative = the books cross), by price band (mean of the two books' mids):")
    for nm in ("<5", "5-25", "25-75", "75-95", ">=95"):
        print("  band %-6s %s" % (nm, desc([g for g, b, h, d in allgaps if b == nm])))
    print("  all        " + desc([g for g, b, h, d in allgaps]))
    print("gross gap by hours to close:")
    for nm in ("0-3h", "3-6h", "6-12h", "12-24h", "24-48h", "48-96h", ">96h"):
        print("  %-7s %s" % (nm, desc([g for g, b, h, d in allgaps if h == nm])))
    print("gross gap by direction:")
    for nm in ("A=D,B=W", "A=W,B=D"):
        print("  %-8s %s" % (nm, desc([g for g, b, h, d in allgaps if d == nm])))
    g0 = sum(1 for g, *_ in allgaps if g <= 1e-12)
    print("direction-observations with gap <= 0 (ask at or below the other book's bid, i.e. gross lock or touching): %d of %d" % (g0, len(allgaps)))
    print("Both books identical to the tick (D yb == W yb and D ya == W ya): %d of %d rows" % (
        sum(1 for (_, _, _, a, b) in rows if a["yb"] == b["yb"] and a["ya"] == b["ya"]), len(rows)))
    print("Decision (prereg): any lock_net > 0 with displayed size => bot candidate. Sizes are 0 in history frames, so any lock here is a LEAD only; "
          "locks > 0: %d." % npos)

    # ---- TEST 2
    print("\n================ TEST 2: stale book (fair = other book's mid at the last two-sided frame >= 3 h before close) ================")
    cand = collections.defaultdict(list)   # (pair idx, band) -> candidates
    n_ps = n_with_frame = 0
    ages = []
    allcand = []
    for (i, k), tsd in sorted(quotes.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        p = pairs[i]
        n_ps += 1
        ok = [ts for ts, d in tsd.items() if ts <= p["close"] - 3 * 3600 and "D" in d and "W" in d and two_sided(d["D"]) and two_sided(d["W"])]
        if not ok:
            continue
        n_with_frame += 1
        ts = max(ok)
        ages.append((p["close"] - ts) / 3600.0)
        d = tsd[ts]
        mid = {s: (d[s]["yb"] + d[s]["ya"]) / 2 for s in "DW"}
        for X, O in (("D", "W"), ("W", "D")):
            fair = mid[O]
            for side, price, edge_fair in (("YES", d[X]["ya"], fair), ("NO", d[X]["na"], 1 - fair)):
                e = edge_fair - price - fee(price)
                if e > 1e-12 and 0.05 <= price < 0.95:
                    ln = by_ev[p[X]][k]
                    res = ln.get("res")
                    if res is None:
                        continue
                    win = res if side == "YES" else 1 - res
                    net = win - price - fee(price)
                    c = {"i": i, "k": k, "ts": ts, "book": X, "side": side, "price": price, "fair": edge_fair, "edge": e,
                         "net": net, "res": res, "h": (p["close"] - ts) / 3600.0, "band": pband(price)}
                    cand[(i, c["band"])].append(c)
                    allcand.append(c)
    print("(pair,strike) series with a candle: %d; with a two-sided pair at a frame >= 3 h before close: %d" % (n_ps, n_with_frame))
    if ages:
        print("hours to close of the chosen frame: min %.1f median %.1f max %.1f" % (min(ages), st.median(ages), max(ages)))
    print("candidate (pair,strike,book,side) with ask below the other book's mid by more than fee, price 5-95c: %d" % len(allcand))
    bets = []     # one per (pair, band)
    for (i, band), cs in sorted(cand.items()):
        cs.sort(key=lambda c: (-c["edge"], c["k"][1], c["book"]))
        bets.append(cs[0])
    byday = collections.defaultdict(lambda: collections.defaultdict(list))
    for b in bets:
        byday[b["band"]][pairs[b["i"]]["day"]].append(b["net"])
    print("\nbets (one per pair per band): %d" % len(bets))
    print("%-8s %6s %8s %12s %9s %8s" % ("band", "n bets", "n days", "mean c net", "sd(day)", "t"))
    tab = {}
    for band in ("5-25", "25-75", "75-95", "all"):
        if band == "all":
            days = collections.defaultdict(list)
            for b in bets:
                days[pairs[b["i"]]["day"]].append(b["net"])
            nb = len(bets)
        else:
            days = byday[band]
            nb = sum(len(v) for v in days.values())
        dv = [st.mean(v) for v in days.values()]
        n = len(dv)
        if n >= 2:
            m, sd = st.mean(dv), st.stdev(dv)
            t = m / (sd / math.sqrt(n)) if sd > 0 else float("nan")
            print("%-8s %6d %8d %+12.2f %9.2f %8.2f" % (band, nb, n, 100 * m, 100 * sd, t))
        elif n == 1:
            print("%-8s %6d %8d %+12.2f %9s %8s" % (band, nb, n, 100 * dv[0], "n/a", "n/a"))
        else:
            print("%-8s %6d %8d %12s" % (band, nb, n, "no bets"))
        tab[band] = dv
    print("(band 'all' = the same bets pooled, one value per close day; 'n days' = close days with a bet)")
    print("\nall bets (the unit of Test 2):")
    print("%-7s %-8s %-8s %-6s %-4s %-4s %6s %6s %6s %7s %4s %6s" % ("fam", "day", "K", "band", "book", "side", "price", "fair", "edge", "net c", "res", "h"))
    for b in sorted(bets, key=lambda b: (pairs[b["i"]]["day"], pairs[b["i"]]["fam"], b["band"])):
        p = pairs[b["i"]]
        print("%-7s %-8s %-8s %-6s %-4s %-4s %6.3f %6.3f %6.3f %+7.2f %4s %6.1f" % (
            p["fam"], p["tok"], b["k"][1], b["band"], b["book"], b["side"], b["price"], b["fair"], b["edge"], 100 * b["net"], b["res"], b["h"]))
    # all candidates, not only the bet, for transparency of the one-bet rule
    if allcand:
        print("\nall %d candidates (not only the chosen bet): mean net %+.2f c" % (len(allcand), 100 * st.mean(c["net"] for c in allcand)))

    # ---- descriptive breakdowns of the two tests above (no new test, no new selection)
    print("\n================ DESCRIPTIVE BREAKDOWN (same rows, nothing re-selected) ================")
    pl = [l for l in locks if l[0] > 1e-12]
    print("Test 1 locks > 0: %d direction-observations; by family %s; distinct (pair,strike) %d; distinct pairs %d; distinct close days %d" % (
        len(pl), dict(collections.Counter(pairs[l[1]]["fam"] for l in pl)), len({(l[1], l[2]) for l in pl}),
        len({l[1] for l in pl}), len({pairs[l[1]]["day"] for l in pl})))
    print("  by hours to close: %s" % dict(collections.Counter(hband(l[8]) for l in pl)))
    print("  by direction: %s" % dict(collections.Counter(l[4] for l in pl)))
    print("  lock_net > 0 and < 1c: %d ; 1-3c: %d ; 3-5c: %d ; >= 5c: %d" % (
        sum(1 for l in pl if l[0] < .01), sum(1 for l in pl if .01 <= l[0] < .03), sum(1 for l in pl if .03 <= l[0] < .05), sum(1 for l in pl if l[0] >= .05)))
    lk = {(l[1], l[2], l[3]) for l in pl}
    print("  locks whose same (pair,strike) was ALSO a lock in the previous hourly frame: %d of %d (a one-hour flicker would be 0)" % (
        sum(1 for (i, k, ts) in lk if (i, k, ts - 3600.0) in lk), len(lk)))
    print("  mean spread of the quotes behind the locks (D, W, cents): %.1f, %.1f" % (
        100 * st.mean(((q[3]["ya"] - q[3]["yb"]) if True else 0) for q in rows if (pairs[q[0]] and (q[0], q[1], q[2]) in lk)),
        100 * st.mean((q[4]["ya"] - q[4]["yb"]) for q in rows if (q[0], q[1], q[2]) in lk)) if lk else "no locks")
    print("Test 2 by band (the %d bets): n, mean decision-time edge c, mean realised net c, wins, losses, close days with a net-negative day" % len(bets))
    for band in ("5-25", "25-75", "75-95"):
        bb = [b for b in bets if b["band"] == band]
        if not bb:
            continue
        dnet = collections.defaultdict(list)
        for b in bb:
            dnet[pairs[b["i"]]["day"]].append(b["net"])
        print("  %-6s n=%2d edge %+.2f c  net %+.2f c  wins %d losses %d  negative days %d of %d" % (
            band, len(bb), 100 * st.mean(b["edge"] for b in bb), 100 * st.mean(b["net"] for b in bb),
            sum(1 for b in bb if b["net"] > 0), sum(1 for b in bb if b["net"] <= 0),
            sum(1 for v in dnet.values() if st.mean(v) <= 0), len(dnet)))
    print("  Test 2 mean decision-time edge over all %d candidates: %+.2f c; mean realised net %+.2f c" % (
        len(allcand), 100 * st.mean(c["edge"] for c in allcand), 100 * st.mean(c["net"] for c in allcand)) if allcand else "")

    # ---- hand-check rows
    print("\n================ ARITHMETIC CHECK ROWS (to verify by hand) ================")
    rows_sorted = sorted(rows, key=lambda r: (r[2], r[0], r[1]))
    show = [rows_sorted[0], rows_sorted[len(rows_sorted) // 2], rows_sorted[-1]] if rows_sorted else []
    for (i, k, ts, rD, rW) in show:
        p = pairs[i]
        print("Test 1 row: %s %s K=%s at %s (%.1f h to close): D yb=%.2f ya=%.2f na=%.2f | W yb=%.2f ya=%.2f na=%.2f" % (
            p["fam"], p["tok"], k[1], utc(ts), (p["close"] - ts) / 3600.0, rD["yb"], rD["ya"], rD["na"], rW["yb"], rW["ya"], rW["na"]))
        for nm, A, B in (("A=D,B=W", rD, rW), ("A=W,B=D", rW, rD)):
            net = 1 - (A["ya"] + B["na"]) - fee(A["ya"]) - fee(B["na"])
            print("    %s: 1 - (%.2f + %.2f) - fee(%.2f)=%.4f - fee(%.2f)=%.4f = %+.4f ; gap ya_A-yb_B = %+.2f" % (
                nm, A["ya"], B["na"], A["ya"], fee(A["ya"]), B["na"], fee(B["na"]), net, A["ya"] - B["yb"]))
    for b in (bets[:3] if bets else []):
        p = pairs[b["i"]]
        print("Test 2 bet: %s %s K=%s %s %s at price %.2f vs fair %.4f (other book mid) edge=%.4f res=%s: net = win(%d) - price - fee(%.4f) = %+.4f" % (
            p["fam"], p["tok"], b["k"][1], b["book"], b["side"], b["price"], b["fair"], b["edge"], b["res"], b["res"] if b["side"] == "YES" else 1 - b["res"], fee(b["price"]), b["net"]))
    print("\nfee check: fee(0.50)=%.4f (100 lots: $1.75 => 0.0175), fee(0.10)=%.4f, fee(0.99)=%.4f" % (fee(0.5), fee(0.1), fee(0.99)))


if __name__ == "__main__":
    main()
