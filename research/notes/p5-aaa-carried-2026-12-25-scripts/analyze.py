"""Fills, P&L, markouts, fresh/carried flag, LOO per fill; parent vs variant removed/kept/added.
python3 analyze.py parent.pkl [variant.pkl ...]   (all pickles from harness.py)"""
import sys, pickle, bisect, datetime, re, json, collections, statistics as st
UT = lambda t: datetime.datetime.fromtimestamp(t, datetime.UTC).strftime("%m-%d %H:%MZ")
ROOT = "/home/claude/kalshi-capital"
SETTLED = json.load(open(ROOT + "/data/meta/settled.json"))


def load(p):
    r = pickle.load(open(p, "rb")); r["fts"] = [f["ts"] for f in r["funnel"]]; return r


def row_at(r, i, mid):
    for x in r["funnel"][i]["rows"]:
        if x["id"] == mid:
            return x


def bid(r, i, tok):
    x = row_at(r, i, tok.rsplit(":", 1)[0])
    return None if x is None else (x["yb"] if tok.endswith(":Y") else x["nb"])


def fi(r, t):
    return bisect.bisect_right(r["fts"], t + 1e-6) - 1


def mark_at(r, t, dt):
    j = bisect.bisect_left(r["fts"], t + dt - 1e-6)
    clipped = j >= len(r["fts"])
    j = min(j, len(r["fts"]) - 1)
    return bid(r, j, r["_tok"]), clipped


def side_edges(x, tok):
    """gross mid-fair edge and bot conservative edge of the side bought, from a row dict (live or loo)."""
    if x is None or x.get("p_lo") is None:
        return None, None
    fy = 0.5 * (x["p_lo"] + x["p_hi"])
    if tok.endswith(":Y"):
        return (fy - x["ya"]) if x["ya"] is not None else None, x["edge_y"]
    return ((1 - fy) - x["na"]) if x["na"] is not None else None, x["edge_n"]


def und_of(tok):
    return "dsl" if "DIESEL" in tok else "gas"


def event_of(tok):
    mid = tok.split(":")[1]
    return (und_of(tok), mid.split("-")[1])


def describe(r, label):
    fills = sorted(r["fills"], key=lambda f: f["ts"]); out = []
    last = len(r["funnel"]) - 1
    for f in fills:
        i = fi(r, f["ts"]); tok = f["inst"]; mid = tok.rsplit(":", 1)[0]; x = row_at(r, i, mid)
        d = {"fill": f, "t": UT(f["ts"]), "i": i, "tok": tok, "side": f["side"], "qty": f["qty"], "px": f["px"], "fee": f["fee"],
             "fresh": None if (x is None or not x.get("B")) else x["B"]["fresh"]}
        r["_tok"] = tok
        for lab, dt in (("m30", 1800), ("m3h", 3 * 3600), ("m24h", 24 * 3600)):
            b, clip = mark_at(r, f["ts"], dt)
            d[lab] = None if b is None else b - f["px"]; d[lab + "_bid"] = b; d[lab + "_clip"] = clip
        if f["side"] == "buy":
            d["booked"] = f.get("edge"); d["tag"] = float(re.search(r"edge ([0-9.]+)", f["tag"]).group(1)) if "edge" in (f["tag"] or "") else None
            lo = (x or {}).get("loo")
            if lo:
                ge, ce = side_edges(lo["relaxed"], tok)
                d["loo_gross"], d["loo_cons"], d["loo_anchor_err"], d["loo_dK"] = ge, ce, lo.get("anchor_err"), lo["dK"]
                lg, _ = side_edges(x, tok); d["live_gross"] = lg
        out.append(d)
    return out


