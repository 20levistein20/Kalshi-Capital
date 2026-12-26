#!/usr/bin/env python3
"""p3-natgas-6h-yes-2026-12-26: what is the KXNATGASD "YES on 75-90c rungs, candle 6 h before the close" cell?

Pre-registered in p3-natgas-6h-yes-2026-12-26.prereg.txt (written before any outcome statistic of this study was
computed). Read-only: reads data/ through engine.panel and the raw history files (independent recomputation); writes
nothing (stdout only). Run:  python3 -I research/notes/p3-natgas-6h-yes-2026-12-26.py > ...out.txt   (byte-identical re-run
on the same data). scripts/cell.py is imported unchanged.
"""
import calendar
import collections
import hashlib
import json
import math
import random
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import cell  # noqa: E402  (scripts/cell.py, unchanged)
from engine import panel  # noqa: E402
from scipy import stats as sps  # noqa: E402

DATA = ROOT / "data"
NG = "KXNATGASD"
SIBLINGS = ["KXBRENTD", "KXGOLDD", "KXSILVERD", "KXCOPPERD"]
OTHER_CLOCK = ["KXWTI", "KXAAAGASD", "KXDIESELD"]
LEAD_LOOKS = 14
NPERM = 10000
SEED = 20261226
DST_END = float(calendar.timegm((2026, 11, 1, 6, 0, 0)))  # 2:00 AM EDT -> 1:00 AM EST
BAND = (75.0, 90.0)
WD = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
RELEASE_EXCEPTIONS = {"2026-11-12": "Thu: EIA release reportedly moved to Fri 11-13 (Veterans Day week; secondary, unverified)",
                      "2026-11-25": "Wed: EIA release reportedly Wed 12:00 ET (Thanksgiving week; secondary, unverified)"}

LOOKS = {}


def look(section, key):
    """Register one look (a cell, window, band, pool or method whose result is read). Same key twice counts once."""
    LOOKS.setdefault(key, section)


def tried():
    return LEAD_LOOKS + len(LOOKS)


def p(*a):
    print(*a)


def hr(title):
    p("")
    p("=" * 118)
    p(title)
    p("=" * 118)


def fc(x, fmt="{:+.2f}c"):
    return "n/a" if x is None else fmt.format(x)


def ft(x):
    return "n/a" if x is None else f"{x:.2f}"


def utc(ts, f="%Y-%m-%d %H:%MZ"):
    return time.strftime(f, time.gmtime(ts))


def et_offset(ts):
    return -4 * 3600 if ts < DST_END else -5 * 3600


def et_hour_str(ts):
    return time.strftime("%H:%M", time.gmtime(ts + et_offset(ts))) + " ET"


def et_date_start(close):
    """UTC midnight of the ET calendar date of the close (the ET date of the instant 1 s before it)."""
    d = time.gmtime(close - 1 + et_offset(close - 1))
    return calendar.timegm((d.tm_year, d.tm_mon, d.tm_mday, 0, 0, 0))


def rule_et11(close):
    d0 = et_date_start(close)
    ts = d0 + 11 * 3600 - et_offset(d0 + 15 * 3600)  # 11:00 ET of that date in UTC (16:00Z EST, 15:00Z EDT)
    return ts if ts < close else -1.0


def rule_16z(close):
    ts = et_date_start(close) + 16 * 3600
    return ts if ts < close else -1.0


def summ(values):
    """n, mean, sd, t, two-sided p of t (n-1 d.f.), losing count, worst."""
    n = len(values)
    out = {"n": n, "mean": None, "sd": None, "t": None, "p": None, "lost": 0, "worst": None}
    if not n:
        return out
    out["mean"] = statistics.fmean(values)
    out["lost"] = sum(1 for v in values if v < 0)
    out["worst"] = min(values)
    if n >= 2:
        out["sd"] = statistics.stdev(values)
    if n >= 3 and out["sd"] and out["sd"] > 0:
        out["t"] = out["mean"] / (out["sd"] / math.sqrt(n))
        out["p"] = float(2 * sps.t.sf(abs(out["t"]), n - 1))
    return out


def srow(label, s, w=34):
    return (f"{label:<{w}} n {s['n']:>3}  mean {fc(s['mean']):>9}  sd {fc(s['sd'], '{:.2f}c'):>9}  t {ft(s['t']):>6}  "
            f"p2 {('n/a' if s['p'] is None else format(s['p'], '.4f')):>6}  losing {s['lost']:>2}  "
            f"worst {fc(s['worst'], '{:+.1f}c'):>8}")


# ------------------------------------------------------------------------------------------------------ data
RES = cell.binary(panel.outcomes(DATA))
PRINTS = panel.prints(DATA)
FRAMES = list(panel.history_frames(DATA))
ALL_SERIES = [NG] + SIBLINGS + OTHER_CLOCK

# IDX[series][event] = {"close", "frames": {ts: [raw rung dicts]}}  (every 'greater' rung of every frame, valid or not)
IDX = {s: {} for s in ALL_SERIES}
for fr in FRAMES:
    ts = fr["ts"]
    for m in fr.get("markets") or []:
        s = m.get("series")
        if s not in IDX:
            continue
        st = m.get("strike") or {}
        if st.get("type") != "greater":
            continue
        close = m.get("close")
        if not close or close <= ts:
            continue
        ev = m.get("event")
        rec = IDX[s].setdefault(ev, {"close": close, "frames": {}})
        f = m.get("fee") or []
        rec["frames"].setdefault(ts, []).append({
            "id": m["id"], "floor": st.get("floor"), "yb": m.get("yb"), "ya": m.get("ya"), "last": m.get("last"),
            "volh": m.get("volh"), "pay": RES.get(m["id"]),
            "mult": f[1] if len(f) > 1 and f[1] is not None else 1.0, "ybs": 0.0, "yas": 0.0})


def valid(r):
    yb, ya = r["yb"], r["ya"]
    return yb is not None and ya is not None and 0.0 < yb < ya < 1.0


def picks_at(series, H=None, rule=None, rowfilter=None):
    """{(series, event): {"ts","close","rows"}} in cell.collect's format, one frame per event: the candle at exactly
    H hours before the close (history frames are on the hour), or the frame chosen by rule(close) -> ts."""
    out = {}
    for ev, rec in IDX[series].items():
        ts = (rec["close"] - H * 3600.0) if H is not None else rule(rec["close"])
        rows = rec["frames"].get(ts)
        if not rows:
            continue
        rows = [r for r in rows if valid(r) and r["pay"] is not None]
        if rowfilter:
            rows = [r for r in rows if rowfilter(r)]
        if rows:
            out[(series, ev)] = {"ts": ts, "close": rec["close"], "rows": rows}
    return out


def ev_net(picks, band, side, cap=5.0):
    return cell.events_of(picks, band, side, cap)


def day_nets(events):
    return cell.by_day(events)


def pool_summary(events):
    """Pool by close day with cell.py's own functions; plus sd, p and halves."""
    days = cell.by_day(events)
    vals = [v for _, v in days]
    s = summ(vals)
    s["h1"], s["h2"] = cell.halves(vals)
    s["events"] = len(events)
    return s, days


def verdict_line(events):
    st = cell.pooled(events)
    return f"Verdict (pool by close day): {cell.verdict(st)}."


# ------------------------------------------------------------------------------------------------------ 0 header
hr("0. DATA AND TOOL FINGERPRINT")
sv = (DATA / "meta" / "settle_values.json").read_bytes()
hist_files = sorted((DATA / "meta" / "panel" / "history" / "candles").glob("*.jsonl"))
p(f"history candle frames: {len(FRAMES)} hourly frames, {utc(FRAMES[0]['ts'])} .. {utc(FRAMES[-1]['ts'])} (ts = END of the hour)")
p(f"history candle files: {len(hist_files)} ({hist_files[0].name} .. {hist_files[-1].name}); binary outcomes known: {len(RES)}; "
  f"prints known: {len(PRINTS)}")
p(f"sha256[:12] settle_values.json {hashlib.sha256(sv).hexdigest()[:12]}   scripts/cell.py {hashlib.sha256((ROOT / 'scripts' / 'cell.py').read_bytes()).hexdigest()[:12]}")
p(f"python {sys.version.split()[0]}, scipy {__import__('scipy').__version__}; permutations {NPERM}, seed {SEED}")
p(f"DST end used for ET clock labels: {utc(DST_END)} (2026-11-01 02:00 EDT)")
p("QUOTED, not computed here (research/notes/last-hour-shoulder-2026-12-26.md, 'seen in passing'): natgas at 6 h, YES on the 75-90c rungs, +10.36c, t 3.45 over 35 days.")
p("QUOTED from the brief: cell.py --h 5.5-6.5 gave +11.19c, t 3.74, 2 losing of 36 close days; --h 5-7 gave +0.99c, t 0.20, 7 losing events; the lead had spent 14 looks.")
p("")
p("Series close times checked in the data (events with a candle frame, by UTC close time of day):")
for s in ALL_SERIES:
    c = collections.Counter(utc(rec["close"], "%H:%MZ") for rec in IDX[s].values())
    p(f"  {s:<10} events {len(IDX[s]):>3}  " + ", ".join(f"{k} x{v}" for k, v in sorted(c.items())))
