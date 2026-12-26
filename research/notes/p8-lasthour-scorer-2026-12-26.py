"""P8 last-hour shoulder maker: FROZEN forward scorer (MAKER-820). Quant P8, 2026-12-26. Read-only on data/. stdlib + engine.panel.

Usage (repo root):
    python3 -I research/notes/p8-lasthour-scorer-2026-12-26.py --bot P8-0X [--series KXBRENTD|KXNATGASD]
    python3 -I research/notes/p8-lasthour-scorer-2026-12-26.py --selftest
    (optional, no effect on any rule: --data DIR, --now UNIX_TS to re-run a past moment)

Written BEFORE any fill of the bot exists. Every constant below is the pre-declared one (research/ideas/MAKER-820.md "Kill condition"
and strategies/p8_flow/p8_brent_lasthour_maker.py PARAMS); nothing is tuned and the output has no degrees of freedom except the clock.
The scorer reads the ledger exactly as p8-05-fill-scorer-2026-12-26.py does: data/fills/*.jsonl (bot, side buy/sell, inst, qty, px, fee,
maker; new rows may carry oid and posted_ts), data/accounts/<bot>.json (roster, module, born, resting orders), results from
engine.panel.outcomes(data) (meta/settled.json on top), quotes from engine.panel.frames(data).

DEFINITIONS (frozen)
  event      the market id without its last "-T..." segment (K:KXBRENTD-26DEC2817). Nested rungs of one close are ONE bet.
  day        the UTC calendar day of the event's close. Events closing on one UTC day are ONE day (the bootstrap cluster).
  in-band    a market of the series with a numeric "greater" strike, active, quoted two-sided (0 < yb < ya < 1), spread ya-yb <= 0.05
             and YES mid in [0.10, 0.25), seen in a recorded frame whose close-minus-frame-time is in [0.5 h, 1.6 h] (both ends inclusive,
             tested in whole seconds 1800..5760; prices tested in integer 0.01-cent units so 0.09/0.11 is mid exactly 0.10: no float edge).
             These are the bot's own eligibility constants (PARAMS mid_lo/mid_hi/max_spread/h_lo/h_hi), not the trader's BANDS.
  closed     close <= now. Incidence universe U = closed events whose whole 1.6 h window began on/after the seat time (account `born`;
             with no seated bot: the first recorded frame). A frame later than `now` is never read.
  filled     an event with at least one fill row of the bot in the series (any lots >= 1; one lot is enough).
  settled    an event that closed and in which every rung still held (net lots > 0) has a result in outcomes.
  YES hit    a settled event in which some rung held NO (net lots > 0) has yes payout 1. Counted once per event (nested rungs).
  P&L        per event, dollars: sum over rungs of  -buy cost - buy fees + sell proceeds - sell fees + net lots * payout of the held side,
             payout from outcomes (NOT from the ledger's settle rows, which are only reconciled and printed). Fees are the fill rows' `fee`
             (row total dollars). A rung held to settlement is paid yes payout for Y, 1-yes for N.
  maker fill the row's `maker` flag is true. A false flag on this post-only bot is printed as TAKER and counted, never hidden.
  orders     "posted" = what the ledger can show: orders that filled (rows grouped by oid; rows without oid count one each) plus orders
             still resting in data/accounts/<bot>.json. An order that expired unfilled leaves NO trace in the ledger: not countable.
  bootstrap  95% cluster bootstrap of the per-event mean P&L over UTC days of settled filled events: BOOT = 4000 draws, SEED = 820,
             random.Random, n picks of rng.randrange(n) per draw, sorted, lower = est[int(0.025*BOOT)], upper = est[int(0.975*BOOT) - 1].
             With fewer than 2 days: n/a.

KILL RULE, as pre-declared, resolved as follows (the resolutions are the ones the PM should confirm before the seat):
  1. After 8 SETTLED events in which the bot filled, evaluated on the FIRST 8 by close (ties by event id) and frozen there: KILL if 2 or
     more of those 8 events were YES hits against held NO, or if their P&L after fees is negative (< -$0.000001: exactly zero is not negative).
     Fewer than 8: 'NOT DUE: k of 8 filled events' (hits and P&L so far are printed as information only, no early kill).
  2. Idle: KILL if now - (last fill of the bot in the series, else born) >= 5 days. Literal reading: resting orders do not excuse it
     (the Referee's own idle rule does; its condition is printed beside).
  3. No quote: KILL if at least 20 distinct close days (UTC) are in U and not one event in U had an in-band rung.
  Else 'KEEP' when k >= 8, else 'NOT DUE'. The verdict line is: `verdict: KILL`, `verdict: KEEP` or `verdict: NOT DUE: k of 8 filled events`.
  Bot not in data/accounts, or its module does not contain "lasthour_maker": prints `no fills` and the verdict NOT DUE: 0 of 8 (no clock runs).
Series KXNATGASD uses the same constants (the bot's band is in dollars of YES mid, not in strikes); the rule text is the Brent one.
"""
import glob
import gzip
import json
import math
import os
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ---- frozen constants -------------------------------------------------------------------------------------------------------------
SERIES_DEFAULT = "KXBRENTD"
SERIES_OK = ("KXBRENTD", "KXNATGASD")
MID_LO_U = 1000            # YES mid >= 0.10   (units of 0.01 cent: price * 1e4)
MID_HI_U = 2500            # YES mid <  0.25
SPREAD_MAX_U = 500         # ya - yb <= 0.05
H_LO_S = 1800              # 0.5 h before the close, seconds
H_HI_S = 5760              # 1.6 h before the close, seconds
KILL_EVENTS = 8
KILL_HITS = 2
IDLE_DAYS = 5
NOQUOTE_DAYS = 20
BOOT, SEED = 4000, 820
PNL_TOL = 1e-6             # dollars: float noise only; a P&L of exactly 0 is not negative
MODULE_KEY = "lasthour_maker"
EPS = 1e-9
DAY = 86400.0


# ---- small helpers ----------------------------------------------------------------------------------------------------------------
def iso(ts):
    return time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(ts))


