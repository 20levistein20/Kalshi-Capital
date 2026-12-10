#!/usr/bin/env python3
"""P6-08 m2 replay: does lowering `min_spread` (quote interior rungs with a real book) earn, pre-game?

Read-only on data/ (never written). Imports the live bot's own code read-only and calls its own
`build` (games, estimated starts) and `quotes_for` (fit, band, edge, fee check, quote rule) on every engine
snap, with only PARAMS["min_spread"] changed. Rerun:

    python3 pods/P6/research/p6_08_m2_replay.py                 # all snaps under data/snaps/
    python3 pods/P6/research/p6_08_m2_replay.py --nhl           # also a run with NHL ladders added (info only)

What is replayed from on_tick (per snap = one "tick", quotes assumed to rest until the next snap):
  - game window: estimated start from start_of(); quote only while start - now >= pregame_buffer_min (15)
    and start - now <= max_days_ahead (3 d). Every quote is tagged with hours-to-start; the headline only
    counts quotes placed while start - now >= 60 min.
  - cool (approximation): a game is cooled at a snap when any of its rung mids (m.mid, last-trade fallback
    included, as the bot does) moved >= anchor_move (3c) since the previous snap (cool_s 1800 ~ one snap gap).
    The live bot compares 2-min ticks; the snap proxy sees only net 30-min moves. A no-cool run is printed too.
  - plans sorted widest-spread first and capped at max_rungs (8) per tick across all games.
  - inventory per rung: a filled side is not re-posted until the other side fills (the bot offers the held
    token at the other side's price instead); qty 10 per side. Game budget ($120) never binds at <= 8 rungs
    x 10 lots without carried inventory and is not modelled; neither is the 'sore' (10c against) block, nor
    the print-through pull (snaps carry no prints).

Fill model (P2 maker_census.py snap model, adapted to the bot's own price and its 10-lot size):
  window = two consecutive snaps <= 45 min apart; dv = vol(t1) - vol(t0); last1 = last print at t1.
  YES bid at L: fills if last1 <= L; queue ahead q = ybs0 if L == yb0 (joins the touch) else 0;
                filled = min(qty, floor(0.5*dv - q)).
  YES ask at L (the bot's NO bid at 1 - L, or a sell of held YES): mirror with last1 >= L, q = yas0 if L == ya0.
  Tape-exact: where the recorder (data/episodes/*/steps.jsonl.gz) saw the market inside the window, the exact
  broker logic (P2's engine_fill_from_tape, copied) is run on the real prints as well.
Markout (cents/contract, maker P&L): buy YES at L -> mid - L; sell YES at L -> L - mid.
  h1 = mid at t1 (next snap), h2 = mid at the snap after (both yb and ya needed; if the market is gone and a
  settled result is known, the result is used; otherwise the fill is 'lost' for that horizon).
  Settlement markout where a result is known (data/meta/settled.json, data/episodes/*/settlement.json).
  edge at fill = fair - L for bids, L - fair for asks (= fair - price paid for the token bought).
  SE clustered by GAME (all ladders of one game share one cluster; CR1).
Fair check (leave-one-out): for every quoted rung, fair (fit on the other informative rungs; the bot already
  excludes the rung itself) minus the rung's own mid.
"""
from __future__ import annotations

import argparse
import glob
import gzip
import json
import math
import os
import statistics as stats
import sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)

from engine.model import Market, Obj  # noqa: E402
from engine.fees import fee as _fee  # noqa: E402
from strategies.p6_sports.p6_altline_band_maker_m1 import AltLineBandMaker, start_of  # noqa: E402

MAX_GAP = 45 * 60
PF = 0.5                      # execution.maker_print_fraction
VARIANTS = [0.30, 0.10, 0.06, 0.04]
PRIMARY = 0.06
BUCKETS = [(24, 1e9, ">24h"), (6, 24, "6-24h"), (1, 6, "1-6h"), (0.25, 1, "15-60min")]


def p(*a):
    return os.path.join(ROOT, *a)


def load_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def load_snaps():
    out = []
    for f in sorted(glob.glob(p("data", "snaps", "*", "*.json.gz"))):
        with gzip.open(f, "rt") as fh:
            d = json.load(fh)
        if not d.get("ok", True):
            continue
        out.append((float(d["ts"]), d.get("markets") or []))
    out.sort(key=lambda x: x[0])
    return out


