"""Offline replay of P3-02 (parent) and m1 on the ledger's recorded Henry Hub perp data (read-only).

Inputs: data/meta/perp_bars.json (30-min bars [ts, mid, ref, spread, open]) for the history the bot sees, and the
ledger's own 30-min snapshots data/snaps/*/*.json.gz for the quote at each slow tick (bid, ask, ref, open).
At each snapshot tick the bot's history is the recorded bars of EARLIER slots plus the current slot rebuilt from that
tick's own quote (what perptape.update would have stored at that moment): nothing after the tick is visible.
The strategy classes are the real files (no logic is re-implemented); fills are simulated simply (taker at the
displayed bid/ask, 12 bps fee per fill, funding via engine.perps.funding_instants/funding_rate), so this counts
signals, entries and round trips; the P&L that counts is from scripts/backtest.py (the real engine).

Run: python3 research/notes/p3_basis_mr_m1_replay_2026_12_22.py [--entry-only]
"""
import glob
import gzip
import importlib
import json
import math
import pathlib
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import perps as P                      # noqa: E402
from engine.model import Obj                       # noqa: E402

TKR = "KXHHGASFUTURE"
CFG = json.load(open(ROOT / "config" / "fund.json"))
PC = CFG["perps"]
TAKER = float(PC["fees"]["taker_bps"])
ENTRY_TS = 1797852777.6901033                      # P3-02's one live fill (data/fills), tick start


