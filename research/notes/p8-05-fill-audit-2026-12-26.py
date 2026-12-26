"""P8-05 fill audit (read-only on data/ and engine/). Run from the repo root:
    PYTHONPATH=. python3 research/notes/p8-05-fill-audit-2026-12-26.py > research/notes/p8-05-fill-audit-2026-12-26.out.txt

What it prints (in order):
  S1  the engine's maker-fill rule, QUOTED from the source with file:line (printed by this script, not retyped)
  S2  config numbers that enter the rule (execution.*, fees.*) and the six series' fee flag in the recorded frames
  S3  validation of the "post-time book from (limit, fair)" inference on the 10 orders that are resting NOW (known post ts)
  S4  direction check of the print `side` field against the recorded books (is `side` the taker side?)
  S5  the six fills, one block each: tick, order-age bounds, quote vs frames, prints that hit, engine reproduction, mark 1 frame later
  S6  queue-sensitivity table: which fills survive which queue model
  S7  recorder-tape completeness for the four rungs (frame `vol` deltas vs recorded print sizes)
Nothing here writes to data/. Prints are read from data/episodes/*/steps.jsonl.gz (the recorder's tape), frames from engine.panel.
"""
import glob
import gzip
import json
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
from engine import panel                      # noqa: E402  (read-only reader of the recorded frames)
from engine.broker import Broker              # noqa: E402  (only its static/pure methods are called)

DATA = Path("data")
BOT = "P8-05"
TICK_SLOW_S = 1800.0
FAST_S = 120.0
SERIES_PERP = {"KXGOLDD": "KXGOLDPERP", "KXWTI": "KXWTIFUTURE", "KXBRENTD": "KXBRENTFUTURE",
               "KXSILVERD": "KXSILVERPERP", "KXCOPPERD": "KXCOPPERPERP", "KXNATGASD": "KXHHGASFUTURE"}   # strategies/p8_flow/p8_fastclock_flat_maker.py PARAMS["series"]


def hdr(s):
    print("\n" + "=" * 110 + "\n" + s + "\n" + "=" * 110)


def quote(path, a, b):
    lines = open(path).read().split("\n")
    for i in range(a, b + 1):
        print("%s:%d: %s" % (path, i, lines[i - 1]))


# ----------------------------------------------------------------------------------------------- loaders
def load_fills():
    out = []
    for f in sorted(glob.glob(str(DATA / "fills" / "*.jsonl"))):
        for line in open(f):
            if line.strip():
                r = json.loads(line)
                if r.get("bot") == BOT:
                    out.append(r)
    return sorted(out, key=lambda r: r["ts"])


FRAMES = list(panel.frames(DATA, start=1798236000, end=1798270000))     # seat is 1798236174 = 2026-12-25T22:02:54Z
TICKS = [json.loads(l) for l in open(DATA / "ticks.jsonl") if l.strip()]
ACCT = json.load(open(DATA / "accounts" / (BOT + ".json")))
CFG = json.load(open("config/fund.json"))

TAPE = []                                   # every print the recorder wrote: {t, ts, yp, n, side, step}
STEPS = []
for f in sorted(glob.glob(str(DATA / "episodes" / "*" / "steps.jsonl.gz"))):
    for l in gzip.open(f, "rt"):
        r = json.loads(l)
        if "trades" in r and r["ts"] > 1798236000:
            STEPS.append(r)
            for p in r["trades"]:
                TAPE.append(dict(p, step=r["ts"]))


def mkt(frame, mid):
    for m in frame["markets"]:
        if m["id"] == mid:
            return m
    return None


def frame_at_or_before(ts):
    best = None
    for fr in FRAMES:
        if fr["ts"] <= ts:
            best = fr
        else:
            break
    return best


def first_frame_after(ts):
    for fr in FRAMES:
        if fr["ts"] > ts:
            return fr
    return None


def held_book(m, side):
    """(bid, bid_size, ask, ask_size) of the HELD side token. Sizes: NO bid size == YES ask size (yas), NO ask size == YES bid size (ybs)."""
    if side == "Y":
        return m.get("yb"), m.get("ybs"), m.get("ya"), m.get("yas")
    return m.get("nb"), m.get("yas"), m.get("na"), m.get("ybs")


