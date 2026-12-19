"""Do cheap-side TAKERS lose on P1's subjects? Taker-side calibration of ledger trade prints vs settlement (read-only).

Method after P3's crypto study (pods/P3/research/taker_longshot.py, research/notes/crypto-taker-longshot.md),
generalised to any series: a maker NO bot on longshots is filled only by takers who buy the cheap YES, so the right
FLB test is "do takers who pay <= 20c win less often than they pay?", not the unconditional snapshot calibration.
Prints: data/episodes/*/steps.jsonl.gz, deduplicated on (ticker, ts, yp, n, side). Outcomes: episodes
settlement.json, then data/meta/settled.json, then --outcomes CSV (ticker,yes|no from the connector's public
get_market). Each print is scored against its own market's result (no look-ahead). Inference is clustered by EVENT
(all legs of one game / one ladder share one outcome path).

Usage: python3 pods/P1/audits/taker_flb.py [--groups] [--outcomes pods/P1/audits/taker_flb_outcomes.csv]
"""
import argparse, collections, glob, gzip, json, math, os, time

NOW = time.time()

GROUPS = {  # P1 subject groups (series prefixes)
    "NCAAMB game": ("KXNCAAMBGAME",), "NCAAWB game": ("KXNCAAWBGAME",), "NBA game": ("KXNBAGAME",),
    "NFL game": ("KXNFLGAME",), "NCAAF game": ("KXNCAAFGAME",), "NHL game": ("KXNHLGAME",),
    "tennis match": ("KXITFMATCH", "KXITFWMATCH", "KXATPCHALLENGERMATCH", "KXATPMATCH", "KXWTAMATCH"),
    "esports": ("KXCS2MAP", "KXCS2GAME", "KXVALORANTGAME", "KXLOLGAME", "KXDOTA2GAME"),
    "intl hoops": ("KXFIBAECUPGAME", "KXFIBACHAMPGAME", "KXEUROLEAGUEGAME"),
    "weather": ("KXHIGH", "KXLOWT", "KXRAIN"), "mentions": ("KXEARNINGSMENTION", "KXMENTION"),
    "macro": ("KXCPI", "KXJOBLESS", "KXPAYROLL", "KXU3", "KXGDP", "KXFED", "KXECON"),
    "game totals": ("KXNCAAMBTOTAL", "KXNCAAWBTOTAL", "KXNBATOTAL"),
    "crypto/index (ref)": ("KXBTC", "KXETH", "KXINX", "KXNASDAQ100", "KXGOLD", "KXBRENT"),
}


def group_of(ser):
    for g, pfx in GROUPS.items():
        if any(ser.startswith(p) for p in pfx):
            return g
    return "other"


def load(extra):
    outcome, close, prints = {}, {}, {}
    global EXP
    EXP = {}
    if os.path.exists("data/meta/settled.json"):
        for k, v in json.load(open("data/meta/settled.json")).items():
            if v and v[0] in (0.0, 1.0):
                outcome[k[2:] if k.startswith("K:") else k] = float(v[0])
    if extra and os.path.exists(extra):
        for line in open(extra):
            p = line.strip().split(",")
            if len(p) == 2 and p[1] in ("yes", "no"):
                outcome.setdefault(p[0], 1.0 if p[1] == "yes" else 0.0)
    for d in sorted(glob.glob("data/episodes/*/")):
        if os.path.exists(d + "settlement.json"):
            for k, v in json.load(open(d + "settlement.json")).items():
                if v is not None:
                    outcome[k] = float(v)           # ledger first
        if os.path.exists(d + "metadata.json"):
            for k, v in json.load(open(d + "metadata.json")).get("markets", {}).items():
                if v.get("close"):
                    close[k] = v["close"]
                if v.get("exp"):
                    EXP[k] = v["exp"]
        if os.path.exists(d + "steps.jsonl.gz"):
            with gzip.open(d + "steps.jsonl.gz", "rt") as f:
                for line in f:
                    for t in json.loads(line).get("trades", []):
                        prints[(t["t"], t["ts"], t["yp"], t["n"], t["side"])] = t
    return outcome, close, list(prints.values())


