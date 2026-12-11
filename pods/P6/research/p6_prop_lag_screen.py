"""P6 prop-lag screen: do pre-game player-prop ladders lag game-line jumps by >= one 30-min snapshot?

Read-only. Reads data/snaps/<day>/<HHMM>.json.gz (never writes anything). Writes nothing; prints tables.

Usage (from the repo root):
    python3 -W ignore pods/P6/research/p6_prop_lag_screen.py                 # NBA and NFL, all snaps
    python3 -W ignore pods/P6/research/p6_prop_lag_screen.py --league NBA --verbose
    python3 -W ignore pods/P6/research/p6_prop_lag_screen.py --league NBA --ml-jump 0.03 --line-jump 0.75   # sensitivity

Definitions
  game        league + event code segment, e.g. NBA:26DEC10CHIORL. Teams = suffixes of the <L>GAME markets that
              occur in the code; the team whose code starts the string is away, the other home.
  start       scheduled start = close - 48 h of the game's <L>GAME market (P6 start-guard convention check).
  window      consecutive snapshot pair (t0, t1) with t1 - t0 <= 45 min and t1 <= start - 60 min.
  mid         (yb + ya) / 2, only when both sides exist and ya - yb <= 0.10 ("usable book").
  ML          P(home) = mean of mid(home ML) and 1 - mid(away ML), over the ML markets usable at BOTH ends.
  total line  median total: strike where the KXxxxTOTAL ladder's P(over) crosses 0.5, linear interpolation
              between adjacent strikes, using only rungs usable at BOTH ends (so rung churn cannot move it).
  spread line median home margin: home rungs give (s, P(M > s)), away rungs give (-s, 1 - P(away by > s));
              crossing of 0.5 as above, same both-ends rung set.
  team total  same crossing on <L>TEAMTOTAL per team (rarely present).
  jump        |dP(home)| >= 0.04, or |d total| >= 1 pt, or |d margin| >= 1 pt, or |d team total| >= 1 pt.
  prop rung   any <L>* market whose suffix is <TEAM><PLAYER><n>-<rung> (TEAM one of the game's teams);
              series discovered from the data and listed in the output (PROT variants included).
  repricing   per window: rungs usable at both ends; share with |d mid| >= 2c, median |d mid|. "lost/widened" =
              rungs usable at t0 but missing or unusable (one-sided / spread > 10c) at t1, as a share of t0 rungs.
  lag table   for each jump window k: the game's prop repricing in windows k-1, k, k+1, k+2 (each must be a
              valid consecutive window of that game). Baseline = valid windows of games with a measurable ML at
              both ends, no jump in that window nor in the two before it nor the one after it.
  direction   implied team points: home = (T + M)/2, away = (T - M)/2. A prop move >= 2c is "consistent" if its
              sign equals the sign of the jump window's d(team points) for the player's team. Only for jumps
              where a total or spread line was measured and moved; ML-only jumps have no defensible prop sign
              (a star ruled out lowers his team's ML but raises teammates' props), so they are excluded.
  stale (hindsight) in a jump window k, a rung whose mid moved < 1c; at t1 a taker could buy YES at ya1 or NO at
              1 - yb1. Counted if the mid at the end of window k+1 or k+2 is through that price by >= 3c after
              the taker fee (engine/fees.kalshi_fee on a 100-lot). Same count on baseline windows = noise rate.
              This uses the LATER mid as fair: it is an ex-post upper bound, not an ex-ante tradeable fair.
              No ex-ante prop fair is derived from the game line (no defensible player-share model here).

Limitations: 30-min resolution cannot see sub-30-min lags; snapshots drop zero-volume rungs; jump = line move,
not verified news; few games carry props pre-game in the ledger window.
"""
from __future__ import annotations

import argparse
import glob
import gzip
import json
import os
import re
import statistics as st
import sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)
from engine.fees import kalshi_fee  # noqa: E402  (read-only use of the fee function)