def load_results():          # copied from P2 maker_census.py
    res = {}
    for k, v in (load_json(p("data", "meta", "settled.json"), {}) or {}).items():
        try:
            res[k] = float(v[0])
        except (TypeError, ValueError, IndexError):
            pass
    for f in glob.glob(p("data", "episodes", "*", "settlement.json")):
        for t, v in (load_json(f, {}) or {}).items():
            try:
                res.setdefault("K:" + t, float(v))
            except (TypeError, ValueError):
                pass
    return res


def load_tape():             # copied from P2 maker_census.py
    tape, seen = defaultdict(list), defaultdict(list)
    for f in glob.glob(p("data", "episodes", "*", "steps.jsonl.gz")):
        with gzip.open(f, "rt") as fh:
            for line in fh:
                s = json.loads(line)
                for t in s.get("books") or {}:
                    seen["K:" + t].append(s["ts"])
                for tr in s.get("trades") or []:
                    tape["K:" + tr["t"]].append((tr["ts"], tr["yp"], tr["n"], tr["side"]))
    for v in tape.values():
        v.sort()
    return tape, seen


def engine_fill_from_tape(prints, side, L, q, lot):   # copied from P2 maker_census.py (exact broker logic)
    got = 0.0
    for ts, yp, n, tside in prints:
        if side == "buy":
            if tside != "no" or yp > L + 1e-9:
                continue
        else:
            if tside != "yes" or yp < L - 1e-9:
                continue
        avail = PF * float(n)
        if abs(yp - L) < 1e-6:
            if q >= avail:
                q -= avail
                continue
            avail -= q
            q = 0.0
        got += avail
        if got >= lot:
            break
    return math.floor(min(lot, got) + 1e-9)


def mid2(m):
    if m is None:
        return None
    yb, ya = m.get("yb"), m.get("ya")
    return (yb + ya) / 2.0 if yb is not None and ya is not None else None


def cluster_se(vals, groups):
    n = len(vals)
    if n < 2:
        return None
    mu = sum(vals) / n
    by = defaultdict(float)
    for v, g in zip(vals, groups):
        by[g] += v - mu
    G = len(by)
    if G < 2:
        return None
    return math.sqrt(G / (G - 1.0)) * math.sqrt(sum(s * s for s in by.values())) / n


def summ(xs, gs):
    if not xs:
        return {"n": 0, "events": 0}
    return {"n": len(xs), "events": len(set(gs)), "mean": sum(xs) / len(xs), "median": stats.median(xs),
            "se": cluster_se(xs, gs)}


def fmt(d):
    if not d or d.get("n", 0) == 0:
        return "n 0"
    se = d.get("se")
    return f"{d['mean']:+.2f} (med {d['median']:+.1f}, se {'-' if se is None else f'{se:.2f}'}, n {d['n']}/{d['events']}g)"


def family(series):
    if series.startswith("KXNCAAMB1H"):
        return "NCAAMB 1H"
    if series.startswith("KXNBA1H"):
        return "NBA 1H"
    if series.startswith("KXNCAAWB"):
        return "NCAAWB"
    if series.startswith("KXNHL"):
        return "NHL"
    return "other (NFL 1H)"


class Ctx:
    def __init__(self, now, markets, cfg):
        self.now = now
        self.markets = markets
        self.by_id = {m["id"]: m for m in markets}
        self.cfg = cfg
        self.limits = Obj({})

    def series(self, *prefixes):
        return [m for m in self.markets if (m.series or "").startswith(prefixes)]

    def fee(self, mid, px, qty, maker=False):
        m = self.by_id.get(mid)
        return _fee(self.cfg, m, px, qty, maker) if m is not None else 0.0