def clustered(rows):
    w = sum(r[1] for r in rows)
    mu = sum(r[1] * r[2] for r in rows) / w
    by = collections.defaultdict(float)
    for s, wt, v in rows:
        by[s] += wt * (v - mu)
    g = len(by)
    var = sum(x * x for x in by.values()) / (w * w) * (g / (g - 1)) if g > 1 else float("nan")
    return mu, math.sqrt(var) if var == var else float("nan"), g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outcomes", default="pods/P1/audits/taker_flb_outcomes.csv")
    ap.add_argument("--missing", action="store_true", help="list closed cheap-print tickers with no outcome")
    a = ap.parse_args()
    outcome, close, prints = load(a.outcomes)
    rows, miss = [], collections.Counter()
    for t in prints:
        ser = t["t"].split("-")[0]
        o = outcome.get(t["t"])
        paid_yes = t["yp"] if t["side"] == "yes" else 1 - t["yp"]
        if o is None:
            if (paid_yes <= 0.20 or paid_yes >= 0.80) and group_of(ser) != "crypto/index (ref)" \
                    and close.get(t["t"], 9e18) < NOW:
                miss[t["t"]] += t["n"]
            continue
        paid, win = (t["yp"], o) if t["side"] == "yes" else (1 - t["yp"], 1 - o)
        ev = t["t"].rsplit("-", 1)[0]
        tau = (close[t["t"]] - t["ts"]) / 3600 if t["t"] in close else None
        # hours before the TIP for games: exp = tip + 3 h for NBA/NCAA (pods/P1/audits/2026-12-09-game-timing.md);
        # close on game series is the 48 h postponement close, so tau-to-close mixes live in-game prints in.
        pre = (EXP[t["t"]] - 3 * 3600 - t["ts"]) / 3600 if t["t"] in EXP else None
        rows.append(dict(ev=ev, g=group_of(ser), side=t["side"], paid=paid, win=win, n=t["n"], tau=tau, pre=pre,
                         ym=t["yp"] if t["side"] == "yes" else None))
    print(f"prints with outcome {len(rows)} of {len(prints)}; closed cheap-side tickers w/o outcome (fetch with get_market, --missing): {len(miss)} tickers")
    if a.missing:
        for k, n in miss.most_common():
            print("MISSING", k, round(n))
        return

    def rep(label, sel):
        if len(sel) < 2:
            print(f"  {label:30s} n={len(sel)}"); return
        c = clustered([(r["ev"], r["n"], r["win"] - r["paid"]) for r in sel])
        k = clustered([(r["ev"], 1.0, r["win"] - r["paid"]) for r in sel])
        L = sum(r["n"] for r in sel)
        print(f"  {label:30s} prints {len(sel):5d} lots {L:8.0f} events {c[2]:4d} paid {sum(r['n']*r['paid'] for r in sel)/L*100:5.1f}c "
              f"won {sum(r['n']*r['win'] for r in sel)/L*100:5.1f}%  lot {c[0]*100:+6.2f}c (t {c[0]/c[1] if c[1] else float('nan'):+5.2f})"
              f"  print {k[0]*100:+6.2f}c (t {k[0]/k[1] if k[1] else float('nan'):+5.2f})")

    print("\ntaker edge = won - paid; negative = cheap-side takers lose = a maker selling to them earns it (before fees/marks)")
    print("\n[cheap side, paid <= 20c] by subject group")
    for g in list(GROUPS) + ["other"]:
        rep(g, [r for r in rows if r["g"] == g and r["paid"] <= 0.20])
    print("\n[P1 subjects ex crypto/index] by price paid")
    p1 = [r for r in rows if r["g"] != "crypto/index (ref)"]
    for lo, hi in [(0, .05), (.05, .10), (.10, .20), (.20, .50), (.50, .80), (.80, .90), (.90, .95), (.95, 1)]:
        rep(f"paid {lo:.2f}-{hi:.2f}", [r for r in p1 if lo < r["paid"] <= hi])
    print("\n[P1 subjects ex crypto/index, paid <= 20c] by taker side and hours to close")
    for s in ("yes", "no"):
        rep(f"taker bought {s.upper()}", [r for r in p1 if r["paid"] <= .2 and r["side"] == s])
    for lo, hi in [(0, 1), (1, 3), (3, 12), (12, 48), (48, 1e9)]:
        rep(f"tau {lo}-{hi} h", [r for r in p1 if r["paid"] <= .2 and r["tau"] is not None and lo <= r["tau"] < hi])
    print("\n[sports games pooled, paid 6-25c = P1-02/P1-07 band]")
    sp = [r for r in rows if r["g"].endswith("game")]
    rep("6-25c all tau", [r for r in sp if .06 <= r["paid"] <= .25])
    rep("6-25c tau >= 1h (to close)", [r for r in sp if .06 <= r["paid"] <= .25 and r["tau"] and r["tau"] >= 1])
    print("  -- split at tip (tip = exp - 3 h; NBA/NCAA verified, NHL/NFL approximate) --")
    rep("6-25c PRE-GAME (ts < tip)", [r for r in sp if .06 <= r["paid"] <= .25 and r["pre"] is not None and r["pre"] > 0])
    rep("6-25c pre-game, 1-26 h out", [r for r in sp if .06 <= r["paid"] <= .25 and r["pre"] is not None and 1 <= r["pre"] <= 26])
    rep("6-25c IN-GAME (ts >= tip)", [r for r in sp if .06 <= r["paid"] <= .25 and r["pre"] is not None and r["pre"] <= 0])
    rep("6-25c no exp known", [r for r in sp if .06 <= r["paid"] <= .25 and r["pre"] is None])
    print("  -- pre-game by league --")
    for g in sorted({r["g"] for r in sp}):
        rep(f"pre {g}", [r for r in sp if r["g"] == g and .06 <= r["paid"] <= .25 and r["pre"] is not None and r["pre"] > 0])
    print("  -- whole-price-range pre-game calibration (sports games; paid by taker) --")
    for lo, hi in [(0, .06), (.06, .25), (.25, .50), (.50, .75), (.75, .94), (.94, 1)]:
        rep(f"pre paid {lo:.2f}-{hi:.2f}", [r for r in sp if lo < r["paid"] <= hi and r["pre"] is not None and r["pre"] > 0])


if __name__ == "__main__":
    main()
