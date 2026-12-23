#!/usr/bin/env python3
"""P6 platinum / palladium event-market measurement (2026-12-23). READ-ONLY: reads data/ and saved connector
outputs under research/notes/code/data_p6_pt_pd/ (flagged EXTERNAL: public Kalshi connector reads, with fetched_at);
writes nothing; no network; deterministic (no RNG).

Run:  python3 research/notes/code/p6_pt_pd_measure.py        (numpy, scipy; a few seconds)

Inputs read
  data/cache/perp_candles.json   hourly perp candles (ts = candle END; the silver/gold scripts' convention, re-checked there)
  data/meta/perp_tape.json       2-minute perp tape, 24 h: row = [ts, bid, ask, mark?, ref]; ref = index (col 4)
  data/meta/rules.json           rules text of every recorded/known market id
  data/cache/kalshi_series.json  catalogue of Kalshi series (ts, v)
  config/fund.json               which series the recorder follows
  data/snaps/*/*.json.gz         recorded frames (only counted / grepped here)
  research/notes/code/data_p6_pt_pd/*.json   EXTERNAL saved connector reads (search_*.json, platinum_h_26DEC2314_page1.json)

Conventions (same as research/notes/code/p6_silver_ladder_measure.py, which this reuses through gold_vol_calibration.py):
  * annualised vol = sqrt(mean(r^2) * 8760) over trading-hour log returns (weekend closure Fri 22:00-Sun 23:00 UTC removed);
    sd of a horizon of h trading hours = vol * sqrt(h / 8760); fair = zero-drift lognormal N((ln(S/K) - sd^2/2)/sd).
  * Kalshi taker fee per order = ceil_to_cent(0.07 * C * P * (1-P)); per contract = that / C, with C = displayed size at the touch.
  * Perp price / contract size (0.001 for platinum, palladium, gold; 0.1 for silver) = $/oz.
"""
import glob
import gzip
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.optimize import brentq, minimize_scalar
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gold_vol_calibration as G  # noqa: E402

ROOT = G.ROOT
DATA = HERE / "data_p6_pt_pd"
HRS = G.HRS_YR
CS = {"KXPLATINUMPERP": 0.001, "KXPALLADIUMPERP": 0.001, "KXGOLDPERP": 0.001, "KXSILVERPERP": 0.1}
MONTH_START = datetime(2026, 12, 9, 22, 20, tzinfo=timezone.utc).timestamp()    # 5:20 PM ET Dec 9 = 22:20Z (EST, UTC-5)
MONTH_END = datetime(2027, 1, 1, 4, 59, 59, tzinfo=timezone.utc).timestamp()      # before 12 AM ET Jan 1 2027


def utc(ts):
    return datetime.fromtimestamp(ts, timezone.utc)


def fmt(ts):
    return utc(ts).strftime("%m-%d %H:%M:%S")


def f3(x, n=3):
    return "n/a" if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))) else ("%." + str(n) + "f") % x


def table(header, rows):
    print("| " + " | ".join(header) + " |")
    print("|" + "|".join(["---"] * len(header)) + "|")
    for r in rows:
        print("| " + " | ".join(str(x) for x in r) + " |")
    print()


def fee_pc(p, c):
    """taker fee per contract (dollars) = ceil_to_cent(0.07*C*p*(1-p)) / C"""
    c = max(1.0, float(c))
    raw = 0.07 * c * p * (1 - p)
    return (math.ceil(raw * 100 - 1e-9) / 100.0 / c) if raw > 0 else 0.0


def digital(S, K, h, v):
    """P(S_T > K), zero drift in the price (log drift -sd^2/2)."""
    if h <= 0:
        return 1.0 if S > K else 0.0
    sd = v * math.sqrt(h / HRS)
    return float(norm.cdf((math.log(S / K) - 0.5 * sd * sd) / sd))


def touch(S, K, h, v, kind):
    """P(any continuous path point above K (kind 'high') / below K (kind 'low') within h trading hours), log drift -sd^2/2."""
    if h <= 0:
        return 1.0 if (S >= K if kind == "high" else S <= K) else 0.0
    s = v * math.sqrt(h / HRS)
    mu = -0.5 * v * v * h / HRS            # total log drift over h
    mu_r = -0.5 * v * v                    # per-year drift rate (for the exponent 2*mu*b/sigma^2)
    if kind == "high":
        b = math.log(K / S)
        if b <= 0:
            return 1.0
        return float(norm.cdf((mu - b) / s) + math.exp(2 * mu_r * b / (v * v)) * norm.cdf((-b - mu) / s))
    a = math.log(S / K)
    if a <= 0:
        return 1.0
    return float(norm.cdf((-a - mu) / s) + math.exp(-2 * mu_r * a / (v * v)) * norm.cdf((-a + mu) / s))


def trading_hours(t0, t1):
    return (t1 - t0) / 3600.0 - G.closed_hours_between(t0, t1)


# ------------------------------------------------------------------------------------------------ load
CAND = json.load(open(ROOT / "data/cache/perp_candles.json"))
TAPE = json.load(open(ROOT / "data/meta/perp_tape.json"))
RULES = json.load(open(ROOT / "data/meta/rules.json"))
CAT = json.load(open(ROOT / "data/cache/kalshi_series.json"))
CFG = json.load(open(ROOT / "config/fund.json"))
SER = {k: G.Series(CAND["candles"][k], "end") for k in CS}


T_READ = datetime(2026, 12, 23, 18, 29, 19, tzinfo=timezone.utc).timestamp()      # fetched_at of the ladder read (18:29:19.6Z)


def ext(name):
    p = DATA / name
    return json.load(open(p)) if p.exists() else None