ng_close = collections.Counter(utc(rec["close"], "%H:%MZ") + (" (EDT)" if rec["close"] < DST_END else " (EST)")
                               for rec in IDX[NG].values())
p("  KXNATGASD closes by regime: " + ", ".join(f"{k} x{v}" for k, v in sorted(ng_close.items())))
perday = collections.Counter(utc(rec["close"], "%Y-%m-%d") for rec in IDX[NG].values())
p(f"  KXNATGASD events per close day: max {max(perday.values())} (so event = close day), "
  f"weekdays present: " + ", ".join(f"{WD[i]} x{sum(1 for rec in IDX[NG].values() if time.gmtime(rec['close']).tm_wday == i)}"
                                    for i in range(7) if any(time.gmtime(rec['close']).tm_wday == i for rec in IDX[NG].values())))

HM = panel.history_markets(DATA)
ng_ev_all = {}
for _mid, _r in HM.items():
    if _r["m"].get("series") == NG:
        ng_ev_all.setdefault(_r["m"]["event"], _r["m"]["close"])
p(f"KXNATGASD events in history_markets (settled, from Kalshi's history): {len(ng_ev_all)}, on weekdays " +
  ", ".join(f"{WD[i]} {sum(1 for c in ng_ev_all.values() if time.gmtime(c).tm_wday == i)}" for i in range(7) if any(time.gmtime(c).tm_wday == i for c in ng_ev_all.values())) +
  f"; with candle frames: {len(IDX[NG])}; without candle frames yet: {len(ng_ev_all) - len(IDX[NG])} "
  f"(first and last close without frames: {utc(min(c for e, c in ng_ev_all.items() if e not in IDX[NG]), '%Y-%m-%d')} .. {utc(max(c for e, c in ng_ev_all.items() if e not in IDX[NG]), '%Y-%m-%d')})")
_st = json.loads((DATA / "meta" / "panel" / "history" / "state.json").read_text(encoding="utf-8"))
p(f"candle queue (history/state.json 'todo', all series): {len(_st.get('todo') or {})} markets still queued")

# ------------------------------------------------------------------------------------------------------ 1 tool reproduction
hr("1. THE LEAD'S CELL AS cell.py PRINTS IT (reproduction; both calls are among the lead's 14 looks, --tried 14)")
p("Equivalent command: python3 scripts/cell.py --series KXNATGASD --placebo KXWTI --band 75-90 --side yes --h 5.5-6.5 --tried 14 --no-write")
res_c0 = cell.study(str(DATA), [NG], BAND, "yes", (5.5, 6.5), 5.0, (1.0, 2.0, 3.0, 6.0), ["KXWTI"], 14)
md = cell.markdown(res_c0)
for ln in md.split("\n"):
    if ln.startswith("Generated "):
        continue
    p(ln)
res_57 = cell.study(str(DATA), [NG], BAND, "yes", (5.0, 7.0), 5.0, (1.0, 2.0, 3.0, 6.0), ["KXWTI"], 14)
p("")
p("Equivalent command: python3 scripts/cell.py --series KXNATGASD --placebo KXWTI --band 75-90 --side yes --h 5-7 --tried 14 --no-write")
p(f"**Verdict (pool by close day): {res_57['verdict']}.**")
st57 = res_57["pool"]
p(f"--h 5-7 pool: {st57['n']} close days, {st57['events']} events, net/day {fc(st57['mean'])}, t {ft(st57['t'])}, losing days {st57['lost']}, "
  f"halves {fc(st57['h1'])} / {fc(st57['h2'])}")
ng57 = [x for x in res_57["per_series"] if x["series"] == NG][0]
p(f"--h 5-7 per series (by event): n {ng57['n']}, rungs {ng57['rungs']}, net/event {fc(ng57['mean'])}, t {ft(ng57['t'])}, losing events {ng57['lost']}")

C0_PICK = picks_at(NG, H=6)
C0_EV = ev_net(C0_PICK, BAND, "yes")
C0_POOL, C0_DAYS = pool_summary(C0_EV)
assert C0_POOL["n"] == res_c0["pool"]["n"] and abs(C0_POOL["mean"] - res_c0["pool"]["mean"]) < 1e-9, "own collector != cell.py"
assert abs(C0_POOL["t"] - res_c0["pool"]["t"]) < 1e-9
H5_PICK = picks_at(NG, H=5)
H5_EV = ev_net(H5_PICK, BAND, "yes")
H5_POOL, _ = pool_summary(H5_EV)
assert H5_POOL["n"] == st57["n"] and abs(H5_POOL["mean"] - st57["mean"]) < 1e-9 and abs(H5_POOL["t"] - st57["t"]) < 1e-9
p("")
p(f"CHECK 1: own collector (exact candle at close - 6 h) reproduces cell.py's C0 pool exactly: n {C0_POOL['n']}, mean {fc(C0_POOL['mean'])}, "
  f"t {ft(C0_POOL['t'])}, losing {C0_POOL['lost']}  -> identical")
p(f"CHECK 2 (pre-registered prediction): cell.py `--h 5-7` equals the exact 5 h candle cell of this study: n {H5_POOL['n']}, mean "
  f"{fc(H5_POOL['mean'])}, t {ft(H5_POOL['t'])}, losing days {H5_POOL['lost']} -> identical (cell.collect keeps the NEWEST frame in the window, so "
  f"a 2 h window is the 5 h candle, not a widened 6 h cell)")

# ------------------------------------------------------------------------------------------------------ 2 independent
hr("2. INDEPENDENT COMPUTATION OF THE HEADLINE (raw history files only; no engine.panel, no cell.py, own fee rounding)")
mk = {}
with open(DATA / "meta" / "panel" / "history" / "markets.jsonl", encoding="utf-8") as f:
    for ln in f:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("id") not in mk and isinstance(r.get("m"), dict):
            mk[r["id"]] = r
indep = collections.defaultdict(list)
seen_ids = set()
for fp in hist_files:
    with open(fp, encoding="utf-8") as f:
        for ln in f:
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            mid = r.get("id")
            m = mk.get(mid)
            if not m or mid in seen_ids:
                continue
            seen_ids.add(mid)
            mm = m["m"]
            if mm.get("series") != NG or (mm.get("strike") or {}).get("type") != "greater":
                continue
            if m.get("res") not in (0, 1, 0.0, 1.0):
                continue
            close = mm["close"]
            target = close - 6 * 3600
            for row in r.get("c") or []:
                if row[0] == target:
                    yb, ya = row[1], row[2]
                    if yb is None or ya is None or not (0 < yb < ya < 1):
                        break
                    if round((ya - yb) * 100.0, 6) > 5.0 + 1e-9:
                        break
                    mid_c = (yb + ya) * 50.0
                    if not (75.0 - 1e-9 <= mid_c < 90.0 - 1e-9):
                        break
                    mult = (mm.get("fee") or [None, 1.0])[1]
                    mult = 1.0 if mult is None else mult
                    fee100 = math.ceil(0.07 * mult * 100 * ya * (1 - ya) * 100 - 1e-9) / 100.0
                    indep[(mm["event"], close)].append((float(m["res"]) - ya - fee100 / 100.0) * 100.0)
                    break
dayv = collections.defaultdict(list)
for (ev, close), nets in indep.items():
    dayv[utc(close, "%Y-%m-%d")].append(statistics.fmean(nets))
iv = [statistics.fmean(dayv[d]) for d in sorted(dayv)]
n_i = len(iv)
m_i = statistics.fmean(iv)
t_i = m_i / (statistics.stdev(iv) / math.sqrt(n_i))
p(f"independent: days {n_i}, mean {m_i:+.4f}c, t {t_i:.4f}, losing days {sum(1 for v in iv if v < 0)}")
p(f"cell.py    : days {C0_POOL['n']}, mean {C0_POOL['mean']:+.4f}c, t {C0_POOL['t']:.4f}, losing days {C0_POOL['lost']}")
dd = {d: v for d, v in C0_DAYS}
maxdiff = max(abs(dd[d] - statistics.fmean(dayv[d])) for d in dayv) if set(dd) == set(dayv) else float("nan")
p(f"same set of days: {set(dd) == set(dayv)}; max |per-day difference| {maxdiff:.6f}c; |mean difference| {abs(m_i - C0_POOL['mean']):.6f}c")
INDEP_OK = set(dd) == set(dayv) and maxdiff < 0.005 and abs(m_i - C0_POOL["mean"]) < 0.005
p(f"independent computation agrees to 0.005c: {INDEP_OK}")

# ------------------------------------------------------------------------------------------------------ 3 C0 listing
hr("3. C0 PER DAY (KXNATGASD, YES 75-90c, 6 h before the close, spread <= 5c)  [descriptive, not looks]")
p("date        wd  close   quote   ET quote  rungs  mean mid  YES hit    net/event   note")
c0_rows = []
for e in C0_EV:
    wd = time.gmtime(e["close"]).tm_wday
    qts = e["close"] - 6 * 3600
    note = RELEASE_EXCEPTIONS.get(e["day"], "")
    c0_rows.append({"day": e["day"], "wd": wd, "net": e["net"], "edt": e["close"] < DST_END, "close": e["close"]})
    p(f"{e['day']}  {WD[wd]}  {utc(e['close'], '%H:%MZ')}  {utc(qts, '%H:%MZ')}  {et_hour_str(qts):>8}  {e['rungs']:>5}  {e['mid']:>7.1f}c  "
      f"{e['hit']:>6.2f}   {e['net']:>+8.2f}c   {note}")