def utc_day(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def split_inst(inst):
    body, side = inst.rsplit(":", 1)
    return body, side


def event_of(mid):
    return mid.rsplit("-", 1)[0]


def series_of(mid):
    return mid.split(":", 1)[-1].split("-")[0]


def rung_of(mid):
    return mid.rsplit("-", 1)[-1]


def cents(x):
    return "%+.2f" % x


def band_check(m):
    """(in band?, reason). Reasons: strike, closed, one_sided, wide, mid_out."""
    s = m.get("strike") or {}
    if s.get("type") != "greater" or s.get("floor") is None:
        return False, "strike"
    if m.get("status") not in (None, "active"):
        return False, "closed"
    yb, ya = m.get("yb"), m.get("ya")
    if yb is None or ya is None:
        return False, "one_sided"
    b, a = int(round(float(yb) * 1e4)), int(round(float(ya) * 1e4))
    if not (0 < b < a < 10000):
        return False, "one_sided"
    if a - b > SPREAD_MAX_U:
        return False, "wide"
    if not (2 * MID_LO_U <= a + b < 2 * MID_HI_U):
        return False, "mid_out"
    return True, ""


# ---- ledger readers ---------------------------------------------------------------------------------------------------------------
def load_fills(data, bot):
    rows = []
    for f in sorted(glob.glob(os.path.join(data, "fills", "*.jsonl"))):
        with open(f) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if r.get("bot") == bot:
                    rows.append(r)
    return sorted(rows, key=lambda r: r["ts"])


def load_acct(data, bot):
    p = os.path.join(data, "accounts", bot + ".json")
    if not os.path.exists(p):
        return None
    with open(p) as fh:
        return json.load(fh)


def real_inputs(data, now):
    """(frames iterator, outcomes) from the permanent panel."""
    sys.path.insert(0, ROOT)
    from engine import panel
    return panel.frames(data), panel.outcomes(data)


# ---- incidence: what the market quoted -------------------------------------------------------------------------------------------
def scan(frames, series, now):
    """One pass over recorded frames. {event: {close, win_frames, obs, reasons, inband:[(fts, mid, yb, ya)]}}, first frame ts."""
    ev, first = {}, None
    for fr in frames:
        fts = fr.get("ts")
        if fts is None or fts > now or fr.get("ok") is False:
            continue
        first = fts if first is None else min(first, fts)
        for m in fr.get("markets") or []:
            mid = m.get("id") or ""
            if (m.get("series") or series_of(mid)) != series or m.get("close") is None:
                continue
            e = m.get("event") or event_of(mid)
            rec = ev.setdefault(e, {"close": float(m["close"]), "win_frames": set(), "obs": 0, "reasons": {}, "inband": []})
            dt = rec["close"] - fts
            if not (H_LO_S - 1e-6 <= dt <= H_HI_S + 1e-6):
                continue
            rec["win_frames"].add(fts)
            rec["obs"] += 1
            ok, why = band_check(m)
            if ok:
                rec["inband"].append((fts, mid, m["yb"], m["ya"]))
            else:
                rec["reasons"][why] = rec["reasons"].get(why, 0) + 1
    return ev, first


# ---- the score --------------------------------------------------------------------------------------------------------------------
def seated(acct):
    return acct is not None and MODULE_KEY in str(acct.get("module") or "")


def build(bot, series, acct, fills, outs, ev, first_ts, now):
    """Pure function of its inputs. Returns the report dict."""
    rep = {"bot": bot, "series": series, "now": now, "acct": acct, "seated": seated(acct)}
    since = float(acct["born"]) if rep["seated"] and acct.get("born") is not None else first_ts
    rep["since"] = since
    rows = [r for r in fills if r.get("side") in ("buy", "sell") and isinstance(r.get("inst"), str)
            and series_of(split_inst(r["inst"])[0]) == series and r["ts"] <= now] if rep["seated"] else []
    rep["fill_rows"] = rows
    by_ev = {}
    for r in rows:
        by_ev.setdefault(event_of(split_inst(r["inst"])[0]), []).append(r)
    resting = [o for o in ((acct or {}).get("orders") or []) if rep["seated"] and isinstance(o.get("inst"), str)
               and series_of(split_inst(o["inst"])[0]) == series]
    rest_by_ev = {}
    for o in resting:
        rest_by_ev.setdefault(event_of(split_inst(o["inst"])[0]), []).append(o)
    # incidence universe
    U = []
    if since is not None:
        for e, r in ev.items():
            if r["close"] <= now and r["close"] - H_HI_S >= since - 1e-6:
                U.append(e)
    rep["U"] = sorted(U, key=lambda e: (ev[e]["close"], e))
    rep["inband_events"] = [e for e in rep["U"] if ev[e]["inband"]]
    rep["trading_days"] = len({utc_day(ev[e]["close"]) for e in rep["U"]})
    names = set(rep["U"]) | set(by_ev)
    out = []
    for e in names:
        er = ev.get(e)
        close = er["close"] if er else None
        ers = by_ev.get(e, [])
        d = {"event": e, "close": close, "day": utc_day(close) if close is not None else None, "in_U": e in rep["U"],
             "inband": (bool(er["inband"]) if er else None), "scan": er, "rows": ers, "resting": rest_by_ev.get(e, [])}
        # orders visible
        groups = {}
        for i, r in enumerate(ers):
            k = ("oid", r["oid"]) if r.get("oid") is not None else ("row", i)
            g = groups.setdefault(k, {"oid": r.get("oid"), "posted_ts": r.get("posted_ts"), "inst": r["inst"], "rows": []})
            g["rows"].append(r)
        d["orders_filled"] = list(groups.values())
        d["orders_n"] = len(groups) + len(d["resting"])
        # rungs
        toks = {}
        for r in ers:
            t = toks.setdefault(r["inst"], {"bq": 0.0, "bc": 0.0, "bf": 0.0, "sq": 0.0, "sp": 0.0, "sf": 0.0})
            q, px, fee = float(r["qty"]), float(r["px"]), float(r.get("fee") or 0.0)
            if r["side"] == "buy":
                t["bq"] += q
                t["bc"] += q * px
                t["bf"] += fee
            else:
                t["sq"] += q
                t["sp"] += q * px
                t["sf"] += fee
        rungs, pnl, pending, hit, sells = [], 0.0, False, False, False
        for inst in sorted(toks):
            t = toks[inst]
            body, side = split_inst(inst)
            net = t["bq"] - t["sq"]
            res = outs.get(body)
            yes = None if res is None else float(res[0])
            cash = -t["bc"] - t["bf"] + t["sp"] - t["sf"]
            if abs(net) < 1e-9:
                net, payoff, status = 0.0, 0.0, "flat"
            elif yes is None:
                payoff, status = None, "pending"
            else:
                payoff = net * (yes if side == "Y" else 1.0 - yes)
                if yes >= 1 - EPS:
                    status = "YES"
                elif yes <= EPS:
                    status = "NO"
                else:
                    status = "PARTIAL %.3f" % yes
            rp = None if payoff is None else cash + payoff
            if payoff is None:
                pending = True
            else:
                pnl += rp
            if net > 0 and side == "N" and yes is not None and yes >= 1 - EPS:
                hit = True
            sells = sells or t["sq"] > 0
            rungs.append({"mid": body, "side": side, "lots": t["bq"], "net": net, "avg": (t["bc"] / t["bq"] if t["bq"] else None),
                          "fee": t["bf"] + t["sf"], "yes": yes, "status": status, "pnl": rp, "sold": t["sq"]})
        d["rungs"] = rungs
        d["pnl"] = round(pnl, 6) if (ers and not pending) else None
        d["filled"] = bool(ers)
        closed = close is not None and close <= now
        d["settled"] = bool(ers) and not pending and closed
        d["hit"] = hit
        d["has_sell"] = sells
        d["held_yes"] = any(r["side"] == "Y" and r["net"] > 0 for r in rungs)
        d["lots"] = sum(float(r["qty"]) for r in ers if r["side"] == "buy")
        d["fees"] = sum(float(r.get("fee") or 0.0) for r in ers)
        out.append(d)
    out.sort(key=lambda d: (d["close"] if d["close"] is not None else 9e18, d["event"]))
    rep["events"] = out
    filled = [d for d in out if d["filled"]]
    settled = [d for d in filled if d["settled"]]
    rep["filled"], rep["settled"] = filled, settled
    rep["pnl"] = round(sum(d["pnl"] for d in settled), 6)
    rep["hits"] = sum(1 for d in settled if d["hit"])
    rep["fees"] = sum(d["fees"] for d in filled)
    rep["taker_rows"] = [r for r in rows if r["side"] == "buy" and not r.get("maker")]
    # per-day clusters and CI
    days = {}
    for d in settled:
        c = days.setdefault(d["day"], [0.0, 0])
        c[0] += d["pnl"]
        c[1] += 1
    rep["days"] = days
    rep["mean"] = (rep["pnl"] / len(settled)) if settled else None
    rep["ci"] = boot_ci([(v[0], v[1]) for _, v in sorted(days.items())])
    rep["kill"] = kill_rule(rep, ev)
    return rep


def boot_ci(clusters):
    """clusters: [(sum of per-event P&L, events)]. (lo, hi) of the per-event mean, or None with fewer than 2 clusters."""
    n = len(clusters)
    if n < 2:
        return None
    rng = random.Random(SEED)
    est = []
    for _ in range(BOOT):
        s = [clusters[rng.randrange(n)] for _ in range(n)]
        est.append(sum(x[0] for x in s) / sum(x[1] for x in s))
    est.sort()
    return est[int(0.025 * BOOT)], est[int(0.975 * BOOT) - 1]


def kill_rule(rep, ev):
    now, k = rep["now"], len(rep["settled"])
    first = rep["settled"][:KILL_EVENTS]          # settled filled events are already in (close, event) order
    f_hits = sum(1 for d in first if d["hit"])
    f_pnl = round(sum(d["pnl"] for d in first), 6)
    res = {"k": k, "first_n": len(first), "f_hits": f_hits, "f_pnl": f_pnl, "reasons": [], "lines": []}
    due = k >= KILL_EVENTS
    t1 = due and f_hits >= KILL_HITS
    t2 = due and f_pnl < -PNL_TOL
    acct = rep["acct"]
    if rep["seated"]:
        born = float(acct.get("born") or now)
        last = max([r["ts"] for r in rep["fill_rows"]] + [born])
        idle_s = now - last
        t3 = idle_s >= IDLE_DAYS * DAY - 1e-6
        t4 = len({utc_day(ev[e]["close"]) for e in rep["U"]}) >= NOQUOTE_DAYS and not rep["inband_events"]
        ref_ex = bool(acct.get("pos")) or bool(acct.get("orders"))
    else:
        idle_s, t3, t4, ref_ex = 0.0, False, False, False
    res["lines"].append("rule 1  8 settled filled events: %d of %d settled; first %d: YES hits against held NO %d (kill at >= %d), "
                        "settlement P&L %s (kill if < 0)%s" % (k, KILL_EVENTS, len(first), f_hits, KILL_HITS, cents(f_pnl),
                                                              "" if due else "  [not due: information only]"))
    res["lines"].append("        -> %s" % (("KILL (" + " and ".join(x for x, f in (("YES hits", t1), ("P&L", t2)) if f) + ")") if (t1 or t2)
                                              else ("not triggered" if due else "not due")))
    res["lines"].append("rule 2  idle: %.1f days since the last fill (or the seat) (kill at >= %d)%s -> %s" % (
        idle_s / DAY, IDLE_DAYS, ("; the Referee's own idle rule would spare it (position or resting order held)" if (t3 and ref_ex) else ""),
        "KILL" if t3 else "not triggered"))
    res["lines"].append("rule 3  no in-band quote: %d trading days since the seat in the universe, %d events with an in-band rung "
                        "(kill at >= %d days and 0 events) -> %s" % (rep["trading_days"], len(rep["inband_events"]), NOQUOTE_DAYS,
                                                                    "KILL" if t4 else "not triggered"))
    if t1:
        res["reasons"].append("%d events finished YES on a rung held NO among the first %d settled filled events" % (f_hits, KILL_EVENTS))
    if t2:
        res["reasons"].append("settlement P&L %s over the first %d settled filled events is negative" % (cents(f_pnl), KILL_EVENTS))
    if t3:
        res["reasons"].append("no fill in %.1f days (idle)" % (idle_s / DAY))
    if t4:
        res["reasons"].append("%d trading days with no in-band quote" % rep["trading_days"])
    if res["reasons"]:
        res["verdict"] = "KILL"
    elif due:
        res["verdict"] = "KEEP"
    else:
        res["verdict"] = "NOT DUE: %d of %d filled events" % (k, KILL_EVENTS)
    return res


# ---- the print --------------------------------------------------------------------------------------------------------------------
def render(rep, ev=None):
    L = []
    P = L.append
    acct = rep["acct"]
    P("P8 last-hour shoulder maker scorer (MAKER-820, frozen)   bot %s   series %s   now %s" % (rep["bot"], rep["series"], iso(rep["now"])))
    P("constants: in-band YES mid [0.10, 0.25), spread <= 0.05, window %.1f-%.1f h before the close; kill: %d settled filled events, "
      ">= %d YES hits against held NO or P&L < 0; idle %d d; %d trading days with no in-band quote; bootstrap %d draws seed %d" % (
          H_LO_S / 3600.0, H_HI_S / 3600.0, KILL_EVENTS, KILL_HITS, IDLE_DAYS, NOQUOTE_DAYS, BOOT, SEED))
    if acct is None:
        P("bot %s is not in the roster (no data/accounts/%s.json): nothing is seated, no clock runs; incidence below is the MARKET's, "
          "from the first recorded frame (%s)" % (rep["bot"], rep["bot"], iso(rep["since"]) if rep["since"] else "none"))
    elif not rep["seated"]:
        P("bot %s runs %s, which is not the last-hour maker (module must contain '%s'): its fills are not scored, no clock runs; "
          "incidence below is the MARKET's, from the first recorded frame (%s)" % (
              rep["bot"], acct.get("module"), MODULE_KEY, iso(rep["since"]) if rep["since"] else "none"))
    else:
        P("roster: %s module %s status %s paused %s born %s  resting orders %d  open positions %d" % (
            rep["bot"], acct.get("module"), acct.get("status"), acct.get("paused"), iso(acct["born"]) if acct.get("born") else "?",
            len(acct.get("orders") or []), len(acct.get("pos") or {})))
    P("")
    P("=== per close event (events closed since the seat with their whole window observed, plus every event with a fill) ===")
    for d in rep["events"]:
        e, sc = d["event"], d["scan"]
        if d["inband"] is None:
            inb = "NOT OBSERVED (no recorded frame of this event)"
        elif d["inband"]:
            inb = "YES in-band rung quoted by the market: %s" % ", ".join(sorted({"%s %.2f/%.2f" % (rung_of(m), b, a) for _, m, b, a in sc["inband"]}))
            inb += " (%d of %d window frames)" % (len({t for t, _, _, _ in sc["inband"]}), len(sc["win_frames"]))
        elif not sc["win_frames"]:
            inb = "NO (no recorded frame inside the 0.5-1.6 h window: unobserved)"
        else:
            inb = "NO (%d window frames, %d rung observations; not in band because: %s)" % (
                len(sc["win_frames"]), sc["obs"], ", ".join("%s %d" % (k, v) for k, v in sorted(sc["reasons"].items())) or "none")
        part = "" if d["in_U"] else "  [outside the incidence universe: window not fully after the seat or not closed]"
        P("%s  close %s%s" % (e, iso(d["close"]) if d["close"] is not None else "unknown", part))
        P("  in-band rung quoted in window: %s" % inb)
        if d["filled"] and d["inband"] is False:
            P("  WARNING: filled although no frame shows an in-band rung (30-minute frames can miss a quote the bot saw)")
        if not (d["filled"] or d["resting"]):
            continue
        P("  orders posted (ledger-visible: filled + still resting; expired unfilled are not recorded): %d" % d["orders_n"])
        for g in d["orders_filled"]:
            ph = ""
            if g["posted_ts"] is not None and d["close"] is not None:
                h = (d["close"] - g["posted_ts"]) / 3600.0
                ph = " posted %s (%.2f h to close%s)" % (iso(g["posted_ts"]), h, "" if H_LO_S / 3600.0 - 1e-9 <= h <= H_HI_S / 3600.0 + 1e-9 else ", OUTSIDE the window")
            P("    order %s %s%s: %d fill row(s), %g lots" % ("oid %s" % g["oid"] if g["oid"] is not None else "oid n/a", rung_of(split_inst(g["inst"])[0]) + ":" + split_inst(g["inst"])[1],
                                                       ph, len(g["rows"]), sum(float(r["qty"]) for r in g["rows"])))
        for o in d["resting"]:
            P("    order oid %s %s resting: %g lots limit %.3f (posted %s)" % (o.get("id"), rung_of(split_inst(o["inst"])[0]) + ":" + split_inst(o["inst"])[1],
                                                                          float(o.get("qty") or 0), float(o.get("limit") or 0),
                                                                          iso(o.get("posted_ts") or o.get("ts")) if (o.get("posted_ts") or o.get("ts")) else "?"))
        for r in d["rows"]:
            body, side = split_inst(r["inst"])
            kind = "MAKER" if r.get("maker") else "TAKER (post-only violated)"
            if r["side"] == "sell":
                kind = "SELL " + kind
            P("  fill %s %s:%s %g lots @ %.4f fee $%.4f  %s  oid %s" % (iso(r["ts"]), rung_of(body), side, float(r["qty"]), float(r["px"]),
                                                                       float(r.get("fee") or 0.0), kind, r.get("oid", "n/a")))
        for u in d["rungs"]:
            P("  rung %s:%s held %g lots (bought %g @ %s) -> result %s%s" % (
                rung_of(u["mid"]), u["side"], u["net"], u["lots"], "%.4f" % u["avg"] if u["avg"] is not None else "n/a",
                u["status"], "" if u["pnl"] is None else "  rung P&L %s" % cents(u["pnl"])))
        if d["pnl"] is not None and d["settled"]:
            P("  EVENT NET P&L after fees: %s%s" % (cents(d["pnl"]), "   <-- YES HIT against held NO" if d["hit"] else ""))
        else:
            P("  EVENT NET P&L after fees: pending (not settled)")
    P("")
    P("=== totals by EVENT ===")
    U = rep["U"]
    n_in = len(rep["inband_events"])
    if not rep["fill_rows"]:
        P("no fills")
    P("events closed (incidence universe): %d" % len(U))
    P("incidence (events with an in-band rung / events closed): %d / %d%s" % (n_in, len(U), " = %.0f%%" % (100.0 * n_in / len(U)) if U else ""))
    unobs = [d["event"] for d in rep["events"] if d["in_U"] and not d["scan"]["win_frames"]]
    if unobs:
        P("  events with no recorded frame in the window (counted as not in band): %d" % len(unobs))
    P("events filled: %d (settled %d, pending %d)   fill rows %d   lots %g   orders ledger-visible %d" % (
        len(rep["filled"]), len(rep["settled"]), len(rep["filled"]) - len(rep["settled"]), len(rep["fill_rows"]),
        sum(d["lots"] for d in rep["filled"]), sum(d["orders_n"] for d in rep["filled"])))
    P("maker fills %d, TAKER fills %d, fees $%.2f" % (sum(1 for r in rep["fill_rows"] if r["side"] == "buy" and r.get("maker")),
                                                     len(rep["taker_rows"]), rep["fees"]))
    if any(d["has_sell"] for d in rep["filled"]):
        P("NOTE: the ledger holds SELL rows for this bot (liquidation or exit); they are inside the P&L")
    if any(d["held_yes"] for d in rep["filled"]):
        P("NOTE: the bot holds a YES rung somewhere; the pre-declared rule only watches NO rungs")
    P("YES hits against held NO (events): %d of %d settled filled events" % (rep["hits"], len(rep["settled"])))
    P("settlement P&L after fees over settled filled events: %s" % cents(rep["pnl"]))
    if rep["mean"] is None:
        P("per-event P&L: n/a (no settled filled event)")
    else:
        ci = rep["ci"]
        P("per-event P&L mean %s over %d events on %d UTC days; 95%% cluster-bootstrap CI (days resampled, %d draws, seed %d): %s" % (
            cents(rep["mean"]), len(rep["settled"]), len(rep["days"]), BOOT, SEED,
            "[%s, %s]" % (cents(ci[0]), cents(ci[1])) if ci else "n/a (needs 2+ close days)"))
        for day, (p, n) in sorted(rep["days"].items()):
            P("  day %s: %d event(s) %s" % (day, n, cents(p)))
    # ledger settle-row reconciliation is done by the caller (needs the raw rows); nothing invented here
    P("")
    P("=== kill rule (pre-declared in MAKER-820) ===")
    for ln in rep["kill"]["lines"]:
        P(ln)
    for r in rep["kill"]["reasons"]:
        P("kill reason: " + r)
    P("verdict: " + rep["kill"]["verdict"])
    return "\n".join(L)


def reconcile(rows_all, rep):
    """Ledger settle rows of the bot vs the scorer's own settled P&L (information only)."""
    if not rep["seated"]:
        return ""
    mine = {split_inst(r["inst"])[0]: r for r in rows_all if r.get("side") == "settle" and isinstance(r.get("inst"), str)}
    bad = []
    for d in rep["settled"]:
        led = sum(float(mine[u["mid"]]["pnl"]) for u in d["rungs"] if u["mid"] in mine and mine[u["mid"]].get("pnl") is not None)
        if any(u["mid"] in mine for u in d["rungs"]) and abs(led - d["pnl"]) > 0.015:
            bad.append("%s ledger %s vs scorer %s" % (d["event"], cents(led), cents(d["pnl"])))
    return "settle-row reconciliation: %s" % ("MISMATCH " + "; ".join(bad) if bad else "ledger settle rows agree with the scorer where present")


def run(data, bot, series, now, frames=None, outs=None):
    acct = load_acct(data, bot)
    rows_all = load_fills(data, bot)
    if frames is None:
        frames, outs = real_inputs(data, now)
    ev, first = scan(frames, series, now)
    rep = build(bot, series, acct, rows_all, outs, ev, first, now)
    txt = render(rep, ev)
    rec = reconcile(rows_all, rep)
    return rep, txt + ("\n" + rec if rec else "")


# ---- selftest: a synthetic fixture whose answers were computed by hand --------------------------------------------------------------
C0 = 1798495200.0           # 2026-12-28T22:00Z: close of event 0; event k closes k days later
SER = "KXBRENTD"


def ek(k):
    return "K:%s-E%02d" % (SER, k)


def mkt(k, label, yb, ya, series=SER, status="active"):
    mid = "%s-%s" % (ek(k), label)
    return {"id": mid, "event": ek(k), "series": series, "close": C0 + DAY * k, "yb": yb, "ya": ya, "status": status,
            "strike": {"type": "greater", "floor": float(label[1:]), "cap": None}, "tick": 0.01}


def frame(k, h, markets):
    return {"ts": C0 + DAY * k - h * 3600.0, "ok": True, "markets": markets}


def fill(k, label, side, lots, px, h, oid, fee=0.0, maker=True, posted_h=None, bot="P8-09"):
    r = {"ts": C0 + DAY * k - h * 3600.0, "bot": bot, "inst": "%s-%s:%s" % (ek(k), label, side), "side": "buy", "qty": lots, "px": px,
         "fee": fee, "maker": maker}
    if oid is not None:
        r["oid"] = oid
        r["posted_ts"] = C0 + DAY * k - (posted_h if posted_h is not None else h + 0.1) * 3600.0
    return r


def std_frames(k, label, hs=(1.5, 1.0, 0.75)):
    return [frame(k, h, [mkt(k, label, 0.14, 0.16), mkt(k, label + ".5", None, 0.03)]) for h in hs]


def selftest_A():
    """Hand-computed fixture A. 10 events, now = 1 h before event 9's close."""
    now = C0 + 9 * DAY - 3600.0
    acct = {"bot": "P8-09", "module": "strategies.p8_flow.p8_brent_lasthour_maker", "status": "active", "paused": False,
            "born": C0 - 3 * DAY, "pos": {"x": {}}, "orders": [
                {"id": 9, "inst": "%s-T100:N" % ek(9), "side": "buy", "qty": 10, "limit": 0.83, "ts": now - 600.0, "posted_ts": now - 600.0}]}
    fr = []
    fr += std_frames(0, "T90")
    fr += [frame(1, 1.6, [mkt(1, "T91", 0.09, 0.11)]), frame(1, 1.0, [mkt(1, "T91", 0.08, 0.11)])]       # in band only at exactly 1.6 h
    fr += [frame(2, 0.5, [mkt(2, "T92", 0.19, 0.21)]), frame(2, 1.0, [mkt(2, "T92", 0.26, 0.28)])]        # in band only at exactly 0.5 h
    fr += [frame(3, h, [mkt(3, "T93", 0.14, 0.16), mkt(3, "T93.5", 0.09, 0.11)]) for h in (1.5, 1.0, 0.75)]
    fr += std_frames(4, "T94")
    fr += std_frames(5, "T95")
    fr += std_frames(6, "T96")
    fr += [frame(7, 1.0, [mkt(7, "T88", 0.24, 0.26), mkt(7, "T89", 0.17, 0.23), mkt(7, "T90", None, 0.20)]),   # mid 0.25 / spread 0.06 / one-sided
           frame(7, 1.7, [mkt(7, "T88", 0.14, 0.16)]), frame(7, 0.4, [mkt(7, "T88", 0.14, 0.16)])]            # in band but outside the window
    fr += [frame(8, 1.0, [mkt(8, "T88", 0.30, 0.32), mkt(8, "T97", 0.14, 0.16, series="KXWTI")])]            # in band, other series
    fr += [frame(9, h, [mkt(9, "T99", 0.14, 0.16)]) for h in (1.5, 1.0, 0.75)]                                # 0.75 h frame is after `now`
    fr.sort(key=lambda f: f["ts"])
    fills = [fill(0, "T90", "N", 10, 0.84, 1.333, 1),
             fill(1, "T91", "N", 10, 0.88, 1.389, 2, posted_h=1.583),
             fill(2, "T92", "N", 10, 0.83, 1.0, 3), fill(2, "T92.5", "N", 10, 0.90, 1.0, 4),
             fill(3, "T93", "N", 10, 0.85, 1.0, 5),
             fill(4, "T94", "N", 3, 0.80, 1.0, 6), fill(4, "T94", "N", 2, 0.80, 0.9, 6),
             fill(6, "T96", "N", 10, 0.82, 1.0, 7, fee=0.05, maker=False, posted_h=1.75),
             fill(9, "T99", "N", 10, 0.85, 1.19, 8, posted_h=1.3)]
    settle_ts = lambda k: C0 + DAY * k + 1800.0
    outs = {"%s-T90" % ek(0): [0.0, settle_ts(0)], "%s-T91" % ek(1): [0.0, settle_ts(1)],
            "%s-T92" % ek(2): [0.0, settle_ts(2)], "%s-T92.5" % ek(2): [0.0, settle_ts(2)],
            "%s-T93" % ek(3): [1.0, settle_ts(3)], "%s-T94" % ek(4): [0.0, settle_ts(4)], "%s-T96" % ek(6): [0.0, settle_ts(6)]}
    return {"now": now, "acct": acct, "frames": fr, "fills": fills, "outs": outs}


def score_fixture(fx, series=SER, bot="P8-09"):
    ev, first = scan(fx["frames"], series, fx["now"])
    rep = build(bot, series, fx["acct"], fx["fills"], fx["outs"], ev, first, fx["now"])
    return rep, render(rep, ev)


def eq(label, got, want, tol=1e-9):
    ok = (abs(got - want) <= tol) if isinstance(want, float) else (got == want)
    if not ok:
        raise AssertionError("SELFTEST FAIL %s: got %r want %r" % (label, got, want))


def lines_with(txt, s):
    return [ln for ln in txt.splitlines() if s in ln]


def selftest():
    # ---- A: the main fixture, answers by hand ------------------------------------------------------------------------------------
    fx = selftest_A()
    rep, txt = score_fixture(fx)
    eq("A events closed", len(rep["U"]), 9)                                    # events 0..8 closed; event 9 closes after `now`
    eq("A in-band events", len(rep["inband_events"]), 7)                       # 0..6; event 7 (mid .25, spread .06, one-sided, outside window), 8 (other series) not
    eq("A trading days", rep["trading_days"], 9)
    eq("A filled", len(rep["filled"]), 7)                                      # 0,1,2,3,4,6 settled + 9 pending
    eq("A settled", len(rep["settled"]), 6)
    eq("A fill rows", len(rep["fill_rows"]), 9)
    eq("A lots", sum(d["lots"] for d in rep["filled"]), 75.0)                  # 10+10+20+10+5+10+10
    eq("A taker rows", len(rep["taker_rows"]), 1)
    eq("A fees", round(rep["fees"], 6), 0.05)
    eq("A hits", rep["hits"], 1)                                               # event 3 only
    pn = {d["event"]: d["pnl"] for d in rep["events"] if d["filled"]}
    eq("A pnl e0", pn[ek(0)], 1.60)                                            # 10*(1-0.84)
    eq("A pnl e1", pn[ek(1)], 1.20)                                            # 10*(1-0.88)
    eq("A pnl e2", pn[ek(2)], 2.70)                                            # 10*0.17 + 10*0.10 : two nested rungs, one event
    eq("A pnl e3", pn[ek(3)], -8.50)                                           # YES: NO pays 0, 10*(0-0.85)
    eq("A pnl e4", pn[ek(4)], 1.00)                                            # 5 lots in two rows: 5*0.20
    eq("A pnl e6", pn[ek(6)], 1.75)                                            # 10*0.18 - 0.05 fee
    eq("A pnl e9 pending", pn[ek(9)], None)
    eq("A settlement P&L", rep["pnl"], -0.25)                                  # 1.60+1.20+2.70-8.50+1.00+1.75
    eq("A mean", rep["mean"], -0.25 / 6, 1e-9)
    eq("A days", len(rep["days"]), 6)
    eq("A orders e4", [d for d in rep["events"] if d["event"] == ek(4)][0]["orders_n"], 1)       # two fill rows, one oid
    eq("A orders e9", [d for d in rep["events"] if d["event"] == ek(9)][0]["orders_n"], 2)       # one filled + one resting
    eq("A e9 window frames", len([d for d in rep["events"] if d["event"] == ek(9)][0]["scan"]["win_frames"]), 2)   # the 0.75 h frame is after now
    eq("A verdict", rep["kill"]["verdict"], "NOT DUE: 6 of 8 filled events")
    ci = rep["ci"]
    assert ci is not None and ci[0] <= rep["mean"] <= ci[1] and -8.50 <= ci[0] and ci[1] <= 2.70, ci
    rep2, txt2 = score_fixture(selftest_A())
    assert txt == txt2, "SELFTEST FAIL: output not deterministic"
    for s in ("incidence (events with an in-band rung / events closed): 7 / 9", "events filled: 7 (settled 6, pending 1)",
              "YES hits against held NO (events): 1 of 6 settled filled events", "settlement P&L after fees over settled filled events: -0.25",
              "verdict: NOT DUE: 6 of 8 filled events", "TAKER (post-only violated)", "YES HIT against held NO", "OUTSIDE the window"):
        assert s in txt, "SELFTEST FAIL: missing line %r" % s
    assert "no fills" not in txt
    # the series filter: the KXWTI in-band rung of event 8 must not count, and series KXNATGASD sees nothing
    repN, txtN = score_fixture(fx, series="KXNATGASD")
    eq("A natgas closed", len(repN["U"]), 0)
    eq("A natgas fills", len(repN["fill_rows"]), 0)
    assert "no fills" in txtN

    # ---- B: eight settled filled events ------------------------------------------------------------------------------------------
    def with8(mod=None):
        f = selftest_A()
        f["fills"] += [fill(5, "T95", "N", 10, 0.86, 1.0, 10), fill(7, "T97", "N", 10, 0.85, 1.0, 11)]
        f["outs"]["%s-T95" % ek(5)] = [0.0, C0 + DAY * 5 + 1800.0]
        f["outs"]["%s-T97" % ek(7)] = [0.0, C0 + DAY * 7 + 1800.0]
        if mod:
            mod(f)
        return f
    r, t = score_fixture(with8())
    eq("B settled", len(r["settled"]), 8)
    eq("B pnl", r["pnl"], 2.65)                                                # -0.25 + 1.40 + 1.50
    eq("B hits", r["hits"], 1)
    eq("B verdict KEEP", r["kill"]["verdict"], "KEEP")
    assert lines_with(t, "WARNING: filled although no frame shows an in-band rung"), "SELFTEST FAIL: event 7 discrepancy not flagged"

    def hits2(f):                                                              # event 4 also finishes YES; event 5 enlarged so P&L stays positive
        f["outs"]["%s-T94" % ek(4)] = [1.0, C0 + DAY * 4 + 1800.0]
        f["fills"] = [x for x in f["fills"] if not (x["inst"].startswith(ek(5)))] + [fill(5, "T95", "N", 100, 0.86, 1.0, 10)]
    r, t = score_fixture(with8(hits2))
    eq("B2 hits", r["hits"], 2)
    eq("B2 pnl", r["pnl"], 10.25)                                              # 2.65 - (1.00 + 4.00) + (14.00 - 1.40)
    eq("B2 verdict (hits only)", r["kill"]["verdict"], "KILL")
    assert r["kill"]["reasons"] == ["2 events finished YES on a rung held NO among the first 8 settled filled events"], r["kill"]["reasons"]

    def pnlneg(f):                                                             # one hit, but 40 lots on it
        f["fills"] = [x for x in f["fills"] if not (x["inst"].startswith(ek(3)))] + [fill(3, "T93", "N", 40, 0.85, 1.0, 5)]
    r, t = score_fixture(with8(pnlneg))
    eq("B3 hits", r["hits"], 1)
    eq("B3 pnl", r["pnl"], -22.85)                                             # 2.65 + 8.50 - 34.00
    eq("B3 verdict (P&L only)", r["kill"]["verdict"], "KILL")
    assert len(r["kill"]["reasons"]) == 1 and "negative" in r["kill"]["reasons"][0]

    def ninth(f):                                                              # a 9th settled event with a YES hit must not change the frozen first-8 verdict
        f["frames"] += [frame(8, 1.2, [mkt(8, "T98", 0.14, 0.16)])]
        f["frames"].sort(key=lambda x: x["ts"])
        f["fills"] += [fill(8, "T98", "N", 10, 0.85, 1.0, 12)]
        f["outs"]["%s-T98" % ek(8)] = [1.0, C0 + DAY * 8 + 1800.0]
    r, t = score_fixture(with8(ninth))
    eq("B9 settled", len(r["settled"]), 9)
    eq("B9 all-events hits", r["hits"], 2)
    eq("B9 first-8 hits", r["kill"]["f_hits"], 1)
    eq("B9 verdict stays KEEP", r["kill"]["verdict"], "KEEP")

    # ---- C: a tie. seven wins of exactly +1.00 and one loss of exactly -7.00: P&L 0 is not negative ---------------------------------
    now = C0 + 9 * DAY
    fr, fl, ou = [], [], {}
    for k in range(8):
        lab = "T9%d" % k
        fr += std_frames(k, lab)
        win = k != 3
        fl.append(fill(k, lab, "N", 10, 0.90 if win else 0.70, 1.0, 100 + k))
        ou["%s-%s" % (ek(k), lab)] = [0.0 if win else 1.0, C0 + DAY * k + 1800.0]
    acct = {"bot": "P8-09", "module": "strategies.p8_flow.p8_brent_lasthour_maker", "born": C0 - 3 * DAY, "orders": [], "pos": {}}
    r, t = score_fixture({"now": now, "acct": acct, "frames": fr, "fills": fl, "outs": ou})
    eq("C pnl", r["pnl"], 0.0)
    eq("C hits", r["hits"], 1)
    eq("C verdict (tie is KEEP)", r["kill"]["verdict"], "KEEP")
    eq("C incidence", len(r["inband_events"]), 8)

    # ---- D/E: idle ---------------------------------------------------------------------------------------------------------------
    now = C0
    for born_days, want, noun in ((6.0, "KILL", "idle"), (2.0, "NOT DUE: 0 of 8 filled events", "young")):
        acct = {"bot": "P8-09", "module": "strategies.p8_flow.p8_brent_lasthour_maker", "born": now - born_days * DAY, "orders": [], "pos": {}}
        r, t = score_fixture({"now": now, "acct": acct, "frames": [], "fills": [], "outs": {}})
        eq("D/E verdict " + noun, r["kill"]["verdict"], want)
        assert "no fills" in t
    # a resting order does not excuse the idle kill (literal reading) but is printed
    acct = {"bot": "P8-09", "module": "strategies.p8_flow.p8_brent_lasthour_maker", "born": now - 6 * DAY, "orders": [{"id": 1}], "pos": {}}
    r, t = score_fixture({"now": now, "acct": acct, "frames": [], "fills": [], "outs": {}})
    eq("D2 verdict", r["kill"]["verdict"], "KILL")
    assert "Referee's own idle rule would spare it" in t

    # ---- F: 20 trading days with no in-band quote --------------------------------------------------------------------------------
    def nobody(n_closed):
        now = C0 + n_closed * DAY - 3600.0
        fr = [frame(k, 1.0, [mkt(k, "T88", 0.30, 0.32)]) for k in range(n_closed)]
        fl = [fill(n_closed, "T99", "N", 10, 0.85, 1.0, 1)]
        fr += [frame(n_closed, 1.2, [mkt(n_closed, "T99", 0.30, 0.32)])]
        acct = {"bot": "P8-09", "module": "strategies.p8_flow.p8_brent_lasthour_maker", "born": C0 - 3 * DAY, "orders": [], "pos": {}}
        # the fill is 1 h before `now` plus the offset of event n_closed's hour: keep it recent so the idle rule stays quiet
        fl[0]["ts"] = now - 3600.0
        return score_fixture({"now": now, "acct": acct, "frames": fr, "fills": fl, "outs": {}})
    r, t = nobody(20)
    eq("F20 days", r["trading_days"], 20)
    eq("F20 verdict", r["kill"]["verdict"], "KILL")
    assert r["kill"]["reasons"] == ["20 trading days with no in-band quote"], r["kill"]["reasons"]
    r, t = nobody(19)
    eq("F19 days", r["trading_days"], 19)
    eq("F19 verdict", r["kill"]["verdict"], "NOT DUE: 0 of 8 filled events")

    # ---- bootstrap by hand: two day-clusters of P&L +1 and -1: the draws are {1, 0, 0, -1} with 1/4, 1/2, 1/4 ------------------------
    eq("boot 2 clusters", boot_ci([(1.0, 1), (-1.0, 1)]), (-1.0, 1.0))
    eq("boot equal", boot_ci([(1.0, 1), (1.0, 1), (1.0, 1)]), (1.0, 1.0))
    eq("boot one cluster", boot_ci([(1.0, 1)]), None)

    # ---- band edges, one rung at a time -----------------------------------------------------------------------------------------
    for (yb, ya), want in {(0.09, 0.11): True, (0.10, 0.12): True, (0.24, 0.25): True, (0.24, 0.26): False, (0.08, 0.11): False,
                           (0.17, 0.22): True, (0.17, 0.23): False, (None, 0.2): False, (0.15, None): False, (0.16, 0.16): False}.items():
        eq("band %s/%s" % (yb, ya), band_check(mkt(0, "T90", yb, ya))[0], want)
    eq("band: lower strike types", band_check({"strike": {"type": "between", "floor": 1}, "yb": .14, "ya": .16})[0], False)

    # ---- loaders and the real panel on a temp ledger: roster, module, no fills, one seated fill ---------------------------------------
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        data = os.path.join(tmp, "data")
        for sub in ("fills", "accounts", "meta", "snaps/2026-12-28"):
            os.makedirs(os.path.join(data, sub))
        close = C0                                                              # event E00, 2026-12-28T22:00Z
        mk = {"id": "K:KXBRENTD-26DEC2817-T90", "event": "K:KXBRENTD-26DEC2817", "series": "KXBRENTD", "close": close, "yb": 0.14, "ya": 0.16,
              "status": "active", "strike": {"type": "greater", "floor": 90.0, "cap": None}}
        snap_ts = close - 3600.0 * 1.2
        with gzip.open(os.path.join(data, "snaps/2026-12-28", "2048.json.gz"), "wt") as fh:
            json.dump({"ts": snap_ts, "ok": True, "markets": [mk], "perps": []}, fh)
        with open(os.path.join(data, "meta", "settled.json"), "w") as fh:
            json.dump({"K:KXBRENTD-26DEC2817-T90": [0.0, close + 600.0]}, fh)
        now = close + 3600.0
        # roster missing
        r, t = run(data, "P8-77", "KXBRENTD", now)
        assert "not in the roster" in t and "no fills" in t and "verdict: NOT DUE: 0 of 8 filled events" in t, t
        # a bot that is not the last-hour maker: fills ignored
        with open(os.path.join(data, "accounts", "P8-05.json"), "w") as fh:
            json.dump({"bot": "P8-05", "module": "strategies.p8_flow.p8_fastclock_flat_maker", "born": close - 5 * DAY, "orders": [], "pos": {}}, fh)
        with open(os.path.join(data, "fills", "2026-12-28.jsonl"), "w") as fh:
            fh.write(json.dumps({"ts": snap_ts + 60, "bot": "P8-05", "inst": "K:KXBRENTD-26DEC2817-T90:N", "side": "buy", "qty": 5, "px": 0.8,
                                 "fee": 0.0, "maker": True}) + "\n")
            fh.write(json.dumps({"ts": snap_ts + 60, "bot": "P8-09", "inst": "K:KXBRENTD-26DEC2817-T90:N", "side": "buy", "qty": 10, "px": 0.84,
                                 "fee": 0.0, "maker": True, "oid": 3, "posted_ts": snap_ts}) + "\n")
            fh.write(json.dumps({"ts": close + 600.0, "bot": "P8-09", "inst": "K:KXBRENTD-26DEC2817-T90:N", "side": "settle", "qty": 10, "px": 1.0,
                                 "fee": 0.0, "maker": False, "tag": "settlement", "pnl": 1.6}) + "\n")
        r, t = run(data, "P8-05", "KXBRENTD", now)
        assert "not the last-hour maker" in t and "no fills" in t and "verdict: NOT DUE: 0 of 8 filled events" in t, t
        eq("loader: P8-05 fills ignored", len(r["fill_rows"]), 0)
        # the seated bot: one settled filled event
        with open(os.path.join(data, "accounts", "P8-09.json"), "w") as fh:
            json.dump({"bot": "P8-09", "module": "strategies.p8_flow.p8_brent_lasthour_maker", "born": close - 2 * DAY, "orders": [], "pos": {}}, fh)
        r, t = run(data, "P8-09", "KXBRENTD", now)
        eq("loader: events filled", len(r["filled"]), 1)
        eq("loader: pnl", r["pnl"], 1.6)
        eq("loader: closed", len(r["U"]), 1)
        eq("loader: incidence", len(r["inband_events"]), 1)
        eq("loader: verdict", r["kill"]["verdict"], "NOT DUE: 1 of 8 filled events")
        assert "ledger settle rows agree" in t and "no fills" not in t, t
        assert "CI" in t and "needs 2+ close days" in t
    return txt


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--selftest" in args:
        shown = selftest()
        print(shown)
        print("\nSELFTEST OK")
        sys.exit(0)

    def opt(name, default=None):
        if name in args:
            i = args.index(name)
            if i + 1 < len(args):
                return args[i + 1]
            sys.exit("usage: %s needs a value" % name)
        return default
    bot, series = opt("--bot"), opt("--series", SERIES_DEFAULT)
    if not bot or series not in SERIES_OK:
        sys.exit("usage: python3 -I research/notes/p8-lasthour-scorer-2026-12-26.py --bot P8-0X [--series KXBRENTD|KXNATGASD] | --selftest")
    data = opt("--data", os.path.join(ROOT, "data"))
    now = float(opt("--now", time.time()))
    print(run(data, bot, series, now)[1])
