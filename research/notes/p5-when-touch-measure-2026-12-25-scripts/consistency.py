"""(3) Nested-deadline consistency. YES(early deadline) implies YES(later deadline), so ya_late >= yb_early must hold.
Lock = buy YES(late) at ya_l + buy NO(early) at na_e = 1-yb_e: pays >=1 in every state (2 if it hits only in the gap), costs ya_l+na_e+fees.
Cross-ladder: YES(WHEN, any deadline after the Dec-31 terminal) is implied by YES(DIRY same strike): lock = YES(WHEN)+NO(DIRY)
(valid only up to the Pyth-1-minute-close vs exchange-settlement basis, so reported separately, not as a hard bound)."""
import sys, csv, itertools, json, collections
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import wlib

fr = wlib.frames()
def parse(mid):
    segs = mid.split("-")
    return float(segs[1])

def pair_eval(a, b, early_is_a=True):
    pass

out_n = []   # nested pairs per frame
out_x = []   # cross-ladder per frame
for fi, d in enumerate(fr):
    ts = d["ts"]
    W = [m for m in d["markets"] if m["series"] in wlib.PERP and m.get("close")]
    by = collections.defaultdict(list)
    for m in W:
        by[(m["series"], parse(m["id"]))].append(m)
    for key, ms in by.items():
        ms.sort(key=lambda m: m["close"])
        for e, l in itertools.combinations(ms, 2):
            ya_l, yb_e = l.get("ya"), e.get("yb")
            ybs_e, yas_l = e.get("ybs"), l.get("yas")
            rec = {"fi": fi, "ts": int(ts), "series": key[0], "B": key[1], "early": e["id"].split("-")[-1], "late": l["id"].split("-")[-1],
                   "ya_l": ya_l, "yb_e": yb_e, "mid_e": None, "mid_l": None, "gross": None, "net1": None, "qty": None, "net_size": None}
            if e.get("yb") is not None and e.get("ya") is not None: rec["mid_e"] = 0.5 * (e["yb"] + e["ya"])
            if l.get("yb") is not None and l.get("ya") is not None: rec["mid_l"] = 0.5 * (l["yb"] + l["ya"])
            if ya_l is not None and yb_e is not None:
                na_e = round(1 - yb_e, 4)
                mult = (l.get("fee") or ["k", 1.0])[1]
                rec["gross"] = round(yb_e - ya_l, 4)           # >0 = violation (cost < 1)
                fee1 = wlib.fee_lot(ya_l, 1, mult) + wlib.fee_lot(na_e, 1, mult)
                rec["net1"] = round(1 - ya_l - na_e - fee1, 4)  # 1 lot, per package
                q = int(min(yas_l or 0, ybs_e or 0))
                rec["qty"] = q
                if q > 0:
                    rec["net_size"] = round(q * (1 - ya_l - na_e) - wlib.fee_lot(ya_l, q, mult) - wlib.fee_lot(na_e, q, mult), 4)
            out_n.append(rec)
    # cross ladder
    for m in W:
        tk = wlib.PERP[m["series"]]
        B = parse(m["id"])
        for m2 in d["markets"]:
            if m2["series"] in ("KXWTIDIRY", "KXGOLDDIRY") and m2["series"] == {"KXWHENWTIHIT": "KXWTIDIRY", "KXWHENGOLDHIT": "KXGOLDDIRY"}.get(m["series"]) and m2.get("close") and m2["close"] < m["close"]:
                try:
                    K = float(m2["id"].split("-")[-1].lstrip("T"))
                except ValueError:
                    continue
                if abs(K - B) > 1e-9:
                    continue
                ya_w, yb_d = m.get("ya"), m2.get("yb")
                rec = {"fi": fi, "ts": int(ts), "when": m["id"], "dir": m2["id"], "ya_w": ya_w, "yb_d": yb_d, "gross": None, "net1": None, "qty": None, "net_size": None,
                       "yb_w": m.get("yb"), "ya_d": m2.get("ya")}
                if ya_w is not None and yb_d is not None:
                    na_d = round(1 - yb_d, 4)
                    rec["gross"] = round(yb_d - ya_w, 4)
                    rec["net1"] = round(1 - ya_w - na_d - wlib.fee_lot(ya_w, 1) - wlib.fee_lot(na_d, 1), 4)
                    q = int(min(m.get("yas") or 0, m2.get("ybs") or 0))
                    rec["qty"] = q
                    if q > 0:
                        rec["net_size"] = round(q * (1 - ya_w - na_d) - wlib.fee_lot(ya_w, q) - wlib.fee_lot(na_d, q), 4)
                out_x.append(rec)

def dump(rows, name):
    with open(name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
dump(out_n, "consistency_nested.csv"); dump(out_x, "consistency_cross.csv")

def summ(rows, label):
    v = [r for r in rows if r["gross"] is not None]
    g = [r for r in v if r["gross"] > 0]
    n1 = [r for r in v if r["net1"] is not None and r["net1"] > 0]
    ns = [r for r in v if r["net_size"] is not None and r["net_size"] > 0]
    print("%s: pair-frames with both quotes %d; gross violations (cost<1) %d in %d frames; net>0 at 1 lot %d; net>0 at displayed size %d (frames %d), $ sum %.2f, max $ %.2f"
          % (label, len(v), len(g), len({r["fi"] for r in g}), len(n1), len(ns), len({r["fi"] for r in ns}), sum(r["net_size"] for r in ns), max([r["net_size"] for r in ns] or [0])))
    mi = [r for r in rows if r.get("mid_e") is not None and r.get("mid_l") is not None and r["mid_e"] > r["mid_l"]]
    if label.startswith("nested"):
        print("  mid inversions (mid_early > mid_late): %d pair-frames" % len(mi))
    if v:
        mn = min(v, key=lambda r: -r["gross"])
        print("  best gross margin row:", {k: mn[k] for k in mn if k in ("fi", "ts", "gross", "net1", "qty", "net_size", "early", "late", "when", "dir", "ya_l", "yb_e", "ya_w", "yb_d")})
    for r in g[:12]:
        print("   viol", {k: r[k] for k in r if k in ("fi", "ts", "series", "early", "late", "when", "ya_l", "yb_e", "ya_w", "yb_d", "gross", "net1", "qty", "net_size")})
summ(out_n, "nested")
byp = collections.defaultdict(list)
for r in out_n: byp[(r["series"], r["early"], r["late"])].append(r)
for k, v in sorted(byp.items()):
    vv = [r for r in v if r["gross"] is not None]
    print(" ", k, "pair-frames", len(v), "with quotes", len(vv), "gross viol", sum(1 for r in vv if r["gross"] > 0), "net>0@size", sum(1 for r in vv if (r["net_size"] or 0) > 0),
          "min margin(ya_l-yb_e)", min([-r["gross"] for r in vv] or [None]))
summ(out_x, "cross")
byp = collections.defaultdict(list)
for r in out_x: byp[r["when"]].append(r)
for k, v in sorted(byp.items()):
    vv = [r for r in v if r["gross"] is not None]
    print(" ", k, "pair-frames", len(v), "with quotes", len(vv), "gross viol", sum(1 for r in vv if r["gross"] > 0), "net1>0", sum(1 for r in vv if (r["net1"] or 0) > 0), "net>0@size", sum(1 for r in vv if (r["net_size"] or 0) > 0),
          "min margin", min([-r["gross"] for r in vv] or [None]))
