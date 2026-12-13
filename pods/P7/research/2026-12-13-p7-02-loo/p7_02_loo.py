"""P7-02 leave-one-out test of the log-odds anchor interpolation (CRO ask after the P8-05 post-mortem).

Read-only over data/. Imports the bot's own class and calls its own group_fairs / rules_groups / in_window,
so the rebuild is the bot's code path, not a reimplementation.

For every slow snapshot in data/snaps and every KXRT event (series exactly KXRT, non-mx):
  * take the strikes the bot would see (yb and ya both present, a parsable 'above N' strike), split by the
    bot's rules_groups (rules text from data/meta/rules.json);
  * the anchors are the strikes the bot would call anchors (spread <= anchor_spread, 0 < mid < 1), and the
    group is skipped if they are not monotone (as the bot does);
  * for each anchor: hide it by replacing its book with a 7c-wide book around the same mid (so the bot treats
    it as a wing and not an anchor) and ask group_fairs for its fair. Error = rebuilt fair - its real mid.
    Anchors at either end of the anchor range cannot be rebuilt (the bot never extrapolates); they are
    counted, and for information only a log-odds extrapolation from the two nearest anchors is scored.
Then the three P7-02 fills are matched to the nearest snapshots and to the recorded prints in data/episodes.

Usage: python3 -B pods/P7/research/2026-12-13-p7-02-loo/p7_02_loo.py  (-B: no bytecode under strategies/;
writes loo_cases.csv and results.json
next to itself and prints the tables).
"""
import csv
import glob
import gzip
import json
import math
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, ROOT)

from engine.model import Market  # noqa: E402
from strategies.p7_events.p7_rt_wing_maker import RtWingMaker, expit, logit  # noqa: E402

BOT = RtWingMaker()
P = BOT.p
DATA = os.path.join(ROOT, "data")
RULES = json.load(open(os.path.join(DATA, "meta", "rules.json")))
HIDE_HALF = 0.035  # hidden anchor gets a 7c-wide book: > min_spread 6c, > anchor_spread 5c


class Ctx:
    def rules(self, mid):
        return RULES.get(mid, "")


CTX = Ctx()


def load_snaps():
    out = []
    for p in sorted(glob.glob(os.path.join(DATA, "snaps", "*", "*.json.gz"))):
        with gzip.open(p, "rt") as f:
            s = json.load(f)
        rt = [Market(m) for m in s.get("markets") or [] if m.get("series") == "KXRT" and not m.get("mx")]
        out.append((s["ts"], os.path.relpath(p, DATA), rt))
    return out


def groups_of(legs):
    """The bot's own pre-processing in wing_fairs, returning the rules groups (lists of (k, m))."""
    pts = []
    for m in legs:
        if m.yb is None or m.ya is None:
            continue
        k = BOT.strike_of(m)
        if k is not None:
            pts.append((k, m))
    pts.sort(key=lambda t: (t[0], t[1].id))
    if len({k for k, _ in pts}) != len(pts):
        return []
    return BOT.rules_groups(CTX, pts) or []


def anchors_of(grp):
    return [(k, m) for k, m in grp if m.spread <= P.anchor_spread + 1e-9 and 0.0 < m.mid < 1.0]


def monotone(anchors):
    return all(m2.mid <= m1.mid + 1e-9 for (_, m1), (_, m2) in zip(anchors, anchors[1:]))


def pct(xs, q):
    if not xs:
        return None
    xs = sorted(xs)
    i = (len(xs) - 1) * q
    lo, hi = math.floor(i), math.ceil(i)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def summ(errs):
    a = [abs(e) for e in errs]
    if not a:
        return {"n": 0}
    return {"n": len(a), "mae_c": round(100 * st.mean(a), 2), "median_c": round(100 * st.median(a), 2),
            "p90_c": round(100 * pct(a, 0.9), 2), "max_c": round(100 * max(a), 2),
            "bias_c": round(100 * st.mean(errs), 2), "share_gt_2c": round(sum(x > 0.02 + 1e-9 for x in a) / len(a), 3),
            "share_gt_1c": round(sum(x > 0.01 + 1e-9 for x in a) / len(a), 3)}


