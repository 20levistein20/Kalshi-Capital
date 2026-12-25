#!/usr/bin/env python3
"""P8 study: hourly-history overreaction fade on the daily commodity ladders (pre-registered, one run, no tuning).

HYPOTHESIS (fixed before any result was seen). When a daily-ladder rung's mid moves by an amount the underlying
perp's hourly move does not explain (|r| >= D, D in {4c, 6c}), the move partly reverses over the next k = 1, 2, 3
hours (a liquidity overreaction) by more than the taker round trip costs.

DESIGN (every choice below was made before the first run; nothing was changed after looking)
  data     engine.panel.history_frames (hourly CLOSING best bid/ask `yb`/`ya` of Kalshi's own candles; sizes unknown),
           engine.panel.outcomes (settlement), data/cache/perp_candles.json ([end_period_ts, o, h, l, c, v] hourly).
  series   KXGOLDD->KXGOLDPERP, KXSILVERD->KXSILVERPERP, KXCOPPERD->KXCOPPERPERP, KXWTI->KXWTIFUTURE,
           KXBRENTD->KXBRENTFUTURE, KXNATGASD->KXHHGASFUTURE. A ladder frame ts and a perp candle ts are both the END
           of the hour, so they match exactly (ladder quote at ts vs perp close at ts).
  obs      (rung, t) with a two-sided quote (0.01 <= yb <= ya <= 0.99) at t-1h and t (exactly one hour apart) and a perp
           candle close at both t-1h and t. mid = (yb+ya)/2, dm = mid_t - mid_{t-1}, x = perp close_t/close_{t-1} - 1.
  model    dm_hat = beta_series * p(1-p) * x with p = mid_{t-1}. p(1-p) is the rung's own delta shape (a digital's delta
           follows the density, largest at the money, ~0 in the wings); beta_series is ONE number per series, the
           OLS slope through the origin of dm on p(1-p)*x over the TRAIN split only (events whose rung `close` is
           before 2026-12-01 00:00Z). (A single pooled slope with no p(1-p) shape would call every at-the-money move
           an "under-reaction" and every wing move an "over-reaction"; the task says "that rung's own delta".)
           r = dm - dm_hat, in cents. SIGNAL |r| >= D. Fade side = -sign(r): r>0 -> sell YES at the bid; r<0 -> buy YES
           at the ask. k-th outcome = mid_{t+k} - mid_t times -sign(r) (gross, cents).
  look-ahead  beta uses train events only; a TEST signal at t is also dropped if t is not after the last TRAIN
           observation time of its series (the two splits overlap for some hours on 11-30; an event closing 12-01
           is already trading while the 11-30 events are still fitting beta).
  costs    taker both ways. Entry at t: buy at ya_t / sell at yb_t; fee 0.07*p*(1-p) at the entry price
           (engine.fees.fee_per_contract). Exit at t+k: the opposite side of the quote at t+k with the fee at that
           price (the quote actually hit). net = executable round-trip P&L. Also reported: net_same = gross -
           2*(entry half-spread + entry fee) ("the exit costs the same again"), the literal wording of the brief.
           SETTLE reading: hold to the settlement result o in {0,1}: long: o - ya_t - fee ; short: yb_t - o - fee.
  k = 0    placebo: outcome mid_t - mid_t, zero by construction; net_k0 = the cost of a round trip at the same quote.
  clusters one cluster per event (rung `event` id: signals in one event/close are one cluster). Pooled rows also get
           one cluster per UTC close date. t = mean / sqrt(G/(G-1) * sum_g (sum_{i in g} e_i)^2 / n^2).
  verdict  decided in advance: an edge needs TEST pooled net > 0 with event-clustered t >= 2.5 (about the
           Bonferroni level for the 8 primary tests, see COUNT) at BOTH D, or at least at one D with the same sign
           at the other. Anything else is a null.
Run: python3 research/notes/p8-hist-fade-2026-12-25.py > research/notes/p8-hist-fade-2026-12-25.out.txt
"""
import collections
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import fees, panel  # noqa: E402

DATA = ROOT / "data"
SPLIT_TS = 1796083200.0                      # 2026-12-01 00:00:00Z
HOUR = 3600.0
PERP = {"KXGOLDD": "KXGOLDPERP", "KXSILVERD": "KXSILVERPERP", "KXCOPPERD": "KXCOPPERPERP",
        "KXWTI": "KXWTIFUTURE", "KXBRENTD": "KXBRENTFUTURE", "KXNATGASD": "KXHHGASFUTURE"}
