"""P8 W51 evolve measurement: does keying P8-07's ladders by the U:<und>@<close> subject alone (instead of
(event, subject)) add bracket-vs-threshold locks across events (e.g. KXBTC range x KXBTCD above, same close)?
Read-only on data/snaps. Taker both legs at displayed top-of-book size x take_frac 0.5, fee 0.07*p*(1-p)
rounded up per leg-order, kept only if net >= 1c/contract and both legs in [0.03, 0.97] (P8-07's params).
Prints per-snap counts of: U-subjects spanning >1 event, identical-interval collisions across events, and
violations within-event (what P8-07 already sees) vs cross-event only (what the mutant would add)."""
import glob, gzip, json, math, sys, collections
sys.path.insert(0, ".")
from fund.subjects import subject_key
from strategies.p8_arb.p8_ladder_order_m1 import yes_set, inside, disjoint, cover

def fee(px, q):
    return math.ceil(0.07 * q * px * (1 - px) * 100 - 1e-9) / 100.0

def ok(px):
    return px is not None and 0.03 <= px <= 0.97

def pair_viol(a, b):
    (ma, ia), (mb, ib) = a, b
    out = []
    for (ms, iss), (ml, il) in (((ma, ia), (mb, ib)), ((mb, ib), (ma, ia))):
        if ms.get("yb") and ml.get("ya") and ms["yb"] > ml["ya"] and inside(iss, il):
            out.append(("order", ms["yb"] - ml["ya"], [(ml["ya"], ml.get("yas")), (round(1 - ms["yb"], 4), ms.get("ybs"))]))
    if ma.get("yb") and mb.get("yb") and ma["yb"] + mb["yb"] > 1 and disjoint(ia, ib):
        out.append(("disjoint", ma["yb"] + mb["yb"] - 1, [(round(1 - ma["yb"], 4), ma.get("ybs")), (round(1 - mb["yb"], 4), mb.get("ybs"))]))
    if ma.get("ya") and mb.get("ya") and ma["ya"] + mb["ya"] < 1 and cover(ia, ib):
        out.append(("cover", 1 - ma["ya"] - mb["ya"], [(ma["ya"], ma.get("yas")), (mb["ya"], mb.get("yas"))]))
    best = None
    for kind, g, legs in out:
        if not all(ok(px) and sz and sz > 0 for px, sz in legs):
            continue
        q = min(300, *[math.floor(0.5 * sz) for _, sz in legs])
        if q < 1:
            continue
        net = g - sum(fee(px, q) for px, _ in legs) / q
        if net >= 0.01 and (best is None or net > best[1]):
            best = (kind, net, q)
    return best

tot = collections.Counter()
examples = []
for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
    d = json.load(gzip.open(f, "rt"))
    ts = d.get("ts")
    groups = collections.defaultdict(list)
    for m in d["markets"]:
        if m.get("status") not in (None, "active") or not m.get("und"):
            continue
        iv = yes_set(m)
        if iv is None:
            continue
        s = subject_key(m)
        if s.startswith("U:"):
            groups[s].append((m, iv))
    tot["snaps"] += 1
    for s, legs in groups.items():
        evs = {m["event"] for m, _ in legs}
        if len(evs) < 2:
            continue
        tot["multi_event_subjects"] += 1
        byiv = collections.defaultdict(set)
        for m, iv in legs:
            byiv[iv].add(m["event"])
        if any(len(e) > 1 for e in byiv.values()):
            tot["subjects_with_identical_interval_across_events"] += 1
        for i in range(len(legs)):
            for j in range(i + 1, len(legs)):
                v = pair_viol(legs[i], legs[j])
                if v is None:
                    continue
                cross = legs[i][0]["event"] != legs[j][0]["event"]
                tot["viol_cross" if cross else "viol_within"] += 1
                if cross:
                    tot["cross_net_x_q"] += v[1] * v[2]
                    if len(examples) < 12:
                        examples.append((f[-20:], legs[i][0]["id"], legs[j][0]["id"], v[0], round(v[1], 3), v[2]))
print(dict(tot))
for e in examples:
    print(e)
