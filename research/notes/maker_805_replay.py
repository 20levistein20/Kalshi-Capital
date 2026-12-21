#!/usr/bin/env python3
"""MAKER-805 replay: the m3 ladder-fit maker over the recorded frames (read-only on data/; runs in a temp sandbox).

  python3 -I research/notes/maker_805_replay.py [path-to-strategy] [--ub] [--params '{"mae_mult": 3.0}']

What it does (every number it prints comes from code run here, nothing is typed in):
  A  the real engine (run_tick, broker, maker queue) over every recorded snapshot, with the recorder's depth
     (`lv`) and prints overlaid from data/episodes at the same step; prints stamped after their step are dropped
     (the replay rule, a lower bound) unless --ub keeps them (an upper bound);
  B  the funnel the bot logs every tick (in-window, anchors, interior, young, gap, pass, post), by series, day and reason;
  C  every new order: its price, its leave-one-out fair, and its markout at the next frame (mid and bid) as if filled;
  D  fills the broker gave, with markout at +1 and +2 frames;
  E  the eligibility calendar for the next five weekdays from the strategy's own schedule and the measured rates.
"""
import collections
import datetime as dt
import gzip
import json
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import backtest as B  # noqa: E402
from engine.recorder import read_episode  # noqa: E402
from engine.runner import run_tick  # noqa: E402
from engine.store import read_lines  # noqa: E402

LINE = re.compile(r"^(\w+) win(\d+) anc(\d+) int(\d+) yng(\d+) gap(\d+) pass(\d+) mae([\d.]+)c thr([\d.]+)c(?: bp(-?\d+))? rank(\d+) blk(\d+) kept(\d+) post(\d+)(?: (\w+))?$")
UTC = dt.timezone.utc


def hhmm(ts):
    return dt.datetime.fromtimestamp(ts, UTC).strftime("%m-%d %H:%M")


def day(ts):
    return dt.datetime.fromtimestamp(ts, UTC).strftime("%m-%d")


def load_frames(prints_mode):
    snaps = B.ledger_snaps(str(ROOT / "data"), 14)
    eps = {}
    for d in sorted((ROOT / "data" / "episodes").glob("*")):
        meta, steps, _ = read_episode(d)
        for s in steps:
            eps[round(s["ts"], 3)] = s
    out = []
    for sn in snaps:
        st = eps.get(round(sn["ts"], 3))
        sn = dict(sn)
        sn["markets"] = [dict(m) for m in sn["markets"]]
        trades = {}
        if st:
            books = st.get("books") or {}
            for m in sn["markets"]:
                b = books.get(m["id"][2:])
                if b and (b.get("yes") or b.get("no")):
                    m["lv"] = {"yes": b.get("yes") or [], "no": b.get("no") or []}
            for p in st.get("trades") or []:
                if prints_mode == "ub" or p["ts"] <= sn["ts"]:
                    trades.setdefault("K:" + p["t"], []).append({"ts": p["ts"], "yp": p["yp"], "n": p["n"], "side": p["side"]})
        sn["trades"] = trades
        out.append(sn)
    return out


def mk_lookup(frames):
    return [{m["id"]: m for m in f["markets"]} for f in frames]


def tok_marks(m, side):
    if m is None:
        return None, None
    if side == "Y":
        b, a = m.get("yb"), m.get("ya")
    else:
        b, a = m.get("nb"), m.get("na")
    if b is None or a is None:
        return None, None
    return (b + a) / 2.0, b


