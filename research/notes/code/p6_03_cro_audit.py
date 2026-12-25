#!/usr/bin/env python3
"""P6 quant: the CRO's audit of bot P6-03 (strategies/p6_metals/p6_gold_ladder_fair_m1.py, KXGOLDD gold ladder vs the gold perp)
before a PM keeps a positive-P&L bot (LESSONS P1-02 rule): (1) P&L by underlying-day event, (2) every entry re-scored against the
ladder's own leave-one-out (LOO) fit, (3) entry price/time table, (4) engine replays with px band 0.10-0.90 and with min_hours 1.0,
(5) how many independent closes the claimed edge would need.

READ-ONLY. Reads data/fills/*.jsonl (P6-03 rows), data/accounts/P6-03.json (reconciliation only), data/meta/settled.json,
data/snaps/*/*.json.gz, data/cache/perp_candles.json, data/meta/perp_bars.json, config/fund.json, fund/pods.json. Writes nothing in
the repo (the engine replay runs in a temporary directory that is deleted); prints markdown to stdout. Never calls Kalshi.
Reuses, unchanged: research/notes/code/p6_gold_settlement_basis.py (closure clock, rung filter F1, fit_level, fit_joint, p_above)
and research/notes/code/p6_p603_exit_rules.py (engine replay of the real bot, fair recorder, frame loader).

Rerun (repo root; numpy + scipy + the repo's own engine; about 1 minute; deterministic on a fixed ledger):
    python3 -I research/notes/code/p6_03_cro_audit.py > research/notes/code/p6_03_cro_audit.out.txt

EXTERNAL inputs (not in the ledger; printed with provenance wherever used): the settled `result` of two rungs the ledger does not hold,
read from the public Kalshi get_market tool (status finalized) at 2026-12-25T02:52:47Z:
    KXGOLDD-26DEC2217-T3600 = NO (0), KXGOLDD-26DEC2317-T3609 = YES (1).
If data/meta/settled.json later holds a market, the ledger value is used and a mismatch is printed. No outcome is used to choose
anything: outcomes only score the entries after the fact.

Definitions (fixed before looking at results):
  * Event P&L = cash flow of the P6-03 fill rows of one underlying-day event (buys + fee out; sells - fee and settlement payout in).
  * Entry = a buy order (rows with one ts/inst/side grouped). stated edge = the bot's logged `edge` = its YES fair (p0) for side Y /
    1 - p0 for side N minus the ask, BEFORE fee (reproduced from the logged fair). Bot's own margin test = band-worst fair (vol +-30%)
    minus (ask + 100-lot fee/100) >= 0.05 (reproduced from the replay's recorder).
  * LOO fit (primary) = gb.fit_joint (free level AND vol, zero-drift lognormal, trading-hour clock) on the OTHER two-sided rungs of the
    SAME snapshot (frame at/before the fill, filter F1: spread <= 5c, mid in [0.03, 0.97]) of the same close; needs >= 3 rungs.
    Secondary (flagged) = level-only fit at the bot's own vol on the other two-sided rungs with mid in [0.02, 0.98] (filter F2).
  * LOO edge columns, cents per contract, for the side bought:  E_mid = LOO fair - mid of the side; E_ask = LOO fair - fill price
    (the P1-02 convention, 'before fees'); E_fee = E_ask - fee/ct (the lot's actual fee); E_hs = E_fee - half-spread (the CRO rule's
    'fees + half-spread' form, which counts the half-spread a second time because the ask already sits half a spread above the mid;
    E_mid <= fee + half-spread is the same test as E_fee <= 0).
  * sd in the entry table = vol * spot * sqrt(h / 8766) with h in TRADING hours (weekend closure Fri 22:00 - Sun 23:00 UTC removed),
    vol = the bot's own blended vol at the tick (from the replay's fair recorder), spot = the perp ref. The fits use the helper's 8760.
"""
import glob
import json
import math
import sys
import importlib.util
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


gb = _load("p6_gold_settlement_basis", "research/notes/code/p6_gold_settlement_basis.py")
xr = _load("p6_p603_exit_rules", "research/notes/code/p6_p603_exit_rules.py")
from scipy.optimize import brentq  # noqa: E402
from scipy.stats import norm  # noqa: E402

BOT = "P6-03"
YEAR_H = 8766.0
EXTERNAL_RESULTS = {  # market id -> (result, provenance)
    "K:KXGOLDD-26DEC2217-T3600": (0.0, "EXTERNAL public get_market, status finalized, result no, fetched 2026-12-25T02:52:47Z"),
    "K:KXGOLDD-26DEC2317-T3609": (1.0, "EXTERNAL public get_market, status finalized, result yes, fetched 2026-12-25T02:52:47Z"),
}
utc, f1, table = gb.utc, gb.f1, gb.table


def c(x, n=2):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else ("%+." + str(n) + "f") % (x * 100.0)


def kfee(px, qty):
    return math.ceil(0.07 * qty * px * (1 - px) * 100 - 1e-9) / 100.0


def frame_at_or_before(frames, ts):
    best = None
    for fr in frames:
        if fr["ts"] <= ts + 1e-6:
            best = fr
        else:
            break
    return best


