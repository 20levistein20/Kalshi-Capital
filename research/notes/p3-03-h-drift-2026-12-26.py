"""p3-03-h-drift-2026-12-26: how far does a KXNATGASD rung's YES mid drift between the bot's first possible entry (about 1.25 h before the 22:00Z close)
and the quote the cell study tested (the hourly candle close about 1.0 h before)? A SIZING of the entry-timing difference, not a test of any edge:
it is a handful of events and proves nothing.

  python3 -I research/notes/p3-03-h-drift-2026-12-26.py > research/notes/p3-03-h-drift-2026-12-26.out.txt

Read-only on data/ (engine.panel), stdlib only, no network. Prints to stdout; writes nothing.

WHAT IS ASKED (fixed before the first run)
  A-frame = the LAST frame of an event with 1.15 <= h <= 1.35 hours to the close; B-frame = the LAST frame with 0.9 <= h <= 1.1.
  Rung set = rungs with a YES mid in [10c, 25c) and spread <= 5c at the A-frame (the bot's own band and spread rule; mid rounded to 1e-6).
  Net per contract = (1 - YES payout) - NO ask - taker fee, NO ask = 1 - YES bid, fee = engine.fees.kalshi_fee(NO ask, 100, mult)/100 (the 100-lot
  convention of scripts/cell.py: a real lot of 20-60 contracts pays within about 0.5c of it), held to settlement. Nested rungs of one event are ONE bet:
  the headline of each table is the mean over events of the event's mean over rungs; the rung-pooled mean is printed next to it.

DECLARED AFTER A STRUCTURE-ONLY LOOK (frame hours, no prices, no outcomes) AND BEFORE ANY PRICE WAS READ
  * The recorded frames come every ~30.5 min (one slow tick), so for the four settled KXNATGASD events they sit at about 1.25 / 0.73 h (12-21) and
    1.14 / 0.63 h (12-22, 12-23, 12-24) before the close: NO recorded frame lies in 0.9-1.1 h. Hourly candle frames sit only at whole hours (2.0 and 1.0 h):
    NO candle lies in 1.15-1.35 h. So table 1 and table 3 (the questions as asked) are expected to be empty on their B side / A side.
  * FALLBACK tables, labelled as such: table 2 = recorded frames, A' = the last frame with 1.10 <= h <= 1.35, B' = the last frame with 0.60 <= h <= 0.90
    (the bot's own last tick window, 0.6 h, is the lower end); table 4 = candle frames, A'' = the last frame with 1.9 <= h <= 2.1, B = 0.9 <= h <= 1.1
    (a one-HOUR step, four times the 0.25 h step that was asked for). Nothing else is varied: 4 tables, 2 sources, no other windows were run.
  * TABLE 5 (added after seeing that the 12-21 frame at 1.252 h is OUTSIDE the bot's own window h <= 1.25): an APPROXIMATE replay of the bot's selection at the
    FIRST recorded frame with 0.6 <= h <= 1.25 (that is when the live bot would buy: the $150 cap is spent on its first eligible tick), so the entry time the
    bot really gets, on the four recorded events. Approximate because the fee is the 100-lot one, not the engine's cost_per, and the sizes are recomputed here.
"""
import datetime
import math
import pathlib
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel                      # noqa: E402
from engine.fees import kalshi_fee            # noqa: E402

DATA = ROOT / "data"
UTC = datetime.timezone.utc
SERIES = "KXNATGASD"
MID_LO, MID_HI, MAX_SPREAD = 0.10, 0.25, 0.05


def fmt_ts(ts):
    return "n/a" if ts is None else datetime.datetime.fromtimestamp(ts, UTC).strftime("%Y-%m-%d %H:%MZ")


def fee_pc(px, mult):
    return kalshi_fee(px, 100, mult) / 100.0


def rec_of(m):
    yb, ya = m.get("yb"), m.get("ya")
    f = m.get("fee") or []
    return {"id": m["id"], "yb": yb, "ya": ya, "ybs": m.get("ybs"), "yas": m.get("yas"),
            "mult": f[1] if len(f) > 1 and f[1] is not None else 1.0,
            "greater": ((m.get("strike") or {}).get("type")) == "greater"}


def two_sided(r):
    return r is not None and r["yb"] is not None and r["ya"] is not None and 0.0 < r["yb"] < r["ya"] < 1.0


