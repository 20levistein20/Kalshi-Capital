"""Live data for one tick, in universe tiers:
  1  held and resting markets      re-quoted every fast tick, with top-5 depth
  2  markets a bot asked to watch  re-quoted every fast tick, with top-5 depth
  3  full scan by series in pod-mandate priority, then close-time windows   every 15 min
  4  discovery of far-dated markets (and new listings, flagged `new`)       daily
plus the trade tape since the previous tick (fills maker orders; feeds the recorder) and keyless
external feeds on slow ticks. Returns a snapshot in the same shape sims and replays use.
"""
from __future__ import annotations

import time

from .adapters import ext as ext_mod
from .adapters import kalshi
from .adapters import perps as perps_mod
from .http import BUCKET, http_json
from .store import read_json, write_json


def _cached(path, now, every, fn, default):
    c = read_json(path, None)
    if c is None or now - c.get("ts", 0) > every:
        try:
            v = fn()
            if v:
                c = {"ts": now, "v": v}
                write_json(path, c)
        except Exception:
            pass
    return (c or {}).get("v", default)


# ---------------------------------------------------------------------------------------------------------
# Recorder slot plan (pure: no network, no clock). On slow ticks every recorder target costs at least one
# per-market trade-print GET, and the same ranking feeds the episode recorder (engine/recorder.py).
#
#   targets = held/resting/watched (never displaced)
#           + reserved ladder rungs (every active, two-sided, non-stale rung of a reserved series with a mid
#             inside [reserve_min_mid, 1 - reserve_min_mid], whatever its vol24; at most reserve_max, shared
#             out round-robin across series nearest-the-money first, so one deep ladder cannot starve the rest)
#           + the rest by vol24, series in recorder.deprioritise_prefixes (dead KXHORMUZ*, state CD ladders) last.
#
# Request cost (see config recorder._doc): per slow tick about 146 sequential series-page GETs (86 mandate
# series + up to 60 prefix series) + ~24 depth/perps GETs + ~1.1 GET per recorder target. Measured on the data
# branch (data/ticks.jsonl, last 38 slow ticks at 160 targets): 95 s mean, 110 s max inside the 120 s fast step
# (scripts/loop.py sleeps step - elapsed), i.e. about 0.27 s per GET wall-clock, latency bound at ~3.7 req/s.
# engine/http.py BUCKET (universe.rate_per_s 12/s) is not the limit; the 120 s step is. 180 targets add about
# 20 x 1.1 x 0.27 = 6 s (max ~116 s), so recorder.trade_deadline_s stops recorder-only fetches (never the
# held ones, which come first) once the tick is that old, and stats.recorder_slots says how many it skipped.
# The per-market trade GETs run on recorder.trade_workers threads (fetch_trade_prints); max_markets/reserve_max stay
# at 180/150 until the parallel fetch_ms is measured live (config recorder._raise_doc says when to raise them).
# ---------------------------------------------------------------------------------------------------------
DEFAULT_RESERVE_PODS = ("P1", "P3", "P4", "P6", "P7", "P8")


def reserved_series(cfg):
    """The set of series whose rungs get recorder slots regardless of vol24 (empty: reservation off)."""
    rc = cfg.get("recorder") or {}
    spec = rc.get("reserve_series")
    if not spec:
        return set()
    if spec == "auto":
        sbp = (cfg.get("universe") or {}).get("series_by_pod") or {}
        out = {s for p in rc.get("reserve_pods", DEFAULT_RESERVE_PODS) for s in sbp.get(p, [])}
    else:
        out = set(spec)
    out |= set(rc.get("reserve_extra") or [])
    excl = tuple(rc.get("reserve_exclude_prefixes") or ())
    return {s for s in out if not (excl and s.startswith(excl))}


def _series_rank(cfg):
    """Series in pod-priority order (the order engine/adapters/kalshi.py scans them)."""
    u = cfg.get("universe") or {}
    sbp = u.get("series_by_pod") or {}
    rank = {}
    for pod in u.get("pod_priority") or sorted(sbp):
        for s in sbp.get(pod, []):
            rank.setdefault(s, len(rank))
    return rank