def ticks_wide(m):
    return round((m["ya"] - m["yb"]) / float(m.get("tick") or 0.01))


def tick_row(ts):
    best = None
    for t in TICKS:
        if abs(t["ts"] - ts) < 1.0:
            best = t
    return best


# ----------------------------------------------------------------------------------------------- S1
hdr("S1  THE ENGINE'S MAKER-FILL RULE, quoted from source (file:line)")
print("-- engine/broker.py: module docstring (the design statement)")
quote("engine/broker.py", 5, 8)
print("-- engine/broker.py: _queue_ahead (what q_ahead is, set once when the order is posted)")
quote("engine/broker.py", 362, 379)
print("-- engine/broker.py: _rest (post-only checks, sizing, ttl, the order record incl. q_ahead and fee_est)")
quote("engine/broker.py", 381, 423)
print("-- engine/broker.py: _hits (which print can touch which resting order)")
quote("engine/broker.py", 425, 437)
print("-- engine/broker.py: process_resting (the only place a resting event-contract order is filled)")
quote("engine/broker.py", 439, 500)
print("-- engine/broker.py: execute() guards that apply when an order is PLACED (not while it rests)")
quote("engine/broker.py", 205, 211)
print("-- engine/runner.py: when process_resting runs (before the strategy, only if the snapshot is ok)")
quote("engine/runner.py", 444, 449)
print("-- engine/runner.py: build_view: the prints the broker sees are exactly snap['trades']")
quote("engine/runner.py", 121, 126)
print("-- engine/fetch.py: how snap['trades'] is built (per market, new prints since a cursor, deduped by trade id)")
quote("engine/fetch.py", 319, 323)
quote("engine/fetch.py", 340, 365)
quote("engine/fetch.py", 377, 380)
print("-- engine/adapters/kalshi.py: parse_trade (the `side` field = the venue's taker side)")
quote("engine/adapters/kalshi.py", 514, 527)
print("-- engine/fees.py: maker fee")
quote("engine/fees.py", 17, 35)
print("-- engine/sdk.py: ctx.cancel is immediate; ctx.buy only queues an order that runner executes after on_tick")
quote("engine/sdk.py", 172, 177)
quote("engine/sdk.py", 189, 191)
print("-- engine/perpmaker.py: the PERP maker counterpart requires the perp to be open at fill time")
quote("engine/perpmaker.py", 149, 154)
print("-- engine/broker.py: perp taker orders are refused while the perp is shut; post_only perp orders go to perpmaker")
quote("engine/broker.py", 238, 241)

# ----------------------------------------------------------------------------------------------- S2
hdr("S2  config that enters the rule")
print("config/fund.json execution =", json.dumps(CFG["execution"]))
print("config/fund.json fees.kalshi =", json.dumps(CFG["fees"]["kalshi"]), " maker_series =", CFG["fees"]["maker_series"])
print("tick =", json.dumps(CFG["tick"]))
last_fr = FRAMES[-1]
seen = {}
for m in last_fr["markets"]:
    if m.get("series") in SERIES_PERP:
        seen.setdefault(m["series"], m.get("fee"))
print("market fee field [kind, multiplier, maker_flag] in the latest frame, per P8-05 series:", seen)
print("P8-05 account: alloc %.2f cash %.2f fees %.4f n_fills %s oid %s rej %s last_reject %r hash %s" % (
    ACCT["alloc"], ACCT["cash"], ACCT["fees"], ACCT["n_fills"], ACCT.get("oid"), ACCT.get("rej"), ACCT.get("last_reject"), ACCT.get("hash")))
print("resting orders now: %d (ids %s); q_ahead of each: %s" % (len(ACCT["orders"]), [o["id"] for o in ACCT["orders"]], sorted({o["q_ahead"] for o in ACCT["orders"]})))
print("filled orders are NOT in the account (only resting ones are kept) and the fill rows carry no order id: ids of the six filled orders are not recoverable from data/.")
print("data/ is a single-commit checkout (git -C data log has 1 commit), so no earlier account snapshot exists to read their ids from.")

