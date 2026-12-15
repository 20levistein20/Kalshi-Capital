"""P3-06/P3-07: distance of each BTC/ETH tail NO buy from spot AT THE FILL, in the bot's own model sd.

The bot posts only when |centre - spot| >= min_sd (1.0) x sd, sd = spot x sig x sqrt(tau), sig = max(0.20,
DVOL/100, realised vol). manage() never re-checks that on resting bids. This measures, per fill, the distance
at the fill tick from point-in-time spot/DVOL (latest ledger cache/ext.json fetch with ts <= fill; no look-ahead).
Realised vol is not reconstructed, so sig here is <= the bot's: the distance printed is an UPPER bound and the
count of fills under 1.0 sd is a LOWER bound. Outcome per fill = the bot's settle row for that token.

Usage: python3 pods/P3/research/fill_dist_p306.py --hist <bare repo dir>   (spot_lead_p304.ext_history)
"""
import argparse, glob, json, math, os, sys
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spot_lead_p304 import ext_history, idx_at, close_ts  # noqa: E402

YEAR_S = 365.0 * 86400.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hist", required=True)
    a = ap.parse_args()
    spot, vol = ext_history(a.hist)
    buys, settle = [], {}
    for f in sorted(glob.glob("data/fills/*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            if r.get("bot") not in ("P3-06", "P3-07"):
                continue
            if r["side"] == "settle":
                settle[(r["bot"], r["inst"])] = r["px"]
            elif r["side"] == "buy" and ("KXBTC" in r["inst"] or "KXETH" in r["inst"]):
                buys.append(r)
    rows = []
    for r in buys:
        tk = r["inst"][2:-2]
        und = "BTC" if tk.startswith("KXBTC") else "ETH"
        si, vi = idx_at(spot.get(und, []), r["ts"]), idx_at(vol.get(und, []), r["ts"])
        if si is None or vi is None or r["ts"] - spot[und][si][0] > 900:
            rows.append((r, tk, None, None, None))
            continue
        s, dv = spot[und][si][1], vol[und][vi][1]
        strike = tk.split("-")[-1]
        if not strike.startswith("B"):
            rows.append((r, tk, None, None, None))
            continue
        c = float(strike[1:])
        tau = (close_ts(tk) - r["ts"]) / YEAR_S
        sig = max(0.20, dv / 100.0)
        sd = s * sig * math.sqrt(max(tau, 1e-9))
        rows.append((r, tk, abs(c - s) / sd, s, (close_ts(tk) - r["ts"]) / 3600.0))
    print("crypto tail NO buys: %d (P3-06 %d, P3-07 %d)" % (len(rows), sum(r[0]["bot"] == "P3-06" for r in rows),
                                                              sum(r[0]["bot"] == "P3-07" for r in rows)))
    under = [x for x in rows if x[2] is not None and x[2] < 1.0]
    print("with point-in-time spot: %d; under 1.0 sd at the fill (lower bound): %d" % (
        sum(x[2] is not None for x in rows), len(under)))
    print("%-12s %-6s %-26s %4s %5s %7s %6s %9s %s" % ("fill", "bot", "ticker", "qty", "px", "dist_sd", "tau_h", "spot", "NO settled"))
    for r, tk, d, s, th in sorted(rows, key=lambda x: x[0]["ts"]):
        o = settle.get((r["bot"], r["inst"]))
        print("%-12s %-6s %-26s %4d %5.2f %7s %6s %9s %s" % (
            datetime.fromtimestamp(r["ts"], timezone.utc).strftime("%m-%d %H:%MZ"), r["bot"], tk, r["qty"], r["px"],
            "-" if d is None else "%.2f" % d, "-" if th is None else "%.1f" % th, "-" if s is None else "%.0f" % s,
            "open" if o is None else ("WON" if o >= 0.5 else "LOST")))
    for lab, sel in (("< 1.0 sd", lambda d: d < 1.0), ("1.0-1.5 sd", lambda d: 1.0 <= d < 1.5), (">= 1.5 sd", lambda d: d >= 1.5)):
        xs = [x for x in rows if x[2] is not None and sel(x[2])]
        st = [settle[(x[0]["bot"], x[0]["inst"])] for x in xs if (x[0]["bot"], x[0]["inst"]) in settle]
        print("bucket %-10s fills %2d settled %2d NO lost %d" % (lab, len(xs), len(st), sum(1 for v in st if v < 0.5)))


if __name__ == "__main__":
    main()
