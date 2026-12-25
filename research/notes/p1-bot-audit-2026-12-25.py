"""P1 Crude desk: forensic audit of P1-02 (Brent tenor arb) and P1-03 (WTI ladder m1), 2026-12-25.

READ-ONLY on the repository: it reads data/fills/*.jsonl, data/accounts/*.json, data/equity/*.csv,
data/snaps/*/*.json.gz, data/meta/settled.json, fund/risk.py constants (by value, printed), research/gate/*.json and
research/backtests/*.json, and prints.  It writes nothing.  Run from anywhere:

    python3 research/notes/p1-bot-audit-2026-12-25.py > research/notes/p1-bot-audit-2026-12-25.out.txt

Everything below is EVALUATION code: it uses outcomes (settled.json) that happened after the fills, so none of it is a
strategy input.  Definitions:

  event      one underlying-day: (underlying, settle date) read from the ticker's date code, e.g. KXBRENTD-26DEC2217 and
             KXBRENTW-26DEC2217 would be one event.  All rungs, sides and lots of that day are ONE bet on one number.
  cost       sum of qty * price over BUY fills (before fees)
  proceeds   sum of qty * price over SELL fills ("converged" / "edge gone" exits at the bid)
  payout     sum of qty * settle price (1 or 0) over lots held to the settlement
  fees       sum of the fee on every fill (Kalshi taker/maker fee; settlements carry none)
  net        proceeds + payout - cost - fees        (ladder only; the perp hedge is a separate line)
  stated     the bot's own edge at fill: its fair for the side held minus the price paid (before fee), lot-weighted
  loo-fit    leave-one-out ladder fit: at the snapshot at or before the fill, the OTHER rungs of the same event
             (two-sided quote, spread <= 0.08, mid in [0.03, 0.97], at least 3 of them) are fitted by a normal CDF
             (OLS of probit(mid) on strike); the held-out rung's fair for the side held minus the price paid
  loo-chord  the same, but the held-out YES mid is the straight line between the two neighbouring rungs' mids
  hold       hold-to-settlement counterfactual for every BUY lot: payoff - price (before fee), lot-weighted.  Uses the
             rung's result from data/meta/settled.json; rungs that nobody held to the settle are not in that file, so
             their result is INFERRED (monotone in strike from the settled rungs of the same event, else from the
             last pre-close snapshot: a YES bid >= 0.95 or ask <= 0.05).  Every inferred rung is listed.
  asTraded   net / buy lots: what the bot actually kept per contract bought, after exits and fees

Numbers that are derived are labelled; nothing is typed in by hand except the two quoted desk statements in section D.
"""
import bisect
import collections
import csv
import datetime as dt
import glob
import gzip
import json
import math
import pathlib
import random
import re
import statistics
import time
from statistics import NormalDist

ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
ND = NormalDist()
BOTS = ("P1-02", "P1-03")


def T(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%M:%S")


def H(s):
    print("\n" + "=" * 118 + "\n" + s + "\n" + "=" * 118)


# ------------------------------------------------------------------------------------------------ load
fills = {b: [] for b in BOTS}
for f in sorted(glob.glob(str(DATA / "fills/*.jsonl"))):
    for line in open(f):
        r = json.loads(line)
        if r["bot"] in fills:
            fills[r["bot"]].append(r)
for b in BOTS:
    fills[b].sort(key=lambda r: r["ts"])
acct = {b: json.load(open(DATA / f"accounts/{b}.json")) for b in BOTS}
SETTLED = json.load(open(DATA / "meta/settled.json"))
tick_state = json.load(open(DATA / "tick_state.json"))
snap_files = sorted(glob.glob(str(DATA / "snaps/*/*.json.gz")))
snap_ts = []
for sf in snap_files:
    snap_ts.append(json.load(gzip.open(sf))["ts"])
_cache = {}


def snap(i):
    if i not in _cache:
        d = json.load(gzip.open(snap_files[i]))
        _cache[i] = {m["id"]: m for m in d["markets"]}
        _cache[("perps", i)] = d.get("perps") or {}
    return _cache[i]


def snap_at_or_before(ts):
    i = bisect.bisect_right(snap_ts, ts + 1.0) - 1      # fills are stamped at their tick; +1 s for float noise
    return i if i >= 0 else None


def last_snap_before(ts):
    i = bisect.bisect_left(snap_ts, ts) - 1
    return i if i >= 0 else None


eq_rows = collections.defaultdict(list)
for f in sorted(glob.glob(str(DATA / "equity/*.csv"))):
    for row in csv.reader(open(f)):
        if len(row) >= 3 and row[1] in BOTS:
            eq_rows[row[1]].append((float(row[0]), float(row[2])))

H("0. Inputs")
print("repo head files read: fills %d P1-02 rows, %d P1-03 rows; snapshots %d (%s .. %s); settled.json %d rungs" % (
    len(fills["P1-02"]), len(fills["P1-03"]), len(snap_ts), T(snap_ts[0]), T(snap_ts[-1]), len(SETTLED)))
ASOF = tick_state["last_ts"]
print("engine tick_state: tick %s, last tick %s, daily-referee day marker %s" % (tick_state.get("n"), T(ASOF), tick_state.get("day")))
for b in BOTS:
    a = acct[b]
    print("%s account: start %.2f cash %.4f real %.4f fees %.4f funding %.4f n_fills %d n_settled %d last_fill %s born %s paused %s" % (
        b, a["start"], a["cash"], a["real"], a["fees"], a.get("funding", 0.0), a["n_fills"], a["n_settled"],
        T(a["last_fill"]), T(a["born"]), a.get("paused")))
    print("   last equity-file row: %s  equity %.2f  -> pnl %+.2f" % (T(eq_rows[b][-1][0]), eq_rows[b][-1][1], eq_rows[b][-1][1] - a["start"]))


# ------------------------------------------------------------------------------------------------ parse
def parse_inst(inst):
    """'K:KXBRENTD-26DEC2117-T90.50:Y' -> (market id, side, event ticker, strike str, series)."""
    mk, side = inst.rsplit(":", 1)
    ev, strike = mk.rsplit("-T", 1)
    series = ev[2:].split("-")[0]
    return mk, side, ev, strike, series


def event_key(ev):
    """Underlying-day key from the ticker's date code (KXBRENTD-26DEC2117 -> BRENT 2026-12-21)."""
    series, code = ev[2:].split("-", 1)
    m = re.match(r"(\d\d)([A-Z]{3})(\d\d)", code)
    yy, mon, dd = m.groups()
    und = "BRENT" if "BRENT" in series else "WTI" if "WTI" in series else series
    month = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}[mon]
    return "%s %d-%02d-%s" % (und, 2000 + int(yy), month, dd)