SRCH = {"platinum": ext("search_platinum.json"), "palladium": ext("search_palladium.json")}
HPLAT = ext("platinum_h_26DEC2314_page1.json")
HPALL = ext("palladium_h_26DEC2314_page1.json")          # absent on 12-23 (HTTP 429); picked up automatically if a later run stores it


def tape_at(name, t, side="before"):
    """last tape row with ts <= t (no look-ahead). returns (row, age_s)"""
    rows = TAPE[name]
    best = None
    for r in rows:
        if r[0] <= t:
            best = r
    return best, (t - best[0]) if best else None


def ref_usd(name, row):
    return row[4] / CS[name]


def mid_usd(name, row):
    return (row[1] + row[2]) / 2 / CS[name]


# ============================================================================================== S1 inventory
def s1():
    print("## S1. Inventory: which platinum / palladium series exist, and what the engine records\n")
    ts = CAT["ts"]
    print("Series catalogue `data/cache/kalshi_series.json` (ts %sZ, %d series). All series whose id starts KXPLATINUM or KXPALLADIUM "
          "and are Commodities:\n" % (fmt(ts), len(CAT["v"])))
    series = sorted(k for k, v in CAT["v"].items() if (k.startswith("KXPLATINUM") or k.startswith("KXPALLADIUM")) and v.get("c") == "Commodities")
    p6 = set(CFG["universe"]["series_by_pod"]["P6"])
    allser = set(s for v in CFG["universe"]["series_by_pod"].values() for s in v)
    prefixes = set(p for v in CFG["universe"].get("series_prefixes_by_pod", {}).values() for p in v)
    rule_ids = list(RULES)
    # snaps
    frames, seen = 0, {}
    for p in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz"))):
        d = json.load(gzip.open(p))
        frames += 1
        for m in d["markets"]:
            if m["series"] in series:
                e = seen.setdefault(m["series"], dict(n=0, ids=set(), first=d["ts"], last=d["ts"]))
                e["n"] += 1
                e["ids"].add(m["id"])
                e["last"] = d["ts"]
    rows = []
    for s in series:
        rids = [r for r in rule_ids if r.startswith("K:" + s + "-")]
        sn = seen.get(s)
        rows.append((s, "yes" if s in p6 else ("prefix" if any(s.startswith(p) for p in prefixes) else "no"),
                     len(rids), (sn["n"] if sn else 0), (len(sn["ids"]) if sn else 0),
                     ("%s..%s" % (fmt(sn["first"]), fmt(sn["last"])) if sn else "-")))
    table(["series", "in config series_by_pod.P6 / prefixes", "market ids with rules text in data/meta/rules.json", "market-frames in data/snaps",
           "distinct ids in snaps", "first..last snap frame"], rows)
    print("Snap frames scanned: %d. Recorder knobs: `recorder.max_markets` = %s (ranked by vol24; P8's request ops/requests/P8-recorder-ladder-slots.md shows "
          "low-vol24 rungs are dropped), `universe.series_only` = %s, `max_markets` = %s.\n"
          % (frames, CFG["recorder"]["max_markets"], CFG["universe"].get("series_only"), CFG["universe"].get("max_markets")))
    print("EXTERNAL connector searches (public `search_markets`, one call per metal, limit 10 = tool maximum, `more_available` false):\n")
    for k, s in SRCH.items():
        if not s:
            print("- %s: missing" % k)
            continue
        print("- query `%s`, fetched_at %s, %d events returned (more_available=%s):" % (k, s["fetched_at"], len(s["events"]), s["coverage"]["more_available"]))
        for e in s["events"]:
            strikes = [o["ticker"].rsplit("-", 1)[-1] for o in e["outcome_samples"]]
            print("    - %s | series %s | %s | sample strikes %s%s" % (e["event_ticker"], e["series_ticker"], e["title"][:70],
                                                                      ",".join(strikes), " (truncated)" if e["outcome_samples_truncated"] else ""))
    print()
    print("Reading: open events exist for four series per metal: `KXPLATINUMH` / `KXPALLADIUMH` (hourly, close on the hour), "
          "`KXPLATINUM15M` / `KXPALLADIUM15M` (15-minute up/down vs a start-of-window target), `KXPLATINUMHIGHM` / `LOWM` and "
          "`KXPALLADIUMHIGHM` / `LOWM` (monthly path extremes). There is NO daily or weekly platinum/palladium series in the catalogue "
          "(the list above is complete for the two prefixes), and the yearly `HIGHY`/`LOWY` series returned no open event in the search.\n")


# ============================================================================================== S2 vol
def realised(name, days, drop_zero=False, hour_end=None):
    S = SER[name]
    i = S.n - 1
    lo = max(0, i - 24 * days) + 1
    sel = S.tradret[lo:i + 1].copy()
    r = S.r[lo:i + 1]
    ends = S.idx[lo:i + 1] % 24
    if drop_zero:
        sel &= (r != 0)
    if hour_end is not None:
        sel &= (ends == hour_end)
    x = r[sel]
    return (math.sqrt(float(np.mean(x * x)) * HRS) if len(x) else float("nan")), int(len(x))


def tape_vol(name, step_s, t_end):
    """realised vol from non-overlapping-ish tape returns of >= step_s seconds, ref series, excluding pairs touching 22:00-23:00Z, annualised on the clock-hour basis."""
    rows = [r for r in TAPE[name] if r[0] <= t_end]
    out, j = [], 0
    last = None
    for r in rows:
        if last is None or r[0] - last[0] >= step_s:
            if last is not None and not (utc(r[0]).hour == 22 or utc(last[0]).hour == 22):
                dt = (r[0] - last[0]) / 3600.0
                out.append((math.log(r[4] / last[4]), dt))
            last = r
    if len(out) < 5:
        return float("nan"), 0
    ss = sum(x * x for x, _ in out)
    hrs = sum(dt for _, dt in out)
    return math.sqrt(ss / hrs * HRS), len(out)


