"""P8-05 (MAKER-811 probe) frozen fill scorer. Quant P8, bell F, 2026-12-25 ~23:5xZ. Read-only on data/. stdlib, `python3 -I`.

Everything here is the rule written into research/ideas/MAKER-811.md (corrected kills a and b, PM stop) BEFORE any P8-05 fill
exists, made executable so nobody improvises it on the day. Nothing is tuned: the constants below are the registered ones.

Unit and markout
  fill row  = one line of data/fills/*.jsonl with bot == "P8-05" and side == "buy" (the bot only buys YES and NO bids).
  held side = the :Y or :N suffix of `inst`. price = `px`, lots = `qty`, fee = `fee`.
  mark frame = the FIRST recorded frame (data/snaps/*/*.json.gz, 30-minute ledger frames) with frame ts > fill ts + MARK_LAG_S
               (the fill is stamped at tick start; quotes are fetched over the next ~120 s, so a frame inside that window
               is not "after the fill").
  mid markout (cents per contract) = 100 * (held-side mid at the mark frame - px); held-side mid = (yb+ya)/2 for Y and
               1 - (yb+ya)/2 for N, using the market's own yb/ya (best bids/asks the recorder saw).
  bid markout (cents) = 100 * (held-side best bid at the mark frame - px) (yb for Y, nb for N): what a seller would get.
  book ticks at fill = round((ya - yb)/tick) in the LAST frame with ts <= fill ts + 150 (the book the quote was posted against);
               cells: 4-6 ticks is the scored cell, anything wider is listed apart (template books), narrower is a bug.
  cluster = (event, mark frame ts); a cluster's value is the sum over its fills of lots * markout; the estimate is
               sum(value)/sum(lots) and the 95% interval is a cluster bootstrap (BOOT draws, seed SEED) of the clusters.
Rules evaluated (all from MAKER-811.md "Corrected kill"):
  early stop  : >= 30 fills over >= 8 clusters in the scored cell and the bootstrap UPPER bound of the mid markout < +0.3c -> RETIRE.
  verdict     : at >= 100 scored fills or on/after 2027-01-14 (whichever first): retire unless mid markout >= +0.7c AND lower bound > -0.5c.
  not a maker : fewer than 30 fills on/after 2027-01-14 -> RETIRE.
  kill (b)    : fills made between 2026-12-25 23:30Z and 2026-12-27 20:00Z are marked at the first frame >= 2026-12-28 01:00Z;
                the mean mid markout below 0 -> one strike (one episode, not a verdict on the family).
  PM stop     : bid-marked P&L of the bot (sum over fills of lots * (bid at the LATEST frame - px) - fees) <= -$40 -> retire (PM stop).
Definitions the blind re-implementation found missing (cross-check on the synthetic fixture matched every number once these were stated):
  constants   : MARK_LAG_S = BOOK_LAG_S = 150 s; BOOT = 4000, SEED = 811 (random.Random; per draw n picks of rng.randrange(n); sorted;
                lower = est[int(0.025*4000)], upper = est[int(0.975*4000) - 1]).
  event       : the market id without its last "-T..." segment (K:KXCOPPERD-26DEC2817-T5.52 -> K:KXCOPPERD-26DEC2817).
  scored fill : a fill whose book at the post time has 4-6 ticks AND that has a mark frame containing its rung; mean, bid markout,
                clusters and the bootstrap use scored fills only, lot-weighted. A fill with no mark frame is "unmarked", one with no
                book frame "no_book" (both counted and printed, never silently dropped). Narrow (< 4 ticks) fills are printed, not scored.
  fee         : `fee` is the row's total dollars. Tick count uses Python round() (4.5 -> 4).
  kill (b)    : lot-weighted mean over freeze fills whose rung is in the reopen frame.
Prints counts first (fills, lots, clusters, events, by book-tick cell), then each rule's status. 0 fills prints "no fills" and exits 0.
Usage: python3 -I research/notes/p8-05-fill-scorer-2026-12-26.py [--selftest]   (selftest scores a synthetic fixture and prints it)
"""
import glob, gzip, json, os, random, sys, time

BOT = "P8-05"
MARK_LAG_S = 150.0
BOOK_LAG_S = 150.0
BOOT, SEED = 4000, 811
CELL = (4, 6)
EARLY_FILLS, EARLY_CLUSTERS, EARLY_UB = 30, 8, 0.3
FULL_FILLS, FULL_MEAN, FULL_LB = 100, 0.7, -0.5
NOT_MAKER = 30
STOP_TS = 1798675200.0          # 2027-01-14T00:00:00Z
FREEZE_FROM = 1798240200.0      # 2026-12-25T23:30:00Z
FREEZE_TO = 1798401600.0        # 2026-12-27T20:00:00Z
REOPEN_MARK = 1798419600.0      # 2026-12-28T01:00:00Z
PM_STOP = -40.0


def split_inst(inst):
    body, side = inst.rsplit(":", 1)
    return body, side            # body = "K:KXCOPPERD-26DEC2817-T5.52"