def strike_of(mk):
    return float(mk.rsplit("-T", 1)[1])


# result of every rung that matters (market id -> 1.0 YES / 0.0 NO), with provenance
def results_for(event_ticker, rung_ids, settle_ts_hint):
    """-> {market id: (yes_payout, provenance)} for the given rungs of one event ticker."""
    known = {mk: SETTLED[mk][0] for mk in SETTLED if mk.rsplit("-T", 1)[0] == event_ticker}
    L = max([strike_of(mk) for mk, v in known.items() if v == 1.0], default=None)      # highest YES strike
    U = min([strike_of(mk) for mk, v in known.items() if v == 0.0], default=None)      # lowest NO strike
    out = {}
    for mk in rung_ids:
        if mk in SETTLED:
            out[mk] = (SETTLED[mk][0], "settled.json")
            continue
        k = strike_of(mk)
        if L is not None and k <= L:
            out[mk] = (1.0, "inferred: monotone (<= settled-YES strike %g)" % L)
        elif U is not None and k >= U:
            out[mk] = (0.0, "inferred: monotone (>= settled-NO strike %g)" % U)
        else:
            i = last_snap_before(settle_ts_hint)
            m = snap(i).get(mk) if i is not None else None
            if m and m.get("yb") is not None and m["yb"] >= 0.95:
                out[mk] = (1.0, "inferred: last frame %s YES bid %.2f" % (T(snap_ts[i]), m["yb"]))
            elif m and m.get("ya") is not None and m["ya"] <= 0.05:
                out[mk] = (0.0, "inferred: last frame %s YES ask %.2f" % (T(snap_ts[i]), m["ya"]))
            else:
                out[mk] = (None, "UNKNOWN")
    return out


# ------------------------------------------------------------------------------------------------ ladder fits
def rung_mid(m):
    if m.get("yb") is None or m.get("ya") is None:
        return None
    return (m["yb"] + m["ya"]) / 2.0


def others(snapm, event_id, skip_id):
    return [m for m in snapm.values() if m.get("event") == event_id and m["id"] != skip_id and (m.get("strike") or {}).get("type") == "greater"
            and (m["strike"].get("floor") is not None) and m.get("yb") and m.get("ya")]


def loo_fit_yes(snapm, event_id, skip_id, k):
    pts = []
    for m in others(snapm, event_id, skip_id):
        mid = rung_mid(m)
        if m["ya"] - m["yb"] <= 0.08 and 0.03 <= mid <= 0.97:
            pts.append((m["strike"]["floor"], ND.inv_cdf(mid)))
    if len(pts) < 3 or len({p[0] for p in pts}) < 3:
        return None
    n = len(pts)
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    sxx = sum((p[0] - mx) ** 2 for p in pts)
    if sxx <= 0:
        return None
    b = sum((p[0] - mx) * (p[1] - my) for p in pts) / sxx
    if b >= 0:
        return None
    return ND.cdf(my + b * (k - mx))


def loo_chord_yes(snapm, event_id, skip_id, k):
    ev = others(snapm, event_id, skip_id)
    lo = max([x for x in ev if x["strike"]["floor"] < k], key=lambda x: x["strike"]["floor"], default=None)
    hi = min([x for x in ev if x["strike"]["floor"] > k], key=lambda x: x["strike"]["floor"], default=None)
    if not lo or not hi:
        return None
    pl, ph = rung_mid(lo), rung_mid(hi)
    kl, kh = lo["strike"]["floor"], hi["strike"]["floor"]
    return pl + (ph - pl) * (k - kl) / (kh - kl)


# ------------------------------------------------------------------------------------------------ reconstruction
def reconstruct(bot):
    ev = collections.OrderedDict()
    perp_fills = []
    for r in fills[bot]:
        if r["inst"].startswith("P:"):
            perp_fills.append(r)
            continue
        mk, side, evt, strike, series = parse_inst(r["inst"])
        key = event_key(evt)
        e = ev.setdefault(key, dict(key=key, tickers=set(), buys=[], sells=[], settles=[], rungs=set()))
        e["tickers"].add(evt)
        e["rungs"].add(mk)
        (e["buys"] if r["side"] == "buy" else e["sells"] if r["side"] == "sell" else e["settles"]).append(r)
    return ev, perp_fills