def collect(frames, outcomes, windows):
    """{window: {event: {"ts", "close", "h", "rungs": {id: rec}}}}: per event and window the newest frame in the window. All KXNATGASD markets of the
    event that the frame holds are kept (the ones without a two-sided quote too), but only events with at least one binary result."""
    got = {w: {} for w in windows}
    for fr in frames:
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        ts = fr["ts"]
        per = {}
        for m in fr.get("markets") or []:
            if m.get("series") != SERIES or not m.get("close") or m["close"] <= ts or not m.get("event"):
                continue
            per.setdefault((m["event"], m["close"]), {})[m["id"]] = rec_of(m)
        for (ev, close), rungs in per.items():
            h = (close - ts) / 3600.0
            for w, (lo, hi) in windows.items():
                if lo - 1e-9 <= h <= hi + 1e-9:
                    cur = got[w].get(ev)
                    if cur is None or ts > cur["ts"]:
                        got[w][ev] = {"ts": ts, "close": close, "h": h, "rungs": rungs}
    return got


def in_band(r):
    return (two_sided(r) and r["greater"] and round(r["ya"] - r["yb"], 6) <= MAX_SPREAD + 1e-9
            and MID_LO - 1e-9 <= round(0.5 * (r["yb"] + r["ya"]), 6) < MID_HI - 1e-9)


def net_c(r, pay):
    na = 1.0 - r["yb"]
    return 100.0 * ((1.0 - pay) - na - fee_pc(na, r["mult"]))


def cost_c(r):
    na = 1.0 - r["yb"]
    return 100.0 * (na + fee_pc(na, r["mult"]))


def state_at_B(rb):
    if rb is None:
        return "no market in the later frame"
    if not two_sided(rb):
        return "no two-sided quote"
    mid = round(0.5 * (rb["yb"] + rb["ya"]), 6)
    if mid >= MID_HI - 1e-9:
        return "left UP (mid >= 25c)"
    if mid < MID_LO - 1e-9:
        return "left DOWN (mid < 10c)"
    if round(rb["ya"] - rb["yb"], 6) > MAX_SPREAD + 1e-9:
        return "in band, spread > 5c"
    return "stayed in band"


STATES = ["stayed in band", "in band, spread > 5c", "left UP (mid >= 25c)", "left DOWN (mid < 10c)", "no two-sided quote", "no market in the later frame"]


def mean(v):
    return math.fsum(v) / len(v) if v else None


def f1(x, spec="+.2f"):
    return "n/a" if x is None else format(x, spec)


def s0(x):
    """a displayed size: whole contracts from 10 up, two decimals below (the books show fractional lots: 0.25)."""
    return f"{x:.0f}" if x >= 10 else f"{x:.2f}"


def sizes_line(v, known):
    if not known:
        return "size unknown (candle frames carry 0)"
    if not v:
        return "n/a"
    s = sorted(v)
    return f"min {s0(s[0])}, median {s0(s[len(s) // 2])}, max {s0(s[-1])}, mean {s0(mean(s))}"