def replay(snaps, cfg, min_spread, results, tape, seen, cool_on=True, extra_ladders=()):
    params = {"min_spread": min_spread}
    if extra_ladders:
        params["ladders"] = list(AltLineBandMaker.PARAMS["ladders"]) + [list(x) for x in extra_ladders]
    bot = AltLineBandMaker(params)
    P = bot.p
    inv = defaultdict(lambda: [0.0, 0.0])        # market id -> [yq, nq]
    prev_mids, prev_t = {}, None
    quotes, fills, fairchk = [], [], []
    n_cooled = n_games = n_plans = n_capped = 0
    for i, (t0, raw) in enumerate(snaps):
        mk = [Market(d) for d in raw if not d.get("stale")]
        ctx = Ctx(t0, mk, cfg)
        games, starts = bot.build(ctx)
        nxt = snaps[i + 1] if i + 1 < len(snaps) and snaps[i + 1][0] - t0 <= MAX_GAP else None
        nxt2 = snaps[i + 2] if nxt and i + 2 < len(snaps) and snaps[i + 2][0] - nxt[0] <= MAX_GAP else None
        B = {d["id"]: d for d in nxt[1]} if nxt else {}
        C = {d["id"]: d for d in nxt2[1]} if nxt2 else {}
        gap_ok = prev_t is not None and t0 - prev_t <= MAX_GAP
        mids_now, plans = {}, []
        for gk, ladders in sorted(games.items()):
            gid = gk[0] + gk[1]
            start = starts.get(gk)
            if start is None or t0 > start - P.pregame_buffer_min * 60.0 or start - t0 > P.max_days_ahead * 86400.0:
                continue
            n_games += 1
            ms = sorted((m for rungs in ladders.values() for _, m in rungs), key=lambda x: x.id)
            mids = [round(m.mid, 3) if m.mid is not None else -1.0 for m in ms]
            mids_now[gid] = mids
            old = prev_mids.get(gid) if gap_ok else None
            moved = bool(old) and len(old) == len(mids) and any(
                a >= 0 and b >= 0 and abs(a - b) >= P.anchor_move - 1e-9 for a, b in zip(old, mids))
            if moved:
                n_cooled += 1
                if cool_on:
                    continue
            for lk in sorted(ladders):
                for q in bot.quotes_for(ctx, ladders[lk]):
                    plans.append((-(q[0].ya - q[0].yb), q[0].id, gid, (start - t0) / 3600.0, q))
        prev_mids, prev_t = mids_now, t0
        plans.sort(key=lambda x: (x[0], x[1]))
        n_plans += len(plans)
        n_capped += max(0, len(plans) - P.max_rungs)
        for _, _, gid, hts, (m, bid, ask, fair, lo, hi) in plans[: P.max_rungs]:
            own_mid = m.mid
            fairchk.append({"g": gid, "fam": family(m.series), "hts": hts, "err": (fair - own_mid) * 100,
                            "spr": (m.ya - m.yb) * 100,
                            "edge": max(fair - bid if bid is not None else 0, ask - fair if ask is not None else 0) * 100})
            yq, nq = inv[m.id]
            sides = []
            if bid is not None:                    # YES-bid side: buy YES, or sell held NO at 1 - bid
                if nq >= 1:
                    sides.append(("buy", bid, int(nq), "unwindN"))
                elif yq < 1:
                    sides.append(("buy", bid, int(min(P.qty, P.inv_cap)), "open"))
            if ask is not None:                    # YES-ask side: sell held YES, or buy NO at 1 - ask
                if yq >= 1:
                    sides.append(("sell", ask, int(yq), "unwindY"))
                elif nq < 1:
                    sides.append(("sell", ask, int(min(P.qty, P.inv_cap)), "open"))
            m1 = B.get(m.id)
            for side, L, qty, kind in sides:
                rec = {"g": gid, "fam": family(m.series), "id": m.id, "t": t0, "hts": hts, "side": side, "L": L,
                       "fair": fair, "spr": (m.ya - m.yb) * 100, "join": False, "fill": 0, "tape": None}
                quotes.append(rec)
                if nxt is None or m1 is None:
                    continue
                dv = max(0.0, (m1.get("vol") or 0.0) - (m.vol or 0.0))
                last1 = m1.get("last")
                if side == "buy":
                    join = abs(L - m.yb) < 1e-6
                    qa = (m.ybs or 0.0) if join else 0.0
                    hit = last1 is not None and dv > 0 and last1 <= L + 1e-9
                else:
                    join = abs(L - m.ya) < 1e-6
                    qa = (m.yas or 0.0) if join else 0.0
                    hit = last1 is not None and dv > 0 and last1 >= L - 1e-9
                rec["join"] = join
                rec["dv"], rec["qa"] = dv, qa
                rec["hit"] = bool(hit)
                rec["ins"] = round(((L - m.yb) if side == "buy" else (m.ya - L)) * 100)
                f = math.floor(min(qty, max(0.0, PF * dv - qa)) + 1e-9) if hit else 0
                rec["fill"] = f
                sv = seen.get(m.id)
                if sv and any(t0 < x <= nxt[0] + 300 for x in sv):
                    pr = [x for x in tape.get(m.id, []) if t0 < x[0] <= nxt[0]]
                    rec["tape"] = engine_fill_from_tape(pr, side, L, qa, qty)
                if f >= 1:
                    if side == "buy":
                        if kind == "unwindN":
                            inv[m.id][1] -= f
                        else:
                            inv[m.id][0] += f
                    else:
                        if kind == "unwindY":
                            inv[m.id][0] -= f
                        else:
                            inv[m.id][1] += f
                    res = results.get(m.id)

                    def mko(mm, gone):
                        v = mid2(mm)
                        if v is None and gone and res is not None:
                            v = res
                        if v is None:
                            return None
                        return (v - L) * 100 if side == "buy" else (L - v) * 100
                    h1 = mko(m1, False)
                    h2 = mko(C.get(m.id), nxt2 is not None and m.id not in C) if nxt2 else None
                    st = None if res is None else ((res - L) * 100 if side == "buy" else (L - res) * 100)
                    edge = (fair - L) * 100 if side == "buy" else (L - fair) * 100
                    fills.append({"g": gid, "fam": family(m.series), "hts": hts, "q": f, "h1": h1, "h2": h2, "st": st,
                                  "edge": edge, "join": join, "side": side, "kind": kind, "id": m.id, "t": t0,
                                  "tape": rec["tape"]})
    return {"quotes": quotes, "fills": fills, "fair": fairchk, "cooled": n_cooled, "games_in_window": n_games,
            "plans": n_plans, "capped": n_capped}


