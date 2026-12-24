#!/usr/bin/env python3
"""P8-04 (strategies/p8_flow/p8_perp_ladder_maker_m1.py) PRICE-MODEL SCORE against realised outcomes.  READ-ONLY.

Run from the repo root:  python3 -I research/notes/p8-04-fair-score-2026-12-24.py   (deterministic; stdout only)

What is scored.  For every recorded frame in data/snaps (all of them, no thinning), every KXGOLDD / KXWTI rung with a
'greater' strike that has a quote (yb and ya) and a close, and whose settlement is in the ledger
(data/meta/settled.json; data/settled.json does not exist in this repo):
  (a) m1's model fair: bot.fair_inputs(ctx, ser, perp) is the bot's OWN method run on an engine Context (same as
      research/notes/maker811_funnel.py does for its template) -> (S, vol); the fair is then the two lines of the bot's
      on_tick fair loop re-implemented verbatim with the engine's own helpers:
          t_m = max(m.close - ctx.now, 0)/YEAR_S ; f = strike_prob(m, lambda K: prob_above(S, K, t_m, vol)) ;
          fair = min(0.995, max(0.005, f))
      (the rest of on_tick - quoting, inventory, caps - is not part of the price model and is not run).
  (b) the ladder mid (yb + ya)/2 in the same frame;   (c) the realised 0/1 (1.0 = YES = settled above the strike).
No look-ahead: the Context for a frame at ts is built from the frame's own markets and perp quotes, and from perp history
cut to what existed at ts: tape rows ts<=frame; hourly candles (end-labelled, verified below) with end ts<=frame; the
engine's 30-minute bars that were COMPLETE at the frame, plus the in-progress bar rebuilt from the frame's own perp quote
(exactly what engine/perptape.update writes at that tick).  ctx.settled is empty (build_view(snap, {})), so the bot code
cannot see an outcome.  Outcomes are used only after the fair and the mid are computed.
"""
import bisect
import collections
import datetime
import glob
import gzip
import json
import math
import pathlib
import random
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from engine.model import Obj                                              # noqa: E402
from engine.perptape import PerpHistory                                   # noqa: E402
from engine.runner import build_view                                      # noqa: E402
from engine.sdk import Context, History, strike_prob, prob_above, YEAR_S  # noqa: E402
from strategies.p8_flow.p8_perp_ladder_maker_m1 import PerpLadderMaker    # noqa: E402

DATA = ROOT / "data"
CFG = json.load(open(ROOT / "config" / "fund.json"))
P = PerpLadderMaker.PARAMS
SERIES = P["series"]                                   # {"KXGOLDD": "KXGOLDPERP", "KXWTI": "KXWTIFUTURE"}
BAR_S = float(CFG["perps"]["bar_minutes"]) * 60.0
BUCKETS = [("0-3h", 0.0, 3.0), ("3-6h", 3.0, 6.0), ("6-12h", 6.0, 12.0), ("12-30h", 12.0, 30.0)]
EDGES = [-0.12, -0.06, -0.03, 0.0, 0.03, 0.06, 0.12]  # bins of fair - mid
SEED, B = 20261224, 10000


def iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%m-%d %H:%MZ")


def load_frames():
    out = []
    for p in sorted(glob.glob(str(DATA / "snaps" / "*" / "*.json.gz"))):
        out.append(json.load(gzip.open(p, "rt")))
    out.sort(key=lambda s: s["ts"])
    return out


def qmid(q):                                           # engine/perptape._mid
    b, a = q.get("bid"), q.get("ask")
    if b and a:
        return (b + a) / 2.0
    return q.get("mark") or q.get("last") or q.get("ref")