def s2():
    print("## S2. Realised vol of the perps (trading-hour, annualised) from `data/cache/perp_candles.json`\n")
    S = SER["KXPLATINUMPERP"]
    last_end = int(S.idx[-1]) * 3600
    print("Last candle ends %sZ (cache fetched %sZ), so every trailing window below ends there, about %.1f h before the connector reads. "
          "Windows are trailing calendar days of candle ENDs; weekend closure hours dropped.\n" % (fmt(last_end), fmt(CAND["ts"]), (T_READ - last_end) / 3600.0))
    rows = []
    for nm, lab in (("KXPLATINUMPERP", "platinum"), ("KXPALLADIUMPERP", "palladium"), ("KXGOLDPERP", "gold"), ("KXSILVERPERP", "silver")):
        r = [lab]
        for d in (7, 14, 30):
            v, n = realised(nm, d)
            r.append("%s (n=%d)" % (f3(v), n))
        for d in (7, 14, 30):
            v, n = realised(nm, d, drop_zero=True)
            r.append("%s (n=%d)" % (f3(v), n))
        rows.append(r)
    table(["perp", "7d", "14d", "30d", "7d excl. zero-return hours", "14d excl. zero", "30d excl. zero"], rows)
    print("Zero-return hours are hours where the candle close equals the previous close (flat/closed book); excluding them is a sensitivity, "
          "not the base case (the base case follows the silver/gold scripts).\n")
    rows = []
    for nm, lab in (("KXPLATINUMPERP", "platinum"), ("KXPALLADIUMPERP", "palladium")):
        allv, alln = realised(nm, 30)
        v19, n19 = realised(nm, 30, hour_end=19)
        v18, n18 = realised(nm, 30, hour_end=18)
        rows.append((lab, "%s (n=%d)" % (f3(allv), alln), "%s (n=%d)" % (f3(v18), n18), "%s (n=%d)" % (f3(v19), n19)))
    table(["perp", "30d all trading hours", "30d candles ending 18Z (17-18Z)", "30d candles ending 19Z (18-19Z = the hour before the 19Z hourly close)"], rows)
    print("Short-horizon check from the 2-minute tape (`ref`, last 24 h, pairs touching 22:00-23:00Z dropped; this is the only sub-hour data the repo holds):\n")
    t_end = TAPE["KXPLATINUMPERP"][-1][0]
    rows = []
    for nm, lab in (("KXPLATINUMPERP", "platinum"), ("KXPALLADIUMPERP", "palladium"), ("KXGOLDPERP", "gold"), ("KXSILVERPERP", "silver")):
        r = [lab]
        for step in (120, 480, 1800):
            v, n = tape_vol(nm, step, t_end)
            r.append("%s (n=%d)" % (f3(v), n))
        rows.append(r)
    table(["perp", "tape returns >= 2 min", ">= 8 min", ">= 30 min"], rows)


# ============================================================================================== S3 hourly ladder
def eight_min_sd(name, t_end, gap=470.0):
    rows = [r for r in TAPE[name] if r[0] <= t_end]
    xs = []
    j = 0
    for i, r in enumerate(rows):
        if utc(r[0]).hour == 22:
            continue
        while j < i and rows[j + 1][0] <= r[0] - gap:
            j += 1
        if rows[j][0] <= r[0] - gap and utc(rows[j][0]).hour != 22:
            xs.append(math.log(r[4] / rows[j][4]))
    return (float(np.std(xs, ddof=1)), len(xs)) if len(xs) > 5 else (float("nan"), 0)