def event_of(body):
    return body.rsplit("-", 1)[0]


def held_mid(m, side):
    mid = (m["yb"] + m["ya"]) / 2.0
    return mid if side == "Y" else 1.0 - mid


def held_bid(m, side):
    return m["yb"] if side == "Y" else m["nb"]


def load_fills(root="data"):
    rows = []
    for f in sorted(glob.glob(os.path.join(root, "fills", "*.jsonl"))):
        for line in open(f):
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if r.get("bot") == BOT and r.get("side") == "buy":
                rows.append(r)
    return sorted(rows, key=lambda r: r["ts"])


def load_frames(root="data"):
    """[(ts, {market id: market dict})] in time order from the raw 30-minute frames still on disk."""
    out = []
    for f in sorted(glob.glob(os.path.join(root, "snaps", "*", "*.json.gz"))):
        d = json.load(gzip.open(f, "rt"))
        ms = {m["id"]: m for m in d["markets"] if m.get("yb") is not None and m.get("ya") is not None}
        out.append((d["ts"], ms))
    return sorted(out, key=lambda x: x[0])


def first_after(frames, ts):
    for fts, ms in frames:
        if fts > ts:
            return fts, ms
    return None


def last_at_or_before(frames, ts):
    best = None
    for fts, ms in frames:
        if fts <= ts:
            best = (fts, ms)
        else:
            break
    return best


def boot_ci(clusters):
    """clusters: list of (sum lots*markout, lots). Returns (mean, lo, hi) in cents; 95% cluster bootstrap."""
    tl = sum(l for _, l in clusters)
    if not clusters or tl <= 0:
        return None, None, None
    mean = sum(v for v, _ in clusters) / tl
    rng = random.Random(SEED)
    n = len(clusters)
    est = []
    for _ in range(BOOT):
        s = [clusters[rng.randrange(n)] for _ in range(n)]
        l = sum(x[1] for x in s)
        est.append(sum(x[0] for x in s) / l if l > 0 else 0.0)
    est.sort()
    return mean, est[int(0.025 * BOOT)], est[int(0.975 * BOOT) - 1]


def score(fills, frames, now_ts):
    rep = {"fills": len(fills)}
    if not fills:
        return rep
    rows = []
    for r in fills:
        body, side = split_inst(r["inst"])
        mk = first_after(frames, r["ts"] + MARK_LAG_S)
        bk = last_at_or_before(frames, r["ts"] + BOOK_LAG_S)
        row = {"ts": r["ts"], "body": body, "side": side, "lots": float(r["qty"]), "px": float(r["px"]), "fee": float(r.get("fee") or 0.0),
               "event": event_of(body), "ticks": None, "mark_ts": None, "mid_c": None, "bid_c": None}
        if bk and body in bk[1]:
            m = bk[1][body]
            tk = float(m.get("tick") or 0.01)
            row["ticks"] = int(round((m["ya"] - m["yb"]) / tk))
        if mk and body in mk[1]:
            m = mk[1][body]
            row["mark_ts"] = mk[0]
            row["mid_c"] = 100.0 * (held_mid(m, side) - row["px"])
            b = held_bid(m, side)
            row["bid_c"] = None if b is None else 100.0 * (b - row["px"])
        rows.append(row)
    rep["lots"] = sum(r["lots"] for r in rows)
    rep["events"] = len({r["event"] for r in rows})
    rep["unmarked"] = sum(1 for r in rows if r["mid_c"] is None)
    rep["no_book"] = sum(1 for r in rows if r["ticks"] is None)
    cell = [r for r in rows if r["ticks"] is not None and CELL[0] <= r["ticks"] <= CELL[1] and r["mid_c"] is not None]
    wide = [r for r in rows if r["ticks"] is not None and r["ticks"] > CELL[1]]
    narrow = [r for r in rows if r["ticks"] is not None and r["ticks"] < CELL[0]]
    rep["cell_fills"], rep["wide_fills"], rep["narrow_fills"] = len(cell), len(wide), len(narrow)
    cl = {}
    for r in cell:
        k = (r["event"], r["mark_ts"])
        v = cl.setdefault(k, [0.0, 0.0])
        v[0] += r["lots"] * r["mid_c"]
        v[1] += r["lots"]
    clusters = [(v[0], v[1]) for v in cl.values()]
    rep["clusters"] = len(clusters)
    mean, lo, hi = boot_ci(clusters)
    rep["mid_mean"], rep["mid_lo"], rep["mid_hi"] = mean, lo, hi
    bl = [(r["lots"], r["bid_c"]) for r in cell if r["bid_c"] is not None]
    rep["bid_mean"] = (sum(l * c for l, c in bl) / sum(l for l, _ in bl)) if bl else None
    # rules
    st = {}
    n = len(cell)
    st["early_stop"] = ("RETIRE" if (n >= EARLY_FILLS and len(clusters) >= EARLY_CLUSTERS and hi is not None and hi < EARLY_UB)
                        else "not triggered (need %d fills over %d clusters; have %d / %d)" % (EARLY_FILLS, EARLY_CLUSTERS, n, len(clusters)))
    due = n >= FULL_FILLS or now_ts >= STOP_TS
    if not due:
        st["verdict"] = "not due (100 scored fills or 2027-01-14; have %d)" % n
    elif now_ts >= STOP_TS and len(fills) < NOT_MAKER:
        st["verdict"] = "RETIRE: fewer than 30 fills by 2027-01-14 (not a maker)"
    else:
        ok = mean is not None and mean >= FULL_MEAN and lo is not None and lo > FULL_LB
        st["verdict"] = "PASS (keep, still unproven on settlement)" if ok else "RETIRE"
    fz = [r for r in rows if FREEZE_FROM <= r["ts"] <= FREEZE_TO]
    mk = first_after(frames, REOPEN_MARK - 1e-6)
    if now_ts < REOPEN_MARK or mk is None:
        st["kill_b"] = "not scorable yet (needs a frame at or after 2026-12-28 01:00Z); freeze fills so far: %d" % len(fz)
    elif not fz:
        st["kill_b"] = "no freeze fills (cannot be scored; not a strike)"
    else:
        tot = lots = 0.0
        for r in fz:
            m = mk[1].get(r["body"])
            if m is None:
                continue
            tot += r["lots"] * 100.0 * (held_mid(m, r["side"]) - r["px"])
            lots += r["lots"]
        st["kill_b"] = ("no freeze fill marked (rung gone from the frame)" if lots == 0 else
                        "mean mid markout %.3fc over %d lots -> %s" % (tot / lots, lots, "ONE STRIKE" if tot / lots < 0 else "no strike"))
    last = frames[-1][1] if frames else {}
    pnl = 0.0
    miss = 0
    for r in rows:
        m = last.get(r["body"])
        if m is None or held_bid(m, r["side"]) is None:
            miss += 1
            continue
        pnl += r["lots"] * (held_bid(m, r["side"]) - r["px"]) - r["fee"]
    rep["bid_pnl"], rep["bid_pnl_missing_rungs"] = pnl, miss
    st["pm_stop"] = "RETIRE (PM stop)" if pnl <= PM_STOP else "not triggered"
    rep["rules"] = st
    return rep