ordered = sorted((r["net"] for r in c0_rows), reverse=True)
top3 = sum(ordered[:3])
tot = sum(ordered)
top3_share = top3 / tot if tot > 0 else None
p("")
p(srow("C0 (as cell.py, by close day)", summ([v for _, v in C0_DAYS])))
p(f"halves (time order): {fc(C0_POOL['h1'])} / {fc(C0_POOL['h2'])}")
p(f"best 3 days sum {top3:+.1f}c of total {tot:+.1f}c = {top3_share:.2%}; mean without the best 3 days {statistics.fmean(ordered[3:]):+.2f}c "
  f"(n {len(ordered) - 3}); median day {statistics.median(ordered):+.2f}c; days with net >= +5c: {sum(1 for v in ordered if v >= 5)} of {len(ordered)}")
rng = random.Random(SEED)
vals = [r["net"] for r in sorted(c0_rows, key=lambda r: r["day"])]
bs = sorted(statistics.fmean(rng.choices(vals, k=len(vals))) for _ in range(NPERM))
p(f"day bootstrap ({NPERM}, seed {SEED}) 90% interval of the mean: [{bs[int(0.05 * NPERM)]:+.2f}c, {bs[int(0.95 * NPERM) - 1]:+.2f}c]")
# calibration of the cell and integrity check against the print
rungs_all = [r for rec in C0_PICK.values() for r in rec["rows"] if BAND[0] - 1e-9 <= (r["yb"] + r["ya"]) * 50 < BAND[1] - 1e-9
             and round((r["ya"] - r["yb"]) * 100, 6) <= 5 + 1e-9]
hit = statistics.fmean(r["pay"] for r in rungs_all)
mid_m = statistics.fmean((r["yb"] + r["ya"]) / 2 for r in rungs_all)
ask_m = statistics.fmean(r["ya"] for r in rungs_all)
p(f"rung level ({len(rungs_all)} rungs): YES hit {hit:.4f} vs mean mid {mid_m:.4f} vs mean ask {ask_m:.4f}; gross (hit - ask) {100 * (hit - ask_m):+.2f}c; "
  f"hit - mid {100 * (hit - mid_m):+.2f}c; mean half-spread {50 * statistics.fmean(r['ya'] - r['yb'] for r in rungs_all):.2f}c")
bad = 0
for (s_, ev), rec in C0_PICK.items():
    pr = PRINTS.get(ev)
    if not pr:
        continue
    for r in rec["rows"]:
        if r["floor"] is not None and ((pr["v"] > r["floor"]) != (r["pay"] == 1.0)):
            bad += 1
p(f"integrity: rungs of the C0 events whose settled result disagrees with the settlement print (res 1 iff print > floor): {bad}")
losing = [(r["day"], WD[r["wd"]], round(r["net"], 2)) for r in c0_rows if r["net"] < 0]
p(f"losing days: {losing}")
for day_ in [r["day"] for r in c0_rows if r["net"] < 0]:
    for (s_, ev), rec in C0_PICK.items():
        if utc(rec["close"], "%Y-%m-%d") != day_:
            continue
        p(f"  rungs of the cell on losing day {day_} (strike floor, bid, ask, spread, traded in the hour, YES result):")
        for r in sorted(rec["rows"], key=lambda r: r["floor"]):
            if round((r["ya"] - r["yb"]) * 100, 6) <= 5 + 1e-9 and BAND[0] - 1e-9 <= (r["yb"] + r["ya"]) * 50 < BAND[1] - 1e-9:
                p(f"    {r['floor']:.3f}  bid {r['yb']:.2f}  ask {r['ya']:.2f}  spread {round((r['ya'] - r['yb']) * 100):d}c  volume in the hour {r['volh'] or 0:g}  result {int(r['pay'])}")
# which C0 days survive the 3c cap, and what the cap does to the two losing days
_cap3 = {e["day"]: e for e in ev_net(C0_PICK, BAND, "yes", 3.0)}
p(f"days left by the 3c cap: {len(_cap3)} of {len(c0_rows)}")
for r in c0_rows:
    if r["net"] < 0:
        e3_ = _cap3.get(r["day"])
        p(f"  losing day {r['day']} under the 3c cap: " + ("removed (no rung of the cell has a spread of 3c or less)" if e3_ is None else
          f"kept with {e3_['rungs']} rung(s), net {e3_['net']:+.2f}c"))


def cp_upper(k, n, conf):
    """Exact Clopper-Pearson one-sided upper limit of a proportion with k events in n."""
    return 1.0 if k >= n else float(sps.beta.ppf(conf, k + 1, n - k))


def breakeven(vals, label):
    w = [v for v in vals if v >= 0]
    l = [v for v in vals if v < 0]
    k, n = len(l), len(vals)
    W = statistics.fmean(w) if w else None
    L = statistics.fmean(l) if l else None
    be = (W / (W - L)) if (W is not None and L is not None) else None
    p(f"  {label}: {n} days, {k} losing ({k / n:.1%}); mean winning day {fc(W)}, mean losing day {fc(L)}; "
      f"break-even losing share {('n/a' if be is None else format(be, '.1%'))}; Clopper-Pearson upper limit of the losing share: "
      f"90% one-sided {cp_upper(k, n, 0.90):.1%}, 95% one-sided {cp_upper(k, n, 0.95):.1%}")
    return be


p("")
p("P2 (post-hoc, descriptive) break-even arithmetic of the short tail:")
BE5 = breakeven([r["net"] for r in c0_rows], "C0 (spread <= 5c)")
_w = [r["net"] for r in c0_rows if r["net"] >= 0]
p(f"  the {len(_w)} winning days range {min(_w):+.2f}c to {max(_w):+.2f}c; the single-rung days (one rung in the band) are worth {statistics.fmean([e['net'] for e in C0_EV if e['rungs'] == 1]):+.2f}c "
  f"({sum(1 for e in C0_EV if e['rungs'] == 1)} days)")

# ------------------------------------------------------------------------------------------------------ 4 (a)
hr("4. (a) CLOCK-HOUR ARTEFACT: weekday split, Thursday vs the rest, DST regime, neighbours")
byw = collections.defaultdict(list)
for r in c0_rows:
    byw[r["wd"]].append(r["net"])
p("a1. C0 days by weekday (n is small: say so; t shown only for n >= 3 and not used for n < 8):")
for w in sorted(byw):
    look("a1", ("NG", "yes", "75-90", 6, 5, f"weekday={WD[w]}"))
    s = summ(byw[w])
    p("  " + srow(f"{WD[w]}", s, 6) + ("   (n < 8: not used)" if s["n"] < 8 else ""))
thu = [r["net"] for r in c0_rows if r["wd"] == 3]
non = [r["net"] for r in c0_rows if r["wd"] != 3]
look("a1", ("NG", "yes", "75-90", 6, 5, "Thu"))
look("a1", ("NG", "yes", "75-90", 6, 5, "nonThu"))
sT, sN = summ(thu), summ(non)
p("  " + srow("Thursday (EIA 10:30 ET print)", sT, 30))
p("  " + srow("not Thursday (Mon/Tue/Wed)", sN, 30))
diff_obs = sT["mean"] - sN["mean"]
rng = random.Random(SEED)
allv = [r["net"] for r in c0_rows]
kk = 0
for _ in range(NPERM):
    idx = rng.sample(range(len(allv)), len(thu))
    sel = set(idx)
    a = statistics.fmean(allv[i] for i in idx)
    b = statistics.fmean(allv[i] for i in range(len(allv)) if i not in sel)
    if a - b >= diff_obs - 1e-12:
        kk += 1
p_thu = (kk + 1) / (NPERM + 1)
p(f"  Thursday minus non-Thursday {diff_obs:+.2f}c; one-sided permutation p {p_thu:.4f} ({NPERM} label shuffles over the {len(allv)} days, seed {SEED})")
A1_KILL_I = (sN["mean"] >= 5.0 and sN["t"] is not None and sN["t"] >= 2.0)
A1_KILL_II = p_thu > 0.10
A1_SUPPORT = p_thu <= 0.10 and (sN["t"] is None or sN["t"] < 2.0)
p(f"  pre-registered a1 reading: kill (i) non-Thursday alone mean >= +5c and t >= 2: {A1_KILL_I}; kill (ii) Thursday not above non-Thursday (p > 0.10): {A1_KILL_II}; "
  f"supports Thursday/EIA (p <= 0.10 and non-Thursday t < 2): {A1_SUPPORT}")