# ----------------------------------------------------------------------------------------------- S3
hdr("S3  validate: post-time book inferred from (limit, fair) vs the frame recorded AT the order's own post ts")
print("Inference: strategy posts limit = bid + tick and fair = (yb+ya)/2 of the quote it saw. Y side: yb=limit-tick, ya=2*fair-yb. "
      "N side: nb=limit-tick, ya=1-nb, yb=2*fair-ya.")


def infer_book(side, limit, fair, tick=0.01):
    if side == "Y":
        yb = round(limit - tick, 4)
        ya = round(2 * fair - yb, 4)
    else:
        nb = round(limit - tick, 4)
        ya = round(1 - nb, 4)
        yb = round(2 * fair - ya, 4)
    return yb, ya


ok = tot = 0
for o in ACCT["orders"]:
    mid, side = o["inst"].rsplit(":", 1)
    yb, ya = infer_book(side, o["limit"], o["fair"])
    fr = next((f for f in FRAMES if abs(f["ts"] - o["ts"]) < 1e-3), None)
    if fr is None:
        print("order %d %s lim %.2f fair %.4f ts %.1f -> inferred yb/ya %.2f/%.2f (no frame at this ts: fast tick)" % (o["id"], o["inst"], o["limit"], o["fair"], o["ts"], yb, ya))
        continue
    m = mkt(fr, mid)
    match = m is not None and abs(m["yb"] - yb) < 1e-6 and abs(m["ya"] - ya) < 1e-6
    tot += 1
    ok += 1 if match else 0
    print("order %d %s lim %.2f fair %.4f ts %.1f -> inferred %.2f/%.2f ; frame at same ts %.2f/%.2f  %s ; engine q_ahead stored %.1f" % (
        o["id"], o["inst"], o["limit"], o["fair"], o["ts"], yb, ya, m["yb"], m["ya"], "MATCH" if match else "DIFF", o["q_ahead"]))
print("inference matches the same-ts frame on %d of %d resting orders that were posted on a frame tick" % (ok, tot))

# ----------------------------------------------------------------------------------------------- S4
hdr("S4  is print `side` the taker side? (recorded prints within 90 s of a step vs that step's own top of book)")
by_side = {"yes": [0, 0, 0], "no": [0, 0, 0]}
for st in STEPS:
    for p in st["trades"]:
        bk = st["books"].get(p["t"])
        if not bk or not bk["yes"] or not bk["no"] or abs(p["ts"] - st["ts"]) > 90.0:
            continue
        yb = bk["yes"][0][0]
        ya = round(1 - bk["no"][0][0], 6)
        by_side[p["side"]][0] += 1
        if p["side"] == "yes":
            by_side["yes"][1] += 1 if p["yp"] >= yb - 1e-9 else 0       # a YES taker pays at or above the best YES bid
            by_side["yes"][2] += 1 if p["yp"] >= ya - 1e-9 else 0       # ... and at the ask if it lifts the top
        else:
            by_side["no"][1] += 1 if p["yp"] <= ya + 1e-9 else 0        # a NO taker's yes-price is at or below the best YES ask
            by_side["no"][2] += 1 if p["yp"] <= yb + 1e-9 else 0        # ... and at the bid if it hits the top
for k, (a_, b_, c_) in by_side.items():
    print("taker side=%-3s prints %4d ; on the correct side of the opposite quote: %d (%.1f%%) ; at-or-through the touch: %d (%.1f%%)" % (k, a_, b_, 100.0 * b_ / max(1, a_), c_, 100.0 * c_ / max(1, a_)))
print("(a book 0-90 s away from the print: the 30-minute step book is fetched at tick start, prints at +0..+90 s; a rough direction test, not an exact one)")

