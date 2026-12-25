"""PART 1. Replay the settled race KXWTIHIT-30DEC272359-73V81 through the live bot's own code, frame by frame.

For each recorded frame that holds the market: the quote (both sides), the perp state the bot sees, the bot's vol
(exactly its code path: ctx.perp_hist(pk,'ref','bars',n=336,und=True) cut at the frame time by PerpHistory(now=ts),
realized_vol, min_bars 48), S, T, the model() result and why it is None, the ungated race() value (what the formula
says if the perp-state/band/vol gates are bypassed), the entry-test edges net of the taker fee, and what the real
on_tick does (run on the real Context with only this market in ctx.markets). No look-ahead: PerpHistory cuts every
series at ts <= frame time. Read-only on data/.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import *   # noqa

P = TouchRace().p
bot = TouchRace()
hist = load_hist()
tape, bars, candles = hist
fr = [f for f in frames() if any(m["id"] == RACE for m in f["markets"])]
pk, shape, prior = TouchRace.MAP["KXWTIHIT"]
rows = []
for f in fr:
    ctx = make_ctx(f, only_ids={RACE}, hist=hist)
    m = ctx.get(RACE)
    q = ctx.perp(pk) or {}
    cs = q.get("cs") or 1.0
    b = ctx.perp_hist(pk, "ref", "bars", n=P.n_bars, und=True) or ctx.perp_hist(pk, "mid", "bars", n=P.n_bars, und=True)
    vol0 = realized_vol(b) if len(b) >= P.min_bars else None
    S = (q.get("ref") or ctx.perp_mid(pk) or 0.0) / cs
    T = (m.close - ctx.now) / YEAR_S if m.close else 0.0
    w = P.vol_w if T > 0.25 else 0.5 * P.vol_w
    volu = max(((1 - w) * vol0 + w * prior) * P.vol_mult, P.vol_floor) if vol0 else None
    A, Bb = TouchRace.parse_race(m.id)
    L, U = min(A, Bb), max(A, Bb)
    # why the bot refuses
    why = []
    if not q.get("open"):
        why.append("perp closed")
    if not vol0:
        why.append("vol None (%d bars < %d)" % (len(b), P.min_bars))
    inband = L * (1 + P.band_buf) < S < U * (1 - P.band_buf)
    if S >= U:
        why.append("S>=81 (beyond barrier)")
    elif not inband:
        why.append("S inside band_buf (>%.2f)" % (U * (1 - P.band_buf)))
    # model() as the bot calls it (needs S, vol0)
    r = bot.model(ctx, m, S, vol0) if vol0 else None
    # ungated race(): same vol recipe (vol floor if vol0 missing), no band / open / S>=U gate -> only defined for L<S<U
    vv = volu if volu else P.vol_floor * P.vol_mult
    ung = None
    if L < S < U and T > 0:
        vals = [bot.race(S, A, Bb, T, vv * (1 - P.vol_unc)), bot.race(S, A, Bb, T, vv), bot.race(S, A, Bb, T, vv * (1 + P.vol_unc))]
        ung = (min(vals), max(vals))
    # entry test (copied from on_tick) using the ungated bracket, to show the sign of the edge if the gates were off
    ey = en = None
    if ung and m.ya is not None and m.yb is not None and m.na is not None:
        cy = ctx.cost_per(m.id, m.ya)
        cn = ctx.cost_per(m.id, m.na)
        ey = ung[0] - cy if 0.03 <= m.ya <= 0.97 else None
        en = (1.0 - ung[1]) - cn if (0.03 <= m.na <= 0.97 and m.yb <= P.yes_cap) else None
    # what the REAL on_tick does on this frame
    bot2 = TouchRace()
    ctx2 = make_ctx(f, only_ids={RACE}, hist=hist)
    bot2.on_tick(ctx2)
    # edges exactly as on_tick writes them, but computed whenever the ungated bracket exists, whatever the book gate says
    eyr = enr = None
    if ung and m.ya is not None:
        cy = ctx.cost_per(m.id, m.ya)
        eyr = ung[0] - cy
    if ung and m.na is not None:
        cn = ctx.cost_per(m.id, m.na)
        enr = (1.0 - ung[1]) - cn
    # hypothetical outcome of buying 1 lot taker at this frame (YES pays 0: payout settled.json)
    payout = jl(DATA / "meta" / "settled.json", {})[RACE][0]
    hyp_y = (payout - ctx.cost_per(m.id, m.ya)) if m.ya is not None else None
    hyp_n = ((1.0 - payout) - ctx.cost_per(m.id, m.na)) if m.na is not None else None
    hb = ctx.perp_hist(pk, "mid", "hourly", n=336, und=True)
    vol_h = realized_vol(hb) if len(hb) >= 100 else None
    # sensitivity: same ungated formula with the bot's recipe applied to the 14-day hourly-candle vol instead of the 30-min-bar vol
    ung_h = None
    if ung and vol_h:
        vh = max(((1 - w) * vol_h + w * prior) * P.vol_mult, P.vol_floor)
        ung_h = (bot.race(S, A, Bb, T, vh * (1 - P.vol_unc)), bot.race(S, A, Bb, T, vh * (1 + P.vol_unc)))
    rows.append(dict(ungated_hourlyvol=None if ung_h is None else [round(x, 4) for x in ung_h],t=f["ts"], tu=utc(f["ts"]), yb=m.yb, ya=m.ya, nb=m.nb, na=m.na, ybs=m.ybs, yas=m.yas, last=m.last,
                     oi=m.oi, v24=m.vol24, perp_open=q.get("open"), S=round(S, 3), nbars=len(b),
                     vol0=None if vol0 is None else round(vol0, 4), vol_used=None if volu is None else round(volu, 4),
                     T_y=round(T, 4), model=None if r is None else [round(x, 4) for x in r],
                     ungated=None if ung is None else [round(x, 4) for x in ung],
                     edge_Y_ungated=None if ey is None else round(ey, 4), edge_N_ungated=None if en is None else round(en, 4),
                     edge_Y_raw=None if eyr is None else round(eyr, 4), edge_N_raw=None if enr is None else round(enr, 4),
                     hyp_pnl_Y=None if hyp_y is None else round(hyp_y, 4), hyp_pnl_N=None if hyp_n is None else round(hyp_n, 4),
                     vol_hourly14=None if vol_h is None else round(vol_h, 4),
                     why_none="; ".join(why), orders=[(o["side"], o["inst"], o["qty"]) for o in ctx2.orders],
                     inband=inband))
json.dump(rows, open(os.path.join(HERE, "replay_race_rows.json"), "w"), indent=0)
print("frames holding the race: %d (%s .. %s)" % (len(rows), rows[0]["tu"], rows[-1]["tu"]))
print("bot params:", dict(P))
print("model() returned a value on %d frames; real on_tick placed %d orders" % (sum(1 for r in rows if r["model"]), sum(len(r["orders"]) for r in rows)))
print()
print("%-12s %5s %5s %5s %5s %4s %7s %5s %6s %6s  %-18s %-17s %-14s %s" % ("frame", "yb", "ya", "nb", "na", "open", "S", "nbars", "vol0", "volU", "model()", "ungated race()", "edgeY/edgeN", "why model() is None"))
f2 = lambda x: "-" if x is None else ("%.2f" % x)
for r in rows:
    print("%-12s %5s %5s %5s %5s %4s %7.2f %5d %6s %6s  %-18s %-17s %-14s %s" % (
        r["tu"], f2(r["yb"]), f2(r["ya"]), f2(r["nb"]), f2(r["na"]), r["perp_open"], r["S"], r["nbars"],
        "-" if r["vol0"] is None else "%.3f" % r["vol0"], "-" if r["vol_used"] is None else "%.3f" % r["vol_used"],
        r["model"], r["ungated"], "%s/%s" % (f2(r["edge_Y_ungated"]), f2(r["edge_N_ungated"])), r["why_none"]))

print()
print("Frames where the ungated formula exists (L < S < U): %d" % sum(1 for r in rows if r["ungated"]))
print("%-12s %7s %6s %6s %6s %12s %10s %10s" % ("frame", "S", "ya", "volU", "volH14", "ungated", "edgeY_raw", "edgeN_raw"))
for r in rows:
    if r["ungated"]:
        print("%-12s %7.2f %6s %6s %6s %12s %10s %10s" % (r["tu"], r["S"], f2(r["ya"]), r["vol_used"], r["vol_hourly14"], r["ungated"][0], f2(r["edge_Y_raw"]), f2(r["edge_N_raw"])))
ry = [r["edge_Y_raw"] for r in rows if r["edge_Y_raw"] is not None]
print("max raw YES edge net of taker fee on any frame: %s (bot needs >= %.3f)" % (max(ry) if ry else None, P.min_edge))
print("frames with a NO ask (na not None): %d ; with na <= 0.97 (bot's NO cost gate): %d" % (sum(1 for r in rows if r["na"] is not None), sum(1 for r in rows if r["na"] is not None and r["na"] <= 0.97)))
print("frames with no YES bid (bot's on_tick skips: m.yb is None): %d of %d" % (sum(1 for r in rows if r["yb"] is None), len(rows)))
hy = [r["hyp_pnl_Y"] for r in rows if r["hyp_pnl_Y"] is not None]
hn = [r["hyp_pnl_N"] for r in rows if r["hyp_pnl_N"] is not None]
print("Hypothetical 1-lot taker YES at ya, settled payout 0.0: P&L per lot min %.4f max %.4f (all %d frames with a YES ask)" % (min(hy), max(hy), len(hy)))
print("Hypothetical 1-lot taker NO at na (only where a NO ask existed, %d frames), payout of NO = 1: P&L per lot min %.4f max %.4f" % (len(hn), min(hn), max(hn)))

dd = [max(abs(r["ungated_hourlyvol"][0] - r["ungated"][0]), abs(r["ungated_hourlyvol"][1] - r["ungated"][1])) for r in rows if r["ungated"] and r["ungated_hourlyvol"]]
print("sensitivity: max |P(YES) with hourly-candle 14d vol - P(YES) with the bot's bar vol| over the %d frames where the formula exists: %.4f" % (len(dd), max(dd)))