SERIES = list(PERP)
DS = (4.0, 6.0)                              # cents
KS = (1, 2, 3)
N_T = [0]                                    # number of t-statistics computed


def utc(ts):
    return time.strftime("%Y-%m-%d %H:%M", time.gmtime(ts))


# ----------------------------------------------------------------------------------------------- load
def load():
    perp = {}
    for t, rows in (json.load(open(DATA / "cache" / "perp_candles.json")).get("candles") or {}).items():
        perp[t] = {float(r[0]): float(r[4]) for r in rows if r[4] is not None}
    pstart = min(min(v) for k, v in perp.items() if k in PERP.values())
    q = collections.defaultdict(dict)        # id -> {ts: (yb, ya, volh)}
    static = {}
    for fr in panel.history_frames(DATA, start=pstart - 4 * HOUR):
        ts = float(fr["ts"])
        for m in fr["markets"]:
            if m.get("series") not in PERP:
                continue
            mid = m["id"]
            static.setdefault(mid, (m["series"], m["event"], float(m["close"]), tuple(m.get("fee") or ("k", 1.0, 0))))
            q[mid][ts] = (m.get("yb"), m.get("ya"), m.get("volh") or 0.0)
    return perp, q, static, panel.outcomes(DATA)


def two_sided(rec):
    if rec is None or rec[0] is None or rec[1] is None:
        return False
    return 0.01 - 1e-9 <= rec[0] <= rec[1] <= 0.99 + 1e-9


def fee_c(static_fee, px):                   # cents per contract
    return 100.0 * fees.fee_per_contract(None, {"fee": list(static_fee)}, px)


# ----------------------------------------------------------------------------------------------- obs
def build_obs(perp, q, static):
    obs, drop = [], collections.Counter()
    for mid, rows in q.items():
        ser, ev, close, fee = static[mid]
        pc = perp[PERP[ser]]
        for t in sorted(rows):
            r1, r0 = rows[t], rows.get(t - HOUR)
            if r0 is None:
                drop["no candle at t-1"] += 1
                continue
            if not (two_sided(r1) and two_sided(r0)):
                drop["not two-sided at t-1 or t"] += 1
                continue
            if t not in pc or (t - HOUR) not in pc:
                drop["no perp candle at t-1 or t"] += 1
                continue
            m0, m1 = (r0[0] + r0[1]) / 2.0, (r1[0] + r1[1]) / 2.0
            x = pc[t] / pc[t - HOUR] - 1.0
            r2 = rows.get(t - 2 * HOUR)
            stale = {"volh0": r0[2] == 0.0,
                     "same_as_prev": (r2 is not None and r2[0] == r0[0] and r2[1] == r0[1]),
                     "no_t-2": r2 is None}
            fut = {k: rows.get(t + k * HOUR) for k in KS}
            obs.append(dict(id=mid, ser=ser, ev=ev, close=close, fee=fee, t=t, p0=m0, m1=m1, dm=(m1 - m0) * 100.0,
                            x=x, q1=r1, q0=r0, fut=fut, stale=stale, split="TRAIN" if close < SPLIT_TS else "TEST"))
    return obs, drop


def fit_beta(obs):
    beta, info = {}, {}
    for s in SERIES:
        tr = [o for o in obs if o["ser"] == s and o["split"] == "TRAIN"]
        zz = [100.0 * o["p0"] * (1 - o["p0"]) * o["x"] for o in tr]      # cents per unit beta
        dm = [o["dm"] for o in tr]
        szz = sum(z * z for z in zz)
        b = sum(z * d for z, d in zip(zz, dm)) / szz if szz > 0 else float("nan")
        ss = sum(d * d for d in dm)
        sse = sum((d - b * z) ** 2 for z, d in zip(zz, dm))
        beta[s] = b
        info[s] = dict(n=len(tr), beta=b, r2_through_origin=(1 - sse / ss) if ss > 0 else float("nan"),
                       sd_dm=(ss / len(tr)) ** 0.5 if tr else float("nan"),
                       last_train_t=max((o["t"] for o in tr), default=0.0),
                       n_events=len({o["ev"] for o in tr}))
    return beta, info


