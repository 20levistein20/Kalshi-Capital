"""Early leak-free calibration read for P2-03 (p2_mention_noskew): do mid-band earnings-mention strikes settle
YES less often than their pre-call mid implies? READ-ONLY: reads data/snaps and a results JSON, writes nothing
(not data/, not the repo); all output goes to stdout.

  python3 pods/P2/research/mention_calib.py [--results pods/P2/research/mention_results.json]

Inputs
- Engine snapshots data/snaps/<date>/<HHMM>.json.gz ({ts, ok, markets}); markets with series prefix
  KXEARNINGSMENTION only.
- Results JSON (saved by hand from the Kalshi connector's public get_market): {ticker: "yes"|"no", ...,
  "fetched_at": str, "close_time": {event: ISO time of the market's actual close}}. Non-ticker keys are ignored.

Method
- Call date = the bot's own call_day(event) (event ticker date code, 00:00 UTC); bot cutoff = call_day +
  PARAMS["cutoff_utc_h"] h. Pre-call observation per strike = the LAST snapshot with ts < cutoff. If the
  results file gives the event's actual close time and it is earlier than the cutoff (the ticker date code
  was wrong), the bound is that close time instead, so no observation can postdate the call.
- Only strikes with a settled result (yes/no) and a pre-call observation count; events without either are
  reported as excluded.
- Band = the eligible() conditions evaluable from one snapshot: mid in [0.15, 0.85] and spread >= 0.03.
  "Full eligible()" additionally runs the bot's own eligible() (fee, lead_days, max_settle_days) at that
  snapshot's ts with the roster's param overrides for P2-03 (fund/roster.json, read-only; max_settle_days 20),
  plus its size rule (int(min(15, 0.25*vol24)) >= 1).
- Calibration: n, mean mid, YES rate, gap = mean(mid - y) in cents with three SEs: iid (sd/sqrt n),
  calibrated-null binomial (sqrt(sum m(1-m))/n) and event-clustered (CR1 sandwich, G/(G-1)).
- Settlement markout of the would-be quotes (bot formulas, fresh memory, no fade): f = mid - lean;
  ask = max(ceil((f + ask_off)/tick)*tick, yb + tick), NO bought at 1 - ask; bid = min(floor((f - bid_off)
  /tick)*tick, ya - tick), YES bought at bid. Markout NO = 1[no] - (1 - ask); YES = 1[yes] - bid. Unweighted
  per strike, ignores whether either quote would have filled (adverse selection of fills is NOT modelled).
"""
import argparse
import glob
import gzip
import json
import math
import os
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from strategies.p2_maker import p2_mention_noskew as B  # noqa: E402

BOT_ID = "P2-03"
_ROSTER = json.load(open(os.path.join(ROOT, "fund", "roster.json")))
_ROSTER = _ROSTER if isinstance(_ROSTER, list) else (_ROSTER.get("bots") or _ROSTER.get("roster") or [])
OVR = next((b.get("params") or {} for b in _ROSTER if isinstance(b, dict) and b.get("id") == BOT_ID), {})
P = SimpleNamespace(**dict(B.MentionNoSkewMaker.PARAMS, **OVR))   # roster overrides, as engine.sdk merges them
PREFIX = "KXEARNINGSMENTION"
BUCKETS = [(0.15, 0.35), (0.35, 0.65), (0.65, 0.85)]


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%m-%d %H:%MZ")


