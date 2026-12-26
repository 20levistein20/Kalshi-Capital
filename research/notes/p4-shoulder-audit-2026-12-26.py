#!/usr/bin/env python3
"""Independent audit of the P4 'AAA last-hour shoulder NO' claim. Written from scratch; reads data/ only through
engine.panel (history_frames, outcomes). Writes nothing but stdout (redirect to the .out.txt)."""
import math, sys, statistics as st, datetime as dt, collections
from zoneinfo import ZoneInfo
sys.path.insert(0, "/home/claude/kalshi-capital")
from engine import panel

DATA = "/home/claude/kalshi-capital/data"
SERIES = ("KXAAAGASD", "KXDIESELD")
ET = ZoneInfo("America/New_York")


def fee_pc(price):
    """Taker fee per contract on a 100-lot at `price` (dollars): ceil_to_cent(0.07*100*p*(1-p))/100."""
    c = round(price * 100, 6)                       # price in cents (may be fractional)
    raw_cents = 7.0 * c * (100.0 - c) / 100.0       # cents for 100 contracts
    return math.ceil(raw_cents - 1e-9) / 100.0 / 100.0 if raw_cents > 0 else 0.0


def load(hmin, hmax):
    """obs[(event)] = {rung id: record} at the LAST frame with hmin <= hours_to_close <= hmax, per rung."""
    last = {}
    for fr in panel.history_frames(DATA):
        ts = fr["ts"]
        for m in fr["markets"]:
            if m.get("series") not in SERIES:
                continue
            h = (m["close"] - ts) / 3600.0
            if h < hmin or h > hmax:
                continue
            cur = last.get(m["id"])
            if cur is None or ts > cur["ts"]:
                last[m["id"]] = dict(m, ts=ts, h=h)
    return last


def build(last, out, band=(0.10, 0.25), maxspr=0.05):
    ev = collections.defaultdict(list)
    for r in last.values():
        ev[r["event"]].append(r)
    rows = []
    for e, rs in ev.items():
        # two-sided quotes only
        q = [r for r in rs if r.get("yb") is not None and r.get("ya") is not None and 0 < r["yb"] < r["ya"] < 1
             and (r.get("strike") or {}).get("type") == "greater" and r["id"] in out]
        if not q:
            continue
        for r in q:
            r["mid"] = (r["yb"] + r["ya"]) / 2
        # ladder centre = highest strike whose best-estimate YES price is >= 0.5, using ALL rungs of the event with at
        # least one side quoted (two-sided: mid; bid only: bid; ask only: ask), so sparse ladders still get a centre
        est = []
        for r in rs:
            yb, ya = r.get("yb"), r.get("ya")
            if yb is not None and ya is not None and yb < ya:
                est.append((r["strike"]["floor"], (yb + ya) / 2))
            elif yb is not None:
                est.append((r["strike"]["floor"], yb))
            elif ya is not None:
                est.append((r["strike"]["floor"], ya))
        hi = [k for k, v in est if v >= 0.5]
        cs = max(hi) if hi else float("-inf")
        inb = [r for r in q if band[0] - 1e-9 <= r["mid"] <= band[1] + 1e-9 and round(r["ya"] - r["yb"], 4) <= maxspr + 1e-9]
        if not inb:
            continue
        for r in inb:
            n = round(1 - r["yb"], 4)
            f = fee_pc(n)
            res = out[r["id"]][0]
            r["no"], r["fee"], r["res"] = n, f, res
            r["net"] = (1.0 - res) - n - f
            r["edge"] = (1 - 0.5 * r["mid"]) - n - f           # bot's pre-trade edge (shrink 0.5)
        above = sorted([r for r in inb if r["strike"]["floor"] > cs], key=lambda r: r["strike"]["floor"])
        first = above[0] if above else None
        bot = [r for r in inb if r["edge"] >= 0.03 and r["no"] <= 0.92]
        bot = max(bot, key=lambda r: r["edge"]) if bot else None
        rows.append({"event": e, "series": rs[0]["series"], "close": rs[0]["close"], "inb": inb, "first": first,
                     "bot": bot, "ctr": cs, "n_q": len(q), "lowest": min(inb, key=lambda r: r["strike"]["floor"])})
    return rows


CDAY_MODE = "utc"      # close day = UTC date of the close = the date in the ticker (diesel closes 05:59Z/04:59Z, gas 03:59Z/04:59Z)


def cday(close):
    if CDAY_MODE == "et":
        return dt.datetime.fromtimestamp(close, ET).date().isoformat()
    return dt.datetime.fromtimestamp(close, dt.timezone.utc).date().isoformat()