def run_loo(snaps):
    cases, ends, skipped_nonmono = [], [], 0
    for ts, path, rt in snaps:
        by_ev = {}
        for m in rt:
            by_ev.setdefault(m.event, []).append(m)
        for ev in sorted(by_ev):
            for grp in groups_of(by_ev[ev]):
                if len(grp) < 3:
                    continue
                anc = anchors_of(grp)
                if len(anc) < 2:
                    continue
                if not monotone(anc):
                    skipped_nonmono += 1
                    continue
                for i, (k, m) in enumerate(anc):
                    win = BOT.in_window(m, ts)
                    if i == 0 or i == len(anc) - 1:
                        # not rebuildable by the bot; info only: log-odds line through the two nearest anchors
                        (ka, ma), (kb, mb) = (anc[1], anc[2]) if i == 0 else (anc[-3], anc[-2])
                        if len(anc) >= 3 and abs(kb - ka) > 1e-9:
                            la, lb = logit(ma.mid), logit(mb.mid)
                            x = la + (lb - la) * (k - ka) / (kb - ka)
                            ends.append({"ts": ts, "event": ev, "k": k, "mid": m.mid, "err": expit(x) - m.mid,
                                         "win": win, "gap": abs(k - (ka if i == 0 else kb))})
                        continue
                    hid = Market(dict(m, yb=m.mid - HIDE_HALF, ya=m.mid + HIDE_HALF))
                    mod = [(kk, hid if mm.id == m.id else mm) for kk, mm in grp]
                    out = BOT.group_fairs(mod)
                    (k1, m1), (k2, m2) = anc[i - 1], anc[i + 1]
                    rec = {"ts": ts, "snap": path, "event": ev, "id": m.id, "k": k, "mid": round(m.mid, 4),
                           "half_spread": round(m.spread / 2, 4), "k1": k1, "k2": k2, "v1": round(m1.mid, 4),
                           "v2": round(m2.mid, 4), "gap": k2 - k1, "win": win,
                           "pos": "next_to_end" if (i == 1 or i == len(anc) - 2) else "deep_interior",
                           "n_anchors": len(anc)}
                    if m.id in out:
                        f, a1, a2 = out[m.id]
                        assert (a1, a2) == (k1, k2), (m.id, a1, a2, k1, k2)
                        rec.update(fair=f, err=round(f - m.mid, 4), rebuilt=True)
                    else:
                        rec.update(fair=None, err=None, rebuilt=False)  # gap > max_anchor_gap
                    cases.append(rec)
    return cases, ends, skipped_nonmono


DV_BINS = ((0.0, 0.10), (0.10, 0.20), (0.20, 0.30), (0.30, 0.45), (0.45, 1.01))
DV_COEF = 0.25  # proposed: required edge = max(edge, DV_COEF * (v1 - v2)); ~p90 of |err|/dv in window


def quotable(m, f, edge):
    """Would the bot's own price rule leave a YES or NO bid at this edge? (fair-in-spread, px >= bid, px band)"""
    if not (m.yb is not None and m.ya is not None and m.yb < f < m.ya) or m.nb is None or m.na is None:
        return False
    for fs, bid, ask in ((f, m.yb, m.ya), (1.0 - f, m.nb, m.na)):
        px = min(BOT.floor_tick(fs - edge, 0.01), round(ask - 0.01, 6))
        if px >= bid - 1e-9 and P.min_px <= px <= P.max_px:
            return True
    return False


def wing_census(snaps):
    """Every wing fair the bot computes in the snapshots: how many are quotable at edge 2c vs the dv rule."""
    out = {"all": [0, 0, 0], "in_window": [0, 0, 0]}  # [wing fairs, quotable at 2c, quotable under dv rule]
    for ts, path, rt in snaps:
        by_ev = {}
        for m in rt:
            by_ev.setdefault(m.event, []).append(m)
        for ev in sorted(by_ev):
            legs = by_ev[ev]
            mids = {BOT.strike_of(m): m.mid for m in legs if m.yb is not None and m.ya is not None}
            for mid_id, (f, k1, k2) in BOT.wing_fairs(CTX, legs).items():
                m = next(x for x in legs if x.id == mid_id)
                dv = mids[k1] - mids[k2]
                keys = ["all"] + (["in_window"] if BOT.in_window(m, ts) else [])
                for key in keys:
                    out[key][0] += 1
                    out[key][1] += quotable(m, f, P.edge)
                    out[key][2] += quotable(m, f, max(P.edge, DV_COEF * dv))
    return {k: {"wing_fairs": v[0], "quotable_edge_2c": v[1], "quotable_dv_rule": v[2]} for k, v in out.items()}


def gap_bucket(g):
    return "<=5" if g <= 5 + 1e-9 else ("6-8" if g <= 8 + 1e-9 else ("9-10" if g <= 10 + 1e-9 else ">10"))


def level_bucket(v):
    return "tail (<0.10 or >0.90)" if (v < 0.10 or v > 0.90) else "body (0.10-0.90)"