def table(title, got, outcomes, wa, wb, sizes_known, note):
    print("=" * 150)
    print(title)
    print(note)
    print(f"A-frame window {wa[1][0]}-{wa[1][1]} h ('{wa[0]}'), B-frame window {wb[1][0]}-{wb[1][1]} h ('{wb[0]}'); rung rule at A: YES mid in [10c, 25c), spread <= 5c, 'greater' strike, binary result")
    A, B = got[wa[0]], got[wb[0]]
    evs = sorted(A, key=lambda e: A[e]["close"])
    print(f"events with an A-frame: {len(A)}; with a B-frame: {len(B)}; with both: {len(set(A) & set(B))}")
    if not A or not B or not (set(A) & set(B)):
        print("-> NOTHING TO COMPUTE for the questions as asked: no event has a frame in both windows." if not (set(A) & set(B)) else "")
        for e in evs:
            print(f"   {e}: A-frame {fmt_ts(A[e]['ts'])} (h {A[e]['h']:.3f}); B-frame " + (f"{fmt_ts(B[e]['ts'])} (h {B[e]['h']:.3f})" if e in B else "none in the window"))
        print()
        return None
    # ------------------------------------------------------------------ band membership and where the rungs went
    rows = []                      # one dict per band rung at A (events with both frames)
    for e in evs:
        if e not in B:
            print(f"   {e}: A-frame {fmt_ts(A[e]['ts'])} (h {A[e]['h']:.3f}) has no B-frame in the window: not used")
            continue
        for rid, ra in sorted(A[e]["rungs"].items()):
            if not in_band(ra):
                continue
            o = outcomes.get(rid)
            if not (isinstance(o, (list, tuple)) and o and o[0] in (0, 1)):
                continue
            rb = B[e]["rungs"].get(rid)
            rows.append({"ev": e, "id": rid, "ra": ra, "rb": rb, "pay": float(o[0]), "state": state_at_B(rb)})
    evs_used = sorted({r["ev"] for r in rows}, key=lambda e: A[e]["close"])
    print(f"events used {len(evs_used)}; rungs in the band at A {len(rows)}")
    print()
    print("(i) Where did the A-band rungs go by the B-frame (rung counts)")
    print(f"{'event':<26}{'A h':>7}{'B h':>7}{'gap h':>7}{'rungs':>7}" + "".join(f"{s[:22]:>24}" for s in STATES))
    for e in evs_used:
        rs = [r for r in rows if r["ev"] == e]
        print(f"{e:<26}{A[e]['h']:>7.2f}{B[e]['h']:>7.2f}{A[e]['h'] - B[e]['h']:>7.2f}{len(rs):>7}" + "".join(f"{sum(1 for r in rs if r['state'] == s):>24}" for s in STATES))
    tot = {s: sum(1 for r in rows if r["state"] == s) for s in STATES}
    print(f"{'ALL rungs':<26}{'':>7}{'':>7}{'':>7}{len(rows):>7}" + "".join(f"{tot[s]:>24}" for s in STATES))
    left = tot["left UP (mid >= 25c)"] + tot["left DOWN (mid < 10c)"]
    print(f"left the 10-25c mid band by the B-frame: {left} of {len(rows)} rungs (UP {tot['left UP (mid >= 25c)']}, DOWN {tot['left DOWN (mid < 10c)']}); "
          f"still in band {tot['stayed in band'] + tot['in band, spread > 5c']}; no two-sided quote or no market {tot['no two-sided quote'] + tot['no market in the later frame']}")
    ev_left = sum(1 for e in evs_used if any(r["ev"] == e and r["state"] in ("left UP (mid >= 25c)", "left DOWN (mid < 10c)") for r in rows))
    print(f"events with at least one rung leaving the band: {ev_left} of {len(evs_used)}")

    # ------------------------------------------------------------------ the same rungs at both times
    pr = [r for r in rows if two_sided(r["rb"])]
    print()
    print(f"(ii) The SAME rungs priced at A and at B (rungs with a two-sided quote at B: {len(pr)} of {len(rows)}; the {len(rows) - len(pr)} others cannot be bought at B)")
    print(f"{'event':<26}{'rungs':>6}{'YESmid A':>9}{'YESmid B':>9}{'NOask A':>8}{'NOask B':>8}{'cost A c':>9}{'cost B c':>9}{'B-A c':>7}{'net A c':>9}{'net B c':>9}{'YEShits':>8}")
    ev_rows = []
    for e in evs_used:
        rs = [r for r in pr if r["ev"] == e]
        if not rs:
            print(f"{e:<26}{0:>6}   (no rung of this event has a two-sided quote at B)")
            continue
        mA = mean([0.5 * (r["ra"]["yb"] + r["ra"]["ya"]) for r in rs])
        mB = mean([0.5 * (r["rb"]["yb"] + r["rb"]["ya"]) for r in rs])
        nA = mean([1 - r["ra"]["yb"] for r in rs])
        nB = mean([1 - r["rb"]["yb"] for r in rs])
        cA, cB = mean([cost_c(r["ra"]) for r in rs]), mean([cost_c(r["rb"]) for r in rs])
        xA, xB = mean([net_c(r["ra"], r["pay"]) for r in rs]), mean([net_c(r["rb"], r["pay"]) for r in rs])
        hits = int(sum(r["pay"] for r in rs))
        ev_rows.append((mA, mB, nA, nB, cA, cB, xA, xB))
        print(f"{e:<26}{len(rs):>6}{mA:>9.3f}{mB:>9.3f}{nA:>8.3f}{nB:>8.3f}{cA:>9.2f}{cB:>9.2f}{cB - cA:>+7.2f}{xA:>+9.2f}{xB:>+9.2f}{hits:>8}")
    if ev_rows:
        col = [mean([x[i] for x in ev_rows]) for i in range(8)]
        print(f"{'MEAN OF EVENTS':<26}{len(ev_rows):>6}{col[0]:>9.3f}{col[1]:>9.3f}{col[2]:>8.3f}{col[3]:>8.3f}{col[4]:>9.2f}{col[5]:>9.2f}{col[5] - col[4]:>+7.2f}{col[6]:>+9.2f}{col[7]:>+9.2f}")
    rp = lambda f: mean([f(r) for r in pr])
    print(f"{'RUNG-POOLED MEAN':<26}{len(pr):>6}{rp(lambda r: 0.5 * (r['ra']['yb'] + r['ra']['ya'])):>9.3f}{rp(lambda r: 0.5 * (r['rb']['yb'] + r['rb']['ya'])):>9.3f}"
          f"{rp(lambda r: 1 - r['ra']['yb']):>8.3f}{rp(lambda r: 1 - r['rb']['yb']):>8.3f}{rp(lambda r: cost_c(r['ra'])):>9.2f}{rp(lambda r: cost_c(r['rb'])):>9.2f}"
          f"{rp(lambda r: cost_c(r['rb'])) - rp(lambda r: cost_c(r['ra'])):>+7.2f}{rp(lambda r: net_c(r['ra'], r['pay'])):>+9.2f}{rp(lambda r: net_c(r['rb'], r['pay'])):>+9.2f}{int(sum(r['pay'] for r in pr)):>8}")
    print("cost = NO ask + taker fee per contract (100-lot convention), cents; net = (1 - YES payout) - cost, cents, held to settlement; YEShits = rungs whose YES paid.")
    if pr:
        dm = [0.5 * (r["rb"]["yb"] + r["rb"]["ya"]) - 0.5 * (r["ra"]["yb"] + r["ra"]["ya"]) for r in pr]
        print(f"change in YES mid A->B per rung (cents): mean {100 * mean(dm):+.2f}, min {100 * min(dm):+.2f}, max {100 * max(dm):+.2f}; rungs with mid down {sum(1 for d in dm if d < -1e-9)}, unchanged {sum(1 for d in dm if abs(d) <= 1e-9)}, up {sum(1 for d in dm if d > 1e-9)}")

    # ------------------------------------------------------------------ displayed size at the NO ask (the YES bid size)
    print()
    print("(iii) Displayed size at the NO ask (= the YES bid size, ybs) of the A-band rungs")
    print(f"   at A, all {len(rows)} band rungs: {sizes_line([r['ra']['ybs'] or 0.0 for r in rows], sizes_known)}")
    print(f"   at B, the {len(pr)} same rungs with a two-sided quote: {sizes_line([r['rb']['ybs'] or 0.0 for r in pr], sizes_known)}")
    if sizes_known:
        print(f"   rungs whose displayed NO-ask size is below 10 contracts: at A {sum(1 for r in rows if (r['ra']['ybs'] or 0.0) < 10)} of {len(rows)}, at B {sum(1 for r in pr if (r['rb']['ybs'] or 0.0) < 10)} of {len(pr)}")
        print("   per rung (A size -> B size): " + "; ".join(f"{r['id'].rsplit('-T', 1)[1]}: {s0(r['ra']['ybs'])}->{s0(r['rb']['ybs'])}" for r in pr))

    # ------------------------------------------------------------------ the bot's rule applied at each time on its own
    print()
    print(f"(iv) The bot's band rule applied separately at each time (rungs may differ; the rule at B can add rungs that were outside the band at A). Population: the {len([e for e in evs if e in B])} events with a frame in both windows")
    Brows = []
    both = [e for e in evs if e in B]            # every event with a frame in BOTH windows, also those with no band rung at A
    for e in both:
        for rid, rb in sorted(B[e]["rungs"].items()):
            if not in_band(rb):
                continue
            o = outcomes.get(rid)
            if not (isinstance(o, (list, tuple)) and o and o[0] in (0, 1)):
                continue
            Brows.append({"ev": e, "id": rid, "r": rb, "pay": float(o[0]), "was_in_A": any(x["id"] == rid for x in rows)})
    for lab, rs, key in (("entering at A", [{"ev": r["ev"], "id": r["id"], "r": r["ra"], "pay": r["pay"]} for r in rows], "A"), ("entering at B", Brows, "B")):
        by = {}
        for r in rs:
            by.setdefault(r["ev"], []).append(r)
        evm = [mean([net_c(x["r"], x["pay"]) for x in v]) for v in by.values()]
        evc = [mean([cost_c(x["r"]) for x in v]) for v in by.values()]
        print(f"   {lab}: events {len(by)}, rungs {len(rs)}, YES hits {int(sum(x['pay'] for x in rs))}; mean cost {f1(mean(evc), '.2f')} c, mean net {f1(mean(evm))} c per contract (mean of events); "
              f"rung-pooled net {f1(mean([net_c(x['r'], x['pay']) for x in rs]))} c; losing events {sum(1 for v in evm if v < 0)}")
    new_at_B = [r for r in Brows if not r["was_in_A"]]
    print(f"   rungs in the band at B that were NOT in the band at A: {len(new_at_B)} of {len(Brows)}" + (f" (YES hits among them: {int(sum(r['pay'] for r in new_at_B))})" if new_at_B else ""))
    print()
    return {"rows": rows, "pr": pr}