def per_event_value(row, mode):
    if mode == "first":
        return row["first"]["net"] if row["first"] else None
    if mode == "bot":
        return row["bot"]["net"] if row["bot"] else None
    if mode == "lowest":
        return row["lowest"]["net"]
    if mode == "mean":
        return st.mean(r["net"] for r in row["inb"])
    raise ValueError


def summarise(rows, mode, label, skip=0, show_losers=True, out=print):
    ev = [(r, per_event_value(r, mode)) for r in rows]
    ev = [(r, v) for r, v in ev if v is not None]
    days = collections.defaultdict(list)
    for r, v in ev:
        days[cday(r["close"])].append(v)
    keys = sorted(days)
    if skip:
        keys = keys[skip:-skip]
    ev = [(r, v) for r, v in ev if cday(r["close"]) in set(keys)]
    dv = {k: st.mean(days[k]) for k in keys}
    n_e, n_d = len(ev), len(keys)
    if n_d < 3:
        out(f"[{label}|{mode}] too few days ({n_d})"); return None
    ve = [v for _, v in ev]
    vd = list(dv.values())
    mean_e = st.mean(ve) * 100
    mean_d = st.mean(vd) * 100
    sd_d = st.stdev(vd) * 100
    t = mean_d / (sd_d / math.sqrt(n_d))
    losers = [(k, dv[k] * 100) for k in keys if dv[k] < 0]
    # hit rate / break-even (on chosen rungs; for 'mean' mode on all in-band rungs)
    if mode == "mean":
        rungs = [x for r, _ in ev for x in r["inb"]]
    else:
        rungs = [r[mode] for r, _ in ev]
    hit = st.mean(x["res"] for x in rungs)
    avg_no = st.mean(x["no"] for x in rungs)
    avg_fee = st.mean(x["fee"] for x in rungs)
    be = 1 - avg_no - avg_fee
    avg_mid = st.mean(x["mid"] for x in rungs)
    # exact binomial: P(X <= observed YES hits) if the true YES rate equalled the break-even rate
    k = int(round(sum(x["res"] for x in rungs))); nn = len(rungs)
    pb = sum(math.comb(nn, i) * be ** i * (1 - be) ** (nn - i) for i in range(k + 1))
    # bootstrap over close days of the mean daily net
    import random
    rnd = random.Random(7)
    bs = sorted(st.mean(rnd.choice(vd) for _ in vd) * 100 for _ in range(4000))
    out(f"[{label}|{mode}] events={n_e} days={n_d} net/ev={mean_e:+.2f}c net/day={mean_d:+.2f}c sd_day={sd_d:.2f}c t_day={t:+.2f} "
        f"losing_days={len(losers)} | YEShit={hit*100:.1f}% (n_rungs={len(rungs)}) avg_mid={avg_mid*100:.1f}c avg_NOpx={avg_no*100:.1f}c "
        f"avg_fee={avg_fee*100:.2f}c breakeven_YEShit={be*100:.1f}% YEShits={k}/{nn} P(<=hits|breakeven)={pb:.3f} "
        f"boot95day=[{bs[100]:+.1f},{bs[3899]:+.1f}]c")
    if show_losers:
        for k, v in losers:
            out(f"    losing day {k}: {v:+.2f}c  (events {len(days[k])}: " +
                ", ".join(f"{r['series'][2:5]} {r[mode]['strike']['floor'] if mode!='mean' else 'mean'} "
                          f"{'YES' if (r[mode]['res'] if mode!='mean' else 0)==1 else ''}" for r, _ in ev if cday(r['close']) == k) + ")")
    return dict(n_e=n_e, n_d=n_d, mean_e=mean_e, mean_d=mean_d, t=t, losers=losers, hit=hit, be=be, dv=dv)