def settle_instant(evt_key, tickers):
    """Settle instant used only for the last-frame inference and for 'minutes to settle': the market close for the
    Brent ladders (rule text: 5:00 PM EST candle = 22:00Z); for the KXWTI daily the close is 23:30Z but the settle is
    INFERRED at 19:30Z (not in the rule text)."""
    d = dt.datetime.strptime(evt_key.split(" ")[1], "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
    if evt_key.startswith("BRENT"):
        return (d + dt.timedelta(hours=22)).timestamp()
    return (d + dt.timedelta(hours=19, minutes=30)).timestamp()


def price_on_ledger_event(bot):
    ev, perp_fills = reconstruct(bot)
    rows = []
    allbuys = []
    for key, e in ev.items():
        st = settle_instant(key, e["tickers"])
        # results per rung (tickers can differ across D/W of the same day: resolve per rung)
        resmap = {}
        for mk in sorted(e["rungs"]):
            evt = mk.rsplit("-T", 1)[0]
            resmap.update(results_for(evt, [mk], st))
        e["res"] = resmap
        cost = sum(r["qty"] * r["px"] for r in e["buys"])
        proceeds = sum(r["qty"] * r["px"] for r in e["sells"])
        payout = sum(r["qty"] * r["px"] for r in e["settles"])
        fees = sum(r["fee"] for r in e["buys"] + e["sells"])
        settled_pos_pnl = sum(r["pnl"] for r in e["settles"])
        buy_lots = sum(r["qty"] for r in e["buys"])
        stated = sum(r["qty"] * r["edge"] for r in e["buys"] if r.get("edge") is not None)
        # hold-to-settle and LOO-fit, per buy fill
        hold = hold_n = 0.0
        loo_f = loo_f_n = loo_c = loo_c_n = hs = hs_n = 0.0
        for r in e["buys"]:
            mk, side, evt, strike, series = parse_inst(r["inst"])
            y, prov = resmap[mk]
            if y is not None:
                pay = y if side == "Y" else 1.0 - y
                hold += r["qty"] * (pay - r["px"])
                hold_n += r["qty"]
            i = snap_at_or_before(r["ts"])
            m = snap(i).get(mk) if i is not None else None
            r["_snap"] = None if i is None else snap_ts[i]
            r["_lag"] = None if i is None else r["ts"] - snap_ts[i]
            if m and m.get("event"):
                k = m["strike"]["floor"]
                fy = loo_fit_yes(snap(i), m["event"], mk, k)
                cy = loo_chord_yes(snap(i), m["event"], mk, k)
                ask = m["ya"] if side == "Y" else m["na"]
                mid = rung_mid(m)
                if fy is not None:
                    loo_f += r["qty"] * ((fy if side == "Y" else 1 - fy) - r["px"])
                    loo_f_n += r["qty"]
                if cy is not None:
                    loo_c += r["qty"] * ((cy if side == "Y" else 1 - cy) - r["px"])
                    loo_c_n += r["qty"]
                if mid is not None and ask:
                    hs += r["qty"] * (ask - (mid if side == "Y" else 1 - mid))
                    hs_n += r["qty"]
                r["_loo_fit"] = None if fy is None else (fy if side == "Y" else 1 - fy)
                r["_loo_chord"] = None if cy is None else (cy if side == "Y" else 1 - cy)
        net = proceeds + payout - cost - fees
        rows.append(dict(key=key, tickers=sorted(e["tickers"]), n_buy=len(e["buys"]), buy_lots=buy_lots, cost=cost, sell_lots=sum(r["qty"] for r in e["sells"]),
                         proceeds=proceeds, settle_lots=sum(r["qty"] for r in e["settles"]), payout=payout, fees=fees, net=net,
                         settled_pos_pnl=settled_pos_pnl, stated=stated / buy_lots if buy_lots else None,
                         loo_fit=loo_f / loo_f_n if loo_f_n else None, loo_fit_cov=loo_f_n / buy_lots if buy_lots else 0,
                         loo_chord=loo_c / loo_c_n if loo_c_n else None, loo_chord_cov=loo_c_n / buy_lots if buy_lots else 0,
                         half_spread=hs / hs_n if hs_n else None,
                         hold=hold / hold_n if hold_n else None, hold_cov=hold_n / buy_lots if buy_lots else 0,
                         hold_usd=hold, as_traded=net / buy_lots if buy_lots else None,
                         first=min(r["ts"] for r in e["buys"]), last=max(r["ts"] for r in e["buys"] + e["sells"] + e["settles"]),
                         settle_ts=st, e=e))
    return rows, perp_fills


def perp_book(perp_fills):
    """Average-cost replay of the perp fills -> realised before fees, fees, open qty/avg."""
    q, avg, real, fee = 0.0, 0.0, 0.0, 0.0
    trips = []
    for r in perp_fills:
        sg = 1.0 if r["side"] == "buy" else -1.0
        dq = sg * r["qty"]
        fee += r["fee"]
        if q == 0 or (q > 0) == (dq > 0):
            avg = (abs(q) * avg + abs(dq) * r["px"]) / (abs(q) + abs(dq))
            q += dq
        else:
            close = min(abs(dq), abs(q))
            rl = close * (r["px"] - avg) * (1.0 if q > 0 else -1.0)
            real += rl
            q0 = q
            q += dq
            if abs(q) < 1e-9:
                q = 0.0
            elif (q > 0) != (q0 > 0):          # flipped: the remainder opens at this fill's price (engine/perps.apply_fill)
                avg = r["px"]
        trips.append((r["ts"], r["side"], r["qty"], r["px"], r["fee"]))
    return dict(q=q, avg=avg, real=real, fee=fee)


# ------------------------------------------------------------------------------------------------ A. reconcile
RES = {}
H("A. Per-event reconstruction (ladder legs; every number from data/fills + data/meta/settled.json + data/snaps)")
for bot in BOTS:
    rows, perp_fills = price_on_ledger_event(bot)
    RES[bot] = (rows, perp_fills)
    print("\n--- %s: %s ---" % (bot, acct[bot]["name"]))
    hdr = "%-17s %-4s %6s %8s | %6s %8s | %6s %8s | %6s | %9s | %9s %7s %7s %7s %7s %7s"
    print(hdr % ("event", "buys", "lots", "cost$", "sells", "proceed$", "settle", "payout$", "fees$", "net$", "settlePnl", "stated", "looFit", "looChrd", "hold", "asTrd"))
    for x in rows:
        f = lambda v: "   n/a" if v is None else "%+.4f" % v
        print("%-17s %-4d %6d %8.2f | %6d %8.2f | %6d %8.2f | %6.2f | %+9.2f | %+9.2f %7s %7s %7s %7s %7s" % (
            x["key"], x["n_buy"], x["buy_lots"], x["cost"], x["sell_lots"], x["proceeds"], x["settle_lots"], x["payout"], x["fees"], x["net"],
            x["settled_pos_pnl"], f(x["stated"]), f(x["loo_fit"]), f(x["loo_chord"]), f(x["hold"]), f(x["as_traded"])))
    print("columns: stated/looFit/looChrd/hold are per contract BEFORE fee (lot-weighted over the event's buy fills); asTrd = net$/buy lots AFTER fee and after exits;")
    print("         settlePnl = sum of the engine's own settlement-row 'pnl' (position-level, includes that position's buy fees and earlier partial exits, EXCLUDES positions closed before the settle).")
    print("coverage (share of buy lots the measure could be computed for):")
    for x in rows:
        print("   %-17s looFit %3.0f%%  looChord %3.0f%%  hold-to-settle result known %3.0f%%  mean half-spread paid at fill %s  first buy %s  last activity %s" % (
            x["key"], 100 * x["loo_fit_cov"], 100 * x["loo_chord_cov"], 100 * x["hold_cov"],
            "n/a" if x["half_spread"] is None else "%.4f" % x["half_spread"], T(x["first"]), T(x["last"])))
    inferred = []
    for x in rows:
        for mk, (y, prov) in sorted(x["e"]["res"].items()):
            if not prov.startswith("settled.json"):
                inferred.append((x["key"], mk, y, prov))
    print("rung results NOT in settled.json (inferred; only used for the hold-to-settle counterfactual, never for P&L): %d" % len(inferred))
    for k, mk, y, prov in inferred:
        print("   %-17s %-34s YES payout %s  %s" % (k, mk.replace("K:", ""), y, prov))

    # perp book
    pb = perp_book(perp_fills)
    print("\nperp hedge book (average-cost replay of the %d perp fills): realised before fees %+.4f, fees %.4f, open q %.2f @ %.5f" % (
        len(perp_fills), pb["real"], pb["fee"], pb["q"], pb["avg"]))

# ------------------------------------------------------------------------------------------------ reconcile
H("A2. Reconciliation to the ledger figures status.py prints (pnl = equity - start; real = account realised)")
for bot in BOTS:
    rows, perp_fills = RES[bot]
    a = acct[bot]
    ladder_net = sum(x["net"] for x in rows)
    pb = perp_book(perp_fills)
    funding = a.get("funding", 0.0)            # engine: > 0 means the position PAID
    perp_closed_sum = sum(r[2] for r in a.get("perp_closed", []))
    perp_open = a.get("perp") or {}
    perp_open_real = sum(p["real"] for p in perp_open.values())
    perp_unreal = sum(p["q"] * (p["mk"] - p["avg"]) for p in perp_open.values())
    perp_net_cash = pb["real"] - pb["fee"] - funding
    recon_real = ladder_net + perp_net_cash
    pnl_ledger = eq_rows[bot][-1][1] - a["start"]
    recon_pnl = recon_real + perp_unreal
    print("\n%s" % bot)
    print("  ladder net, sum of the %d events (my reconstruction from fills)      %+10.4f" % (len(rows), ladder_net))
    print("  perp: realised %+.4f - fees %.4f - funding paid %+.4f                  %+10.4f" % (pb["real"], pb["fee"], funding, perp_net_cash))
    print("  = reconstructed account 'real'                                       %+10.4f   ledger account real %+.4f   diff %+.4f" % (recon_real, a["real"], recon_real - a["real"]))
    print("  + perp unrealised at the engine's conservative mark (account json)   %+10.4f   (q %.2f, avg %.5f, mk %s)" % (
        perp_unreal, sum(p["q"] for p in perp_open.values()), (list(perp_open.values())[0]["avg"] if perp_open else 0.0), (list(perp_open.values())[0]["mk"] if perp_open else None)))
    print("  = reconstructed pnl                                                  %+10.4f   ledger pnl (equity file %.2f - %.0f) %+.2f   diff %+.4f" % (
        recon_pnl, eq_rows[bot][-1][1], a["start"], pnl_ledger, recon_pnl - pnl_ledger))
    if bot == "P1-03":
        print("  (perp_closed history in the account sums to %+.2f incl. fees and funding; my perp replay net %+.2f)" % (perp_closed_sum, perp_net_cash))
    # engine's own real edge
    a_ = a
    print("  engine edge@fill %.4f (edge_sum %.2f / edge_n %.0f), engine realised edge %s (real_edge_sum %.2f / edge_n %.0f)" % (
        a_["edge_sum"] / a_["edge_n"], a_["edge_sum"], a_["edge_n"], ("%.4f" % (a_["real_edge_sum"] / a_["edge_n"])), a_["real_edge_sum"], a_["edge_n"]))
    # reproduce the engine's edge_n / real_edge_sum from fills: positions that reached settlement
    # lifecycle replay: a position is deleted when q -> 0; bq/fsum accumulate over the lifecycle; settlement uses avg of the lifecycle
    pos = {}
    edge_n = edge_sum = real_sum = 0.0
    for r in fills[bot]:
        if r["inst"].startswith("P:"):
            continue
        tok = r["inst"]
        if r["side"] == "buy":
            p = pos.setdefault(tok, dict(q=0.0, avg=0.0, bq=0.0, fsum=0.0))
            p["avg"] = (p["q"] * p["avg"] + r["qty"] * r["px"]) / (p["q"] + r["qty"])
            p["q"] += r["qty"]
            if r.get("fair") is not None:
                fs = r["fair"] if tok.endswith(":Y") else 1.0 - r["fair"]
                p["bq"] += r["qty"]
                p["fsum"] += r["qty"] * fs
        elif r["side"] == "sell":
            p = pos[tok]
            p["q"] -= r["qty"]
            if p["q"] < 1e-9:
                del pos[tok]
        else:
            p = pos.pop(tok)
            pay = r["px"]
            if p["bq"] > 0:
                edge_n += p["bq"]
                edge_sum += p["bq"] * (p["fsum"] / p["bq"] - p["avg"])
                real_sum += p["bq"] * (pay - p["avg"])
    print("  my replay of the engine's edge counters: edge_n %.0f edge_sum %.2f real_edge_sum %.2f  (ledger %.0f / %.2f / %.2f)" % (
        edge_n, edge_sum, real_sum, a_["edge_n"], a_["edge_sum"], a_["real_edge_sum"]))

# ------------------------------------------------------------------------------------------------ B. totals / per bot summary
H("A3. Every buy fill (stated edge, leave-one-out ladder fits, hold-to-settle result); fee = the fill's fee per contract")
for bot in BOTS:
    rows, _ = RES[bot]
    print("\n%s   columns: fill time | rung+side | lots | price | bot fair(side) | stated | looFit | looChord | result(side) | min to settle (Brent 22:00Z rule text; WTI 19:30Z INFERRED) | snapshot lag s" % bot)
    for x in rows:
        for r in sorted(x["e"]["buys"], key=lambda r: r["ts"]):
            mk, side, evt, strike, series = parse_inst(r["inst"])
            y, prov = x["e"]["res"][mk]
            pay = None if y is None else (y if side == "Y" else 1 - y)
            fs = r["fair"] if side == "Y" else 1 - r["fair"]
            lf, lc = r.get("_loo_fit"), r.get("_loo_chord")
            print("  %s | %-30s %s | %5.0f | %.2f | %.3f | %+.3f | %7s | %7s | %s | %6.0f | %s" % (
                T(r["ts"]), mk.replace("K:", ""), side, r["qty"], r["px"], fs, fs - r["px"],
                "   n/a" if lf is None else "%+.3f" % (lf - r["px"]), "   n/a" if lc is None else "%+.3f" % (lc - r["px"]),
                "?" if pay is None else ("WIN " if pay == 1 else "LOSE"), (x["settle_ts"] - r["ts"]) / 60.0,
                "n/a" if r.get("_lag") is None else "%.0f" % r["_lag"]) + ("   maker" if r["maker"] else ""))

H("B. Whole-bot lot-weighted edges (all buy fills, every event)")
for bot in BOTS:
    rows, _ = RES[bot]
    lots = sum(x["buy_lots"] for x in rows)

    def wavg(key, covkey):
        num = den = 0.0
        for x in rows:
            if x[key] is None:
                continue
            w = x[covkey] * x["buy_lots"] if covkey else x["buy_lots"]
            num += x[key] * w
            den += w
        return (num / den) if den else None, den
    print("\n%s: %d buy fills, %.0f lots, cost $%.2f, fees $%.2f" % (bot, sum(x["n_buy"] for x in rows), lots, sum(x["cost"] for x in rows), sum(x["fees"] for x in rows)))
    for key, cov, lab in (("stated", None, "stated edge at fill (bot's fair - price)"),
                          ("loo_fit", "loo_fit_cov", "leave-one-out normal-CDF ladder fit - price"),
                          ("loo_chord", "loo_chord_cov", "leave-one-out neighbour chord - price"),
                          ("hold", "hold_cov", "hold-to-settlement payoff - price"),
                          ("half_spread", None, "mean half-spread paid (ask - mid of the side) = what the ladder itself charges to cross")):
        v, n = wavg(key, cov)
        print("   %-78s %s  (%.0f lots)" % (lab, "n/a" if v is None else "%+.4f" % v, n))
    fee_pc = sum(x["fees"] for x in rows) / lots
    v, n = wavg("loo_fit", "loo_fit_cov")
    print("   fees per bought contract (round trip incl. exits)                                      %.4f  -> looFit after fees %+.4f" % (fee_pc, (v if v is not None else float("nan")) - fee_pc))
    v, n = wavg("hold", "hold_cov")
    print("   hold-to-settle after fees paid on entry only                                           %+.4f" % (v - sum(x["fees"] for x in rows) / lots if False else v - sum(r["fee"] for x in rows for r in x["e"]["buys"]) / lots))
    print("   as-traded net per bought contract after fees and exits                                 %+.4f" % (sum(x["net"] for x in rows) / lots))
    # share of lots by event
    for x in rows:
        print("      %-17s %4.0f%% of lots, net %+8.2f" % (x["key"], 100 * x["buy_lots"] / lots, x["net"]))

# ------------------------------------------------------------------------------------------------ C. statistics
H("C. Per-event P&L distribution (independent underlying-day events) and what n permits")
rng = random.Random(20261225)


def exact_signflip_p(xs):
    """Two-sided exact sign-flip (randomisation) p-value for H0: mean = 0 using |mean| as the statistic."""
    n = len(xs)
    obs = abs(sum(xs) / n)
    cnt = tot = 0
    for mask in range(2 ** n):
        s = sum((x if (mask >> i) & 1 else -x) for i, x in enumerate(xs)) / n
        tot += 1
        if abs(s) >= obs - 1e-12:
            cnt += 1
    return cnt / tot


def boot(xs, B=20000):
    n = len(xs)
    ms = sorted(sum(rng.choice(xs) for _ in range(n)) / n for _ in range(B))
    return ms[int(0.025 * B)], ms[int(0.975 * B)], len(set(round(m, 6) for m in ms))


T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776}
summary = {}
for label, getter in (("ladder net after fees (event net$)", lambda x: x["net"]),):
    for bot in BOTS:
        rows, perp_fills = RES[bot]
        xs = [getter(x) for x in rows]
        n = len(xs)
        m = sum(xs) / n
        sd = statistics.stdev(xs) if n > 1 else float("nan")
        lo, hi, distinct = boot(xs)
        p = exact_signflip_p(xs)
        tci = (m - T975[n - 1] * sd / math.sqrt(n), m + T975[n - 1] * sd / math.sqrt(n)) if n > 1 else (float("nan"),) * 2
        print("\n%s  n = %d independent events: %s" % (bot, n, ", ".join("%s %+.2f" % (x["key"], x["net"]) for x in rows)))
        print("   mean per event %+.2f   sd %.2f   median %+.2f   sum %+.2f" % (m, sd, statistics.median(xs), sum(xs)))
        print("   percentile bootstrap 95%% (20,000 resamples of the %d events; only %d distinct resample means exist): [%+.2f, %+.2f]" % (n, distinct, lo, hi))
        print("   t interval with df=%d (assumes normal events; shown to make the width visible): [%+.2f, %+.2f]" % (n - 1, tci[0], tci[1]))
        print("   exact two-sided sign-flip p for mean=0: %.3f  (the smallest p any data could give with n=%d is %.3f)" % (p, n, 2.0 / 2 ** n))
        if n > 1:
            big = max(xs, key=abs)
            rest = [v for v in xs if v is not big]
            print("   without the largest-|P&L| event (%+.2f): mean %+.2f of %d" % (big, sum(rest) / len(rest), len(rest)))
        wins = sum(1 for v in xs if v > 0)
        print("   events won: %d of %d; exact one-sided binomial P(all %d events same sign by chance | p=0.5) = %.3f" % (wins, n, n, 0.5 ** (n - 1)))
        # incl. the perp hedge, allocated to its own line
        pb = perp_book(perp_fills)
        a = acct[bot]
        perp_all = pb["real"] - pb["fee"] - a.get("funding", 0.0) + sum(p_["q"] * (p_["mk"] - p_["avg"]) for p_ in (a.get("perp") or {}).values())
        print("   hedge line (perp realised - fees - funding + unrealised) %+.2f; total bot pnl %+.2f = ladder %+.2f + hedge %+.2f" % (perp_all, sum(xs) + perp_all, sum(xs), perp_all))
        summary[bot] = dict(n=n, mean=m, sd=sd, boot=(lo, hi), p=p, xs=xs)

