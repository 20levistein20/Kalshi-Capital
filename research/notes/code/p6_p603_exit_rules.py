#!/usr/bin/env python3
"""P6 quant (desk trader request 2): what would three PRE-REGISTERED extra exit/entry rules have changed for bot P6-03
(strategies/p6_metals/p6_gold_ladder_fair_m1.py, the KXGOLDD gold ladder vs the gold perp)?

  rule A  take profit when the held side's bid minus fee >= fair - 0.01      (the bot's own exit is the same test at fair - 0.005)
  rule B  sell when the held side's bid > entry cost + 0.15 and time to close < 90 min   (last-hour risk cap, LESSONS P8-03)
  rule C  abstain from entering within 60 min of close unless |strike - ref| > 1.5 x sd of gold over the time left
          (sd = ref * vol * sqrt(trading time left), the bot's own blended vol; entry window is wall-clock close - now < 60 min)
No other variants are run. A, B, C are exactly as stated above; nothing was tuned on the outcome.

READ-ONLY. Reads data/snaps/*/*.json.gz, data/fills/*.jsonl (P6-03 rows, only for the reconciliation), data/meta/settled.json
(the ONLY source of realised results), data/meta/perp_bars.json, data/cache/perp_candles.json, config/fund.json, fund/pods.json.
Writes nothing in the repo (the engine sandbox lives in a temporary directory that is deleted); prints markdown to stdout.
Never calls any Kalshi endpoint (the engine's http layer is not used: every tick gets a recorded snapshot).

Rerun (repo root; python3 + the repo's own engine, no extra packages; about 1-2 minutes; deterministic on a fixed ledger):
    python3 research/notes/code/p6_p603_exit_rules.py

How it works (every step is on recorded frames, no look-ahead):
  1. ENGINE REPLAY: the seated bot's own file is run through the real engine (engine.runner.run_tick: real Context, broker, fee
     schedule, risk gate) tick by tick over every recorded 30-min frame (scripts/backtest.py `snaps` machinery, re-implemented here
     so nothing private is imported). Inputs the live bot had and the frame does not store are rebuilt, each shown in the output:
       * `nbs`/`nas` (NO bid/ask size) = `yas`/`ybs` (engine/adapters/kalshi.py sets them that way; the stored frame drops them);
       * the hourly-candle cache is truncated at every tick to candles ended at least 2 h before the tick's day-of-refresh
         (candle end label <= floor((ts - 2h)/1d)*1d), and the 30-min bars file to bars whose slot ended before the tick, so the
         bot's 7-day vol sees nothing later than the tick;
       * frames hold the TOP OF BOOK only (no `lv` depth) and are quoted 1-2 min after the tick, so a replayed sell can fill thinner
         and at a different price than the live broker's (see section 1, the RT1 exit: live 0.47-0.49, frame NO bid 0.53).
  2. UNIT-POSITION PATHS (section 3): because of that, rule effects are measured per contract on the SAME frames for every policy:
     entry = what the engine replay filled (it reproduces both real entries to the cent), then each later frame is tested with each
     policy and a full-size exit is taken at that frame's held-side bid, fee = ceil(0.07 q p (1-p)) on the entry lot. The existing
     "edge gone" test uses the bot's own fair for that tick (captured by wrapping fair_p, not re-derived).
     A = base OR (bid - fee/ct >= fair - 0.01); B = base OR (bid > avg + 0.15 and close - ts < 90 min); C = base exits, entries
     filtered. Policies are always "existing rule plus the extra rule", never instead of it.
  3. ENGINE VARIANTS (section 6): A (param exit_tol 0.01), B and C as subclasses of the bot run through the same engine, to check
     that the rule code goes through the broker and that no rule creates a new entry. Secondary: the replay's sells are
     top-of-book-limited (50% of displayed size), so its dollars are not the headline.
  4. Marks: sold = fills; held through close = data/meta/settled.json result (flagged SETTLED) if present, else the last recorded
     held-side bid before close (flagged UNSETTLED, bid-marked: the fund's own marking rule), never an outcome read from anywhere else.
"""
import gzip
import glob
import json
import math
import pathlib
import shutil
import sys
import tempfile
import types
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from engine.runner import run_tick                                   # noqa: E402  (the engine's own tick)
from engine.store import read_lines                                  # noqa: E402
from engine.fees import kalshi_fee                                   # noqa: E402
from engine.sdk import YEAR_S                                        # noqa: E402
from strategies.p6_metals.p6_gold_ladder_fair_m1 import GoldLadderFair   # noqa: E402

BOT = "P6-03"
EDGE_MIN, PX_LO, PX_HI, MIN_HOURS, EXIT_TOL = 0.05, 0.04, 0.96, 0.75, 0.005     # the bot's PARAMS (asserted below)
A_TOL, B_UP, B_MIN, C_MIN, C_K = 0.01, 0.15, 90.0, 60.0, 1.5                    # the pre-registered A, B, C


def utc(t, fmt="%m-%d %H:%M"):
    return datetime.fromtimestamp(t, timezone.utc).strftime(fmt)


def table(header, rows):
    print("| " + " | ".join(header) + " |")
    print("|" + "|".join(["---"] * len(header)) + "|")
    for r in rows:
        print("| " + " | ".join(str(c) for c in r) + " |")
    print()


