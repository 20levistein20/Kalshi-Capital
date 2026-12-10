# P2 same-level overlap audit (LESSONS ## P5-01; ops/requests/CRO-maker-priority.md). Read-only, stdlib only.
# Usage:  python3 pods/P2/research/overlap_audit.py <bare clone of the data branch> [--step N] [--roster fund/roster.json]
#   e.g.  git clone --bare --single-branch -b data <repo> dh && python3 pods/P2/research/overlap_audit.py dh
# Reads every data-branch commit (or every Nth with --step): health.json (tick ts, tick no.) and accounts/*.json (resting
# orders, positions, mem). Fills come from fills/*.jsonl at the newest commit. Nothing is written.
# Cells: an order is normalised to its YES-book side, so buy Y@p and sell N@(1-p) are one YES bid at p, and buy N@q and
# sell Y@(1-q) are one YES ask at 1-q (the broker hits both with the same prints; print_left is keyed per print).
# Engine priority (engine/runner.py:363-364): accounts sorted by min(o["ts"]) over ALL their resting orders; ties keep roster
# order (fund/roster.json). The engine ticks every 120 s but the ledger commits about every 3rd tick, so the census (sec. 1)
# sees one tick in three, and a fill's pre-state is the last commit before it: exact only for the first tick after a commit.
# Queue priority (what a real book does): better YES price first; same price -> earlier placement (first commit an order id
# was seen; "ts" is overwritten by process_resting, broker.py:384, so it is not placement time).
import json, subprocess, sys, collections, math, bisect, time

P2_LIVE = ("P2-03", "P2-04", "P2-05", "P2-06")
POD_CAP = 100_000.0          # fund/risk.py POD_START_CAPITAL; per-market cap = 0.5% of pod capital (MAX_MARKET_LOSS_FRAC)
MKT_FRAC = 0.005


def args():
    a = sys.argv[1:]
    if not a or a[0].startswith("-"):
        sys.exit(__doc__ or "usage: overlap_audit.py <data bare clone> [--step N] [--roster fund/roster.json]")
    o = {"dh": a[0], "step": 1, "roster": "fund/roster.json"}
    for i, x in enumerate(a):
        if x == "--step":
            o["step"] = int(a[i + 1])
        if x == "--roster":
            o["roster"] = a[i + 1]
    return o


O = args()
DH = O["dh"]