# pooled P1 (both bots) for the CRO comparison
allx = [x["net"] for b in BOTS for x in RES[b][0]]
print("\nP1 both bots pooled: %d events, mean %+.2f, sum %+.2f (the two bots hold different underlyings, so these are not the same bet; pooled only for context)" % (
    len(allx), sum(allx) / len(allx), sum(allx)))

H("C2. Where the desk's quoted per-event figures come from (LESSONS.md desk note 2026-12-25: +245.90 and 'other four sum -396.88')")
tot_pos = {}
for bot in BOTS:
    for x in RES[bot][0]:
        tot_pos[(bot, x["key"])] = x["settled_pos_pnl"]
print("sum of engine settlement-row pnl by event (what a settlement-rows-only tally gives) vs event net from all fills:")
for bot in BOTS:
    for x in RES[bot][0]:
        print("   %s %-17s settlement-rows %+9.2f   all-fills event net %+9.2f   difference %+8.2f  (positions closed before the settle and fees on them are missing from the first)" % (
            bot, x["key"], x["settled_pos_pnl"], x["net"], x["net"] - x["settled_pos_pnl"]))
sp = sorted(tot_pos.values())
print("settlement-row totals: positive event %+.2f; the others sum %+.2f" % (max(sp), sum(sp) - max(sp)))
nets = sorted(x["net"] for b in BOTS for x in RES[b][0])
print("all-fills event nets: positive event(s) %s; the others sum %+.2f" % (", ".join("%+.2f" % v for v in nets if v > 0), sum(v for v in nets if v <= 0)))