def first_tick(frames, lo=0.6, hi=1.25):
    """event -> the EARLIEST frame with lo <= h <= hi (the bot's first eligible tick: h_lo 0.6, h_hi 1.25, inclusive)."""
    got = {}
    for fr in frames:
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        per = {}
        for m in fr.get("markets") or []:
            if m.get("series") == SERIES and m.get("close") and m["close"] > fr["ts"] and m.get("event"):
                per.setdefault((m["event"], m["close"]), {})[m["id"]] = rec_of(m)
        for (ev, close), rungs in per.items():
            h = (close - fr["ts"]) / 3600.0
            if lo - 1e-9 <= h <= hi + 1e-9 and ev not in got:
                got[ev] = {"ts": fr["ts"], "close": close, "h": h, "rungs": rungs}
    return got


def table5(frames, outcomes):
    """The bot's selection at its first eligible tick (shrink 0.55, edge_min 0.04, px_cap 0.92, 3 rungs, $150 split equally, half the displayed size)."""
    print("=" * 150)
    print("TABLE 5  RECORDED frames: an APPROXIMATE replay of P3-03's own selection and size at its FIRST eligible tick (0.6 <= h <= 1.25), the entry time the bot really gets")
    print("rule per the bot: YES mid in [10c, 25c), spread <= 5c, edge = (1 - 0.55 x mid) - NO ask - fee >= 0.04, NO ask <= 0.92, best 3 by edge, the $150 cap split equally,")
    print("qty = floor(share / (NO ask + fee)) capped at half the displayed YES-bid size. APPROXIMATIONS: the fee used for the edge is the 100-lot fee per contract; the fee charged is")
    print("kalshi_fee on the actual lot. Frames are the engine's own, so this is what the paper bot would have seen at those ticks (no look-ahead: the result is used only to score).")
    ft = first_tick(frames, 0.6, 1.25)
    tot_net, tot_cost, tot_q, nfill = 0.0, 0.0, 0.0, 0
    print(f"{'event':<26}{'tick (UTC)':<19}{'h':>6}  rungs in band / pass edge+cap / bought   qty  cost$   net$  net c/ct  YEShit  size at NO ask")
    for e in sorted(ft, key=lambda e: ft[e]["close"]):
        fr = ft[e]
        cands = []
        nband = 0
        for rid, r in fr["rungs"].items():
            if not in_band(r):
                continue
            nband += 1
            na = 1.0 - r["yb"]
            mid = 0.5 * (r["yb"] + r["ya"])
            fee = fee_pc(na, r["mult"])
            edge = (1.0 - 0.55 * mid) - na - fee
            if edge >= 0.04 - 1e-12 and na <= 0.92 + 1e-12:
                cands.append((edge, rid, r, na, fee))
        cands.sort(key=lambda c: -c[0])
        cands = cands[:3]
        o_ok = all(isinstance(outcomes.get(c[1]), (list, tuple)) and outcomes[c[1]][0] in (0, 1) for c in cands)
        qs, cost, net, hits, sizes = 0.0, 0.0, 0.0, 0, []
        if cands and o_ok:
            share = 150.0 / len(cands)
            for edge, rid, r, na, fee in cands:
                q = int(math.floor(share / (na + fee)))
                depth = r["ybs"] or 0.0
                q = min(q, int(math.floor(depth * 0.5)))
                if q < 1:
                    continue
                pay = float(outcomes[rid][0])
                f = kalshi_fee(na, q, r["mult"])
                qs += q
                cost += q * na + f
                net += q * (1.0 - pay) - (q * na + f)
                hits += int(pay)
                sizes.append(depth)
                nfill += 1
        tot_net += net
        tot_cost += cost
        tot_q += qs
        print(f"{e:<26}{fmt_ts(fr['ts']):<19}{fr['h']:>6.3f}  {nband:>6} / {len(cands):>3} / {len(sizes):>3}  {qs:>14.0f} {cost:>7.2f} {net:>+7.2f}  "
              f"{(100 * net / qs if qs else 0.0):>+8.2f}  {hits:>6}  {sizes}")
    print(f"TOTAL over {len(ft)} events: {nfill} rung orders, {tot_q:.0f} contracts, cost ${tot_cost:.2f}, net ${tot_net:+.2f} ({(100 * tot_net / tot_q if tot_q else 0.0):+.2f} c per contract).")
    print("Compare: pods/P3/NOTES.md and LADDERFAIR-321 quote the snaps backtest of this bot (m1) as 8 fills, +$89.73 on 4 events (quoted, NOT re-run here). This table has fewer rung orders because on")
    print("12-21 the first eligible tick (h <= 1.25) is the 0.732 h frame, where no rung was in the band; the 1.252 h frame is just outside the bot's window. The difference to the backtest is NOT explained.")
    print()