def rung_ok(m, cfg):
    """An active, non-stale, two-sided rung with a mid inside the band: the rungs worth a reserved slot."""
    if m.get("stale") or m.get("status", "active") != "active":
        return False
    yb, ya = m.get("yb"), m.get("ya")
    if yb is None or ya is None:
        return False
    lo = float((cfg.get("recorder") or {}).get("reserve_min_mid", 0.03))
    return lo <= (yb + ya) / 2.0 <= 1.0 - lo


def plan_recorder(markets, cfg, held=()):
    """(ordered target ids, info) for the recorder on a slow tick. Pure and deterministic.

    held: ids that must come first and are never displaced (held, resting, watched), in priority order;
    ids not among `markets` are ignored. info: counts per tier and how many eligible rungs the cap shut out."""
    rc = cfg.get("recorder") or {}
    mx_n = int(rc.get("max_markets", 150))
    by_id = {m["id"]: m for m in markets}
    first = [h for h in dict.fromkeys(held) if h in by_id]
    taken = set(first)
    limit = max(mx_n, len(first))
    res_set = reserved_series(cfg)
    elig = [m for m in markets if m.get("series") in res_set and m["id"] not in taken and rung_ok(m, cfg)]
    cap = min(int(rc.get("reserve_max", limit)), max(0, limit - len(first)))
    rank = _series_rank(cfg)
    by_series = {}
    for m in elig:
        by_series.setdefault(m["series"], []).append(m)
    queues = []
    for sr in sorted(by_series, key=lambda x: (rank.get(x, 10 ** 6), x)):
        queues.append(sorted(by_series[sr], key=lambda m: (abs((m["yb"] + m["ya"]) / 2.0 - 0.5), m.get("close") or 0, m["id"])))
    reserved = []
    for i in range(max((len(q) for q in queues), default=0)):
        for q in queues:
            if i < len(q) and len(reserved) < cap:
                reserved.append(q[i]["id"])
    taken |= set(reserved)
    dead = tuple(rc.get("deprioritise_prefixes") or ())
    rest = sorted((m for m in markets if m["id"] not in taken and not m.get("stale")),
                  key=lambda m: (bool(dead) and (m.get("series") or "").startswith(dead), -(m.get("vol24") or 0), m["id"]))
    room = max(0, limit - len(first) - len(reserved))
    ids = first + reserved + [m["id"] for m in rest[:room]]
    return ids, {"max": mx_n, "held": len(first), "reserved": len(reserved), "reserve_cap": cap,
                 "reserve_eligible": len(elig), "reserve_cap_dropped": len(elig) - len(reserved), "rest": len(ids) - len(first) - len(reserved)}


def recorder_targets(markets, cfg, held=()):
    """Ordered recorder target ids (see plan_recorder)."""
    return plan_recorder(markets, cfg, held)[0]


def ladder_coverage(markets, cfg, recorded_ids):
    """{series: [seen, recorded, dropped]} over the reserved series that have a live two-sided rung: `seen`
    is the active two-sided in-band rungs, `recorded` those among recorded_ids, `dropped` the rest."""
    res_set, rec = reserved_series(cfg), set(recorded_ids)
    out = {}
    for m in markets:
        if m.get("series") in res_set and rung_ok(m, cfg):
            c = out.setdefault(m["series"], [0, 0, 0])
            c[0] += 1
            c[1 if m["id"] in rec else 2] += 1
    return dict(sorted(out.items()))


def prefix_scan_stats(u, series_meta, mx):
    """What kalshi.prefix_series took against the max_prefix_series cap on a full scan, without touching the
    adapter: the uncapped list is the capped one plus its tail (round-robin order does not depend on the cap)."""
    cap = int(u.get("max_prefix_series", 40))
    order = []
    for pod in u.get("pod_priority") or sorted(u.get("series_by_pod", {})):
        for s in u.get("series_by_pod", {}).get(pod, []):
            if s not in order:
                order.append(s)
    allc = kalshi.prefix_series(dict(u, max_prefix_series=10 ** 6), series_meta, mx, taken=set(order))
    return {"cap": cap, "candidates": len(allc), "taken": min(cap, len(allc)), "dropped_n": max(0, len(allc) - cap),
            "dropped": allc[cap:][:30]}


def trade_workers(cfg):
    """Pool size for the recorder's per-market trade-print GETs (config recorder.trade_workers, default 6, min 1).
    The process-wide token bucket in engine/http.py still caps the request rate; the pool hides round-trip latency."""
    try:
        return max(1, int((cfg.get("recorder") or {}).get("trade_workers", 6)))
    except (TypeError, ValueError):
        return 6