def tables(cases, ends):
    ok = [c for c in cases if c["rebuilt"]]
    uniq = {}
    for c in ok:  # one row per distinct ladder state of the hidden strike and its two anchors
        uniq.setdefault((c["event"], c["k"], c["mid"], c["k1"], c["v1"], c["k2"], c["v2"]), c)
    u = list(uniq.values())
    res = {"all_snapshots": summ([c["err"] for c in ok]), "distinct_states": summ([c["err"] for c in u]),
           "not_rebuilt_gap_gt_10": sum(not c["rebuilt"] for c in cases)}
    for name, rows in (("pooled", ok), ("distinct", u)):
        res[name + "_by_pos"] = {p: summ([c["err"] for c in rows if c["pos"] == p]) for p in ("next_to_end", "deep_interior")}
        res[name + "_by_gap"] = {g: summ([c["err"] for c in rows if gap_bucket(c["gap"]) == g]) for g in ("<=5", "6-8", "9-10")}
        res[name + "_by_level"] = {lv: summ([c["err"] for c in rows if level_bucket(c["mid"]) == lv])
                                   for lv in ("body (0.10-0.90)", "tail (<0.10 or >0.90)")}
        res[name + "_by_event"] = {e: summ([c["err"] for c in rows if c["event"] == e]) for e in sorted({c["event"] for c in rows})}
        res[name + "_tight_hidden_1c"] = summ([c["err"] for c in rows if c["half_spread"] <= 0.005 + 1e-9])
    res["in_window_pooled"] = summ([c["err"] for c in ok if c["win"]])
    res["in_window_distinct"] = summ([c["err"] for c in u if c["win"]])
    res["in_window_distinct_by_gap"] = {g: summ([c["err"] for c in u if c["win"] and gap_bucket(c["gap"]) == g])
                                        for g in ("<=5", "6-8", "9-10")}
    # the driver: probability the two anchors put in the gap (dv = v1 - v2), not the strike gap
    for name, rows in (("pooled", ok), ("distinct", u), ("in_window_distinct", [c for c in u if c["win"]])):
        res[name + "_by_dv"] = {f"{lo:.2f}-{hi:.2f}": summ([c["err"] for c in rows if lo <= c["v1"] - c["v2"] < hi])
                                for lo, hi in DV_BINS}
        rat = [abs(c["err"]) / max(1e-3, c["v1"] - c["v2"]) for c in rows]
        res[name + "_abs_err_over_dv"] = {"median": round(st.median(rat), 3), "p75": round(pct(rat, 0.75), 3),
                                          "p90": round(pct(rat, 0.9), 3)} if rat else None
    res["end_anchors_extrapolated_info_only"] = summ([e["err"] for e in ends])
    res["noise_floor_hidden_half_spread_c"] = round(100 * st.mean(c["half_spread"] for c in u), 2) if u else None
    return res, u


# ------------------------------------------------------------------ fills
def episode_prints():
    out = []
    for p in sorted(glob.glob(os.path.join(DATA, "episodes", "*", "steps.jsonl.gz"))):
        with gzip.open(p, "rt") as f:
            for line in f:
                s = json.loads(line)
                for t in s.get("trades") or []:
                    if t["t"].startswith("KXRT-ZER"):
                        out.append(t)
    seen, uniq = set(), []
    for t in out:
        key = (t["t"], t["ts"], t["yp"], t["n"], t["side"])
        if key not in seen:
            seen.add(key)
            uniq.append(t)
    return sorted(uniq, key=lambda t: t["ts"])