def show(rep):
    if rep["fills"] == 0:
        print("no fills")
        return
    for k in ("fills", "lots", "events", "cell_fills", "wide_fills", "narrow_fills", "clusters", "unmarked", "no_book"):
        print("%-14s %s" % (k, rep.get(k)))
    f = lambda x: "n/a" if x is None else "%+.3f" % x
    print("mid markout    %sc  95%% cluster CI [%s, %s]   bid markout %sc" % (f(rep["mid_mean"]), f(rep["mid_lo"]), f(rep["mid_hi"]), f(rep["bid_mean"])))
    print("bid-marked P&L $%.2f (%d fills' rungs missing from the latest frame)" % (rep["bid_pnl"], rep["bid_pnl_missing_rungs"]))
    for k, v in rep["rules"].items():
        print("%-14s %s" % (k, v))


def fixture():
    """Synthetic: 3 events, 40 fills, 4-tick books; the mid drifts +1c for events A/B and -0.5c for C. Deterministic."""
    t0 = 1798245000.0
    frames, fills = [], []
    evs = ["K:KXA-26DEC2817", "K:KXB-26DEC2817", "K:KXC-26DEC2817"]
    drift = {evs[0]: 0.01, evs[1]: 0.01, evs[2]: -0.005}
    for i in range(12):
        ts = t0 + 1800.0 * i
        ms = {}
        for e in evs:
            for j, k in enumerate(("T1", "T2")):
                mid = 0.50 + 0.02 * j + drift[e] * i / 4.0
                ms["%s-%s" % (e, k)] = {"id": "%s-%s" % (e, k), "yb": round(mid - 0.02, 4), "ya": round(mid + 0.02, 4),
                                        "nb": round(1 - mid - 0.02, 4), "na": round(1 - mid + 0.02, 4), "tick": 0.01}
        frames.append((ts, ms))
    n = 0
    for i in range(1, 9):
        for e in evs:
            for j, k in enumerate(("T1", "T2")):
                if (i + j) % 2 and n < 40:
                    mid0 = 0.50 + 0.02 * j + drift[e] * (i - 1) / 4.0
                    side = "Y" if (i + j) % 4 == 1 else "N"
                    px = round((mid0 - 0.01) if side == "Y" else (1 - mid0 - 0.01), 4)
                    fills.append({"ts": t0 + 1800.0 * (i - 1) + 600.0, "bot": BOT, "side": "buy", "inst": "%s-%s:%s" % (e, k, side),
                                  "qty": 10, "px": px, "fee": 0.0})
                    n += 1
    return fills, frames


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        fl, fr = fixture()
        rep = score(fl, fr, fr[-1][0])
        show(rep)
        print(json.dumps({k: (round(v, 6) if isinstance(v, float) else v) for k, v in rep.items() if k != "rules"}, sort_keys=True))
    else:
        fills = load_fills()
        frames = load_frames()
        show(score(fills, frames, time.time()))