thu2 = [r["net"] for r in c0_rows if r["wd"] == 3 and r["day"] != "2026-11-12"]
look("a1", ("NG", "yes", "75-90", 6, 5, "Thu_excl_1112"))
p("  " + srow("Thursdays excl. 2026-11-12 (info)", summ(thu2), 30) + "   [sensitivity, not part of a rule]")
p("")
p("a2. DST regime of the same cell (same ET clock hour 11:00 ET; different UTC hour):")
edt = [r["net"] for r in c0_rows if r["edt"]]
est = [r["net"] for r in c0_rows if not r["edt"]]
look("a2", ("NG", "yes", "75-90", 6, 5, "EDT"))
look("a2", ("NG", "yes", "75-90", 6, 5, "EST"))
sE, sS = summ(edt), summ(est)
p("  " + srow("closes 21:00Z (EDT), quote 15:00Z", sE, 36))
p("  " + srow("closes 22:00Z (EST), quote 16:00Z", sS, 36))
A2_16Z_ONLY = sE["n"] >= 5 and sE["mean"] <= 2.0
p(f"  pre-registered a2 reading: '16:00Z days only' (EDT n >= 5 and EDT mean <= +2c): {A2_16Z_ONLY}; "
  f"'rests on outliers' (best 3 days > half of the sum): {top3_share is not None and top3_share > 0.5} (share {top3_share:.2%})")
p("")
p("a3. Neighbours: the same cell at other hours before the close, same method (also in d3). UTC reading on 22:00Z-close days in brackets:")
NEIGH = {}
for H in (4, 5, 7, 8):
    look("a3", ("NG", "yes", "75-90", H, 5, "all"))
    ev_h = ev_net(picks_at(NG, H=H), BAND, "yes")
    ps, _ = pool_summary(ev_h)
    NEIGH[H] = ps
    utcs = f"{(22 - H):02d}:00Z"
    p("  " + srow(f"H = {H} h before close ({utcs} on EST days)", ps, 40) + f"  halves {fc(ps['h1'])} / {fc(ps['h2'])}")

p("")
p("a3b. The same neighbours on C0's own 36 days only, and the lead's literal UTC hours on those days:")
C0_DAYSET0 = {r["day"] for r in c0_rows}


def restrict(picks, days):
    return {k: v for k, v in picks.items() if utc(v["close"], "%Y-%m-%d") in days}


for H in (4, 5, 7, 8):
    look("a3b", ("NG", "yes", "75-90", H, 5, "C0 days"))
    ps, _ = pool_summary(ev_net(restrict(picks_at(NG, H=H), C0_DAYSET0), BAND, "yes"))
    p("  " + srow(f"H = {H} on C0's days", ps, 30) + f"  halves {fc(ps['h1'])} / {fc(ps['h2'])}")
for U in (15, 16, 17, 18):
    look("a3b", ("NG", "yes", "75-90", f"{U}:00Z literal", 5, "C0 days"))
    pk = restrict(picks_at(NG, rule=lambda close, U=U: et_date_start(close) + U * 3600), C0_DAYSET0)
    ps, _ = pool_summary(ev_net(pk, BAND, "yes"))
    hs = collections.Counter(round((rec["close"] - rec["ts"]) / 3600.0, 2) for rec in pk.values())
    p("  " + srow(f"literal {U}:00Z on C0's days", ps, 30) + "  hours before close: " + ", ".join(f"{k:g} x{v}" for k, v in sorted(hs.items())))

# ------------------------------------------------------------------------------------------------------ 5 (b)
hr("5. (b) STALE OR WIDE CANDLE CLOSE")
cens = collections.Counter()
band_sp = collections.Counter()
band_traded = collections.Counter()
onesided_near = []
n_ev_frames = 0
for ev, rec in IDX[NG].items():
    rows = rec["frames"].get(rec["close"] - 6 * 3600)
    if not rows:
        continue
    n_ev_frames += 1
    for r in rows:
        yb, ya = r["yb"], r["ya"]
        cens["rungs"] += 1
        if yb is not None and ya is not None and yb >= ya:
            cens["locked/crossed"] += 1
        elif valid(r):
            cens["two-sided (0<yb<ya<1)"] += 1
            mid = (yb + ya) * 50
            sp = round((ya - yb) * 100, 6)
            if BAND[0] - 1e-9 <= mid < BAND[1] - 1e-9:
                cens["two-sided in 75-90 band"] += 1
                band_sp["1c or less" if sp <= 1 + 1e-9 else "2c" if sp <= 2 + 1e-9 else "3c" if sp <= 3 + 1e-9 else "4c" if sp <= 4 + 1e-9
                        else "5c" if sp <= 5 + 1e-9 else "over 5c"] += 1
                v = r["volh"]
                band_traded["traded in the hour" if (v or 0) > 0 else "no trade in the hour"] += 1
        else:
            has_bid = yb is not None and yb > 0
            has_ask = ya is not None and ya < 1
            k = "no bid, ask only" if has_ask and not has_bid else "bid only, no ask" if has_bid and not has_ask else "no quote at all/edge"
            cens["one-sided: " + k] += 1
            ref = r["last"] if r["last"] is not None else (yb if has_bid else ya)
            if ref is not None and 0.70 <= ref <= 0.95:
                cens["  of which price/last in 70-95c: " + k] += 1
p(f"b1. census at H = 6 over all {n_ev_frames} KXNATGASD events with a frame (not only C0's days):")
for k in ("rungs", "two-sided (0<yb<ya<1)", "two-sided in 75-90 band", "one-sided: bid only, no ask", "  of which price/last in 70-95c: bid only, no ask",
          "one-sided: no bid, ask only", "  of which price/last in 70-95c: no bid, ask only", "locked/crossed", "one-sided: no quote at all/edge"):
    p(f"  {k:<60} {cens.get(k, 0):>6}")
p("  spread of the two-sided rungs in the 75-90 band (cents; each rung in one bucket): " +
  ", ".join(f"{k} {band_sp[k]}" for k in ("1c or less", "2c", "3c", "4c", "5c", "over 5c")))
p("  trade in the candle hour for those rungs: " + ", ".join(f"{k} {band_traded[k]}" for k in sorted(band_traded)))
p("")
p("b2. C0 with a spread cap (cell.py --max-spread):")
SP = {}
for cap in (2.0, 3.0, 5.0, 8.0, 100.0):
    if cap != 5.0:
        look("b2", ("NG", "yes", "75-90", 6, cap, "all"))
    ev_c = ev_net(C0_PICK, BAND, "yes", cap)
    ps, _ = pool_summary(ev_c)
    SP[cap] = ps
    p("  " + srow(f"max spread {cap:g}c", ps, 24) + f"  rungs {sum(e['rungs'] for e in ev_c)}  halves {fc(ps['h1'])} / {fc(ps['h2'])}")
for cap in (2.0, 3.0):
    ev_c = ev_net(C0_PICK, BAND, "yes", cap)
    vals_c = [v for _, v in cell.by_day(ev_c)]
    k, n = sum(1 for v in vals_c if v < 0), len(vals_c)
    Wc = statistics.fmean(vals_c)
    Lc = statistics.fmean([r["net"] for r in c0_rows if r["net"] < 0])
    p(f"  P2 spread cap {cap:g}c: {k} losing of {n}; Clopper-Pearson upper limit of the losing share 90% {cp_upper(k, n, 0.90):.1%}, 95% {cp_upper(k, n, 0.95):.1%}; "
      f"break-even share if a losing day costs the 5c cell's mean loss {fc(Lc)}: {Wc / (Wc - Lc):.1%}; if it costs the worst single-rung loss -85c: {Wc / (Wc + 85.0):.1%}")
p("")
p("b2'. the same 3c cap through cell.py itself (study, --max-spread 3), verdict line whole:")
look("b2", ("NG", "yes", "75-90", 6, 3.0, "all"))
res_3c = cell.study(str(DATA), [NG], BAND, "yes", (5.5, 6.5), 3.0, (1.0, 2.0, 3.0, 6.0), ["KXWTI"], tried())
p(f"**Verdict (pool by close day): {res_3c['verdict']}.**")
assert abs(res_3c["pool"]["mean"] - SP[3.0]["mean"]) < 1e-9
p("")
p("b3. C0 by whether the rung traded in its candle hour (volh > 0) vs not:")
for lab, flt in (("rungs traded in the hour", lambda r: (r["volh"] or 0) > 0), ("rungs with no trade in the hour", lambda r: (r["volh"] or 0) <= 0)):
    look("b3", ("NG", "yes", "75-90", 6, 5, lab))
    pk = picks_at(NG, H=6, rowfilter=flt)
    ev_c = ev_net(pk, BAND, "yes")
    ps, _ = pool_summary(ev_c)
    SP[lab] = ps
    p("  " + srow(lab, ps, 34) + f"  rungs {sum(e['rungs'] for e in ev_c)}")
B_ART = (SP[3.0]["mean"] < 3.0 or (SP[3.0]["t"] is None or SP[3.0]["t"] < 1.5)) or (SP["rungs traded in the hour"]["mean"] is None or SP["rungs traded in the hour"]["mean"] < 3.0)
B_SURVIVES = (SP[3.0]["mean"] >= 8.0 and SP[3.0]["t"] is not None and SP[3.0]["t"] >= 2.0 and SP["rungs traded in the hour"]["mean"] is not None
              and SP["rungs traded in the hour"]["mean"] >= 8.0)
p(f"pre-registered b reading: quote artefact CONFIRMED (3c mean < +3c or t < 1.5, or traded subset < +3c): {B_ART}; "
  f"artefact KILLED (3c mean >= +8c and t >= 2 and traded subset >= +8c): {B_SURVIVES}")