def mkt(frame, mid):
    return next((m for m in frame["markets"] if m["id"] == mid), None)


def split(inst):
    mid, side = inst.rsplit(":", 1)
    return mid, side, float(mid.rsplit("-T", 1)[1]), mid.rsplit("-T", 1)[0].replace("K:", "")


def side_fair(p_yes, side):
    return p_yes if side == "Y" else 1.0 - p_yes


def load_fills():
    rows = []
    for p in sorted(glob.glob(str(ROOT / "data/fills/*.jsonl"))):
        for line in open(p):
            if line.strip():
                r = json.loads(line)
                if r.get("bot") == BOT:
                    rows.append(r)
    rows.sort(key=lambda r: r["ts"])
    return rows


def results_of(settled):
    res, src = {}, {}
    for k, v in settled.items():
        if "KXGOLDD-" in k:
            res[k], src[k] = float(v[0]), "ledger data/meta/settled.json"
    for k, (v, prov) in EXTERNAL_RESULTS.items():
        if k in res:
            print("NOTE: ledger holds %s = %g; external value %g %s (ledger kept)." % (k, res[k], v, "AGREES" if res[k] == v else "DISAGREES"))
        else:
            res[k], src[k] = v, prov
    return res, src


def loo_fit(fr, mid_id, K, close, ref, h, vol):
    """primary: free level and vol on the other F1 rungs (>= 3); secondary: level-only at the bot's vol on F2 rungs excl. the traded one."""
    rg = [x for x in gb.rungs_of(fr, close, "F1") if x[0] != K]
    out = dict(n=len(rg), L=None, v=None, rmse=None, n2=0, L2=None, rmse2=None)
    if len(rg) >= 3:
        L, v, rm = gb.fit_joint(rg, h, ref)
        out.update(L=L, v=v, rmse=rm)
    rg2 = [x for x in gb.rungs_of(fr, close, "F2") if x[0] != K]
    out["n2"] = len(rg2)
    out.update(LJ2=None, vJ2=None, rmJ2=None)
    if len(rg2) >= 3:
        out["LJ2"], out["vJ2"], out["rmJ2"] = gb.fit_joint(rg2, h, ref)
    if len(rg2) >= 1:
        L2, rm2 = gb.fit_level(rg2, h, vol, ref)
        out.update(L2=L2, rmse2=rm2)
    return out


