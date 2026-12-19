"""Were award-show longshot legs overpriced on Kalshi? The Game Awards 2026 (series KXGAMEAWARDS), read-only.

One ceremony: Dec 10 PT, ~2026-12-11 00:30 UTC. Every KXGAMEAWARDS event in the snapshot archive is a 2026 Game
Awards category (the 26* events, plus GOTY `KXGAMEAWARDS-2026` and BAD/BIG/BMOB/BMUL/BNAR, whose exp is a Dec 31
placeholder; same ceremony).

Prices: data/snaps/<date>/<HHMM>.json.gz (slow-tick frames; loader as in dog_band_calib.py). Fields yb/ya/last are
YES bid/ask/last in dollars; yb is None when the YES book has no bid (treated as 0 for the mid).
  PRE  = for each leg, the last frame strictly before 2026-12-10 22:00 UTC that lists it (no look-ahead; the
         earliest category close on Kalshi was 00:54 UTC Dec 11). Legs whose last listing is >6 h before the cutoff
         are flagged `stale` (the snapshot universe drops thin legs: min_vol24 / max_spread in fund.json).
  T24  = the last frame at or before ceremony - 24 h (2026-12-10 00:30 UTC).
Outcomes: pods/P1/audits/award_leg_outcomes.csv (Kalshi connector get_market `result`, all finalized).

Calibration: bins on YES mid; per bin n, sum of mids (expected YES wins), actual wins, z = (W - sum p)/sqrt(sum p(1-p))
and the exact Poisson-binomial tails, i.e. as if legs were independent. They are not: legs in one category are
mutually exclusive, and categories share one ceremony (GTA VI won 5 categories). Treat z as descriptive.

Maker NO P&L on 3-20c legs (by PRE mid), before fees, per contract, held to settlement:
  at 1 - yb  (the price asked for: NO bought by selling YES at the bid, the worst NO entry)
  at 1 - ya  (a resting NO bid at the touch, the best a maker can be filled at)

Usage: python3 pods/P1/audits/award_leg_calib.py
"""
import calendar, collections, glob, gzip, json, math, os, time

SERIES = "KXGAMEAWARDS"
CUT = calendar.timegm((2026, 12, 10, 22, 0, 0))
CEREMONY = calendar.timegm((2026, 12, 11, 0, 30, 0))
T24 = CEREMONY - 24 * 3600
STALE_H = 6.0
BINS = [(0.00, 0.05, "<5c"), (0.05, 0.10, "5-10c"), (0.10, 0.20, "10-20c"), (0.20, 0.50, "20-50c"), (0.50, 1.01, ">50c")]
LS_LO, LS_HI = 0.03, 0.20
OUTCOMES = "pods/P1/audits/award_leg_outcomes.csv"


def hm(ts):
    return time.strftime("%m-%d %H:%M", time.gmtime(ts))


def load_frames():
    out = []
    for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
        fr = json.load(gzip.open(f))
        sel = {}
        for m in fr["markets"]:
            if m.get("series") == SERIES:
                sel[m["id"][2:] if m["id"].startswith("K:") else m["id"]] = m
        out.append((fr["ts"], sel))
    out.sort(key=lambda x: x[0])
    return out


def load_outcomes():
    out = {}
    for line in open(OUTCOMES):
        if line.startswith("#"):
            continue
        p = line.strip().split(",")
        if len(p) == 2 and p[1] in ("yes", "no"):
            out[p[0]] = 1 if p[1] == "yes" else 0
    return out


def mid(m):
    yb, ya = m.get("yb"), m.get("ya")
    if ya is None:
        return None
    return ((yb or 0.0) + ya) / 2


def pb_tails(ps, w):
    """Exact Poisson-binomial P(W <= w) and P(W >= w)."""
    d = [1.0]
    for p in ps:
        n = [0.0] * (len(d) + 1)
        for k, v in enumerate(d):
            n[k] += v * (1 - p)
            n[k + 1] += v * p
        d = n
    return sum(d[: w + 1]), sum(d[w:])