def hist_at(snap, tape, bars, candles):
    """PerpHistory holding only what the engine could have held at snap['ts'] (no look-ahead)."""
    ts = snap["ts"]
    tp = {k: [r for r in v if r[0] <= ts] for k, v in tape.items() if isinstance(v, list)}
    bp = {}
    for k, rows in bars.items():
        if not isinstance(rows, list):
            continue
        keep = [r for r in rows if r[0] + BAR_S <= ts]                      # bars already complete at the frame
        q = (snap.get("perps") or {}).get("P:" + k)
        slot = int(ts // BAR_S) * BAR_S
        if q is not None and qmid(q) is not None:                           # the in-progress bar, as written at this tick
            sp = (q["ask"] - q["bid"]) if (q.get("bid") and q.get("ask")) else None
            keep.append([slot, round(qmid(q), 6), q.get("ref"), sp, int(bool(q.get("open")))])
        bp[k] = keep
    cd = {k: [r for r in v if r[0] <= ts] for k, v in (candles.get("candles") or {}).items()}   # end_period_ts <= ts
    return PerpHistory(tp, bp, {"candles": cd})


def make_ctx(snap, hist, tick):
    view = build_view(snap, {})                                              # outcomes hidden from the bot
    view["perps"] = {pid: Obj(q) for pid, q in (snap.get("perps") or {}).items()}
    view["perp_hist"] = hist
    view["rules"] = {}
    acct = {"mem": {}, "orders": [], "pos": {}, "cash": 10000.0, "watch": [], "perp": {}}
    lim = {"market_loss": 500.0, "subject_loss": 1500.0, "fund_subject_loss": 30000.0, "room": 1e5, "size_mult": 1.0,
           "state": "green", "blocked": False}
    return Context(now=snap["ts"], tick=tick, bot="P8-04", pod="P8", cfg=CFG, acct=acct, equity=10000.0, view=view,
                   history=History([]), limits=lim)


# ------------------------------------------------------------------------------------------------ statistics
def brier(pairs):
    return sum((p - o) ** 2 for p, o in pairs) / len(pairs) if pairs else float("nan")


def stats(rows):
    """rows: dicts with fair, mid, o, ev.  Pooled-by-rung-frame Brier plus event-equal-weight Brier."""
    n = len(rows)
    if not n:
        return None
    evs = collections.defaultdict(list)
    for r in rows:
        evs[r["ev"]].append(r)
    bf = brier([(r["fair"], r["o"]) for r in rows])
    bm = brier([(r["mid"], r["o"]) for r in rows])
    ba = brier([((r["fair"] + r["mid"]) / 2.0, r["o"]) for r in rows])
    bf_e = sum(brier([(r["fair"], r["o"]) for r in v]) for v in evs.values()) / len(evs)
    bm_e = sum(brier([(r["mid"], r["o"]) for r in v]) for v in evs.values()) / len(evs)
    return {"n": n, "ev": len(evs), "bf": bf, "bm": bm, "ba": ba, "d": sum(r["fair"] - r["mid"] for r in rows) / n,
            "bf_e": bf_e, "bm_e": bm_e, "o": sum(r["o"] for r in rows) / n, "mid": sum(r["mid"] for r in rows) / n,
            "fair": sum(r["fair"] for r in rows) / n}


def cand(r):
    return P["p_lo"] <= r["fair"] <= P["p_hi"] and abs(r["fair"] - r["mid"]) <= P["max_gap"]


def fmt_stats_header(label_w=22):
    return ("%-*s %7s %5s | %7s %7s %7s | %8s | %7s %7s | %6s %6s %6s" %
            (label_w, "cell", "n_rf", "n_ev", "B_fair", "B_mid", "B_avg", "mean f-m", "Bf_evw", "Bm_evw", "o_bar", "mid", "fair"))


def fmt_stats(label, rows, label_w=22):
    s = stats(rows)
    if s is None:
        return "%-*s %7d %5d | (empty)" % (label_w, label, 0, 0)
    return ("%-*s %7d %5d | %7.4f %7.4f %7.4f | %+8.4f | %7.4f %7.4f | %6.3f %6.3f %6.3f" %
            (label_w, label, s["n"], s["ev"], s["bf"], s["bm"], s["ba"], s["d"], s["bf_e"], s["bm_e"], s["o"], s["mid"], s["fair"]))


def bucket_of(h):
    for name, lo, hi in BUCKETS:
        if lo < h <= hi:
            return name
    return None


def cell_tables(rows, title):
    print(f"\n--- {title} ---")
    print(fmt_stats_header())
    print(fmt_stats("POOLED", rows))
    for ser in SERIES:
        print(fmt_stats("ladder " + ser, [r for r in rows if r["ser"] == ser]))
    for name, _, _ in BUCKETS:
        print(fmt_stats("hrs-to-close " + name, [r for r in rows if r["bucket"] == name]))
    print("(n_rf = rung-frames; n_ev = independent events = ladder-days (cluster by event id); Bf_evw/Bm_evw = Brier with each event "
          "weighted equally; o_bar/mid/fair = means)")


def disagreement_bin(d):
    if d < EDGES[0]:
        return "d < -0.12 (tail)"
    for lo, hi in zip(EDGES, EDGES[1:]):
        if lo <= d < hi or (hi == EDGES[-1] and d == hi):
            return f"[{lo:+.2f}, {hi:+.2f})" if hi != EDGES[-1] else f"[{lo:+.2f}, {hi:+.2f}]"
    return "d > +0.12 (tail)"


BIN_ORDER = ["d < -0.12 (tail)", "[-0.12, -0.06)", "[-0.06, -0.03)", "[-0.03, +0.00)", "[+0.00, +0.03)", "[+0.03, +0.06)",
             "[+0.06, +0.12]", "d > +0.12 (tail)"]


def boot_ci(rows, f, seed):
    """Cluster bootstrap over events of the pooled mean of f(row).  Returns (point, lo, hi, k_clusters, valid_draws)."""
    by = collections.defaultdict(list)
    for r in rows:
        by[r["ev"]].append(f(r))
    k = len(by)
    n = sum(len(v) for v in by.values())
    pt = sum(sum(v) for v in by.values()) / n
    if k < 2:
        return pt, None, None, k, 0
    keys = sorted(by)
    sums = {e: (sum(by[e]), len(by[e])) for e in keys}
    rnd = random.Random(seed)
    out = []
    for _ in range(B):
        s = c = 0
        for _ in range(k):
            a, b = sums[keys[rnd.randrange(k)]]
            s += a
            c += b
        out.append(s / c)
    out.sort()
    return pt, out[int(0.025 * B)], out[int(0.975 * B) - 1], k, len(out)


def disagreement_table(rows, title):
    print(f"\n--- {title} ---")
    sel = [r for r in rows if abs(r["fair"] - r["mid"]) >= 0.03 - 1e-12]
    print(f"rung-frames in scope (|fair-mid| >= 0.03): {len(sel)} of {len(rows)}; events {len({r['ev'] for r in sel})}")
    hdr = "%-18s %6s %5s | %9s | %9s %9s | %9s | %9s" % ("bin of fair-mid", "n_rf", "n_ev", "mean o-mid", "95% lo", "95% hi", "mean o-fair", "mean f-m")
    print(hdr)
    for i, bn in enumerate(BIN_ORDER):
        rs = [r for r in sel if disagreement_bin(r["fair"] - r["mid"]) == bn]
        if not rs:
            print("%-18s %6d %5d |   (none)" % (bn, 0, 0))
            continue
        pt, lo, hi, k, _ = boot_ci(rs, lambda r: r["o"] - r["mid"], SEED + i)
        ci = ("%+9.4f %+9.4f" % (lo, hi)) if lo is not None else "%9s %9s" % ("n/a", "n/a")
        print("%-18s %6d %5d | %+9.4f | %s | %+9.4f | %+9.4f" % (
            bn, len(rs), k, pt, ci, sum(r["o"] - r["fair"] for r in rs) / len(rs), sum(r["fair"] - r["mid"] for r in rs) / len(rs)))
    # reference bins |d| < 0.03 (not part of the ask; shown so the reader sees the no-disagreement baseline)
    ref = [r for r in rows if abs(r["fair"] - r["mid"]) < 0.03 - 1e-12]
    if ref:
        pt, lo, hi, k, _ = boot_ci(ref, lambda r: r["o"] - r["mid"], SEED + 90)
        ci = ("%+9.4f %+9.4f" % (lo, hi)) if lo is not None else "%9s %9s" % ("n/a", "n/a")
        print("%-18s %6d %5d | %+9.4f | %s | %+9.4f | %+9.4f   (reference: |d|<0.03)" % (
            "|d| < 0.03", len(ref), k, pt, ci, sum(r["o"] - r["fair"] for r in ref) / len(ref),
            sum(r["fair"] - r["mid"] for r in ref) / len(ref)))
    # sign-aligned: positive = the side the model favoured won more often than the mid implied
    print("sign-aligned excess of the model-favoured side over the mid: sign(f-m)*(o-mid)  (>0 = the model's side beat the mid)")
    print("%-22s %6s %5s | %9s | %9s %9s | %s" % ("cell", "n_rf", "n_ev", "mean", "95% lo", "95% hi", "bootstrap clusters / draws"))
    cells = [("all |d|>=0.03", sel)] + [("ladder " + s, [r for r in sel if r["ser"] == s]) for s in SERIES] + \
            [("model favours YES", [r for r in sel if r["fair"] > r["mid"]]), ("model favours NO", [r for r in sel if r["fair"] < r["mid"]])] + \
            [("hrs " + nm, [r for r in sel if r["bucket"] == nm]) for nm, _, _ in BUCKETS]
    for j, (nm, rs) in enumerate(cells):
        if not rs:
            print("%-22s %6d %5d |   (none)" % (nm, 0, 0))
            continue
        pt, lo, hi, k, dr = boot_ci(rs, lambda r: (1.0 if r["fair"] > r["mid"] else -1.0) * (r["o"] - r["mid"]), SEED + 100 + j)
        ci = ("%+9.4f %+9.4f" % (lo, hi)) if lo is not None else "%9s %9s" % ("n/a", "n/a")
        print("%-22s %6d %5d | %+9.4f | %s | %d clusters, %d valid draws" % (nm, len(rs), k, pt, ci, k, dr))
    print(f"(bootstrap: resample events with replacement, B={B}, random.Random({SEED}+bin index), percentile 95% interval of the "
          "pooled per-rung-frame mean; with <=3 events the interval is a resample of at most 3 numbers and is NOT a sampling-error estimate)")


def main():
    frames = load_frames()
    tape = json.load(open(DATA / "meta" / "perp_tape.json"))
    bars = json.load(open(DATA / "meta" / "perp_bars.json"))
    candles = json.load(open(DATA / "cache" / "perp_candles.json"))
    settled = json.load(open(DATA / "meta" / "settled.json"))
    print("P8-04 price-model score (paper fund; ledger = data/; nothing here confirms an edge)")
    print(f"bot file: strategies/p8_flow/p8_perp_ladder_maker_m1.py   PARAMS vol_prior={P['vol_prior']} vol_w={P['vol_w']} "
          f"vol_hn={P['vol_hn']} vol_floor={P['vol_floor']} p_lo/p_hi={P['p_lo']}/{P['p_hi']} max_gap={P['max_gap']} "
          f"stop_min={P['stop_min']} max_hours={P['max_hours']}")
    print(f"frames in data/snaps: {len(frames)}  {iso(frames[0]['ts'])} .. {iso(frames[-1]['ts'])};  "
          f"settled ledger data/meta/settled.json: {len(settled)} markets ({len([k for k in settled if k.startswith('K:KXGOLDD') or k.startswith('K:KXWTI-')])} on KXGOLDD/KXWTI); "
          f"data/settled.json exists: {(DATA / 'settled.json').exists()}")

    # ---------------- ledger convention checks (settled.json: id -> [payout, ts]; 1.0 = YES)
    print("\n=== settlement convention checks ===")
    print("payout values in settled.json:", dict(collections.Counter(v[0] for v in settled.values())))
    cmap = {t: dict((r[0], r[4]) for r in rows) for t, rows in candles["candles"].items()}
    mk = {}
    for fr in frames:
        for m in fr["markets"]:
            if m["series"] in SERIES:
                mk[m["id"]] = m                            # last seen record (strike, close)
    chk = collections.defaultdict(list)
    for mid, (pay, sts) in sorted(settled.items()):
        m = mk.get(mid)
        if m is None or m["series"] not in SERIES:
            continue
        chk[m["event"]].append((m["strike"]["floor"], pay, m["close"], sts, m["strike"]["type"]))
    for ev, v in sorted(chk.items()):
        v.sort()
        mono = all(a[1] >= b[1] for a, b in zip(v, v[1:]))
        ser = ev.split(":")[1].split("-")[0]
        perp = SERIES[ser]
        close = v[0][2]
        rows = candles["candles"][perp]
        ts_list = [r[0] for r in rows]
        i = bisect.bisect_right(ts_list, close) - 1
        last_fr = [f for f in frames if (f.get("perps") or {}).get("P:" + perp)][-1]["perps"]["P:" + perp]
        S_close = rows[i][4] / (last_fr.get("cs") or 1.0) if i >= 0 else None
        cons = [("above" if S_close > k else "below") == ("above" if p == 1.0 else "below") for k, p, *_ in v] if S_close else []
        print(f"{ev}: strikes/payouts {[(k, p) for k, p, *_ in v]}; payouts non-increasing in strike (YES iff above): {mono}; "
              f"types {sorted({x[4] for x in v})}; settled-ts - close = {min(x[3] - x[2] for x in v) / 3600:.2f}..{max(x[3] - x[2] for x in v) / 3600:.2f} h; "
              f"last hourly perp candle at/before close ({iso(rows[i][0]) if i >= 0 else 'n/a'}) = {S_close:.2f}; "
              f"agrees with payout on {sum(cons)}/{len(cons)} rungs (a perp-vs-index basis can flip a rung within ~0.1% of the strike)")
    # candle timestamp semantics: close of the candle labelled T should equal the perp mid AT T (end-label), not at T+1h
    for perp in SERIES.values():
        tt = tape[perp]
        tts = [r[0] for r in tt]

        def at(T):
            i = bisect.bisect_right(tts, T) - 1
            return (tt[i][1] + tt[i][2]) / 2.0 if i >= 0 and T - tts[i] < 300 else None
        a = [abs(r[4] - at(r[0])) for r in candles["candles"][perp] if tts[0] <= r[0] <= tts[-1] and at(r[0]) is not None]
        b = [abs(r[4] - at(r[0] + 3600)) for r in candles["candles"][perp] if tts[0] <= r[0] <= tts[-1] - 3600 and at(r[0] + 3600) is not None]
        print(f"candle-time check {perp}: mean |candle close - tape mid| at T (end-label) = {sum(a) / len(a):.5f} (n={len(a)}) vs at T+1h (start-label) = {sum(b) / len(b):.5f} (n={len(b)})"
              f"  -> candles are end-labelled; row ts<=frame ts is look-ahead-free")

    # ---------------- build the table of rung-frames
    bot = PerpLadderMaker()
    allrf = []                                              # every quoted 'greater' rung-frame on the two ladders
    nofv = collections.Counter()
    vols = collections.defaultdict(list)
    chk_leak = 0
    fair_all, xchk = {}, {"orders": 0, "max_abs": 0.0, "missing": 0, "frames_with_orders": 0}
    for i, snap in enumerate(frames):
        hist = hist_at(snap, tape, bars, candles)
        ctx = make_ctx(snap, hist, i + 1)
        ctx_run = make_ctx(snap, hist, i + 1)               # a second, identical Context for the bot's real on_tick
        for ser, perp in SERIES.items():
            for res in ("tape", "bars", "hourly"):
                s = hist.series(perp, "mid", res)
                if s:
                    assert s[-1][0] <= snap["ts"] + 1e-6, ("look-ahead", perp, res, s[-1][0], snap["ts"])
                    chk_leak += 1
            fv = bot.fair_inputs(ctx, ser, perp)            # the bot's own S and vol logic
            if fv is not None:                              # fair of every quoted rung, for the on_tick cross-check below
                for m in ctx.markets:
                    if m.series == ser and m.get("strike") and m.close and m.yb is not None and m.ya is not None:
                        t_c = max(m.close - snap["ts"], 0.0) / YEAR_S
                        f_c = strike_prob(m, lambda K, t_c=t_c: prob_above(fv[0], K, t_c, fv[1]))
                        if f_c is not None:
                            fair_all[(i, m.id)] = min(0.995, max(0.005, f_c))
            if fv is None:
                nofv[ser] += 1
            else:
                vols[ser].append(fv[1])
            for m in ctx.markets:
                if m.series != ser:
                    continue
                stype = (m.get("strike") or {}).get("type")
                allrf.append({"snap": i, "ts": snap["ts"], "ser": ser, "ev": m.event, "id": m.id, "stype": stype,
                              "has_q": m.yb is not None and m.ya is not None, "close": m.close,
                              "fair": None, "mid": None, "fv": fv, "m": m})
        bot_run = PerpLadderMaker()
        bot_run.on_tick(ctx_run)
        od = [o for o in ctx_run.orders if o.get("fair") is not None]
        xchk["frames_with_orders"] += 1 if od else 0
        for o in od:
            mm = ctx_run.get(o["inst"])
            k = fair_all.get((i, mm.id)) if mm is not None else None
            if k is None:
                xchk["missing"] += 1
                continue
            xchk["orders"] += 1
            xchk["max_abs"] = max(xchk["max_abs"], abs(k - o["fair"]))
    print(f"\non_tick cross-check: the bot's real on_tick was run on an identical Context in every frame; {xchk['orders']} emitted orders in "
          f"{xchk['frames_with_orders']} frames carry a fair; max |order fair - re-implemented fair| = {xchk['max_abs']:.2e} "
          f"(orders whose rung had no re-implemented fair: {xchk['missing']})")
    print(f"\nlook-ahead assertion: every perp series fed to the bot (tape/bars/hourly) ends at or before its frame's ts in all {len(frames)} frames ({chk_leak} series checks passed)")
    print("perp-closed/no-quote frames (fair_inputs None) per ladder:", dict(nofv) or "none")
    for ser in SERIES:
        v = vols[ser]
        print(f"vol used by the bot, {ser}: prior {P['vol_prior'][ser]:.2f}; over frames min {min(v):.3f} mean {sum(v) / len(v):.3f} max {max(v):.3f} ({len(v)} frames)")

    # ---------------- fair per rung-frame (bot's own loop lines)
    excl = collections.defaultdict(collections.Counter)    # event -> reason -> rung-frames
    rungs_seen = collections.defaultdict(set)
    rungs_settled = collections.defaultdict(set)
    rows = []
    for r in allrf:
        m, ev = r["m"], r["ev"]
        if r["stype"] != "greater":
            excl[ev]["strike type != 'greater'"] += 1
            continue
        if not r["has_q"] or not m.get("strike") or not m.close:
            excl[ev]["no yb/ya quote"] += 1
            continue
        rungs_seen[ev].add(r["id"])
        if r["id"] not in settled:
            excl[ev]["no settlement in ledger"] += 1
            continue
        rungs_settled[ev].add(r["id"])
        h = (m.close - r["ts"]) / 3600.0
        if h <= 0:
            excl[ev]["frame at/after close"] += 1
            continue
        if h > P["max_hours"]:
            excl[ev][f"> {P['max_hours']:.0f} h to close"] += 1
            continue
        if r["fv"] is None:
            excl[ev]["perp closed / no S (fair_inputs None)"] += 1
            continue
        S, vol = r["fv"]
        t_m = max(m.close - r["ts"], 0.0) / YEAR_S                                       # the bot's on_tick, verbatim
        f = strike_prob(m, lambda K, t_m=t_m: prob_above(S, K, t_m, vol))
        if f is None:
            excl[ev]["strike_prob None"] += 1
            continue
        fair = min(0.995, max(0.005, f))
        pay = settled[r["id"]][0]
        assert pay in (0.0, 1.0)
        rows.append({"ts": r["ts"], "ser": r["ser"], "ev": ev, "id": r["id"], "fair": fair, "mid": (m.yb + m.ya) / 2.0,
                     "o": float(pay), "h": h, "bucket": bucket_of(h), "S": S, "vol": vol, "K": m.strike["floor"],
                     "yb": m.yb, "ya": m.ya})

    # ---------------- exclusions by event
    print("\n=== coverage and exclusions by event (rung-frames; a rung-frame = one rung in one frame) ===")
    evs = sorted({r["ev"] for r in allrf})
    reasons = sorted({k for e in evs for k in excl[e]})
    print("%-24s %5s %5s | %9s %8s | %s" % ("event", "rungs", "w/set", "rf_total", "rf_scored", "excluded rung-frames by reason"))
    tot = collections.Counter()
    for e in evs:
        n_tot = sum(1 for r in allrf if r["ev"] == e)
        n_sc = sum(1 for r in rows if r["ev"] == e)
        ex = {k: v for k, v in excl[e].items() if v}
        print("%-24s %5d %5d | %9d %8d | %s" % (e, len(rungs_seen[e]), len(rungs_settled[e]), n_tot, n_sc, ex or "-"))
        tot["tot"] += n_tot
        tot["sc"] += n_sc
        tot["rungs"] += len(rungs_seen[e])
        tot["set"] += len(rungs_settled[e])
    print("%-24s %5d %5d | %9d %8d |" % ("ALL", tot["rungs"], tot["set"], tot["tot"], tot["sc"]))
    ev_scored = sorted({r["ev"] for r in rows})
    n_ev_all = len(evs)
    print(f"events on the two ladders in the recorded frames: {n_ev_all}; events with >=1 scorable rung (settlement in ledger): {len(ev_scored)}: {ev_scored}")
    print("WHY so few: data/meta/settled.json only records resolutions of markets the engine fetched for a bot (held / resting / watched), "
          "and keeps them 30 days; the bulk of each ladder's rungs never had a bot position or order, so no settlement was stored.")
    print("scored rungs:", sorted({r['id'] for r in rows}))

    # ---------------- per-event table
    print("\n=== per scored event ===")
    print("%-24s %5s %5s %7s %7s %7s %7s %7s %7s" % ("event", "rungs", "n_rf", "o_bar", "mid", "fair", "B_fair", "B_mid", "h_min..h_max"))
    for e in ev_scored:
        rs = [r for r in rows if r["ev"] == e]
        s = stats(rs)
        print("%-24s %5d %5d %7.3f %7.3f %7.3f %7.4f %7.4f %s" % (e, len({r["id"] for r in rs}), s["n"], s["o"], s["mid"], s["fair"], s["bf"], s["bm"],
                                                              f"{min(r['h'] for r in rs):.1f}..{max(r['h'] for r in rs):.1f}"))
    print("\nper scored rung (K, outcome, rung-frames, first/last frame hours-to-close, mean fair, mean mid):")
    for rid in sorted({r["id"] for r in rows}):
        rs = [r for r in rows if r["id"] == rid]
        print(f"  {rid}: K={rs[0]['K']} o={rs[0]['o']:.0f} n_rf={len(rs)} h {max(r['h'] for r in rs):.1f}..{min(r['h'] for r in rs):.1f} "
              f"fair {sum(r['fair'] for r in rs) / len(rs):.3f} mid {sum(r['mid'] for r in rs) / len(rs):.3f}")

    # ---------------- the tables
    print("\n=== SCORE TABLES (hours-to-close in (0, 30]; every scored rung-frame) ===")
    cell_tables(rows, "ALL scored rung-frames")
    crow = [r for r in rows if cand(r)]
    cell_tables(crow, "CANDIDATE FILTER: fair in [%.2f, %.2f] and |fair - mid| <= %.2f (the bot's own filter)" % (P["p_lo"], P["p_hi"], P["max_gap"]))
    crow2 = [r for r in crow if r["h"] * 60.0 > P["stop_min"]]
    print("\n(extra) candidate filter AND > %.0f min to close (the bot stops quoting inside that):" % P["stop_min"])
    print(fmt_stats_header())
    print(fmt_stats("POOLED", crow2))
    print(f"rung-frames dropped by the candidate filter: {len(rows) - len(crow)} of {len(rows)} "
          f"(fair outside [{P['p_lo']}, {P['p_hi']}]: {sum(1 for r in rows if not (P['p_lo'] <= r['fair'] <= P['p_hi']))}; "
          f"|f-m| > {P['max_gap']}: {sum(1 for r in rows if abs(r['fair'] - r['mid']) > P['max_gap'])})")

    # ---------------- disagreement calibration
    print("\n=== CALIBRATION OF THE DISAGREEMENT (o - mid > 0 where fair > mid means the model's YES side won more often than the mid implied) ===")
    disagreement_table(rows, "ALL scored rung-frames, |fair - mid| >= 0.03")
    disagreement_table(crow, "CANDIDATE-FILTER rung-frames, |fair - mid| >= 0.03")

    print("\n=== READ THIS ===")
    print(f"Independent events scored: {len(ev_scored)} ladder-days ({', '.join(ev_scored)}), "
          f"{len(rows)} rung-frames from {len({r['id'] for r in rows})} rungs; the fund has existed since 2026-12-19 and only these "
          "ladder-days have a settlement in the ledger. Rung-frames within a ladder-day share one perp path and one settlement, "
          "so n_rf overstates the information by orders of magnitude. Nothing in this output can confirm or refute an edge; the "
          "sign and size of (outcome - mid) by disagreement bin are descriptive of these few days only. Scored rungs are those a bot "
          "held, rested or watched (selection by bot interest), not a random draw from the ladder.")


if __name__ == "__main__":
    main()