def parse_iso(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


def load(results_path):
    raw = json.load(open(results_path))
    res = {k: v for k, v in raw.items() if k.startswith("KX") and v in ("yes", "no")}
    close = {k: parse_iso(v) for k, v in (raw.get("close_time") or {}).items()}
    return raw, res, close


def snapshots():
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
        with gzip.open(f) as fh:
            d = json.load(fh)
        if d.get("ok") is False:
            continue
        out.append((d["ts"], [m for m in d.get("markets") or [] if str(m.get("series", "")).startswith(PREFIX)]))
    out.sort(key=lambda x: x[0])
    return out


def bound(event, close):
    d = B.call_day(event)
    if d is None:
        return None, None
    cut = d + P.cutoff_utc_h * 3600.0
    ev = event[2:] if event.startswith("K:") else event
    act = close.get(ev)
    return cut, (min(cut, act) if act is not None else cut)


def full_eligible(m, ts):
    mm = SimpleNamespace(**{k: m.get(k) for k in ("yb", "ya", "fee", "event", "exp", "close")})
    ok = B.MentionNoSkewMaker.eligible(SimpleNamespace(p=P), SimpleNamespace(now=ts), mm)
    return bool(ok) and int(min(P.size, P.vol_share * (m.get("vol24") or 0.0))) >= 1


def quotes(m):
    tk = m.get("tick") or 0.01
    mid = (m["yb"] + m["ya"]) / 2.0
    f = mid - P.lean
    bid = math.floor((f - P.bid_off) / tk + 1e-9) * tk
    ask = math.ceil((f + P.ask_off) / tk - 1e-9) * tk
    bid = round(min(bid, m["ya"] - tk), 4)
    ask = round(max(ask, m["yb"] + tk), 4)
    return bid, ask


def cl_se(xs, groups):
    """Event-clustered (CR1) SE of the mean of xs."""
    n, xbar = len(xs), sum(xs) / len(xs)
    s = defaultdict(float)
    for x, g in zip(xs, groups):
        s[g] += x - xbar
    G = len(s)
    if G < 2:
        return float("nan")
    return math.sqrt(G / (G - 1.0) * sum(v * v for v in s.values())) / n


def calib(rows, label):
    n = len(rows)
    if n == 0:
        print(f"{label:<22} n=0")
        return
    mids = [r["mid"] for r in rows]
    ys = [r["y"] for r in rows]
    gaps = [m - y for m, y in zip(mids, ys)]
    G = len({r["event"] for r in rows})
    sd = statistics.stdev(gaps) if n > 1 else float("nan")
    se_iid = sd / math.sqrt(n)
    se_null = math.sqrt(sum(m * (1 - m) for m in mids)) / n
    se_cl = cl_se(gaps, [r["event"] for r in rows])
    g = sum(gaps) / n
    print(f"{label:<22} n={n:>3} ev={G} mean_mid={sum(mids)/n:.3f} yes_rate={sum(ys)/n:.3f} "
          f"gap={100*g:+6.1f}c  se_iid={100*se_iid:.1f}c se_binom_null={100*se_null:.1f}c "
          f"se_cluster={100*se_cl:.1f}c  t_cl={g/se_cl if se_cl == se_cl and se_cl > 0 else float('nan'):+.2f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(ROOT, "pods", "P2", "research", "mention_results.json"))
    a = ap.parse_args()
    raw, res, close = load(a.results)
    snaps = snapshots()
    print(f"P2-03 roster param overrides: {OVR}")
    print(f"snapshots: {len(snaps)} ({iso(snaps[0][0])} .. {iso(snaps[-1][0])}); results fetched_at "
          f"{raw.get('fetched_at')}; settled tickers in file: {len(res)}")

    seen_events, last = set(), {}
    for ts, ms in snaps:
        for m in ms:
            ev = m.get("event") or ""
            cut, lim = bound(ev, close)
            if cut is None or cut > snaps[-1][0] + 1:   # call not yet past the bot cutoff in the data window
                continue
            seen_events.add(ev)
            if ts < lim and m.get("yb") is not None and m.get("ya") is not None:
                last[m["id"]] = (ts, m)

    print("\n== Event coverage (events whose bot cutoff falls inside the snapshot window)")
    by_ev = defaultdict(list)
    for mid_, (ts, m) in last.items():
        by_ev[m["event"]].append((mid_, ts, m))
    rows = []
    for ev in sorted(seen_events):
        cut, lim = bound(ev, close)
        obs = by_ev.get(ev, [])
        settled = [(i, ts, m) for i, ts, m in obs if i[2:] in res]
        note = ""
        if lim < cut:
            note = f" [actual close {iso(lim)} precedes bot cutoff {iso(cut)}: bound = actual close]"
        if not obs:
            print(f"  EXCLUDED {ev[2:]}: no snapshot before {iso(lim)}{note}")
            continue
        if not settled:
            print(f"  EXCLUDED {ev[2:]}: {len(obs)} strikes observed pre-call, none settled in results file{note}")
            continue
        print(f"  used {ev[2:]}: {len(settled)}/{len(obs)} observed strikes settled; pre-call obs "
              f"{iso(min(t for _, t, _ in settled))}..{iso(max(t for _, t, _ in settled))}, "
              f"{(lim - max(t for _, t, _ in settled))/3600:.1f}h before bound{note}")
        for i, ts, m in sorted(settled):
            mid = (m["yb"] + m["ya"]) / 2.0
            sp = m["ya"] - m["yb"]
            bid, ask = quotes(m)
            rows.append(dict(t=i[2:], event=ev[2:], ts=ts, yb=m["yb"], ya=m["ya"], mid=mid, sp=sp,
                             vol24=m.get("vol24") or 0.0, ybs=m.get("ybs"), yas=m.get("yas"),
                             y=1 if res[i[2:]] == "yes" else 0,
                             band=P.mid_band[0] <= mid <= P.mid_band[1] and sp >= P.min_spread - 1e-9,
                             full=full_eligible(m, ts), bid=bid, ask=ask))

    print("\n== Per strike (pre-call snapshot; band = mid in [0.15,0.85] & spread >= 3c; full = bot eligible())")
    print(f"  {'ticker':<44}{'obs':>12}{'yb':>6}{'ya':>6}{'mid':>7}{'spr':>6}{'vol24':>8}{'ybs':>8}{'yas':>8}"
          f"  res band full")
    for r in rows:
        print(f"  {r['t']:<44}{iso(r['ts']):>12}{r['yb']:>6.2f}{r['ya']:>6.2f}{r['mid']:>7.3f}{r['sp']:>6.2f}"
              f"{r['vol24']:>8.1f}{(r['ybs'] or 0):>8.1f}{(r['yas'] or 0):>8.1f}  {'YES' if r['y'] else 'no ':<4}"
              f"{'B' if r['band'] else '-':>4}{'F' if r['full'] else '-':>5}")

    band = [r for r in rows if r["band"]]
    print("\n== Calibration (gap = mean(mid - YES), cents; + means mid above YES rate, the thesis direction)")
    calib(rows, "ALL strikes")
    calib(band, "BAND (mid+spread)")
    calib([r for r in rows if r["full"]], "full eligible()")
    for lo, hi in BUCKETS:
        calib([r for r in band if lo <= r["mid"] < hi or (hi == 0.85 and r["mid"] == hi)], f"band mid {lo:.2f}-{hi:.2f}")
    calib([r for r in band if r["event"] != "KXEARNINGSMENTIONCHWY-26DEC09"], "BAND ex-CHWY")

    print("\n== Per event, band strikes")
    for ev in sorted({r["event"] for r in rows}):
        b = [r for r in band if r["event"] == ev]
        a_ = [r for r in rows if r["event"] == ev]
        if b:
            print(f"  {ev:<42} all n={len(a_):>2} yes={sum(r['y'] for r in a_)/len(a_):.2f} | band n={len(b):>2} "
                  f"mean_mid={sum(r['mid'] for r in b)/len(b):.3f} yes={sum(r['y'] for r in b)/len(b):.3f} "
                  f"gap={100*sum(r['mid']-r['y'] for r in b)/len(b):+.1f}c")
        else:
            print(f"  {ev:<42} all n={len(a_):>2} yes={sum(r['y'] for r in a_)/len(a_):.2f} | band n= 0")

    print("\n== Settlement markout of would-be quotes, band strikes, per contract (fills NOT modelled)")
    mk = []
    for r in band:
        if r["ask"] < 1:
            mk.append(("NO", r["event"], (1 - r["y"]) - (1 - r["ask"]), r))
        if r["bid"] > 0:
            mk.append(("YES", r["event"], r["y"] - r["bid"], r))
    for side in ("NO", "YES", None):
        xs = [(e, x) for s, e, x, _ in mk if side is None or s == side]
        if not xs:
            continue
        v = [x for _, x in xs]
        print(f"  {side or 'POOLED':<7} n={len(v):>3} mean={100*sum(v)/len(v):+6.2f}c  se_iid="
              f"{100*statistics.stdev(v)/math.sqrt(len(v)):.2f}c  se_cluster={100*cl_se(v, [e for e, _ in xs]):.2f}c")
    print("  note: per strike NO markout + YES markout = ask - bid (3c here), so the POOLED mean is ~half the quoted"
          " width by construction and its clustered SE is ~0; the informative number is the NO (lean) side.")
    for lab, sel in (("NO ex-CHWY", lambda r: r["event"] != "KXEARNINGSMENTIONCHWY-26DEC09"),
                     ("NO full-elig", lambda r: r["full"])):
        xs = [(e, x) for s_, e, x, r in mk if s_ == "NO" and sel(r)]
        if len(xs) > 1:
            v = [x for _, x in xs]
            print(f"  {lab:<12} n={len(v):>3} ev={len({e for e, _ in xs})} mean={100*sum(v)/len(v):+6.2f}c  "
                  f"se_cluster={100*cl_se(v, [e for e, _ in xs]):.2f}c")
    print("  per strike: ticker, bid (YES buy), ask (NO buy at 1-ask), result, markout NO / YES")
    for r in band:
        print(f"    {r['t']:<44} bid={r['bid']:.2f} ask={r['ask']:.2f} {'YES' if r['y'] else 'no '} "
              f"NO {100*((1-r['y'])-(1-r['ask'])):+5.0f}c  YES {100*(r['y']-r['bid']):+5.0f}c")

    print("\n== Data caveats")
    thin = [r for r in band if min(r["ybs"] or 0, r["yas"] or 0) < 5]
    print(f"  band strikes whose top-of-book size on either side is < 5 contracts: {len(thin)}/{len(band)} "
          "(the mid there rests on a token quote)")
    for r in rows:
        flags = []
        if not r["ybs"] or not r["yas"]:
            flags.append("one-sided/zero size")
        if r["sp"] >= 0.05:
            flags.append(f"wide spread {100*r['sp']:.0f}c")
        if r["vol24"] < 4:
            flags.append(f"vol24 {r['vol24']:.1f} (<4: bot size rule gives 0)")
        if flags:
            print(f"  {r['t']:<44} {'; '.join(flags)}")


if __name__ == "__main__":
    main()