def main():
    frames, settled = xr.load_frames()
    fills = load_fills()
    acct = json.load(open(ROOT / ("data/accounts/%s.json" % BOT)))
    res, src = results_of(settled)
    P = xr.GoldLadderFair.PARAMS
    assert (P["edge_min"], P["px_lo"], P["px_hi"], P["min_hours"]) == (0.05, 0.04, 0.96, 0.75), "bot PARAMS changed: update this audit"

    # ---- base engine replay (records the bot's own fairs, vol and spot per tick and rung)
    xr._register("p603_cro_audit_bot", xr.Traced)
    xr.CALL["rec"] = True
    base_fills, _ = xr.engine_replay(frames, "p603_cro_audit_bot")
    base_buys = [o for o in xr.orders_of(base_fills) if o["side"] == "buy"]
    xr.CALL["rec"] = False

    print("# p6_03_cro_audit output (every number below is printed by this script)\n")
    print("## 0. Inputs\n")
    print("- %d recorded 30-min frames %s to %s UTC. %d P6-03 fill rows (%s to %s), account `n_fills` %s, `real` %s, `fees` %s. Bot PARAMS asserted: edge_min 0.05, px 0.04..0.96, min_hours 0.75." % (
        len(frames), utc(frames[0]["ts"], "%m-%d %H:%M"), utc(frames[-1]["ts"], "%m-%d %H:%M"), len(fills), utc(fills[0]["ts"], "%m-%d %H:%M"),
        utc(fills[-1]["ts"], "%m-%d %H:%M"), acct.get("n_fills"), f1(acct.get("real")), f1(acct.get("fees"))))
    print("- KXGOLDD results used (the ledger's `settled.json` holds only the 12-21 pair and the 12-24 T3624; every other one below is EXTERNAL):")
    for k in sorted(res):
        if k.startswith("K:KXGOLDD-26DEC2217-T3600") or k.startswith("K:KXGOLDD-26DEC2317-T3609") or k.startswith("K:KXGOLDD-26DEC2413"):
            print("  - %s = %g  [%s]" % (k.replace("K:", ""), res[k], src[k]))
    print()

    # ------------------------------------------------------------------ 1. P&L by event
    print("## 1. Net P&L by underlying-day event (each KXGOLDD close), net of fees, from the fill rows\n")
    events = {}
    for r in fills:
        mid, side, K, ev = split(r["inst"])
        e = events.setdefault(ev, dict(buy=0.0, sell=0.0, settle=0.0, fee=0.0, nbuy=0, nsell=0, rows=0, close_ts=None, lots_in=0, first=r["ts"], last=r["ts"]))
        e["rows"] += 1
        e["fee"] += r["fee"]
        e["last"] = r["ts"]
        if r["side"] == "buy":
            e["buy"] += r["qty"] * r["px"]
            e["nbuy"] += 1
            e["lots_in"] += r["qty"]
        elif r["side"] == "sell":
            e["sell"] += r["qty"] * r["px"]
            e["nsell"] += 1
        else:
            e["settle"] += r["qty"] * r["px"]
    tot = 0.0
    rows = []
    nets = {}
    for ev, e in sorted(events.items()):
        net = e["sell"] + e["settle"] - e["buy"] - e["fee"]
        nets[ev] = net
        tot += net
        rows.append([ev, "%d buy / %d sell rows, %d lots in" % (e["nbuy"], e["nsell"], e["lots_in"]), f1(e["buy"]), f1(e["sell"]), f1(e["settle"]), f1(e["fee"]), f1(net)])
    table(["event", "rows", "buys $", "sells $", "settle payout $", "fees $", "net $"], rows)
    fees_all = sum(r["fee"] for r in fills)
    print("Sum of events: net **%s**, fees %s; account `real` %s, `fees` %s (reconcile: net diff %s, fee diff %s). KXGOLDD closes in the record with no P6-03 fill: 12-21 22:00Z." % (
        f1(tot), f1(fees_all), f1(acct["real"]), f1(acct["fees"]), f1(tot - acct["real"], 4), f1(fees_all - acct["fees"], 4)))
    best_ev = max(nets, key=lambda k: nets[k])
    share = nets[best_ev] / tot
    rest = tot - nets[best_ev]
    print("\n**Best event: %s, %s net = %.1f%% of the bot's net P&L %s.** The other %d events sum to %s. By event: %s." % (
        best_ev, f1(nets[best_ev]), share * 100.0, f1(tot), len(nets) - 1, f1(rest), "; ".join("%s %s" % (k, f1(v)) for k, v in sorted(nets.items()))))
    print("CRO test 1 (best event > 50%% of net P&L): **%s** (%.1f%%).\n" % ("FIRES" if share > 0.5 else "does not fire", share * 100.0))

    # ------------------------------------------------------------------ entries
    ords = xr.orders_of(fills)
    entries = [o for o in ords if o["side"] == "buy"]
    ent = []
    for o in entries:
        mid, side, K, ev = split(o["inst"])
        fr = frame_at_or_before(frames, o["ts"])
        m = mkt(fr, mid)
        close = m["close"]
        pf = gb.perp_of(fr)
        ref, pmid = pf["ref"], pf["mid"]
        h = gb.trading_hours_between(fr["ts"], close)
        rec = xr.p0_of(fr["ts"], mid)
        p0, p_lo, p_hi, vol, spot = rec
        fill = next(r for r in fills if r["ts"] == o["ts"] and r["inst"] == o["inst"] and r["side"] == "buy")
        # the replay's recorded fair equals the logged one
        assert abs(p0 - fill["fair"]) < 6e-5, (p0, fill["fair"])
        assert abs(spot - ref) < 1e-6
        px = o["notional"] / o["qty"]
        qb, qa = (m.get("nb"), m.get("na")) if side == "N" else (m.get("yb"), m.get("ya"))
        hs = (qa - qb) / 2.0
        fee_ct = o["fee"] / o["qty"]
        fee100 = xr.fee_100(px)
        band_fair = (1.0 - p_hi) if side == "N" else p_lo
        loo = loo_fit(fr, mid, K, close, ref, h, vol)
        ent.append(dict(o=o, mid=mid, side=side, K=K, ev=ev, fr=fr, m=m, close=close, ref=ref, pmid=pmid, h=h, wall=(close - fr["ts"]) / 3600.0, p0=p0, vol=vol, px=px, qa=qa, qb=qb, hs=hs,
                        fee_ct=fee_ct, logged=fill["edge"], band_edge=band_fair - (px + fee100), loo=loo, qty=o["qty"], fair_side=side_fair(p0, side)))
    # settled outcome, P&L by position
    for e in ent:
        r = res.get("K:" + e["mid"].replace("K:", "")) if ("K:" + e["mid"].replace("K:", "")) in res else res.get(e["mid"])
        e["result"] = r
        e["result_src"] = src.get("K:" + e["mid"].replace("K:", ""), src.get(e["mid"], "-"))
        sells = [r_ for r_ in fills if r_["inst"] == e["o"]["inst"] and r_["side"] == "sell"]
        settle = [r_ for r_ in fills if r_["inst"] == e["o"]["inst"] and r_["side"] == "settle"]
        e["pnl"] = sum(r_["qty"] * r_["px"] - r_["fee"] for r_ in sells) + sum(r_["qty"] * r_["px"] for r_ in settle) - e["o"]["notional"] - e["o"]["fee"]
        e["exit_txt"] = "sold %d @ %.4f" % (sum(r_["qty"] for r_ in sells), sum(r_["qty"] * r_["px"] for r_ in sells) / sum(r_["qty"] for r_ in sells)) if sells else "held to settlement"
        pay = None if r is None else (r if e["side"] == "Y" else 1.0 - r)
        e["pay"] = pay
        e["hold_pnl"] = None if pay is None else pay * e["qty"] - e["o"]["notional"] - e["o"]["fee"]

    # ------------------------------------------------------------------ 2. LOO
    print("## 2. Stated edge re-scored against the ladder's own leave-one-out fit (same snapshot, same frame as the fill)\n")
    print("Frame = the recorded snapshot at/before the fill (all three fills carry the frame's own ts). LOO = free level and vol fitted on the OTHER two-sided rungs of the same close "
          "(filter F1, >= 3 needed); then the traded rung is priced at the fitted level and vol. Cents per contract, side bought. `E_mid` = LOO fair - mid of the side; "
          "`E_ask` = LOO fair - fill price (before fees); `E_fee` = E_ask - fee/ct; `E_hs` = E_fee - half-spread (the CRO rule's form; counts the half-spread twice, see header).\n")
    rows = []
    for i, e in enumerate(ent, 1):
        L = e["loo"]
        if L["L"] is not None:
            py = gb.p_above(L["L"], e["K"], e["h"], L["v"])
            e["loo_fair"] = side_fair(py, e["side"])
        else:
            e["loo_fair"] = None
        e["E_mid"] = None if e["loo_fair"] is None else e["loo_fair"] - (e["qa"] + e["qb"]) / 2.0
        e["E_ask"] = None if e["loo_fair"] is None else e["loo_fair"] - e["px"]
        e["E_fee"] = None if e["E_ask"] is None else e["E_ask"] - e["fee_ct"]
        e["E_hs"] = None if e["E_fee"] is None else e["E_fee"] - e["hs"]
        if L["L2"] is not None:
            e["loo2_fair"] = side_fair(gb.p_above(L["L2"], e["K"], e["h"], e["vol"]), e["side"])
        else:
            e["loo2_fair"] = None
        e["E2_ask"] = None if e["loo2_fair"] is None else e["loo2_fair"] - e["px"]
        e["E2_fee"] = None if e["E2_ask"] is None else e["E2_ask"] - e["fee_ct"]
        if L["LJ2"] is not None:
            e["loo3_fair"] = side_fair(gb.p_above(L["LJ2"], e["K"], e["h"], L["vJ2"]), e["side"])
            e["E3_ask"] = e["loo3_fair"] - e["px"]
            e["E3_fee"] = e["E3_ask"] - e["fee_ct"]
        else:
            e["loo3_fair"] = e["E3_ask"] = e["E3_fee"] = None
        rows.append([i, utc(e["o"]["ts"], "%m-%d %H:%M"), "%s:%s" % (e["mid"].replace("K:", "").replace("KXGOLDD-", ""), e["side"]), e["qty"], "%.4f" % e["px"], c(e["logged"]), c(e["logged"] - e["fee_ct"]), c(e["band_edge"]),
                     L["n"], "n/a" if L["L"] is None else "%s (ref %+.2f)" % (f1(L["L"]), L["L"] - e["ref"]), "n/a" if L["v"] is None else "%.3f" % L["v"], "n/a" if L["rmse"] is None else "%.2f" % (L["rmse"] * 100),
                     "n/a" if e["loo_fair"] is None else "%.4f" % e["loo_fair"], c(e["E_mid"]), c(e["E_ask"]), c(e["E_fee"]), c(e["hs"]), c(e["E_hs"])])
    table(["#", "fill", "rung:side", "qty", "px", "stated c (before fee)", "stated after fee c", "bot margin test c (band, 100-lot fee)", "LOO rungs", "LOO level $", "LOO vol", "LOO rmse c",
           "LOO fair(side)", "E_mid c", "E_ask c (before fees)", "E_fee c (after fee)", "half-spread c", "E_hs c (after fee and half-spread)"], rows)
    print("The bot-margin test column = band-worst fair (vol +-30 percent) - (ask + 100-lot fee/100), the quantity the bot compares with edge_min 0.05; it reproduces each fill's pass (>= +5.00c).\n")
    print("Secondary, flagged (the primary joint fit needs >= 3 other F1 rungs and exists only for entry 1): the other two-sided rungs with mid in [0.02, 0.98] (filter F2, a wider set that keeps the 0.02-0.03 and 0.97-0.98 rungs). "
          "`level-only` = level fitted at the bot's own vol (1 free parameter, usable from 1 rung); `joint` = free level and vol (needs >= 3 rungs):\n")
    rows = []
    for i, e in enumerate(ent, 1):
        L = e["loo"]
        rows.append([i, "%s:%s" % (e["mid"].replace("K:", "").replace("KXGOLDD-", ""), e["side"]), "%.3f" % e["vol"], L["n2"], "n/a" if L["L2"] is None else "%s (ref %+.2f)" % (f1(L["L2"]), L["L2"] - e["ref"]),
                     "n/a" if L["rmse2"] is None else "%.2f" % (L["rmse2"] * 100), "n/a" if e["loo2_fair"] is None else "%.4f" % e["loo2_fair"], c(e["E2_ask"]), c(e["E2_fee"]), c(e["E2_fee"] - e["hs"] if e["E2_fee"] is not None else None),
                     "n/a" if L["LJ2"] is None else "%s (ref %+.2f), vol %.3f, rmse %.2fc" % (f1(L["LJ2"]), L["LJ2"] - e["ref"], L["vJ2"], L["rmJ2"] * 100), c(e["E3_ask"]), c(e["E3_fee"])])
    table(["#", "rung:side", "bot vol", "F2 rungs", "level-only: LOO level $", "rmse c", "LOO fair(side)", "E_ask c", "E_fee c", "E_hs c", "joint F2: level, vol", "joint E_ask c", "joint E_fee c"], rows)
    fitted = [e for e in ent if e["E_ask"] is not None]
    nm5_before = sum(1 for e in fitted if e["E_ask"] >= 0.05 - 1e-12)
    nm5_after = sum(1 for e in fitted if e["E_fee"] >= 0.05 - 1e-12)
    nm5_2 = sum(1 for e in ent if e["E2_fee"] is not None and e["E2_fee"] >= 0.05 - 1e-12)
    nm5_3 = sum(1 for e in ent if e["E3_fee"] is not None and e["E3_fee"] >= 0.05 - 1e-12)
    print("**Entries with a primary LOO fit (joint level and vol, F1, >= 3 other rungs): %d of %d** (other F1 rungs per entry: %s; the 12-23 and 12-24 frames had too few two-sided rungs). Entries with LOO edge at or above the bot's own 5c margin: "
          "**primary %d of %d before fees (E_ask), %d of %d after the fee (E_fee)**; secondary level-only %d of %d after the fee; secondary joint F2 %d of %d after the fee." % (
              len(fitted), len(ent), ", ".join(str(e["loo"]["n"]) for e in ent), nm5_before, len(fitted), nm5_after, len(fitted), nm5_2, sum(1 for e in ent if e["E2_fee"] is not None),
              nm5_3, sum(1 for e in ent if e["E3_fee"] is not None)))
    lots = sum(e["qty"] for e in fitted)
    w = lambda k: sum(e[k] * e["qty"] for e in fitted) / lots
    print("Lot-weighted over the fitted entries (%d lots of %d): stated %s, E_mid %s, E_ask %s, E_fee %s, half-spread %s, E_hs %s c/ct. Unweighted mean: stated %s, E_ask %s, E_fee %s." % (
        lots, sum(e["qty"] for e in ent), c(sum(e["logged"] * e["qty"] for e in fitted) / lots), c(w("E_mid")), c(w("E_ask")), c(w("E_fee")), c(w("hs")), c(w("E_hs")),
        c(sum(e["logged"] for e in fitted) / len(fitted)), c(sum(e["E_ask"] for e in fitted) / len(fitted)), c(sum(e["E_fee"] for e in fitted) / len(fitted))))
    # CRO test 2
    t2_each = [(e, e["E_ask"] <= e["fee_ct"] + e["hs"]) for e in fitted]
    t2_mid = [(e, e["E_mid"] <= e["fee_ct"] + e["hs"]) for e in fitted]
    print("\nCRO test 2 (LOO edge <= fees + half-spread), per fitted entry: E_ask <= fee + half-spread: %s; E_mid <= fee + half-spread (equivalent to E_fee <= 0): %s. Lot-weighted: E_ask %s vs fee + half-spread %s -> **%s**." % (
        "; ".join("#%d %s" % (ent.index(e) + 1, "FIRES" if t else "no") for e, t in t2_each), "; ".join("#%d %s" % (ent.index(e) + 1, "FIRES" if t else "no") for e, t in t2_mid),
        c(w("E_ask")), c(sum((e["fee_ct"] + e["hs"]) * e["qty"] for e in fitted) / lots), "FIRES" if w("E_ask") <= sum((e["fee_ct"] + e["hs"]) * e["qty"] for e in fitted) / lots else "does not fire"))
    sec = [e for e in ent if e["E2_fee"] is not None]
    print("Secondary level-only rows (flagged, thin ladders: rmse %.1f to %.1f c, %d to %d rungs): E_fee %s; lot-weighted over the two entries with real size (#1, #2): %s c/ct, i.e. <= 0 after the fee on both. "
          "The 1-lot 12-24 entry is the only one with a positive secondary edge (%s after the fee, from 2 rungs: T3634 and a 0.02 rung), and the rung it said was cheap (NO at 0.04) lost; one lot and one outcome are not a measurement.\n" % (
              min(e["loo"]["rmse2"] for e in sec) * 100, max(e["loo"]["rmse2"] for e in sec) * 100, min(e["loo"]["n2"] for e in sec), max(e["loo"]["n2"] for e in sec),
              "; ".join("#%d %s" % (ent.index(e) + 1, c(e["E2_fee"])) for e in sec), c((ent[0]["E2_fee"] * ent[0]["qty"] + ent[1]["E2_fee"] * ent[1]["qty"]) / (ent[0]["qty"] + ent[1]["qty"])), c(ent[2]["E2_fee"])))

    # ------------------------------------------------------------------ 3. entry table
    print("## 3. Entry price/time table (every logged entry)\n")
    print("`ask` = the frame ask of the side bought (the fill price in all three, taker). hours = TRADING hours to close (wall clock in brackets). dist = ref - strike in dollars, and in sd = vol * spot * sqrt(h / 8766) "
          "(spot = perp ref, vol = the bot's blended vol at the tick). Flags: ask <= 0.10 or >= 0.90; inside the last 60 minutes of WALL clock. Outcome: result of the rung and whether the side bought won; "
          "`P&L` = the entry's round trip from the ledger, net of fees; `hold P&L` = what holding the same lot to the settlement would have paid net of the entry fee (counterfactual, uses the outcome).\n")
    rows = []
    flagged = []
    for i, e in enumerate(ent, 1):
        sd = e["vol"] * e["ref"] * math.sqrt(e["h"] / YEAR_H)
        e["sd"] = sd
        dist = e["ref"] - e["K"]
        extreme = e["qa"] <= 0.10 + 1e-12 or e["qa"] >= 0.90 - 1e-12
        last60 = (e["close"] - e["o"]["ts"]) < 3600.0
        e["extreme"], e["last60"] = extreme, last60
        won = None if e["pay"] is None else e["pay"] > 0.5
        rows.append([i, utc(e["o"]["ts"], "%m-%d %H:%M:%S"), e["mid"].replace("K:", ""), e["side"], e["qty"], "%.2f" % e["qa"], "%.3f (%.1f min)" % (e["h"], e["wall"] * 60.0) if False else "%.3f h (%.1f min wall)" % (e["h"], e["wall"] * 60.0),
                     "%+.2f" % dist, "%.2f" % sd, "%+.2f" % (dist / sd), c(e["logged"]), "%s %s" % ("YES" if e["result"] == 1.0 else "NO", "(won)" if won else "(lost)") if e["result"] is not None else "n/a",
                     f1(e["pnl"]), "%s (%s)" % (f1(e["hold_pnl"]), e["exit_txt"]) if e["hold_pnl"] is not None else "n/a", "ask<=0.10/>=0.90" if extreme else "-", "last 60 min" if last60 else "-"])
        if extreme or last60:
            flagged.append(i)
    table(["#", "fill ts", "rung", "side", "qty", "ask", "to close", "ref - K $", "sd $", "ref - K in sd", "stated edge c", "settled result (side bought)", "P&L $ (ledger, net)", "hold-to-settle P&L $ (exit)", "price flag", "time flag"], rows)
    print("Settlement source per rung: %s.\n" % "; ".join("#%d %s [%s]" % (i, e["mid"].replace("K:", ""), e["result_src"]) for i, e in enumerate(ent, 1)))
    print("Flagged entries (ask <= 0.10 or >= 0.90, or inside the last 60 minutes): %s; their ledger P&L %s of %s total; unflagged %s." % (
        ", ".join("#%d" % i for i in flagged) or "none", f1(sum(ent[i - 1]["pnl"] for i in flagged)), f1(tot), f1(sum(e["pnl"] for i, e in enumerate(ent, 1) if i not in flagged))))
    print("Distance check: entries 1 and 2 were struck %.2f and %.2f sd from the ref (inside 1 sd, near-the-money coin flips); entry 3 bought NO with the ref $%.2f (%.2f sd) ABOVE the strike, %.1f minutes (wall) from the close, and the rung settled %s. "
          "Hold-to-settle counterfactual (uses the outcomes, two of them EXTERNAL; not a recommendation): %s = %s against the realised %s; the best event would be %.1f%% of it. The bot's early exits are where its realised P&L came from." % (
              abs(ent[0]["ref"] - ent[0]["K"]) / ent[0]["sd"], abs(ent[1]["ref"] - ent[1]["K"]) / ent[1]["sd"], ent[2]["ref"] - ent[2]["K"], (ent[2]["ref"] - ent[2]["K"]) / ent[2]["sd"], ent[2]["wall"] * 60.0, "YES" if ent[2]["result"] == 1.0 else "NO",
              " + ".join(f1(e["hold_pnl"]) for e in ent), f1(sum(e["hold_pnl"] for e in ent)), f1(tot), 100.0 * max(e["hold_pnl"] for e in ent) / sum(e["hold_pnl"] for e in ent)))
    print()

    # ------------------------------------------------------------------ 4. replays
    print("## 4. The real bot through engine.runner, one change of parameters at a time\n")
    print("Method as research/notes/code/p6_p603_exit_rules.py section 1: the seated bot's own file, the engine's own tick, broker, fees and risk gate, over all %d recorded frames, with the candle cache and bars cut at each tick. "
          "The base replay reproduces the real entries: %s. The replay-only buy (12-22 14:42 YES T3600) is a frame-quote artefact (the ledger shows no such buy). "
          "Exits are not reproduced by the frame (top of book, quoted after the tick), so money below is the LEDGER's P&L of the real entries that a variant removes; the replay's own dollars are printed as plumbing only.\n" % (
              len(frames), "%d of %d ledger entries identical (inst, ts, qty, px, fee)" % (
                  sum(1 for e in ent if any(b["inst"] == e["o"]["inst"] and abs(b["ts"] - e["o"]["ts"]) < 1.0 and b["qty"] == e["qty"] and abs(b["px"] - e["px"]) < 1e-9 and abs(b["fee"] - e["o"]["fee"]) < 0.005 for b in base_buys)), len(ent))))

    def key(o):
        return (round(o["ts"], 3), o["inst"])

    real_keys = {key(e["o"]): e for e in ent}
    variants = [("base", None), ("(a) px_lo 0.10, px_hi 0.90", {"px_lo": 0.10, "px_hi": 0.90}), ("(b) min_hours 1.0", {"min_hours": 1.0}),
                ("(c) (a) and (b) together", {"px_lo": 0.10, "px_hi": 0.90, "min_hours": 1.0})]
    out = {}
    for name, par in variants:
        if par is None:
            fl = base_fills
        else:
            fl, _ = xr.engine_replay(frames, "p603_cro_audit_bot", par)
        buys = [o for o in xr.orders_of(fl) if o["side"] == "buy"]
        sells = [o for o in xr.orders_of(fl) if o["side"] == "sell"]
        out[name] = dict(buys=buys, nsell=len(sells), fees=sum(r["fee"] for r in fl), fills=fl)
    bk = {key(o) for o in out["base"]["buys"]}
    rows = []
    summary = []
    for name, par in variants:
        v = out[name]
        vk = {key(o) for o in v["buys"]}
        removed = [k for k in bk if k not in vk]
        added = [k for k in vk if k not in bk]
        rem_real = [real_keys[k] for k in removed if k in real_keys]
        rem_other = [k for k in removed if k not in real_keys]
        rem_pnl = sum(e["pnl"] for e in rem_real)
        new_net = tot - rem_pnl
        # best event share after removal
        nets2 = dict(nets)
        for e in rem_real:
            nets2[e["ev"]] = nets2[e["ev"]] - e["pnl"]
        best2 = max(nets2, key=lambda k_: nets2[k_])
        summary.append((name, rem_real, rem_other, added, rem_pnl, new_net, best2, nets2[best2] / new_net if new_net else float("nan")))
        rows.append([name, len(v["buys"]), "; ".join("%s %s %d@%.2f" % (utc(o["ts"], "%m-%d %H:%M"), o["inst"].replace("K:KXGOLDD-", ""), o["qty"], o["px"]) for o in v["buys"]),
                     v["nsell"], f1(v["fees"])])
    table(["variant", "replay buy orders", "which (ts, inst, qty@px)", "sell orders", "replay fees $"], rows)
    rows = []
    for name, rem_real, rem_other, added, rem_pnl, new_net, best2, sh2 in summary:
        rows.append([name, "; ".join("#%d %s %s %d@%.2f (%.2f h, ledger P&L %s)" % (ent.index(e) + 1, e["mid"].replace("K:KXGOLDD-", ""), e["side"], e["qty"], e["px"], e["h"], f1(e["pnl"])) for e in rem_real) or "none",
                     "; ".join("%s %s" % (utc(k[0], "%m-%d %H:%M"), k[1].replace("K:KXGOLDD-", "")) for k in rem_other) or "none", len(added), f1(rem_pnl), f1(new_net), "%s %.1f%%" % (best2.replace("KXGOLDD-", ""), sh2 * 100.0)])
    table(["variant", "REAL entries removed", "replay-only buys removed", "buys added", "their ledger net P&L $", "P6-03 net $ without them (no cascade: the replays differ from base only in these buys and their settle rows)", "best event share of net after removal"], rows)
    # cascade check: nothing else differs
    for name, par in variants[1:]:
        extra = [o for o in out[name]["buys"] if key(o) not in bk]
        print("- %s: buys not in the base replay: %d; real entries kept: %s." % (name, len(extra), ", ".join("#%d" % (ent.index(real_keys[key(o)]) + 1) for o in out[name]["buys"] if key(o) in real_keys) or "none"))
    print()
    sa, sb, sc = summary[1], summary[2], summary[3]
    print("(a) alone and (b) alone each remove the same single real entry %s; (c) removes %s. Under either, P6-03's ledger net moves %s -> %s, and the best event (%s) is still %.1f%% of net P&L: "
          "the filters touch a 1-lot, $0.05 entry and leave the two entries that carry the P&L (12-22 and 12-23, 0.44-0.46 asks, 2.2-13.0 h out) untouched.\n" % (
              ", ".join("#%d" % (ent.index(e) + 1) for e in sa[1]) or "none", ", ".join("#%d" % (ent.index(e) + 1) for e in sc[1]) or "none", f1(tot), f1(sa[5]), sa[6].replace("KXGOLDD-", ""), sa[7] * 100.0))
    print("Replay plumbing only (not P&L): the replay's own sells and fees differ from the ledger's (section 1 of the exit-rules note); entries and the dust fill match to the cent.\n")

    # ------------------------------------------------------------------ 5. n and power
    print("## 5. How many independent closes: n and power\n")
    ev_with = sorted({e["ev"] for e in ent})
    big = [e for e in ent if e["qty"] >= 10]
    print("Entries: %d fills on %d underlying-day events (%s), each event one bet on one number. Of those, %d carry real size (%s lots); the third is 1 lot. **n of independent entries is 2 to 3 (2 if the 1-lot dust fill is not counted), and none of this is statistical evidence.** "
          "No close has more than one position; there is no 12-21 entry; 12-22's replay-only YES is not a fill.\n" % (
              len(ent), len(ev_with), ", ".join(x.replace("KXGOLDD-", "") for x in ev_with), len(big), "+".join(str(e["qty"]) for e in big)))
    z = norm.ppf(0.975) + norm.ppf(0.80)
    var_bar = sum(e["fair_side"] * (1 - e["fair_side"]) for e in ent) / len(ent)
    d_stated = sum(e["logged"] for e in ent) / len(ent)
    d_after = sum(e["logged"] - e["fee_ct"] for e in ent) / len(ent)
    print("Setup: one settled outcome per independent close; per-contract payoff of the side bought is Bernoulli(f), sd = sqrt(f(1-f)) with f = the bot's own fair for that side (mean variance over the %d entries = %.4f, sd %.3f). "
          "Test of H0 mean edge = 0 vs the claimed edge delta, two-sided alpha 0.05, power 0.80: n = ((z_0.975 + z_0.80) sd / delta)^2 with z sum %.4f. (Approximation: it treats the edge as measured on settled payoffs, not on the bot's early exits.)\n" % (
              len(ent), var_bar, math.sqrt(var_bar), z))
    rows = []
    for lab, d in (("mean stated edge before fee (%s)" % c(d_stated), d_stated), ("mean stated edge after fee (%s)" % c(d_after), d_after), ("the bot's own margin, 5.00c after fee", 0.05),
                   ("the bot's own wrong-if line, +1c at fill", 0.01)):
        n = (z * math.sqrt(var_bar) / d) ** 2
        rows.append([lab, "%.1f" % (d * 100), "%.0f" % math.ceil(n)])
    table(["claimed edge delta", "delta c/ct", "independent closes needed (80% power)"], rows)
    fit_edges = [e["E_fee"] for e in fitted]
    n_stated = math.ceil((z * math.sqrt(var_bar) / d_stated) ** 2)
    n_5c = math.ceil((z * math.sqrt(var_bar) / 0.05) ** 2)
    print("With the primary LOO edge instead of the stated one (E_fee %s on the one fitted entry): an edge that small has no practical n (%.1e closes). The 3 observed events are %.1f%% of the %d needed for the stated edge and %.1f%% of the %d for the bot's own 5c." % (
        c(sum(fit_edges) / len(fit_edges)), (z * math.sqrt(var_bar) / max(abs(sum(fit_edges) / len(fit_edges)), 1e-4)) ** 2, 3.0 / n_stated * 100.0, n_stated, 3.0 / n_5c * 100.0, n_5c))
    print()
    print("## 6. Verdict lines (computed above)\n")
    print("- CRO test 1 (best event > 50%% of net P&L): %s, %s is %.1f%% of %s." % ("FIRES" if share > 0.5 else "does not fire", best_ev.replace("KXGOLDD-", ""), share * 100.0, f1(tot)))
    print("- CRO test 2 (LOO edge <= fees + half-spread): %s on the fitted entries (%d of %d entries fitted); %d of %d fitted entries have LOO edge >= 5c (E_ask), %d of %d after the fee." % (
        "FIRES" if all(t for _, t in t2_each) else ("FIRES on %d of %d" % (sum(1 for _, t in t2_each if t), len(t2_each))), len(fitted), len(ent), nm5_before, len(fitted), nm5_after, len(fitted)))
    print("- Variants: (a) and (b) each remove %d real entry (#%s) earning %s; (c) removes %d." % (len(sa[1]), ",".join(str(ent.index(e) + 1) for e in sa[1]), f1(sa[4]), len(sc[1])))
    print("\n## 7. Not verified / limits\n")
    print("- Settlement of T3600 (12-22) and T3609 (12-23) is EXTERNAL (public get_market), not in the ledger; the 12-24 T3624 is the ledger's. The hold-to-settle column uses them; no other figure does.")
    print("- The LOO fit is the helper's zero-drift lognormal fitted on mid prices of two-sided rungs; the 12-24 frame had too few rungs for a fit (see section 2), so the primary test 2 is judged on the one fitted entry (#1) and the secondary fits (flagged) cover the rest.")
    print("- Frames are 30-minute snapshots whose quotes are fetched 1-2 minutes after the tick; all three fills sit at their frame's ts (dt 0), the frame ask equals the fill price in each case.")
    print("- The engine replay does not reproduce the live exits (frame quotes: top of book only), and the replay-only YES T3600 buy at 12-22 14:42 has no ledger fill; money in section 4 is the ledger's.")
    print("- The vol/spot used for sd and the secondary fit come from the replay's fair recorder (equal to the bot's logged fair to 5e-5, asserted); the bot's actual candle-cache refresh time is not in the ledger.")


if __name__ == "__main__":
    main()