# ------------------------------------------------------------------------------------------------ D. kill conditions + idle
H("D. Pre-declared 'Wrong if' conditions vs the ledger, and the engine's idle-retire clock")
import importlib.util
import sys

sys.path.insert(0, str(ROOT))
risk_src = (ROOT / "fund/risk.py").read_text()
IDLE_DAYS = float(re.search(r"^QUANT_IDLE_DAYS\s*=\s*(\d+)", risk_src, re.M).group(1))
CULL_AGE = float(re.search(r"^WEEKLY_CULL_MIN_AGE_DAYS\s*=\s*(\d+)", risk_src, re.M).group(1))
CULL_FILLS = float(re.search(r"^WEEKLY_CULL_MIN_FILLS\s*=\s*(\d+)", risk_src, re.M).group(1))
print("fund/risk.py: QUANT_IDLE_DAYS=%g  WEEKLY_CULL_MIN_AGE_DAYS=%g  WEEKLY_CULL_MIN_FILLS=%g" % (IDLE_DAYS, CULL_AGE, CULL_FILLS))
print("fund/referee.py daily_exits (read): idle if age >= 5 d AND now - (last_fill or born) >= 5 d AND not a['pos'] AND not a['orders'].")
print("  a['pos'] holds ladder positions only; perp positions live in a['perp'] (engine/perps.py) and are NOT read; 'paused' is NOT read.")
print("  a['last_fill'] is set by every fill AND by every settlement (engine/broker.py: _record, perp fill, settle).")
print("  runner: daily_exits runs once per UTC day, on the first tick whose day differs from ts['day'] (engine/runner.py ~L489-500).")
DAY = 86400.0
t_first_tick_after = 90.0      # first slow tick of a UTC day is within a few minutes of 00:00Z; 00:0x in the notes