def size_diagnostic(frames):
    """Is '500 contracts displayed' depth or a cap/pattern? Counts over every two-sided KXNATGASD rung quote of every recorded frame 0.4-1.6 h before the close."""
    ybs, yas, both = [], [], 0
    for fr in frames:
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        for m in fr.get("markets") or []:
            if m.get("series") != SERIES or not m.get("close") or m["close"] <= fr["ts"]:
                continue
            h = (m["close"] - fr["ts"]) / 3600.0
            r = rec_of(m)
            if 0.4 <= h <= 1.6 and two_sided(r):
                ybs.append(r["ybs"] or 0.0)
                yas.append(r["yas"] or 0.0)
                both += 1 if (r["ybs"] or 0.0) >= 500 and (r["yas"] or 0.0) >= 500 else 0
    n = len(ybs)
    print("SIZE DIAGNOSTIC (recorded frames, every two-sided KXNATGASD rung quote 0.4-1.6 h before the close, all rungs, any price)")
    print(f"   quotes {n}; YES-bid size (= NO-ask size) >= 500: {sum(1 for x in ybs if x >= 500)}, exactly 500.0: {sum(1 for x in ybs if x == 500.0)}, < 10: {sum(1 for x in ybs if x < 10)};"
          f" YES-ask size >= 500: {sum(1 for x in yas if x >= 500)}; both sides >= 500: {both}; largest YES-bid size {max(ybs) if ybs else 'n/a'}")
    print(f"   YES-bid sizes from 10 up to under 500: {sum(1 for x in ybs if 10 <= x < 500)} of {n}. Sizes are bimodal (500 or more, or under 10). A round 500 on one side only looks like a cap or one resting order; it is"
          " displayed size, and this run does not say which.")
    print()