def calib(rows, label):
    print(f"\n{label}")
    print(f"  {'bin':7s} {'n':>4s} {'sum p':>7s} {'wins':>5s} {'excess':>7s} {'z':>6s} {'P(W<=w)':>8s} {'P(W>=w)':>8s}  mean p")
    tot = []
    for lo, hi, name in BINS + [(0.03, 0.2000001, "3-20c*")]:
        b = [r for r in rows if lo <= r["p"] < hi]
        if not b:
            print(f"  {name:7s} {0:4d}"); continue
        ps = [r["p"] for r in b]
        sp, w = sum(ps), sum(r["win"] for r in b)
        var = sum(p * (1 - p) for p in ps)
        z = (w - sp) / math.sqrt(var) if var > 0 else float("nan")
        lo_t, hi_t = pb_tails(ps, w)
        print(f"  {name:7s} {len(b):4d} {sp:7.2f} {w:5d} {w - sp:+7.2f} {z:+6.2f} {lo_t:8.3f} {hi_t:8.3f}  {sp / len(b) * 100:5.1f}c")
        if name != "3-20c*":
            tot += b
    sp = sum(r["p"] for r in tot)
    print(f"  {'all':7s} {len(tot):4d} {sp:7.2f} {sum(r['win'] for r in tot):5d}   (* 3-20c overlaps the bins above)")