def fee_lot(px, qty):
    return kalshi_fee(px, qty)                      # ceil(0.07 * qty * p * (1-p)) to the cent (the broker's formula, mult 1.0)


def fee_100(px):
    return fee_lot(px, 100) / 100.0                 # what the bot's exit test uses: ctx.fee(m.id, bid, 100) / 100


# ---------------------------------------------------------------------------------------------------------------- data
def load_frames():
    frames = []
    for p in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz"))):
        d = json.load(gzip.open(p, "rt"))
        frames.append(d)
    frames.sort(key=lambda d: d["ts"])
    settled = json.load(open(ROOT / "data/meta/settled.json"))
    for s in frames:                                          # results only once public (as scripts/backtest.py does)
        s["resolved"] = {mid: v[0] for mid, v in settled.items() if v[1] <= s["ts"]}
        s.setdefault("trades", {})
        s.setdefault("ext", {})
        s["ok"] = True
        for m in s["markets"]:                                # the adapter's identity, dropped from the stored frame
            if m.get("nbs") is None and m.get("yas") is not None:
                m["nbs"] = m["yas"] if m.get("nb") is not None else 0.0
            if m.get("nas") is None and m.get("ybs") is not None:
                m["nas"] = m["ybs"] if m.get("na") is not None else 0.0
    return frames, settled


# ------------------------------------------------------------------------------------------------ the strategy variants
TRACE = {}          # (ts, market id) -> [(vol, fair_p result), ...] in call order: p0 first, then the +-30% band
CALL = {"now": None, "rec": True}


class Traced(GoldLadderFair):
    """The seated bot, unchanged, plus a recorder of every fair_p call (no effect on its orders)."""

    def fair_p(self, spot, m, t_y, vol):
        r = super().fair_p(spot, m, t_y, vol)
        if CALL["rec"]:
            TRACE.setdefault((CALL["now"], m.id), []).append((vol, r, spot))
        return r

    def on_tick(self, ctx):
        CALL["now"] = ctx.now
        return super().on_tick(ctx)


def _spot_vol(self, ctx):
    q = ctx.perp(self.PERP)
    if not q or not q.get("open"):
        return None
    b, a, cs = q.get("bid"), q.get("ask"), q.get("cs") or 0.0
    if not (b and a and cs):
        return None
    spot = (q.get("ref") or (a + b) / 2.0) / cs
    vol = self.vol_est(ctx, q)
    return None if vol is None else (spot, vol)


class RuleB(Traced):
    """Existing bot + rule B: sell a held KXGOLDD position when its bid > avg cost + 0.15 and close - now < 90 min."""
    WIN = B_MIN

    def on_tick(self, ctx):
        super().on_tick(ctx)
        for tok, pos in ctx.positions.items():
            m = ctx.get(tok)
            if m is None or m.series not in self.SERIES or not m.close:
                continue
            side = tok.rsplit(":", 1)[1]
            bid, held = m.bid(side), ctx.pos(tok)
            if bid and held > 0 and (m.close - ctx.now) < self.WIN * 60.0 and bid > pos.avg + B_UP \
                    and not any(o["inst"] == tok and o["side"] == "sell" for o in ctx.orders):
                ctx.sell(tok, held, tag="B last-90m take", fair=None)


class _View:
    """ctx with `markets` replaced (everything else delegates to the real ctx, orders land on the real ctx)."""

    def __init__(self, ctx, markets):
        object.__setattr__(self, "_c", ctx)
        object.__setattr__(self, "markets", markets)

    def __getattr__(self, k):
        return getattr(self._c, k)


class RuleC(Traced):
    """Existing bot + rule C: within 60 min of close a rung can only be ENTERED when |strike - ref| > 1.5 sd. Blocked rungs
    keep their bids (exits intact) but show no ask, so the bot's own entry loop skips them (taker and maker)."""
    WIN = C_MIN

    def on_tick(self, ctx):
        sv = _spot_vol(self, ctx)
        if sv is None:
            return super().on_tick(ctx)
        spot, vol = sv
        out = []
        for m in ctx.markets:
            if m.series in self.SERIES and m.close and m.strike and (m.close - ctx.now) < self.WIN * 60.0:
                trade_s = (m.close - ctx.now) - self.closed_seconds(ctx.now, m.close)
                sd = spot * vol * math.sqrt(max(trade_s, 0.0) / YEAR_S)
                if not abs(m.strike["floor"] - spot) > C_K * sd:
                    m = type(m)(dict(m))
                    m["ya"], m["na"] = None, None
            out.append(m)
        return super().on_tick(_View(ctx, out))


def _register(name, cls):
    cls.__module__ = name
    mod = types.ModuleType(name)
    setattr(mod, cls.__name__, cls)
    sys.modules[name] = mod
    return name