def err_kind(err):
    """Short class of a fetch error string, for the per-tick tally: the HTTP status ('429', '503'; '0' = network/timeout,
    '-1' = bad json) when the message starts with one (kalshi.HttpError: "<status> <url> <detail>"), else the exception
    type name ("RuntimeError: ..."), else 'other'."""
    head = str(err or "").split(None, 1)[0].rstrip(":") if err else ""
    return head[:24] if head else "other"


def fetch_trade_prints(cfg, targets, n_must, since_of, http, clock, t0, deadline, timings=None):
    """Per-market trade-print fetches on a bounded thread pool (kalshi._pmap, recorder.trade_workers workers).
    Returns a list parallel to `targets` (input order, whatever order the threads finish in): (prints, stats)
    for a market that was fetched, or None when it was cut by the deadline. A target at index >= n_must (a
    recorder-only one) whose turn comes after `clock() - t0 > deadline` is not started (None); the first n_must
    (held/resting/watched) are always fetched. An exception inside one market is isolated: it becomes
    ([], {"pages": 0, "err": "<Type>: ..."}) and counts as an error; the other markets are unaffected.
    `timings`, if a list, receives the wall-clock seconds of every GET that was started (list.append is thread safe);
    the return value is the same with or without it."""
    def one(item):
        i, mid = item
        if i >= n_must and deadline and clock() - t0 > float(deadline):
            return None
        a = time.time()
        try:
            prints, st_ = kalshi.fetch_trades(cfg, since_of[mid], http, tickers=[mid[2:]])
            return prints, st_
        except Exception as e:                       # one bad market must not lose the rest of the batch
            return [], {"pages": 0, "err": f"{type(e).__name__}: {e}"[:120]}
        finally:
            if timings is not None:
                timings.append(time.time() - a)
    return kalshi._pmap({"http_workers": trade_workers(cfg)}, one, list(enumerate(targets)))