p("")
p("b4. (descriptive, one look) rungs at H = 6 with a bid of 70-95c and NO ask (not buyable): YES hit rate vs mean bid:")
look("b4", ("NG", "bid-only 70-95c", 6))
bo = []
for ev, rec in IDX[NG].items():
    for r in rec["frames"].get(rec["close"] - 6 * 3600, []):
        yb, ya = r["yb"], r["ya"]
        if yb is not None and yb > 0 and (ya is None or ya >= 1) and 0.70 <= yb <= 0.95 and r["pay"] is not None:
            bo.append((ev, yb, r["pay"]))
if bo:
    evs_bo = collections.defaultdict(list)
    for ev, yb, pay in bo:
        evs_bo[ev].append((yb, pay))
    p(f"  {len(bo)} rungs on {len(evs_bo)} events: mean bid {statistics.fmean(x[1] for x in bo):.4f}, YES hit {statistics.fmean(x[2] for x in bo):.4f}; "
      f"events where at least one such rung lost: {sum(1 for v in evs_bo.values() if any(pay == 0.0 for _, pay in v))}")
    nets_bo = [statistics.fmean([(pay - yb) * 100 for yb, pay in v]) for v in evs_bo.values()]
    p(f"  (gross, before fee) a buyer filled at the bid would have made {statistics.fmean(nets_bo):+.2f}c per contract per event on those rungs; not buyable at the bid, shown only to see whether the unbuyable neighbours were also cheap")

# ------------------------------------------------------------------------------------------------------ 6 (c)
hr("6. (c) THE MIRROR AND THE NEIGHBOURING BANDS (natgas, H = 6, spread <= 5c): the 12-cell grid")
BANDS = [(0, 10), (10, 25), (25, 50), (50, 75), (75, 90), (90, 100)]
GRID = {}
p(f"{'side':<4} {'YES-mid band':<12} {'n days':>6} {'mean':>9} {'sd':>8} {'t':>6} {'p2':>7} {'losing':>6} {'worst':>9}  halves")
for side in ("yes", "no"):
    for b in BANDS:
        key = ("NG", side, f"{b[0]}-{b[1]}", 6, 5, "all")
        if not (side == "yes" and b == (75, 90)):
            look("c", key)
        ev_c = ev_net(C0_PICK, (float(b[0]), float(b[1])), side)
        ps, _ = pool_summary(ev_c)
        GRID[(side, b)] = ps
        tag = "  <- C0" if (side == "yes" and b == (75, 90)) else ("  <- the mirror in cell.py" if (side == "no" and b == (10, 25)) else "")
        p(f"{side:<4} {str(b[0]) + '-' + str(b[1]) + 'c':<12} {ps['n']:>6} {fc(ps['mean']):>9} {fc(ps['sd'], '{:.1f}c'):>8} {ft(ps['t']):>6} "
          f"{('n/a' if ps['p'] is None else format(ps['p'], '.4f')):>7} {ps['lost']:>6} {fc(ps['worst'], '{:+.1f}c'):>9}  {fc(ps['h1'])} / {fc(ps['h2'])}"
          + ("  (n<10: not used)" if ps["n"] < 10 else "") + tag)
usable = {k: v for k, v in GRID.items() if v["n"] >= 10 and v["t"] is not None}
ranked = sorted(usable.items(), key=lambda kv: -kv[1]["t"])
c0_rank = [i for i, (k, _) in enumerate(ranked, 1) if k == ("yes", (75, 90))]
p(f"cells with n >= 10: {len(usable)} of 12; C0 ranks {c0_rank[0] if c0_rank else 'n/a'} by t; cells with |t| >= 2 (n >= 10): " +
  (", ".join(f"{k[0]} {k[1][0]}-{k[1][1]}c t {v['t']:+.2f}" for k, v in usable.items() if abs(v["t"]) >= 2) or "none"))


def gm(side, b):
    v = GRID.get((side, b))
    return None if v is None or v["n"] < 10 else v["mean"]


yes_cells = [(b, gm("yes", b)) for b in BANDS if gm("yes", b) is not None]
no_cells = [(b, gm("no", b)) for b in BANDS if gm("no", b) is not None]
centre_low = (len(yes_cells) >= 3 and len(no_cells) >= 3 and all(v > 0 for _, v in yes_cells) and all(v < 0 for _, v in no_cells)
              and gm("yes", (50, 75)) is not None and gm("yes", (75, 90)) is not None and gm("yes", (50, 75)) >= gm("yes", (75, 90)))
width = gm("yes", (75, 90)) is not None and gm("yes", (75, 90)) > 0 and gm("no", (10, 25)) is not None and gm("no", (10, 25)) > 0
flb = width and gm("yes", (10, 25)) is not None and gm("yes", (10, 25)) < 0
p(f"pre-registered patterns (cells with n >= 10 only): centre-low {centre_low}; width error (YES 75-90 > 0 and NO 10-25 > 0) {width}; "
  f"favourite-longshot (width and YES 10-25 < 0) {flb}")


def other_sig(pred):
    return any(k != ("yes", (75, 90)) and v["t"] is not None and abs(v["t"]) >= 2 and pred(k, v) for k, v in usable.items())


# a second cell with |t| >= 2 whose sign the pattern predicts
pat_other = ((centre_low and other_sig(lambda k, v: (k[0] == "yes" and v["mean"] > 0) or (k[0] == "no" and v["mean"] < 0)))
             or (width and other_sig(lambda k, v: (k[0] == "no" and k[1] == (10, 25) and v["mean"] > 0)))
             or (flb and other_sig(lambda k, v: (k[0] == "yes" and k[1] == (10, 25) and v["mean"] < 0)
                                   or (k[0] == "no" and k[1] == (10, 25) and v["mean"] > 0))))
C_OK = (centre_low or width or flb) and pat_other
p(f"another cell with n >= 10 and |t| >= 2 with the sign the fitting pattern predicts: {pat_other}; (c) pattern fits and C0 is not alone: {C_OK}")

# ------------------------------------------------------------------------------------------------------ 7 (d)
hr("7. (d) PLACEBOS BY CLOCK AND THE MULTIPLE-COMPARISON NULL")
p("d1. Same-clock siblings, YES 75-90c, H = 6 by cell.py's own collector (newest frame in 5.5-6.5 h), spread <= 5c, by event:")
sib_picks = cell.collect(FRAMES, RES, SIBLINGS, {"H6": (5.5, 6.5)})["H6"]
sib_ev_all = []
for s in SIBLINGS:
    look("d1", (s, "yes", "75-90", 6, 5, "all"))
    evs = [e for e in cell.events_of(sib_picks, BAND, "yes", 5.0) if e["series"] == s]
    sib_ev_all += evs
    st = summ([e["net"] for e in evs])
    h1, h2 = cell.halves([e["net"] for e in evs])
    cl = collections.Counter(utc(sib_picks[(s, e["event"])]["close"], "%H:%MZ") for e in evs)
    p("  " + srow(s, st, 12) + f"  halves {fc(h1)} / {fc(h2)}  closes " + ", ".join(f"{k} x{v}" for k, v in sorted(cl.items())))
look("d1", ("siblings-pool", "yes", "75-90", 6, 5, "by close day"))
sib_pool, _ = pool_summary(sib_ev_all)
p("  " + srow("four siblings pooled by close day", sib_pool, 34) + f"  halves {fc(sib_pool['h1'])} / {fc(sib_pool['h2'])}")
p(f"**{verdict_line(sib_ev_all)}**")
SIB_FUNDWIDE = sib_pool["mean"] is not None and sib_pool["mean"] >= 5.0 and sib_pool["t"] is not None and sib_pool["t"] >= 2.0
p(f"siblings turn this into a fund-wide 11:00 ET fact (mean >= +5c and t >= 2): {SIB_FUNDWIDE}")
p("")
p("d2. Other clocks (apart, never pooled), YES 75-90c, spread <= 5c, by event. (i) quote at 11:00 ET of the close's ET calendar day, (ii) the literal 16:00Z candle:")


for s in OTHER_CLOCK:
    cl = collections.Counter(utc(rec["close"], "%H:%MZ") for rec in IDX[s].values())
    for lab, rule in (("(i) 11:00 ET", rule_et11), ("(ii) 16:00Z", rule_16z)):
        look("d2", (s, "yes", "75-90", lab, 5, "all"))
        pk = picks_at(s, rule=rule)
        evs = ev_net(pk, BAND, "yes")
        st = summ([e["net"] for e in evs])
        h1, h2 = cell.halves([e["net"] for e in evs])
        hs = collections.Counter(round((rec["close"] - rec["ts"]) / 3600.0, 2) for rec in pk.values())
        p("  " + srow(f"{s} {lab}", st, 30) + f"  halves {fc(h1)} / {fc(h2)}  hours before close: " + ", ".join(f"{k:g} x{v}" for k, v in sorted(hs.items())[:4]))
    p(f"     {s} closes: " + ", ".join(f"{k} x{v}" for k, v in sorted(cl.items())))