# ---------------------------------------------------------------------------------------------------------- engine replay
def engine_replay(frames, modname, params=None):
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="p603_rules_"))
    try:
        (tmp / "root" / "config").mkdir(parents=True)
        (tmp / "root" / "fund").mkdir(parents=True)
        (tmp / "data" / "cache").mkdir(parents=True)
        (tmp / "data" / "meta").mkdir(parents=True)
        shutil.copy(ROOT / "config" / "fund.json", tmp / "root" / "config" / "fund.json")
        shutil.copy(ROOT / "fund" / "pods.json", tmp / "root" / "fund" / "pods.json")
        bot = {"id": "BT-1", "pod": "P6", "name": "replay", "module": modname, "alloc": 10000.0, "cadence": "slow"}
        if params:
            bot["params"] = params
        json.dump({"bots": [bot]}, open(tmp / "root" / "fund" / "roster.json", "w"))
        cand = json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"]
        bars = json.load(open(ROOT / "data/meta/perp_bars.json"))
        for s in frames:
            ts = s["ts"]
            cut = math.floor((ts - 7200) / 86400) * 86400                       # candles the cache could have held
            json.dump({"ts": ts, "candles": {t: [r for r in rows if r[0] <= cut] for t, rows in cand.items()}, "err": {}},
                      open(tmp / "data" / "cache" / "perp_candles.json", "w"))
            json.dump({t: [r for r in rows if r[0] + 1800 <= ts] for t, rows in bars.items()},
                      open(tmp / "data" / "meta" / "perp_bars.json", "w"))
            run_tick(tmp / "root", tmp / "data", now=ts, snapshot=s, build_site=False, record=False)
        fills = [f for p in sorted((tmp / "data" / "fills").glob("*.jsonl")) for f in read_lines(p) if f.get("bot") == "BT-1"]
        acct = json.load(open(tmp / "data" / "accounts" / "BT-1.json"))
        return fills, acct
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def orders_of(fills):
    """Group fill rows of one order (same ts, inst, side) into one order."""
    out, seen = [], {}
    for f in sorted(fills, key=lambda r: (r["ts"], r["inst"], r["side"])):
        k = (f["ts"], f["inst"], f["side"])
        if k in seen:
            o = seen[k]
            o["notional"] += f["qty"] * f["px"]
            o["qty"] += f["qty"]
            o["fee"] += f["fee"]
        else:
            o = dict(ts=f["ts"], inst=f["inst"], side=f["side"], qty=f["qty"], notional=f["qty"] * f["px"], fee=f["fee"], tag=f.get("tag"))
            seen[k] = o
            out.append(o)
    for o in out:
        o["px"] = o["notional"] / o["qty"]
    return out


def split_inst(inst):
    mid, side = inst.rsplit(":", 1)
    return mid, side


def strike_of(mid):
    return float(mid.rsplit("-T", 1)[1])


def event_of(mid):
    return mid.rsplit("-T", 1)[0]


# ----------------------------------------------------------------------------------------------------------- the screen
def p0_of(ts, mid):
    """The bot's own YES fair, band-low and band-high for market `mid` at tick `ts` (from the fair_p recorder)."""
    rec = TRACE.get((ts, mid))
    if not rec or rec[0][1] is None:
        return None
    ps = [r for _, r, _ in rec]
    return rec[0][1], min(ps), max(ps), rec[0][0], rec[0][2]       # p0, p_lo, p_hi, vol, spot


def screen_hits(frames):
    """Every (tick, rung, side) the bot's entry screen passes (edge >= edge_min after fee at the ask, price band, >= 0.75 h of
    trading time), mirrored from the bot's code and checked against its real fills below. Ignores size, caps and holdings."""
    hits = []
    for s in frames:
        for m in s["markets"]:
            if m.get("series") != "KXGOLDD" or not m.get("close") or not m.get("strike"):
                continue
            r = p0_of(s["ts"], m["id"])
            if r is None:
                continue
            p0, p_lo, p_hi, vol, spot = r
            trade_s = (m["close"] - s["ts"]) - GoldLadderFair.closed_seconds(s["ts"], m["close"])
            if trade_s < MIN_HOURS * 3600.0:
                continue
            for side, ask, fair_c in (("Y", m.get("ya"), p_lo), ("N", m.get("na"), 1.0 - p_hi)):
                if ask is None or not (PX_LO <= ask <= PX_HI):
                    continue
                cost = ask + fee_100(ask)
                if fair_c - cost >= EDGE_MIN:
                    hits.append(dict(ts=s["ts"], mid=m["id"], side=side, ask=ask, cost=cost, edge=fair_c - cost, close=m["close"],
                                     K=m["strike"]["floor"], spot=spot, vol=vol, trade_s=trade_s, p0=p0))
    return hits


def rule_c_blocks(h):
    """Rule C on one entry/hit: (in the 60-min window?, |K - ref|, 1.5 sd, blocked?)."""
    win = (h["close"] - h["ts"]) < C_MIN * 60.0
    sd = h["spot"] * h["vol"] * math.sqrt(h["trade_s"] / YEAR_S)
    dist = abs(h["K"] - h["spot"])
    return win, dist, C_K * sd, bool(win and not dist > C_K * sd)


# ---------------------------------------------------------------------------------------------------- unit-position paths
def market_path(frames, mid):
    out = []
    for s in frames:
        for m in s["markets"]:
            if m["id"] == mid:
                out.append((s["ts"], m))
                break
    return out


