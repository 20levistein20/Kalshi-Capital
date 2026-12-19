"""P3-04 (bracket sibling maker): does Coinbase spot explain its adverse selection? (read-only study)

Question. P3-04's quote fills mark out about -2.5c at +30 m and are null at settlement. A fill happens when a
print trades through a quote that was set at the PREVIOUS engine tick. Two readings:
  (a) adverse selection we cannot act on: spot moved between our quote tick and the fill tick, takers saw it;
  (b) a lag we CAN act on: spot had already moved over the interval BEFORE our quote tick and the sibling
      KXBTCD/KXETHD book our fair comes from had not caught up, so the fair was stale when we posted.
Only (b) is a mutant. This script measures both, per quote BUY fill, in the bought token's terms:
  dv_fill = value(token | centre S(tick of fill))     - value(token | centre S(tick before))
  dv_pre  = value(token | centre S(tick before fill)) - value(token | centre S(two ticks before))
  value   = lognormal bracket probability, width = 0.7 x DVOL (the best rescale in dvol-width.md), tau to close.
  y       = settlement outcome of the token - fill price (outcome from settled.json via the sibling interval
            method of dvol_width_study.py, falling back to P3-04's own settlement rows).
Spot and DVOL are point-in-time: Coinbase / Deribit observations from each ledger commit's cache/ext.json,
latest fetch ts <= the tick (no look-ahead). Inference is clustered by subject (underlying x close).

Usage: python3 pods/P3/research/spot_lead_p304.py --hist <bare repo dir>   (created on first use; data/ untouched)
"""
import argparse
import collections
import glob
import json
import math
import os
import re
import subprocess
import sys

ROOT = "/home/claude/kalshi-capital"
sys.path.insert(0, os.path.join(ROOT, "pods", "P3", "research"))
import dvol_width_study as dws  # noqa: E402  (outcome helpers only)

BOT = "P3-04"
UND = {"KXBTC": "BTC", "KXETH": "ETH"}
SPOT = {"BTC": "coinbase_btc", "ETH": "coinbase_eth"}
DVOL = {"BTC": "deribit_dvol_btc", "ETH": "deribit_dvol_eth"}
K = 0.7


def ext_history(d):
    """{und: [(ts, spot)]}, {und: [(ts, dvol)]} from every ledger commit's cache/ext.json."""
    if not os.path.isdir(d):
        os.makedirs(d)
        dws.git(d, "init", "-q", "--bare")
        url = dws.git(ROOT, "remote", "get-url", "origin").strip()
        subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "2000", "--filter=blob:none", url,
                        "refs/heads/data:refs/heads/data"], check=False)
    blobs = set()
    for h in dws.git(d, "rev-list", "data").split():
        b = dws.git(d, "rev-parse", f"{h}:cache/ext.json").strip()
        if b:
            blobs.add(b)
    raw = subprocess.run(["git", "-C", d, "cat-file", "--batch"], input="\n".join(sorted(blobs)) + "\n",
                         capture_output=True, text=True).stdout
    spot, vol = collections.defaultdict(dict), collections.defaultdict(dict)
    i = 0
    while i < len(raw):
        nl = raw.index("\n", i)
        hdr = raw[i:nl].split()
        if len(hdr) < 3 or hdr[1] != "blob":
            i = nl + 1
            continue
        n = int(hdr[2])
        body = raw[nl + 1: nl + 1 + n]
        i = nl + 1 + n + 1
        try:
            e = json.loads(body)
        except ValueError:
            continue
        for und in SPOT:
            try:
                spot[und][float(e[SPOT[und]]["ts"])] = float(e[SPOT[und]]["data"]["price"])
            except (KeyError, TypeError, ValueError):
                pass
            try:
                vol[und][float(e[DVOL[und]]["ts"])] = float(e[DVOL[und]]["data"]["result"]["index_price"])
            except (KeyError, TypeError, ValueError):
                pass
    return ({u: sorted(v.items()) for u, v in spot.items()}, {u: sorted(v.items()) for u, v in vol.items()})


def idx_at(series, ts):
    """Index of the latest observation with fetch ts <= ts (None if none)."""
    lo, hi = 0, len(series)
    while lo < hi:
        m = (lo + hi) // 2
        if series[m][0] <= ts:
            lo = m + 1
        else:
            hi = m
    return lo - 1 if lo > 0 else None


def ncdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def bracket_p(s, lo, hi, sig):
    if sig <= 0:
        return 1.0 if lo <= s < hi else 0.0
    return ncdf((math.log(hi) - math.log(s)) / sig) - ncdf((math.log(lo) - math.log(s)) / sig)