def fills_and_rejects(snaps, cases_u):
    fills = []
    for p in sorted(glob.glob(os.path.join(DATA, "fills", "*.jsonl"))):
        for line in open(p):
            r = json.loads(line)
            if r.get("bot") == "P7-02":
                fills.append(r)
    prints = episode_prints()
    snap_ts = [s[0] for s in snaps]
    by_gap = {}
    for c in cases_u:
        by_gap.setdefault(c["gap"], []).append(abs(c["err"]))
    zer_gap = {}
    for c in cases_u:
        if c["event"] == "K:KXRT-ZER" and c["win"]:
            zer_gap.setdefault(c["gap"], []).append(abs(c["err"]))
    rows = []
    for fl in fills:
        mid_id = fl["inst"][:-2]
        side = fl["inst"][-1]
        ts = fl["ts"]
        before = max((i for i, t in enumerate(snap_ts) if t <= ts), default=None)
        after = min((i for i, t in enumerate(snap_ts) if t > ts), default=None)
        info = {"ts": ts, "inst": fl["inst"], "qty": fl["qty"], "px": fl["px"], "fair_yes_ledger": fl["fair"],
                "edge_ledger_c": round(100 * fl["edge"], 2)}
        for tag, i in (("before", before), ("after", after)):
            if i is None:
                continue
            sts, spath, rt = snaps[i]
            zer = [m for m in rt if m.event == "K:KXRT-ZER"]
            fairs = BOT.wing_fairs(CTX, zer)
            book = {BOT.strike_of(m): (m.yb, m.ya) for m in zer}
            m = next((m for m in zer if m.id == mid_id), None)
            info[tag] = {"snap": spath, "dt_min": round((sts - ts) / 60, 1), "fair": fairs.get(mid_id),
                         "wing_book": (m.yb, m.ya) if m else None,
                         "ladder": {k: v for k, v in sorted(book.items()) if k is not None and 20 <= k <= 60}}
        # anchors at fill = the ones the 'before' snapshot fair used (the fast-tick books are not in the ledger)
        fb = (info.get("before") or {}).get("fair")
        if fb:
            k1, k2 = fb[1], fb[2]
            gap = k2 - k1
            info["anchors"] = [k1, k2]
            info["gap"] = gap
            lad = info["before"]["ladder"]
            dv = sum(lad[k1]) / 2 - sum(lad[k2]) / 2
            info["anchor_dv"] = round(dv, 4)
            info["edge_needed_dv_rule_c"] = round(100 * max(P.edge, DV_COEF * dv), 2)
            dv_rows = [abs(c["err"]) for c in cases_u if c["event"] == "K:KXRT-ZER" and c["win"]
                       and abs((c["v1"] - c["v2"]) - dv) <= 0.05]
            info["loo_zer_inwindow_dv_pm5c"] = {"n": len(dv_rows),
                                                "mae_c": round(100 * st.mean(dv_rows), 2) if dv_rows else None,
                                                "p90_c": round(100 * pct(dv_rows, 0.9), 2) if dv_rows else None}
            g_all = by_gap.get(gap, [])
            g_zer = zer_gap.get(gap, [])
            info["loo_gap_all_distinct"] = {"n": len(g_all), "mae_c": round(100 * st.mean(g_all), 2) if g_all else None,
                                            "p90_c": round(100 * pct(g_all, 0.9), 2) if g_all else None}
            info["loo_gap_zer_inwindow_distinct"] = {"n": len(g_zer), "mae_c": round(100 * st.mean(g_zer), 2) if g_zer else None,
                                                     "p90_c": round(100 * pct(g_zer, 0.9), 2) if g_zer else None}
            near = []
            for t in prints:
                if abs(t["ts"] - ts) <= 600:
                    k = float(t["t"].rsplit("-", 1)[1])
                    near.append({"strike": k, "dt_s": round(t["ts"] - ts, 1), "yp": t["yp"], "n": t["n"], "side": t["side"],
                                 "role": "anchor" if k in (k1, k2) else ("filled wing" if t["t"] == mid_id[2:] else "other")})
            info["prints_pm10min"] = near
            info["anchor_prints_pm120s"] = [x for x in near if x["role"] == "anchor" and abs(x["dt_s"]) <= 120]
        # markout on the filled side's mid at later snapshots
        mk = []
        for sts, spath, rt in snaps:
            if sts > ts and sts - ts <= 6 * 3600 + 60 and int((sts - ts) // 1800) in (0, 1, 3, 11):
                m = next((m for m in rt if m.id == mid_id), None)
                if m and m.yb is not None and m.ya is not None:
                    mk.append({"dt_h": round((sts - ts) / 3600, 2), "yes_mid": m.mid})
        last = None
        for sts, spath, rt in snaps:
            m = next((m for m in rt if m.id == mid_id), None)
            if m is not None:
                last = {"snap": spath, "yb": m.yb, "ya": m.ya, "last": m.last}
        info["markout"] = mk
        info["latest"] = last
        info["side"] = side
        rows.append(info)
    acct = json.load(open(os.path.join(DATA, "accounts", "P7-02.json")))
    rej = {"rej": acct.get("rej"), "last_reject": acct.get("last_reject"), "subj": acct.get("subj"),
           "pos": {k: {"q": v["q"], "avg": round(v["avg"], 4), "mk": v.get("mk")} for k, v in acct["pos"].items()}}
    return rows, rej


def main():
    snaps = load_snaps()
    cases, ends, nonmono = run_loo(snaps)
    res, uniq = tables(cases, ends)
    res["n_snapshots"] = len(snaps)
    res["snap_span"] = [snaps[0][1], snaps[-1][1]]
    res["events"] = sorted({c["event"] for c in cases})
    res["groups_skipped_nonmonotone"] = nonmono
    res["params"] = {k: P[k] for k in ("anchor_spread", "min_spread", "max_anchor_gap", "edge", "exit_edge")}
    res["wing_census"] = wing_census(snaps)
    res["dv_rule"] = f"required edge = max({P.edge}, {DV_COEF} * (v1 - v2))"
    fills, rej = fills_and_rejects(snaps, uniq)
    res["fills"] = fills
    res["account"] = rej
    with open(os.path.join(HERE, "loo_cases.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cases[0].keys()))
        w.writeheader()
        w.writerows(cases)
    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(res, f, indent=1, default=str)
    print(json.dumps({k: v for k, v in res.items() if k not in ("fills",)}, indent=1, default=str))
    for fl in fills:
        print(json.dumps(fl, default=str))


if __name__ == "__main__":
    main()
