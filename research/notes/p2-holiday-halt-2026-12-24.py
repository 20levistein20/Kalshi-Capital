#!/usr/bin/env python3
"""P2 quant, 2026-12-24 (topic p2-holiday-halt): (1) audit the unseated holiday-guard mutants p2_brent_wti_ou_m3 (P2-03's guard
version) and p2_crack_ou_m2 (P2-04's) against today's 18:45Z close of all four perps; (2) measure the Thursday ~08:00-10:00Z halt
and what an unexitable spread position costs through it.

Run (read-only, no network, about 1-3 min):   python3 -I research/notes/p2-holiday-halt-2026-12-24.py > research/notes/p2-holiday-halt-2026-12-24.out.txt
Nothing under data/, engine/, fund/, config/, scripts/, strategies/ is written. The bots' OWN classes are imported and driven through
the real engine.sdk.Context on frames rebuilt from data/snaps (+ synthetic frames where the stored frames lack a field).

PRE-REGISTRATION (written before any number below was computed; every cell and variant is run and printed, none dropped)
Part 1 (guard audit)
  T1 flatten: a bot HOLDING a two-leg position, flat/entry state irrelevant, ticks every 5 min from 12:00Z to 19:00Z on Thu 12-24, books
     open (open=1) until 18:45Z and closed after. PASS if both legs get a reduce-only close order at the first tick at or after the guard's
     flatten time and that time, plus one slow-tick lag (30.5 min, the measured spacing of data/ticks.jsonl slow ticks), is before 18:45Z.
  T2 entry block: a flat bot, a qualifying synthetic entry (variant V1 params + a synthetic shock on one leg that makes the PARENT enter
     at an ordinary time, Tue 12-22 12:00Z), ticks every 15 min from Tue 12-22 12:00Z to Thu 12-24 18:45Z. Report the first blocked time,
     the minutes of entry ban before 18:45Z, and whether it blocks anything on 12-22 and 12-23 before the run-up.
  T3 close time absent / present / different: identical frames with (a) no schedule field (what the engine really gives), (b) schedule
     next_close_ts = 18:45Z, (c) next_close_ts = 14:00Z (earlier than the guard time), (d) next_open_ts set. PASS = guard orders identical in
     (a),(b),(d) (it ignores the field); (c) shows what an early close does to the hard-coded time.
  T4 band extremes: the latest flatten time the BANDS allow (m3 hol_flat_h 19.0; m2 hol_close_utc 20.4 with hol_flat_h 2.0) vs 18:45Z.
  T5 ordinary-day replay: every data/snaps frame that holds all four perps, Tue 12-22 and Wed 12-23 (plus Thu 12-24 up to the last frame as
     information), each frame driven FLAT and STATELESS through parent (m2 / m1) and mutant (m3 / m2). Variants (3, all run):
       V0 live PARAMS; V1 min_bars 48, z_in 1.5, margin 0.0, t_max -1.0; V2 min_bars 48, z_in 1.0, margin 0.0, t_max -0.5
     (V1/V2 are diagnostics that switch the cost gate off so the parent has entries to be blocked; they are not proposals).
     Counts: parent entry frames, mutant entry frames, blocked = parent enters and mutant does not, any order difference, plus the frames on
     which the guard flag itself (flat or no-entry) is on. Frames are slow-tick snapshots: n counts frames (30-min), not independent episodes;
     day clusters = 2 (12-22, 12-23).
  T6 calendar footprint: hours per year each guard flags (flat or no-entry) on 2027 UTC hours, and on the 30-day candle window how many
     hours in which the exchange had candles the guards flag (over-blocking), with the actual Thanksgiving closes read off the candles.
  T7 exit capacity: top-of-book size on the side a flatten hits, from the stored frames (depth below the top is not stored), vs the
     contracts to close at $2,500 per leg (engine fills at most 50% of a displayed level per tick).
Part 2 (Thursday halt), all from data/cache/perp_candles.json (hourly, label = END of the hour), data/meta/perp_bars.json (30-min),
  data/meta/perp_tape.json (2-min, 24 h) and data/snaps, plus hand-copied public get_perps_market reads in the .live.json file.
  H1 for every Thursday in the candle window: the missing hour labels near 08-11Z, per perp (all 11 perps, 4 P2 perps in the table).
  H2 gap across the halt for each P2 perp and spread: close of the 08:00 label -> open of the 11:00 label, and -> close of the 11:00 label.
  H3 the same 08:00->11:00 close-to-close change on the other weekdays, as a yardstick (Mon-Wed, Fri; n printed).
  H4 candle range (high-low, bps) and volume of the label before and after the gap vs the median of all other candles.
  H5 whatever today's tape/bars/snaps show once the window is in the ledger (first/last tick with open=0, bid or ask missing).
  H6 2-hour spread-change distribution on contiguous hourly candles (labels L, L+1h, L+2h all present): Brent-WTI as long-Brent/short-WTI
     with $2,500 per leg (dollar-neutral: bbl_A = 2500/P_A, bbl_B = 2500/P_B at entry), diesel and RBOB cracks barrel-matched with
     bbl = 2500 / (0.5*(42*P_prod + P_WTI)) (the bots' own sizing). sd, 5th/95th percentile, p95 of |change|, max |change|; overlapping and
     disjoint windows; day-cluster bootstrap (2,000 resamples, seed 7) 95% CI of sd and of p95|change|.
"""
import bisect
import datetime as dt
import glob
import gzip
import importlib
import json
import math
import os
import random
import statistics as stt
import sys

sys.dont_write_bytecode = True
ROOT = "/home/claude/kalshi-capital"
sys.path.insert(0, ROOT)

from engine.model import Obj                      # noqa: E402
from engine.perptape import PerpHistory           # noqa: E402
from engine.sdk import Context                    # noqa: E402

CFG = json.load(open(ROOT + "/config/fund.json"))
BARS = json.load(open(ROOT + "/data/meta/perp_bars.json"))
TAPE = json.load(open(ROOT + "/data/meta/perp_tape.json"))
CAND = json.load(open(ROOT + "/data/cache/perp_candles.json"))
LIVE = json.load(open(ROOT + "/research/notes/p2-holiday-halt-2026-12-24.live.json"))
BR, WTI, DSL, RBOB = "KXBRENTFUTURE", "KXWTIFUTURE", "KXDIESELFUTURE", "KXRBOBFUTURE"
P2 = (BR, WTI, DSL, RBOB)
CS = {BR: 0.01, WTI: 0.01, DSL: 1.0, RBOB: 1.0}
GAL = 42.0
UTC = dt.timezone.utc
CLOSE_TODAY = 1798137900            # 18:45:00Z 2026-12-24 (get_perps_market schedule.next_close_ts on all four perps, .live.json)
SLOW_LAG = 30.5 * 60                # measured slow-tick spacing (section A prints the measurement)


def F(t, fmt="%a %m-%d %H:%MZ"):
    return dt.datetime.fromtimestamp(t, UTC).strftime(fmt)


def U(y, mo, d, h=0, mi=0):
    return dt.datetime(y, mo, d, h, mi, tzinfo=UTC).timestamp()


def H(title):
    print("\n" + "=" * 118 + "\n" + title + "\n" + "=" * 118)


def pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * p
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def sd(xs):
    return stt.pstdev(xs) if len(xs) > 1 else float("nan")


def load(mod, cls):
    return getattr(importlib.import_module("strategies.p2_spreads." + mod), cls)


PBW = load("p2_brent_wti_ou_m2", "BrentWtiOUOpenBook")      # P2-03 live parent
MBW = load("p2_brent_wti_ou_m3", "BrentWtiOUOpenBook")      # guard mutant
PCR = load("p2_crack_ou_m1", "CrackOUOpenBook")             # P2-04 live parent
MCR = load("p2_crack_ou_m2", "CrackOUHolidayGuard")         # guard mutant


# ======================================================================================================== frames / contexts
def load_frames(first_day="2026-12-22"):
    out = []
    for f in sorted(glob.glob(ROOT + "/data/snaps/*/*.json.gz")):
        if os.path.basename(os.path.dirname(f)) < first_day:
            continue
        d = json.load(gzip.open(f))
        pp = {t: (d.get("perps") or {}).get("P:" + t) for t in P2}
        if all(pp.values()):
            out.append((d["ts"], pp))
    return out


FRAMES = load_frames()