def close_ts(ticker):
    """KXBTC-26DEC0919-B50250 -> close = 19:00 ET on Dec 9 2026 = 00:00Z Dec 10 (EST, UTC-5)."""
    import datetime as dt
    k = ticker.split("-")[1]
    mon = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9,
           "OCT": 10, "NOV": 11, "DEC": 12}[k[2:5]]
    t = dt.datetime(2000 + int(k[:2]), mon, int(k[5:7]), int(k[7:9]), tzinfo=dt.timezone.utc)
    return t.timestamp() + 5 * 3600


def clustered(rows, f):
    by = collections.defaultdict(list)
    for r in rows:
        by[r["subj"]].append(r)
    means = []
    for rs in by.values():
        q = sum(r["q"] for r in rs)
        means.append(sum(f(r) * r["q"] for r in rs) / q)
    n = len(means)
    if n < 2:
        return (means[0] if means else float("nan")), float("nan"), n
    mu = sum(means) / n
    se = math.sqrt(sum((x - mu) ** 2 for x in means) / (n - 1) / n)
    return mu, se, n


def qw(rows, f):
    q = sum(r["q"] for r in rows)
    return sum(f(r) * r["q"] for r in rows) / q if q else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hist", required=True)
    ap.add_argument("--thr", type=float, default=0.02, help="|dv| cut for the veto table (token terms)")
    a = ap.parse_args()
    spot, vol = ext_history(a.hist)
    for u in spot:
        gaps = [b[0] - a_[0] for a_, b in zip(spot[u], spot[u][1:])]
        gaps.sort()
        print(f"{u}: {len(spot[u])} spot obs {dws.hm(spot[u][0][0])}..{dws.hm(spot[u][-1][0])}, "
              f"median gap {gaps[len(gaps) // 2]:.0f}s; {len(vol[u])} DVOL obs")

    # outcomes: settled.json via the sibling interval, then P3-04's own settlement rows
    settled = json.load(open(os.path.join(ROOT, "data", "meta", "settled.json")))
    strikes = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
        import gzip
        for m in json.load(gzip.open(f)).get("markets") or []:
            if m.get("series") in dws.SERIES:
                st = dws.strike_of(m["id"], m.get("strike") or {})
                if st:
                    strikes[m["id"]] = st
    iv, _ = dws.settlement_intervals(settled, strikes)
    rows = [json.loads(x) for f in sorted(glob.glob(f"{ROOT}/data/fills/*.jsonl")) for x in open(f)]
    rows = [r for r in rows if r.get("bot") == BOT]
    own = {}
    for r in rows:
        if r.get("tag") == "settlement":
            mid, side = r["inst"][:-2], r["inst"][-1]
            own[mid] = r["px"] if side == "Y" else 1.0 - r["px"]

    out, miss = [], collections.Counter()
    for r in rows:
        if r.get("side") != "buy" or r.get("tag") != "quote":
            continue
        mid, side = r["inst"][:-2], r["inst"][-1]
        ser = mid[2:].split("-")[0]
        und = UND.get(ser)
        if und is None:
            miss["series"] += 1
            continue
        m = re.search(r"\$([\d,\.]+) to ([\d,\.]+)", r.get("title") or "")
        if not m:
            miss["bounds"] += 1
            continue
        lo, hi = float(m.group(1).replace(",", "")), float(m.group(2).replace(",", ""))
        o = None
        if mid in strikes:
            key = dws.hour_key(mid.rsplit("-", 1)[0])
            if key in iv and iv[key][3]:
                o = dws.outcome(strikes[mid], iv[key])
        if o is None:
            o = own.get(mid)
        if o is None:
            miss["outcome"] += 1
            continue
        ts = float(r["ts"])
        sp = spot.get(und) or []
        i2 = idx_at(sp, ts)
        if i2 is None or i2 < 2 or ts - sp[i2][0] > 600:
            miss["spot"] += 1
            continue
        j = idx_at(vol[und], ts)
        if j is None:
            miss["dvol"] += 1
            continue
        tau = close_ts(mid[2:]) - ts
        if tau <= 0:
            miss["tau"] += 1
            continue
        sig = K * vol[und][j][1] / 100.0 * math.sqrt(tau / (365.0 * 86400))
        s0, s1, s2 = sp[i2 - 2][1], sp[i2 - 1][1], sp[i2][1]
        sgn = 1.0 if side == "Y" else -1.0      # token value = p (YES) or 1-p (NO); changes flip sign
        p0, p1, p2 = (bracket_p(s, lo, hi, sig) for s in (s0, s1, s2))
        tok_o = o if side == "Y" else 1.0 - o
        out.append({"subj": (und, mid.split("-")[1]), "q": float(r["qty"]), "px": float(r["px"]),
                    "y": tok_o - float(r["px"]), "dv_fill": sgn * (p2 - p1), "dv_pre": sgn * (p1 - p0),
                    "tau": tau, "fair": r.get("fair"), "lag": ts - sp[i2][0]})
    print(f"quote buy fills scored: {len(out)} ({sum(r['q'] for r in out):.0f} contracts); skipped {dict(miss)}")
    if not out:
        return

    def line(name, rs):
        if not rs:
            print(f"  {name:<34} n=0")
            return
        mu, se, n = clustered(rs, lambda r: r["y"])
        print(f"  {name:<34} fills {len(rs):>4} lots {sum(r['q'] for r in rs):>6.0f}  y qty-wtd {100 * qw(rs, lambda r: r['y']):+6.2f}c"
              f"  subj-mean {100 * mu:+6.2f}c (se {100 * se:.2f}, t {mu / se if se == se and se > 0 else float('nan'):+.2f}, {n} subj)"
              f"  $ {sum(r['y'] * r['q'] for r in rs):+8.2f}")

    print("\nSettlement markout y = token outcome - fill px, by spot move (token-value terms):")
    line("all", out)
    t = a.thr
    for nm in ("dv_fill", "dv_pre"):
        print(f" {nm}:")
        line(f"{nm} <= -{t:.2f} (spot went against)", [r for r in out if r[nm] <= -t])
        line(f"|{nm}| < {t:.2f}", [r for r in out if abs(r[nm]) < t])
        line(f"{nm} >= +{t:.2f} (spot went for)", [r for r in out if r[nm] >= t])
    # slope of y on dv (qty-weighted OLS), plus subject-clustered sign test
    for nm in ("dv_fill", "dv_pre"):
        W = sum(r["q"] for r in out)
        mx = sum(r[nm] * r["q"] for r in out) / W
        my = sum(r["y"] * r["q"] for r in out) / W
        sxx = sum(r["q"] * (r[nm] - mx) ** 2 for r in out)
        sxy = sum(r["q"] * (r[nm] - mx) * (r["y"] - my) for r in out)
        b = sxy / sxx if sxx > 0 else float("nan")
        # subject-level slope stability: per-subject mean dv vs mean y
        print(f" slope y ~ {nm}: {b:+.2f} (1.0 = spot value move passes through one-for-one), "
              f"mean {nm} {100 * mx:+.2f}c")
    print("\nVeto counterfactual on dv_pre (known at quote time): drop fills with dv_pre <= -cut")
    for cut in (0.01, 0.02, 0.03, 0.05):
        keep = [r for r in out if r["dv_pre"] > -cut]
        drop = [r for r in out if r["dv_pre"] <= -cut]
        mu, se, n = clustered(keep, lambda r: r["y"]) if keep else (float("nan"),) * 3
        print(f"  cut {cut:.2f}: keep {len(keep)} fills ${sum(r['y'] * r['q'] for r in keep):+.2f} "
              f"(subj-mean {100 * mu:+.2f}c se {100 * se:.2f}); dropped {len(drop)} fills "
              f"${sum(r['y'] * r['q'] for r in drop):+.2f}")
    lags = sorted(r["lag"] for r in out)
    print(f"\nfill ts - spot fetch ts: median {lags[len(lags) // 2]:.0f}s, p90 {lags[int(0.9 * len(lags))]:.0f}s")
    # robustness of the 0.02 veto: $ saved with each dropped subject's contribution removed in turn
    drop = [r for r in out if r["dv_pre"] <= -0.02]
    by = collections.defaultdict(float)
    for r in drop:
        by[r["subj"]] += r["y"] * r["q"]
    tot = sum(by.values())
    worst = sorted(by.items(), key=lambda kv: kv[1])[:3]
    print(f"veto 0.02 dropped ${tot:+.2f} over {len(by)} subjects; worst three {[(f'{k[0]} {k[1]}', round(v, 2)) for k, v in worst]}; "
          f"without the worst one ${tot - worst[0][1]:+.2f}; subjects where the dropped fills lost: "
          f"{sum(1 for v in by.values() if v < 0)}/{len(by)}")


if __name__ == "__main__":
    main()