def s3():
    print("## S3. Hourly platinum ladder `KXPLATINUMH-26DEC2314` (close 2026-12-23 19:00Z): ladder-implied vol and per-rung model edge\n")
    if not HPLAT:
        print("MISSING: saved connector read not found.\n")
        return
    fa = HPLAT["fetched_at"]
    t_fetch = datetime.fromisoformat(fa.replace("Z", "+00:00")).timestamp()
    t_close = datetime(2026, 12, 23, 19, 0, tzinfo=timezone.utc).timestamp()
    h = trading_hours(t_fetch, t_close)
    print("EXTERNAL: `get_event_odds` page 1 of up to 3, fetched_at %s; settlement source %s; rules: \"%s\"" %
          (fa, HPLAT["event"]["settlement_sources"][0]["name"], HPLAT["markets"][0]["rules_primary"].split(" is above")[0] + " is above <K> USD/ounce, then the market resolves to Yes.\""))
    print("%s\n" % HPLAT["note_on_coverage"])
    nm = "KXPLATINUMPERP"
    row, age = tape_at(nm, t_fetch)
    S0 = ref_usd(nm, row)
    Smid = mid_usd(nm, row)
    sdS, nS = eight_min_sd(nm, row[0])
    print("Time to close: %.3f trading hours (%.1f min). Spot used = perp `ref` from the 2-min tape row at %sZ, which is %.1f min BEFORE the ladder read "
          "(no later row existed in the synced ledger): ref $%.2f, perp mid $%.2f. Empirical sd of an 8-minute log change of the ref in the 24 h tape = %.4f%% "
          "(n=%d) = $%.2f. EXTERNAL reference point: the KXPLATINUM15M title read at 18:29Z gives the Pyth price at 18:15:00Z = $1,344.987; the tape ref at 18:15:00Z is shown below.\n"
          % (h, h * 60, fmt(row[0]), age / 60.0, S0, Smid, sdS * 100, nS, sdS * S0))
    r15, a15 = tape_at(nm, datetime(2026, 12, 23, 18, 15, tzinfo=timezone.utc).timestamp())
    pyth15 = 1344.987
    print("Basis check (one point, n=1): Pyth XPT at 18:15:00Z (from the 15M event title, EXTERNAL) = %.3f; perp ref at %sZ = %.2f; perp mid = %.2f; ref - Pyth = %+.2f ($, %+.1f bps). "
          "A single observation cannot give a signed basis (the gold note found +1.3 median on gold at one close).\n" %
          (pyth15, fmt(r15[0]), ref_usd(nm, r15), mid_usd(nm, r15), ref_usd(nm, r15) - pyth15, (ref_usd(nm, r15) / pyth15 - 1) * 1e4))
    vols = {d: realised(nm, d)[0] for d in (7, 14, 30)}
    print("Realised vols used: 7d %.3f, 14d %.3f, 30d %.3f (S2).\n" % (vols[7], vols[14], vols[30]))
    mk = []
    for m in HPLAT["markets"]:
        K = float(m["ticker"].rsplit("-T", 1)[1])
        yb = float(m["yes_bid_dollars"]) if m["yes_bid_dollars"] else None
        ya = float(m["yes_ask_dollars"]) if m["yes_ask_dollars"] else None
        mk.append(dict(K=K, yb=yb, ya=ya, ybs=float(m["yes_bid_size_fp"] or 0), yas=float(m["yes_ask_size_fp"] or 0),
                       vol24=float(m["volume_24h_fp"] or 0), oi=float(m["open_interest_fp"] or 0), last=m["last_price_dollars"]))
    mk.sort(key=lambda r: r["K"])
    # --- quotes
    rows = []
    for r in mk:
        mid = (r["yb"] + r["ya"]) / 2 if (r["yb"] is not None and r["ya"] is not None) else None
        spr = (r["ya"] - r["yb"]) if (r["yb"] is not None and r["ya"] is not None) else None
        rows.append((r["K"], f3(r["K"] - S0, 2), "-" if r["yb"] is None else "%.2f" % r["yb"], "%.2f" % r["ya"], "-" if spr is None else "%.2f" % spr,
                     "%g/%g" % (r["ybs"], r["yas"]), "%g/%g" % (r["vol24"], r["oi"])))
    print("Rung quotes as read (YES side; a missing bid means no resting bid; sizes = contracts at the touch; vol24/open interest as returned):\n")
    table(["strike K", "K - ref ($)", "YES bid", "YES ask", "spread", "bid/ask size", "vol24 / OI"], rows)
    two = [r for r in mk if r["yb"] is not None]
    sp = [r["ya"] - r["yb"] for r in two]
    print("Two-sided rungs: %d of %d; spread median %.2f, min %.2f, max %.2f; the 12 rungs span only K = %.2f..%.2f (the ladder's lower half is on the unread page 2).\n" %
          (len(two), len(mk), float(np.median(sp)), min(sp), max(sp), mk[0]["K"], mk[-1]["K"]))
    # --- structural
    viol, nonmono_b, nonmono_a = [], [], []
    for i in range(len(mk)):
        for j in range(i + 1, len(mk)):
            lo, hi = mk[i], mk[j]            # lo.K < hi.K  => P(lo) >= P(hi)
            if hi["yb"] is not None and hi["yb"] - lo["ya"] > 0:
                viol.append((lo["K"], hi["K"], hi["yb"] - lo["ya"]))
    for a, b in zip(mk[:-1], mk[1:]):
        if a["yb"] is not None and b["yb"] is not None and a["yb"] < b["yb"]:
            nonmono_b.append((a["K"], b["K"], a["yb"], b["yb"]))
        if a["ya"] < b["ya"]:
            nonmono_a.append((a["K"], b["K"], a["ya"], b["ya"]))
    print("Structural (monotonicity within this ladder page; `P(>K1) >= P(>K2)` for K1 < K2): crossing bids over asks (sell the higher strike at its bid, buy the lower at its ask): %d pairs "
          "(max gross %s); adjacent resting-bid inversions: %s; adjacent ask inversions: %d. A bid inversion with no cross is a stale/thin resting order, not a lock.\n" %
          (len(viol), f3(max([v[2] for v in viol]) if viol else 0.0), "; ".join("bid(%.2f)=%.2f < bid(%.2f)=%.2f" % (a, c, b, d) for a, b, c, d in nonmono_b) or "none", len(nonmono_a)))
    # --- implied vol
    def iv_from_price(p, K, S, hh):
        if p is None or p <= 0 or p >= 1:
            return None
        b = abs(math.log(S / K))
        smax = math.sqrt(2 * b) if b > 0 else 1.0                  # sd at which the OTM digital peaks
        vmax = smax / math.sqrt(hh / HRS)
        try:
            lo, hi = 1e-3, min(vmax, 10.0)
            if K > S and digital(S, K, hh, hi) < p:
                return None
            return brentq(lambda v: digital(S, K, hh, v) - p, lo, hi)
        except Exception:
            return None
    print("**Implied vol by rung** (annualised on the trading clock; invert the zero-drift digital at spot = ref; each rung from its bid, mid and ask; n/a = price not reachable on the "
          "increasing branch):\n")
    rows = []
    for r in mk:
        mid = (r["yb"] + r["ya"]) / 2 if r["yb"] is not None else None
        rows.append((r["K"], f3(iv_from_price(r["yb"], r["K"], S0, h)) if r["yb"] else "n/a", f3(iv_from_price(mid, r["K"], S0, h)) if mid else "n/a",
                     f3(iv_from_price(r["ya"], r["K"], S0, h))))
    table(["K", "IV from bid", "IV from mid", "IV from ask"], rows)
    mids = [(r["K"], (r["yb"] + r["ya"]) / 2) for r in two]
    def sse(v, S=S0):
        return sum((digital(S, K, h, v) - m) ** 2 for K, m in mids)
    res = minimize_scalar(sse, bounds=(0.02, 1.5), method="bounded")
    rm = math.sqrt(res.fun / len(mids)) * 100
    print("Least-squares IV on the %d two-sided mids at ref %.2f: %.3f (rmse %.2fc). vs realised 7d %.3f / 14d %.3f / 30d %.3f -> IV/RV7 = %.2f, IV/RV14 = %.2f, IV/RV30 = %.2f.\n" %
          (len(mids), S0, res.x, rm, vols[7], vols[14], vols[30], res.x / vols[7], res.x / vols[14], res.x / vols[30]))
    print("**Identification caveat.** Only the upper wing is in hand and the spot is %.1f min stale, so level and vol are not separately identified. Profile (best-fit IV and rmse for a "
          "grid of spots):\n" % (age / 60))
    rows = []
    for dS in (-4, -3, -2, -1, 0, 1, 2):
        S = S0 + dS
        rr = minimize_scalar(lambda v: sse(v, S), bounds=(0.02, 3.0), method="bounded")
        rows.append(("%.2f (%+d)" % (S, dS), f3(rr.x), "%.2f" % (math.sqrt(rr.fun / len(mids)) * 100)))
    table(["spot S ($)", "best-fit IV", "rmse c"], rows)
    # centre implied at the realised vols
    print("Spot that makes the two-sided mids fit best at each realised vol (the level the ladder 'believes' if it prices at that vol):\n")
    rows = []
    for d in (7, 14, 30):
        rr = minimize_scalar(lambda S: sum((digital(S, K, h, vols[d]) - m) ** 2 for K, m in mids), bounds=(S0 - 12, S0 + 8), method="bounded")
        rows.append(("%dd (%.3f)" % (d, vols[d]), "%.2f" % rr.x, "%+.2f" % (rr.x - S0), "%.2f" % (math.sqrt(rr.fun / len(mids)) * 100)))
    table(["vol", "implied centre ($)", "minus ref ($)", "rmse c"], rows)
    # --- per rung edge
    sd_vol = (max(vols.values()) - min(vols.values())) / 2.0
    print("**Per-rung model edge after fee and spread.** For a taker: YES edge = fair - ask - fee; NO edge = bid - fair - fee (NO ask = 1 - YES bid), fee = ceil_cent(0.07*C*p*(1-p))/C with "
          "C = the displayed touch size (6 for the asks, 14-27 for the bids). `sd(fair)` = delta-method sd of the model fair from (a) spot uncertainty: the 8-minute sd of the ref "
          "($%.2f) because the spot is %.1f min old, in quadrature with (b) vol uncertainty: half the spread of the 7/14/30d vols (%.3f). Taker criterion (LESSONS): edge > sd(fair).\n" %
          (sdS * S0, age / 60, sd_vol))
    base_v = vols[14]
    sd_live, n_live = eight_min_sd(nm, row[0], gap=210.0)           # a bot's own quote exposure (about 210 s, LESSONS) with a fresh spot
    print("Second scenario for sd(fair): a bot with a FRESH spot but a quote exposed for about 210 s (LESSONS, P3-01) has a spot sd of the 3.5-minute change of the ref = %.4f%% "
          "(n=%d) = $%.2f; vol uncertainty unchanged.\n" % (sd_live * 100, n_live, sd_live * S0))
    rows, clear_old, clear_live, n_pos = [], 0, 0, 0
    for r in mk:
        K = r["K"]
        fairs = {d: digital(S0, K, h, vols[d]) for d in (7, 14, 30)}
        fb = digital(S0, K, h, base_v)
        dPdS = (digital(S0 + 0.5, K, h, base_v) - digital(S0 - 0.5, K, h, base_v)) / 1.0
        dPdv = (digital(S0, K, h, base_v + 0.01) - digital(S0, K, h, base_v - 0.01)) / 0.02
        sdf = math.sqrt((dPdS * sdS * S0) ** 2 + (dPdv * sd_vol) ** 2)
        sdl = math.sqrt((dPdS * sd_live * S0) ** 2 + (dPdv * sd_vol) ** 2)
        eys = fb - r["ya"] - fee_pc(r["ya"], r["yas"])
        eno = (r["yb"] - fb - fee_pc(1 - r["yb"], r["ybs"])) if r["yb"] is not None else None
        eys_c = min(fairs.values()) - r["ya"] - fee_pc(r["ya"], r["yas"])
        eno_c = (r["yb"] - max(fairs.values()) - fee_pc(1 - r["yb"], r["ybs"])) if r["yb"] is not None else None
        for side, e, ec in (("YES", eys, eys_c), ("NO", eno, eno_c)):
            if e is None:
                continue
            if ec > 0:
                n_pos += 1
            if ec > sdf:
                clear_old += 1
            if ec > sdl:
                clear_live += 1
        rows.append((K, "%.3f/%.3f/%.3f" % (fairs[7], fairs[14], fairs[30]), "%.3f / %.3f" % (sdf, sdl), "%+.3f" % eys_c, "-" if eno_c is None else "%+.3f" % eno_c,
                     "%+.3f" % eys, "-" if eno is None else "%+.3f" % eno))
    table(["K", "fair at 7d/14d/30d vol (spot = ref)", "sd(fair): stale spot / fresh spot", "YES edge (worst of 3 vols)", "NO edge (worst of 3 vols)", "YES edge at 14d", "NO edge at 14d"], rows)
    ntot = len(mk) + len(two)
    print("Result: of %d tradable rung-sides, %d have a positive worst-of-three-vols edge after fee and the full spread to the touch; %d clear sd(fair) with the stale spot, %d with a fresh spot. "
          "The `at 14d` columns are fair(14d) - touch - fee, i.e. model-vs-mid minus half-spread minus fee. **The positive YES edges come from the stale spot**: the ladder's mids are fit to 1c "
          "by the 14d-vol lognormal centred $2.7 below the ref (table above), so the positive numbers measure the 8-minute-old spot, not a mispricing. Both columns together are the honest statement: "
          "no rung clears, and a clean test needs the ladder and the perp read at one instant.\n" % (ntot, n_pos, clear_old, clear_live))
    return dict(S0=S0, h=h, vols=vols, mk=mk)


