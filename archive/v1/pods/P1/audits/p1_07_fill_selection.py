#!/usr/bin/env python3
"""Is the dog-ML-NO fill set adversely selected vs the games the bot quoted? (read-only, stdlib only)
Researcher for PM P1, 2026-12-11. Bots: P1-07 (NCAAMB/NCAAWB, p1_dog_ml_no_m1.py) and P1-02 (NBA/NFL, p1_dog_ml_no.py).

Quote universe: every resting order of the bot in every data-branch commit of accounts/<bot>.json (one commit per
engine tick), read from a bare history repo (--dh) with `git log --raw` + `git cat-file --batch`. Nothing under data/
is written. A game = the game code of the order's event; the quoted leg is the dog (the bot only ever quotes the dog).
  first_quote_ts  = the earliest placement ts (o['ts'] at an order id's first sighting) of any order on the game
  limit/fair/qty  = of that first order (all limits seen are listed too); at_mid = the bot's own mem.at mid at post
  filled          = a buy in data/fills/*.jsonl for that bot and instrument (first fill ts, qty sum, vwap px, fair)
  tip             = dog_band_calib.tip_of (== the bots' start_of: exp - 3 h (4 h NFL), min close - 48 h if close-exp>=24h)
Outcome of the dog leg (YES=1): data/meta/settled.json > data/episodes/*/settlement.json > dog_band_outcomes.csv >
p1_07_fill_selection_outcomes.csv (public get_market `result`, fetched this shift for tickers still missing).
Price path: snapshot frames data/snaps/*/*.json.gz (markout.load_snaps; dog YES mid = (yb+ya)/2):
  mid_first = latest frame at/before first quote (<=45 min old; else the first frame after, <=45 min)
  mid_fill  = latest frame at/before the fill;  mid_last = latest two-sided frame before tip
  moves: filled  first->fill and fill->last;  unfilled  first->last.  Plus the tick-level ask path from the ledger:
  the bot re-quotes at L = 1 - dog YES ask every tick, so (L_first - L_filled_order) is the ask's rise in ticks.
Fill mechanics: prints in data/episodes/*/steps.jsonl.gz (the recorder keeps every print of resting markets) on the
dog leg with ts in (placement of the filled order, fill ts], taker side 'yes', yp >= 1 - L: 'at' = yp == 1-L (queue
at our level consumed), 'through' = yp > 1-L (the real ask had moved above our paper level).
Stats: game = unit. Fisher exact (two-sided) filled vs unfilled dog-YES; exact Poisson-binomial tail of the dog-YES
count vs the quote-implied probabilities (1 - L); MDE at alpha .05 two-sided / power .80 (normal approx).

Usage: python3 pods/P1/audits/p1_07_fill_selection.py --dh <bare data-history repo> [--bot P1-07 --bot P1-02]
        [--csv pods/P1/audits/p1_07_fill_selection_quotes.csv] [--missing]
"""
import argparse, collections, csv, datetime, glob, gzip, json, math, os, subprocess, sys
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from markout import load_snaps, ymid            # noqa: E402  (reused, unchanged)
from dog_band_calib import tip_of               # noqa: E402  (reused, unchanged)

ND = NormalDist()
Z975, Z80 = ND.inv_cdf(0.975), ND.inv_cdf(0.80)
TOL = 2700
OUT_CSVS = [("dog_band_outcomes.csv", "dog_band_csv"), ("p1_07_fill_selection_outcomes.csv", "get_market")]


def iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%m-%d %H:%M") if t else "-"