p("  (KXAAAGASD and KXDIESELD are price-index ladders, a different mechanism, shown for completeness; KXWTI settles 2:30 PM ET.)")
p("")
p("d3. Natgas YES 75-90c, spread <= 5c, by hours before the close (H = 1..12), ET clock of the quote beside it:")
HOURS = list(range(1, 13))
PERH = {}
for H in HOURS:
    if H != 6:
        look("d3", ("NG", "yes", "75-90", H, 5, "all"))
    ev_h = ev_net(picks_at(NG, H=H), BAND, "yes")
    PERH[H] = {e["day"]: e["net"] for e in ev_h}
CP_ALL = cell.collect(FRAMES, RES, [NG], {f"x{H}": (H - 0.5, H + 0.5) for H in HOURS})
for H in HOURS:  # cross-check with cell.py's collector for every hour (newest frame in H +/- 0.5 = the exact candle)
    cev = cell.events_of(CP_ALL[f"x{H}"], BAND, "yes", 5.0)
    assert [round(e["net"], 9) for e in cev] == [round(e["net"], 9) for e in ev_net(picks_at(NG, H=H), BAND, "yes")], f"collector mismatch at H={H}"
p("  (every hour's cell below equals cell.py's own collector for the window H +/- 0.5: checked by assertion)")
OBS = {}
rows_h = []
for H in HOURS:
    vals_h = [PERH[H][d] for d in sorted(PERH[H])]
    OBS[H] = summ(vals_h)
t_by = {H: OBS[H]["t"] for H in HOURS}
rank_t = sorted(HOURS, key=lambda H: -(t_by[H] if t_by[H] is not None else -99))
rank_m = sorted(HOURS, key=lambda H: -(OBS[H]["mean"] if OBS[H]["mean"] is not None else -99))
for H in HOURS:
    s = OBS[H]
    p(f"  H {H:>2}  quote {'17:00 ET - ' + str(H) + ' h':<15} n {s['n']:>3}  mean {fc(s['mean']):>9}  sd {fc(s['sd'], '{:.1f}c'):>8}  t {ft(s['t']):>6}  "
      f"p2 {('n/a' if s['p'] is None else format(s['p'], '.4f')):>6}  losing {s['lost']:>2}  worst {fc(s['worst'], '{:+.1f}c'):>9}" + ("   <- 6 h" if H == 6 else ""))
p(f"  rank of H = 6 by t among the 12 hours: {rank_t.index(6) + 1} of 12 (t order {rank_t}); by mean: {rank_m.index(6) + 1} of 12 (mean order {rank_m})")
p(f"  hours with t >= 2: {[H for H in HOURS if t_by[H] is not None and t_by[H] >= 2]}; hours with t <= -2: {[H for H in HOURS if t_by[H] is not None and t_by[H] <= -2]}")
# permutation null: shuffle each day's observed hourly nets across that day's observed hour labels
days_all = sorted({d for H in HOURS for d in PERH[H]})
day_lab = {d: [H for H in HOURS if d in PERH[H]] for d in days_all}
day_val = {d: [PERH[H][d] for H in day_lab[d]] for d in days_all}
rng = random.Random(SEED)
ge_t6 = ge_max = 0
t6_obs = t_by[6]
max_obs = max(t for t in t_by.values() if t is not None)
perm_max_list = []
perm_max_mean = []
for _ in range(NPERM):
    buckets = {H: [] for H in HOURS}
    for d in days_all:
        v = day_val[d][:]
        rng.shuffle(v)
        for H, x in zip(day_lab[d], v):
            buckets[H].append(x)
    mx = -1e9
    mxm = -1e9
    for H in HOURS:
        b = buckets[H]
        if len(b) >= 3:
            mean_b = statistics.fmean(b)
            if mean_b > mxm:
                mxm = mean_b
            sd = statistics.stdev(b)
            if sd > 0:
                t = mean_b / (sd / math.sqrt(len(b)))
                if t > mx:
                    mx = t
    perm_max_mean.append(mxm)
    perm_max_list.append(mx)
    if mx >= t6_obs - 1e-12:
        ge_t6 += 1
    if mx >= max_obs - 1e-12:
        ge_max += 1
p_fw = (ge_t6 + 1) / (NPERM + 1)
p_fw_max = (ge_max + 1) / (NPERM + 1)
pm = sorted(perm_max_list)
p(f"  permutation null ({NPERM} within-day shuffles of the hourly nets across hour labels, seed {SEED}; {len(days_all)} days with any hour):")
p(f"    max over 12 hours of t under the null: median {pm[NPERM // 2]:.2f}, 90th pct {pm[int(0.9 * NPERM)]:.2f}, 95th pct {pm[int(0.95 * NPERM)]:.2f}, 99th pct {pm[int(0.99 * NPERM)]:.2f}")
p(f"    family-wise p that the best of 12 hours reaches t(6 h) = {t6_obs:.2f}: {p_fw:.4f}; reaches the observed best t = {max_obs:.2f}: {p_fw_max:.4f}")
bonf12 = min(1.0, 12 * OBS[6]["p"])
p(f"    Bonferroni over 12 hours of the two-sided t p at 6 h ({OBS[6]['p']:.5f} x 12): {bonf12:.4f}")
mean6 = OBS[6]["mean"]
ge_m = sum(1 for x in perm_max_mean if x >= mean6 - 1e-12)
p_fw_mean = (ge_m + 1) / (NPERM + 1)
pmm = sorted(perm_max_mean)
p(f"  P3 (post-hoc, same shuffles, statistic = mean net): max over 12 hours of the mean under the null: median {pmm[NPERM // 2]:+.2f}c, 90th pct "
  f"{pmm[int(0.9 * NPERM)]:+.2f}c, 95th pct {pmm[int(0.95 * NPERM)]:+.2f}c, 99th pct {pmm[int(0.99 * NPERM)]:+.2f}c; family-wise p that the best of 12 "
  f"reaches the observed 6 h mean {mean6:+.2f}c: {p_fw_mean:.4f}")
D3_OK = p_fw <= 0.05 and all(NEIGH[h]["t"] is not None and abs(NEIGH[h]["t"]) < 2 for h in (5, 7))
p(f"    pre-registered d3: 6 h special (p <= 0.05 and |t| < 2 at 5 h and 7 h): {D3_OK}   [5 h t {ft(NEIGH[5]['t'])}, 7 h t {ft(NEIGH[7]['t'])}]")

p("")
p("P1 (post-hoc) calibrated-null simulation: if the ladder were exactly calibrated at the mid, one uniform U per day gives all nested rungs' outcomes")
p("  (YES wins on rung j iff U < mid_j); day net as scored (ask + fee); 10000 draws of the whole set of days, seed %d. Observed vs null:" % SEED)
import bisect  # noqa: E402


def day_models(H, band=BAND, side="yes", cap=5.0):
    out = []
    for (s_, ev), rec in picks_at(NG, H=H).items():
        rr = [r for r in rec["rows"] if round((r["ya"] - r["yb"]) * 100, 6) <= cap + 1e-9 and band[0] - 1e-9 <= (r["yb"] + r["ya"]) * 50 < band[1] - 1e-9]
        if not rr:
            continue
        rr = sorted(rr, key=lambda r: -(r["yb"] + r["ya"]))  # highest mid first
        mids = [(r["yb"] + r["ya"]) / 2.0 for r in rr]
        if side == "yes":
            cost = [r["ya"] + cell.fee_per_contract(r["ya"], r["mult"]) for r in rr]
        else:
            cost = [(1.0 - r["yb"]) + cell.fee_per_contract(1.0 - r["yb"], r["mult"]) for r in rr]
        r_ = len(rr)
        # k = number of rungs (the k highest mids) on which YES wins
        if side == "yes":
            net_k = [statistics.fmean([((1.0 if j < k else 0.0) - cost[j]) * 100.0 for j in range(r_)]) for k in range(r_ + 1)]
        else:
            net_k = [statistics.fmean([((0.0 if j < k else 1.0) - cost[j]) * 100.0 for j in range(r_)]) for k in range(r_ + 1)]
        out.append((sorted(mids), net_k, r_))
    return out


def sim_cell(dm, seed=SEED):
    rng_ = random.Random(seed)
    means = []
    for _ in range(NPERM):
        tot = 0.0
        for asc, net_k, r_ in dm:
            k = r_ - bisect.bisect_right(asc, rng_.random())
            tot += net_k[k]
        means.append(tot / len(dm))
    return means


SIMP = {}
rng = random.Random(SEED)
for H in HOURS:
    dm = day_models(H)
    obs_vals = [PERH[H][d] for d in sorted(PERH[H])]
    obs_mean = statistics.fmean(obs_vals)
    obs_lost = sum(1 for v in obs_vals if v < 0)
    means, losts = [], []
    for _ in range(NPERM):
        tot, lost = 0.0, 0
        for asc, net_k, r_ in dm:
            u = rng.random()
            k = r_ - bisect.bisect_right(asc, u)
            v = net_k[k]
            tot += v
            if v < 0:
                lost += 1
        means.append(tot / len(dm))
        losts.append(lost)
    ge = sum(1 for m_ in means if m_ >= obs_mean - 1e-12)
    le = sum(1 for l_ in losts if l_ <= obs_lost)
    SIMP[H] = {"n": len(dm), "obs": obs_mean, "null": statistics.fmean(means), "sd": statistics.pstdev(means), "p": (ge + 1) / (NPERM + 1),
               "obs_lost": obs_lost, "null_lost": statistics.fmean(losts), "p_lost": (le + 1) / (NPERM + 1)}
    q = SIMP[H]
    p(f"  H {H:>2}  days {q['n']:>3}  observed mean {fc(q['obs']):>9}  null mean {fc(q['null']):>9} (sd {q['sd']:.2f}c)  P(null mean >= observed) {q['p']:.4f}  "
      f"losing days observed {q['obs_lost']:>2} vs null mean {q['null_lost']:.1f}, P(null <= observed) {q['p_lost']:.4f}" + ("   <- 6 h" if H == 6 else ""))
