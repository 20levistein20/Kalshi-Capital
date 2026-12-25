"""Rows of every KXWHEN*HIT market in every frame, priced by the independent replica. Writes rows.csv.
Spec fixed BEFORE looking at any edge: primary vol = 14-day window (>=100 points); secondary 30-day; bracket 0.75x..1.25x vol;
fee = engine rule (ceil-cent on a 100-lot, /100); hurdles 4c/6c/8c on the worst case of the bracket; all frames with a perp ref
are priced (perp-closed frames flagged, and counted separately)."""
import csv, json, math, statistics, sys, datetime
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import wlib

OUT = sys.argv[1] if len(sys.argv) > 1 else "rows.csv"
BR = (0.75, 1.25)
fr = wlib.frames()
hist = {}
cs = {}
for tk in wlib.PERP.values():
    cs[tk] = fr[-1]["perps"]["P:" + tk]["cs"]
    hist[tk] = wlib.Hist(tk, cs[tk])
print("frames", len(fr), "cs", cs)

def parse(mid):
    segs = mid.split("-")
    return float(segs[1]) if segs[0].startswith("K:KXWHEN") else float(segs[2]), segs[-1]

def strike(mid):
    s = mid.split("-")[-1]
    try:
        return float(s.lstrip("T"))
    except ValueError:
        return None

def mid_of(m):
    yb, ya = m.get("yb"), m.get("ya")
    return 0.5 * (yb + ya) if yb is not None and ya is not None else None

rows = []
ladder_rows = []
for fi, d in enumerate(fr):
    ts = d["ts"]
    mk = d["markets"]
    for m in mk:
        ser = m["series"]
        if ser not in wlib.PERP:
            continue
        tk = wlib.PERP[ser]
        pq = d["perps"].get("P:" + tk) or {}
        ref = pq.get("ref")
        if not ref or not m.get("close"):
            continue
        S = ref / pq["cs"]
        B, dl = parse(m["id"])
        T = (m["close"] - ts) / wlib.YEAR_S
        if T <= 0:
            continue
        mult = (m.get("fee") or ["k", 1.0])[1]
        yb, ya, nb, na = m.get("yb"), m.get("ya"), m.get("nb"), m.get("na")
        if nb is None and ya is not None:
            nb = round(1 - ya, 4)
        if na is None and yb is not None:
            na = round(1 - yb, 4)
        r = {"fi": fi, "ts": int(ts), "id": m["id"], "series": ser, "dl": dl, "B": B, "S": S, "perp_open": pq.get("open"),
             "ref_age_h": (ts - pq["ref_ts"]) / 3600 if pq.get("ref_ts") else None, "T": T,
             "yb": yb, "ya": ya, "nb": nb, "na": na, "ybs": m.get("ybs"), "yas": m.get("yas"), "mid": mid_of(m),
             "spread": (ya - yb) if ya is not None and yb is not None else None, "mult": mult,
             "fee_y": wlib.fee_100(ya, mult) if ya is not None else None, "fee_n": wlib.fee_100(na, mult) if na is not None else None}
        for W in (14, 30):
            v, n, span = hist[tk].vol(ts, W)
            r["vol%d" % W], r["n%d" % W], r["span%d" % W] = v, n, span
            if v:
                P = {}
                for lab, mu in (("lo", BR[0]), ("c", 1.0), ("hi", BR[1])):
                    P[lab] = wlib.touch(S, B, T, v * mu)
                    r["P%d_%s" % (W, lab)] = P[lab]
                if ya is not None:
                    cy = ya + r["fee_y"]
                    r["ey%d_worst" % W] = P["lo"] - cy; r["ey%d_c" % W] = P["c"] - cy; r["ey%d_best" % W] = P["hi"] - cy
                if na is not None:
                    cn = na + r["fee_n"]
                    r["en%d_worst" % W] = (1 - P["hi"]) - cn; r["en%d_c" % W] = (1 - P["c"]) - cn; r["en%d_best" % W] = (1 - P["lo"]) - cn
        r["iv_mid"] = wlib.solve_touch_vol(S, B, T, r["mid"]) if r["mid"] is not None else None
        r["iv_ya"] = wlib.solve_touch_vol(S, B, T, ya) if ya is not None else None
        r["iv_yb"] = wlib.solve_touch_vol(S, B, T, yb) if yb is not None else None
        # ---- terminal ladders of the same underlying, same frame
        rungs = []
        for m2 in mk:
            if m2["series"] in wlib.LADDER[tk] and m2.get("close") and m2["close"] > ts + 7200:
                K = strike(m2["id"])
                if K is None:
                    continue
                T2 = (m2["close"] - ts) / wlib.YEAR_S
                mid2 = mid_of(m2)
                rungs.append((m2["series"], m2["id"], K, T2, m2.get("yb"), m2.get("ya"), mid2))
        r["n_rungs"] = len(rungs)
        # same-strike DIRY rung
        same = [x for x in rungs if x[0] in ("KXWTIDIRY", "KXGOLDDIRY") and abs(x[2] - B) < 1e-9]
        if same:
            sr = same[0]
            r["dir_T"] = sr[3]; r["dir_yb"] = sr[4]; r["dir_ya"] = sr[5]; r["dir_mid"] = sr[6]
            r["dir_iv"] = wlib.solve_above_vol(S, B, sr[3], sr[6]) if sr[6] and 0.01 <= sr[6] <= 0.99 else None
            r["ratio_mkt"] = r["mid"] / sr[6] if r["mid"] is not None and sr[6] and sr[6] >= 0.02 else None
            v14 = r["vol14"]
            if v14:
                pa = wlib.p_above(S, B, sr[3], v14); tt = wlib.touch(S, B, sr[3], v14)
                r["dir_model_pabove_v14"] = pa; r["dir_model_ratio_v14"] = tt / pa if pa > 1e-9 else None
            if r["dir_iv"]:
                pa = wlib.p_above(S, B, sr[3], r["dir_iv"]); tt = wlib.touch(S, B, sr[3], r["dir_iv"])
                r["dir_model_ratio_iv"] = tt / pa if pa > 1e-9 else None
                r["touch_at_dir_iv"] = wlib.touch(S, B, T, r["dir_iv"])
        # ATM-ish implied vols per ladder series (median of rung IVs, mid in 0.2..0.8, two-sided quote)
        for sn, key in (("DIRY", "iv_atm_dir"), ("SHORT", "iv_atm_short")):
            ivs = []
            for x in rungs:
                isdir = x[0] in ("KXWTIDIRY", "KXGOLDDIRY")
                if (sn == "DIRY") != isdir:
                    continue
                if x[6] is not None and 0.2 <= x[6] <= 0.8 and x[3] > 2 / 8760:
                    iv = wlib.solve_above_vol(S, x[2], x[3], x[6])
                    if iv:
                        ivs.append(iv)
            r[key] = statistics.median(ivs) if ivs else None
            r[key + "_n"] = len(ivs)
        if r.get("iv_atm_dir"):
            r["touch_at_atm_dir_iv"] = wlib.touch(S, B, T, r["iv_atm_dir"])
        rows.append(r)

cols = []
for r in rows:
    for k in r:
        if k not in cols:
            cols.append(k)
with open(OUT, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(rows)
print("rows", len(rows), "->", OUT)