def _get_summary(gets):
    """[n, median, p90, max] seconds (1 dp) of the per-market trade GETs that were started; [] when none."""
    g = sorted(gets or [])
    if not g:
        return []
    return [len(g), round(g[len(g) // 2], 1), round(g[min(len(g) - 1, int(0.9 * len(g)))], 1), round(g[-1], 1)]


def fetch_perp_prints(cfg, perps, perp_rest, carry, now, http, pstats):
    """New public prints per perp ticker, only for the perps where some bot has a resting maker order (perp_rest:
    tickers). Deduped by trade id across ticks (carry), 1 s overlap on the cursor time; a failing fetch is counted in
    pstats['trades'] and never raises. Returns {ticker: [print]} (engine/perpmaker.py reads it)."""
    out = {}
    if not (perps and perp_rest):
        return out
    ptape = carry.setdefault("perp_tape_ts", {})
    pseen = carry.setdefault("perp_seen_ids", [])
    pseen_set = set(pseen)
    st = pstats["trades"] = {"tickers": 0, "prints": 0, "errors": 0}
    for t in sorted(set(perp_rest)):
        if "P:" + t not in perps:
            continue
        since = ptape.get(t) or (now - 2 * cfg["tick"]["fast_seconds"])
        try:
            prs, pst = perps_mod.fetch_trades(cfg, t, since, http)
        except Exception as e:                      # a perp print fetch must never cost the tick
            prs, pst = [], {"err": f"{type(e).__name__}: {e}"[:120]}
        st["tickers"] += 1
        st["errors"] += 1 if pst.get("err") else 0
        fresh = []
        for p in prs:
            if p.get("id") and p["id"] in pseen_set:
                continue
            fresh.append(p)
            if p.get("id"):
                pseen.append(p["id"])
                pseen_set.add(p["id"])
        if fresh:
            out[t] = fresh
            st["prints"] += len(fresh)
        if prs:
            ptape[t] = max(p["ts"] for p in prs) - 1.0
        elif not pst.get("err"):
            ptape[t] = max(since, now - 600)
    del pseen[:-20000]
    return out


def want_full_scan(u, is_slow, uni, now, full_ts):
    """Full series scan, or a light re-quote (100 tickers a call) of the last universe?

    Legacy rule (no `slow_full_scan_max_age_s`): every slow tick scans, and so does any tick 900 s after the last scan.
    With `universe.slow_full_scan_max_age_s` a SLOW tick re-quotes the known universe instead whenever the last full scan
    is younger than that many seconds: the fast ticks (every `full_scan_every_s`) keep discovering new rungs, and the
    slow tick, whose seconds the recorder's per-market trade GETs need, spends ~17 GETs instead of ~200 on the scan.
    A slow tick with no universe, or an old one, still scans."""
    if uni is None:
        return True
    age = now - (full_ts or 0)
    if is_slow:
        mx_age = u.get("slow_full_scan_max_age_s")
        if mx_age is None:
            return True
        return bool(age >= float(mx_age))
    return bool(age >= u.get("full_scan_every_s", 900))


UNIVERSE_IDS = "universe_ids.json"


def seed_universe(cache, now, carry, u):
    """Restart-safe scan clock (universe.persist_universe). scripts/loop.py is a NEW process every loop.run_minutes
    (27), so `carry` starts empty and the first tick of every run did a full ~200-GET scan (76-103 s) even when
    a fast tick had scanned minutes before; when that first tick was a SLOW tick it ate the recorder's trade
    deadline (recorder_gate: deadline_skipped 81 at 08:03Z with the slow-tick re-quote already live). The ids and the
    time of the last full scan are filed after every successful scan and restored here. Only ids are needed:
    fetch_light reads nothing else from the universe. The age rule in want_full_scan still decides whether to scan."""
    if carry.get("universe") is not None or not u.get("persist_universe"):
        return
    c = read_json(cache / UNIVERSE_IDS, None)
    try:
        ts, ids = float(c["ts"]), [i for i in c["ids"] if isinstance(i, str) and i.startswith("K:")]
    except (TypeError, KeyError, ValueError):
        return
    if ids and 0 < ts <= now + 60:           # a clock that ran ahead of us would make a stale universe look young
        carry["universe"], carry["full_ts"] = [{"id": i} for i in ids], ts


def save_universe(cache, u, carry):
    if not u.get("persist_universe") or not carry.get("universe"):
        return
    try:
        write_json(cache / UNIVERSE_IDS, {"ts": carry.get("full_ts", 0),
                                          "ids": [m["id"] for m in carry["universe"] if not m.get("stale") and m.get("id")]})
    except OSError:
        pass            # a failed write only costs the next restart one full scan


def requote(m, lv):
    """Re-quote market dict `m` from its depth book `lv` ({'yes': [[px, sz]..], 'no': ..}: resting bids, best first),
    in place. The scan reads every market's top of book; the depth books of the held, resting and watched markets
    are fetched several seconds later, and the broker fills, checks post-only crossing and reads the queue from them.
    Until 2026-12-31 a strategy decided on the scan quote and was filled on the newer book: a taker whose limit was
    the scan ask found nothing when the book had moved a cent (no reject, no record), and a replay of the recorded
    frame (which keeps the scan quote, not `lv`) filled where live did not. Now the depth book's top IS the quote.

    A side the book does not show keeps its scan quote (an empty side in a top-5 reply must never wipe a bid that
    marks a position). If a fresh side and a kept side would cross or lock (yb >= ya), the market is left exactly as
    scanned. Returns "moved" (yb or ya changed), "same" (applied, nothing changed) or "kept" (left as scanned).
    Mirrors adapters/kalshi.normalise: na = 1 - yb with nas = ybs, ya = 1 - nb with yas = nbs."""
    def top(side):
        for row in (lv or {}).get(side) or []:
            try:
                px, sz = float(row[0]), float(row[1])
            except (TypeError, ValueError, IndexError):
                continue
            if 0.0 < px < 1.0 and sz > 0:
                return round(px, 6), sz
        return None

    y, n = top("yes"), top("no")
    if y is None and n is None:
        return "kept"
    yb, ybs = y if y is not None else (m.get("yb"), None)
    nb, nbs = n if n is not None else (None, None)
    ya, yas = (round(1.0 - nb, 6), nbs) if n is not None else (m.get("ya"), None)
    if yb is not None and ya is not None and yb >= ya - 1e-9:
        return "kept"
    moved = any((a is None) != (b is None) or (a is not None and abs(a - b) > 1e-9)
                for a, b in ((m.get("yb"), yb), (m.get("ya"), ya)))
    if y is not None:
        m.update({"yb": yb, "ybs": ybs, "na": round(1.0 - yb, 6), "nas": ybs})
    if n is not None:
        m.update({"nb": nb, "nbs": nbs, "ya": ya, "yas": yas})
    return "moved" if moved else "same"


def live_snapshot(cfg, now, data, carry, held=(), watch=(), resting=(), is_slow=True, http=http_json, clock=time.time,
                  perp_rest=()):
    u = cfg["universe"]
    BUCKET.configure(float(u.get("rate_per_s", 8)), u.get("adaptive_rate"))   # no adaptive_rate = the old fixed bucket
    n0, r0 = BUCKET.n, BUCKET.n429
    t0 = clock()
    cache = data / "cache"
    # ---- perps FIRST: every configured perp each tick (one paged GET), books for all of them (a handful).
    # The perps are what the ladder and 15-minute bots price FROM; the event quotes fetched below are what the paper
    # broker fills them AT. Until 2026-12-29 the perps were fetched last, so the index a bot priced with was 18 to
    # 68 s newer than the quote it took (ref_ts later than the frame ts in 99.5% of rows) and the broker paid for the
    # difference: +14.5c a contract on the 15-minute metals with the same tick's ref, -11.4c with the tick before.
    # Fetched first, every perp field of a tick is OLDER than every event quote of that tick: the quote has had time
    # to see the index. (tests/test_fetch_order.py; never move this below the scan.)
    order = list(dict.fromkeys(list(resting) + list(held) + list(watch)))
    perps, pstats = {}, {}
    pc = cfg.get("perps") or {}
    if pc.get("tickers"):
        try:
            perps, pstats = perps_mod.fetch_markets(cfg, http)
        except Exception as e:          # perps must never cost the event-contract tick
            pstats = {"err": f"{type(e).__name__}: {e}"[:160]}
        want_b = list(perps) if pc.get("books_always", True) else [p for p in order if p in perps]
        try:
            pbooks, perr = perps_mod.fetch_books(cfg, want_b, http, int(pc.get("book_levels", 5)))
        except Exception:
            pbooks, perr = {}, len(want_b)
        for pid, lv in pbooks.items():
            if pid in perps:            # a book for a perp the markets call did not return is dropped, never a KeyError
                perps[pid]["lv"] = lv
        pstats["books"], pstats["book_err"] = len(pbooks), perr
    m_perps = clock()                # the instant the tick's perp data was complete (stats.at)
    series_meta = _cached(cache / "kalshi_series.json", now, 86400, lambda: kalshi.fetch_series_meta(cfg, http), {})
    all_series = {s for v in u.get("series_by_pod", {}).values() for s in v}
    for pres in (u.get("series_prefixes_by_pod") or {}).values():          # prefix-expanded series get event flags too
        all_series |= {s for s in series_meta or {} if s.startswith(tuple(pres))}
    all_series = sorted(all_series)[: 200]
    if u.get("series_only"):          # a focused universe: flags for our series only, no far-dated discovery
        mx = _cached(cache / "event_flags.json", now, 3600, lambda: kalshi.fetch_event_flags(cfg, all_series, http), {})
        far = []
    else:
        mx = _cached(cache / "event_flags.json", now, 3600, lambda: kalshi.fetch_all_event_flags(cfg, http) or kalshi.fetch_event_flags(cfg, all_series, http), {})
        far = _cached(cache / "kalshi_far.json", now, u.get("discovery_every_s", 86400),
                      lambda: kalshi.discover_far(cfg, now, http), {}).get("tickers", [])
    must = set(held) | set(resting) | set(watch)
    n_cache, r_cache = BUCKET.n, BUCKET.n429
    m_cache = clock()                # phase marks for stats.phase_ms (where a slow tick's seconds go); never read by a decision
    seed_universe(cache, now, carry, u)
    uni = carry.get("universe")
    full_scan = want_full_scan(u, is_slow, uni, now, carry.get("full_ts", 0))
    if not full_scan:
        k = kalshi.fetch_light(cfg, now, uni, must, series_meta, http, mx)
        if not k.get("ok") and is_slow:
            full_scan = True         # a slow tick that skipped the scan must not be left without a universe
    if full_scan:
        k = kalshi.fetch(cfg, now, must, series_meta, http, far, mx)
        if k.get("ok"):
            carry["universe"], carry["full_ts"] = k["markets"], now
            save_universe(cache, u, carry)
    n_scan, r_scan = BUCKET.n, BUCKET.n429
    m_scan = clock()
    maker = set((cfg.get("fees") or {}).get("maker_series") or [])
    for m in k.get("markets", []):                 # conservative maker-fee flag (see config fees._maker_doc)
        if m.get("series") in maker and m.get("fee"):
            m["fee"] = [m["fee"][0], m["fee"][1], 1]
    # ---- depth for tiers 1 and 2
    by_id = {m["id"]: m for m in k.get("markets", [])}
    want = [mid[2:] for mid in order if mid in by_id and not by_id[mid].get("stale")][: u.get("depth_max_per_tick", 220)]
    books, berr = kalshi.fetch_orderbooks(cfg, want, http) if k.get("ok") else ({}, 0)
    rq = {"n": 0, "moved": 0, "kept": 0}
    for mid, lv in books.items():
        if mid in by_id:
            by_id[mid]["lv"] = lv
            how = requote(by_id[mid], lv)       # one book per market per tick: the quote a bot reads is the book it is filled on
            rq["kept" if how == "kept" else "n"] += 1
            rq["moved"] += 1 if how == "moved" else 0
    n_depth, r_depth = BUCKET.n, BUCKET.n429
    m_depth = clock()
    # ---- trade prints, per market: every market a bot holds, rests in or watches (maker fills must never
    #      miss a print), plus the most traded markets on slow ticks for the recorder. A global tape
    #      truncates: Kalshi prints well over 10,000 trades in a few minutes.
    tape_ts = carry.setdefault("tape_ts", {})
    targets = [mid for mid in order if mid in by_id][: u.get("trades_max_markets", 150)]
    n_must, plan_info, rec_ids = len(targets), None, []
    if is_slow:
        # held/resting/watched first, then the reserved ladder rungs, then the rest by vol24 (plan_recorder)
        rec_ids, plan_info = plan_recorder(list(by_id.values()), cfg, [mid for mid in order if mid in by_id])
        have = set(targets)
        targets += [mid for mid in rec_ids if mid not in have]
    fresh, tstats = [], {"markets": 0, "pages": 0, "errors": 0}
    seen = carry.setdefault("seen_ids", [])
    seen_set = set(seen)
    fetched, deadline, nerr, gets, ekinds = [], (cfg.get("recorder") or {}).get("trade_deadline_s"), 0, [], {}
    if k.get("ok"):
        # the per-market GETs run on a bounded pool (recorder.trade_workers); results are merged below in target
        # order, so the tape, tape_ts and `seen` do not depend on which thread finished first
        since_of = {mid: tape_ts.get(mid) or (now - 2 * cfg["tick"]["fast_seconds"]) for mid in targets}
        results = fetch_trade_prints(cfg, targets, n_must, since_of, http, clock, t0, deadline, timings=gets)
        for mid, res in zip(targets, results):
            if res is None:
                continue           # recorder-only target cut by the deadline: never started
            fetched.append(mid)
            since = since_of[mid]
            prints, st_ = res
            tstats["markets"] += 1
            tstats["pages"] += st_.get("pages", 0)
            tstats["errors"] += 1 if st_.get("err") else 0
            nerr += 1 if st_.get("err") else 0
            if st_.get("err"):
                kd = err_kind(st_["err"])
                ekinds[kd] = ekinds.get(kd, 0) + 1
            for p in prints:
                if p.get("id") and p["id"] in seen_set:
                    continue
                fresh.append(p)
                if p.get("id"):
                    seen.append(p["id"])
                    seen_set.add(p["id"])
            if prints:
                tape_ts[mid] = max(p["ts"] for p in prints) - 1.0     # 1 s overlap, deduped by trade id
            elif not st_.get("err"):
                tape_ts[mid] = max(since, now - 600)
        del seen[:-50000]
        if len(tape_ts) > 3000:
            for key in sorted(tape_ts, key=tape_ts.get)[:1000]:
                tape_ts.pop(key, None)
    n_trades, r_trades = BUCKET.n, BUCKET.n429
    m_trades = clock()
    trades = {}
    for p in fresh:
        trades.setdefault(p["t"], []).append({"ts": p["ts"], "yp": p["yp"], "n": p["n"], "side": p["side"]})
    # ---- external feeds
    ext_cache = read_json(cache / "ext.json", {}) or {}
    ext_health = ext_mod.fetch(cfg, now, ext_cache, http)     # each feed refreshes on its own every_s
    write_json(cache / "ext.json", ext_cache)
    perp_trades = fetch_perp_prints(cfg, perps, perp_rest, carry, now, http, pstats)
    stats = dict(k.get("stats") or {})
    stats.update({"depth": len(books), "depth_err": berr, "tape": len(fresh), "tape_stats": tstats,
                  "perps": pstats, "requests": BUCKET.n - n0, "requote": rq})
    n_end, r_end = BUCKET.n, BUCKET.n429
    m_end = clock()
    # additive: seconds per phase, in ms: [perps and caches (series meta, event flags, far discovery), scan
    # (series/window GETs), depth (order books), trades (per-market prints), rest (external feeds, perp prints)]; the
    # five add up to `ms`. Since 2026-12-29 the perps are in phase 0, not phase 4.
    stats["phase_ms"] = [round((b - a) * 1000) for a, b in ((t0, m_cache), (m_cache, m_scan), (m_scan, m_depth),
                                                            (m_depth, m_trades), (m_trades, m_end))]
    # HTTP attempts (retries included: every attempt takes a token) per phase, same order: with phase_ms it gives the
    # requests per second each phase really achieved, to tell a latency bound (more workers help) from a throughput
    # bound (they only add 429s and latency; cut requests instead). Additive diagnostics, never read by a decision.
    stats["phase_req"] = [b - a for a, b in ((n0, n_cache), (n_cache, n_scan), (n_scan, n_depth),
                                             (n_depth, n_trades), (n_trades, n_end))]
    # attempts answered 429 per phase, same order as phase_req: phase_req - phase_429 is what the server accepted, so
    # accepted/s per phase says whether Kalshi's ceiling (~4/s on the 2026-12-25 ticks) or our own pool is the limit
    stats["phase_429"] = [b - a for a, b in ((r0, r_cache), (r_cache, r_scan), (r_scan, r_depth),
                                             (r_depth, r_trades), (r_trades, r_end))]
    # the tick's clocks: seconds after the start of the fetch at which each stage ENDED. `perps` is first by
    # construction, so no perp field of a frame is newer than an event quote of the same frame; a study that pairs
    # an index with a quote reads the gap here (ticks.jsonl `at`) instead of assuming one instant.
    stats["at"] = {key: round(max(0.0, m - t0), 2) for key, m in (("perps", m_perps), ("scan", m_scan), ("depth", m_depth),
                                                                    ("trades", m_trades), ("end", m_end))}
    stats["bucket_rate"] = round(BUCKET.rate, 2)        # the pacing the scan ended at (adaptive_rate learns it; else rate_per_s)
    # additive stats only (health.json readers ignore keys they do not know)
    if is_slow and plan_info is not None:
        got = set(fetched) if k.get("ok") else set()
        if reserved_series(cfg):
            stats["recorder"] = ladder_coverage(list(by_id.values()), cfg, got)     # {series: [seen, recorded, dropped]}
        stats["recorder_slots"] = dict(plan_info, targets=len(targets), fetched=len(fetched),
                                       deadline_skipped=len(targets) - len(fetched) if k.get("ok") else 0,
                                       errors=nerr, workers=trade_workers(cfg), err_kinds=ekinds,
                                       get_s=_get_summary(gets))
    if full_scan and k.get("ok") and (u.get("series_prefixes_by_pod") or {}):
        try:
            stats["prefix_series"] = prefix_scan_stats(u, series_meta, mx)
        except Exception:          # a stats probe must never cost the tick
            pass
    return {"ts": now, "ok": bool(k.get("ok")), "err": k.get("err"), "markets": k.get("markets", []),
            "resolved": k.get("resolved", {}), "rules": k.get("rules", {}), "trades": trades,
            "ext": ext_mod.view(ext_cache), "ext_health": ext_health, "stats": stats, "perps": perps,
            "perp_trades": perp_trades,
            "ms": int((clock() - t0) * 1000)}