# ----------------------------------------------------------------------------------------------- S5
hdr("S5  THE SIX FILLS")
FILLS = load_fills()
PF = CFG["execution"]["maker_print_fraction"]
brk = Broker(CFG, 0.0, 0, {})
rows = []
for i, f in enumerate(FILLS, 1):
    inst = f["inst"]
    mid, side = inst.rsplit(":", 1)
    L, fair, qty = f["px"], f["fair"], f["qty"]
    tk = 0.01
    yb_p, ya_p = infer_book(side, L, fair, tk)
    tr = tick_row(f["ts"])
    n_f = tr["n"] if tr else None
    is_slow = bool(tr and tr["slow"])
    print("\n--- FILL %d  %s  qty %s @ %.2f  fee %.2f  maker=%s  fair %.4f edge %.4f" % (i, inst, qty, L, f["fee"], f["maker"], fair, f.get("edge", float('nan'))))
    print("  fill ts %.3f = %s  (the engine stamps `now` = tick start)  tick n=%s  %s tick" % (
        f["ts"], __import__("datetime").datetime.fromtimestamp(f["ts"], __import__("datetime").timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"), n_f, "SLOW (30-min frame exists at this ts)" if is_slow else "fast (2-min)"))
    # --- order age
    prev_tick = max((t for t in TICKS if t["ts"] < f["ts"] - 1.0), key=lambda t: t["ts"], default=None)
    print("  age: process_resting runs BEFORE the strategy in a tick (runner.py:446-449 process_resting, then runner.py:485 strat.on_tick and runner.py:489 broker.execute of the new orders) and only counts prints with ts > o.ts (broker.py:448),"
          " so a filled order is at least ONE tick old: previous tick at %.1f (%.0f s earlier). First-frame-after-post (age < 1 tick) is impossible by construction." % (
              prev_tick["ts"], f["ts"] - prev_tick["ts"]))
    if n_f is not None:
        first_ok = min((t for t in TICKS if t["n"] >= n_f - 1), key=lambda t: t["ts"])
        print("  ttl bound: strategy posts ttl=2 -> exp = tick_no+2 (broker.py:414-417); alive at the fill tick n=%d needs n_post >= %d -> earliest possible post = %.1f "
              "(first tick of block n=%d) -> max age %.0f s (%.0f ticks)" % (n_f, n_f - 1, first_ok["ts"], n_f - 1, f["ts"] - first_ok["ts"], (f["ts"] - first_ok["ts"]) / FAST_S))
    print("  post-time book inferred from (limit %.2f, fair %.4f): yes bid/ask %.2f / %.2f  (%d ticks wide)" % (L, fair, yb_p, ya_p, round((ya_p - yb_p) / tk)))
    fb = frame_at_or_before(f["ts"] + 1.0)
    fa = first_frame_after(f["ts"] + 150.0)
    fpre = frame_at_or_before(f["ts"] - 1.0)
    for lab, fr in (("frame at/before fill (<= fill ts)", fb), ("frame BEFORE fill (strictly earlier)", fpre), ("next frame after fill (ts > fill+150s, the scorer's mark frame)", fa)):
        if fr is None:
            print("  %-60s none" % lab)
            continue
        m = mkt(fr, mid)
        if m is None:
            print("  %-60s rung absent" % lab)
            continue
        b, bs, a, as_ = held_book(m, side)
        same = abs(m["yb"] - yb_p) < 1e-6 and abs(m["ya"] - ya_p) < 1e-6
        pk = fr.get("perps", {}).get("P:" + SERIES_PERP.get(m["series"], ""), {})
        print("  %-60s ts %.1f yes %.2f/%.2f (%d tk, ybs %s yas %s) held-side bid %.2f ask %.2f | quote-bid %+.0fc ask-quote %+.0fc | mid %.3f | same book as inferred-post: %s | perp open=%s"
              % (lab, fr["ts"], m["yb"], m["ya"], ticks_wide(m), m.get("ybs"), m.get("yas"), b, a, 100 * (L - b), 100 * (a - L),
                 (m["yb"] + m["ya"]) / 2 if side == "Y" else 1 - (m["yb"] + m["ya"]) / 2, same, pk.get("open")))
    # --- markout 1 frame later
    mark = None
    if fa is not None and mkt(fa, mid) is not None:
        m = mkt(fa, mid)
        b, _, _, _ = held_book(m, side)
        hm = (m["yb"] + m["ya"]) / 2 if side == "Y" else 1 - (m["yb"] + m["ya"]) / 2
        mark = (100 * (hm - L), 100 * (b - L), fa["ts"] - f["ts"])
        print("  MARK 1 frame later (+%.0f s): held-side mid %.3f -> mid markout %+.2fc ; held-side best bid %.2f -> bid markout %+.2fc (per contract; x qty %s)" % (
            fa["ts"] - f["ts"], hm, mark[0], b, mark[1], qty))
    # --- prints
    ordd = {"limit": L, "side": "buy"}
    cand = sorted([p for p in TAPE if p["t"] == mid[2:] and f["ts"] - 1800 <= p["ts"] <= f["ts"] + 300], key=lambda p: p["ts"])
    print("  recorded prints on this rung within -1800..+300 s of the fill tick: %d" % len(cand))
    got = 0.0
    window = []
    for p in cand:
        hit, at = Broker._hits(ordd, side, p)
        in_win = (f["ts"] - FAST_S - 70.0) < p["ts"] <= (f["ts"] + 80.0)
        print("    print dt=%+8.1fs yp=%.2f n=%6.2f taker=%-3s -> token px %.2f  hit=%-5s at_level=%-5s  in fill-tick fetch window(-190..+80s)=%s%s" % (
            p["ts"] - f["ts"], p["yp"], p["n"], p["side"], p["yp"] if side == "Y" else 1 - p["yp"], hit, at, in_win,
            ("  avail=%.3f" % (PF * p["n"]) if hit else "")))
        if hit and in_win:
            got += PF * p["n"]
            window.append((p, at))
    if window:
        print("  ENGINE REPRODUCTION: sum(pf=%.1f x n of hit prints in window) = %.3f ; q_ahead stored for an improving quote = 0.0 (broker.py:377-378) ; "
              "take = floor(min(qty_posted<=10, %.3f)) = %d ; actual fill qty = %s  -> %s" % (
                  PF, got, got, math.floor(min(10.0, got) + 1e-9), qty, "MATCH" if math.floor(min(10.0, got) + 1e-9) == qty else "DIFF"))
        kinds = ["AT L" if at else "THROUGH L by %.0fc" % (100 * (L - (p["yp"] if side == "Y" else 1 - p["yp"]))) for p, at in window]
        print("  hit kind: %s ; fill price = order limit %.2f (broker.py:479-488), print token price(s) %s" % (
            kinds, L, [round(p["yp"] if side == "Y" else 1 - p["yp"], 2) for p, _ in window]))
    else:
        print("  ENGINE REPRODUCTION: NO recorded print in the fill tick's window hits this order. Tape gap or unrecorded prints: see S7. UNVERIFIED.")
    rows.append(dict(i=i, inst=inst, qty=qty, L=L, ts=f["ts"], n=n_f, slow=is_slow, mark=mark, window=window, side=side, mid=mid, yb_p=yb_p, ya_p=ya_p))

# ----------------------------------------------------------------------------------------------- S6
hdr("S6  queue sensitivity: which fills survive which queue model")
print("Models (all use the recorded tape, so only fills 1-4 can be tested; fills 5-6 have no recorded hit print):")
print("  E   engine as coded: q_ahead 0 at an improving price, pf=0.5, through-prints always fill, at-level prints consume q_ahead first")
print("  F1  FIFO, pf=1.0 (full print size), q_ahead = 0 (we improved the bid, we are first at L)")
print("  Q   FIFO with the displayed size at L in the nearest frames counted AHEAD of us (worst of the frame before and the frame after), pf=0.5; "
      "applies to AT-level prints only (a through print clears the whole level)")
print("  Q1  same as Q with pf=1.0")
print("%-4s %-34s %4s %-8s %-9s %-24s %-9s %-9s %-9s %-9s" % ("fill", "inst", "qty", "kind", "print n", "displayed size at L (fr<,fr>)", "E", "F1", "Q", "Q1"))
for r in rows:
    if not r["window"]:
        print("%-4d %-34s %4s %-8s %-9s %-24s %-9s %-9s %-9s %-9s" % (r["i"], r["inst"][2:], r["qty"], "?", "?", "?", "no print", "no print", "no print", "no print"))
        continue
    f = FILLS[r["i"] - 1]
    kind = "AT" if any(at for _, at in r["window"]) else "THROUGH"
    n_tot = sum(p["n"] for p, _ in r["window"])
    sizes = []
    for fr in (frame_at_or_before(f["ts"] - 1.0), first_frame_after(f["ts"] + 150.0)):
        m = mkt(fr, r["mid"]) if fr else None
        if m is None:
            sizes.append(None)
            continue
        b, bs, _, _ = held_book(m, r["side"])
        sizes.append(bs if (b is not None and abs(b - r["L"]) < 1e-6) else 0.0)
    qmax = max(s for s in sizes if s is not None) if any(s is not None for s in sizes) else 0.0

    def fills_under(pf, q):
        if kind == "THROUGH":
            return math.floor(min(10.0, pf * n_tot) + 1e-9)
        a = pf * n_tot - q
        return math.floor(min(10.0, max(0.0, a)) + 1e-9)
    e = fills_under(PF, 0.0)
    f1 = fills_under(1.0, 0.0)
    q = fills_under(PF, qmax)
    q1 = fills_under(1.0, qmax)
    print("%-4d %-34s %4s %-8s %-9.2f %-24s %-9s %-9s %-9s %-9s" % (r["i"], r["inst"][2:], r["qty"], kind, n_tot, "%s / %s (used %.2f)" % (sizes[0], sizes[1], qmax), e, f1, q, q1))
print("(entries are contracts the model would have filled from the recorded hit prints; 0 = NOT filled)")
print("Frame-displayed size at L in a 30-minute frame can be someone who joined AFTER us (behind us) or before; frames cannot say which: Q is a worst case, not a measurement.")

print("\nWhat q_ahead the ENGINE'S OWN _queue_ahead (broker.py:362-379) returns if each fill's order had been posted into the recorded frame book just before / just after it")
print("(frame books lack depth `lv`, so the top-of-book fallback broker.py:369-372 applies; NO-bid size is taken from yas = size at the YES ask, which is the same resting NO bids)")
print("%-4s %-34s %5s %-26s %-26s" % ("fill", "inst", "L", "frame before: yb/ya -> q_ahead", "frame after: yb/ya -> q_ahead"))
for r in rows:
    f = FILLS[r["i"] - 1]
    cells = []
    for fr in (frame_at_or_before(f["ts"] - 1.0), first_frame_after(f["ts"] + 150.0)):
        m = mkt(fr, r["mid"]) if fr else None
        if m is None:
            cells.append("n/a")
            continue
        mm = dict(m)
        mm["nbs"] = m.get("yas")
        q = brk._queue_ahead(mm, r["side"], "buy", r["L"])
        cells.append("%.2f/%.2f -> %.2f" % (m["yb"], m["ya"], q))
    print("%-4d %-34s %5.2f %-26s %-26s" % (r["i"], r["inst"][2:], r["L"], cells[0], cells[1]))
r4 = rows[3]
print("Fill 4 deduction: its fill qty 7 = floor(0.5 x 15.71 - q_ahead) needs q_ahead <= %.3f (0.5 x 15.71 = %.3f). Posted into the frame-before book the engine would have set q_ahead = 8.0 "
      "(table above) and filled 0. So that order was NOT posted into that book: it was posted when the NO .38 level was empty (inferred post book yes %.2f/%.2f)." % (
          0.5 * 15.71 - 7.0, 0.5 * 15.71, r4["yb_p"], r4["ya_p"]))

# ----------------------------------------------------------------------------------------------- S7
hdr("S7  is the recorder's print tape complete? (frame `vol` delta of each rung vs recorded print sizes with ts in the same frame window)")
print("`vol` = the venue's cumulative contracts in the market record fetched at tick start; the recorder tape = every print the broker was given. "
      "Windows are (frame k ts, frame k+1 ts] by PRINT ts; the venue's vol can lag the trade API by seconds, so only gaps of several contracts are meaningful.")
step_ts = {round(st["ts"]): st for st in STEPS}
rungs = sorted({r["mid"] for r in rows})
for mid in rungs:
    print(mid)
    prev = None
    tot_rec = tot_vol = 0.0
    for fr in FRAMES:
        m = mkt(fr, mid)
        if m is None:
            continue
        st = step_ts.get(round(fr["ts"]))
        if prev is not None and fr["ts"] >= 1798244630.0:
            rec = sum(p["n"] for p in TAPE if p["t"] == mid[2:] and prev[0] < p["ts"] <= fr["ts"])
            dv = (m.get("vol") or 0.0) - (prev[1].get("vol") or 0.0)
            inbk = st is not None and mid[2:] in st["books"]
            gap_before = tot_vol - tot_rec
            gap_after = gap_before + dv - rec
            flag = "" if abs(gap_after) < 1.0 else "  <-- cumulative venue-minus-recorded = %+.2f" % gap_after
            print("  window (%.0f, %.0f] venue vol delta %6.2f  recorded print size %6.2f  rung in this step's books: %s%s" % (prev[0], fr["ts"], dv, rec, inbk, flag))
            tot_rec += rec
            tot_vol += dv
        prev = (fr["ts"], m)
    print("  total since 1798244631: venue vol delta %.2f, recorded print size %.2f" % (tot_vol, tot_rec))
print("\nPer-step span of the recorded tape (age of the OLDEST recorded print vs the step ts; a gap shows as a short span):")
for st in STEPS:
    ts = sorted(p["ts"] for p in st["trades"])
    print("  step %.0f prints %3d  oldest %.0f s before the step, newest %+.0f s" % (st["ts"], len(ts), st["ts"] - ts[0] if ts else 0, ts[-1] - st["ts"] if ts else 0))
print("steps are written once per slow tick (30 min = 1800 s) and should span ~1800 s back; step 1798255666 spans only ~355 s, i.e. the recorder tape holds NO print of any market from "
      "about 1798253843 to 1798255311, the window that contains fills 5 and 6 (1798254055.6, 1798254175.6).")

hdr("S8  how wide and how stable were the four rungs' books in the recorded frames (competition check: does anyone penny inside the spread?)")
for mid in rungs:
    ws = []
    for fr in FRAMES:
        m = mkt(fr, mid)
        if m is not None and m.get("yb") is not None and m.get("ya") is not None:
            ws.append((fr["ts"], ticks_wide(m), m["yb"], m["ya"]))
    print(mid, "width in ticks per frame:", [w[1] for w in ws], "| frames with width >= 4:", sum(1 for w in ws if w[1] >= 4), "of", len(ws))
print("(a frame sees the book only every 30 minutes; a maker that improved inside the spread between frames and left again is invisible here)")

# ----------------------------------------------------------------------------------------------- summary
hdr("SUMMARY TABLE (cents are per contract; mark = first frame with ts > fill ts + 150 s)")
print("%-3s %-34s %3s %5s %-19s %-5s %-6s %-26s %-13s %-13s" % ("#", "inst", "qty", "px", "fill ts UTC", "n", "slow", "inferred post book yb/ya", "mid mk (c)", "bid mk (c)"))
import datetime
tm = tb = tl = 0.0
for r in rows:
    mk = r["mark"]
    tm += (mk[0] * r["qty"]) if mk else 0
    tb += (mk[1] * r["qty"]) if mk else 0
    tl += r["qty"]
    print("%-3d %-34s %3s %5.2f %-19s %-5s %-6s %-26s %-13s %-13s" % (
        r["i"], r["inst"][2:], r["qty"], r["L"], datetime.datetime.fromtimestamp(r["ts"], datetime.timezone.utc).strftime("%m-%d %H:%M:%S"), r["n"], r["slow"],
        "%.2f/%.2f" % (r["yb_p"], r["ya_p"]), "%+.2f" % mk[0] if mk else "n/a", "%+.2f" % mk[1] if mk else "n/a"))
print("lot-weighted over %d lots: mid markout %+.3fc, bid markout %+.3fc (frames that exist so far)" % (tl, tm / tl, tb / tl))