# ============================================================================================== S4 monthly barriers
def s4(ctx):
    print("## S4. Monthly path-extreme ladders (KXPLATINUMHIGHM / LOWM, KXPALLADIUMLOWM): barrier status, reflection fair, the one recorded quote\n")
    out = {}
    for nm, lab in (("KXPLATINUMPERP", "platinum"), ("KXPALLADIUMPERP", "palladium")):
        S = SER[nm]
        sel = (S.idx * 3600.0 >= MONTH_START)          # candle END at or after the window open (the covered hour starts <= 1 h earlier: marginal)
        hi = np.nanmax(S.h[sel]) / CS[nm]
        lo = np.nanmin(S.l[sel]) / CS[nm]
        tape_row, _ = tape_at(nm, T_READ)
        spot = ref_usd(nm, tape_row)
        t_end_tape = tape_row[0]
        out[nm] = (hi, lo, spot, t_end_tape)
        print("- %s perp since 2026-12-09 22:20Z (window open; candle highs/lows to %sZ, **perp not Pyth**): high $%.2f, low $%.2f; latest tape ref $%.2f at %sZ." %
              (lab, fmt(int(S.idx[-1]) * 3600), hi, lo, spot, fmt(t_end_tape)))
    print()
    print("Rules (data/meta/rules.json, same text for all rungs): \"If any one-minute closing price for platinum published by Pyth - Platinum is strictly above/below $K per ounce after 5:20 PM ET on Dec 9, 2026 and before 12 AM ET on Jan 1, 2027, the market resolves to Yes.\" "
          "(palladium: Pyth - Palladium). Source = the same Pyth feed as the hourly ladders' rules (`Pyth - Platinum`).\n")
    tN = T_READ
    h = trading_hours(tN, MONTH_END)
    print("Trading hours from the 12-23 ~18:29Z reads to the window end (%sZ): %.1f h (clock %.1f h minus the Fri 12-25 22:00 - Sun 12-27 23:00 closure; the 22:00-23:00Z daily break is NOT removed, as in the silver/gold scripts).\n" %
          (fmt(MONTH_END), h, (MONTH_END - tN) / 3600))
    # rungs from rules.json
    rows = []
    snap_q = {}
    for p in sorted(glob.glob(str(ROOT / "data/snaps/2026-12-23/*.json.gz"))):
        d = json.load(gzip.open(p))
        for m in d["markets"]:
            if m["series"] in ("KXPLATINUMLOWM", "KXPLATINUMHIGHM", "KXPALLADIUMLOWM", "KXPALLADIUMHIGHM"):
                snap_q.setdefault(m["id"], []).append((d["ts"], m["yb"], m["ya"], m["ybs"], m["yas"], m["vol24"], m["oi"]))
    for rid in RULES:
        if not rid.startswith(("K:KXPLATINUMHIGHM", "K:KXPLATINUMLOWM", "K:KXPALLADIUMLOWM", "K:KXPALLADIUMHIGHM")):
            continue
        ser = rid.split(":")[1].split("-")[0]
        K = float(rid.rsplit("-T", 1)[1])
        nm = "KXPLATINUMPERP" if "PLATINUM" in ser else "KXPALLADIUMPERP"
        kind = "high" if "HIGH" in ser else "low"
        hi, lo, spot, _ = out[nm]
        decided = (hi > K) if kind == "high" else (lo < K)
        margin = ((hi / K - 1) if kind == "high" else (K / lo - 1)) * 100
        vols = {d: realised(nm, d)[0] for d in (7, 14, 30)}
        fr = {d: touch(spot, K, h, vols[d], kind) for d in (7, 14, 30)}
        if decided:
            fr = {d: 1.0 for d in fr}           # the running extreme already crossed K on the perp candles (Pyth could differ by the margin shown)
        term = {d: (digital(spot, K, h, vols[d]) if kind == "high" else 1 - digital(spot, K, h, vols[d])) for d in (7, 14, 30)}
        q = snap_q.get(rid)
        qs = "-"
        if q:
            qq = q[-1]
            qs = "%s/%s (%g/%g) vol24 %g oi %g, %d frames 12-23" % (f3(qq[1], 2), f3(qq[2], 2), qq[3], qq[4], qq[5], qq[6], len(q))
        rows.append((ser, K, "%+.1f%%" % ((K / spot - 1) * 100), ("yes: perp %s by %.2f%%" % ("high" if kind == "high" else "low", margin)) if decided else ("no (perp extreme %.1f%% short)" % -margin),
                     "%.3f/%.3f/%.3f" % (fr[7], fr[14], fr[30]), "%.3f/%.3f/%.3f" % (term[7], term[14], term[30]),
                     ("%.2f" % (touch(spot, K, h, vols[14], kind) / term[14]) if term[14] > 1e-9 else "n/a"), qs))
    rows.sort(key=lambda r: (r[0], r[1]))
    table(["series", "K", "K vs spot", "already crossed by perp candles since window open?", "touch fair 7d/14d/30d vol (1.0 = already crossed on the perp)",
           "terminal P(S_end beyond K) 7d/14d/30d", "reflection touch / terminal at 14d (unconditional on the path so far)", "recorded quote YES bid/ask (sizes) [snaps 12-23]"], rows)
    print("Reading: `touch/terminal` should sit near 2 for rungs well away from spot (reflection) and approach 1 only for rungs already inside the money; a market priced under the terminal "
          "value would be a violation, a market priced above 2x terminal is rich on its face. Only ONE of these rungs has any recorded quote (see column 8); the rest were not recorded "
          "(vol24-ranked out of the 160 recorder slots) and the connector reads for the monthly events were not made after the HTTP 429s.\n")
    # the one recorded rung
    q = snap_q.get("K:KXPLATINUMLOWM-31DEC26-T1175")
    if q:
        K = 1175.0
        spot = out["KXPLATINUMPERP"][2]
        vols = {d: realised("KXPLATINUMPERP", d)[0] for d in (7, 14, 30)}
        n_a = sum(1 for x in q if (x[1], x[2]) == (q[-1][1], q[-1][2]))
        print("**KXPLATINUMLOWM-31DEC26-T1175** (K %.0f, %.1f%% below the platinum ref %.2f). Recorded frames on 12-23: %d (%s Z); the last frame's quote YES bid/ask %.2f/%.2f (sizes %g/%g) "
              "is the quote in %d of %d frames (the others: %s).\n" %
              (K, (1 - K / spot) * 100, spot, len(q), ", ".join(fmt(x[0])[6:11] for x in q), q[-1][1], q[-1][2], q[-1][3], q[-1][4], n_a, len(q),
               "; ".join("%.2f/%.2f (%g/%g)" % (x[1], x[2], x[3], x[4]) for x in q if (x[1], x[2]) != (q[-1][1], q[-1][2])) or "none"))
        yb, ya = q[-1][1], q[-1][2]
        print("Model: touch fair at 7d/14d/30d vol = %s; vol that makes the touch fair equal the YES bid %.2f / mid %.2f / ask %.2f:" %
              ("/".join("%.4f" % touch(spot, K, h, vols[d], "low") for d in (7, 14, 30)), yb, (yb + ya) / 2, ya))
        def iv_touch(p):
            try:
                return brentq(lambda v: touch(spot, K, h, v, "low") - p, 0.05, 3.0)
            except Exception:
                return float("nan")
        print("  bid-implied vol %s, mid-implied %s, ask-implied %s (realised 7d %.3f, 14d %.3f, 30d %.3f).\n" %
              (f3(iv_touch(yb)), f3(iv_touch((yb + ya) / 2)), f3(iv_touch(ya)), vols[7], vols[14], vols[30]))
        # taker economics of selling YES (buying NO) at the bid
        no_ask = 1 - yb
        rows = []
        for d in (7, 14, 30):
            fnone = 1 - touch(spot, K, h, vols[d], "low")
            fee = fee_pc(no_ask, q[-1][3])
            rows.append(("%dd" % d, "%.4f" % (1 - fnone), "%.3f" % no_ask, "%.4f" % fee, "%+.4f" % (fnone - no_ask - fee)))
        print("Taker NO at the YES bid (pay %.2f, size %g): edge = fair NO - NO ask - fee:\n" % (no_ask, q[-1][3]))
        table(["vol", "touch fair", "NO ask", "fee/ct", "NO edge"], rows)
        print("The touch fair is dominated by vol uncertainty: it runs from %.4f at vol 0.34 to %.4f at vol 0.55 (realised range 0.36-0.49), so the +0.5c to +2.3c edge at 14d/7d and -0.9c at 30d is "
              "smaller than the sd of the fair itself (~2-3c). One rung, one set of identical quotes, no outcome yet (window closes 12-31 04:59Z).\n" %
              (touch(spot, K, h, 0.34, "low"), touch(spot, K, h, 0.55, "low")))
    return out