def main():
    frames = load_frames()
    outc = load_outcomes()
    pre_fr = [(ts, s) for ts, s in frames if ts < CUT]
    t24_fr = [(ts, s) for ts, s in frames if ts <= T24]
    print(f"frames {len(frames)} ({hm(frames[0][0])} .. {hm(frames[-1][0])} UTC); last pre-cutoff frame {hm(pre_fr[-1][0])}; "
          f"T-24h frame {hm(t24_fr[-1][0])} (ceremony ~{hm(CEREMONY)} UTC)")

    last = {}                                         # leg -> (ts, market) last listing before CUT
    for ts, sel in pre_fr:
        for t, m in sel.items():
            last[t] = (ts, m)
    t24 = t24_fr[-1][1]
    print(f"legs listed before cutoff: {len(last)} in {len({t.rsplit('-', 1)[0] for t in last})} categories; "
          f"listed in the {hm(pre_fr[-1][0])} frame: {len(pre_fr[-1][1])}; at T-24h: {len(t24)}")
    miss = sorted(t for t in last if t not in outc)
    print(f"outcomes: {len(last) - len(miss)} known, {len(miss)} missing {miss if miss else ''}")

    rows, stale = [], []
    for t, (ts, m) in sorted(last.items()):
        p = mid(m)
        if p is None or t not in outc:
            continue
        age = (CUT - ts) / 3600
        r = dict(t=t, ev=t.rsplit("-", 1)[0], p=p, yb=m.get("yb"), ya=m["ya"], last=m.get("last"), win=outc[t],
                 age=age, stale=age > STALE_H)
        rows.append(r)
        if r["stale"]:
            stale.append(r)
    print(f"stale (last listed > {STALE_H:.0f} h before cutoff): {len(stale)}: "
          + ", ".join(f"{r['t'].split('-', 1)[1]} {r['p']*100:.1f}c ({r['age']:.0f} h)" for r in stale))
    nobid = sum(1 for r in rows if r["yb"] is None)
    print(f"legs with no YES bid (mid = ask/2): {nobid}")

    calib(rows, f"A. PRE (last listing before {hm(CUT)} UTC), all {len(rows)} legs, bins on YES mid")
    calib([r for r in rows if not r["stale"]], "A'. PRE, stale legs dropped")
    calib([r for r in rows if r["yb"] is not None], "A''. PRE, legs with a two-sided YES book only")
    rows24 = []
    for t, m in t24.items():
        p = mid(m)
        if p is not None and t in outc:
            rows24.append(dict(t=t, ev=t.rsplit("-", 1)[0], p=p, win=outc[t]))
    calib(rows24, f"B. T-24h ({hm(t24_fr[-1][0])} UTC), {len(rows24)} legs listed in that frame")

    # ---------- category overround (PRE)
    print("\nC. Category overround at PRE (legs the snapshots list; thin legs can be missing)")
    print(f"  {'event':22s} {'legs':>4s} {'sum mid':>8s} {'sum bid':>8s} {'sum ask':>8s} {'ls mid':>7s} {'ls n':>4s}  winner (PRE mid)")
    byev = collections.defaultdict(list)
    for r in rows:
        byev[r["ev"]].append(r)
    agg = collections.Counter()
    for ev in sorted(byev):
        L = byev[ev]
        sm, sb, sa = sum(r["p"] for r in L), sum(r["yb"] or 0 for r in L), sum(r["ya"] for r in L)
        ls = [r for r in L if LS_LO <= r["p"] <= LS_HI]
        win = [r for r in L if r["win"]]
        wtxt = ", ".join(f"{r['t'].split('-')[-1]} {r['p']*100:.1f}c" for r in win) or "NOT IN SNAPSHOTS"
        print(f"  {ev[13:]:22s} {len(L):4d} {sm:8.3f} {sb:8.3f} {sa:8.3f} {sum(r['p'] for r in ls):7.3f} {len(ls):4d}  {wtxt}")
        agg["n"] += 1
        agg["mid>1"] += sm > 1
        agg["bid>=1"] += sb >= 1
        agg["nowin"] += not win
    sms = sorted(sum(r["p"] for r in L) for L in byev.values())
    sbs = sorted(sum(r["yb"] or 0 for r in L) for L in byev.values())
    print(f"  categories {agg['n']}: sum mid > 1 in {agg['mid>1']} (median {sms[len(sms)//2]:.3f}, range {sms[0]:.3f}-{sms[-1]:.3f}); "
          f"sum YES bid >= 1 in {agg['bid>=1']} (median {sbs[len(sbs)//2]:.3f}); winner not listed in {agg['nowin']}")

    # ---------- maker NO on 3-20c legs
    print(f"\nD. NO on legs with PRE mid in [{LS_LO*100:.0f}c, {LS_HI*100:.0f}c], held to settlement, per contract, before fees")
    ls = [r for r in rows if LS_LO <= r["p"] <= LS_HI]
    for label, rr in (("all", ls), ("non-stale", [r for r in ls if not r["stale"]])):
        if not rr:
            continue
        for name, cost in (("1 - yb", lambda r: 1 - (r["yb"] or 0)), ("1 - ya", lambda r: 1 - r["ya"]), ("1 - mid", lambda r: 1 - r["p"])):
            pnl = [(1 - r["win"]) - cost(r) for r in rr]
            evs = collections.defaultdict(float)
            for r, x in zip(rr, pnl):
                evs[r["ev"]] += x
            mu = sum(pnl) / len(pnl)
            g = len(evs)
            se = math.sqrt(sum((v - mu * sum(1 for r in rr if r["ev"] == e)) ** 2 for e, v in evs.items()) / len(pnl) ** 2 * g / (g - 1)) if g > 1 else float("nan")
            print(f"  {label:9s} NO at {name:7s}: n {len(rr):3d} legs, {g:2d} categories, YES won {sum(r['win'] for r in rr)}, "
                  f"mean {mu*100:+6.2f}c/contract (category-clustered SE {se*100:4.2f}c), total {sum(pnl):+.2f} per 1-lot each")
    print("  3-20c YES winners: " + (", ".join(f"{r['t'][13:]} mid {r['p']*100:.1f}c bid {(r['yb'] or 0)*100:.0f}c ask {r['ya']*100:.0f}c"
                                              for r in ls if r["win"]) or "none"))
    print("\nCaveat: one ceremony. Legs are not independent (mutually exclusive within a category, one show across"
          " categories), n is small, and z / tail probabilities above assume independence.")


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/../../..")
    main()