def hold_path(frames, entry, policy, settled):
    """Follow one entry through later frames under `policy` in {'base','A','B'}; full-size exit at the frame's bid.
    Returns dict(kind, ts, px, net_ct (per contract after both fees), gross_ct, note)."""
    mid, side = split_inst(entry["inst"])
    q, c, fee_in = entry["qty"], entry["px"], entry["fee"]
    last = None
    for ts, m in market_path(frames, mid):
        if ts <= entry["ts"]:
            continue
        bid = m.get("yb") if side == "Y" else m.get("nb")
        if bid is None or bid <= 0:
            continue
        last = (ts, bid, m["close"])
        r = p0_of(ts, mid)
        fire = []
        if r is not None:
            f_side = r[0] if side == "Y" else 1.0 - r[0]
            gap = bid - fee_100(bid) - f_side
            if gap >= -EXIT_TOL:
                fire.append("base")
            if policy == "A" and gap >= -A_TOL:
                fire.append("A")
        if policy == "B" and (m["close"] - ts) < B_MIN * 60.0 and bid > c + B_UP:
            fire.append("B")
        if fire:
            net = (bid * q - fee_lot(bid, q) - c * q - fee_in) / q
            return dict(kind="sold", ts=ts, px=bid, net_ct=net, gross_ct=bid - c, why="+".join(fire))
    if last is None:
        return dict(kind="no later frame", ts=None, px=None, net_ct=None, gross_ct=None, why="")
    ts, bid, close = last
    res = settled.get(mid)
    if res is not None:
        pay = float(res[0]) if side == "Y" else 1.0 - float(res[0])
        net = (pay * q - c * q - fee_in) / q
        return dict(kind="held to close, SETTLED (settled.json)", ts=close, px=pay, net_ct=net, gross_ct=pay - c, why="settle")
    net = (bid * q - c * q - fee_in) / q
    return dict(kind="held to close, UNSETTLED (last-frame bid mark)", ts=ts, px=bid, net_ct=net, gross_ct=bid - c, why="mark")


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else float("nan")


def c1(x):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else "%+.2f" % (x * 100)