# ============================================================================================== S5 gold vs silver
def s5():
    print("## S5. KXGOLDVSSILVER-26DEC31 (gold vs silver 2026 return) against the perp ratio\n")
    for k in ("K:KXGOLDVSSILVER-26DEC31-XAU", "K:KXGOLDVSSILVER-26DEC31-XAG"):
        print("- rules `%s`: \"%s\"" % (k, RULES[k]))
    print()
    last = {}
    for p in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz"))):
        d = json.load(gzip.open(p))
        for m in d["markets"]:
            if m["series"] == "KXGOLDVSSILVER":
                last[m["id"]] = (d["ts"], m)
    rows = []
    for k, (ts, m) in sorted(last.items()):
        rows.append((k, fmt(ts), m["yb"], m["ya"], m["nb"], m["na"], "%g/%g" % (m["ybs"], m["yas"]), m["vol24"], m["oi"]))
    table(["id", "last recorded frame (Z)", "yes bid", "yes ask", "no bid", "no ask", "bid/ask size", "vol24", "OI"], rows)
    xau, xag = last["K:KXGOLDVSSILVER-26DEC31-XAU"][1], last["K:KXGOLDVSSILVER-26DEC31-XAG"][1]
    print("Complement identity (the two markets are the two sides of one race, tie = 0.001%% band): XAU yes bid+XAG yes bid = %.2f (<= 1), XAU yes ask + XAG yes ask = %.2f (>= 1). "
          "A lock needs ask sum < 1 or bid sum > 1: neither (the XAG row is its last recorded frame, %s; XAG has dropped out of the recorder since). Gross violation: none.\n" %
          (xau["yb"] + xag["yb"], xau["ya"] + xag["ya"], fmt(last["K:KXGOLDVSSILVER-26DEC31-XAG"][0])))
    g, s = TAPE["KXGOLDPERP"][-1], TAPE["KXSILVERPERP"][-1]
    G_, S_ = ref_usd("KXGOLDPERP", g), ref_usd("KXSILVERPERP", s)
    ratio = G_ / S_
    gc, sc = SER["KXGOLDPERP"], SER["KXSILVERPERP"]
    n = min(gc.n, sc.n)
    # ratio history on hourly candles (align by end hour)
    gi = {int(e): c for e, c in zip(gc.idx, gc.c) if not np.isnan(c)}
    si = {int(e): c for e, c in zip(sc.idx, sc.c) if not np.isnan(c)}
    common = sorted(set(gi) & set(si))
    lr = np.array([math.log((gi[e] / CS["KXGOLDPERP"]) / (si[e] / CS["KXSILVERPERP"])) for e in common])
    eh = np.array(common)
    ok = np.array([not G.closed_start(e - 1) for e in eh[1:]]) & (np.diff(eh) == 1)
    rr = np.diff(lr)[ok]
    rv = math.sqrt(float(np.mean(rr * rr)) * HRS)
    print("Perp ratio now (tape %sZ): gold $%.1f / silver $%.2f = %.2f. 30-day hourly-candle range of the ratio %.2f - %.2f (median %.2f); realised vol of the log ratio (trading hours, %d returns) = %.3f annualised.\n" %
          (fmt(g[0]), G_, S_, ratio, math.exp(lr.min()), math.exp(lr.max()), math.exp(float(np.median(lr))), len(rr), rv))
    t_close = float(xau["close"])
    tN = T_READ
    h = trading_hours(tN, t_close)
    sdr = rv * math.sqrt(h / HRS)
    print("Gold outperforms silver for 2026 iff ratio_T > ratio_0, with ratio_0 = (gold/silver on the 2025 base date); the base is NOT in the repo (the 12-22 note says the same) and I did not look it up, so the "
          "ratio_0 below is what the QUOTE implies, not a measurement. Close %sZ, %.0f trading hours away, sd of the log ratio to the close = %.3f.\n" % (fmt(t_close), h, sdr))
    rows = []
    for lab, p in (("YES bid .98", 0.98), ("YES mid .985", 0.985), ("YES ask .99", 0.99)):
        z = norm.ppf(p)
        r0 = ratio * math.exp(-z * sdr)      # P(ln ratio_T > ln r0) = N(z): zero-drift approximation for reading the quote
        rows.append((lab, "%.2f" % z, "%.2f" % r0, "%+.1f%%" % ((r0 / ratio - 1) * 100)))
    table(["quote", "z", "implied ratio_0 (base-date ratio the quote needs)", "vs ratio now"], rows)
    print("Reading: the quote is equivalent to a claim that the 2025 base ratio sits about %.0f-%.0f%% below today's perp ratio. The two legs are a 1c carry (99c) against a ~1-2c "
          "tail: buying XAU YES at .99 earns 1c when it holds, fee %.1fc at 24 contracts, and loses 99c if the ratio crosses ratio_0 once. Without ratio_0 nothing here can be called an edge or an error.\n" %
          (abs(math.exp(-norm.ppf(0.98) * sdr) - 1) * 100, abs(math.exp(-norm.ppf(0.99) * sdr) - 1) * 100, fee_pc(0.99, 24) * 100))