# ----------------------------------------------------------------------------------------------- signals
def trade(o, s_fade, k, outcomes):
    """Gross, net, net_same (cents) of fading with side s_fade (+1 buy YES, -1 sell YES) over k hours; None if n/a."""
    yb, ya, _ = o["q1"]
    mid_t = (yb + ya) / 2.0
    entry_px = ya if s_fade > 0 else yb
    half = (ya - mid_t) * 100.0
    ef = fee_c(o["fee"], entry_px)
    if k == 0:
        gross = 0.0
        exit_px = yb if s_fade > 0 else ya
        xf = fee_c(o["fee"], exit_px)
        net = s_fade * (exit_px - entry_px) * 100.0 - ef - xf
        return gross, net, gross - 2 * (half + ef)
    if k == "S":
        res = outcomes.get(o["id"])
        if res is None:
            return None
        res = float(res[0])
        gross = s_fade * (res - mid_t) * 100.0
        net = s_fade * (res - entry_px) * 100.0 - ef
        return gross, net, gross - (half + ef)
    f = o["fut"][k]
    if not two_sided(f):
        return None
    mid_x = (f[0] + f[1]) / 2.0
    gross = s_fade * (mid_x - mid_t) * 100.0
    exit_px = f[0] if s_fade > 0 else f[1]                 # long sells at the bid, short buys back at the ask
    xf = fee_c(o["fee"], exit_px)
    net = s_fade * (exit_px - entry_px) * 100.0 - ef - xf
    return gross, net, gross - 2 * (half + ef)


def cluster_t(vals, keys):
    n = len(vals)
    if n < 2:
        return float("nan"), len(set(keys))
    mean = sum(vals) / n
    cl = collections.defaultdict(float)
    for v, k in zip(vals, keys):
        cl[k] += v - mean
    g = len(cl)
    if g < 2:
        return float("nan"), g
    var = g / (g - 1.0) * sum(u * u for u in cl.values()) / (n * n)
    N_T[0] += 1
    return (mean / math.sqrt(var) if var > 0 else float("nan")), g


def date_key(o):
    return time.strftime("%Y-%m-%d", time.gmtime(o["close"]))


def cell(sigs, k, outcomes, by_date=False):
    rows = []
    for o, s_fade in sigs:
        r = trade(o, s_fade, k, outcomes)
        if r is not None:
            rows.append((o, r))
    if not rows:
        return None
    key = (lambda o: date_key(o)) if by_date else (lambda o: o["ev"])
    keys = [key(o) for o, _ in rows]
    out = {"n": len(rows)}
    for j, name in enumerate(("gross", "net", "net_same")):
        vals = [r[j] for _, r in rows]
        t, g = cluster_t(vals, keys)
        out[name] = sum(vals) / len(vals)
        out["t_" + name] = t
        out["G"] = g
    return out


def fmt(c):
    if c is None:
        return "n=0"
    f = lambda v: "nan" if v != v else "%+.2f" % v
    return ("n=%4d G=%3d | gross %s (t %s) | net %s (t %s) | net_same %s (t %s)" %
            (c["n"], c["G"], f(c["gross"]), f(c["t_gross"]), f(c["net"]), f(c["t_net"]),
             f(c["net_same"]), f(c["t_net_same"])))