SIM6 = SIMP[6]
p(f"  H = 6: simulated p {SIM6['p']:.4f}; Bonferroni x12 hours {min(1.0, 12 * SIM6['p']):.4f} (the final-tally multiple is in section 9)")
exc = {H: SIMP[H]["obs"] - SIMP[H]["null"] for H in HOURS}
oth = [exc[H] for H in range(1, 10) if H != 6]
p("  excess over the calibrated null (observed minus null mean) by hour: " + ", ".join(f"H{H} {exc[H]:+.2f}c" for H in HOURS))
p(f"  hours 1-9 other than 6: {sum(1 for x in oth if x > 0)} of {len(oth)} above their null, mean excess {statistics.fmean(oth):+.2f}c (range {min(oth):+.2f}c..{max(oth):+.2f}c); "
  f"6 h excess {exc[6]:+.2f}c; hours 10-12: " + ", ".join(f"{exc[H]:+.2f}c" for H in (10, 11, 12)))
_pl_obs = C0_POOL["lost"] / C0_POOL["n"]
_pl_null = SIM6["null_lost"] / C0_POOL["n"]
p(f"  recorded-book check: the 4 recorded events 12-21..12-24 all won; chance of 4 wins in 4 at the observed losing share {_pl_obs:.1%}: {(1 - _pl_obs) ** 4:.3f}; "
  f"at the calibrated-null losing share {_pl_null:.1%} (null mean {SIM6['null_lost']:.1f} of {C0_POOL['n']}): {(1 - _pl_null) ** 4:.3f}")
p("")
p("P1b (post-hoc) the same calibrated-null simulation on the 12 grid cells of (c) at H = 6 and on the 2c/3c spread-cap cells:")
p(f"{'side':<4} {'band':<9} {'days':>4} {'observed':>10} {'null mean':>10} {'excess':>9} {'null sd':>8} {'P(null>=obs)':>13} {'P(null<=obs)':>13}")
for side in ("yes", "no"):
    for b in BANDS:
        dm = day_models(6, (float(b[0]), float(b[1])), side)
        ms = sim_cell(dm)
        ob = GRID[(side, b)]["mean"]
        ph = (sum(1 for m_ in ms if m_ >= ob - 1e-12) + 1) / (NPERM + 1)
        pl = (sum(1 for m_ in ms if m_ <= ob + 1e-12) + 1) / (NPERM + 1)
        p(f"{side:<4} {str(b[0]) + '-' + str(b[1]) + 'c':<9} {len(dm):>4} {fc(ob):>10} {fc(statistics.fmean(ms)):>10} {fc(ob - statistics.fmean(ms)):>9} {statistics.pstdev(ms):>7.2f}c {ph:>13.4f} {pl:>13.4f}"
          + ("   <- C0" if (side == "yes" and b == (75, 90)) else ""))
for cap in (2.0, 3.0):
    dm = day_models(6, BAND, "yes", cap)
    ms = sim_cell(dm)
    ob = SP[cap]["mean"]
    ph = (sum(1 for m_ in ms if m_ >= ob - 1e-12) + 1) / (NPERM + 1)
    p(f"yes  75-90c cap {cap:g}c: days {len(dm)}, observed {fc(ob)}, null mean {fc(statistics.fmean(ms))}, null sd {statistics.pstdev(ms):.2f}c, P(null >= observed) {ph:.4f}")
p(f"  smallest simulated p over the 12 hours: H {min(SIMP, key=lambda h: SIMP[h]['p'])} at {min(v['p'] for v in SIMP.values()):.4f}; hours with p <= 0.05: "
  f"{[h for h in HOURS if SIMP[h]['p'] <= 0.05]}")

# ------------------------------------------------------------------------------------------------------ 8 (e)
hr("8. (e) THE SETTLEMENT PRINT VS THE LADDER CENTRE")
p("Method: rungs 'greater', two-sided, 0 < yb < ya < 1, spread <= 10c, sorted by strike K; mid = (yb + ya) / 2 = P(settle > K).")
p("  linear: first adjacent pair (K1 < K2) with mid1 >= 0.5 > mid2: m = K1 + (mid1 - 0.5) / (mid1 - mid2) * (K2 - K1).")
p("  logit : m = K1 + logit(mid1) / (logit(mid1) - logit(mid2)) * (K2 - K1).  No bracketing pair = MISSING (no extrapolation).")
p("  d = print - m in cents of the underlying; print = panel.prints(data)[event]['v'] (the venue's expiration value).")


def ladder_rungs(rows, spread_cap=10.0):
    return sorted((r["floor"], (r["yb"] + r["ya"]) / 2.0, r) for r in rows
                  if valid(r) and r["floor"] is not None and round((r["ya"] - r["yb"]) * 100, 6) <= spread_cap + 1e-9)


def ladder_median(rr, method="linear"):
    for (k1, m1, _), (k2, m2, _) in zip(rr, rr[1:]):
        if m1 >= 0.5 > m2:
            if method == "linear":
                return k1 + (m1 - 0.5) / (m1 - m2) * (k2 - k1)
            l1 = math.log(m1 / (1 - m1))
            l2 = math.log(m2 / (1 - m2))
            return k1 + l1 / (l1 - l2) * (k2 - k1)
    return None


def d_table(H, method="linear"):
    """{day: (d cents, median, print)} and the list of MISSING days."""
    out, miss, nonmono, n_ev = {}, [], 0, 0
    for ev, rec in IDX[NG].items():
        rows = rec["frames"].get(rec["close"] - H * 3600)
        pr = PRINTS.get(ev)
        if not rows or not pr or pr.get("v") is None:
            continue
        n_ev += 1
        rr = ladder_rungs(rows)
        nonmono += sum(1 for a, b in zip(rr, rr[1:]) if b[1] > a[1] + 1e-12)
        m = ladder_median(rr, method)
        day = utc(rec["close"], "%Y-%m-%d")
        if m is None:
            miss.append(day)
        else:
            out[day] = (100.0 * (pr["v"] - m), m, pr["v"], rec["close"])
    return out, miss, nonmono, n_ev


C0_DAYSET = {r["day"] for r in c0_rows}
E = {}
p("")
p("e1. H = 6:")
for method in ("linear", "logit"):
    look("e1", ("NG-centre", method, 6, "all"))
    look("e1", ("NG-centre", method, 6, "C0 days"))
    dt, miss, nonmono, n_ev = d_table(6, method)
    E[method] = dt
    s_all = summ([v[0] for v in dt.values()])
    s_c0 = summ([v[0] for d, v in dt.items() if d in C0_DAYSET])
    p(f"  [{method}] events with print and frame {n_ev}, MISSING (no bracketing pair) {len(miss)} {miss}; non-monotone adjacent pairs {nonmono}")
    for lab, s in (("all days with print + frame", s_all), ("C0's days", s_c0)):
        vs = [v[0] for d, v in dt.items() if (lab == "all days with print + frame" or d in C0_DAYSET)]
        nup = sum(1 for v in vs if v > 0)
        p("    " + srow(f"d = print - median ({lab})", s, 44) + f"  median {statistics.median(vs):+.2f}c  d>0 on {nup} of {len(vs)}")
    if method == "linear":
        E["s_c0"], E["s_all"] = s_c0, s_all
p("")
p("e1b. per day at H = 6 (linear): ladder median, print, d, and that day's C0 net:")
c0_by_day = {r["day"]: r["net"] for r in c0_rows}
for day in sorted(E["linear"]):
    dv, mv, pv, cl_ = E["linear"][day]
    p(f"  {day} {WD[time.gmtime(cl_).tm_wday]}  median {mv:.4f}  print {pv:.3f}  d {dv:+6.2f}c  C0 net {('%+.2f' % c0_by_day[day]) + 'c' if day in c0_by_day else 'not in C0'}")
p("")
p("e2. The same bias at every hour (linear method; all days with print + frame), for the 'specific to 6 h' question:")
prof = {}
for H in HOURS:
    if H != 6:
        look("e2", ("NG-centre", "linear", H, "all"))
    dt, miss, nonmono, n_ev = d_table(H, "linear")
    s = summ([v[0] for v in dt.values()])
    prof[H] = s
    p(f"  H {H:>2}  " + srow("d", s, 2) + f"  missing {len(miss)}")
tt = {H: prof[H]["t"] for H in HOURS}
p(f"  hours with t >= 2: {[H for H in HOURS if tt[H] is not None and tt[H] >= 2]}; rank of 6 h by t: "
  f"{sorted(HOURS, key=lambda H: -tt[H]).index(6) + 1} of 12")