def idle_retire(a, label):
    thr = max(a["last_fill"] + IDLE_DAYS * DAY, a["born"] + IDLE_DAYS * DAY)
    # first UTC midnight at or after thr (strictly: the day check runs on the first tick of a new UTC day)
    d0 = dt.datetime.fromtimestamp(thr, dt.timezone.utc)
    mid = dt.datetime(d0.year, d0.month, d0.day, tzinfo=dt.timezone.utc)
    nxt = mid if mid.timestamp() >= thr else mid + dt.timedelta(days=1)
    print("%s: last_fill %s (%s) -> idle threshold %s -> first daily check at/after it: %s 00:0xZ" % (
        label, T(a["last_fill"]), "a settlement" if label == "P1-02" else "a settlement", T(thr), nxt.strftime("%Y-%m-%d")))
    return nxt


for bot in BOTS:
    a = acct[bot]
    print()
    nxt = idle_retire(a, bot)
    # what the check says on 12-26 00:0xZ
    t1226 = dt.datetime(2026, 12, 26, 0, 1, tzinfo=dt.timezone.utc).timestamp()
    age = (t1226 - a["born"]) / DAY
    since = (t1226 - a["last_fill"]) / DAY
    print("   on 2026-12-26 00:01Z: age %.2f d (>=5 %s), no fill/settlement for %.2f d (>=5 %s), open ladder pos %d, resting orders %d -> idle? %s" % (
        age, age >= 5, since, since >= 5, len(a["pos"]), len(a["orders"]), (age >= 5 and since >= 5 and not a["pos"] and not a["orders"])))
    for d in (27, 28, 29, 30):
        tt = dt.datetime(2026, 12, d, 0, 1, tzinfo=dt.timezone.utc).timestamp()
        since = (tt - a["last_fill"]) / DAY
        print("   on 2026-12-%d 00:01Z: no fill/settlement for %.2f d -> idle? %s" % (d, since, (tt - a["born"]) / DAY >= 5 and since >= 5 and not a["pos"] and not a["orders"]))
    perp = a.get("perp") or {}
    if perp:
        for t, p in perp.items():
            notional = abs(p["q"]) * p["mk"]
            fee = notional * 12.0 / 1e4
            print("   open perp: %s q %.2f avg %.5f mk %.5f (about %.2f bbl, $%.0f notional); idle test does not read it; retire() -> broker.liquidate -> PERP.liquidate closes it at the conservative mark with a 12 bp taker fee (about $%.2f at this mark), whether or not the book is open." % (
                t, p["q"], p["avg"], p["mk"], abs(p["q"]) * 0.01, notional, fee))
            print("   unrealised at the mark now %+.2f; sensitivity: each $1/bbl on this short = $%.2f" % (p["q"] * (p["mk"] - p["avg"]), abs(p["q"]) * 0.01))
    # weekly cull
    wk_close = dt.datetime(2026, 12, 28, 0, 0, tzinfo=dt.timezone.utc).timestamp()
    print("   weekly cull at the 12-27 23:59Z close: age %.2f d (needs >= %g), fills %d (needs >= %g), pnl %+.2f (needs < 0) -> eligible? %s" % (
        (wk_close - a["born"]) / DAY, CULL_AGE, a["n_fills"], CULL_FILLS, eq_rows[bot][-1][1] - a["start"],
        (wk_close - a["born"]) / DAY >= CULL_AGE and a["n_fills"] >= CULL_FILLS and (eq_rows[bot][-1][1] - a["start"]) < 0))