def run(path, params, frames, label):
    modname, cls = B._load(path)
    tmp = B._sandbox(modname, cls.POD, params)
    by = mk_lookup(frames)
    seen, posts, notes = set(), [], []
    try:
        for i, snap in enumerate(frames):
            run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=False)
            a = json.load(open(tmp / "data" / "accounts" / "BT-1.json"))
            notes.append((i, snap["ts"], list(a.get("notes") or []), a.get("last_error")))
            for o in a.get("orders", []):
                if o["id"] not in seen:
                    seen.add(o["id"])
                    posts.append({"i": i, "ts": snap["ts"], "inst": o["inst"], "side": o["side"], "qty": o["qty"], "px": o["limit"],
                                  "fair": o.get("fair"), "tag": o.get("tag")})
        fills = []
        fdir = tmp / "data" / "fills"
        if fdir.exists():
            for p in sorted(fdir.glob("*.jsonl")):
                fills += [f for f in read_lines(p) if f.get("bot") == "BT-1"]
        acct = json.load(open(tmp / "data" / "accounts" / "BT-1.json"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return {"label": label, "cls": cls, "posts": posts, "notes": notes, "fills": fills, "by": by, "acct": acct}


def funnel(res):
    rows = []
    for i, ts, ns, err in res["notes"]:
        for n in ns:
            mt = LINE.match(n)
            if mt:
                g = mt.groups()
                rows.append({"i": i, "ts": ts, "ser": g[0], "win": int(g[1]), "anc": int(g[2]), "int": int(g[3]), "yng": int(g[4]),
                             "gap": int(g[5]), "pass": int(g[6]), "mae": float(g[7]), "thr": float(g[8]),
                             "bp": None if g[9] is None else int(g[9]), "rank": int(g[10]), "blk": int(g[11]), "kept": int(g[12]), "post": int(g[13]), "why": g[14] or ""})
    return rows


def excl_lines(res):
    c = collections.Counter()
    for i, ts, ns, err in res["notes"]:
        for n in ns:
            if n.startswith("excl "):
                c[n] += 1
    return c


def markouts(res, posts):
    """Per order: price paid vs the same token's mid and bid at the next frame and two frames on, if it had filled."""
    out = []
    by = res["by"]
    for o in posts:
        if o["side"] != "buy":
            continue
        mid_id, side = o["inst"][:-2], o["inst"][-1]
        r = {"o": o}
        for k in (1, 2):
            j = o["i"] + k
            if j < len(by):
                mid, bid = tok_marks(by[j].get(mid_id), side)
                r[f"mid{k}"] = None if mid is None else mid - o["px"]
                r[f"bid{k}"] = None if bid is None else bid - o["px"]
        mid0, _ = tok_marks(by[o["i"]].get(mid_id), side)
        fs = o["fair"] if side == "Y" else (None if o["fair"] is None else 1.0 - o["fair"])
        r["edge"] = None if fs is None else fs - o["px"]
        r["mid0_minus_px"] = None if mid0 is None else mid0 - o["px"]
        r["fs_minus_mid"] = None if (mid0 is None or fs is None) else fs - mid0
        out.append(r)
    return out


def avg(xs):
    xs = [x for x in xs if x is not None]
    return (sum(xs) / len(xs)) if xs else None


def c(x):
    return "n/a" if x is None else f"{x * 100:+.2f}c"


def report(res, title):
    print(f"\n===== {title} =====")
    fr = funnel(res)
    print(f"ticks {len(res['notes'])}  errors {sum(1 for n in res['notes'] if n[3])}  first {hhmm(res['notes'][0][1])}  last {hhmm(res['notes'][-1][1])}")
    print("excl lines:", dict(excl_lines(res)) and sorted(excl_lines(res).items())[:3])
    # B: funnel
    print("\n-- B. funnel (sums over ticks; 'ticks' = tick-series rows) by series and UTC day")
    agg = collections.defaultdict(lambda: collections.Counter())
    for r in fr:
        for key in ((r["ser"], "ALL"), (r["ser"], day(r["ts"]))):
            a = agg[key]
            a["ticks"] += 1
            a["win>0"] += r["win"] > 0
            a["fit"] += r["anc"] > 0
            a["win"] += r["win"]
            a["anc"] += r["anc"]
            a["int"] += r["int"]
            a["yng"] += r["yng"]
            a["gap"] += r["gap"]
            a["pass"] += r["pass"]
            a["rank"] += r["rank"]
            a["blk"] += r["blk"]
            a["kept"] += r["kept"]
            a["post"] += r["post"]
            a["pass>0"] += r["pass"] > 0
    print(f"{'series/day':<16}{'ticks':>6}{'win>0':>7}{'fit':>5}{'Σwin':>7}{'Σanc':>7}{'Σint':>7}{'Σyng':>6}{'Σgap':>6}{'Σpass':>7}{'pass>0':>8}{'Σrank':>7}{'Σblk':>6}{'Σkept':>7}{'Σpost':>7}")
    for key in sorted(agg):
        a = agg[key]
        print(f"{key[0] + ' ' + key[1]:<16}{a['ticks']:>6}{a['win>0']:>7}{a['fit']:>5}{a['win']:>7}{a['anc']:>7}{a['int']:>7}{a['yng']:>6}{a['gap']:>6}{a['pass']:>7}{a['pass>0']:>8}{a['rank']:>7}{a['blk']:>6}{a['kept']:>7}{a['post']:>7}")
    bad = [r for r in fr if not r["why"] and r["pass"] != r["rank"] + r["blk"] + r["kept"] + r["post"]]
    print(f"funnel identity on un-pulled ticks (pass = rank + blk + kept + post): {len([r for r in fr if not r['why']]) - len(bad)} of {len([r for r in fr if not r['why']])} ticks hold")
    why = collections.Counter((r["ser"], r["why"] or "-") for r in fr)
    print("tick-series by pull/skip reason:", sorted(why.items()))
    wp = collections.Counter()
    for r in fr:
        if r["why"]:
            wp[(r["ser"], r["why"])] += r["pass"]
    print("edge-test passes that the pull/skip reason suppressed (would-be passes):", sorted(wp.items()))
    bps = collections.defaultdict(list)
    for r in fr:
        if r["bp"] is not None:
            bps[r["ser"]].append(r["bp"])
    for s, v in bps.items():
        v2 = sorted(abs(x) for x in v)
        print(f"fitted centre vs perp level, bp: {s} n={len(v)} median|bp|={v2[len(v2) // 2]} max|bp|={v2[-1]}")
    mae = collections.defaultdict(list)
    for r in fr:
        if r["anc"] > 0:
            mae[r["ser"]].append(r["mae"])
    for s, v in mae.items():
        print(f"running interior LOO MAE (c) at fit ticks: {s} n={len(v)} mean={sum(v) / len(v):.2f} min={min(v):.2f} max={max(v):.2f}")
    thr = collections.defaultdict(list)
    for r in fr:
        if r["anc"] > 0:
            thr[r["ser"]].append(r["thr"])
    for s, v in thr.items():
        print(f"threshold (c) at fit ticks: {s} min={min(v):.1f} median={sorted(v)[len(v) // 2]:.1f} max={max(v):.1f}")
    # C: orders
    posts = [o for o in res["posts"]]
    buys = [o for o in posts if o["side"] == "buy"]
    sells = [o for o in posts if o["side"] == "sell"]
    print(f"\n-- C. new orders: {len(posts)} ({len(buys)} buys, {len(sells)} sells)")
    byday = collections.Counter((day(o["ts"]), o["inst"].split(":")[1].split("-")[0]) for o in posts)
    print("orders by UTC day and series:", sorted(byday.items()))
    uniq = collections.OrderedDict()
    for o in buys:
        uniq.setdefault(o["inst"], []).append(o)
    print(f"distinct tokens quoted: {len(uniq)}; orders per token: {sorted((len(v) for v in uniq.values()), reverse=True)[:12]}")
    mo = markouts(res, posts)
    print(f"edge at post (fair side - price, LOO), mean {c(avg([r['edge'] for r in mo]))}  min {c(min([r['edge'] for r in mo if r['edge'] is not None], default=None))}  max {c(max([r['edge'] for r in mo if r['edge'] is not None], default=None))}")
    print(f"mid now - price (half-spread plus), mean {c(avg([r['mid0_minus_px'] for r in mo]))}; fair side - mid, mean {c(avg([r['fs_minus_mid'] for r in mo]))}")
    for k in (1, 2):
        xs_m = [r.get(f"mid{k}") for r in mo]
        xs_b = [r.get(f"bid{k}") for r in mo]
        n = len([x for x in xs_m if x is not None])
        print(f"markout if filled at the quote, +{k} frame: mid {c(avg(xs_m))}  bid {c(avg(xs_b))}  (n={n} orders)")
    # same, split by series
    for s in ("KXGOLDD", "KXWTI"):
        sub = [r for r in mo if r["o"]["inst"].split(":")[1].startswith(s + "-")]
        if sub:
            print(f"   {s}: n={len(sub)} edge {c(avg([r['edge'] for r in sub]))}  +1 mid {c(avg([r.get('mid1') for r in sub]))} bid {c(avg([r.get('bid1') for r in sub]))}  +2 mid {c(avg([r.get('mid2') for r in sub]))}")
    # D: fills
    fills = [f for f in res["fills"] if f["side"] in ("buy", "sell")]
    print(f"\n-- D. fills from the broker: {len(fills)} rows, {sum(f['qty'] for f in fills):.0f} contracts, fees ${sum(f.get('fee', 0.0) for f in fills):.2f}, maker {sum(1 for f in fills if f.get('maker'))}")
    by = res["by"]
    ts_idx = {round(sn_ts, 3): i for i, (_, sn_ts, _, _) in enumerate(res["notes"])}
    for f in fills[:40]:
        i = ts_idx.get(round(f["ts"], 3))
        mid_id, side = f["inst"][:-2], f["inst"][-1]
        mm = ""
        if i is not None and i + 1 < len(by):
            mid, bid = tok_marks(by[i + 1].get(mid_id), side)
            if mid is not None:
                mm = f"  next mid-px {c(mid - f['px'])} bid-px {c(bid - f['px'])}"
        print(f"   {hhmm(f['ts'])} {f['inst'].split(':')[1]}:{side} {f['side']} {f['qty']:.0f} @ {f['px']:.2f} fair {f.get('fair')} edge {f.get('edge')}{mm}")
    a = res["acct"]
    print(f"account at end: rej {a.get('rej')} last_reject {a.get('last_reject')} last_error {a.get('last_error')} status {a.get('status')}")


def loo_table(cls, frames, ser, stop_min=45.0, max_hours=30.0, min_anchors=5, min_span=0.30, lo=0.10, hi=0.90):
    """Independent re-derivation of the strategy's anchors and leave-one-out fairs (calls only its public ladder_fit).
    Returns {frame index: {market id: (fair_loo, mid, bid_yes, ask_yes)}} for the interior anchors of the nearest event."""
    bot = cls()
    out = {}
    for i, f in enumerate(frames):
        ms = [m for m in f["markets"] if m.get("series") == ser and m.get("yb") is not None and m.get("ya") is not None
              and m.get("strike") and m.get("close")]
        ok = [m for m in ms if m["close"] - f["ts"] > stop_min * 60.0]
        if not ok:
            continue
        c0 = min(m["close"] for m in ok)
        if c0 - f["ts"] > max_hours * 3600.0:
            continue
        anc = []
        for m in ok:
            if m["close"] != c0:
                continue
            st = m["strike"]
            mid = (m["yb"] + m["ya"]) / 2.0
            if st.get("type") in ("greater", "greater_or_equal") and st.get("floor") is not None and lo <= mid <= hi:
                anc.append((float(st["floor"]), mid, m))
        anc.sort(key=lambda r: r[0])
        if len(anc) < min_anchors or abs(anc[0][1] - anc[-1][1]) < min_span:
            continue
        if bot.ladder_fit([(k, mid) for k, mid, _ in anc]) is None:
            continue
        row = {}
        for j in range(1, len(anc) - 1):
            rest = [(k, mid) for q, (k, mid, _) in enumerate(anc) if q != j]
            if len(rest) < min_anchors - 1 or abs(rest[0][1] - rest[-1][1]) < min_span:
                continue
            r = bot.ladder_fit(rest)
            if r is None:
                continue
            fl = min(0.995, max(0.005, B_ncdf((r[0] - anc[j][0]) / r[1])))
            row[anc[j][2]["id"]] = (fl, anc[j][1], anc[j][2]["yb"], anc[j][2]["ya"])
        if row:
            out[i] = row
    return out


def B_ncdf(z):
    from engine.sdk import norm_cdf
    return norm_cdf(z)


def lead_test(cls, frames, res):
    """F. Does the leave-one-out fair lead the next frame's mid? y = mid(t+1) - mid(t) on x = fair_loo - mid(t), interior rungs.
    Pooled OLS slope through the origin and a bootstrap over ticks (2000 resamples, seed 7). Also the gain of buying the
    cheap side at the mid when |x| clears the strategy's own threshold proxy (2c)."""
    import random
    print("\n-- F. does the LOO fair lead the next frame's mid? (all interior rungs of the nearest event, not only posts)")
    by = res["by"]
    funnel_int = collections.defaultdict(int)
    for r in funnel(res):
        funnel_int[r["ser"]] += r["int"] if r["anc"] > 0 else 0
    for ser in ("KXGOLDD", "KXWTI"):
        tab = loo_table(cls, frames, ser)
        n_int = sum(len(v) for v in tab.values())
        print(f" {ser}: re-derived interior LOO rungs {n_int} over {len(tab)} frames; the bot's logged Σint (fit ticks only, before its perp/basis/pull skips) {funnel_int[ser]}")
        pairs = []                                          # (tick index, x, y)
        for i, row in tab.items():
            if i + 1 >= len(frames) or frames[i + 1]["ts"] - frames[i]["ts"] > 3000:
                continue
            for mid_id, (fl, mid, yb, ya) in row.items():
                m1 = by[i + 1].get(mid_id)
                if m1 is None or m1.get("yb") is None or m1.get("ya") is None:
                    continue
                pairs.append((i, fl - mid, (m1["yb"] + m1["ya"]) / 2.0 - mid))
        if len(pairs) < 10:
            print("   too few pairs:", len(pairs))
            continue

        def beta(rows):
            sxx = sum(x * x for _, x, _ in rows)
            return sum(x * y for _, x, y in rows) / sxx if sxx > 0 else float("nan")
        b0 = beta(pairs)
        ticks = sorted({i for i, _, _ in pairs})
        grp = collections.defaultdict(list)
        for pr in pairs:
            grp[pr[0]].append(pr)
        rng = random.Random(7)
        bs = []
        for _ in range(2000):
            rows = []
            for _t in ticks:
                rows += grp[ticks[rng.randrange(len(ticks))]]
            bs.append(beta(rows))
        bs.sort()
        big = [(x, y) for _, x, y in pairs if abs(x) >= 0.02]
        gain = [(1.0 if x > 0 else -1.0) * y for x, y in big]
        print(f"   pairs {len(pairs)} over {len(ticks)} ticks; mean |x| {sum(abs(x) for _, x, _ in pairs) / len(pairs) * 100:.2f}c; "
              f"slope of next-frame mid change on (fair - mid): {b0:+.3f}  95% tick-bootstrap [{bs[50]:+.3f}, {bs[1949]:+.3f}]")
        if gain:
            print(f"   |x| >= 2c: {len(gain)} rung-ticks, mean move of the mid toward the fair {sum(gain) / len(gain) * 100:+.2f}c "
                  f"(mean |x| {sum(abs(x) for x, _ in big) / len(big) * 100:.2f}c)")


def outcomes(cls, frames, res):
    """H. Against settlement, for whatever has settled in data/meta/settled.json: Brier of the leave-one-out fair vs the mid
    on the interior rungs, and the settled value per contract of every order the bot placed (as if filled at its limit)."""
    sp = ROOT / "data" / "meta" / "settled.json"
    settled = json.load(open(sp)) if sp.exists() else {}
    print(f"\n-- H. outcomes: {len(settled)} settled markets in data/meta/settled.json")
    for ser in ("KXGOLDD", "KXWTI"):
        ids = {k for k in settled if k.startswith("K:" + ser + "-")}
        print(f" {ser}: settled rungs {len(ids)}")
        if not ids:
            continue
        tab = loo_table(cls, frames, ser)
        rows = []
        for i, row in tab.items():
            hrs = None
            for mid_id, (fl, mid, yb, ya) in row.items():
                if mid_id in settled:
                    m = res["by"][i][mid_id]
                    hrs = (m["close"] - frames[i]["ts"]) / 3600.0
                    rows.append((i, hrs, fl, mid, float(settled[mid_id][0])))
        if rows:
            for lo_h, hi_h, name in ((12, 99, ">12h"), (4, 12, "4-12h"), (0, 4, "<4h")):
                sub = [r for r in rows if lo_h <= r[1] < hi_h]
                if sub:
                    bf = sum((r[2] - r[4]) ** 2 for r in sub) / len(sub)
                    bm = sum((r[3] - r[4]) ** 2 for r in sub) / len(sub)
                    print(f"   {name}: rung-ticks {len(sub)} over {len({r[0] for r in sub})} frames  Brier x1e4  LOO fair {bf * 1e4:.0f}  mid {bm * 1e4:.0f}  (fair - mid {(bf - bm) * 1e4:+.0f})")
            print(f"   all: {len(rows)} rung-ticks, one subject-day; this is not an independent sample")
        sub = [o for o in res["posts"] if o["side"] == "buy" and o["inst"][:-2] in settled and o["inst"].split(":")[1].startswith(ser + "-")]
        if sub:
            vals = []
            for o in sub:
                pay = float(settled[o["inst"][:-2]][0])
                tok = pay if o["inst"][-1] == "Y" else 1.0 - pay
                vals.append(tok - o["px"])
            print(f"   orders on settled rungs: {len(sub)} over {len({o['inst'] for o in sub})} tokens; settled value minus limit if filled: mean {sum(vals) / len(vals) * 100:+.2f}c  "
                  f"wins {sum(1 for v in vals if v > 0)}  (mean booked edge {sum(((o['fair'] if o['inst'][-1] == 'Y' else 1 - o['fair']) - o['px']) for o in sub) / len(sub) * 100:+.2f}c)")


def calendar(res_m3):
    """Eligibility calendar from the strategy's own schedule methods (no replay): the next five weekdays."""
    cls = res_m3["cls"]
    bot = cls()
    p = bot.p
    step = 1840.0                                    # observed slow-tick cadence (30 min 40 s)
    # closes the ladders show: gold daily 22:00Z, WTI daily 23:30Z (every weekday); the next event is the next weekday
    close_hm = {"KXGOLDD": 22 * 3600.0, "KXWTI": 23.5 * 3600.0}
    first = dt.datetime(2026, 12, 21, 0, 0, tzinfo=UTC).timestamp() + 86400.0              # the next calendar day (Tue 12-22)
    print("\n-- E. eligibility calendar, next five weekdays, from the strategy's schedule methods")
    print("(slow ticks every 1840 s from 00:00Z; eligible = perp not closed/closing/reopening, nearest close 45 min..30 h away; fit and edge not modelled here)")
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for ser in ("KXGOLDD", "KXWTI"):
        print(f" {ser}")
        days = [first + d * 86400.0 for d in range(9) if dt.datetime.fromtimestamp(first + d * 86400.0, UTC).weekday() < 5][:5]
        for t0 in days:
            wd = names[dt.datetime.fromtimestamp(t0, UTC).weekday()]
            n_all = n_elig = n_pull_close = n_pull_reopen = n_quot = 0
            t = t0
            while t < t0 + 86400.0:
                n_all += 1
                # nearest weekday close at or after t + 45 min
                cand = []
                for k in range(0, 5):
                    base = (t // 86400.0 + k) * 86400.0 + close_hm[ser]
                    if dt.datetime.fromtimestamp(base, UTC).weekday() < 5 and base - t > p.stop_min * 60.0:
                        cand.append(base)
                c0 = min(cand)
                quot = (c0 - t) <= p.max_hours * 3600.0
                n_quot += quot
                pc = bot.hits(t, p.pull_s, p.closed_min.get(ser, []))
                pr = bot.hits(t, p.pull_s, [[p.reopen_min, p.reopen_min + p.reopen_buf_s / 60.0]])
                n_pull_close += quot and pc
                n_pull_reopen += quot and pr and not pc
                n_elig += quot and not pc and not pr
                t += step
            print(f"   {wd} {day(t0)}: ticks {n_all}, in the 30 h window {n_quot}, pulled by close/break {n_pull_close}, pulled by reopen {n_pull_reopen}, schedule-eligible {n_elig}")


def main():
    argv = sys.argv[1:]
    params = None
    if "--params" in argv:
        k = argv.index("--params")
        params = json.loads(argv[k + 1])
        del argv[k:k + 2]
    path = [a for a in argv if not a.startswith("--")] or [str(ROOT / "strategies" / "p8_flow" / "p8_perp_ladder_maker_m3.py")]
    path = path[0]
    ub = "--ub" in argv
    frames = load_frames("ub" if ub else "lb")
    print(f"frames {len(frames)}: {hhmm(frames[0]['ts'])} .. {hhmm(frames[-1]['ts'])}  prints overlay: {'all prints (upper bound)' if ub else 'ts <= step (lower bound, the replay rule)'}")
    res = run(path, params, frames, "m3")
    report(res, f"{pathlib.Path(path).stem} params={params or {}} on all {len(frames)} recorded frames")
    # 12-21 only: the frames the desk asked about (UTC day 12-21), funnel re-cut
    fr = [r for r in funnel(res) if day(r["ts"]) == "12-21"]
    n_ticks = len({r["i"] for r in fr})
    posts = [o for o in res["posts"] if day(o["ts"]) == "12-21"]
    pas = sum(r["pass"] for r in fr)
    print(f"\n-- 12-21 only: {n_ticks} frames, edge-test passes (rung-sides, summed over ticks) {pas}, new orders {len(posts)} "
          f"({sum(1 for o in posts if o['side'] == 'buy')} buys, {sum(1 for o in posts if o['side'] == 'sell')} sells), "
          f"distinct tokens {len({o['inst'] for o in posts})}, min edge at post {c(min([m['edge'] for m in markouts(res, posts) if m['edge'] is not None], default=None))}")
    for ser in ("KXGOLDD", "KXWTI"):
        so = [o for o in posts if o["inst"].split(":")[1].startswith(ser + "-")]
        print(f"   {ser} on 12-21: new orders {len(so)}, distinct tokens {len({o['inst'] for o in so})}, ticks with an order {len({o['i'] for o in so})} of {n_ticks} frames")
    # the pull log around the Sunday reopen and the daily break: one line per tick, both series
    print("\n-- schedule: per-tick state of each series around the reopen (12-20 21:00 .. 12-21 01:30 UTC) and in the last frames")
    for i, ts, ns, err in res["notes"]:
        if (dt.datetime(2026, 12, 20, 21, 0, tzinfo=UTC).timestamp() <= ts <= dt.datetime(2026, 12, 21, 1, 30, tzinfo=UTC).timestamp()) or i >= len(res["notes"]) - 4:
            st = []
            for n in ns:
                mt = LINE.match(n)
                if mt:
                    g = mt.groups()
                    st.append(f"{g[0]} pass{g[6]} rank{g[10]} blk{g[11]} kept{g[12]} post{g[13]} {g[14] or 'ok'}")
            print(f"   {hhmm(ts)}  " + " | ".join(st))
    lead_test(res["cls"], frames, res)
    outcomes(res["cls"], frames, res)
    calendar(res)
    # G: the desk's own test. At the frames of 12-21 the nearest close is still today's event for most of the day, so
    # the bot quotes today's ladder; the desk asked about the NEXT event's ladder (close 12-22). Same code, with the
    # nearest-event rule moved forward (stop_min 1400 min drops any event closing within 23.3 h; max_hours 60), so
    # the second event is priced in every frame of the day. A diagnostic, not a candidate configuration.
    if not params:
        res2 = run(path, {"stop_min": 1400.0, "max_hours": 60.0}, frames, "m3-second-event")
        print("\n===== G. desk test: the SECOND event's ladder (close 12-22) priced in every 12-21 frame =====")
        fr2 = [r for r in funnel(res2) if day(r["ts"]) == "12-21"]
        for ser in ("KXGOLDD", "KXWTI"):
            rr = [r for r in fr2 if r["ser"] == ser]
            print(f"{ser}: frames {len(rr)}  with a fit {sum(1 for r in rr if r['anc'] > 0)}  Σwin {sum(r['win'] for r in rr)}  Σanc {sum(r['anc'] for r in rr)}  "
                  f"Σint {sum(r['int'] for r in rr)}  Σyng {sum(r['yng'] for r in rr)}  Σgap {sum(r['gap'] for r in rr)}  "
                  f"edge-test passes {sum(r['pass'] for r in rr)}  frames with a pass {sum(1 for r in rr if r['pass'] > 0)}  new orders {sum(r['post'] for r in rr)}  "
                  f"reasons {dict(collections.Counter(r['why'] or '-' for r in rr))}")
            mae = [r["mae"] for r in rr if r["anc"] > 0]
            if mae:
                print(f"   running interior LOO MAE (c): mean {sum(mae) / len(mae):.2f} min {min(mae):.2f} max {max(mae):.2f}")
        o2 = [o for o in res2["posts"] if day(o["ts"]) == "12-21"]
        mo2 = markouts(res2, o2)
        print(f"orders on 12-21: {len(o2)}, distinct tokens {len({o['inst'] for o in o2})}; edge at post mean {c(avg([m['edge'] for m in mo2]))}; "
              f"+1 frame mid {c(avg([m.get('mid1') for m in mo2]))} bid {c(avg([m.get('bid1') for m in mo2]))}; +2 mid {c(avg([m.get('mid2') for m in mo2]))} bid {c(avg([m.get('bid2') for m in mo2]))}")
        for m in mo2:
            o = m["o"]
            print(f"   {hhmm(o['ts'])} {o['inst'].split(':')[1]}:{o['inst'][-1]} px {o['px']:.2f} fair(YES) {o['fair']:.3f} edge {c(m['edge'])} +1 mid {c(m.get('mid1'))} bid {c(m.get('bid1'))}")
        f2 = [f for f in res2["fills"] if f["side"] in ("buy", "sell")]
        print(f"fills: {len(f2)} rows, {sum(f['qty'] for f in f2):.0f} contracts")
    return res


if __name__ == "__main__":
    main()