MAXGAP = 45 * 60
PRE = 3600
ML_J, LINE_J, MOVE, MAXSPR, STALE = 0.04, 1.0, 0.02, 0.10, 0.03
PLAYER = re.compile(r"^[A-Z]+\d+$")
RUNG = re.compile(r"^[\dP]+$")


def usable(q):
    yb, ya = q[0], q[1]
    return yb is not None and ya is not None and 0 < yb <= ya < 1 and ya - yb <= MAXSPR + 1e-9


def mid(q):
    return (q[0] + q[1]) / 2.0


def crossing(pts):
    """pts: list of (x, P(X > x)). Median = 0.5 crossing, linear interpolation; median of crossings."""
    agg = defaultdict(list)
    for x, p in pts:
        agg[x].append(p)
    s = sorted((x, sum(v) / len(v)) for x, v in agg.items())
    if len(s) < 2:
        return None
    xs = []
    for (x0, p0), (x1, p1) in zip(s, s[1:]):
        if (p0 - 0.5) * (p1 - 0.5) <= 0 and p0 != p1:
            xs.append(x0 + (p0 - 0.5) * (x1 - x0) / (p0 - p1))
    return st.median(xs) if xs else None


def load(snap_dir, leagues):
    files = sorted(glob.glob(os.path.join(snap_dir, "*", "*.json.gz")))
    snaps = []  # (ts, {id: (yb, ya, floor, mult)})
    info = {}  # id -> (league, series, code, suffix_parts)
    close = defaultdict(list)
    for f in files:
        d = json.load(gzip.open(f))
        if not d.get("ok", True):
            continue
        book = {}
        for m in d["markets"]:
            s = m.get("series") or ""
            lg = next((L for L in leagues if s.startswith("KX" + L)), None)
            if not lg:
                continue
            parts = m["id"].split(":", 1)[-1].split("-")
            if len(parts) < 3 or not re.match(r"^\d{2}[A-Z]{3}\d{2}[A-Z]+$", parts[1]):
                continue
            fl = (m.get("strike") or {}).get("floor")
            fee = m.get("fee") or ["k", 1.0, 0]
            book[m["id"]] = (m.get("yb"), m.get("ya"), fl, fee[1] if len(fee) > 1 and fee[1] else 1.0)
            if m["id"] not in info:
                info[m["id"]] = (lg, s, parts[1], parts[2:])
            if s == "KX" + lg + "GAME" and m.get("close"):
                close[(lg, parts[1])].append(m["close"])
        snaps.append((d["ts"], book))
    return snaps, info, close


def classify(info, close):
    teams = defaultdict(set)
    for mid_, (lg, s, code, suf) in info.items():
        if s == "KX" + lg + "GAME" and len(suf) == 1 and suf[0] in code[7:]:
            teams[(lg, code)].add(suf[0])
    games = {}
    for g, ts in teams.items():
        lg, code = g
        rest = code[7:]
        if len(ts) != 2 or g not in close:
            continue
        away = next((t for t in ts if rest.startswith(t)), None)
        home = next((t for t in ts if t != away), None)
        if not away or not home or away + home != rest:
            continue
        games[g] = {"start": st.median(close[g]) - 48 * 3600, "away": away, "home": home}
    kind = {}
    prop_series = defaultdict(int)
    for mid_, (lg, s, code, suf) in info.items():
        g = (lg, code)
        if g not in games:
            continue
        G = games[g]
        tl = sorted((G["away"], G["home"]), key=len, reverse=True)
        if s == "KX" + lg + "GAME" and len(suf) == 1 and suf[0] in tl:
            kind[mid_] = ("ml", g, suf[0])
        elif s == "KX" + lg + "TOTAL" and len(suf) == 1:
            kind[mid_] = ("tot", g, None)
        elif s in ("KX" + lg + "SPREAD", "KX" + lg + "TEAMTOTAL") and len(suf) == 1:
            t = next((t for t in tl if suf[0].startswith(t) and suf[0][len(t):].isdigit()), None)
            if t:
                kind[mid_] = ("spr" if s.endswith("SPREAD") else "tt", g, t)
        elif len(suf) == 2 and PLAYER.match(suf[0]) and RUNG.match(suf[1]):
            t = next((t for t in tl if suf[0].startswith(t)), None)
            if t:
                kind[mid_] = ("prop", g, t)
                prop_series[s] += 1
    return games, kind, prop_series


