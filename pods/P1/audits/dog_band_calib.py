"""Are cheap underdog moneyline legs overpriced on Kalshi? Ledger-only calibration for P1-02 / P1-07 (read-only).

Scope: KXNCAAMBGAME, KXNCAAWBGAME (P1-07) and KXNBAGAME, KXNFLGAME (P1-02). Band 6-25c, from PARAMS lo/hi
(0.06/0.25 on the dog's YES ask) in strategies/p1_tail/p1_dog_ml_no*.py. Tip as the bots' start_of():
tip = exp - glen (glen 3 h NBA/NCAA, 4 h NFL), and if close - exp >= 24 h, tip = min(tip, close - 48 h).
The bots' quoting window is 45 min to 26 h before tip (pull_min, max_lead_h).

A. Prints: taker BUYS of YES (trade side == "yes") at 6c <= yp <= 25c in data/episodes/*/steps.jsonl.gz,
   deduplicated on (ticker, ts, yp, n, side). In a tie-free two-leg game, a 6-25c YES leg is the underdog.
   Split by timing vs tip: in-window (0.75-26 h), any pre-tip, in-game.
B. Print-free: every game seen in the snapshot frames (data/snaps/* plus --extra-snaps, e.g. frames recovered from
   the data branch history). Frame = the pre-tip frame whose lead is nearest 2 h. Dog = the leg with the lower YES
   mid; kept if 6c <= dog mid <= 25c. Win rate vs mid and vs ask (the ask is the price a P1 maker NO is filled at).

Outcomes: episodes settlement.json, then data/meta/settled.json, then the CSVs (ticker,yes|no from the connector's
public get_market `result`). Basketball only: one leg's result implies its sibling's (two legs, no tie).
Excess = won - price (negative = YES buyers overpay = a maker NO earns it). Taker fee = 0.07 p(1-p) per contract
(unrounded; engine/fees.py). Inference: SE clustered by game (event ticker); one game = one cluster.

Usage: python3 pods/P1/audits/dog_band_calib.py [--extra-snaps DIR] [--missing]
"""
import argparse, collections, glob, gzip, json, math, os, time

GROUPS = {"KXNCAAMBGAME": ("NCAAMB", 3.0), "KXNCAAWBGAME": ("NCAAWB", 3.0),
          "KXNBAGAME": ("NBA", 3.0), "KXNFLGAME": ("NFL", 4.0)}
LO, HI, PULL_H, LEAD_H, FLB_M = 0.06, 0.25, 0.75, 26.0, 0.10
CSVS = ["pods/P1/audits/taker_flb_outcomes.csv", "pods/P1/audits/dog_band_outcomes.csv"]


def tip_of(ser, exp, close):
    if ser not in GROUPS or not exp:
        return None
    s = exp - GROUPS[ser][1] * 3600
    if close and close - exp >= 86400:
        s = min(s, close - 48 * 3600)
    return s


def tfee(p):
    return 0.07 * p * (1 - p)


def load_outcomes():
    out = {}
    if os.path.exists("data/meta/settled.json"):
        for k, v in json.load(open("data/meta/settled.json")).items():
            if v and v[0] in (0.0, 1.0):
                out[k[2:] if k.startswith("K:") else k] = float(v[0])
    for c in CSVS:
        if os.path.exists(c):
            for line in open(c):
                p = line.strip().split(",")
                if len(p) == 2 and p[1] in ("yes", "no"):
                    out.setdefault(p[0], 1.0 if p[1] == "yes" else 0.0)
    for d in sorted(glob.glob("data/episodes/*/settlement.json")):
        for k, v in json.load(open(d)).items():
            if v is not None:
                out[k] = float(v)                      # ledger wins
    return out


def infer_siblings(out, legs_by_event):
    """Two-leg basketball game: the sibling of a settled leg settles the other way."""
    for ev, legs in legs_by_event.items():
        legs = sorted(legs)
        if len(legs) == 2 and not ev.startswith("KXNFLGAME"):
            a, b = legs
            if a in out and b not in out:
                out[b] = 1.0 - out[a]
            elif b in out and a not in out:
                out[a] = 1.0 - out[b]


def clustered(rows):
    """rows (cluster, weight, value): weighted mean and cluster-robust SE, n clusters."""
    w = sum(r[1] for r in rows)
    mu = sum(r[1] * r[2] for r in rows) / w
    by = collections.defaultdict(float)
    for s, wt, v in rows:
        by[s] += wt * (v - mu)
    g = len(by)
    se = math.sqrt(sum(x * x for x in by.values()) / (w * w) * g / (g - 1)) if g > 1 else float("nan")
    return mu, se, g


