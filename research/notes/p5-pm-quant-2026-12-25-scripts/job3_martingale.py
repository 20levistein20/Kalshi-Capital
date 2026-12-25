"""Job 3: for every priced KXGOLDHIT / KXSILVERHIT row since 12-19, compare parent (driftless log) vs M1 (price martingale) fair and count
net-of-fee hurdle clearances. Edge = code's own definition (p5_touch_race.on_tick): YES: lo - cost_per(ya); NO: (1-hi) - cost_per(na),
price window 0.03..0.97, NO only if yb <= yes_cap 0.70, quotes usable (spread <= 0.15). Also checks M1 against (U-S)/(U-L)."""
import json, sys, collections, statistics as st, csv
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import common as c
d = json.load(open(sys.argv[1])); rows = d["rows"]; frames = d["frames"]
H = (0.06, 0.075)
def edge(r, w, side):
    lo, hi = r[w]
    if side == "Y":
        return lo - r["cy"] if r["ya"] and 0.03 <= r["ya"] <= 0.97 else None
    return (1 - hi) - r["cn"] if r["na"] and 0.03 <= r["na"] <= 0.97 and r["yb"] is not None and r["yb"] <= r["yes_cap"] else None
def mid(r, w): return 0.5 * (r[w][0] + r[w][1])
# sanity: M1 vs (U-S)/(U-L) price-martingale closed form (lower-first) on rows; id like ...-3500V3850-YES
import re
mx = 0
for r in rows:
    a, b = re.search(r"(\d+(?:\.\d+)?)V(\d+(?:\.\d+)?)", r["id"]).groups(); L, U = sorted((float(a), float(b)))
    cf = (U - r["S"]) / (U - L) if float(a) == L else (r["S"] - L) / (U - L)
    r["cf"] = cf; r["A_is_L"] = float(a) == L
    mx = max(mx, abs(mid(r, "mut") - cf))
print("rows %d frames %d; first %s last %s" % (len(rows), len(frames), c.iso(frames[0]), c.iso(frames[-1])))
print("max |M1 mid - (U-S)/(U-L)| over rows = %.5f (deadline term; T~1y)" % mx)
out = []
for ser in ("KXGOLDHIT", "KXSILVERHIT", "both"):
    rs = [r for r in rows if ser == "both" or r["series"] == ser]
    nfr = len(set(r["ts"] for r in rs)); ok = [r for r in rs if r["quoted_ok"]]
    print("\n=== %s: priced rows %d in %d frames; with usable quotes %d (%d frames)" % (ser, len(rs), nfr, len(ok), len(set(r['ts'] for r in ok))))
    dd = [mid(r, "mut") - mid(r, "par") for r in rs]
    print("  M1 - parent P(YES) mid: mean %+.4f min %+.4f max %+.4f (c: %+.2f)" % (st.mean(dd), min(dd), max(dd), 100 * st.mean(dd)))
    for w, lab in (("par", "bot (driftless log)"), ("mut", "M1 (price martingale)")):
        for h in H:
            res = {}
            for side in ("Y", "N"):
                hit = [r for r in ok if (edge(r, w, side) is not None and edge(r, w, side) >= h)]
                res[side] = hit
            anyr = [r for r in ok if any((edge(r, w, s) is not None and edge(r, w, s) >= h) for s in "YN")]
            fr_any = len(set(r["ts"] for r in anyr))
            print("  %-22s hurdle %.1fc: row-frames YES %d | NO %d | either %d ; frames with any %d of %d (%.2f%%)" % (
                lab, 100 * h, len(res["Y"]), len(res["N"]), len(anyr), fr_any, len(frames), 100 * fr_any / len(frames)))
            out.append(dict(series=ser, model=w, hurdle=h, yes_rows=len(res["Y"]), no_rows=len(res["N"]), either_rows=len(anyr), frames_any=fr_any))
        be = {s: max([edge(r, w, s) for r in ok if edge(r, w, s) is not None] or [None]) for s in "YN"}
        print("  %-22s best net edge: YES %s NO %s" % (lab, None if be["Y"] is None else "%+.4f" % be["Y"], None if be["N"] is None else "%+.4f" % be["N"]))
# row listing for the NO rows >= 6c under either model (gold only expected)
print("\nRows clearing >= 6c under either model:")
for r in sorted(rows, key=lambda r: r["ts"]):
    if not r["quoted_ok"]: continue
    for s in "YN":
        ep, em = edge(r, "par", s), edge(r, "mut", s)
        if (ep is not None and ep >= 0.06) or (em is not None and em >= 0.06):
            print("  %s %s side %s ya/yb %.2f/%.2f na %.2f S %.1f  par fair(%s) %.4f edge %+.4f | M1 fair %.4f edge %+.4f" % (c.iso(r["ts"]), r["id"][2:34], s, r["ya"], r["yb"], r["na"], r["S"], "YES", mid(r, "par"), ep if ep is not None else float('nan'), mid(r, "mut"), em if em is not None else float('nan')))
json.dump(out, open("job3_summary.json", "w"), indent=1)
with open("job3_rows.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["t", "id", "S", "vol", "ya", "yb", "na", "nb", "quoted_ok", "par_lo", "par_hi", "m1_lo", "m1_hi", "cf_martingale", "edgeY_par", "edgeN_par", "edgeY_m1", "edgeN_m1"])
    for r in sorted(rows, key=lambda r: (r["ts"], r["id"])):
        f4 = lambda x: "" if x is None else round(x, 4)
        w.writerow([c.iso(r["ts"]), r["id"], round(r["S"], 3), round(r["vol"], 3), r["ya"], r["yb"], r["na"], r["nb"], r["quoted_ok"], round(r["par"][0], 4), round(r["par"][1], 4), round(r["mut"][0], 4), round(r["mut"][1], 4), round(r["cf"], 4),
                    f4(edge(r, "par", "Y")), f4(edge(r, "par", "N")), f4(edge(r, "mut", "Y")), f4(edge(r, "mut", "N"))])