def history(dh, bot):
    """[(commit_ts, account dict)] for every data-branch commit that changed accounts/<bot>.json."""
    log = subprocess.run(["git", "-C", dh, "log", "--reverse", "--raw", "--no-abbrev", "--format=C %H %ct", "data",
                          "--", "accounts/%s.json" % bot], capture_output=True, text=True, check=True).stdout
    seq, ct = [], None
    for line in log.splitlines():
        if line.startswith("C "):
            ct = int(line.split()[2])
        elif line.startswith(":"):
            new = line.split()[3]
            if set(new) != {"0"}:
                seq.append((ct, new))
    p = subprocess.Popen(["git", "-C", dh, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    out = []
    for ct, oid in seq:
        p.stdin.write((oid + "\n").encode())
        p.stdin.flush()
        hdr = p.stdout.readline().split()
        n = int(hdr[2])
        out.append((ct, json.loads(p.stdout.read(n))))
        p.stdout.read(1)
    p.stdin.close()
    p.wait()
    return out


def load_outcomes(root):
    out = {}
    sj = os.path.join(root, "data/meta/settled.json")
    if os.path.exists(sj):
        for k, v in json.load(open(sj)).items():
            if v and v[0] in (0.0, 1.0):
                out.setdefault(k[2:] if k.startswith("K:") else k, (float(v[0]), "settled.json"))
    for f in sorted(glob.glob(os.path.join(root, "data/episodes/*/settlement.json"))):
        for k, v in json.load(open(f)).items():
            if v in (0.0, 1.0):
                out.setdefault(k, (float(v), "episodes"))
    for name, src in OUT_CSVS:
        f = os.path.join(HERE, name)
        if os.path.exists(f):
            for line in open(f):
                p = line.strip().split(",")
                if len(p) == 2 and p[1] in ("yes", "no"):
                    out.setdefault(p[0], (1.0 if p[1] == "yes" else 0.0, src))
    return out


def conflicts(root):
    """Tickers whose sources disagree (sanity check)."""
    seen = collections.defaultdict(set)
    sj = os.path.join(root, "data/meta/settled.json")
    for k, v in json.load(open(sj)).items():
        if v and v[0] in (0.0, 1.0):
            seen[k[2:]].add(float(v[0]))
    for f in glob.glob(os.path.join(root, "data/episodes/*/settlement.json")):
        for k, v in json.load(open(f)).items():
            if v in (0.0, 1.0):
                seen[k].add(float(v))
    for name, _ in OUT_CSVS:
        f = os.path.join(HERE, name)
        if os.path.exists(f):
            for line in open(f):
                p = line.strip().split(",")
                if len(p) == 2 and p[1] in ("yes", "no"):
                    seen[p[0]].add(1.0 if p[1] == "yes" else 0.0)
    return sorted(k for k, v in seen.items() if len(v) > 1)


def load_prints(root, tickers):
    pr, seen = collections.defaultdict(list), set()
    for f in sorted(glob.glob(os.path.join(root, "data/episodes/*/steps.jsonl.gz"))):
        for line in gzip.open(f, "rt"):
            for t in json.loads(line).get("trades") or []:
                if t["t"] in tickers:
                    k = (t["t"], t["ts"], t["yp"], t["n"], t["side"])
                    if k not in seen:
                        seen.add(k)
                        pr[t["t"]].append(t)
    for v in pr.values():
        v.sort(key=lambda t: t["ts"])
    return pr


def fisher_two_sided(a, b, c, d):
    """2x2 [[a,b],[c,d]]: P of tables at least as extreme (prob <= observed), margins fixed."""
    r1, c1, n = a + b, a + c, a + b + c + d
    def h(x):
        return math.comb(c1, x) * math.comb(n - c1, r1 - x) / math.comb(n, r1)
    p0 = h(a)
    return min(1.0, sum(h(x) for x in range(max(0, r1 + c1 - n), min(r1, c1) + 1) if h(x) <= p0 * (1 + 1e-9)))


def pbinom_dist(ps):
    d = [1.0]
    for p in ps:
        nd = [0.0] * (len(d) + 1)
        for k, v in enumerate(d):
            nd[k] += v * (1 - p)
            nd[k + 1] += v * p
        d = nd
    return d


def tails(k, ps):
    d = pbinom_dist(ps)
    return sum(d[k:]), sum(d[:k + 1])          # P(X >= k), P(X <= k)


def frame_at(rows, t, before=True):
    """latest frame at/before t within TOL (two-sided), else the first after t within TOL."""
    b = [(ts, m) for ts, m in rows if ts <= t and t - ts <= TOL and ymid(m) is not None]
    if b:
        return b[-1]
    if not before:
        return None
    a = [(ts, m) for ts, m in rows if ts > t and ts - t <= TOL and ymid(m) is not None]
    return a[0] if a else None


def build(bot, root, dh):
    hist = history(dh, bot)
    games, order_seen = {}, {}
    frz_first = {}
    for ct, a in hist:
        at = (a.get("mem") or {}).get("at") or {}
        for g in (a.get("mem") or {}).get("frz") or []:
            frz_first.setdefault(g, ct)
        for o in a.get("orders") or []:
            if o.get("side") != "buy":
                continue
            inst = o["inst"]
            g = inst.split("-")[1]
            if o["id"] not in order_seen:
                order_seen[o["id"]] = dict(ts=o["ts"], limit=o["limit"], qty=o["qty"], fair=o.get("fair"),
                                           q_ahead=o.get("q_ahead"), inst=inst)
            order_seen[o["id"]]["last_ct"] = ct
            order_seen[o["id"]]["q_ahead_last"] = o.get("q_ahead")
            G = games.setdefault(g, dict(game=g, inst=inst, ticker=inst[2:-2], series=inst[2:].split("-")[0],
                                         ids=[], limits=set(), first_ct=ct, last_ct=ct, at_mid=None, n_commits=0,
                                         sight=[]))
            G["sight"].append((ct, o["limit"]))
            if o["id"] not in G["ids"]:
                G["ids"].append(o["id"])
            G["limits"].add(o["limit"])
            G["last_ct"] = ct
            G["n_commits"] += 1
            if G["at_mid"] is None and inst[:-2] in at:
                G["at_mid"] = at[inst[:-2]]
    for G in games.values():
        first = min((order_seen[i] for i in G["ids"]), key=lambda o: o["ts"])
        G.update(first_ts=first["ts"], limit=first["limit"], fair=first["fair"], qty=first["qty"],
                 frozen=G["game"] in frz_first, frz_ts=frz_first.get(G["game"]), n_orders=len(G["ids"]))
    # fills
    fills = collections.defaultdict(list)
    for f in sorted(glob.glob(os.path.join(root, "data/fills/*.jsonl"))):
        for line in open(f):
            d = json.loads(line)
            if d.get("bot") == bot and d.get("side") == "buy":
                fills[d["inst"]].append(d)
    for G in games.values():
        fl = sorted(fills.pop(G["inst"], []), key=lambda d: d["ts"])
        G["filled"] = bool(fl)
        if fl:
            q = sum(d["qty"] for d in fl)
            G.update(fill_ts=fl[0]["ts"], fill_qty=q, fill_px=sum(d["qty"] * d["px"] for d in fl) / q,
                     fill_fair=fl[0].get("fair"), n_fills=len(fl), maker=all(d.get("maker") for d in fl))
            # the order that filled: resting at its last sighting before the fill, same inst
            cand = [(i, order_seen[i]) for i in G["ids"] if order_seen[i]["ts"] <= fl[0]["ts"]]
            i, o = max(cand, key=lambda x: x[1]["ts"])
            G.update(fill_oid=i, fill_order_ts=o["ts"], fill_limit=o["limit"], fill_q_ahead0=o["q_ahead"],
                     fill_q_ahead_last=o.get("q_ahead_last"))
    orphan = {k: v for k, v in fills.items()}
    return games, orphan, len(hist), (hist[0][0], hist[-1][0]) if hist else (None, None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.normpath(os.path.join(HERE, "../../..")))
    ap.add_argument("--dh", required=True, help="bare repo with the data branch history (read-only)")
    ap.add_argument("--bot", action="append")
    ap.add_argument("--csv")
    ap.add_argument("--missing", action="store_true")
    args = ap.parse_args()
    bots = args.bot or ["P1-07", "P1-02"]
    root = args.root
    outc = load_outcomes(root)
    stamps_all = []
    rows_csv = []
    for bot in bots:
        games, orphan, ncommit, span = build(bot, root, args.dh)
        events = {"K:" + G["ticker"].rsplit("-", 1)[0] for G in games.values()}
        snaps, stamps, bad = load_snaps(root, events)
        stamps_all = stamps
        now = stamps[-1]
        meta = {}
        for f in sorted(glob.glob(os.path.join(root, "data/episodes/*/metadata.json"))):
            for k, v in (json.load(open(f)).get("markets") or {}).items():
                meta.setdefault(k, v)
        prints = load_prints(root, {G["ticker"] for G in games.values()})
        print("=" * 100)
        print("BOT %s: %d commits of accounts/%s.json (%s .. %s UTC); %d snapshot frames (%d bad), last frame %s"
              % (bot, ncommit, bot, iso(span[0]), iso(span[1]), len(stamps), bad, iso(now)))
        print("  quoted games %d, filled %d; fills on instruments never seen resting: %d %s"
              % (len(games), sum(G["filled"] for G in games.values()), len(orphan), sorted(orphan)))
        for G in sorted(games.values(), key=lambda G: G["first_ts"]):
            mid = "K:" + G["ticker"]
            rows = snaps.get(mid, [])
            mk = rows[-1][1] if rows else (meta.get(G["ticker"]) or {})
            G["tip"] = tip_of(G["series"], mk.get("exp"), mk.get("close"))
            o = outc.get(G["ticker"])
            G["outcome"], G["src"] = (o if o else (None, ""))
            G["played"] = G["tip"] is not None and G["tip"] < now
            f1 = frame_at(rows, G["first_ts"])
            G["mid_first"] = ymid(f1[1]) if f1 else None
            G["f1_age"] = (G["first_ts"] - f1[0]) / 60 if f1 else None
            pre = [(ts, m) for ts, m in rows if G["tip"] and ts < G["tip"] and ymid(m) is not None]
            fl = pre[-1] if pre else None
            G["mid_last"] = ymid(fl[1]) if fl else None
            G["fl_ts"] = fl[0] if fl else None
            G["mid_fill"] = G["move_pre"] = G["move_post"] = G["move_unf"] = None
            G["touch_c"] = None
            if G["filled"]:
                ff = frame_at(rows, G["fill_ts"], before=False)
                if ff:
                    G["mid_fill"] = ymid(ff[1])
                    G["ff_ts"] = ff[0]
                    G["touch_c"] = round((G["fill_limit"] - (1.0 - ff[1]["ya"])) * 100, 2)
                    G["ff_nb"] = 1.0 - ff[1]["ya"]
                if G["mid_first"] is not None and G["mid_fill"] is not None:
                    G["move_pre"] = G["mid_fill"] - G["mid_first"]
                if G["mid_fill"] is not None and G["mid_last"] is not None and fl and fl[0] >= G.get("ff_ts", 0):
                    G["move_post"] = G["mid_last"] - G["mid_fill"]
                G["ask_move_ticks"] = G["limit"] - G["fill_limit"]
                fa = next(((ts, m) for ts, m in rows if ts > G["fill_ts"] and ts - G["fill_ts"] <= TOL
                           and ymid(m) is not None), None)
                G["after_c"] = round((G["fill_limit"] - (1.0 - fa[1]["ya"])) * 100, 2) if fa else None
                pz = [p for p in prints.get(G["ticker"], []) if G["fill_order_ts"] < p["ts"] <= G["fill_ts"]]
                hit = [p for p in pz if p["side"] == "yes" and p["yp"] >= 1 - G["fill_limit"] - 1e-6]
                G["pr_n"] = len(pz)
                G["pr_at"] = sum(p["n"] for p in hit if abs(p["yp"] - (1 - G["fill_limit"])) < 1e-6)
                G["pr_thru"] = sum(p["n"] for p in hit if p["yp"] > 1 - G["fill_limit"] + 1e-6)
                G["pr_maxyp"] = max((p["yp"] for p in hit), default=None)
            else:
                G["ask_move_ticks"] = None
                if G["mid_first"] is not None and G["mid_last"] is not None:
                    G["move_unf"] = G["mid_last"] - G["mid_first"]
        # -------- per-game table
        print("\n  game                    ser  first_q      tip          lim   fair  qty  rest_h F  fill_ts      px   q  "
              "midF  mid@fill midLast  dYES src")
        for G in sorted(games.values(), key=lambda G: G["first_ts"]):
            rest_h = (G["last_ct"] - G["first_ts"]) / 3600
            print("  %-22s %-4s %s  %s  %.2f  %.3f %3d %6.1f  %s %s %s %3s  %s  %s  %s  %s %s" % (
                G["game"], G["series"][2:6], iso(G["first_ts"]), iso(G["tip"]), G["limit"], G["fair"], G["qty"], rest_h,
                "Y" if G["filled"] else ".", iso(G.get("fill_ts")) if G["filled"] else "     -      ",
                "%.2f" % G["fill_px"] if G["filled"] else "  - ", G.get("fill_qty", "-"),
                "%.3f" % G["mid_first"] if G["mid_first"] is not None else "  -  ",
                "%.3f" % G["mid_fill"] if G["mid_fill"] is not None else ("  -  " if G["filled"] else "     "),
                "%.3f" % G["mid_last"] if G["mid_last"] is not None else "  -  ",
                {1.0: "YES", 0.0: "no ", None: " ? "}[G["outcome"]], G["src"] or ("not played" if not G["played"] else "MISSING")))
        missing = sorted(G["ticker"] for G in games.values() if G["played"] and G["outcome"] is None)
        print("\n  played, no outcome yet: %d %s" % (len(missing), missing))
        print("  not yet played at the last frame (excluded): %d %s" % (
            sum(not G["played"] for G in games.values()), sorted(G["game"] for G in games.values() if not G["played"])))
        if args.missing:
            continue
        S = [G for G in games.values() if G["outcome"] is not None]
        print("  settled games used: %d (sources: %s)" % (len(S), dict(collections.Counter(G["src"] for G in S))))
        # -------- outcome by fill status
        print("\n  [2] OUTCOME BY FILL STATUS (settled games; implied = 1 - NO limit at first quote; mid = frame dog YES mid)")
        print("  group     games dogYES  rate   mean_fair mean_implied mean_midFirst mean_at_mid  excess(rate-impl)"
              "  P(X>=k) P(X<=k)")
        grp = {"filled": [G for G in S if G["filled"]], "unfilled": [G for G in S if not G["filled"]]}
        res = {}
        for name, L in list(grp.items()) + [("all", S)]:
            n = len(L)
            if not n:
                print("  %-9s %5d" % (name, 0))
                continue
            k = int(sum(G["outcome"] for G in L))
            ps = [1 - G["limit"] for G in L]
            mf = [G["mid_first"] for G in L if G["mid_first"] is not None]
            am = [G["at_mid"] for G in L if G["at_mid"] is not None]
            hi, lo = tails(k, ps)
            res[name] = (n, k, sum(ps) / n, ps)
            print("  %-9s %5d %5d  %5.3f   %6.3f     %6.3f      %6.3f (%d)   %6.3f (%d)     %+6.3f            %.3f   %.3f" % (
                name, n, k, k / n, sum(G["fair"] for G in L) / n, sum(ps) / n, sum(mf) / max(1, len(mf)), len(mf),
                sum(am) / max(1, len(am)), len(am), k / n - sum(ps) / n, hi, lo))
        U = grp["unfilled"]
        for lab, L in (("unfilled, frozen (dog mid +2c since post)", [G for G in U if G["frozen"]]),
                       ("unfilled, never frozen", [G for G in U if not G["frozen"]]),
                       ("filled, frozen after the fill", [G for G in S if G["filled"] and G["frozen"]]),
                       ("filled, never frozen", [G for G in S if G["filled"] and not G["frozen"]])):
            if L:
                k = int(sum(G["outcome"] for G in L))
                print("  %-42s games %2d dog YES %d (%.3f) vs mean implied %.3f" % (
                    lab, len(L), k, k / len(L), sum(1 - G["limit"] for G in L) / len(L)))
        F = grp["filled"]
        if F:
            k = int(sum(G["outcome"] for G in F))
            ps = [1 - G["fill_px"] for G in F]
            hi, lo = tails(k, ps)
            sd = math.sqrt(sum(p * (1 - p) for p in ps))
            print("  filled vs price PAID: n %d, dog YES %d vs expected %.2f (mean 1-px %.3f, mean fill fair %.3f); "
                  "z %+.2f; exact P(X>=k) %.3f, P(X<=k) %.3f" % (len(F), k, sum(ps), sum(ps) / len(F),
                                                                 sum(G["fill_fair"] for G in F) / len(F), (k - sum(ps)) / sd, hi, lo))
        if "filled" in res and "unfilled" in res:
            (n1, k1, p1, ps1), (n0, k0, p0, ps0) = res["filled"], res["unfilled"]
            fp = fisher_two_sided(k1, n1 - k1, k0, n0 - k0)
            d = (k1 / n1 - p1) - (k0 / n0 - p0)
            se = math.sqrt(sum(p * (1 - p) for p in ps1) / n1 ** 2 + sum(p * (1 - p) for p in ps0) / n0 ** 2)
            pb = (k1 + k0) / (n1 + n0) if 0 < k1 + k0 < n1 + n0 else (p1 * n1 + p0 * n0) / (n1 + n0)
            pbar = (p1 * n1 + p0 * n0) / (n1 + n0)
            print("  filled - unfilled dog-YES rate: %+.3f (Fisher exact two-sided p %.3f); difference of excess over implied: "
                  "%+.3f, SE %.3f under implied (z %+.2f)" % (k1 / n1 - k0 / n0, fp, d, se, d / se if se else float('nan')))
            print("  MDE (alpha .05 two-sided, power .80, p = mean implied %.3f): filled vs unfilled %.3f; "
                  "filled vs implied %.3f; with pooled rate %.3f: %.3f" % (
                      pbar, (Z975 + Z80) * math.sqrt(pbar * (1 - pbar) * (1 / n1 + 1 / n0)),
                      (Z975 + Z80) * math.sqrt(p1 * (1 - p1) / n1), pb,
                      (Z975 + Z80) * math.sqrt(pb * (1 - pb) * (1 / n1 + 1 / n0))))
        # -------- price path by fill status (all quoted games with frames, settled or not)
        print("\n  [3] DOG YES MID PATH (snapshot frames, cents; + = dog YES rose = NO fell)")
        def ms(v):
            v = [x for x in v if x is not None]
            if not v:
                return "  -  (0)"
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) if len(v) > 1 else float("nan")
            return "%+5.2f +-%4.2f (n %d; up %d, flat %d, down %d)" % (mu * 100, sd / math.sqrt(len(v)) * 100 if len(v) > 1
                                                                   else float("nan"), len(v), sum(x > 1e-9 for x in v),
                                                                   sum(abs(x) <= 1e-9 for x in v), sum(x < -1e-9 for x in v))
        allF = [G for G in games.values() if G["filled"]]
        allU = [G for G in games.values() if not G["filled"]]
        print("  filled   first quote -> fill frame : %s" % ms([G["move_pre"] for G in allF]))
        print("  filled   fill frame -> last pre-tip: %s" % ms([G["move_post"] for G in allF]))
        print("  unfilled first quote -> last pre-tip: %s" % ms([G["move_unf"] for G in allU]))
        print("  filled   first quote -> last pre-tip: %s" % ms([G["mid_last"] - G["mid_first"] for G in allF
                                                          if G["mid_last"] is not None and G["mid_first"] is not None]))
        print("  filled   ask rise, first quote -> filled order (ledger ticks, = L_first - L_fill): %s" %
              ms([G["ask_move_ticks"] for G in allF]))
        clv = [G["mid_last"] - (1 - G["fill_px"]) for G in allF if G["played"] and G["mid_last"] is not None]
        if len(clv) > 1:
            mu = sum(clv) / len(clv)
            sd = math.sqrt(sum((x - mu) ** 2 for x in clv) / (len(clv) - 1))
            print("  CLV (played filled games): dog YES mid at last pre-tip frame - (1 - fill px): mean %+.2fc, sd %.2fc, "
                  "SE %.2fc, t %+.2f, n %d (+ = dog closed above the price we sold it at = value lost)" % (
                      mu * 100, sd * 100, sd / math.sqrt(len(clv)) * 100, mu / (sd / math.sqrt(len(clv))) if sd else 0, len(clv)))
            for n_ in (25, 50):
                se_ = sd / math.sqrt(n_)
                print("    look at n %d: fires if mean CLV >= %+.2fc (t >= 1.96); power at true +1.0c %.2f, +1.5c %.2f, "
                      "+2.0c %.2f" % (n_, Z975 * se_ * 100, *[ND.cdf((d_ - Z975 * se_) / se_) for d_ in (0.01, 0.015, 0.02)]))
            for dlt in (0.01, 0.015, 0.02):
                print("    n for 80%% power to detect CLV +%.1fc (one-sided .025, sd %.2fc): %.0f" % (
                    dlt * 100, sd * 100, ((Z975 + Z80) * sd / dlt) ** 2))
        for lab, L in (("filled", allF), ("unfilled", allU)):
            v = [G["mid_first"] for G in L if G["mid_first"] is not None]
            print("  %-8s mean dog YES mid at first quote %.3f (n %d), first-frame age min %s" % (
                lab, sum(v) / max(1, len(v)), len(v), sorted(round(G["f1_age"]) for G in L if G["f1_age"] is not None)))
        # -------- fill mechanics
        print("\n  [4] FILL MECHANICS (per filled game)")
        print("  game                   L     q_ahead@post q_ahead@last post->fill  quote->fill_h fill->tip_h  frame_before: nb  L-nb(c)"
              "  prints(all) at-level thru  max_yp  ask_rise_ticks(c)")
        for G in sorted(allF, key=lambda G: G["fill_ts"]):
            print("  %-22s %.2f  %11.1f %9.1f %7.1f min  %8.2f     %8.2f      %s %s  %s %5s     %8.1f %6.1f  %s  %+.0f" % (
                G["game"], G["fill_limit"], G["fill_q_ahead0"] or 0.0, G["fill_q_ahead_last"] or 0.0, (G["fill_ts"] - G["fill_order_ts"]) / 60,
                (G["fill_ts"] - G["first_ts"]) / 3600, ((G["tip"] or 0) - G["fill_ts"]) / 3600,
                iso(G.get("ff_ts")), "%.2f" % G["ff_nb"] if G.get("ff_nb") is not None else " -  ",
                "%+5.1f" % G["touch_c"] if G["touch_c"] is not None else "  -  ", G["pr_n"], G["pr_at"], G["pr_thru"],
                "%.2f" % G["pr_maxyp"] if G["pr_maxyp"] is not None else " -  ", G["ask_move_ticks"] * 100)
                  + "   frame_after L-nb %s; frozen %s" % ("%+.1f" % G["after_c"] if G["after_c"] is not None else "-",
                                                         "after fill" if G["frz_ts"] and G["frz_ts"] > G["fill_ts"] else
                                                         ("BEFORE fill" if G["frz_ts"] else "no")))
        ac = [G["after_c"] for G in allF if G["after_c"] is not None]
        print("  first frame after fill (<=45 min): L == its NO bid %d, L above it (dog ask rose past our level) %d, "
              "L below it (dog ask fell) %d, no frame %d" % (sum(abs(x) < 0.5 for x in ac), sum(x >= 0.5 for x in ac),
                                                             sum(x <= -0.5 for x in ac), len(allF) - len(ac)))
        # baseline: any resting sighting -> was the dog ask above our level in the next frame (<=45 min later)?
        base = [0, 0]
        for G in games.values():
            rows = snaps.get("K:" + G["ticker"], [])
            for ts, m in rows:
                sg = [(ct, L) for ct, L in G["sight"] if ct <= ts and ts - ct <= 600]
                if not sg or ymid(m) is None:
                    continue
                L = sg[-1][1]
                nx = next(((t2, m2) for t2, m2 in rows if t2 > ts and t2 - ts <= TOL and ymid(m2) is not None), None)
                if nx is None or (G["filled"] and nx[0] > G["fill_ts"] >= ts):
                    continue
                base[0] += 1
                base[1] += (L - (1 - nx[1]["ya"])) >= 0.005
        print("  baseline (all resting game-frames, order seen <=10 min before the frame, fill intervals excluded): "
              "next frame has the dog ask above our level in %d of %d (%.2f)" % (base[1], base[0], base[1] / max(1, base[0])))
        if allF and base[0]:
            k10 = sum(x >= 0.5 for x in ac)
            pb_ = base[1] / base[0]
            pv = sum(math.comb(len(ac), j) * pb_ ** j * (1 - pb_) ** (len(ac) - j) for j in range(k10, len(ac) + 1))
            print("  fills vs baseline: %d/%d vs %.2f; exact binomial P(X >= %d) = %.4f" % (k10, len(ac), pb_, k10, pv))
        qz = [G for G in allF if (G["fill_q_ahead_last"] or 0) < 1]
        print("  queue ahead (engine q_ahead) at the last commit before the fill < 1 contract: %d of %d" % (len(qz), len(allF)))
        tc = [G["touch_c"] for G in allF if G["touch_c"] is not None]
        print("  frame before fill: at touch (L == 1-ya) %d, L above the frame's NO bid (ask had risen) %d, below %d, no frame %d"
              % (sum(abs(x) < 0.5 for x in tc), sum(x >= 0.5 for x in tc), sum(x <= -0.5 for x in tc), len(allF) - len(tc)))
        th = [G for G in allF if G["pr_thru"] > 0]
        at_only = [G for G in allF if G["pr_thru"] == 0 and G["pr_at"] > 0]
        nopr = [G for G in allF if G["pr_thru"] == 0 and G["pr_at"] == 0]
        print("  prints that filled: some trade-through %d, at-level only %d, no qualifying print recorded %d %s"
              % (len(th), len(at_only), len(nopr), [G["game"] for G in nopr]))
        if allF:
            print("  median post->fill %.0f min; median quote->fill %.1f h; median fill->tip %.1f h" % (
                sorted((G["fill_ts"] - G["fill_order_ts"]) / 60 for G in allF)[len(allF) // 2],
                sorted((G["fill_ts"] - G["first_ts"]) / 3600 for G in allF)[len(allF) // 2],
                sorted(((G["tip"] or 0) - G["fill_ts"]) / 3600 for G in allF)[len(allF) // 2]))
        print("  resting hours (first quote -> last commit resting): filled mean %.1f, unfilled mean %.1f; frozen games: "
              "filled %d/%d, unfilled %d/%d" % (
                  sum((G["last_ct"] - G["first_ts"]) / 3600 for G in allF) / max(1, len(allF)),
                  sum((G["last_ct"] - G["first_ts"]) / 3600 for G in allU) / max(1, len(allU)),
                  sum(G["frozen"] for G in allF), len(allF), sum(G["frozen"] for G in allU), len(allU)))
        for G in games.values():
            rows_csv.append(dict(
                bot=bot, game=G["game"], series=G["series"], dog_ticker=G["ticker"],
                first_quote_ts=iso(G["first_ts"]), tip_ts=iso(G["tip"]), limit=G["limit"],
                limits_seen=" ".join("%.2f" % x for x in sorted(G["limits"])), fair=round(G["fair"], 4), qty=G["qty"],
                filled=int(G["filled"]), fill_ts=iso(G.get("fill_ts")) if G["filled"] else "",
                fill_px=round(G["fill_px"], 4) if G["filled"] else "", fill_qty=G.get("fill_qty", ""),
                dog_yes_mid_first=G["mid_first"] if G["mid_first"] is not None else "",
                dog_yes_mid_fill_or_last=(G["mid_fill"] if G["filled"] else G["mid_last"]) if
                (G["mid_fill"] if G["filled"] else G["mid_last"]) is not None else "",
                dog_yes_mid_last=G["mid_last"] if G["mid_last"] is not None else "",
                bot_at_mid=G["at_mid"] if G["at_mid"] is not None else "",
                outcome="" if G["outcome"] is None else int(G["outcome"]),
                outcome_source=G["src"] or ("not played" if not G["played"] else "missing"),
                n_orders=G["n_orders"], frozen=int(G["frozen"])))
    # -------- monitor power arithmetic (P1-07 settled filled games; p0 = mean 1 - fill px)
    if not args.missing:
        print("\n" + "=" * 100)
        print("[5] MONITOR POWER: one-sided exact binomial test of dog-YES count among settled FILLED games vs p0")
        for p0 in (0.15, 0.18):
            for n, a in ((30, 0.025), (60, 0.025), (100, 0.025), (30, 0.05)):
                pmf = [math.comb(n, k) * p0 ** k * (1 - p0) ** (n - k) for k in range(n + 1)]
                kc = next(k for k in range(n + 1) if sum(pmf[k:]) <= a)
                al = sum(pmf[kc:])
                pw = []
                for dlt in (0.05, 0.065, 0.10, 0.15):
                    q = p0 + dlt
                    pw.append(sum(math.comb(n, k) * q ** k * (1 - q) ** (n - k) for k in range(kc, n + 1)))
                print("  p0 %.2f n %3d alpha %.3f: fires at dog YES >= %2d (rate %.3f, excess +%.3f; exact alpha %.3f); "
                      "power at +5/+6.5/+10/+15pp: %.2f %.2f %.2f %.2f" % (p0, n, a, kc, kc / n, kc / n - p0, al, *pw))
            for dlt in (0.05, 0.065, 0.10):
                q = p0 + dlt
                nn = ((ND.inv_cdf(0.975) * math.sqrt(p0 * (1 - p0)) + Z80 * math.sqrt(q * (1 - q))) / dlt) ** 2
                print("  p0 %.2f: n for 80%% power at +%.3f (one-sided .025, normal approx): %.0f" % (p0, dlt, nn))
    if args.csv:
        cols = ["bot", "game", "series", "first_quote_ts", "tip_ts", "limit", "fair", "filled", "fill_ts", "fill_px",
                "fill_qty", "dog_yes_mid_first", "dog_yes_mid_fill_or_last", "outcome", "outcome_source", "dog_ticker",
                "limits_seen", "qty", "dog_yes_mid_last", "bot_at_mid", "n_orders", "frozen"]
        with open(args.csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            for r in sorted(rows_csv, key=lambda r: (r["bot"], r["first_quote_ts"], r["game"])):
                w.writerow(r)
        print("\nwrote %s (%d rows)" % (args.csv, len(rows_csv)))
    print("outcome source conflicts: %s" % (conflicts(root) or "none"))


if __name__ == "__main__":
    main()