def report(label, rows, price_key="p"):
    """rows: dicts with ev, w, p (price), win."""
    if not rows:
        print(f"  {label:34s} n=0"); return None
    W = sum(r["w"] for r in rows)
    pm = sum(r["w"] * r[price_key] for r in rows) / W
    wr = sum(r["w"] * r["win"] for r in rows) / W
    fee = sum(r["w"] * tfee(r[price_key]) for r in rows) / W
    mu, se, g = clustered([(r["ev"], r["w"], r["win"] - r[price_key]) for r in rows])
    t = mu / se if se and se == se else float("nan")
    print(f"  {label:34s} n {len(rows):5d}  games {g:4d}  price {pm*100:5.1f}c  won {wr*100:5.1f}%  "
          f"excess {mu*100:+6.2f}c  fee {fee*100:4.2f}c  net {(mu-fee)*100:+6.2f}c  SE {se*100:5.2f}c  t {t:+5.2f}")
    return dict(n=len(rows), g=g, p=pm, won=wr, ex=mu, fee=fee, se=se)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--extra-snaps", default=None, help="dir holding <YYYY-MM-DD>/<HHMM>.json.gz frames")
    ap.add_argument("--missing", action="store_true", help="list played in-scope tickers with no outcome")
    a = ap.parse_args()
    now = time.time()
    out = load_outcomes()

    # ---------- market metadata (exp/close) and frames
    meta, legs_by_event = {}, collections.defaultdict(set)
    for d in sorted(glob.glob("data/episodes/*/metadata.json")):
        for k, v in json.load(open(d)).get("markets", {}).items():
            if v.get("series") in GROUPS:
                meta[k] = (v["series"], v.get("exp"), v.get("close"))
                legs_by_event[k.rsplit("-", 1)[0]].add(k)
    files = sorted(glob.glob("data/snaps/*/*.json.gz"))
    if a.extra_snaps:
        files += sorted(glob.glob(os.path.join(a.extra_snaps, "*", "*.json.gz")))
    frames = []                                       # (ts, {ticker: market}) restricted to scope
    for f in files:
        fr = json.load(gzip.open(f))
        sel = {}
        for m in fr["markets"]:
            if m.get("series") in GROUPS:
                t = m["id"][2:] if m["id"].startswith("K:") else m["id"]
                sel[t] = m
                meta.setdefault(t, (m["series"], m.get("exp"), m.get("close")))
                legs_by_event[t.rsplit("-", 1)[0]].add(t)
        frames.append((fr["ts"], sel))
    frames.sort(key=lambda x: x[0])
    infer_siblings(out, legs_by_event)
    print(f"frames {len(frames)} ({len(files)} files) from {time.strftime('%Y-%m-%d %H:%M', time.gmtime(frames[0][0]))} "
          f"to {time.strftime('%Y-%m-%d %H:%M', time.gmtime(frames[-1][0]))} UTC; in-scope game legs seen {len(meta)}")

    # ---------- A. prints
    prints = {}
    for d in sorted(glob.glob("data/episodes/*/steps.jsonl.gz")):
        with gzip.open(d, "rt") as f:
            for line in f:
                for t in json.loads(line).get("trades", []):
                    if t["t"].split("-")[0] in GROUPS:
                        prints[(t["t"], t["ts"], t["yp"], t["n"], t["side"])] = t
    rowsA, missA, nofit = [], collections.Counter(), 0
    for t in prints.values():
        if t["side"] != "yes" or not (LO - 1e-9 <= t["yp"] <= HI + 1e-9):
            continue
        ser = t["t"].split("-")[0]
        s, exp, close = meta.get(t["t"], (ser, None, None))
        tip = tip_of(ser, exp, close)
        if tip is None:
            nofit += 1; continue
        o = out.get(t["t"])
        if o is None:
            if tip + 4 * 3600 < now:
                missA[t["t"]] += t["n"]
            continue
        rowsA.append(dict(ev=t["t"].rsplit("-", 1)[0], g=GROUPS[ser][0], w=t["n"], p=t["yp"], win=o,
                          lead=(tip - t["ts"]) / 3600))

    # ---------- B. snapshot mids, one row per game
    games = collections.defaultdict(list)            # event -> [(ts, legs)]
    for ts, sel in frames:
        byev = collections.defaultdict(dict)
        for t, m in sel.items():
            byev[t.rsplit("-", 1)[0]][t] = m
        for ev, legs in byev.items():
            games[ev].append((ts, legs))
    rowsB, missB, played, nopre = [], {}, 0, 0
    for ev, obs in games.items():
        ser = ev.split("-")[0]
        any_leg = next(iter(obs[0][1].values()))
        tip = tip_of(ser, any_leg.get("exp"), any_leg.get("close"))
        if tip is None or tip + 4 * 3600 > now:
            continue                                  # not yet played (or no exp: fail closed, as the bots do)
        played += 1
        pre = [(ts, legs) for ts, legs in obs if ts < tip and len(legs) == 2
               and all(m.get("yb") is not None and m.get("ya") is not None for m in legs.values())]
        if not pre:
            nopre += 1; continue
        ts, legs = min(pre, key=lambda x: abs((tip - x[0]) / 3600 - 2.0))
        mids = {t: (m["yb"] + m["ya"]) / 2 for t, m in legs.items()}
        dog = min(mids, key=lambda t: (mids[t], t))
        if not (LO <= mids[dog] <= HI):
            continue
        m = legs[dog]
        o = out.get(dog)
        if o is None:
            missB[dog] = round(mids[dog], 3); continue
        ya = [x["ya"] for x in legs.values()]
        rowsB.append(dict(ev=ev, g=GROUPS[ser][0], w=1.0, p=mids[dog], ask=m["ya"], win=o, lead=(tip - ts) / 3600,
                          quot=(m["ya"] - m["yb"] <= 0.03 + 1e-9 and 0.98 <= sum(ya) <= 1.08 and LO <= m["ya"] <= HI)))

    if a.missing:
        print("# played, in scope, no outcome (A = band prints, B = snapshot dog legs)")
        for k in sorted(set(missA) | set(missB)):
            print("MISSING", k, "A" if k in missA else "", "B" if k in missB else "")
        return

    print(f"\noutcomes known: {len(out)} tickers (incl. sibling inference). Band {LO:.2f}-{HI:.2f}; "
          f"tip = min(exp - glen, close - 48 h); bots' window {PULL_H}-{LEAD_H} h before tip.")
    print("excess = won - price (YES buyer's view; negative = dog YES overpriced). fee = taker 0.07p(1-p). "
          "net = excess - fee. SE clustered by game.")
    print(f"\n[A] taker BUYS of dog YES at {LO*100:.0f}-{HI*100:.0f}c, contract-weighted. Played but no outcome: "
          f"{len(missA)} tickers ({sum(missA.values()):.0f} contracts); no exp: {nofit} prints")
    groups = ["NCAAMB", "NCAAWB", "NBA", "NFL"]
    for lab, f in [("in bots' window (0.75-26 h pre-tip)", lambda r: PULL_H <= r["lead"] <= LEAD_H),
                   ("any pre-tip (lead > 0)", lambda r: r["lead"] > 0),
                   ("in-game (ts >= tip)", lambda r: r["lead"] <= 0)]:
        print(f" -- {lab}")
        for g in groups:
            report(g, [r for r in rowsA if r["g"] == g and f(r)])
        report("pooled", [r for r in rowsA if f(r)])
        report("pooled, game-equal weights", _game_equal([r for r in rowsA if f(r)]))

    print(f"\n[B] snapshot dog leg (mid in band) at the pre-tip frame nearest 2 h before tip; one row per game.")
    print(f"    played games in frames {played}; with no two-sided pre-tip frame {nopre}; in band but no outcome {len(missB)}")
    leads = sorted(r["lead"] for r in rowsB)
    if leads:
        print(f"    lead of chosen frame (h): min {leads[0]:.2f}  median {leads[len(leads)//2]:.2f}  max {leads[-1]:.2f}; "
              f"within 1-3 h: {sum(1 for x in leads if 1 <= x <= 3)} of {len(leads)}")
    res = {}
    for lab, key, f in [("vs MID, all band games", "p", lambda r: True),
                        ("vs MID, in bots' window", "p", lambda r: PULL_H <= r["lead"] <= LEAD_H),
                        ("vs ASK, quotable by bot rules", "ask", lambda r: r["quot"] and PULL_H <= r["lead"] <= LEAD_H)]:
        print(f" -- {lab}")
        for g in groups:
            report(g, [r for r in rowsB if r["g"] == g and f(r)], key)
        res[lab] = report("pooled", [r for r in rowsB if f(r)], key)

    # ---------- power: the edge P1-02/P1-07 assume
    print("\n[power] P1 assumes P(YES) = price x (1 - flb_m), i.e. excess = -flb_m x price; "
          "detect at 2 SE (one-sided t = -2) with one row per game:")
    for lab in ("vs MID, all band games", "vs ASK, quotable by bot rules"):
        r = res.get(lab)
        if not r or r["g"] < 3:
            continue
        need = -FLB_M * r["p"]
        sd_bin = math.sqrt(r["p"] * (1 - r["p"]))
        n_bin = (2 * sd_bin / abs(need)) ** 2
        print(f"  {lab:32s} mean price {r['p']*100:.1f}c -> assumed excess {need*100:+.2f}c; now SE {r['se']*100:.2f}c on "
              f"{r['g']} games; games needed ~{n_bin:.0f} (binomial sd {sd_bin:.3f}); "
              f"95% CI now [{(r['ex']-1.96*r['se'])*100:+.1f}c, {(r['ex']+1.96*r['se'])*100:+.1f}c]")


def _game_equal(rows):
    """Each game weight 1 split over its prints by contracts (so a few huge games do not dominate)."""
    tot = collections.defaultdict(float)
    for r in rows:
        tot[r["ev"]] += r["w"]
    return [dict(r, w=r["w"] / tot[r["ev"]]) for r in rows]


if __name__ == "__main__":
    main()