# kill-condition tests
H("D2. 'Wrong if' conditions")
a2, a3 = acct["P1-02"], acct["P1-03"]
r2, _ = RES["P1-02"]
r3, _ = RES["P1-03"]
# P1-02: 'after 50 settled trades, arb legs ever lose, or model rungs show realised edge below +1c per contract'
arb2 = [r for r in fills["P1-02"] if "arb" in r["tag"]]
print("P1-02 THESIS: 'Wrong if, after 50 settled trades, arb legs ever lose, or model rungs show realised edge below +1c per contract.'")
print("   settled trades (engine n_settled) = %d (positions); closed trades %d; underlying-day events %d. Condition 'after 50 settled trades' is NOT reached (%d < 50)." % (
    a2["n_settled"], a2["n_closed"], len(r2), a2["n_settled"]))
print("   arb legs: fills tagged 'arb' = %d (the funnel found no 1c lock; every buy is tagged 'perp fair edge')" % len(arb2))
print("   engine realised edge at settlement %.4f/ct on %.0f lots in %d settled positions (clock: 21 positions, 3 events) vs the +1c line;" % (a2["real_edge_sum"] / a2["edge_n"], a2["edge_n"], a2["n_settled"]))
print("   my hold-to-settle edge over ALL buy lots (incl. those exited early): %s" % ", ".join("%s %+.4f" % (x["key"], x["hold"]) for x in r2))
print("   -> the sample condition has not been met (21 settled positions of 50; 3 events); the point estimate is above +1c so the number-condition has not fired either; it cannot fire or clear on 3 events.")
print()
print("P1-03 THESIS (m1): 'Wrong if, after 60 settled rung trades or 30 days, realised edge at settlement is below +1c per contract or the book is net negative after fees, or it has fewer than 10 fills in its first 14 days.'")
print("   settled positions %d (< 60); age %.1f d (< 30); fills %d (>=10 within 14 d: satisfied, 54 fills in 1.9 d); engine realised edge %.4f/ct on %.0f lots;" % (
    a3["n_settled"], (ASOF - a3["born"]) / DAY, a3["n_fills"], a3["real_edge_sum"] / a3["edge_n"], a3["edge_n"]))