def window_lines(b0, b1, ids, kind, G):
    """Line levels at both ends from rungs usable at both ends. Returns dict name -> (v0, v1)."""
    out = {}
    both = [i for i in ids if i in b0 and i in b1 and usable(b0[i]) and usable(b1[i])]
    ml = [i for i in both if kind[i][0] == "ml"]
    if ml:
        f = lambda b: st.mean(mid(b[i]) if kind[i][2] == G["home"] else 1 - mid(b[i]) for i in ml)
        out["ml"] = (f(b0), f(b1))
    tot = [i for i in both if kind[i][0] == "tot" and b0[i][2] is not None]
    if tot:
        v = [crossing([(b[i][2], mid(b[i])) for i in tot]) for b in (b0, b1)]
        if None not in v:
            out["tot"] = tuple(v)
    spr = [i for i in both if kind[i][0] == "spr" and b0[i][2] is not None]
    if spr:
        def pts(b):
            return [((b[i][2], mid(b[i])) if kind[i][2] == G["home"] else (-b[i][2], 1 - mid(b[i]))) for i in spr]
        v = [crossing(pts(b)) for b in (b0, b1)]
        if None not in v:
            out["spr"] = tuple(v)
    for t in (G["home"], G["away"]):
        tt = [i for i in both if kind[i][0] == "tt" and kind[i][2] == t and b0[i][2] is not None]
        if tt:
            v = [crossing([(b[i][2], mid(b[i])) for i in tt]) for b in (b0, b1)]
            if None not in v:
                out["tt_" + t] = tuple(v)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snaps", default=os.path.join(ROOT, "data", "snaps"))
    ap.add_argument("--league", action="append", choices=["NBA", "NFL"])
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--ml-jump", type=float, default=ML_J, help="ML jump threshold (prob), default 0.04")
    ap.add_argument("--line-jump", type=float, default=LINE_J, help="total/spread jump threshold (pts), default 1")
    a = ap.parse_args()
    ml_j, line_j = a.ml_jump, a.line_jump
    leagues = a.league or ["NBA", "NFL"]
    snaps, info, close = load(a.snaps, leagues)
    games, kind, prop_series = classify(info, close)
    print(f"snapshots {len(snaps)}  {snaps[0][0]:.0f}..{snaps[-1][0]:.0f}  games with two ML teams {len(games)}")
    print("prop series (market ids seen):", dict(sorted(prop_series.items())))
    by_game = defaultdict(list)
    for i, k in kind.items():
        by_game[k[1]].append(i)

    fee = lambda px, mult: kalshi_fee(px, 100, mult) / 100.0
    for lg in leagues:
        print(f"\n===== {lg} =====")
        W = {}  # (g, k) -> record
        for g, ids in by_game.items():
            if g[0] != lg:
                continue
            G = games[g]
            props = [i for i in ids if kind[i][0] == "prop"]
            for k in range(len(snaps) - 1):
                (t0, b0), (t1, b1) = snaps[k], snaps[k + 1]
                if t1 - t0 > MAXGAP or t1 > G["start"] - PRE:
                    continue
                lines = window_lines(b0, b1, ids, kind, G)
                pr = [(i, mid(b1[i]) - mid(b0[i])) for i in props
                      if i in b0 and i in b1 and usable(b0[i]) and usable(b1[i])]
                d = {n: v[1] - v[0] for n, v in lines.items()}
                jump = [n for n, x in d.items() if abs(x) >= (ml_j if n == "ml" else line_j)]
                lost = sum(1 for i in props if i in b0 and usable(b0[i]) and not (i in b1 and usable(b1[i])))
                W[(g, k)] = {"t1": t1, "h": (G["start"] - t1) / 3600, "lines": lines, "d": d, "jump": jump,
                             "props": pr, "b1": b1, "lost": lost}
        gwith = {g for (g, k), r in W.items() if r["props"]}
        first = {}
        for (g, k), r in sorted(W.items(), key=lambda x: x[0][1]):
            if r["props"] and g not in first:
                first[g] = r["h"]
        print("first window with usable props, hours to start:",
              {g[1]: round(h, 1) for g, h in sorted(first.items(), key=lambda x: x[0][1])})
        print(f"games with >=1 valid pre-game window: {len({g for g, k in W})}; with measurable props: {len(gwith)}")
        print(f"valid windows: {len(W)}; with ML measured: {sum('ml' in r['lines'] for r in W.values())}; "
              f"with props measured: {sum(bool(r['props']) for r in W.values())}")
        jumps = sorted(((g, k) for (g, k), r in W.items() if r["jump"]), key=lambda x: (x[1], x[0]))
        print(f"jump windows (all games): {len(jumps)}; in games with props measured in the jump window: "
              f"{sum(bool(W[j]['props']) for j in jumps)}")

        def team_dpts(r, G):
            dT, dM = r["d"].get("tot"), r["d"].get("spr")
            if dT is None and dM is None:
                return None
            dT, dM = dT or 0.0, dM or 0.0
            return {G["home"]: (dT + dM) / 2, G["away"]: (dT - dM) / 2}

        print("\njump list: game | t1 (unix) | h to start | moves | props usable / moved>=2c in k, k+1")
        for g, k in jumps:
            r = W[(g, k)]
            nx = W.get((g, k + 1))
            mv = lambda rr: (len(rr["props"]), sum(abs(x) >= MOVE for _, x in rr["props"])) if rr else None
            desc = ", ".join((f"{n} {r['lines'][n][0]:.3f}->{r['lines'][n][1]:.3f}" if n == "ml" else
                              f"{n} {r['lines'][n][0]:.1f}->{r['lines'][n][1]:.1f}") for n in r["jump"])
            print(f"  {g[1]} | {r['t1']:.0f} | {r['h']:.1f} | {desc} | k {mv(r)} k+1 {mv(nx)}")

        # baseline: no jump in k-2..k+1
        def quiet(g, k):
            return all(not W.get((g, j), {}).get("jump") for j in range(k - 2, k + 2)) and "ml" in W[(g, k)]["lines"]

        base = [W[(g, k)] for (g, k) in W if quiet(g, k) and W[(g, k)]["props"]]
        # same-hours baseline: windows within the h-to-start range of the prop-bearing jumps
        pj = [j for j in jumps if W[j]["props"]]

        def summ(rows):
            xs = [abs(x) for r in rows for _, x in r["props"]]
            if not xs:
                return "n=0"
            lost = sum(r["lost"] for r in rows)
            return (f"windows {len(rows):3d} rung-obs {len(xs):5d}  moved>=2c {sum(x >= MOVE for x in xs) / len(xs):6.1%}"
                    f"  median|d| {st.median(xs) * 100:4.2f}c  mean|d| {st.mean(xs) * 100:4.2f}c"
                    f"  lost/widened {lost / (len(xs) + lost):5.1%}")

        print("\nlag table (prop-bearing jump windows; offset relative to jump window k)")
        for off in (-1, 0, 1, 2):
            rows = [W[(g, k + off)] for g, k in pj if (g, k + off) in W and W[(g, k + off)]["props"]]
            print(f"  k{off:+d}: {summ(rows)}")
        print(f"  baseline (no jump k-2..k+1): {summ(base)}")
        if pj:
            lo, hi = min(W[j]["h"] for j in pj), max(W[j]["h"] for j in pj)
            print(f"  baseline restricted to {lo:.1f}-{hi:.1f} h to start: "
                  f"{summ([r for r in base if lo <= r['h'] <= hi])}")

        print("\nper-jump excess share moved>=2c over baseline (k, k+1, k+2):")
        bx = [abs(x) for r in base for _, x in r["props"]]
        bs = sum(x >= MOVE for x in bx) / len(bx) if bx else float("nan")
        same, later = 0.0, 0.0
        for g, k in pj:
            vals = []
            for off in (0, 1, 2):
                rr = W.get((g, k + off))
                if rr and rr["props"]:
                    sh = sum(abs(x) >= MOVE for _, x in rr["props"]) / len(rr["props"])
                    vals.append(f"{sh - bs:+.0%}({len(rr['props'])})")
                    if off == 0:
                        same += max(0.0, sh - bs) * len(rr["props"])
                    elif off == 1:
                        later += max(0.0, sh - bs) * len(rr["props"])
                else:
                    vals.append("  n/a")
            print(f"  {g[1]} k={k} jump={','.join(W[(g, k)]['jump'])}: " + "  ".join(vals))
        if same + later > 0:
            print(f"  excess moved-rungs (sum over jumps of max(0, share - base) x rungs): same window {same:.1f}, "
                  f"next window {later:.1f}; next-window fraction {later / (same + later):.0%}")

        print("\ndirection (jumps where total/spread moved; prop moves >=2c vs sign of jump d(team points)):")
        for off in (0, 1, 2):
            agree = tot = 0
            for g, k in pj:
                tp = team_dpts(W[(g, k)], games[g])
                rr = W.get((g, k + off))
                if not tp or not rr or not any(n in ("tot", "spr") for n in W[(g, k)]["jump"]):
                    continue
                for i, x in rr["props"]:
                    dt_ = tp[kind[i][2]]
                    if abs(x) >= MOVE and abs(dt_) >= 0.25:
                        tot += 1
                        agree += (x > 0) == (dt_ > 0)
            print(f"  k{off:+d}: consistent {agree}/{tot}" + (f" = {agree / tot:.0%}" if tot else ""))

        print("\nstale-rung candidates (hindsight upper bound; mid at end of k+1 or k+2 through t1 price by >=3c net):")

        def stale(g, k):
            r = W[(g, k)]
            n = c = 0
            ex = []
            for i, x in r["props"]:
                if abs(x) >= 0.01:
                    continue
                n += 1
                yb, ya, _, mult = r["b1"][i]
                hit = None
                for off in (1, 2):
                    rr = W.get((g, k + off))
                    if not rr or i not in rr["b1"] or not usable(rr["b1"][i]):
                        continue
                    m2 = mid(rr["b1"][i])
                    if m2 - ya - fee(ya, mult) >= STALE:
                        hit = ("YES", ya, m2, off)
                    elif yb - m2 - fee(1 - yb, mult) >= STALE:
                        hit = ("NO", 1 - yb, m2, off)
                    if hit:
                        break
                if hit:
                    c += 1
                    ex.append((i, hit))
            return n, c, ex

        for label, keys in (("jump", pj), ("baseline", [(g, k) for (g, k) in W if quiet(g, k) and W[(g, k)]["props"]])):
            N = C = 0
            exs = []
            for g, k in keys:
                n, c, ex = stale(g, k)
                N += n
                C += c
                exs += ex
            print(f"  {label}: unmoved rungs {N}, through-later-mid >=3c net {C}" + (f" ({C / N:.2%})" if N else ""))
            for i, h in exs[: (8 if a.verbose else 3)]:
                print(f"     {i.split(':')[-1]} take {h[0]} @{h[1]:.2f} later mid {h[2]:.3f} (k+{h[3]})")


if __name__ == "__main__":
    main()