def make_ctx(T, pp, now=None, pos=None, mem=None, sched=None, shock=None, open_flag=None):
    """Real engine Context at slow tick T: bars of earlier slots from perp_bars.json (final by then), the current slot's bar rebuilt from
    the snapshot quote (as engine/perptape.update does), no leak. now = ctx.now (defaults to T; a synthetic clock only moves the calendar,
    the fit sees the real history). pos = {ticker: signed contracts}. shock = {ticker: factor} multiplies that leg's bid/ask/mid.
    sched = None (no schedule field, what the engine gives) or a dict put on each quote as `schedule`. open_flag overrides open."""
    S = int(T // 1800) * 1800
    trunc, perps = {}, {}
    for t in P2:
        q_ = pp[t]
        k = (shock or {}).get(t, 1.0)
        b = q_.get("bid") * k if q_.get("bid") else None
        a = q_.get("ask") * k if q_.get("ask") else None
        mid = (b + a) / 2.0 if (b and a) else (q_.get("mark") or q_.get("last") or q_.get("ref"))
        sp = (a - b) if (b and a) else None
        op = q_.get("open") if open_flag is None else open_flag
        rows = [r for r in BARS[t] if r[0] < S] + [[S, round(mid, 6), q_.get("ref"), sp, int(bool(op))]]
        trunc[t] = rows
        o = Obj(bid=b, ask=a, last=q_.get("last"), mark=q_.get("mark"), ref=q_.get("ref"), cs=CS[t], open=op,
                lv={"bids": [[b, 1e7]], "asks": [[a, 1e7]]} if b else {})
        if sched is not None:
            o["schedule"] = dict(sched)
        perps["P:" + t] = o
    acct = {"mem": mem if mem is not None else {}, "cash": 1e6, "pos": {}, "orders": [], "watch": [],
            "perp": {t: {"q": q} for t, q in (pos or {}).items()}}
    view = {"markets": [], "perps": perps, "perp_hist": PerpHistory({}, trunc, None), "by_id": {}}
    return Context(now=T if now is None else now, tick=int(S // 1800), bot="X", pod="P2", cfg=CFG, acct=acct, equity=1e6,
                   view=view, history=None, limits={"size_mult": 1.0})


def run(cls, params, T, pp, **kw):
    bot = cls(params or {})
    ctx = make_ctx(T, pp, **kw)
    bot.on_tick(ctx)
    return ctx.orders, list(ctx._logs), bot


def is_entry(orders):
    return any(not o.get("reduce_only") for o in orders)


def is_flatten(orders):
    return sum(1 for o in orders if o.get("reduce_only")) >= 1


def sig(orders):
    return sorted((o["inst"], o["side"], round(o["qty"], 2), bool(o.get("reduce_only"))) for o in orders)


# ======================================================================================================== A. facts
H("A. FACTS: how each guard decides 'near a close' (read from the files, constants printed from the classes)")
print("engine/adapters/perps.py normalise() (line 59) keeps schedule.is_open and schedule.next_open_ts ONLY; schedule.next_close_ts is dropped.")
keys = set()
for f in glob.glob(ROOT + "/data/snaps/*/*.json.gz"):
    d = json.load(gzip.open(f))
    for q in (d.get("perps") or {}).values():
        keys |= set(q.keys())
print("keys present in any perp quote of any of %d stored data/snaps frames: %s" % (len(glob.glob(ROOT + "/data/snaps/*/*.json.gz")), sorted(keys)))
print("  'next_open' in snaps:", "next_open" in keys, "| 'next_close'/'schedule' in snaps:", bool(keys & {"next_close", "next_close_ts", "schedule"}),
      "=> NO schedule field is stored in any frame; Context quotes have no next_close, so no guard CAN read the close time; all schedule tests use synthetic fields.")
tk_rows = [json.loads(l) for l in open(ROOT + "/data/ticks.jsonl")]
slow = [r["ts"] for r in tk_rows if r.get("slow")]
gaps = [(b - a) for a, b in zip(slow, slow[1:])]
print("slow ticks in data/ticks.jsonl: %d, median spacing %.1f min, p95 %.1f min, max %.1f min (SLOW_LAG used below = %.1f min)" % (
    len(slow), stt.median(gaps) / 60, pct(gaps, .95) / 60, max(gaps) / 60, SLOW_LAG / 60))
for nm, cls in (("m3 (P2-03 guard)", MBW), ("m2 (P2-04 guard)", MCR)):
    p = cls.PARAMS
    print(nm, {k: p[k] for k in p if k.startswith("hol_")}, "BANDS:", {k: v for k, v in cls.BANDS.items() if k.startswith("hol_")})
print("""m3 (p2_brent_wti_ou_m3.py): hol_() lines 159-184 = RULE-BASED CALENDAR on ctx.now (closed set lines 144-155: Good Friday, MLK, Presidents,
   Memorial, Labor, Thanksgiving, New Year/Juneteenth/July 4/Christmas with weekend observance; early set line 156: day after Thanksgiving, Dec 24, Jul 3).
   Flat window = [00:00Z day-1 minus 1 h, 23:00Z] of a closure weekday (lines 173-174) and [hol_flat_h=15.0 Z, 24:00Z) on an early-close day OR on the last weekday
   before a closure (lines 175-178); no-entry = hours to the next window start < hol_noentry_h=18 (line 270). HARD-CODED UTC HOUR (15.0) in PARAMS; never reads
   a schedule field (lines 203-297 reference no schedule, next_open or next_close). Position flatten: line 232-233; entry block lines 266-271.
m2 (p2_crack_ou_m2.py): guard_() lines 105-115 = RULE-BASED CALENDAR (hols_ lines 74-93, cal_ 95-103): holiday today -> flat+no-entry all UTC day; eve of a holiday or day after
   Thanksgiving -> an ASSUMED close at hol_close_utc=20.0 Z (PARAMS line 37): flat from hol_close_utc-hol_flat_h = 17:00Z, no entry from hol_close_utc-hol_noentry_h = 12:00Z.
   HARD-CODED UTC HOUR (20.0); never reads a schedule field. Flatten lines 223-226; entry block line 279.""")

# bots driven below
SNAP_LAST = [fr for fr in FRAMES if fr[0] <= U(2026, 12, 24, 7, 30)][-1]      # pinned: the last stored frame before the 07:30Z start of this run
T_REF, PP_REF = SNAP_LAST
print("reference frame for the synthetic tests (pinned to the last frame at or before 07:30Z, before the halt):  %s (%d frames since %s)" % (F(T_REF, "%a %m-%d %H:%M:%SZ"), len(FRAMES), F(FRAMES[0][0], "%m-%d %H:%MZ")))

LIVEPAR = {}
V1 = {"min_bars": 48, "z_in": 1.5, "margin": 0.0, "t_max": -1.0}
V2 = {"min_bars": 48, "z_in": 1.0, "margin": 0.0, "t_max": -0.5}
VARS = (("V0 live", {}), ("V1 relaxed", V1), ("V2 relaxed", V2))


def pos_bw(pp, n=2500.0):
    ma = (pp[BR]["bid"] + pp[BR]["ask"]) / 2
    mb = (pp[WTI]["bid"] + pp[WTI]["ask"]) / 2
    return {BR: n / ma, WTI: -n / mb}


def pos_cr(pp, prod=DSL, n=2500.0):
    sa = (pp[prod]["bid"] + pp[prod]["ask"]) / 2 / CS[prod]
    sb = (pp[WTI]["bid"] + pp[WTI]["ask"]) / 2 / CS[WTI]
    leg = 0.5 * (GAL * sa + sb)
    bbl = n / leg
    return {prod: bbl * GAL / CS[prod], WTI: -bbl / CS[WTI]}


MEM_BW = lambda T: {"st": {"side": 1, "t0": T - 3600, "hl": 30.0, "z0": -2.2}}
MEM_CR = lambda T: {"st": {"side": 1, "t0": T - 3600, "hl": 30.0, "z0": -2.2, "prod": DSL}}

# ======================================================================================================== T1 flatten
H("T1. FLATTEN TEST: holding bot, Thu 12-24 ticks every 5 min 12:00Z-19:00Z; books open until 18:45Z (CLOSE_TODAY), closed after")
D24 = lambda h, m=0: U(2026, 12, 24, h, m)
t1 = {}
for nm, cls, par, posf, memf in (("m3 / P2-03 guard", MBW, {}, pos_bw, MEM_BW), ("m2 / P2-04 guard (diesel)", MCR, {}, pos_cr, MEM_CR),
                                 ("parent m2 / P2-03 live", PBW, {}, pos_bw, MEM_BW), ("parent m1 / P2-04 live", PCR, {}, pos_cr, MEM_CR)):
    first, rows = None, []
    for k in range(0, int((D24(19) - D24(12)) / 300) + 1):
        now = D24(12) + 300 * k
        op = 1 if now < CLOSE_TODAY else 0
        orders, logs, _ = run(cls, par, T_REF, PP_REF, now=now, pos=posf(PP_REF), mem=memf(T_REF), open_flag=op)
        tags = sorted({o.get("tag") for o in orders})
        fl = is_flatten(orders) and not is_entry(orders)
        rows.append((now, op, fl, tags))
        if fl and first is None:
            first = now
    t1[nm] = first
    print("%-28s first tick with reduce-only close orders: %s ; tags then: %s" % (nm, F(first, "%H:%MZ") if first else "NEVER (12:00-19:00Z)",
                                                                              [r[3] for r in rows if r[0] == first][0] if first else "-"))
    if first:
        lat = first + SLOW_LAG
        print("   worst case: the slow tick that fires the flatten can lag the threshold by %.1f min -> flatten order at %s, %.0f min before the 18:45Z close%s" % (
            SLOW_LAG / 60, F(lat, "%H:%MZ"), (CLOSE_TODAY - lat) / 60, "" if lat < CLOSE_TODAY else "  ** AFTER THE CLOSE **"))
    n_after = sum(1 for r in rows if r[1] == 0 and r[2])
    print("   after 18:45Z (open=0) the bots return before position management: flatten orders issued at %d of %d post-close ticks (a closed book cannot fill them)" % (
        n_after, sum(1 for r in rows if r[1] == 0)))

# ======================================================================================================== T2 entry block
H("T2. ENTRY-BLOCK TEST: flat bot, synthetic qualifying entry, 15-min grid Tue 12-22 12:00Z -> Thu 12-24 18:45Z")


def find_shock(cls_parent, par, leg, prod=None):
    """smallest |shock| on `leg` (both signs) for which the PARENT enters at an ordinary time (Tue 12-22 12:00Z) on the reference frame."""
    ordinary = U(2026, 12, 22, 12)
    for k in (0.002, 0.003, 0.004, 0.005, 0.006, 0.008, 0.010, 0.012, 0.015, 0.02):
        for sgn in (1, -1):
            sh = {leg: 1 + sgn * k}
            orders, _, _ = run(cls_parent, par, T_REF, PP_REF, now=ordinary, shock=sh)
            if is_entry(orders):
                return sh
    return None


t2 = {}
for label, par, parent, mut, leg in (("P2-03 family, V1", V1, PBW, MBW, BR), ("P2-03 family, V2", V2, PBW, MBW, BR),
                                     ("P2-04 family (diesel shock), V1", V1, PCR, MCR, DSL), ("P2-04 family (diesel shock), V2", V2, PCR, MCR, DSL)):
    sh = find_shock(parent, par, leg)
    if sh is None:
        print("%-34s no shock in +-0.2%%..2%% makes the parent enter on the reference frame -> NOT TESTABLE with this frame" % label)
        continue
    ok, blocked_from, ban = [], None, None
    t = U(2026, 12, 22, 12)
    ent_p, ent_m = [], []
    while t <= CLOSE_TODAY:
        op = 1
        op_p, _, _ = run(parent, par, T_REF, PP_REF, now=t, shock=sh)
        op_m, _, _ = run(mut, par, T_REF, PP_REF, now=t, shock=sh)
        ent_p.append((t, is_entry(op_p)))
        ent_m.append((t, is_entry(op_m)))
        t += 900
    first_block = next((t for (t, ep), (_, em) in zip(ent_p, ent_m) if ep and not em), None)
    allowed_before = [t for (t, ep), (_, em) in zip(ent_p, ent_m) if em]
    print("%-34s shock %s: parent enters at %d/%d grid ticks; mutant at %d; FIRST tick where parent enters and mutant does not: %s; "
          "entry ban before the close: %s" % (label, {k: round(v, 4) for k, v in sh.items()}, sum(e for _, e in ent_p), len(ent_p), sum(e for _, e in ent_m),
                                              F(first_block, "%a %m-%d %H:%MZ") if first_block else "none",
                                              "%.2f h of the %.1f h before the close" % ((CLOSE_TODAY - first_block) / 3600, (CLOSE_TODAY - ent_p[0][0]) / 3600) if first_block else "-"))
    last_allowed = max(allowed_before) if allowed_before else None
    print("      last grid tick at which the mutant still enters: %s (%.2f h before the close)" % (
        F(last_allowed, "%a %m-%d %H:%MZ") if last_allowed else "never", (CLOSE_TODAY - last_allowed) / 3600 if last_allowed else float("nan")))
    t2[label] = (first_block, last_allowed)

# ======================================================================================================== T3 schedule
H("T3. CLOSE TIME ABSENT / PRESENT / DIFFERENT: identical frames, the `schedule` field varied (the engine gives none)")
SCHEDS = (("(a) no schedule field", None), ("(b) next_close_ts 18:45Z, next_open_ts None", {"is_open": True, "next_close_ts": CLOSE_TODAY, "next_open_ts": None}),
          ("(c) next_close_ts 14:00Z (earlier than guard)", {"is_open": True, "next_close_ts": D24(14), "next_open_ts": None}),
          ("(d) next_close_ts 18:45Z + next_open_ts 12-27 23:00Z", {"is_open": True, "next_close_ts": CLOSE_TODAY, "next_open_ts": U(2026, 12, 27, 23)}))
for nm, cls, posf, memf in (("m3", MBW, pos_bw, MEM_BW), ("m2", MCR, pos_cr, MEM_CR)):
    for hh, mm in ((14, 30), (16, 0), (17, 30)):
        now = D24(hh, mm)
        sigs = []
        for sn, sc in SCHEDS:
            orders, logs, _ = run(cls, {}, T_REF, PP_REF, now=now, pos=posf(PP_REF), mem=memf(T_REF), sched=sc)
            sigs.append((sn, sig(orders), [o.get("tag") for o in orders]))
        same_abd = sigs[0][1] == sigs[1][1] == sigs[3][1]
        print("%s at %s: orders identical across (a),(b),(d): %s ; with the 14:00Z close (c): %s ; (a) orders = %s" % (
            nm, F(now, "%H:%MZ"), same_abd, "identical to (a) - guard does not see it" if sigs[2][1] == sigs[0][1] else "DIFFERENT", [s for s in sigs[0][2]]))
print("Reading: the guards are time-of-day rules; if a close were earlier than their flatten hour (m3 15:00Z, m2 17:00Z) a held position would not be touched by the guard (the 14:30Z line).")

# ======================================================================================================== T4 band extremes
H("T4. BAND EXTREMES (a trader may move these inside BANDS without a code change)")
for nm, cls, par, posf, memf in (("m3 hol_flat_h = 19.0 (band max)", MBW, {"hol_flat_h": 19.0}, pos_bw, MEM_BW),
                                 ("m3 hol_flat_h = 11.0 (band min)", MBW, {"hol_flat_h": 11.0}, pos_bw, MEM_BW),
                                 ("m2 hol_close_utc 20.4, hol_flat_h 2.0 (band extremes)", MCR, {"hol_close_utc": 20.4, "hol_flat_h": 2.0}, pos_cr, MEM_CR),
                                 ("m2 hol_close_utc 16.0, hol_flat_h 6.0", MCR, {"hol_close_utc": 16.0, "hol_flat_h": 6.0}, pos_cr, MEM_CR)):
    first = None
    for k in range(0, int((D24(19) - D24(8)) / 300) + 1):
        now = D24(8) + 300 * k
        orders, _, _ = run(cls, par, T_REF, PP_REF, now=now, pos=posf(PP_REF), mem=memf(T_REF), open_flag=1 if now < CLOSE_TODAY else 0)
        if is_flatten(orders) and not is_entry(orders):
            first = now
            break
    if first:
        lat = first + SLOW_LAG
        print("%-52s flatten threshold %s ; +30.5 min tick lag = %s : %s the 18:45Z close by %.0f min" % (nm, F(first, "%H:%MZ"), F(lat, "%H:%MZ"),
              "BEFORE" if lat < CLOSE_TODAY else "AFTER", abs(CLOSE_TODAY - lat) / 60))
    else:
        print("%-52s never flattens before 19:00Z" % nm)

# ======================================================================================================== T5 replay
H("T5. ORDINARY-DAY REPLAY: all data/snaps frames with the four perps, driven FLAT and STATELESS through parent and mutant")
print("frames: %d total; per day: %s" % (len(FRAMES), {d: sum(1 for T, _ in FRAMES if F(T, "%m-%d") == d) for d in sorted({F(T, "%m-%d") for T, _ in FRAMES})}))


def guard_flags(cls, T):
    b = cls({})
    if cls is MBW:
        fl, hrs = b.hol_(T)
        return fl, (fl or (hrs is not None and hrs < b.p.hol_noentry_h))
    fl, ne, _ = b.guard_(T)
    return fl, ne


DAYS = ("12-22", "12-23", "12-24")
res5 = {}
for fam, parent, mut in (("P2-03 family (m2 vs m3)", PBW, MBW), ("P2-04 family (m1 vs m2)", PCR, MCR)):
    for vn, par in VARS:
        agg = {d: dict(n=0, pe=0, me=0, blocked=0, ordiff=0, guard_flag=0, noenter_flag_when_pe=0) for d in DAYS}
        first_blocked = None
        for T, pp in FRAMES:
            d = F(T, "%m-%d")
            if d not in agg:
                continue
            op_p, _, _ = run(parent, par, T, pp)
            op_m, _, _ = run(mut, par, T, pp)
            a = agg[d]
            a["n"] += 1
            pe, me = is_entry(op_p), is_entry(op_m)
            a["pe"] += pe
            a["me"] += me
            if pe and not me:
                a["blocked"] += 1
                first_blocked = first_blocked or T
            if sig(op_p) != sig(op_m):
                a["ordiff"] += 1
            fl, ne = guard_flags(mut, T)
            a["guard_flag"] += int(bool(ne))
        res5[(fam, vn)] = agg
        for d in DAYS:
            a = agg[d]
            print("%-24s %-10s %s frames %2d | parent entry frames %2d | mutant entry frames %2d | blocked (parent enters, mutant not) %2d | any order difference %2d | frames with guard flag on %2d" % (
                fam, vn, d, a["n"], a["pe"], a["me"], a["blocked"], a["ordiff"], a["guard_flag"]))
        print("   first blocked frame: %s" % (F(first_blocked, "%a %m-%d %H:%M:%SZ") if first_blocked else "none"))
tot = {k: {"n": sum(v[d]["n"] for d in ("12-22", "12-23")), "pe": sum(v[d]["pe"] for d in ("12-22", "12-23")),
           "blocked": sum(v[d]["blocked"] for d in ("12-22", "12-23")), "ordiff": sum(v[d]["ordiff"] for d in ("12-22", "12-23")),
           "gf": sum(v[d]["guard_flag"] for d in ("12-22", "12-23"))} for k, v in res5.items()}
print("\nTOTALS over the two ordinary days 12-22 + 12-23 (frames are 30-min slow ticks, 2 day clusters):")
for k, v in tot.items():
    print("  %-24s %-10s frames %d, parent entry frames %d, blocked %d, order differences %d, guard-flag frames %d" % (k[0], k[1], v["n"], v["pe"], v["blocked"], v["ordiff"], v["gf"]))

# ======================================================================================================== T6 calendar footprint
H("T6. CALENDAR FOOTPRINT: hours flagged per year (2027, hourly UTC), and over-blocking on the 30-day candle window")


def spans(flag_fn, t0, t1, step=3600):
    out, cur = [], None
    t = t0
    while t < t1:
        v = flag_fn(t)
        if v and cur is None:
            cur = t
        if not v and cur is not None:
            out.append((cur, t))
            cur = None
        t += step
    if cur is not None:
        out.append((cur, t1))
    return out


b3, b2 = MBW({}), MCR({})
f3 = lambda t: (lambda r: r[0] or (r[1] is not None and r[1] < b3.p.hol_noentry_h))(b3.hol_(t))
f2 = lambda t: (lambda r: r[0] or r[1])(b2.guard_(t)[:2])
f3flat = lambda t: b3.hol_(t)[0]
f2flat = lambda t: b2.guard_(t)[0]
Y0, Y1 = U(2027, 1, 1), U(2028, 1, 1)
for nm, fn, ff in (("m3", f3, f3flat), ("m2", f2, f2flat)):
    sp = spans(fn, Y0, Y1)
    spf = spans(ff, Y0, Y1)
    wk = lambda t: dt.datetime.fromtimestamp(t, UTC).weekday() < 5 and not (dt.datetime.fromtimestamp(t, UTC).weekday() == 4 and dt.datetime.fromtimestamp(t, UTC).hour >= 22)
    tot_h = sum((b - a) / 3600 for a, b in sp)
    print("%s 2027: %d no-entry-or-flat spans, %.0f h flagged (%.0f h flat only); weekday-trading hours among them: %.0f" % (
        nm, len(sp), tot_h, sum((b - a) / 3600 for a, b in spf), sum(1 for a, b in sp for t in range(int(a), int(b), 3600) if wk(t))))
    for a, b in sp[:14]:
        print("     %s -> %s (%.0f h)" % (F(a, "%a %Y-%m-%d %H:%MZ"), F(b, "%a %m-%d %H:%MZ"), (b - a) / 3600))
print("\nOver-blocking on the real 30-day window (hours with a Brent candle that a guard flags, Nov 24 - Dec 24; candle label L covers L-1h..L, flag evaluated at L-1h):")
cb = {r[0]: r for r in CAND["candles"][BR]}
for nm, fn in (("m3", f3), ("m2", f2)):
    hrs = [L for L in sorted(cb) if fn(L - 3600)]
    byday = {}
    for L in hrs:
        byday.setdefault(F(L - 3600, "%a %m-%d"), []).append(F(L - 3600, "%H"))
    print("%s: %d traded hours flagged over %d candles; by date: %s" % (nm, len(hrs), len(cb), {k: "%dh (%s..%s)" % (len(v), v[0], v[-1]) for k, v in byday.items()}))
for day in ("2026-11-26", "2026-11-27"):
    b_ = dt.datetime.fromisoformat(day).replace(tzinfo=UTC).timestamp()
    ls = [L for L in sorted(cb) if b_ < L <= b_ + 86400]
    miss = [F(x, "%H:%MZ") + "->" + F(y, "%H:%MZ") for x, y in zip(ls, ls[1:]) if y - x > 3600]
    print("actual Brent candle labels on %s (UTC date, label-end convention): first %s, last %s, n %d, internal gaps %s; the last traded hour ends at the last label" % (
        day, F(ls[0], "%H:%MZ"), F(ls[-1], "%H:%MZ"), len(ls), miss))
print("(Thanksgiving Thu 11-26 actually traded until 20:00Z and reopened 23:00Z; Fri 11-27 closed 20:00Z for the weekend. Both guards flat the WHOLE of Thu 11-26 UTC: over-cautious, not unsafe.)")

# ======================================================================================================== T7 exit capacity
H("T7. EXIT CAPACITY from stored top-of-book sizes (depth below the top is NOT stored; the broker fills <= 50% of a displayed level per tick)")
rows7 = [fr for fr in FRAMES if F(fr[0], "%m-%d") in ("12-22", "12-23")]
for tk in (BR, WTI, DSL, RBOB):
    # contracts of a $2,500 leg: crack legs are barrel-matched (see pos_cr), Brent-WTI legs are $2,500 each
    qs = []
    for T, pp in rows7:
        q = pp[tk]
        mid = (q["bid"] + q["ask"]) / 2
        qty = 2500.0 / mid if tk in (BR, WTI) else (pos_cr(pp, tk)[tk] if tk in (DSL, RBOB) else 0)
        qs.append((T, abs(qty), q.get("bs") or 0.0, q.get("as") or 0.0))
    for lab, sel in (("all 12-22..12-23 frames", lambda T: True), ("16:30-18:30Z frames", lambda T: 16.5 <= (T % 86400) / 3600 <= 18.5)):
        s = [x for x in qs if sel(x[0])]
        okb = sum(1 for _, q, bs, as_ in s if 0.5 * bs >= q)     # closing a long hits the bid
        oka = sum(1 for _, q, bs, as_ in s if 0.5 * as_ >= q)    # closing a short hits the ask
        print("%-16s %-24s n %3d | contracts to close ~%.0f (median) | top bid x0.5 >= need in %d/%d frames | top ask x0.5 >= need in %d/%d frames | median top bid %.0f, ask %.0f" % (
            tk, lab, len(s), stt.median([x[1] for x in s]), okb, len(s), oka, len(s), stt.median([x[2] for x in s]), stt.median([x[3] for x in s])))
print("(one tick is not the limit: an unfilled remainder is retried at the next slow tick via `exiting`; slow ticks left after the lagged flatten and before 18:45Z: "
      "m3 %.1f, m2 %.1f)" % ((CLOSE_TODAY - (t1["m3 / P2-03 guard"] + SLOW_LAG)) / SLOW_LAG, (CLOSE_TODAY - (t1["m2 / P2-04 guard (diesel)"] + SLOW_LAG)) / SLOW_LAG))

# ======================================================================================================== PART 2
H("PART 2. THE THURSDAY HALT")
CAN = {tk: {r[0]: r for r in rows} for tk, rows in CAND["candles"].items()}
THU = []
d0 = dt.datetime.fromtimestamp(min(r[0] for r in CAND["candles"][BR]), UTC).date()
d1 = dt.datetime.fromtimestamp(CAND["ts"], UTC).date()
d = d0
while d <= d1:
    if d.weekday() == 3:
        THU.append(d)
    d += dt.timedelta(days=1)
base = lambda dd: dt.datetime(dd.year, dd.month, dd.day, tzinfo=UTC).timestamp()
print("Thursdays in the candle window (built %s): %s" % (F(CAND["ts"]), [str(x) for x in THU]))
print("30-min bars cover %s..%s, tape %s..%s, snaps from %s: the only Thursday they hold is today (12-24)." % (
    F(BARS[BR][0][0], "%m-%d %H:%M"), F(BARS[BR][-1][0], "%m-%d %H:%M"), F(TAPE[BR][0][0], "%m-%d %H:%M"), F(TAPE[BR][-1][0], "%m-%d %H:%M:%S"),
    F(FRAMES[0][0], "%m-%d")))

# ---- H1 missing labels
print("\nH1. Missing hourly labels 07:00-12:00Z on each Thursday, every perp (label = END of hour; a missing label L = no candle for [L-1h, L)):")
ALL = list(CAND["candles"])
for tk in ALL:
    cells = []
    for dd in THU:
        if dd == dt.datetime.fromtimestamp(CAND["ts"], UTC).date() and base(dd) + 12 * 3600 > CAND["ts"]:
            continue
        miss = [h for h in range(7, 13) if base(dd) + h * 3600 not in CAN[tk]]
        first_in = min((r[0] for r in CAND["candles"][tk]), default=0)
        if base(dd) + 12 * 3600 < first_in:
            cells.append("%s n/a" % dd.strftime("%m-%d"))
        else:
            cells.append("%s %s" % (dd.strftime("%m-%d"), ",".join("%02d" % h for h in miss) or "-"))
    print("   %-16s %s" % (tk, " | ".join(cells)))
print("P2 perps, derived interval: no candle for [first missing label - 1h, last missing label); the first candle after (label 11:00) covers 10:00-11:00 so the reopen is inside it.")
print("   %-14s %-6s %-14s %-14s %-8s %-9s" % ("perp", "Thu", "last label", "first label", "missing", "no-trade hours (>=)"))
HALT = {}
for tk in P2:
    for dd in THU:
        b0 = base(dd)
        labs = sorted(L for L in CAN[tk] if b0 + 5 * 3600 <= L <= b0 + 14 * 3600)
        if not labs or b0 + 12 * 3600 > CAND["ts"]:
            continue
        gap = [(x, y) for x, y in zip(labs, labs[1:]) if y - x > 3600]
        if not gap:
            print("   %-14s %-6s no gap" % (tk, dd.strftime("%m-%d")))
            continue
        x, y = gap[0]
        miss = int((y - x) / 3600) - 1
        HALT[(tk, str(dd))] = (x, y)
        print("   %-14s %-6s %-14s %-14s %-8d %s" % (tk, dd.strftime("%m-%d"), F(x, "%H:%MZ"), F(y, "%H:%MZ"), miss,
                                                       "%s-%s (%d h), reopen inside %s-%s" % (F(x, "%H:%M"), F(y - 3600, "%H:%M"), miss, F(y - 3600, "%H:%M"), F(y, "%H:%M"))))
n_all = sum(1 for tk in ALL for dd in THU if base(dd) + 12 * 3600 < CAND["ts"] and base(dd) + 12 * 3600 > min(r[0] for r in CAND["candles"][tk])
            and any(base(dd) + h * 3600 not in CAN[tk] for h in (9, 10)))
n_cells = sum(1 for tk in ALL for dd in THU if base(dd) + 12 * 3600 < CAND["ts"] and base(dd) + 12 * 3600 > min(r[0] for r in CAND["candles"][tk]))
print("all 11 perps: a missing 09:00 or 10:00 label on %d of %d (perp, Thursday) cells covered by candles" % (n_all, n_cells))
other = 0
for tk in ALL:
    for dd in (base(x) for x in (d0 + dt.timedelta(days=i) for i in range((d1 - d0).days + 1)) if x.weekday() in (0, 1, 2, 4)):
        for h in (9, 10):
            if dd + h * 3600 > CAND["ts"] or dd + h * 3600 < min(r[0] for r in CAND["candles"][tk]):
                continue
            if dd + h * 3600 not in CAN[tk]:
                other += 1
print("control: missing 09:00/10:00 labels on Mon/Tue/Wed/Fri across all perps in the window: %d" % other)

# ---- H2 gap across the halt
print("\nH2. Gap across the halt (underlying units: Brent/WTI $/bbl, products $/gal -> x42 $/bbl). pre = close of label 08:00, post = open of label 11:00 (first price after), end = close of label 11:00:")


def und(tk, v):
    return v / CS[tk] if tk in (BR, WTI) else v * GAL


pre = lambda tk, b0: CAN[tk].get(b0 + 8 * 3600)
post = lambda tk, b0: CAN[tk].get(b0 + 11 * 3600)
GAPS = {}
for dd in THU:
    b0 = base(dd)
    if b0 + 12 * 3600 > CAND["ts"]:
        continue
    cells = []
    for tk in P2:
        a, c = pre(tk, b0), post(tk, b0)
        if a and c:
            cells.append("%s pre %.3f open %.3f (gap %+.3f) end %.3f (3h %+.3f)" % (tk[2:-6], und(tk, a[4]), und(tk, c[1]), und(tk, c[1]) - und(tk, a[4]), und(tk, c[4]), und(tk, c[4]) - und(tk, a[4])))
            GAPS[(tk, dd)] = (und(tk, a[4]), und(tk, c[1]), und(tk, c[4]))
    print("  %s: %s" % (dd, " | ".join(cells)))
SP = {"Brent-WTI": (BR, WTI, 1.0), "diesel crack": (DSL, WTI, GAL), "RBOB crack": (RBOB, WTI, GAL)}
print("\n  spread gap across the halt ($/bbl, long-first-leg spread): open(11:00) - close(08:00), and close(11:00) - close(08:00)")
HALT_SPREAD = {}
for nm, (a, w, k) in SP.items():
    row = []
    for dd in THU:
        if (a, dd) in GAPS and (w, dd) in GAPS:
            pa, oa, ea = GAPS[(a, dd)]
            pw, ow, ew = GAPS[(w, dd)]
            s_pre, s_open, s_end = (pa - pw), (oa - ow), (ea - ew)
            row.append((dd, s_open - s_pre, s_end - s_pre))
    HALT_SPREAD[nm] = row
    print("  %-13s %s" % (nm, " | ".join("%s open-gap %+.3f, 3h %+.3f" % (dd.strftime("%m-%d"), g, e) for dd, g, e in row) or "no data"))

# ---- H3 yardstick: same 08->11 change on other weekdays
print("\nH3. Yardstick: close(08:00)->close(11:00) spread change ($/bbl) on Mon, Tue, Wed, Fri in the window (n days printed) vs the Thursday values:")
for nm, (a, w, k) in SP.items():
    xs = []
    thu_vals = [e for _, _, e in HALT_SPREAD[nm]]
    cur = d0
    while cur <= d1:
        if cur.weekday() in (0, 1, 2, 4):
            b0 = base(cur)
            ca, cw, ca2, cw2 = CAN[a].get(b0 + 8 * 3600), CAN[w].get(b0 + 8 * 3600), CAN[a].get(b0 + 11 * 3600), CAN[w].get(b0 + 11 * 3600)
            if ca and cw and ca2 and cw2 and b0 + 12 * 3600 < CAND["ts"]:
                s0 = und(a, ca[4]) - und(w, cw[4])
                s1 = und(a, ca2[4]) - und(w, cw2[4])
                xs.append(s1 - s0)
        cur += dt.timedelta(days=1)
    print("  %-13s other weekdays n %2d: sd %.3f, mean |chg| %.3f, max |chg| %.3f ; Thursday values %s (mean |chg| %.3f)" % (
        nm, len(xs), sd(xs) if len(xs) > 1 else float("nan"), stt.mean(abs(x) for x in xs) if xs else float("nan"), max((abs(x) for x in xs), default=float("nan")),
        [round(x, 3) for x in thu_vals], stt.mean(abs(x) for x in thu_vals) if thu_vals else float("nan")))

# ---- H4 range and volume around the halt
print("\nH4. Range (high-low as bps of close) and volume of the candle before the halt (label 08:00), the WTI thin candle (label 09:00) and the first after (label 11:00), vs the median candle:")
for tk in P2:
    allr = [(r[2] - r[3]) / r[4] * 1e4 for r in CAND["candles"][tk] if r[4]]
    allv = [r[5] for r in CAND["candles"][tk]]
    cells = []
    for dd in THU:
        b0 = base(dd)
        if b0 + 12 * 3600 > CAND["ts"]:
            continue
        for lab, h in (("08", 8), ("09", 9), ("11", 11)):
            r = CAN[tk].get(b0 + h * 3600)
            if r:
                cells.append("%s/%s rng %.0f vol %.0f" % (dd.strftime("%m-%d"), lab, (r[2] - r[3]) / r[4] * 1e4, r[5]))
    print("  %-14s median range %.1f bps, median volume %.0f | %s" % (tk, stt.median(allr), stt.median(allv), "; ".join(cells)))

# ---- H5 today's tape/bars/snaps
print("\nH5. TODAY (Thu 12-24) from the ledger: tape ticks, 30-min bars and snapshots in the window 07:00-12:00Z (whatever the last sync holds):")
w0, w1 = U(2026, 12, 24, 7), U(2026, 12, 24, 12)
print("ledger last tape tick %s, last bar slot %s, last snapshot %s, data/health.json iso %s" % (
    F(TAPE[BR][-1][0], "%H:%M:%SZ"), F(BARS[BR][-1][0], "%H:%MZ"), F(FRAMES[-1][0], "%H:%M:%SZ"), json.load(open(ROOT + "/data/health.json")).get("iso")))
TODAY = {}
for tk in P2:
    tp = [r for r in TAPE[tk] if w0 <= r[0] < w1]
    miss = [r for r in tp if not (r[1] and r[2])]
    bb = [r for r in BARS[tk] if w0 <= r[0] < w1]
    bclosed = [r for r in bb if len(r) > 4 and r[4] == 0]
    sn = []
    for f in sorted(glob.glob(ROOT + "/data/snaps/2026-12-24/*.json.gz")):
        dd_ = json.load(gzip.open(f))
        q = (dd_.get("perps") or {}).get("P:" + tk)
        if q and w0 <= dd_["ts"] < w1:
            sn.append((dd_["ts"], q.get("open"), q.get("bid"), q.get("ask")))
    snc = [r for r in sn if not r[1]]
    TODAY[tk] = (tp, miss, bb, bclosed, sn, snc)
    print("  %-14s tape ticks %d, with bid or ask missing %d%s | bars %d, open=0 bars %d%s | snaps %d, open=0 snaps %d%s" % (
        tk, len(tp), len(miss), (" (first %s, last %s)" % (F(miss[0][0], "%H:%M:%S"), F(miss[-1][0], "%H:%M:%S"))) if miss else "",
        len(bb), len(bclosed), (" (first slot %s, last slot %s)" % (F(bclosed[0][0], "%H:%M"), F(bclosed[-1][0], "%H:%M"))) if bclosed else "",
        len(sn), len(snc), (" (first %s, last %s)" % (F(snc[0][0], "%H:%M:%S"), F(snc[-1][0], "%H:%M:%S"))) if snc else ""))
tp = TAPE[BR]
gaps_t = [(a[0], b[0]) for a, b in zip(tp, tp[1:]) if b[0] - a[0] > 300 and a[0] >= U(2026, 12, 23, 7)]
print("  tape time gaps > 5 min (ticks not recorded) in the last 24 h (Brent row): %s" % [(F(a, "%H:%M:%S"), F(b, "%H:%M:%S")) for a, b in gaps_t])
print("  tape price/spread rows around the window, Brent and WTI (every 5th tick 07:40-10:40Z):")
for tk in (BR, WTI, DSL, RBOB):
    rows = [r for r in TAPE[tk] if U(2026, 12, 24, 7, 40) <= r[0] <= U(2026, 12, 24, 10, 40)]
    print("   %-14s %s" % (tk, " ".join("%s %s/%s" % (F(r[0], "%H:%M"), r[1], r[2]) for r in rows[::5][:40])))
print("  30-min bar spread (ask-bid, bps of mid) by slot, 06:00-12:00Z today:")
for tk in P2:
    rows = [r for r in BARS[tk] if U(2026, 12, 24, 6) <= r[0] <= U(2026, 12, 24, 12)]
    print("   %-14s %s" % (tk, " ".join("%s:%s/%s" % (F(r[0], "%H%M"), ("%.1f" % (r[3] / r[1] * 1e4)) if r[3] is not None and r[1] else "None", r[4] if len(r) > 4 else "?") for r in rows)))

# ---- H5b: what the engine sees during the window (open flag stays 1; the book freezes wide)
print("\nH5b. TAPE (2-min ticks): first and last tick of today's window with the quoted spread above the bots' own 50 bps open-book filter (max_bar_sp_bps), per perp.")
print("     (the schedule `is_open` stayed true in the public reads, so the open flag cannot mark the halt; a wide frozen book can.)")
WIDE = 50.0
HW = {}
for tk in P2:
    rows = [r for r in TAPE[tk] if U(2026, 12, 24, 6) <= r[0] <= U(2026, 12, 24, 14) and r[1] and r[2]]
    wide = [r for r in rows if (r[2] - r[1]) / ((r[1] + r[2]) / 2) * 1e4 > WIDE]
    if not wide:
        print("   %-14s ticks %d, none above %.0f bps" % (tk, len(rows), WIDE))
        continue
    f0, l0 = wide[0], wide[-1]
    nxt = [r for r in rows if r[0] > l0[0]]
    prv = [r for r in rows if r[0] < f0[0]]
    contiguous = all(WIDE < (r[2] - r[1]) / ((r[1] + r[2]) / 2) * 1e4 for r in rows if f0[0] <= r[0] <= l0[0])
    HW[tk] = (f0[0], l0[0])
    print("   %-14s last normal tick %s (spread %.1f bps) | first wide tick %s (%.0f bps, bid %s ask %s) | last wide tick %s | first normal tick after %s (%.1f bps) | wide ticks %d of %d in between, contiguous %s | duration first-wide..first-normal-after %s" % (
        tk, F(prv[-1][0], "%H:%M:%S") if prv else "-", (prv[-1][2] - prv[-1][1]) / ((prv[-1][1] + prv[-1][2]) / 2) * 1e4 if prv else float("nan"),
        F(f0[0], "%H:%M:%S"), (f0[2] - f0[1]) / ((f0[1] + f0[2]) / 2) * 1e4, f0[1], f0[2], F(l0[0], "%H:%M:%S"),
        F(nxt[0][0], "%H:%M:%S") if nxt else "NOT YET", ((nxt[0][2] - nxt[0][1]) / ((nxt[0][1] + nxt[0][2]) / 2) * 1e4) if nxt else float("nan"),
        len(wide), sum(1 for r in rows if f0[0] <= r[0] <= l0[0]), contiguous,
        ("%.1f min" % ((nxt[0][0] - f0[0]) / 60)) if nxt else "open-ended (>= %.1f min so far)" % ((l0[0] - f0[0]) / 60)))
    lasts = [r[3] for r in rows if f0[0] <= r[0] <= l0[0]]
    refs = [r[4] for r in rows if f0[0] <= r[0] <= l0[0]]
    print("      in the window: distinct `last` values %d (frozen = 1), distinct ref values %d (the index keeps moving), ref range %.4f..%.4f" % (len(set(lasts)), len(set(refs)), min(refs), max(refs)))

print("\nH5e. TODAY's gap across the halt (tape mids; underlying $/bbl; products x42): last normal tick before -> first normal tick after, plus the index `ref` over the same ticks:")
def tape_at(tk, lo, hi, pick):
    rows = [r for r in TAPE[tk] if lo <= r[0] <= hi and r[1] and r[2]]
    return rows[0] if pick == "first" else rows[-1]
if all(tk in HW for tk in P2):
    b_row = {tk: tape_at(tk, U(2026, 12, 24, 7, 55), U(2026, 12, 24, 8, 0), "last") for tk in P2}
    a_row = {tk: tape_at(tk, U(2026, 12, 24, 10, 0, ), U(2026, 12, 24, 10, 10), "first") for tk in P2}
    a_row = {tk: [r for r in TAPE[tk] if r[0] >= HW[tk][1] + 1 and r[1] and r[2] and (r[2] - r[1]) / ((r[1] + r[2]) / 2) * 1e4 <= WIDE][0] for tk in P2}
    mid = lambda r: (r[1] + r[2]) / 2
    und2 = lambda tk, v: v / CS[tk] if tk in (BR, WTI) else v * GAL
    for tk in P2:
        print("   %-14s before %s mid %.4f ref %.4f (%.2f) | after %s mid %.4f ref %.4f (%.2f) | mid gap %+.3f $/bbl, ref gap %+.3f $/bbl" % (
            tk, F(b_row[tk][0], "%H:%M:%S"), mid(b_row[tk]), b_row[tk][4], und2(tk, mid(b_row[tk])), F(a_row[tk][0], "%H:%M:%S"), mid(a_row[tk]), a_row[tk][4], und2(tk, mid(a_row[tk])),
            und2(tk, mid(a_row[tk])) - und2(tk, mid(b_row[tk])), und2(tk, a_row[tk][4]) - und2(tk, b_row[tk][4])))
    for nm, (a, w, k) in SP.items():
        sb = und2(a, mid(b_row[a])) - und2(w, mid(b_row[w]))
        sa = und2(a, mid(a_row[a])) - und2(w, mid(a_row[w]))
        rb = und2(a, b_row[a][4]) - und2(w, b_row[w][4])
        ra = und2(a, a_row[a][4]) - und2(w, a_row[w][4])
        print("   %-13s spread before %.3f after %.3f gap %+.3f $/bbl (ref-based %+.3f) ; $ at the bots' sizing (%.1f bbl): %+.1f" % (
            nm, sb, sa, sa - sb, ra - rb, 2500.0 / (0.5 * (und2(a, mid(b_row[a])) + und2(w, mid(b_row[w])))) if a != BR else 2500.0 / und2(BR, mid(b_row[BR])), (sa - sb) * (2500.0 / (0.5 * (und2(a, mid(b_row[a])) + und2(w, mid(b_row[w])))) if a != BR else 2500.0 / und2(BR, mid(b_row[BR])))))

print("\nH5f. FUND-WIDE MARKING during the window (data/ticks.jsonl aum, data/equity per-bot csv; read-only ledger; CAUSE NOT ATTRIBUTED beyond the coincidence in time):")
tk_ = [json.loads(l) for l in open(ROOT + "/data/ticks.jsonl")]
def aum_at(t):
    c = [r for r in tk_ if r["ts"] <= t]
    return c[-1]["aum"] if c else None
for hh, mm in ((7, 57), (8, 1), (8, 13), (8, 52), (9, 57), (10, 1), (10, 5)):
    print("   fund AUM at %02d:%02dZ: $%.0f" % (hh, mm, aum_at(U(2026, 12, 24, hh, mm))))
eq = {}
for ln in open(ROOT + "/data/equity/2026-12-24.csv"):
    r = ln.strip().split(",")
    if len(r) >= 3 and r[1].startswith("P") and not r[1].startswith("POD"):
        eq.setdefault(r[1], []).append((float(r[0]), float(r[2])))
def eq_at(sr, t):
    c = [v for ts, v in sr if ts <= t]
    return c[-1] if c else None
print("   bots whose equity moved by more than $0.5 between 07:57Z and 09:50Z (equity csv, slow ticks):")
for b, sr in sorted(eq.items()):
    a, m_, z_ = eq_at(sr, U(2026, 12, 24, 7, 57)), eq_at(sr, U(2026, 12, 24, 9, 50)), eq_at(sr, U(2026, 12, 24, 10, 8))
    if a is not None and abs(a - m_) > 0.5:
        print("     %-6s 07:57 %.2f -> 09:50 %.2f -> 10:08 %.2f" % (b, a, m_, z_))
print("   open perp positions in data/accounts now (ticker: signed contracts):", {os.path.basename(f)[:-5]: {k: round(v["q"], 1) for k, v in (json.load(open(f)).get("perp") or {}).items() if v.get("q")} for f in sorted(glob.glob(ROOT + "/data/accounts/*.json")) if any(v.get("q") for v in (json.load(open(f)).get("perp") or {}).values())})

print("\nH5c. FRAMES in the window (data/snaps, slow ticks): open flag, spread, mid minus ref (the index) in bps, what a taker exit would cross vs ref (bps):")
for T, pp in FRAMES:
    if not (U(2026, 12, 24, 7, 20) <= T <= U(2026, 12, 24, 11, 30)):
        continue
    cells = []
    for tk in P2:
        q = pp[tk]
        mid = (q["bid"] + q["ask"]) / 2
        cells.append("%s open=%s sp %.0f mid-ref %+.0f sell-at-bid %+.0f buy-at-ask %+.0f" % (tk[2:7], q["open"], (q["ask"] - q["bid"]) / mid * 1e4, (mid - q["ref"]) / q["ref"] * 1e4,
                                                                                         (q["bid"] - q["ref"]) / q["ref"] * 1e4, (q["ask"] - q["ref"]) / q["ref"] * 1e4))
    print("   %s | %s" % (F(T, "%H:%M:%SZ"), " | ".join(cells)))

print("\nH5d. WHAT THE LIVE PARENT BOTS DO with a position HELD at each frame in the window (real engine Context; $2,500 per leg; memory as after an entry; both sides;")
print("     crossing cost = what the displayed book charges the reduce-only closes versus the index `ref` of that frame, in $; positive = a cost). z is the parents' own z at that frame.")
EXIT_COST = {}
for T, pp in FRAMES:
    if not (U(2026, 12, 24, 7, 20) <= T <= U(2026, 12, 24, 11, 30)):
        continue
    out = []
    for nm, cls, posf, memf in (("P2-03", PBW, pos_bw, MEM_BW), ("P2-04 diesel", PCR, pos_cr, MEM_CR)):
        for side in (1, -1):
            pos = {k: v * side for k, v in posf(pp).items()}
            mem = memf(T)
            mem["st"]["side"] = side
            ctx = make_ctx(T, pp, pos=pos, mem=mem)
            bot = cls({})
            bot.on_tick(ctx)
            if cls is PBW:
                s_now = ctx.perp_mid(BR) / CS[BR] - ctx.perp_mid(WTI) / CS[WTI]
                fit = bot.fit_(bot.series_(ctx) + [s_now])
            else:
                s_now = GAL * ctx.perp_mid(DSL) / CS[DSL] - ctx.perp_mid(WTI) / CS[WTI]
                fit = bot.fit_(bot.series_(ctx, DSL) + [s_now])
            z = (s_now - fit["mu"]) / fit["sd"] if fit else float("nan")
            cost = 0.0
            for o in ctx.orders:
                tk = o["inst"][2:]
                q = pp[tk]
                cost += o["qty"] * ((q["ref"] - q["bid"]) if o["side"] == "sell" else (q["ask"] - q["ref"]))
            tags = sorted({o.get("tag") for o in ctx.orders})
            EXIT_COST[(T, nm, side)] = (cost, tags, z)
            out.append("%s %+d: z %+.2f %s%s" % (nm, side, z, tags if ctx.orders else "no order", (" cross $%.1f" % cost) if ctx.orders else ""))
    print("   %s | %s" % (F(T, "%H:%M:%SZ"), " | ".join(out)))

# ---- live reads
print("\nLIVE public reads (hand-copied into research/notes/p2-holiday-halt-2026-12-24.live.json at the fetched_at times):")
for rd in LIVE["reads"]:
    for tk, v in rd["markets"].items():
        print("  %s  %-14s is_open %s pre_open %s next_close_ts %s%s next_open_ts %s halt_sources %s status %s bid %s ask %s" % (
            rd["fetched_at"], tk, v["is_open"], v["is_pre_open"], v["next_close_ts"], (" (%s)" % F(v["next_close_ts"], "%a %m-%d %H:%MZ")) if v["next_close_ts"] else "",
            v["next_open_ts"], v["halt_sources"], v["status"], v["bid"], v["ask"]))

# ======================================================================================================== H6 2h distribution
H("H6. COST OF BEING UNABLE TO EXIT FOR ABOUT TWO HOURS: 2-hour spread-change distribution on 30 days of hourly candles, $2,500 per leg")


def closes(tk):
    return {r[0]: r[4] for r in CAND["candles"][tk] if r[4]}


C = {tk: closes(tk) for tk in P2}


def pnl_bw(L0, L2):
    """long Brent / short WTI, $2,500 per leg at L0: bbl = 2500/P (und), P&L = bbl_A*dA - bbl_B*dB = 2500*(rA - rB)."""
    a0, a2, w0_, w2 = C[BR][L0], C[BR][L2], C[WTI][L0], C[WTI][L2]
    return 2500.0 * (a2 / a0 - w2 / w0_)


def pnl_cr(prod):
    def f(L0, L2):
        p0, p2_, w0_, w2 = C[prod][L0], C[prod][L2], C[WTI][L0], C[WTI][L2]
        sa0, sb0 = p0 / CS[prod], w0_ / CS[WTI]
        leg = 0.5 * (GAL * sa0 + sb0)
        bbl = 2500.0 / leg
        return bbl * ((GAL * p2_ / CS[prod] - w2 / CS[WTI]) - (GAL * sa0 - sb0))
    return f


def spread_chg(a, w, k):
    return lambda L0, L2: (und(a, C[a][L2]) * 1.0 - und(w, C[w][L2])) - (und(a, C[a][L0]) - und(w, C[w][L0]))


MEAS = (("Brent-WTI (long Brent/short WTI)", BR, pnl_bw, spread_chg(BR, WTI, 1)), ("diesel crack (long diesel/short WTI)", DSL, pnl_cr(DSL), spread_chg(DSL, WTI, 1)),
        ("RBOB crack (long RBOB/short WTI)", RBOB, pnl_cr(RBOB), spread_chg(RBOB, WTI, 1)))
random.seed(7)
H6 = {}
for nm, a, pf, sf in MEAS:
    w = WTI
    labs = sorted(set(C[a]) & set(C[w]))
    s_ = set(labs)
    wins = [L for L in labs if (L + 3600) in s_ and (L + 7200) in s_]       # contiguous: three labels present = two full trading hours
    # exclude windows whose end label lies in a halted 09/10 Thursday hour is already implied; contiguous means no missing label inside
    pv = [pf(L, L + 7200) for L in wins]
    sv = [sf(L, L + 7200) for L in wins]
    disj = [pf(L, L + 7200) for L in wins if (int(L // 3600) % 2 == 0)]
    days = sorted({F(L, "%m-%d") for L in wins})
    byday = {}
    for L, v in zip(wins, pv):
        byday.setdefault(F(L, "%m-%d"), []).append(v)

    def stat(vals):
        return sd(vals), pct(vals, .05), pct(vals, .95), pct([abs(x) for x in vals], .95), max(abs(x) for x in vals)

    S = stat(pv)
    boots_sd, boots_p95 = [], []
    for _ in range(2000):
        draw = [random.choice(days) for _ in days]
        vals = [v for dd in draw for v in byday[dd]]
        boots_sd.append(sd(vals))
        boots_p95.append(pct([abs(x) for x in vals], .95))
    Sd = stat(disj)
    print("%s: %d contiguous 2h windows over %d day clusters (%d disjoint)" % (nm, len(pv), len(days), len(disj)))
    print("   overlapping : sd $%.2f   5th %+.2f   95th %+.2f   p95|chg| $%.2f   max|chg| $%.2f   (per $2,500/leg)" % S)
    print("   disjoint    : sd $%.2f   5th %+.2f   95th %+.2f   p95|chg| $%.2f   max|chg| $%.2f" % Sd)
    print("   day-cluster bootstrap 95%% CI: sd $%.2f-$%.2f ; p95|chg| $%.2f-$%.2f" % (pct(boots_sd, .025), pct(boots_sd, .975), pct(boots_p95, .025), pct(boots_p95, .975)))
    print("   spread change in $/bbl: sd %.3f, p95|chg| %.3f, max|chg| %.3f ; $ per $/bbl at the bots' sizing: %.1f bbl (median)" % (
        sd(sv), pct([abs(x) for x in sv], .95), max(abs(x) for x in sv), 2500.0 / (0.5 * (und(a, C[a][wins[-1]]) + und(w, C[w][wins[-1]])))))
    top = sorted(zip(wins, pv), key=lambda x: -abs(x[1]))[:4]
    print("   largest |change| windows (start label, $): %s" % ", ".join("%s $%+.1f" % (F(L, "%m-%d %H:%MZ"), v) for L, v in top))
    # POST-HOC (declared as such): the known one-leg bad Brent print at label Tue 11-24 22:00Z (desk NOTES 2026-12-20/22, p2-event-spread note) is
    # excluded in a second line; windows whose three labels include 11-24 22:00Z or the 11-25 00:00Z label that unwinds it.
    BAD = {U(2026, 11, 24, 22), U(2026, 11, 25, 0)}
    keep = [(L, v) for L, v in zip(wins, pv) if not ({L, L + 3600, L + 7200} & BAD)]
    kv = [v for _, v in keep]
    kdays = sorted({F(L, "%m-%d") for L, _ in keep})
    kby = {}
    for L, v in keep:
        kby.setdefault(F(L, "%m-%d"), []).append(v)
    kb_sd, kb_p = [], []
    for _ in range(2000):
        vals = [x for dd in [random.choice(kdays) for _ in kdays] for x in kby[dd]]
        kb_sd.append(sd(vals))
        kb_p.append(pct([abs(x) for x in vals], .95))
    kd = [v for L, v in keep if int(L // 3600) % 2 == 0]
    print("   EX the 11-24/25 bad-print windows (POST-HOC, %d removed): n %d over %d day clusters | overlapping sd $%.2f, 5th %+.2f, 95th %+.2f, p95|chg| $%.2f, max $%.2f | "
          "disjoint sd $%.2f, p95|chg| $%.2f | bootstrap 95%% CI sd $%.2f-$%.2f, p95|chg| $%.2f-$%.2f" % (
              len(pv) - len(kv), len(kv), len(kdays), sd(kv), pct(kv, .05), pct(kv, .95), pct([abs(x) for x in kv], .95), max(abs(x) for x in kv),
              sd(kd), pct([abs(x) for x in kd], .95), pct(kb_sd, .025), pct(kb_sd, .975), pct(kb_p, .025), pct(kb_p, .975)))
    for thr in (10.0, 20.0, 30.0):
        print("   share of the %d windows (EX bad print) with |change| >= $%.0f: %.1f%%" % (len(kv), thr, 100.0 * sum(1 for v in kv if abs(v) >= thr) / len(kv)))
    H6[nm] = (len(pv), len(days), S, Sd)
    # the Thursday halt windows themselves: close(08:00)-> close(11:00) is 3 h; and the 2h piece close(08) -> close(10) does not exist (no label 10)
    hv = []
    for dd in THU:
        b0 = base(dd)
        if b0 + 12 * 3600 > CAND["ts"]:
            continue
        L0, L3 = b0 + 8 * 3600, b0 + 11 * 3600
        if L0 in C[a] and L3 in C[a] and L0 in C[w] and L3 in C[w]:
            hv.append((dd.strftime("%m-%d"), pf(L0, L3)))
    print("   the real Thursday halt, close(08:00)->close(11:00) (3 h, includes the reopen gap): %s" % (", ".join("%s $%+.2f" % x for x in hv) or "no data"))

# ---- stop-distance context: the bots' own stop and typical edge
print("\nContext for the dollars (from the bots' own PARAMS): z_stop 4.0 and the expected take-profit gain per trade (0.03-0.10 $/bbl gross per SPREADMR-206 note) -> see the note.")
print("Bots' flatten rules vs the Thursday window: grep of the four strategy files for any weekday-3 (Thursday) rule or a maintenance reference:")
for fn in ("p2_brent_wti_ou_m2.py", "p2_crack_ou_m1.py", "p2_brent_wti_ou_m3.py", "p2_crack_ou_m2.py"):
    src = open(ROOT + "/strategies/p2_spreads/" + fn).read()
    print("  %-26s 'wd == 3' %s ; 'maint' %s ; 'Thanksgiving' appears (holiday rule) %s" % (fn, "wd == 3" in src, "maint" in src.lower(), "Thanksgiving" in src))


# ======================================================================================================== S. published schedule
H("S. THE EXCHANGE'S PUBLISHED SCHEDULE (outside source, opened 2026-12-24 ~07:29Z with WebFetch; the tool returns a model summary of the page, so the quoted strings are as returned)")
print("""Source 1: https://help.kalshi.com/en/articles/18550546-what-are-perps-trading-hours (page copy stamped retrieved 2026-12-23 01:59 UTC):
  "Weekly maintenance: Every Thursday from 3am to 5am ET, all perps are unavailable."  "Scheduled maintenance and exchange-wide pauses override these hours."
  WTI and Brent: Sun 6pm - Fri 5pm ET with a daily pause 5pm-6pm Mon-Thu; Henry Hub, RBOB, diesel: Sun 6pm - Fri 5pm ET, no daily pause.
  Thu Dec 24 2026: "Aluminum, copper, and energy close at 1:45pm" ET.  Fri Dec 25: energy closed.  Thu Dec 31: energy closes at 5pm.  Fri Jan 1 2027: energy closed.
Source 2: https://docs.kalshi.com/getting_started/maintenance_and_pauses : "Every Thursday from 3:00 AM to 5:00 AM ET, Kalshi runs scheduled maintenance." (page itself does not say perps)
Source 3: https://help.kalshi.com/trading/what-are-trading-hours (event markets): Thursday '22 hours (closed for maintenance 3:00-5:00 AM ET)'.""")
est = 5      # EST = UTC-5 on 2026-11-26 .. 2027-03-14 (US DST starts 2027-03-14); EDT = UTC-4
print("conversion checks (EST = UTC-5 from 2026-11-01 to 2027-03-14):")
print("  Thu maintenance 03:00-05:00 ET = %02d:00-%02d:00Z in EST (candle evidence: 38 of 38 perp-Thursday cells missing 09:00 and/or 10:00 labels = no candle 08:00-10:00Z) ; in EDT it moves to 07:00-09:00Z" % (3 + est, 5 + est))
print("  Thu 12-24 energy close 1:45pm ET = %s ; schedule.next_close_ts %s = %s -> equal: %s" % (F(U(2026, 12, 24, 13 + est, 45), "%H:%MZ"), CLOSE_TODAY, F(CLOSE_TODAY, "%H:%MZ"), U(2026, 12, 24, 13 + est, 45) == CLOSE_TODAY))
print("  Thu 12-31 energy close 5pm ET = %02d:00Z ; Brent/WTI daily pause 5-6pm ET = %02d:00-%02d:00Z (candle gap 22:00-23:00Z, section T6/H1)" % (17 + est, 17 + est, 18 + est))
print("  Guards vs the published Dec 31 close (22:00Z): m3 flat window from %.1fZ, m2 (eve of Jan 1) flat from %.1fZ and no-entry from %.1fZ: both flatten 5-7 h before a 22:00Z close (over-cautious, safe)." % (
    MBW.PARAMS["hol_flat_h"], MCR.PARAMS["hol_close_utc"] - MCR.PARAMS["hol_flat_h"], MCR.PARAMS["hol_close_utc"] - MCR.PARAMS["hol_noentry_h"]))
print("  DST hazard: all of these are ET rules. From Sun 2027-03-14 ET = UTC-4: maintenance 07:00-09:00Z, a 1:45pm ET early close 17:45Z. A guard written in UTC hours for the winter offset has one hour LESS margin before a summer early close:")
print("   m2 default flat 17:00Z + 30.5 min lag = 17:30Z vs a 17:45Z early close -> %d min margin; m3 15:00Z is safe." % (17 * 60 + 45 - (17 * 60 + 30)))