# ----------------------------------------------------------------------------------------------- main
def main():
    perp, q, static, outcomes = load()
    obs, drop = build_obs(perp, q, static)
    beta, info = fit_beta(obs)

    print("P8 hist-fade, run %s UTC" % time.strftime("%Y-%m-%d %H:%M", time.gmtime()))
    print("ladder frames: hourly candle closing quotes (sizes unknown); perp candles from %s" %
          utc(min(min(v) for v in perp.values())))
    print("markets with candles in the perp window: %d ; (rung,hour) with two-sided quotes at t-1,t and perp at t-1,t: %d"
          % (len(q), len(obs)))
    print("dropped (rung,hour) candidates:", dict(drop))
    print()
    print("== train fit: dm(c) = beta * 100*p(1-p)*x, per series, OLS through origin, TRAIN (close < 2026-12-01) ==")
    for s in SERIES:
        i = info[s]
        print("%-10s n=%5d events=%2d beta=%+9.3f R2(origin)=%.3f sd(dm)=%.2fc last train t=%s" %
              (s, i["n"], i["n_events"], i["beta"], i["r2_through_origin"], i["sd_dm"], utc(i["last_train_t"])))
    print()

    cnt = collections.Counter((o["ser"], o["split"]) for o in obs)
    print("== (rung,hour) obs and events by series x split ==")
    for s in SERIES:
        evs = {sp: len({o["ev"] for o in obs if o["ser"] == s and o["split"] == sp}) for sp in ("TRAIN", "TEST")}
        print("%-10s TRAIN obs %5d (%2d events)   TEST obs %5d (%2d events)" %
              (s, cnt[(s, "TRAIN")], evs["TRAIN"], cnt[(s, "TEST")], evs["TEST"]))
    print()

    sig = {}                                  # (D, split) -> list of (obs, s_fade)
    dropped_overlap = collections.Counter()
    for D in DS:
        for sp in ("TRAIN", "TEST"):
            sig[(D, sp)] = []
        for o in obs:
            r = o["dm"] - beta[o["ser"]] * 100.0 * o["p0"] * (1 - o["p0"]) * o["x"]
            if abs(r) < D:
                continue
            if o["split"] == "TEST" and o["t"] <= info[o["ser"]]["last_train_t"]:
                dropped_overlap[D] += 1
                continue
            o = dict(o, r=r)
            sig[(D, o["split"])].append((o, -1 if r > 0 else 1))
    print("== signals ==  (TEST signals dropped because t <= last train obs of the series:", dict(dropped_overlap), ")")
    for D in DS:
        for sp in ("TRAIN", "TEST"):
            L = sig[(D, sp)]
            n = len(L)
            if not n:
                print("D=%gc %s: 0 signals" % (D, sp))
                continue
            same = sum(1 for o, s in L if (o["r"] > 0) == (o["dm"] > 0)) / n
            spr = sorted((o["q1"][1] - o["q1"][0]) * 100 for o, s in L)
            st = {k: sum(1 for o, s in L if o["stale"][k]) / n for k in ("volh0", "same_as_prev", "no_t-2")}
            pxs = sorted(o["p0"] for o, s in L)
            print("D=%gc %-5s n=%4d events=%3d | sign(r)=sign(dm) %.2f | spread at t: median %.1fc p90 %.1fc | "
                  "mid_{t-1} median %.2f | prev-hour quote proxies: no trade in t-1 %.2f, quote identical to t-2 %.2f, "
                  "no candle at t-2 %.2f" %
                  (D, sp, n, len({o["ev"] for o, s in L}), same, spr[n // 2], spr[int(.9 * n)], pxs[n // 2],
                   st["volh0"], st["same_as_prev"], st["no_t-2"]))
    print()

    print("== RESULTS (cents per contract; t event-clustered). k=0 placebo: gross is zero by construction, net = round-trip cost ==")
    kinds = [0, 1, 2, 3, "S"]
    names = {0: "k=0 placebo", 1: "k=1", 2: "k=2", 3: "k=3", "S": "hold to settle"}
    results = {}
    for sp in ("TEST", "TRAIN"):
        for D in DS:
            L = sig[(D, sp)]
            print("---- %s  D=%gc  POOLED over series ----" % (sp, D))
            for k in kinds:
                c = cell(L, k, outcomes)
                results[(sp, D, "ALL", k)] = c
                print("  %-15s %s" % (names[k], fmt(c)))
                if k != 0:
                    cd = cell(L, k, outcomes, by_date=True)
                    if cd:
                        print("  %-15s   (close-date clusters: G=%d, t_gross %+.2f, t_net %+.2f)" %
                              ("", cd["G"], cd["t_gross"], cd["t_net"]))
            for s in SERIES:
                Ls = [x for x in L if x[0]["ser"] == s]
                print("  [%s]" % s)
                for k in kinds:
                    c = cell(Ls, k, outcomes)
                    results[(sp, D, s, k)] = c
                    print("    %-15s %s" % (names[k], fmt(c)))
            print()

    z = [results[key]["gross"] for key in results if key[3] == 0 and results[key]]
    print("placebo k=0: max |gross| over every cell = %.12f" % max(abs(v) for v in z))
    prim = [("TEST", D, "ALL", k) for D in DS for k in (1, 2, 3, "S")]
    print()
    print("COUNT: primary confirmatory tests = %d (TEST, pooled, net: 2 D x [k=1,2,3, settle]); "
          "t-statistics computed in total = %d (gross, net, net_same for every cell incl. per series, both splits, "
          "placebo and close-date clusters). Cells with n=0 or one cluster give no t." % (len(prim), N_T[0]))
    print("PRIMARY (TEST pooled net, event-clustered t):")
    for key in prim:
        c = results[key]
        print("  D=%gc %-15s n=%d G=%d net %+.2f t %+.2f  gross %+.2f t %+.2f" %
              (key[1], names[key[3]], c["n"], c["G"], c["net"], c["t_net"], c["gross"], c["t_gross"]))


if __name__ == "__main__":
    main()