def pnl(r):
    """FIFO lots; open lots marked at the last frame's bid; fees = every fill's fee. Returns total net, gross, fees, per-lot list."""
    last = len(r["funnel"]) - 1; lots = collections.defaultdict(list); L = []
    for f in sorted(r["fills"], key=lambda f: f["ts"]):
        tok = f["inst"]
        if f["side"] == "buy":
            lots[tok].append({"qty": f["qty"], "px": f["px"], "t": f["ts"], "fee": f["fee"]})
        else:
            q = f["qty"]
            while q > 0 and lots[tok]:
                l = lots[tok][0]; take = min(q, l["qty"])
                L.append({"tok": tok, "t_in": l["t"], "qty": take, "gross": (f["px"] - l["px"]) * take, "fee": l["fee"] * take / l["qty"] + f["fee"] * take / f["qty"], "kind": "closed"})
                l["qty"] -= take; q -= take
                if l["qty"] == 0: lots[tok].pop(0)
    for tok, ls in lots.items():
        for l in ls:
            b = bid(r, last, tok)
            L.append({"tok": tok, "t_in": l["t"], "qty": l["qty"], "gross": ((b if b is not None else l["px"]) - l["px"]) * l["qty"], "fee": l["fee"], "kind": "open"})
    g = sum(l["gross"] for l in L); fe = sum(l["fee"] for l in L)
    return g - fe, g, fe, L


def show(r, label):
    D = describe(r, label); net, g, fe, L = pnl(r)
    print(f"\n== {label}: {len(r['fills'])} fills, {len(r['funnel'])} frames, net {net:+.3f} gross {g:+.3f} fees {fe:.3f}, fees by fills {sum(f['fee'] for f in r['fills']):.2f}")
    for d in D:
        if d["side"] == "buy":
            print(" ", d["t"], d["tok"][2:], d["qty"], "@", d["px"], "fresh", d["fresh"], "booked %.4f tag %.3f" % (d["booked"], d["tag"]),
                  "LOO gross %s cons %s anchor_err %s dK %s" % tuple(None if d.get(k) is None else round(d[k], 4) for k in ("loo_gross", "loo_cons", "loo_anchor_err", "loo_dK")),
                  "live gross %s" % (None if d.get("live_gross") is None else round(d["live_gross"], 4)),
                  "mk30 %s mk3h %s mk24h %s%s" % tuple([None if d[k] is None else round(d[k], 3) for k in ("m30", "m3h", "m24h")] + ["(clip)" if d["m24h_clip"] else ""]))
        else:
            print(" ", d["t"], d["tok"][2:], "SELL", d["qty"], "@", d["px"], d["fill"]["tag"])
    return D, (net, g, fe, L)


if __name__ == "__main__":
    P = load(sys.argv[1]); DP, pp = show(P, "parent " + sys.argv[1].split("/")[-1])
    for p in sys.argv[2:]:
        V = load(p); DV, pv = show(V, "variant " + p.split("/")[-1])
        key = lambda f: (round(f["ts"], 3), f["inst"], f["side"], f["qty"], f["px"])
        kp, kv = {key(f) for f in P["fills"]}, {key(f) for f in V["fills"]}
        print(" removed:", [(UT(k[0]), k[1][2:], k[2], k[3], k[4]) for k in sorted(kp - kv)])
        print(" added:  ", [(UT(k[0]), k[1][2:], k[2], k[3], k[4]) for k in sorted(kv - kp)])
        def wavg(DD, keyset, inc, lab):
            rows = [d for d in DD if d["side"] == "buy" and ((key(d["fill"]) in keyset) == inc)]
            out = {}
            for k in ("m30", "m3h", "m24h"):
                xs = [(d[k], d["qty"]) for d in rows if d[k] is not None]
                out[k] = None if not xs else round(sum(a * q for a, q in xs) / sum(q for _, q in xs), 4)
            print("  qty-weighted gross markout per contract, %s buys (%d fills, %d contracts):" % (lab, len(rows), sum(d["qty"] for d in rows)), out)
        wavg(DP, kp - kv, True, "REMOVED"); wavg(DP, kp - kv, False, "KEPT")
        print(" kept:   ", len(kp & kv), " net parent %+.3f variant %+.3f delta %+.3f" % (pp[0], pv[0], pv[0] - pp[0]))
    # settled?
    ids = {f["inst"].rsplit(":", 1)[0] for f in P["fills"]}
    print("\nsettled.json entries for the traded markets:", {i: SETTLED.get(i) for i in ids})