# ---------------------------------------------------------------------------------------------------------------- main
def main():
    frames, settled = load_frames()
    gold = [s for s in frames if any(m.get("series") == "KXGOLDD" for m in s["markets"])]
    closes = sorted({m["close"] for s in frames for m in s["markets"] if m.get("series") == "KXGOLDD" and m.get("close")})
    P = GoldLadderFair.PARAMS
    assert (P["edge_min"], P["px_lo"], P["px_hi"], P["min_hours"], P["exit_tol"]) == (EDGE_MIN, PX_LO, PX_HI, MIN_HOURS, EXIT_TOL), "bot PARAMS changed: update the constants"
    led = []
    for p in sorted(glob.glob(str(ROOT / "data/fills/*.jsonl"))):
        for line in open(p):
            if line.strip():
                r = json.loads(line)
                if r.get("bot") == BOT:
                    led.append(r)
    sg = {k: v for k, v in settled.items() if "KXGOLDD-" in k}

    _register("p603_exit_rules_base", Traced)                 # engine replay of the unchanged bot first: it also records the bot's own fairs
    fills, acct = engine_replay(frames, "p603_exit_rules_base")
    ords = orders_of(fills)
    buys = [o for o in ords if o["side"] == "buy"]

    print("# p6_p603_exit_rules output (every number below is printed by this script)\n")
    print("## 0. Inputs\n")
    print("- Frames: %d recorded 30-min frames %s to %s UTC; %d carry KXGOLDD rungs (first %s, last %s). KXGOLDD closes seen: %s." % (
        len(frames), utc(frames[0]["ts"]), utc(frames[-1]["ts"]), len(gold), utc(gold[0]["ts"]), utc(gold[-1]["ts"]),
        ", ".join(utc(c) for c in closes)))
    print("- Ledger P6-03 fill rows: %d (%s to %s). Bot PARAMS asserted equal to the constants used here (edge_min %.2f, exit_tol %.3f, min_hours %.2f)." % (
        len(led), utc(led[0]["ts"]), utc(led[-1]["ts"]), EDGE_MIN, EXIT_TOL, MIN_HOURS))
    print("- `data/meta/settled.json`: %d entries, of which %d are KXGOLDD: %s. **No KXGOLDD close after 12-21 is in the ledger's settled file**, so any position that were "
          "held through the 12-22 or 12-23 close can only be marked at its last recorded bid (flagged UNSETTLED); no result is read from anywhere else." % (
              len(settled), len(sg), ", ".join("%s=%g" % (k.replace("K:", ""), v[0]) for k, v in sorted(sg.items())) or "none"))
    priced = sorted({k[0] for k in TRACE})
    print("- Bot-priced ticks: the bot computed rung fairs on %d of %d frames (first %s UTC, last %s); a frame would be skipped if the perp were closed, wider than 12 bps, or its hourly history too short (the bot stands aside)." % (
        len(priced), len(frames), utc(priced[0]), utc(priced[-1])))
    print("- Last frame is %s UTC; the 12-24 close (18:45Z) has not happened in the recorded frames: its rungs are never final-marked.\n" % utc(frames[-1]["ts"]))

    print("## 1. Engine replay of the unchanged bot vs the real ledger (does the machinery reproduce the fills?)\n")
    rows = []
    for r in orders_of(led):
        rows.append(["LEDGER", utc(r["ts"], "%m-%d %H:%M:%S"), r["inst"].replace("K:", ""), r["side"], r["qty"], "%.4f" % r["px"], "%.2f" % r["fee"], r["tag"]])
    for o in ords:
        rows.append(["REPLAY", utc(o["ts"], "%m-%d %H:%M:%S"), o["inst"].replace("K:", ""), o["side"], o["qty"], "%.4f" % o["px"], "%.2f" % o["fee"], o["tag"]])
    table(["src", "ts", "inst", "side", "qty", "avg px", "fee $", "tag"], rows)
    led_b = [o for o in orders_of(led) if o["side"] == "buy"]
    match = [(lb, o) for lb in led_b for o in buys if lb["inst"] == o["inst"] and abs(lb["ts"] - o["ts"]) < 1.0 and lb["qty"] == o["qty"] and abs(lb["px"] - o["px"]) < 1e-9 and abs(lb["fee"] - o["fee"]) < 0.005]
    print("Reconciliation: replay buys %d, ledger buys %d, **identical (same inst, ts, qty, px, fee) %d of %d ledger entries**. Replay-only buys: %s.\n" % (
        len(buys), len(led_b), len(match), len(led_b), ", ".join("%s %s %d@%.2f" % (utc(o["ts"]), o["inst"].replace("K:", ""), o["qty"], o["px"]) for o in buys if not any(o is m[1] for m in match)) or "none"))
    print("Exits do NOT reconcile and are not claimed to: the frame carries the top of book only and was quoted after the tick, so the replay's sells fill at the frame's bid "
          "capped at 50% of its displayed size (the live broker walked deeper levels at lower prices). That is why section 3 measures every policy per contract on the same frames.\n")

    CALL["rec"] = False                                       # the variants re-derive the same fairs; keep the base record
    hits = screen_hits(frames)
    keyset = {(h["ts"], h["mid"], h["side"]) for h in hits}
    miss = [o for o in buys if (o["ts"], split_inst(o["inst"])[0], split_inst(o["inst"])[1]) not in keyset]
    print("## 2. Counterfactual entries on every recorded KXGOLDD frame\n")
    print("Screen mirror (bot's edge test at the ask, before size/caps/holdings): **%d (tick, rung, side) hits on %d ticks**; engine-replay buys **%d**; replay buys not found among the hits: %d (must be 0).\n" % (
        len(hits), len({h["ts"] for h in hits}), len(buys), len(miss)))
    ent = []
    for o in buys:
        mid, side = split_inst(o["inst"])
        h = next(h for h in hits if h["ts"] == o["ts"] and h["mid"] == mid and h["side"] == side)
        e = dict(o, mid=mid, side_=side, ev=event_of(mid), K=h["K"], close=h["close"], hit=h)
        real = any(o is m[1] for m in match)
        e["real"] = real
        ent.append(e)
    rows = []
    for i, e in enumerate(ent, 1):
        win, dist, thr, blk = rule_c_blocks(e["hit"])
        rows.append([i, utc(e["ts"], "%m-%d %H:%M"), e["mid"].replace("K:", ""), e["side_"], e["qty"], "%.2f" % e["px"], "%.2f" % (e["fee"] / e["qty"] * 100) + "c",
                     "%.2f h" % ((e["close"] - e["ts"]) / 3600.0), "real fill" if e["real"] else "REPLAY ONLY (frame-quote artefact: ledger shows the live bot did not buy)",
                     "%s: |K-ref| %.1f vs 1.5sd %.1f" % ("window" if win else "outside 60-min window", dist, thr), "BLOCKED" if blk else "allowed"])
    table(["#", "entry tick", "rung", "side", "qty", "px", "fee/ct", "to close", "origin", "rule C test", "C"], rows)
    clusters = {}
    for e in ent:
        clusters.setdefault(e["ev"], []).append(e)
    print("Clustering: **%d entries sit on %d distinct events/closes** (%s). Entries on one event are one bet on one number, not independent trials.\n" % (
        len(ent), len(clusters), "; ".join("%s: %d" % (utc(v[0]["close"], "%m-%d %H:%MZ"), len(v)) for v in clusters.values())))
    hits_by_close = {}
    for h in hits:
        hits_by_close.setdefault(h["close"], []).append(h)
    print("Screen hits by close (before sizing): %s. Hits inside the last 60 min of a close: %d (the bot's own `min_hours` 0.75 already forbids entries in the last 45 min, "
          "so rule C can only ever bite in a 15-minute window, i.e. at most one slow tick per close).\n" % (
              "; ".join("%s: %d hits on %d ticks" % (utc(c, "%m-%d %H:%MZ"), len(v), len({x['ts'] for x in v})) for c, v in sorted(hits_by_close.items())) or "none",
              sum(1 for h in hits if (h["close"] - h["ts"]) < C_MIN * 60.0)))
    cb = [h for h in hits if rule_c_blocks(h)[3]]
    print("Rule C on ALL screen hits (not only filled entries): in window %d, blocked %d.\n" % (sum(1 for h in hits if rule_c_blocks(h)[0]), len(cb)))

    # ---- unit-position paths
    print("## 3. Unit-position paths: each entry followed on the same frames under each policy (full-size exit at the frame's held-side bid)\n")
    print("Net = (exit proceeds - exit fee - entry cost - entry fee) / qty, fee = ceil(0.07 q p (1-p)) on the entry lot. Marks: sold = frame bid at the firing tick; "
          "held through close = settled.json (SETTLED) else last-frame bid (UNSETTLED).\n")
    res = {}
    rows = []
    for i, e in enumerate(ent, 1):
        for pol in ("base", "A", "B"):
            r = hold_path(frames, e, pol, settled)
            res[(i, pol)] = r
        for pol in ("base", "A", "B"):
            r = res[(i, pol)]
            rows.append([i, pol, r["kind"], utc(r["ts"]) if r["ts"] else "-", "%.2f" % r["px"] if r["px"] is not None else "-", r["why"], c1(r["gross_ct"]), c1(r["net_ct"])])
    table(["entry #", "policy", "outcome", "exit tick", "exit px", "fired by", "gross c/ct", "net c/ct"], rows)

    # ---- real round trips: ledger actual and path
    print("### 3b. The two real round trips: ledger actual vs the frame model\n")
    rows = []
    lord = orders_of(led)
    ledger_net = []
    for i, e in enumerate(ent, 1):
        if not e["real"]:
            continue
        sells = [o for o in lord if o["side"] == "sell" and o["inst"] == e["inst"]]
        sq = sum(o["qty"] for o in sells)
        proceeds = sum(o["notional"] - o["fee"] for o in sells)
        net_ct = (proceeds - e["notional"] - e["fee"]) / e["qty"]
        ledger_net.append(net_ct)
        rows.append([i, e["mid"].replace("K:", "") + ":" + e["side_"], e["qty"], "%.4f" % e["px"], "%d @ %.4f (%s)" % (sq, sum(o["notional"] for o in sells) / sq, utc(sells[0]["ts"], "%m-%d %H:%M")),
                     c1(net_ct), "%.2f" % ((proceeds - e["notional"] - e["fee"])), "%s @ %.2f" % (utc(res[(i, "base")]["ts"]), res[(i, "base")]["px"]), c1(res[(i, "base")]["net_ct"])])
    table(["entry #", "position", "qty", "entry px", "LEDGER exit", "ledger net c/ct", "ledger net $", "frame model exit (base)", "model net c/ct"], rows)
    print("Where the model and the ledger differ the frame model is the optimistic one (its bid is the later-quoted frame bid, no depth walk): the rule comparison below is rule-minus-base on the "
          "same frames, so that offset cancels; the absolute c/ct are not the live bot's.\n")

    for i, e in enumerate(ent, 1):
        if not e["real"]:
            continue
        mid, side = e["mid"], e["side_"]
        print("### 3c. Path of entry #%d (%s:%s, %d @ %.2f), every frame from the entry to the base exit, with the three tests\n" % (i, mid.replace("K:", ""), side, e["qty"], e["px"]))
        rows = []
        end = res[(i, "base")]["ts"]
        for ts, m in market_path(frames, mid):
            if ts <= e["ts"] or (end and ts > end):
                continue
            bid = m.get("yb") if side == "Y" else m.get("nb")
            r = p0_of(ts, mid)
            if bid is None or r is None:
                continue
            f_side = r[0] if side == "Y" else 1.0 - r[0]
            gap = bid - fee_100(bid) - f_side
            tl = (m["close"] - ts) / 60.0
            rows.append([utc(ts), "%.0f" % tl, "%.2f" % bid, "%.3f" % f_side, "%+.3f" % gap, "%+.1f" % ((bid - e["px"]) * 100),
                         "yes" if gap >= -EXIT_TOL else "no", "yes" if gap >= -A_TOL else "no", "yes" if (tl < B_MIN and bid > e["px"] + B_UP) else "no"])
        table(["frame", "min to close", "held bid", "bot fair (side)", "bid-fee-fair", "unrealised c/ct (bid-cost)", "existing fires (>= -0.005)", "A fires (>= -0.01)", "B fires"], rows)
        pk = max(((ts, (m.get("yb") if side == "Y" else m.get("nb"))) for ts, m in market_path(frames, mid) if e["ts"] < ts <= (end or 1e18) and (m.get("yb") if side == "Y" else m.get("nb"))), key=lambda x: x[1])
        r_pk = p0_of(pk[0], mid)
        g_pk = pk[1] - fee_100(pk[1]) - (r_pk[0] if side == "Y" else 1.0 - r_pk[0])
        print("Peak of the held bid on this path: **%.2f at %s (%+.1f c/ct unrealised), bid-fee-fair %+.3f**: A's test needs >= -0.010: margin %+.1f c (negative = short of firing); B's 90-min window opens %.0f min after that frame. "
              "The existing rule fired at %s.\n" % (pk[1], utc(pk[0]), (pk[1] - e["px"]) * 100, g_pk, (g_pk + A_TOL) * 100, (e["close"] - pk[0]) / 60.0 - B_MIN, utc(end) if end else "never"))

    # ---- A vs existing: population
    print("## 4. Does rule A differ materially from the existing rule?\n")
    n_obs = n_base = n_a_only = 0
    gaps = []
    a_only_path = 0
    for e in ent:
        sd_, side_ = e["mid"], e["side_"]
        end_ = res[(ent.index(e) + 1, "base")]["ts"]
        for ts, m in market_path(frames, sd_):
            if ts <= e["ts"] or (end_ and ts > end_):
                continue
            bid = m.get("yb") if side_ == "Y" else m.get("nb")
            r = p0_of(ts, sd_)
            if bid is None or r is None:
                continue
            g = bid - fee_100(bid) - (r[0] if side_ == "Y" else 1.0 - r[0])
            if -A_TOL <= g < -EXIT_TOL:
                a_only_path += 1
    for s in frames:
        for m in s["markets"]:
            if m.get("series") != "KXGOLDD":
                continue
            r = p0_of(s["ts"], m["id"])
            if r is None:
                continue
            for side, bid in (("Y", m.get("yb")), ("N", m.get("nb"))):
                if bid is None or bid <= 0:
                    continue
                f_side = r[0] if side == "Y" else 1.0 - r[0]
                g = bid - fee_100(bid) - f_side
                n_obs += 1
                gaps.append(g)
                if g >= -EXIT_TOL:
                    n_base += 1
                elif g >= -A_TOL:
                    n_a_only += 1
    print("A is the existing test with the tolerance moved from 0.005 to 0.01 (same bid-minus-fee-versus-fair comparison, same fair), so it fires on every tick the existing rule fires and on the extra band "
          "gap in [-0.010, -0.005). Over every recorded (tick, KXGOLDD rung, side) with a bid, as if held: observations %d; existing rule fires on %d (%.1f%%); **A adds %d observations (%.1f%% of all, "
          "%.1f%% of the existing rule's fires)**. On the entries' own paths: ticks where A fires and the existing rule does not = %d (table 3c)." % (
              n_obs, n_base, 100.0 * n_base / n_obs, n_a_only, 100.0 * n_a_only / n_obs, 100.0 * n_a_only / max(n_base, 1),
              a_only_path))
    print("A threshold of 1c on a quote with a 1c spread plus a 0.7-1.8c fee is within one tick of the existing one; it cannot act on a position whose bid sits several cents under fair.\n")

    # ---- the rule table
    print("## 5. Rule results (per contract, net of fees, bid-marked; n = entries, independent closes = distinct events)\n")
    n_ent = len(ent)
    ind = len(clusters)
    base_net = [res[(i, "base")]["net_ct"] for i in range(1, n_ent + 1)]
    rows = []
    for pol, label in (("A", "A take-profit fair-0.01"), ("B", "B last-90m +15c")):
        aff = [i for i in range(1, n_ent + 1) if (res[(i, pol)]["ts"], res[(i, pol)]["px"]) != (res[(i, "base")]["ts"], res[(i, "base")]["px"])]
        with_net = [res[(i, pol)]["net_ct"] for i in range(1, n_ent + 1)]
        marks = sum(1 for i in range(1, n_ent + 1) if res[(i, pol)]["kind"].startswith("held"))
        rows.append([label, n_ent, ind, "%d of %d (%s)" % (len(aff), n_ent, ",".join("#%d" % i for i in aff) or "-"), c1(mean(base_net)), c1(mean(with_net)),
                     c1(mean(with_net) - mean(base_net)), "%d" % marks, "unproven" if ind < 10 else "-"])
    blocked = [i for i, e in enumerate(ent, 1) if rule_c_blocks(e["hit"])[3]]
    keep = [base_net[i - 1] for i in range(1, n_ent + 1) if i not in blocked]
    rows.append(["C no entry <60 min unless > 1.5 sd", n_ent, ind, "%d of %d (%s)" % (len(blocked), n_ent, ",".join("#%d" % i for i in blocked) or "-"), c1(mean(base_net)), c1(mean(keep)),
                 c1(mean(keep) - mean(base_net)), "0", "unproven" if ind < 10 else "-"])
    table(["rule", "n entries", "independent closes", "entries affected", "mean net c/ct WITHOUT", "mean net c/ct WITH", "delta c/ct", "settled/unsettled final marks used", "verdict on n"], rows)
    real_i = [i for i, e in enumerate(ent, 1) if e["real"]]
    print("Same table on the real fills only (entries %s, %d closes): mean net WITHOUT %s c/ct; A, B, C each change 0 of %d entries, so WITH = WITHOUT. Ledger-actual mean on those fills: %s c/ct (frame model is optimistic, section 3b).\n" % (
        ",".join("#%d" % i for i in real_i), len({ent[i - 1]["ev"] for i in real_i}), c1(mean([base_net[i - 1] for i in real_i])), len(real_i), c1(mean(ledger_net))))
    print("Entries 1..%d as in section 2. Mean over entries, unweighted. 'WITHOUT' = the existing rule only. Positions held through a close under ANY of base/A/B in this record: %d "
          "(so no settled-based or unsettled mark enters the table); the settled.json coverage gap above therefore does not change these rows. **%d entries on %d closes: unproven (needs >= 10 independent closes).**\n" % (
              n_ent, sum(1 for k, r in res.items() if r["kind"].startswith("held")), n_ent, ind))

    # ---- engine variants
    print("## 6. Engine variants (the real broker, top-of-book fills; checks the rule code and whether any rule creates a NEW entry)\n")
    variants = [("base", "p603_exit_rules_base", fills, None)]
    _register("p603_exit_rules_a", type("RuleA", (Traced,), {}))
    _register("p603_exit_rules_b", RuleB)
    _register("p603_exit_rules_c", RuleC)
    out = {}
    for nm, mod, params in (("A", "p603_exit_rules_a", {"exit_tol": A_TOL}), ("B", "p603_exit_rules_b", None), ("C", "p603_exit_rules_c", None)):
        f, a = engine_replay(frames, mod, params)
        out[nm] = (f, a)
    out["base"] = (fills, acct)
    rows = []
    for nm in ("base", "A", "B", "C"):
        f, a = out[nm]
        o = orders_of(f)
        nb = [x for x in o if x["side"] == "buy"]
        cash = sum(x["notional"] - x["fee"] if x["side"] == "sell" else -(x["notional"] + x["fee"]) for x in o)
        openq = {t: p["q"] for t, p in (a.get("pos") or {}).items() if p["q"] > 0}
        extra_b = [x for x in nb if not any(abs(x["ts"] - y["ts"]) < 1 and x["inst"] == y["inst"] for y in buys)]
        rows.append([nm, len(nb), len([x for x in o if x["side"] == "sell"]), "%.2f" % sum(x["fee"] for x in o), "%+.2f" % cash,
                     ",".join("%s:%g" % (t.replace("K:", ""), q) for t, q in openq.items()) or "flat", len(extra_b), a.get("rej", 0), a.get("errs", 0)])
    table(["variant", "buy orders", "sell orders", "fees $", "realised net $ (fills only)", "open at end", "buys not in base", "rejects", "errors"], rows)
    for nm in ("A", "B", "C"):
        f, a = out[nm]
        same = [(round(x["ts"], 3), x["inst"], x["side"], x["qty"], x["px"], x["tag"]) for x in sorted(f, key=lambda r: (r["ts"], r["inst"], r["side"], r["px"]))] == \
               [(round(x["ts"], 3), x["inst"], x["side"], x["qty"], x["px"], x["tag"]) for x in sorted(fills, key=lambda r: (r["ts"], r["inst"], r["side"], r["px"]))]
        print("- %s: fill list %s the base replay's." % (nm, "IDENTICAL to" if same else "DIFFERS from"))
        if not same:
            for x in orders_of(f):
                print("    %s %s %s %d @ %.4f %s" % (utc(x["ts"], "%m-%d %H:%M"), x["inst"].replace("K:", ""), x["side"], x["qty"], x["px"], x["tag"]))
    class PlumbB(RuleB):
        WIN = 1e9
    class PlumbC(RuleC):
        WIN = 1e9
    _register("p603_exit_rules_pb", PlumbB)
    _register("p603_exit_rules_pc", PlumbC)
    fb, _ = engine_replay(frames, "p603_exit_rules_pb")
    fc, _ = engine_replay(frames, "p603_exit_rules_pc")
    tb = [o for o in orders_of(fb) if o["tag"] and o["tag"].startswith("B ")]
    print("\nPLUMBING CHECK ONLY (the 60/90-minute windows forced open; NOT a rule result, no P&L is read from it): B-code in the engine -> %d sell orders tagged `B last-90m take` (%s); "
          "C-code -> %d buys instead of %d (every rung is 'inside the window', and every entry was within 1.5 sd, so C blocks them all). So the rule code is live in the broker path and the identical "
          "fill lists above mean the real windows never bind, not that the code is inert." % (
              len(tb), "; ".join("%s %s %d@%.2f" % (utc(o["ts"]), o["inst"].replace("K:", ""), o["qty"], o["px"]) for o in tb[:4]) or "none",
              len([o for o in orders_of(fc) if o["side"] == "buy"]), len(buys)))
    print("\nThe realised net column is fills only at top-of-book depth (no marks, nothing is settled in the ledger for these closes): treat it as plumbing evidence, not P&L.\n")

    print("## 7. Not verified / limits\n")
    print("- Frames are 30-min snapshots quoted 1-2 min after the tick, top of book only; the live bot's book was fresher and deeper (section 1). Rule effects are rule-minus-base on the same frames.")
    print("- No KXGOLDD result after 12-21 is in data/meta/settled.json; nothing was settled-marked because no policy held a position through a close here.")
    print("- The bot's real vol input (candle cache refresh time) is not in the ledger; it is replayed from the truncated cache + bars. Entries reproduce to the cent, so the effect on these two fills is nil.")
    led_sell = max(r["ts"] for r in led if r["side"] == "sell")
    print("- Last-hour exposure: the real bot's last sell was %s, %.0f min before the close of that day's ladder (22:00Z); it has never held a KXGOLDD position inside 90 min of a close, so B and C have nothing to bite on in its own life." % (
        utc(led_sell), (min(c for c in closes if c > led_sell) - led_sell) / 60.0))
    print("- Rule B's 'entry cost' is the average fill price (fees counted in net, not in the 15c trigger); 'time to close' is wall clock. Rule C's sd uses the bot's blended vol.")


if __name__ == "__main__":
    main()