# ============================================================================================== S6 fee wall + cross-series
def s6():
    print("## S6. Fee wall and cross-series identities\n")
    print("Taker fee per contract by price and size (cents, `ceil_cent(0.07*C*p*(1-p))/C`):\n")
    rows = []
    for p in (0.03, 0.05, 0.10, 0.20, 0.50):
        rows.append(("%.2f" % p, *["%.2f" % (fee_pc(p, c) * 100) for c in (1, 6, 14, 20, 100)]))
    table(["P", "C=1", "C=6", "C=14", "C=20", "C=100"], rows)
    print("- weekly vs daily closing at the same moment: **does not exist** for platinum/palladium (no daily or weekly series in the catalogue, S1), so no such identity can be tested.")
    print("- hourly vs monthly at one strike: the monthly strikes (platinum LOWM 1125-1375, HIGHM 1400-1650; palladium LOWM 675-925) are all >= 2% from the hourly strikes; the one overlap in level is "
          "platinum `LOWM T1350/T1375` vs the hourly 1347.99-1353.49 rungs. Spot ref is below 1350 and the perp candle low since 12-09 is below 1350 (S4), so those rungs are decided on the perp and an hourly "
          "rung cannot be compared to them as a bound (`P(low<1350) >= P(S_19:00 < 1350)` is slack because P(low<1350) is ~1).")
    print("- 15-minute vs hourly: the 15M market (`KXPLATINUM15M-26DEC231330`, close 18:30Z) is an up/down market vs the 18:15Z Pyth price (target $1,344.987 in the title). From the instant the "
          "target is known (18:45Z for the 18:45-19:00 window) it is a digital on the 19:00Z Pyth 1-minute close at a strike = target, i.e. the same quantity as a `KXPLATINUMH-26DEC2314` rung "
          "with that strike, **if** both rules name the same 1-minute close. I did not read the 15M rules text or its quotes (connector budget stopped by HTTP 429), so this identity is UNVERIFIED; "
          "it is the one cross-series check on these metals that has a clean mechanism and is worth recording (ops/requests/P6-metals-recorder.md).\n")


def main():
    print("# platinum/palladium measurement run: ledger synced to %sZ (tape end), candles end %sZ\n" % (fmt(TAPE["KXPLATINUMPERP"][-1][0]), fmt(int(SER["KXPLATINUMPERP"].idx[-1]) * 3600)))
    s1()
    s2()
    ctx = s3()
    s4(ctx)
    s5()
    s6()
    if not HPALL:
        print("Missing inputs on 12-23: palladium hourly ladder (HTTP 429), platinum hourly page 2 (invalid cursor, then HTTP 429), platinum/palladium monthly quotes, 15M quotes and rules, "
              "perp public read (the one no-query search returned equity perps). To add: save a connector read as data_p6_pt_pd/palladium_h_26DEC2314_page1.json etc. and rerun.")


if __name__ == "__main__":
    main()