def bucket(h):
    for lo, hi, lab in BUCKETS:
        if lo <= h < hi:
            return lab
    return "<15min"


def report(R, label, pre_only_min=1.0):
    Q = [q for q in R["quotes"] if q["hts"] >= pre_only_min]
    F = [f for f in R["fills"] if f["hts"] >= pre_only_min]
    out = {}
    print(f"\n--- {label}: quotes {len(Q)} (rungs-sides; quoted rungs {len({(q['id'], q['t']) for q in Q})}), "
          f"games quoted {len({q['g'] for q in Q})}, fills {len(F)} ({sum(f['q'] for f in F)} contracts) "
          f"on {len({f['g'] for f in F})} games")
    tq = [q for q in Q if q["tape"] is not None]
    print(f"    tape-covered quote-windows {len(tq)}: snap fills {sum(1 for q in tq if q['fill'] >= 1)}, "
          f"tape-exact fills {sum(1 for q in tq if q['tape'] >= 1)}")
    hdr = "family|bucket|quotes|games q|fills|contracts|games f|edge(fair-px) c|h1|h2|settle|lost h2"
    print(hdr)
    fams = sorted({q["fam"] for q in Q} | {f["fam"] for f in F})
    for fam in fams + ["ALL"]:
        for lab in [b[2] for b in BUCKETS if b[0] >= pre_only_min or pre_only_min < 1] + ["all"]:
            if lab == "15-60min" and pre_only_min >= 1:
                continue
            qq = [q for q in Q if (fam == "ALL" or q["fam"] == fam) and (lab == "all" or bucket(q["hts"]) == lab)]
            ff = [f for f in F if (fam == "ALL" or f["fam"] == fam) and (lab == "all" or bucket(f["hts"]) == lab)]
            if not qq and not ff:
                continue
            row = {"quotes": len(qq), "games_q": len({q["g"] for q in qq}), "fills": len(ff),
                   "contracts": sum(f["q"] for f in ff), "games_f": len({f["g"] for f in ff})}
            for h in ("edge", "h1", "h2", "st"):
                xs = [(f[h], f["g"]) for f in ff if f[h] is not None]
                row[h] = summ([x[0] for x in xs], [x[1] for x in xs])
            row["lost2"] = sum(1 for f in ff if f["h2"] is None)
            out[(fam, lab)] = row
            print("|".join([fam, lab, str(row["quotes"]), str(row["games_q"]), str(row["fills"]), str(row["contracts"]),
                            str(row["games_f"]), fmt(row["edge"]), fmt(row["h1"]), fmt(row["h2"]), fmt(row["st"]),
                            str(row["lost2"])]))
    return out