p("")
p("e3. Thursday vs the rest at H = 6 (linear, all days with print + frame):")
dl = E["linear"]
for lab, flt in (("Thursday", lambda d: time.gmtime(dl[d][3]).tm_wday == 3), ("not Thursday", lambda d: time.gmtime(dl[d][3]).tm_wday != 3)):
    look("e3", ("NG-centre", "linear", 6, lab))
    s = summ([dl[d][0] for d in dl if flt(d)])
    p("  " + srow(f"d, {lab}", s, 30))
p("")
p("e4. Scale check: would the mean d explain the gross gain of C0's rungs?")
look("e4", ("NG-centre-scale", 6))
dmean_c = E["s_c0"]["mean"]
pred_all, obs_all, skipped = [], [], 0
for (s_, ev), rec in C0_PICK.items():
    day = utc(rec["close"], "%Y-%m-%d")
    rows_ev = rec["rows"]
    rr = ladder_rungs(rows_ev)
    byfloor = {r["id"]: i for i, (_, _, r) in enumerate(rr)}
    pred, obs = [], []
    for r in rows_ev:
        if round((r["ya"] - r["yb"]) * 100, 6) > 5 + 1e-9 or not (BAND[0] - 1e-9 <= (r["yb"] + r["ya"]) * 50 < BAND[1] - 1e-9):
            continue
        i = byfloor.get(r["id"])
        if i is None or i == 0 or i == len(rr) - 1:
            skipped += 1
            continue
        (k_lo, m_lo, _), (k_hi, m_hi, _) = rr[i - 1], rr[i + 1]
        slope = (m_lo - m_hi) / (k_hi - k_lo)  # probability per $ of strike
        pred.append(slope * dmean_c / 100.0 * 100.0)  # cents of probability = slope * d($) * 100c
        obs.append((r["pay"] - r["ya"]) * 100.0)
    if pred:
        pred_all.append(statistics.fmean(pred))
        obs_all.append(statistics.fmean(obs))
p(f"  mean d on C0 days {dmean_c:+.3f}c of underlying; rungs skipped (no two neighbours in the frame) {skipped}")
p(f"  predicted gross gain per contract from that shift (slope x mean d): {statistics.fmean(pred_all):+.2f}c; observed gross gain (payout - ask) "
  f"of the same rungs: {statistics.fmean(obs_all):+.2f}c over {len(obs_all)} events; ratio predicted/observed {statistics.fmean(pred_all) / statistics.fmean(obs_all):.2f}")
E4_RATIO = statistics.fmean(pred_all) / statistics.fmean(obs_all)
look("e4", ("NG-centre-corr", 6))
xs, ys = [], []
for r in c0_rows:
    if r["day"] in dl:
        xs.append(dl[r["day"]][0])
        ys.append(r["net"])
rr_, pp_ = sps.pearsonr(xs, ys)
p(f"  Pearson r between a C0 day's net and that day's d (n {len(xs)}): r {rr_:+.3f}, p {pp_:.4f}")
look("e5", ("NG-centre-width-scale", 6))
p("")
p("e4b/e5 (post-hoc P5): smooth density from the ladder's own inter-quartile width at H = 6.")


def quantile_strike(rr, q):
    for (k1, m1, _), (k2, m2, _) in zip(rr, rr[1:]):
        if m1 >= q > m2:
            return k1 + (m1 - q) / (m1 - m2) * (k2 - k1)
    return None


SIG, ZS, ZC0 = {}, [], []
for ev, rec in IDX[NG].items():
    rows = rec["frames"].get(rec["close"] - 6 * 3600)
    pr = PRINTS.get(ev)
    if not rows or not pr or pr.get("v") is None:
        continue
    rr = ladder_rungs(rows)
    m_ = ladder_median(rr)
    q25, q75 = quantile_strike(rr, 0.75), quantile_strike(rr, 0.25)
    if m_ is None or q25 is None or q75 is None or q75 <= q25:
        continue
    day = utc(rec["close"], "%Y-%m-%d")
    SIG[day] = (q75 - q25) / 1.349
    z = (pr["v"] - m_) / SIG[day]
    ZS.append(z)
    if day in C0_DAYSET:
        ZC0.append(z)
p(f"  days with median and both quartiles: {len(SIG)} (C0 days among them {len(ZC0)}); sigma_iqr median {100 * statistics.median(SIG.values()):.2f}c, range "
  f"{100 * min(SIG.values()):.2f}c..{100 * max(SIG.values()):.2f}c")
for lab, zz in (("all days", ZS), ("C0's days", ZC0)):
    zs_ = summ(zz)
    p(f"  z = (print - median) / sigma_iqr, {lab}: n {zs_['n']}, mean {zs_['mean']:+.3f}, sd {zs_['sd']:.3f}, t {zs_['t']:.2f}, rms {math.sqrt(statistics.fmean(z * z for z in zz)):.3f} "
      f"(below 1 = the ladder is wider than what happened)")
pred5, obs5 = [], []
dmean5 = statistics.fmean(dl[d][0] for d in SIG if d in C0_DAYSET and d in dl)
for (s_, ev), rec in C0_PICK.items():
    day = utc(rec["close"], "%Y-%m-%d")
    if day not in SIG or day not in dl:
        continue
    m_ = dl[day][1]
    sg = SIG[day]
    pr_, ob_ = [], []
    for r in rec["rows"]:
        if round((r["ya"] - r["yb"]) * 100, 6) > 5 + 1e-9 or not (BAND[0] - 1e-9 <= (r["yb"] + r["ya"]) * 50 < BAND[1] - 1e-9):
            continue
        zk = (r["floor"] - m_) / sg
        pr_.append(math.exp(-0.5 * zk * zk) / math.sqrt(2 * math.pi) / sg * dmean5 / 100.0 * 100.0)
        ob_.append((r["pay"] - r["ya"]) * 100.0)
    if pr_:
        pred5.append(statistics.fmean(pr_))
        obs5.append(statistics.fmean(ob_))
p(f"  mean d on those C0 days {dmean5:+.3f}c; predicted gross gain per contract from the shift with the smooth density: {statistics.fmean(pred5):+.2f}c; "
  f"observed gross gain of the same rungs {statistics.fmean(obs5):+.2f}c over {len(obs5)} events; ratio {statistics.fmean(pred5) / statistics.fmean(obs5):.2f}")
# slope diagnostics for the finite-difference e4
E1_OK = E["s_c0"]["t"] is not None and E["s_c0"]["t"] >= 2.0 and E["s_c0"]["mean"] > 0
E_OK = (E1_OK and E4_RATIO >= 0.5) or A1_SUPPORT
p(f"  pre-registered e reading: centre bias t >= 2 on C0's days {E1_OK}; scale >= half {E4_RATIO >= 0.5}; (e) holds as written, or Thursday/EIA supported: {E_OK}")

# ------------------------------------------------------------------------------------------------------ 9 verdict
hr("9. THE VERDICT BY THE PRE-REGISTERED RULE, AND THE TALLY")
art_a2 = A2_16Z_ONLY and (top3_share is not None and top3_share > 0.5)
ARTEFACT = B_ART or (not INDEP_OK) or art_a2
MECH = D3_OK and B_SURVIVES and C_OK and E_OK
p(f"rule 1 'artefact': b-confirmed {B_ART}; independent computation failed {not INDEP_OK}; 16:00Z-days-only and rests on outliers {art_a2}  -> {ARTEFACT}")
p(f"rule 2 'mechanism supported, needs recorded books': d3 {D3_OK}, b survives {B_SURVIVES}, c pattern and not alone {C_OK}, e or Thursday/EIA {E_OK}  -> {MECH}")
label = "artefact" if ARTEFACT else ("mechanism supported, needs recorded books" if MECH else "one-clock-hour pocket not told apart from luck")
p(f"VERDICT BY RULE: {label}")
p("")
N = tried()
t0, n0 = C0_POOL["t"], C0_POOL["n"]
p0 = float(2 * sps.t.sf(abs(t0), n0 - 1))
p(f"C0 t {t0:.2f} on {n0} days: two-sided p {p0:.5f}; x 12 hours {min(1, 12 * p0):.4f}; x 14 (the lead's looks) {min(1, 14 * p0):.4f}; "
  f"x {N} (final tally) {min(1, N * p0):.4f}")
p(f"calibrated-null simulation p at 6 h {SIM6['p']:.4f} (P1, one-sided, {NPERM} draws): x12 hours {min(1, 12 * SIM6['p']):.4f}; x14 {min(1, 14 * SIM6['p']):.4f}; "
  f"x{N} (final tally) {min(1, N * SIM6['p']):.4f}")
p("")
p(f"LOOK LEDGER: the lead's {LEAD_LOOKS} + my distinct cells/windows/bands/pools {len(LOOKS)} = FINAL TALLY {N}")
by = collections.Counter(LOOKS.values())
p("  mine by section: " + ", ".join(f"{k} {v}" for k, v in sorted(by.items())))
p("  (C0, its cell.py reproduction and the --h 5-7 reproduction are inside the lead's 14; the 5 h cell is counted again as a neighbour, so the tally may double count.)")