def utc(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d %H:%MZ")


class Ctx:
    def __init__(self, now, quote, bars, pos, mem):
        self.now, self.tick = now, 0
        self._q, self._bars, self._pos, self.memory = quote, bars, pos, mem
        self.ext = {}
        self.limits = Obj(size_mult=1.0)
        self.free_cash = 1e9
        self.orders = []

    def perp(self, t):
        return self._q

    def perp_pos(self, t):
        return self._pos

    def perp_hist(self, t, field="mid", res="tape", n=None, und=False):
        assert res == "bars"
        out = []
        for ts, mid, ref, sp, op in self._bars:
            v = {"mid": mid, "ref": ref, "basis": ((mid - ref) / ref) if (mid and ref) else None, "spread": sp}[field]
            if v is not None:
                out.append((ts, v))
        return out[-n:] if n else out

    def perp_cost_bps(self, t):
        b, a = self._q.bid, self._q.ask
        return 2.0 * TAKER + (a - b) / ((a + b) / 2.0) * 1e4

    def perp_order(self, t, qty, fair, limit=None, tag="", reduce_only=False):
        self.orders.append(("open", qty, fair, tag))

    def perp_close(self, t, tag="close"):
        if self._pos:
            self.orders.append(("close", -self._pos, None, tag))

    def log(self, m):
        pass


def load_snaps():
    out = []
    for p in sorted(glob.glob(str(ROOT / "data" / "snaps" / "*" / "*.json.gz"))):
        s = json.load(gzip.open(p, "rt"))
        q = (s.get("perps") or {}).get("P:" + TKR)
        if q:
            out.append((s["ts"], q))
    return out


def bars_at(all_bars, now, q, bar_s=1800.0):
    slot = int(now // bar_s) * bar_s
    rows = [r for r in all_bars if r[0] < slot]
    bid, ask = q.get("bid"), q.get("ask")
    mid = (bid + ask) / 2.0 if (bid and ask) else (q.get("mark") or q.get("last") or q.get("ref"))
    rows.append([slot, round(mid, 6), q.get("ref"), (ask - bid) if (bid and ask) else None, int(bool(q.get("open")))])
    return rows


def run(modname, clsname, params=None, label="", verbose=True):
    mod = importlib.import_module(modname)
    bot = getattr(mod, clsname)(params)
    all_bars = json.load(open(ROOT / "data" / "meta" / "perp_bars.json"))[TKR]
    snaps = load_snaps()
    pos, avg, mem, prev, t_open = 0.0, 0.0, {}, None, None
    trips, entries, log = [], [], []
    realised, fees, fund = 0.0, 0.0, 0.0
    funnel = {"ticks": 0, "open": 0, "entry_orders": 0, "exits": 0}
    for ts, q in snaps:
        q = Obj(q)
        funnel["ticks"] += 1
        if q.open:
            funnel["open"] += 1
        if prev is not None and pos:                         # funding for instants in (prev, now]
            n_inst = len(P.funding_instants(prev, ts, PC))
            if n_inst:
                px = q.mark or q.ref or q.last or avg
                amt = n_inst * pos * px * P.funding_rate(q, PC)
                realised -= amt
                fund += amt
        prev = ts
        ctx = Ctx(ts, q, bars_at(all_bars, ts, q), pos, mem)
        bot.on_tick(ctx)
        for kind, qty, fair, tag in ctx.orders:
            if kind == "open" and not pos:
                px = q.ask if qty > 0 else q.bid
                fee = abs(qty) * px * TAKER / 1e4
                pos, avg, t_open = qty, px, ts
                realised -= fee
                fees += fee
                funnel["entry_orders"] += 1
                entries.append((utc(ts), "long" if qty > 0 else "short", round(px, 4), tag))
            elif kind == "close" and pos:
                px = q.bid if pos > 0 else q.ask
                fee = abs(pos) * px * TAKER / 1e4
                gross = pos * (px - avg)
                realised += gross - fee
                fees += fee
                trips.append((utc(t_open), utc(ts), "long" if pos > 0 else "short", round(avg, 4), round(px, 4), tag,
                              round(gross - fee, 2)))
                funnel["exits"] += 1
                pos = 0.0
    if verbose:
        print(f"== {label or clsname}: {funnel}")
        for e in entries:
            print("   entry", e)
        for t in trips:
            print("   round trip", t)
        print(f"   open at end: {pos:+.2f}  realised(incl fees, funding) {realised:+.2f}  fees {fees:.2f}  funding paid {fund:+.2f}")
    return {"funnel": funnel, "entries": entries, "trips": trips, "open_pos": pos}


def entry_tick_report():
    """Replay the entry tick (the live P3-02 fill) with both files and print every gate input."""
    all_bars = json.load(open(ROOT / "data" / "meta" / "perp_bars.json"))[TKR]
    snaps = load_snaps()
    ts, q = min(snaps, key=lambda s: abs(s[0] - ENTRY_TS))
    q = Obj(q)
    bars = bars_at(all_bars, ts, q)
    ctx = Ctx(ts, q, bars, 0.0, {})
    print(f"entry tick {utc(ts)} (snapshot ts {ts:.1f}, fill ts {ENTRY_TS:.1f}); bid {q.bid} ask {q.ask} ref {q.ref} open {q.open}")
    mid = (q.bid + q.ask) / 2.0
    b_now = (mid - q.ref) / q.ref
    print(f"basis now {b_now * 1e4:.2f} bp; bars visible {len(bars)} (closed-flag in file: "
          f"{sum(1 for r in bars if not r[4])}); cost_bps {ctx.perp_cost_bps(TKR):.2f}")
    # parent
    par = importlib.import_module("strategies.p3_natgas.p3_hh_basis_mr").HHBasisMR()
    h = [v for _, v in ctx.perp_hist(TKR, "basis", res="bars", n=par.p.n)]
    from engine.sdk import mean, stdev
    c, sd = mean(h), stdev(h)
    z = (b_now - c) / sd
    dev = abs(b_now - c) * 1e4
    cost = ctx.perp_cost_bps(TKR)
    need = cost + max(par.p.fund_bps, 0.0) + par.p.margin_bps
    print(f"PARENT  n={len(h)} centre {c * 1e4:.2f} bp sd {sd * 1e4:.2f} bp z {z:.2f} dev {dev:.1f} bp | gate: cost {cost:.1f} + fund "
          f"{par.p.fund_bps:.1f} + margin {par.p.margin_bps:.1f} = {need:.1f} -> {'ENTER' if (abs(z) >= par.p.z_in and dev >= need) else 'no entry'}")
    # mutant
    m1 = importlib.import_module("strategies.p3_natgas.p3_hh_basis_mr_m1").HHBasisMRM1()
    hist, live2 = m1.open_basis(ctx, TKR)
    c, sd = mean(hist), stdev(hist)
    z = (b_now - c) / sd
    dev = abs(b_now - c) * 1e4
    side = -1 if z > 0 else 1
    fb = m1.funding_bps(ctx, q, b_now, side)
    n_inst = m1.funding_instants(ts, m1.p.max_hold_h)
    need = cost + fb + m1.p.margin_bps
    ok = abs(z) >= m1.p.z_in and live2 and dev >= need
    print(f"M1      open bars n={len(hist)} (min_bars {m1.p.min_bars}) centre {c * 1e4:.2f} bp sd {sd * 1e4:.2f} bp z {z:.2f} dev {dev:.1f} bp "
          f"last2_live {live2}")
    print(f"        gate: cost {cost:.1f} + funding {fb:.1f} ({n_inst} instants x {fb / max(n_inst, 1):.1f} bp, side {'short' if side < 0 else 'long'}) "
          f"+ margin {m1.p.margin_bps:.1f} = {need:.1f} -> {'ENTER' if ok else 'NO ENTRY'} "
          f"(z>=z_in: {abs(z) >= m1.p.z_in}; dev>=need: {dev >= need})")


def funnel_all_ticks():
    """Entry-gate funnel at every recorded tick (no position, diagnostics only): where does each variant of the
    estimate stop? bars all/open x funding flat 2 bp / engine rule. Counts ticks, not trades."""
    from engine.sdk import mean, stdev
    all_bars = json.load(open(ROOT / "data" / "meta" / "perp_bars.json"))[TKR]
    par = importlib.import_module("strategies.p3_natgas.p3_hh_basis_mr").HHBasisMR()
    m1 = importlib.import_module("strategies.p3_natgas.p3_hh_basis_mr_m1").HHBasisMRM1()
    cnt = {k: 0 for k in ("ticks", "open_book", "weekday_ok", "all_enough", "open_enough", "last2_live",
                          "z_all>=z_in", "z_open>=z_in", "pass_parent(all,flat2)", "pass_open_flat2", "pass_all_engine",
                          "pass_m1(open,engine)")}
    rows = []
    for ts, q in load_snaps():
        q = Obj(q)
        cnt["ticks"] += 1
        if not (q.open and q.bid and q.ask and q.ref):
            continue
        cnt["open_book"] += 1
        d = ts / 86400.0
        wd, hr = int(d + 3) % 7, (ts % 86400.0) / 3600.0
        if (wd == 4 and hr >= par.p.fri_flat) or wd >= 5 or (wd == 4 and hr >= par.p.fri_open_cut):
            continue
        cnt["weekday_ok"] += 1
        ctx = Ctx(ts, q, bars_at(all_bars, ts, q), 0.0, {})
        mid = (q.bid + q.ask) / 2.0
        b_now = (mid - q.ref) / q.ref
        cost = ctx.perp_cost_bps(TKR)
        h_all = [v for _, v in ctx.perp_hist(TKR, "basis", res="bars", n=par.p.n)]
        h_open, live2 = m1.open_basis(ctx, TKR)
        res = {}
        for name, h, need_n in (("all", h_all, par.p.min_bars), ("open", h_open, m1.p.min_bars)):
            if len(h) < need_n:
                res[name] = None
                continue
            c, sd = mean(h), stdev(h)
            res[name] = ((b_now - c) / sd if sd > 0 else 0.0, abs(b_now - c) * 1e4)
        if res["all"]:
            cnt["all_enough"] += 1
        if res["open"]:
            cnt["open_enough"] += 1
        if live2:
            cnt["last2_live"] += 1

        def passes(r, fund_bps, need_live=False):
            if not r or abs(r[0]) < par.p.z_in or (need_live and not live2):
                return False
            return r[1] >= cost + fund_bps + par.p.margin_bps
        if res["all"] and abs(res["all"][0]) >= par.p.z_in:
            cnt["z_all>=z_in"] += 1
        if res["open"] and abs(res["open"][0]) >= m1.p.z_in:
            cnt["z_open>=z_in"] += 1
        side_all = -1 if (res["all"] and res["all"][0] > 0) else 1
        side_open = -1 if (res["open"] and res["open"][0] > 0) else 1
        f_all = m1.funding_bps(ctx, q, b_now, side_all)
        f_open = m1.funding_bps(ctx, q, b_now, side_open)
        cnt["pass_parent(all,flat2)"] += passes(res["all"], par.p.fund_bps)
        cnt["pass_open_flat2"] += passes(res["open"], par.p.fund_bps)
        cnt["pass_all_engine"] += passes(res["all"], f_all)
        cnt["pass_m1(open,engine)"] += passes(res["open"], f_open, True)
        rows.append((utc(ts), round(b_now * 1e4, 1), None if not res["open"] else round(res["open"][0], 2),
                     None if not res["open"] else round(res["open"][1], 1), round(cost, 1), round(f_open, 1)))
    print("== gate funnel over every recorded tick (diagnostic, counts ticks not trades):")
    for k, v in cnt.items():
        print(f"   {k:28s} {v}")
    print("   open-bar ticks with z_open>=z_in: (utc, basis bp, z_open, dev bp, cost bp, engine funding bp over hold)")
    for r in rows:
        if r[2] is not None and abs(r[2]) >= m1.p.z_in:
            print("    ", r)


if __name__ == "__main__":
    entry_tick_report()
    funnel_all_ticks()
    if "--entry-only" not in sys.argv:
        run("strategies.p3_natgas.p3_hh_basis_mr", "HHBasisMR", label="parent (defaults)")
        run("strategies.p3_natgas.p3_hh_basis_mr_m1", "HHBasisMRM1", label="m1 (defaults)")