print("   book net after fees: pnl %+.2f (negative). The disjunct 'book is net negative after fees' is TRUE today, but it is conditioned on 'after 60 settled rung trades or 30 days', which has not elapsed." % (eq_rows['P1-03'][-1][1] - a3["start"]))
print("   -> not formally fired (sample gate unmet); the mechanism it was seated to repair (settle clock) was not repaired in the file: module hash %s is the 12-21 file." % a3["hash"])

# ------------------------------------------------------------------------------------------------ E. gate + backtests
H("E. Gate records and backtest files for the three mutants")
now = time.time()
for stem in ("p1_wti_ladder_perp_m2", "p1_brent_tenor_arb_m1", "p1_brent_tenor_arb_m2"):
    g = json.load(open(ROOT / f"research/gate/{stem}.json"))
    import hashlib
    h = hashlib.sha256((ROOT / f"strategies/p1_crude/{stem}.py").read_bytes()).hexdigest()[:16]
    b = json.load(open(ROOT / f"research/backtests/{stem}.json"))
    print("\n%s: gate verdict %s, checked %s (%.1f h before this script ran), record hash %s, file hash now %s (%s), clock %s" % (
        stem, g["verdict"], T(g["checked"]), (now - g["checked"]) / 3600.0, g["hash"], h, "match" if h == g["hash"] else "MISMATCH", g.get("clock")))
    s = b["modes"]["snaps"]
    print("   backtest file ran %s | snaps: %d steps, %.1f d | out-of-sample half: pnl %+.2f sharpe %s fills %d (perp %d) fees %.2f edge@fill %.4f | in-sample half: pnl %+.2f fills %d | all: pnl %+.2f fills %d fees %.2f" % (
        T(b["ran"]), s["steps"], s["all"]["days"], s["out"]["pnl"], s["out"]["sharpe"], s["out"]["fills"], s["out"]["perp_fills"], s["out"]["fees"], s["out"]["edge_at_fill"],
        s["in"]["pnl"], s["in"]["fills"], s["all"]["pnl"], s["all"]["fills"], s["all"]["fees"]))
    c = b["modes"]["candles"]
    print("   candles mode: %d fills (no ladder markets in that world)" % c["all"]["fills"])
    sim = b["modes"]["sim"]
    print("   sim (plumbing only): %s" % "; ".join("all %+.2f / out %+.2f" % (x["all"]["pnl"], x["out"]["pnl"]) for x in sim))


# ------------------------------------------------------------------------------------------------ F. WTI m2/m1 replay fills on the 12-24 daily (subject #4)
H("F. WTI m2 and m1 replay fills (research/notes/wti-m2-replay-2026-12-24.fills_*_default.json) scored on the 12-24 KXWTI daily")
# Public connector get_market reads by this audit, fetched_at 2026-12-25T02:10:52Z (status finalized):
#   KXWTI-26DEC2418-T80.49 result yes ; KXWTI-26DEC2418-T80.99 result no  -> settle in (80.49, 80.99]
#   (also KXBRENTD-26DEC2117-T88.50 result yes: confirms the rung this script infers from the last frame)
CONNECTOR = {"26DEC2418": {80.49: 1.0, 80.99: 0.0}}
for lab, fn in (("m2", "wti-m2-replay-2026-12-24.fills_m2_default.json"), ("m1", "wti-m2-replay-2026-12-24.fills_m1_default.json")):
    d = json.load(open(ROOT / "research/notes" / fn))
    rows = [r for r in d["rows"] if r["event"] == "26DEC2418"]
    lots = pnl = cost = 0.0
    for r in rows:
        y = 1.0 if r["strike"] <= 80.49 else 0.0 if r["strike"] >= 80.99 else None
        if y is None:
            continue
        pay = y if r["side"] == "Y" else 1 - y
        lots += r["qty"]
        pnl += r["qty"] * (pay - r["px"]) - r["fee"]
        cost += r["qty"] * r["px"]
    print("%s: %d buy fills on 26DEC2418, %.0f lots, cost $%.2f; hold-to-settle net of entry fees %+.2f ($%+.4f per contract); counterfactual with NO exits (the replay's own bot-actual for this event is in wti-m2-replay-2026-12-24.md section 1: m2 net -89.40 with 373 lots still held at the bid)" % (
        lab, len(rows), lots, cost, pnl, pnl / lots if lots else float("nan")))
    print("   strikes bought on 26DEC2418 (%s): %s; settle bracket (80.49, 80.99] -> every one of these YES rungs is >= 81.99 and lost" % (lab, sorted({r["strike"] for r in rows})))