def main():
    out = panel.outcomes(DATA)
    print("outcomes loaded:", len(out))
    res = {}
    for name, (lo, hi) in {"H0.5-1.5": (0.5, 1.5), "H1.5-2.5": (1.5, 2.5)}.items():
        last = load(lo, hi)
        rows = build(last, out)
        res[name] = rows
        print(f"\n===== window {name}: rungs observed={len(last)}, events with in-band rung(s)={len(rows)}")
        print("hours-to-close of the frames used (min / median / max):",
              f"{min(r['h'] for r in last.values()):.3f} / {st.median(r['h'] for r in last.values()):.3f} / {max(r['h'] for r in last.values()):.3f}")
        for mode in ("first", "lowest", "bot", "mean"):
            summarise(rows, mode, name + " full")
        for mode in ("first", "lowest", "bot", "mean"):
            summarise(rows, mode, name + " skip5+5", skip=5, show_losers=False)

    # ---------- (a) staleness
    print("\n===== (a) minutes between frame time and close, EVERY chosen observation (window 0.5-1.5h)")
    rows = res["H0.5-1.5"]
    for mode in ("first", "lowest", "bot"):
        mins = [(r["close"] - r[mode]["ts"]) / 60 for r in rows if r.get(mode)]
        c = collections.Counter(round(m) for m in mins)
        print(f"{mode}: n={len(mins)} min={min(mins):.1f} median={st.median(mins):.1f} max={max(mins):.1f}; counts by rounded minutes: {dict(sorted(c.items()))}")
        # frame vs ts alignment: candle covers [ts-60m, ts]; the quote is the CLOSE of that candle, i.e. as of ts
    allm = [(r["close"] - x["ts"]) / 60 for r in rows for x in r["inb"]]
    c = collections.Counter(round(m) for m in allm)
    print(f"all in-band rungs: n={len(allm)} min={min(allm):.1f} max={max(allm):.1f} counts: {dict(sorted(c.items()))}")
    cl = collections.Counter(((r['close'] % 86400) / 3600) for r in rows)
    print("close time-of-day UTC (hours) counts:", dict(cl))
    # traded in the candle? (volh>0) -> quote refreshed in that hour; zero-volume hours may be carried quotes
    for mode in ("first", "lowest", "bot"):
        xs = [r[mode] for r in rows if r.get(mode)]
        tr = [x for x in xs if (x.get("volh") or 0) > 0]
        nt = [x for x in xs if not (x.get("volh") or 0) > 0]
        print(f"{mode}: chosen rungs with trades in the hour candle={len(tr)}, with none={len(nt)}; "
              f"net traded={st.mean(x['net'] for x in tr)*100 if tr else float('nan'):+.2f}c  net no-trade={st.mean(x['net'] for x in nt)*100 if nt else float('nan'):+.2f}c")
    # candles missing: rungs whose hour candle at ~1h exists but event has no candle in the hour => compare coverage
    # how many events had a frame at 0.5-1.5h at all, vs events in the sample
    allev = collections.Counter()
    for fr in panel.history_frames(DATA):
        pass
    # staleness proxy: compare the quote with the quote one hour earlier and 'last' trade price
    for mode in ("first", "lowest", "bot"):
        xs = [r[mode] for r in rows if r.get(mode)]
        lastgap = [abs(x["mid"] - x["last"]) for x in xs if x.get("last") is not None]
        print(f"{mode}: mean |mid-last candle trade|={st.mean(lastgap)*100:.1f}c (n={len(lastgap)}); mean spread={st.mean(x['ya']-x['yb'] for x in xs)*100:.2f}c")

    # ---------- splits
    print("\n===== splits (first-rung rule, window 0.5-1.5h)")
    for s in SERIES:
        summarise([r for r in rows if r["series"] == s], "first", f"series {s}", show_losers=False)
    ordered = sorted({cday(r["close"]) for r in rows})
    mid = ordered[len(ordered) // 2]
    summarise([r for r in rows if cday(r["close"]) < mid], "first", f"first half (<{mid})", show_losers=False)
    summarise([r for r in rows if cday(r["close"]) >= mid], "first", f"second half (>={mid})", show_losers=False)
    # mean-of-rungs with different price levels: calibration by mid bucket
    print("\n===== calibration of in-band rungs (all in-band rungs, 0.5-1.5h): YES hit by mid bucket")
    b = collections.defaultdict(list)
    for r in rows:
        for x in r["inb"]:
            b[int(x["mid"] * 100 // 5 * 5)].append(x)
    for k in sorted(b):
        xs = b[k]
        print(f"  mid {k}-{k+5}c: n={len(xs)} mean mid={st.mean(x['mid'] for x in xs)*100:.1f}c YEShit={st.mean(x['res'] for x in xs)*100:.1f}% net/NO={st.mean(x['net'] for x in xs)*100:+.2f}c")
    print("\nfirst-rung dates and result (window 0.5-1.5h):")
    for r in sorted(rows, key=lambda r: r["close"]):
        if r["first"]:
            x = r["first"]
            print(f"  {cday(r['close'])} {r['series']} strike {x['strike']['floor']} yb={x['yb']:.2f} ya={x['ya']:.2f} min_to_close={(r['close']-x['ts'])/60:.0f} res={x['res']:.0f} net={x['net']*100:+.1f}c")


if __name__ == "__main__":
    main()
    print("\n\n##### SENSITIVITY: close day = ET calendar date of the close (splits gas/diesel of one ticker date)")
    CDAY_MODE = "et"
    out_ = panel.outcomes(DATA)
    for nm, (lo, hi) in {"H0.5-1.5": (0.5, 1.5), "H1.5-2.5": (1.5, 2.5)}.items():
        rows_ = build(load(lo, hi), out_)
        for mode in ("first", "bot", "mean"):
            summarise(rows_, mode, nm + " ET-day full", show_losers=False)
            summarise(rows_, mode, nm + " ET-day skip5+5", skip=5, show_losers=False)