def inventory(frames_iter, label, lo=0.4, hi=1.6):
    """every frame of every KXNATGASD event with its hours to the close, so the reader sees where the frames are (no prices)."""
    per = {}
    allts = []
    for fr in frames_iter:
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        allts.append(fr["ts"])
        seen = {}
        for m in fr.get("markets") or []:
            if m.get("series") == SERIES and m.get("close") and m["close"] > fr["ts"] and m.get("event"):
                seen[m["event"]] = m["close"]
        for e, c in seen.items():
            h = (c - fr["ts"]) / 3600.0
            if lo <= h <= hi:
                per.setdefault(e, []).append(round(h, 3))
    print(f"frame inventory, {label}: hours to the close of every frame between {lo} and {hi} h")
    for e, hs in sorted(per.items())[-12:]:
        print(f"   {e}: {sorted(hs, reverse=True)}")
    if allts:
        gaps = sorted((b - a) / 60.0 for a, b in zip(allts, allts[1:]) if b - a < 4 * 3600)
        if gaps:
            print(f"   frame spacing (minutes, gaps under 4 h): median {gaps[len(gaps) // 2]:.1f}, min {gaps[0]:.1f}, max {gaps[-1]:.1f}, n {len(gaps)}")


def main():
    outcomes = panel.outcomes(DATA)
    print("p3-03-h-drift-2026-12-26: rung-mid drift from the bot's first possible entry (about 1.25 h before the close) to the cell study's quote (about 1.0 h before).")
    print("A SIZING of the entry-timing difference on a handful of events. It proves nothing about edge. Read-only; every number below is from this run.")
    print(f"coverage: {panel.coverage(DATA)}")
    print()
    inventory(panel.frames(DATA), "RECORDED frames (engine, ~30 min apart, real displayed size, with perps)")
    print()

    rec_frames = list(panel.frames(DATA))
    asked_A, asked_B = ("A", (1.15, 1.35)), ("B", (0.9, 1.1))
    fb_A, fb_B = ("A2", (1.10, 1.35)), ("B2", (0.60, 0.90))
    got = collect(rec_frames, outcomes, dict([asked_A, asked_B, fb_A, fb_B]))
    table("TABLE 1  RECORDED frames, windows AS ASKED (A = last frame in 1.15-1.35 h, B = last frame in 0.9-1.1 h)", got, outcomes, asked_A, asked_B, True,
          "source: panel.frames (the engine's own frames: real displayed size, best bid/ask at the moment of the tick)")
    table("TABLE 2  RECORDED frames, FALLBACK windows (A' = last frame in 1.10-1.35 h, B' = last frame in 0.60-0.90 h): about a HALF-hour step, not the 0.25 h asked", got, outcomes,
          fb_A, fb_B, True,
          "source: panel.frames. DEVIATION from the question, declared in the header: no recorded frame lies in 0.9-1.1 h, so B' is the last tick before the 0.6 h end of the bot's window.")
    del rec_frames

    print()
    inventory(panel.history_frames(DATA), "HOURLY CANDLE frames (Kalshi history: ONE closing bid/ask an hour, size 0, no perps)", lo=0.4, hi=3.1)
    print()
    c_A, c_B = ("A", (1.15, 1.35)), ("B", (0.9, 1.1))
    c_A2 = ("A2", (1.9, 2.1))
    gotc = collect(panel.history_frames(DATA), outcomes, dict([c_A, c_B, c_A2]))
    table("TABLE 3  HOURLY CANDLE CLOSES (Kalshi history frames), windows AS ASKED (A = 1.15-1.35 h, B = 0.9-1.1 h)", gotc, outcomes, c_A, c_B, False,
          "source: panel.history_frames. DIFFERENCES from recorded frames: yb/ya are the CLOSING best bid and ask of that hour (one quote an hour, nothing in between), sizes are 0 (depth unknown), no perps.")
    table("TABLE 4  HOURLY CANDLE CLOSES, SUBSTITUTE (A'' = the candle at 2.0 h, window 1.9-2.1 h; B = the candle at 1.0 h): a ONE-HOUR step, four times the 0.25 h asked", gotc, outcomes,
          c_A2, c_B, False,
          "source: panel.history_frames (same three differences as table 3). The cell study's quote is the 1.0 h candle (B); the bot enters earlier. Hourly candles have no 1.25 h point, so the earlier point is 2.0 h.")
    table5(panel.frames(DATA), outcomes)
    size_diagnostic(panel.frames(DATA))
    print("NOT TESTED / NOT CLAIMED: no edge; no significance (a handful of events in tables 1-2, a few dozen in 3-4, one season, one regime); displayed size is not proven fillable; the candle table's")
    print("closing quotes are not tradable quotes; the live bot's ticks fall wherever the 30-min tick phase puts them, which can be neither 1.25 h nor 1.0 h before a given close.")


if __name__ == "__main__":
    main()