def fair_report(R, label, pre_only_min=1.0):
    X = [x for x in R["fair"] if x["hts"] >= pre_only_min]
    print(f"\n--- fair check {label} (quoted rungs, fair - own mid, cents; own rung excluded from its fit)")
    print("family|n rung-quotes|games|mean err|mean |err||p90 |err||median own spread|median edge|share |err| > edge")
    for fam in sorted({x["fam"] for x in X}) + ["ALL"]:
        xx = [x for x in X if fam == "ALL" or x["fam"] == fam]
        if not xx:
            continue
        ae = sorted(abs(x["err"]) for x in xx)
        print("|".join([fam, str(len(xx)), str(len({x["g"] for x in xx})), f"{sum(x['err'] for x in xx) / len(xx):+.2f}",
                        f"{sum(ae) / len(ae):.2f}", f"{ae[int(0.9 * (len(ae) - 1))]:.2f}",
                        f"{stats.median(x['spr'] for x in xx):.1f}", f"{stats.median(x['edge'] for x in xx):.1f}",
                        f"{sum(1 for x in xx if abs(x['err']) > x['edge']) / len(xx):.0%}"]))


def coverage(snaps):
    """How many ladder rungs of the bot's series reach the snaps, by own spread class."""
    lad = {s for s, _ in AltLineBandMaker.PARAMS["ladders"]} | {"KXNHLSPREAD", "KXNHLTOTAL"}
    c = defaultdict(lambda: defaultdict(int))
    for _, raw in snaps:
        for d in raw:
            if d.get("series") not in lad:
                continue
            yb, ya = d.get("yb"), d.get("ya")
            k = "one-sided" if yb is None or ya is None else (">=30c" if ya - yb >= 0.30 - 1e-9 else "16-29c" if ya - yb > 0.15 + 1e-9
                                                               else "10-15c" if ya - yb >= 0.10 - 1e-9 else "6-9c" if ya - yb >= 0.06 - 1e-9
                                                               else "4-5c" if ya - yb >= 0.04 - 1e-9 else "1-3c")
            c[family(d["series"])][k] += 1
    # where the flow is: contracts traded between consecutive snaps, by the bot's own hours-to-start estimate
    bot = AltLineBandMaker()
    flow = defaultdict(lambda: defaultdict(float))
    for (t0, A), (t1, Bl) in zip(snaps, snaps[1:]):
        if t1 - t0 > MAX_GAP:
            continue
        Bd = {d["id"]: d for d in Bl}
        for d in A:
            if d.get("series") not in lad or d["id"] not in Bd:
                continue
            dv = max(0.0, (Bd[d["id"]].get("vol") or 0.0) - (d.get("vol") or 0.0))
            st = start_of(Market(d), float(bot.p.exp_after_start_h.get(bot.sport_of(d["series"]), 3.0)))
            if st is None or dv <= 0:
                continue
            h = (st - t0) / 3600.0
            lab = ">24h" if h >= 24 else "6-24h" if h >= 6 else "1-6h" if h >= 1 else "0-1h" if h >= 0 else "after est. start"
            flow[family(d["series"])][lab] += dv
    print("\n--- flow: contracts traded per family by hours to the bot's estimated start (share of family total)")
    labs = [">24h", "6-24h", "1-6h", "0-1h", "after est. start"]
    print("family|total contracts|" + "|".join(labs))
    for fam, v in sorted(flow.items()):
        tot = sum(v.values())
        print(f"{fam}|{tot:,.0f}|" + "|".join(f"{v.get(k, 0) / tot:.0%}" for k in labs))
    print("\n--- coverage: rung-observations of ladder series in snaps, by own spread")
    keys = ["1-3c", "4-5c", "6-9c", "10-15c", "16-29c", ">=30c", "one-sided"]
    print("family|" + "|".join(keys))
    for fam, v in sorted(c.items()):
        print(fam + "|" + "|".join(str(v.get(k, 0)) for k in keys))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nhl", action="store_true", help="also run with KXNHLSPREAD/TOTAL ladders added (info only)")
    a = ap.parse_args()
    cfg = load_json(p("config", "fund.json"), {})
    snaps = load_snaps()
    results = load_results()
    tape, seen = load_tape()
    import datetime as dt
    span = [dt.datetime.fromtimestamp(snaps[0][0], dt.timezone.utc), dt.datetime.fromtimestamp(snaps[-1][0], dt.timezone.utc)]
    wins = sum(1 for x, y in zip(snaps, snaps[1:]) if y[0] - x[0] <= MAX_GAP)
    print(f"snaps {len(snaps)}  windows {wins}  span {span[0]:%Y-%m-%d %H:%MZ} .. {span[1]:%Y-%m-%d %H:%MZ} "
          f"({(snaps[-1][0] - snaps[0][0]) / 3600:.1f} h)  results known {len(results)}")
    coverage(snaps)
    summary = {}
    for ms in VARIANTS:
        R = replay(snaps, cfg, ms, results, tape, seen, cool_on=True)
        print(f"\n===== min_spread {ms:.2f} (cool proxy on, max_rungs 8): games-in-window ticks {R['games_in_window']}, "
              f"cooled {R['cooled']}")
        summary[ms] = report(R, f"min_spread {ms:.2f}, pre-game (start - now >= 60 min)", 1.0)
        report(R, f"min_spread {ms:.2f}, bot's own buffer (start - now >= 15 min)", 0.25)
        fair_report(R, f"min_spread {ms:.2f} pre-game", 1.0)
        if ms == PRIMARY:
            Q = [q for q in R["quotes"] if q["hts"] >= 1.0 and "dv" in q]
            print(f"    0.06 diagnostics: rung-plans {R['plans']}, dropped by max_rungs {R['capped']}; pre-game quote-windows "
                  f"with a next snap {len(Q)}: any flow (dv>0) {sum(q['dv'] > 0 for q in Q)}, last print at/through our "
                  f"level {sum(q['hit'] for q in Q)}, joined the touch {sum(q['join'] for q in Q)} "
                  f"(median queue ahead {stats.median([q['qa'] for q in Q if q['join']] or [0]):.0f} lots), "
                  f"median cents inside the touch {stats.median([q['ins'] for q in Q] or [0]):.0f}")
            jf = [f for f in R["fills"] if f["hts"] >= 1.0]
            print(f"    0.06 pre-game fills: join-touch {sum(f['join'] for f in jf)}, inside {sum(not f['join'] for f in jf)}; "
                  f"bid {sum(f['side'] == 'buy' for f in jf)}, ask {sum(f['side'] == 'sell' for f in jf)}; "
                  f"unwinds {sum(f['kind'] != 'open' for f in jf)}")
            for f in sorted(jf, key=lambda f: f["t"]):
                print(f"    fill {f['id'][2:]} t={dt.datetime.fromtimestamp(f['t'], dt.timezone.utc):%m-%d %H:%M} hts {f['hts']:.1f} "
                      f"{f['side']} q {f['q']} edge {f['edge']:+.1f} h1 {f['h1'] if f['h1'] is None else round(f['h1'], 1)} "
                      f"h2 {f['h2'] if f['h2'] is None else round(f['h2'], 1)} st {f['st']} tape {f['tape']}")
    # sensitivity: no cool proxy
    for ms in VARIANTS:
        R = replay(snaps, cfg, ms, results, tape, seen, cool_on=False)
        print(f"\n===== SENSITIVITY min_spread {ms:.2f}, cool proxy OFF")
        report(R, f"min_spread {ms:.2f} no-cool, pre-game", 1.0)
    if a.nhl:
        for ms in VARIANTS:
            R = replay(snaps, cfg, ms, results, tape, seen, cool_on=True,
                       extra_ladders=[["KXNHLSPREAD", "spread"], ["KXNHLTOTAL", "total"]])
            print(f"\n===== INFO min_spread {ms:.2f} with NHL ladders added (not part of m2)")
            report(R, f"min_spread {ms:.2f} +NHL, pre-game", 1.0)
            fair_report(R, f"min_spread {ms:.2f} +NHL", 1.0)

    # pre-registered seat rule at 0.06 (headline run: cool proxy on, max_rungs 8, pre-game >= 60 min)
    r = summary[PRIMARY].get(("ALL", "all"), {"fills": 0, "games_f": 0, "h2": {"n": 0}, "edge": {"n": 0}})
    h2, ed = r["h2"], r["edge"]
    conds = {
        "fills >= 60": r["fills"] >= 60,
        "events >= 15": r["games_f"] >= 15,
        "h2 mean >= +0.5c": h2.get("n", 0) > 0 and h2["mean"] >= 0.5,
        "h2 mean - 1 SE > 0": h2.get("n", 0) > 1 and h2.get("se") is not None and h2["mean"] - h2["se"] > 0,
        "mean(fair - price) >= 0": ed.get("n", 0) > 0 and ed["mean"] >= 0,
    }
    verdict = "PASS" if all(conds.values()) else ("INSUFFICIENT DATA" if not (conds["fills >= 60"] and conds["events >= 15"]) else "FAIL")
    print(f"\n===== SEAT RULE (min_spread 0.06, pre-game): fills {r['fills']} games {r['games_f']} h2 {fmt(h2)} edge {fmt(ed)}")
    for k, v in conds.items():
        print(f"  {k}: {'yes' if v else 'NO'}")
    print(f"VERDICT: {verdict}")


if __name__ == "__main__":
    main()
