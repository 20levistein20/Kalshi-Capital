"""Fresh vs carried row-frames of the PARENT: counts, clearing, booked-vs-LOO gaps, events. python3 groups.py parent.pkl [csv_out]"""
import sys, pickle, collections, datetime, random, csv, statistics as st
UT = lambda t: datetime.datetime.fromtimestamp(t, datetime.UTC).strftime("%m-%d %H:%MZ")
DAY = lambda t: datetime.datetime.fromtimestamp(t, datetime.UTC).strftime("%m-%d")
r = pickle.load(open(sys.argv[1], "rb")); F = r["funnel"]
P = {"min_edge": 0.04, "bound_edge": 0.03}


def clear_side(x):
    """side the bot would take on a tradeable row (conservative edges), else None."""
    ey, en, by = x["edge_y"], x["edge_n"], x["bound_y"]
    c = []
    if ey is not None and (ey >= P["min_edge"] or (by is not None and by >= P["bound_edge"])):
        c.append((max(ey, by if by is not None else -9), "Y"))
    if en is not None and en >= P["min_edge"]:
        c.append((en, "N"))
    return max(c)[1] if c else None


def gross(x, side):
    if x is None or x.get("p_lo") is None:
        return None
    fy = 0.5 * (x["p_lo"] + x["p_hi"])
    if side == "Y":
        return None if x["ya"] is None else fy - x["ya"]
    return None if x["na"] is None else (1 - fy) - x["na"]


def cons(x, side):
    return None if x is None else (x["edge_y"] if side == "Y" else x["edge_n"])


rows = []
for i, fr in enumerate(F):
    for x in fr["rows"]:
        if x["why"] is not None or not x.get("B"):
            continue
        side = clear_side(x)
        d = {"i": i, "ts": fr["ts"], "utc": UT(fr["ts"]), "day": DAY(fr["ts"]), "id": x["id"].split(":")[1], "und": x["und"],
             "fresh": bool(x["B"]["fresh"]), "S": x["B"]["S"], "N": x["B"]["N"], "clear": side is not None, "side": side}
        if side:
            lo = (x.get("loo") or {}).get("relaxed")
            d["live_gross"] = gross(x, side); d["live_cons"] = cons(x, side)
            d["loo_gross"] = gross(lo, side) if lo else None; d["loo_cons"] = cons(lo, side) if lo else None
            d["anchor_err"] = (x.get("loo") or {}).get("anchor_err")
            d["loo_clears"] = (d["loo_cons"] is not None and (d["loo_cons"] >= P["min_edge"]))
            d["gap"] = None if d["loo_gross"] is None else d["live_gross"] - d["loo_gross"]
        rows.append(d)
if len(sys.argv) > 2:
    keys = ["utc", "id", "und", "fresh", "S", "N", "clear", "side", "live_gross", "live_cons", "loo_gross", "loo_cons", "gap", "anchor_err"]
    w = csv.writer(open(sys.argv[2], "w")); w.writerow(keys)
    for d in rows: w.writerow([("%.5f" % d[k] if isinstance(d.get(k), float) else d.get(k)) for k in keys])


def summ(xs):
    xs = [x for x in xs if x is not None]
    return "n/a" if not xs else "n %d mean %.4f median %.4f" % (len(xs), sum(xs) / len(xs), st.median(xs))


print("frames", len(F), "tradeable row-frames", len(rows))
for und in ("all", "gas", "dsl"):
    for fresh in (True, False):
        g = [d for d in rows if (und == "all" or d["und"] == und) and d["fresh"] == fresh]
        c = [d for d in g if d["clear"]]
        gp = [d for d in c if d.get("gap") is not None]
        ab = [abs(d["gap"]) for d in gp]
        ev = {(d["und"], d["day"]) for d in c}; mk = {d["id"] for d in c}
        print(f"{und:4s} {'fresh  ' if fresh else 'carried'} tradeable {len(g):4d} clear {len(c):3d} ({100*len(c)/max(1,len(g)):.1f}%) distinct markets {len(mk)} (und,day) events {len(ev)}"
              f" | with LOO price {len(gp)}: |gap| {summ(ab)} signed {summ([d['gap'] for d in gp])}"
              f" | LOO still clears {sum(1 for d in gp if d['loo_clears'])}/{len(gp)} | anchor_err {summ([d['anchor_err'] for d in c])}"
              f" | live cons edge {summ([d['live_cons'] for d in c])} live gross {summ([d['live_gross'] for d in c])}")
# cluster-level permutation test of mean |gap|: cluster = (market, day, fresh)
for und in ("all", "dsl", "gas"):
    cl = collections.defaultdict(list)
    for d in rows:
        if d["clear"] and d.get("gap") is not None and (und == "all" or d["und"] == und):
            cl[(d["id"], d["day"], d["fresh"])].append(abs(d["gap"]))
    A = [sum(v) / len(v) for k, v in cl.items() if k[2]]; B = [sum(v) / len(v) for k, v in cl.items() if not k[2]]
    if len(A) < 2 or len(B) < 2:
        print(und, "cluster test: clusters fresh", len(A), "carried", len(B), "-> too few"); continue
    obs = sum(B) / len(B) - sum(A) / len(A); allc = A + B; random.seed(1); hit = 0; N = 20000
    for _ in range(N):
        random.shuffle(allc); a, b = allc[:len(A)], allc[len(A):]
        if sum(b) / len(b) - sum(a) / len(a) >= obs: hit += 1
    print(f"{und}: clusters fresh {len(A)} carried {len(B)} mean|gap| fresh {sum(A)/len(A):.4f} carried {sum(B)/len(B):.4f} diff {obs:+.4f} one-sided permutation p {hit/N:.3f}")