class Cat:
    def __init__(self):
        self.p = subprocess.Popen(["git", "-C", DH, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def get(self, spec):
        self.p.stdin.write((spec + "\n").encode())
        self.p.stdin.flush()
        hdr = self.p.stdout.readline().split()
        if hdr[-1] == b"missing":
            return None
        n = int(hdr[2])
        b = self.p.stdout.read(n)
        self.p.stdout.read(1)
        return b


def git(*a):
    return subprocess.run(["git", "-C", DH, *a], capture_output=True, text=True).stdout


def cell_of(inst, side, px):
    """(market id, 'bid'|'ask', YES price) for an order or fill."""
    mid, tok = inst.rsplit(":", 1)
    if (side == "buy") == (tok == "Y"):
        bs = "bid"
        yp = px if tok == "Y" else 1.0 - px
    else:
        bs = "ask"
        yp = px if tok == "Y" else 1.0 - px
    return mid, bs, round(yp, 4)


def better(bs, a, b):
    """True if YES price a is strictly better (closer to the touch, ahead in a real queue) than b on side bs."""
    return a > b + 1e-9 if bs == "bid" else a < b - 1e-9


def worst(legs):
    """Binary worst-case loss of legs [(tok 'Y'|'N', qty, cost)] on one market."""
    c = sum(l[2] for l in legs)
    return max(0.0, c - sum(l[1] for l in legs if l[0] == "Y"), c - sum(l[1] for l in legs if l[0] == "N"))


roster = [b["id"] for b in json.load(open(O["roster"]))["bots"]]
RANK = {b: i for i, b in enumerate(roster)}
cat = Cat()
commits = [l.split() for l in git("log", "--reverse", "--format=%H %ct", "data").splitlines()]
idx_all = list(range(len(commits)))
sample = set(idx_all[::O["step"]])
snaps = []          # per commit: dict(ts, tick, acc={bot: {...}})
first_seen = {}     # (bot, order id) -> health ts of first commit where seen
for i, (h, ct) in enumerate(commits):
    hb = cat.get(f"{h}:health.json")
    hj = json.loads(hb) if hb else {}
    names = [n.split("/")[-1][:-5] for n in git("ls-tree", "--name-only", h, "accounts/").split()]
    acc = {}
    for b in names:
        raw = cat.get(f"{h}:accounts/{b}.json")
        if not raw:
            continue
        d = json.loads(raw)
        orders = []
        for o in d.get("orders") or []:
            mid, bs, yp = cell_of(o["inst"], o["side"], o["limit"])
            first_seen.setdefault((b, o["id"]), hj.get("ts", float(ct)))
            cost = o["qty"] * o["limit"] + o.get("fee_est", 0.0) if o["side"] == "buy" else 0.0
            orders.append({"id": o["id"], "mid": mid, "bs": bs, "yp": yp, "qty": o["qty"], "ts": o["ts"], "side": o["side"],
                           "tok": o["inst"][-1], "lim": o["limit"], "cost": cost, "fair": o.get("fair"),
                           "qa": o.get("q_ahead", 0.0) or 0.0,
                           "ev": (o.get("mm") or {}).get("event")})
        pos = collections.defaultdict(list)
        for tok, p in (d.get("pos") or {}).items():
            if p.get("q", 0) > 1e-9:
                pos[tok.rsplit(":", 1)[0]].append((tok[-1], p["q"], p["q"] * p["avg"] + (p.get("fee") or 0.0)))
        mem = d.get("mem") or {}
        acc[b] = {"pod": d.get("pod") or b[:2], "parent": d.get("parent"), "orders": orders, "pos": pos,
                  "key": min([o["ts"] for o in d.get("orders") or []] or [math.inf]),
                  "mem": {k: mem.get(k) for k in ("fade", "hold")} if b in ("P2-03", "P2-04", "P2-05") else {}}
    snaps.append({"ts": hj.get("ts", float(ct)), "tick": hj.get("tick"), "acc": acc, "iso": hj.get("iso", "")})
print(f"commits read {len(commits)} ({snaps[0]['iso']} -> {snaps[-1]['iso']}), sampled every {O['step']} -> {len(sample)}")


def prio(acc, a, b):
    """Engine order: True if account a is processed before b."""
    return (acc[a]["key"], RANK.get(a, 999)) < (acc[b]["key"], RANK.get(b, 999))


def rel(acc, a, b):
    pa, pb = acc[a].get("parent"), acc[b].get("parent")
    if pa == b or pb == a:
        return "parent/mutant"
    if pa and pa == pb:
        return "siblings"
    return "same pod, independent" if acc[a]["pod"] == acc[b]["pod"] else "cross-pod, independent"


def series(mid):
    return mid.split(":", 1)[-1].split("-")[0]


# ---------------------------------------------------------------- 1. resting overlap census
tot = collections.Counter()
lvl = collections.Counter()
ahd = collections.Counter()
lvl_x = collections.Counter()      # cross-pod at-level
lvl_prio = collections.Counter()   # at-level order-commits where the P2 bot is processed first vs every at-level rival
pair_lvl = collections.Counter()
pair_ahd = collections.Counter()
pair_mk = collections.defaultdict(set)
pair_mkt = collections.Counter()   # same market, any side or price
pair_rel = {}
pair_first = collections.defaultdict(lambda: [None, None])
exposure = {}                      # (P2 bot, other, mid) -> max combined worst loss and per-pod parts
for i in sorted(sample):
    s = snaps[i]
    acc = s["acc"]
    book = collections.defaultdict(list)
    for b, a in acc.items():
        for o in a["orders"]:
            book[(o["mid"], o["bs"])].append((b, o))
    for b in P2_LIVE:
        if b not in acc:
            continue
        for o in acc[b]["orders"]:
            tot[b] += 1
            rivals = [(x, r) for x, r in book[(o["mid"], o["bs"])] if x != b]
            at = {x for x, r in rivals if abs(r["yp"] - o["yp"]) < 1e-6}
            ah = {x for x, r in rivals if better(o["bs"], r["yp"], o["yp"])}
            if at:
                lvl[b] += 1
                lvl_x[b] += any(acc[x]["pod"] != acc[b]["pod"] for x in at)
                lvl_prio[b] += all(prio(acc, b, x) for x in at)
            if ah:
                ahd[b] += 1
            for x in at | ah:
                k = (b, x)
                pair_rel[k] = rel(acc, b, x)
                pair_mk[k].add(series(o["mid"]))
                if pair_first[k][0] is None:
                    pair_first[k][0] = s["iso"][5:16]
                pair_first[k][1] = s["iso"][5:16]
            for x in at:
                pair_lvl[(b, x)] += 1
                if acc[x]["pod"] != acc[b]["pod"]:
                    pods = collections.defaultdict(list)
                    for y, a in acc.items():
                        if a["pod"] in (acc[b]["pod"], acc[x]["pod"]):
                            pods[a["pod"]] += [(r["tok"], r["qty"], r["cost"]) for r in a["orders"]
                                               if r["mid"] == o["mid"] and r["side"] == "buy"] + a["pos"].get(o["mid"], [])
                    wl = {p: worst(l) for p, l in pods.items()}
                    comb = worst([l for p in pods for l in pods[p]])
                    k3 = (b, x, o["mid"])
                    if k3 not in exposure or comb > exposure[k3][0]:
                        exposure[k3] = (comb, wl.get(acc[b]["pod"], 0.0), wl.get(acc[x]["pod"], 0.0), s["iso"][5:16])
            for x in ah:
                pair_ahd[(b, x)] += 1
            for x in {y for y, a in acc.items() if y != b and any(r["mid"] == o["mid"] for r in a["orders"])}:
                pair_mkt[(b, x)] += 1

print("\n## 1. Resting order-commits per P2 bot (cell = market + YES-book side + YES price)")
print("bot    order-commits  at-level shared  of which cross-pod  P2 first in engine (all at-level rivals)  rival ahead (better px)")
for b in P2_LIVE:
    n = max(tot[b], 1)
    print(f"{b}  {tot[b]:>13}  {lvl[b]:>6} ({lvl[b]/n:5.1%})  {lvl_x[b]:>8} ({lvl_x[b]/n:5.1%})  "
          f"{lvl_prio[b]:>6} of {lvl[b]:<6}  {ahd[b]:>10} ({ahd[b]/n:5.1%})")
print("\nsame market, any side or price (P2 order-commits): " +
      ", ".join(f"{k[0]}~{k[1]} {v}" for k, v in sorted(pair_mkt.items(), key=lambda kv: -kv[1])))
print("\npairs (P2 bot, rival): at-level / ahead order-commits, relation, series, first..last seen")
for k in sorted(set(pair_lvl) | set(pair_ahd), key=lambda k: (k[0], -pair_lvl[k], -pair_ahd[k])):
    print(f"  {k[0]} ~ {k[1]:6} at {pair_lvl[k]:>4} ahead {pair_ahd[k]:>4}  {pair_rel[k]:24} "
          f"{','.join(sorted(pair_mk[k]))}  {pair_first[k][0]}..{pair_first[k][1]}")

# ---------------------------------------------------------------- 2. fills: splits and one-sided prints
head = commits[-1][0]
fills = []
for f in sorted(git("ls-tree", "--name-only", head, "fills/").split()):
    fills += [json.loads(l) for l in (cat.get(f"{head}:{f}") or b"").decode().splitlines() if l.strip()]
mk = [f for f in fills if f.get("maker") and f.get("side") in ("buy", "sell")]
HTS = [s["ts"] for s in snaps]


def pre_state(ts):
    """(index of the last commit before this fill's tick, exact?). Commits hold every ~3rd 120-s engine tick, so the state
    the tick started from is observed only when the fill tick is the first one after a commit (gap <= 180 s)."""
    j = bisect.bisect_left(HTS, ts - 1.0) - 1
    if j < 0:
        return None, False
    return j, ts - HTS[j] <= 180.0


byt = collections.defaultdict(lambda: collections.defaultdict(float))   # fill ts -> (bot, mid, bs, yp) -> qty
pre = {}
unmatched, p2_mk, p2_found = 0, 0, 0
for f in mk:
    t = round(f["ts"], 3)
    j, exact = pre_state(f["ts"])
    if j is None:
        unmatched += 1
        continue
    pre[t] = (j, exact)
    mid, bs, yp = cell_of(f["inst"], f["side"], f["px"])
    byt[t][(f["bot"], mid, bs, yp)] += f["qty"]
    if f["bot"] in P2_LIVE:
        p2_mk += 1
        p2_found += any(o["mid"] == mid and o["bs"] == bs and abs(o["yp"] - yp) < 1e-6
                        for o in snaps[j]["acc"].get(f["bot"], {}).get("orders", []))
print(f"\n## 2. Maker fills: {len(mk)} fund-wide, {sum(1 for f in mk if f['bot'] in P2_LIVE)} by P2 live bots; "
      f"{unmatched} before the first commit; P2 fills whose cell rested in the last commit before the fill {p2_found}/{p2_mk}; "
      f"fill ticks {len(byt)}, of which first-after-commit (exact pre-state) {sum(1 for t in byt if pre[t][1])}")
same = collections.defaultdict(dict)


def iso(t):
    return time.strftime("%m-%dT%H:%M:%S", time.gmtime(t))


for k, d in byt.items():
    for (b, mid, bs, yp), q in d.items():
        same[(k, mid, bs, yp)][b] = q
print("same tick + same cell maker fills involving a P2 bot and another account:")
n_split = 0
for (k, mid, bs, yp), d in sorted(same.items()):
    if len(d) > 1 and any(b in P2_LIVE for b in d):
        n_split += 1
        acc = snaps[pre[k][0]]["acc"]
        order = sorted(d, key=lambda b: (acc.get(b, {}).get("key", math.inf), RANK.get(b, 999)))
        print(f"  {iso(k)} {mid[2:]} {bs}@{yp:.2f}  " + "  ".join(f"{b} {d[b]:g}" for b in order) +
              f"  (engine order {' > '.join(order)}{'' if pre[k][1] else ', keys from a commit 2-3 ticks earlier'})")
print(f"  total {n_split}")

print("\nprints on a market side where a P2 bot and another account both rested (last commit before the fill) and at least "
      "one of them filled.\n  [exact] = the commit is the tick right before the fill; [approx] = 1-2 unobserved ticks between.\n"
      "  Queue = better YES price first, then earlier placement (first commit the order id was seen; same commit = tie). 'queue broken' = an account behind in the queue filled while one "
      "ahead of it\n  (better price, or same price, earlier, no more q_ahead) was not filled in full; 'by key' = the engine key put the "
      "later one first.")
ev_n = collections.Counter()
for k in sorted(byt):
    acc = snaps[pre[k][0]]["acc"]
    book = collections.defaultdict(list)
    for b, a in acc.items():
        for o in a["orders"]:
            book[(o["mid"], o["bs"])].append((b, o))
    filled = collections.defaultdict(list)
    for (b, mid, bs, yp), q in byt[k].items():
        filled[(b, mid, bs)].append((yp, q))
    for (mid, bs), rs in sorted(book.items()):
        bots = sorted({b for b, _ in rs})
        if len(bots) < 2 or not any(b in P2_LIVE for b in bots) or not any(filled.get((b, mid, bs)) for b in bots):
            continue
        best = {}
        for b, o in rs:
            if b not in best or better(bs, o["yp"], best[b]["yp"]) or \
                    (abs(o["yp"] - best[b]["yp"]) < 1e-6 and first_seen[(b, o["id"])] < first_seen[(b, best[b]["id"])]):
                best[b] = o
        eng = sorted(bots, key=lambda b: (acc[b]["key"], RANK.get(b, 999)))
        que = sorted(bots, key=lambda b: (-best[b]["yp"] if bs == "bid" else best[b]["yp"], first_seen[(b, best[b]["id"])]))
        got = {b: sum(q for _, q in filled.get((b, mid, bs), [])) for b in bots}
        stale = any(abs(yp - best[b]["yp"]) > 1e-6 for b in bots for yp, _ in filled.get((b, mid, bs), []))
        kind = "split" if sum(1 for b in bots if got[b] > 0) > 1 else "one-sided"
        broken = by_key = tie_key = False
        for i, x in enumerate(que):
            for y in que[i + 1:]:
                same_lv = abs(best[x]["yp"] - best[y]["yp"]) < 1e-6
                tie = same_lv and abs(first_seen[(x, best[x]["id"])] - first_seen[(y, best[y]["id"])]) < 1.0
                if tie:             # both first seen in the same commit: real placement order unknown
                    hi, lo = (x, y) if got[x] >= got[y] else (y, x)
                    if got[hi] > got[lo] and got[lo] < best[lo]["qty"] - 1e-9 and eng.index(hi) < eng.index(lo):
                        tie_key = True
                    continue
                ahead_ok = better(bs, best[x]["yp"], best[y]["yp"]) or best[x]["qa"] <= best[y]["qa"] + 1e-9
                if got[y] > 0 and got[x] < best[x]["qty"] - 1e-9 and ahead_ok:
                    broken = True
                    by_key = by_key or eng.index(y) < eng.index(x)
        verdict = ("queue broken by key" if by_key else ("queue broken (not key)" if broken else
                   ("placement tie decided by key" if tie_key else "queue respected")))
        if stale:
            verdict = "stale pre-state (a fill price is not a resting price); not judged"
        ex = "exact" if pre[k][1] else "approx"
        ev_n[(ex, kind, verdict)] += 1
        p2_got = sum(got[b] for b in bots if b in P2_LIVE)
        print(f"  {iso(k)} [{ex}] {mid[2:]} {bs}: " +
              "  ".join(f"{b} rest {best[b]['yp']:.2f}x{best[b]['qty']:g} qa{best[b]['qa']:g} seen {iso(first_seen[(b, best[b]['id'])])[6:11]} filled " +
                        ("+".join(f"{q:g}@{yp:.2f}" for yp, q in filled.get((b, mid, bs), [])) or "0") for b in que) +
              f" | engine {'>'.join(eng)} | {kind}; {verdict}; P2 {p2_got:g} other {sum(got.values()) - p2_got:g}")
print("  tally: " + "; ".join(f"{k[0]} {k[1]} {k[2]}: {v}" for k, v in sorted(ev_n.items())))

# ---------------------------------------------------------------- 3. exposure on shared cross-pod cells
print(f"\n## 3. Cross-pod shared cells: max combined fund worst-case loss on that market (resting buys + positions), "
      f"per-pod cap {MKT_FRAC:.1%} x ${POD_CAP:,.0f} = ${MKT_FRAC * POD_CAP:,.0f}")
for (b, x, mid), (comb, wb, wx, when) in sorted(exposure.items(), key=lambda kv: -kv[1][0]):
    print(f"  {mid[2:]:32} {b}+{x}: P2 pod ${wb:,.2f}  {x[:2]} pod ${wx:,.2f}  fund ${comb:,.2f} "
          f"({comb / (MKT_FRAC * POD_CAP):.0%} of one pod cap) at {when}")
if not exposure:
    print("  none")

# ---------------------------------------------------------------- 4. pre-registered mutants: same levels as the parent?
print("\n## 4. Would the mutant quote the parent's level? (per parent order-commit, fade state from the parent's mem)")


def active(memd, key, tick):
    v = (memd or {}).get(key)
    return isinstance(v, (int, float)) and tick is not None and v > tick


def fl(x):
    return math.floor(x * 100 + 1e-9) / 100


def ce(x):
    return math.ceil(x * 100 - 1e-9) / 100


# P2-03: bid = floor(mid - lean - 0.015 - fade_b), ask = ceil(mid - lean + ask_off + fade_a); order fair = mid - lean.
for name, lean_m, ask_m in (("halve-lean (lean 0.01->0.005)", 0.005, 0.01), ("W51 ask_off 0.01->0.02", 0.01, 0.02)):
    n = rep = same_n = 0
    for i in sorted(sample):
        s = snaps[i]
        a = s["acc"].get("P2-03")
        if not a:
            continue
        for o in a["orders"]:
            if o["fair"] is None:
                continue
            m = o["fair"] + 0.01
            fb = 0.01 if active(a["mem"].get("fade"), o["mid"] + "|b", s["tick"]) else 0.0
            fa = 0.01 if active(a["mem"].get("fade"), o["mid"] + "|a", s["tick"]) else 0.0
            par = fl(m - 0.01 - 0.015 - fb) if o["bs"] == "bid" else ce(m - 0.01 + 0.01 + fa)
            mut = fl(m - lean_m - 0.015 - fb) if o["bs"] == "bid" else ce(m - lean_m + ask_m + fa)
            n += 1
            if abs(par - o["yp"]) < 1e-6:
                rep += 1
                same_n += abs(mut - par) < 1e-6
    print(f"P2-03 {name}: {n} order-commits, parent formula reproduces the resting price on {rep}; "
          f"mutant at the same level on {same_n}/{rep} ({same_n / max(rep, 1):.0%})")

# P2-05: bid = floor(min(touch+imp, f - offset - fade_b)); a 2c offset moves the quote only when the fair term binds.
n = fb_n = ok = 0
for i in sorted(sample):
    s = snaps[i]
    a = s["acc"].get("P2-05")
    if not a:
        continue
    for o in a["orders"]:
        if o["fair"] is None:
            continue
        f = o["fair"]
        if o["bs"] == "bid":
            fd = 0.01 if active(a["mem"].get("fade"), o["mid"] + "|b", s["tick"]) else 0.0
            cap = fl(f - 0.01 - fd)
            bound = abs(o["yp"] - cap) < 1e-6
            ok += o["yp"] <= cap + 1e-6
        else:
            fd = 0.01 if active(a["mem"].get("fade"), o["mid"] + "|a", s["tick"]) else 0.0
            cap = ce(f + 0.01 + fd)
            bound = abs(o["yp"] - cap) < 1e-6
            ok += o["yp"] >= cap - 1e-6
        n += 1
        fb_n += bound
print(f"P2-05 2c-offset (offset 0.01->0.02): {n} order-commits, {ok} consistent with the fair cap; fair-bound (mutant moves 1c "
      f"away) {fb_n}, touch-bound (mutant at the SAME level) {n - fb_n} ({(n - fb_n) / max(n, 1):.0%})")

# P2-04 m1: holds are never extended while active. Rebuild the m1 hold expiries from the parent's arm events.
m1 = {}
prev = {}
n = diff_fade = 0
evt_only = 0
p04_commits = 0
for i, s in enumerate(snaps):
    a = s["acc"].get("P2-04")
    if not a or s["tick"] is None:
        continue
    cur = {k: v for k, v in (a["mem"].get("hold") or {}).items() if isinstance(v, (int, float))}
    for k, v in cur.items():
        if v > prev.get(k, -1):                       # an arm (fresh or re-arm) at this commit
            if m1.get(k, -1) <= s["tick"]:
                m1[k] = v
    prev = cur
    if i not in sample:
        continue
    p04_commits += 1
    held_par = {k for k, v in cur.items() if v > s["tick"] and k.startswith("E|")}
    held_m1 = {k for k, v in m1.items() if v > s["tick"] and k.startswith("E|")}
    evt_only += bool(held_par - held_m1)
    for o in a["orders"]:
        n += 1
        diff_fade += active(cur, o["mid"], s["tick"]) and not active(m1, o["mid"], s["tick"])
print(f"P2-04 m1 (no re-arm while held): {n} parent order-commits; m1 fade differs (1c tighter) on {diff_fade}, SAME level on "
      f"{n - diff_fade} ({(n - diff_fade) / max(n, 1):.0%}); commits where an event hold is parent-only (m1 quotes alone) "
      f"{evt_only}/{p04_commits}")

# p2_index_tail_no (bench): does any live account rest on its series, and on its cells (YES ask = NO bid, YES 3-12c)?
idx = collections.Counter()
band = collections.Counter()
rng = {}
for i in sorted(sample):
    for b, a in snaps[i]["acc"].items():
        for o in a["orders"]:
            if series(o["mid"]) in ("KXINXU", "KXNASDAQ100U"):
                idx[(b, o["bs"])] += 1
                rng.setdefault((b, o["bs"]), []).append(o["yp"])
                band[b] += o["bs"] == "ask" and 0.03 - 1e-9 <= o["yp"] <= 0.12 + 1e-9
print(f"p2_index_tail_no series KXINXU/KXNASDAQ100U, resting order-commits by account/side: "
      f"{ {f'{k[0]} {k[1]}': v for k, v in sorted(idx.items())} or 0}; of which YES ask 3-12c (its NO-bid band): {dict(band)}; "
      f"YES price range " + ", ".join(f"{k[0]} {k[1]} {min(v):.2f}-{max(v):.2f}" for k, v in sorted(rng.items())))

# per market-tick: does the mutant share at least one level with the parent on that strike?
print("per (commit, market) for the P2-03 and P2-05 variants above: all levels same / mixed / all different")
for name, bot, fn in (("P2-03 halve-lean", "P2-03", lambda o, m, fb, fa: (fl(m - 0.005 - 0.015 - fb), ce(m - 0.005 + 0.01 + fa))),
                      ("P2-03 ask_off 0.02", "P2-03", lambda o, m, fb, fa: (fl(m - 0.01 - 0.015 - fb), ce(m - 0.01 + 0.02 + fa))),
                      ("P2-05 2c-offset", "P2-05", None)):
    per = collections.Counter()
    for i in sorted(sample):
        s = snaps[i]
        a = s["acc"].get(bot)
        if not a:
            continue
        flags = collections.defaultdict(list)
        for o in a["orders"]:
            if o["fair"] is None:
                continue
            fb = 0.01 if active(a["mem"].get("fade"), o["mid"] + "|b", s["tick"]) else 0.0
            fa = 0.01 if active(a["mem"].get("fade"), o["mid"] + "|a", s["tick"]) else 0.0
            if fn:
                m = o["fair"] + 0.01
                if abs((fl(m - 0.025 - fb) if o["bs"] == "bid" else ce(m + fa)) - o["yp"]) > 1e-6:
                    continue                                         # parent formula does not reproduce it (see above)
                mb, ma = fn(o, m, fb, fa)
                mut = mb if o["bs"] == "bid" else ma
                flags[o["mid"]].append(abs(mut - o["yp"]) < 1e-6)
            else:
                cap = fl(o["fair"] - 0.01 - fb) if o["bs"] == "bid" else ce(o["fair"] + 0.01 + fa)
                flags[o["mid"]].append(abs(o["yp"] - cap) > 1e-6)      # touch-bound -> mutant at the same level
        for v in flags.values():
            per["all same" if all(v) else ("all different" if not any(v) else "mixed")] += 1
    n = sum(per.values())
    print(f"  {name}: {n} market-commits: " + ", ".join(f"{k} {per[k]} ({per[k] / max(n, 1):.0%})"
                                                    for k in ("all same", "mixed", "all different")))
