#!/usr/bin/env python3
"""READ-ONLY replay test for MAKER-807 (P8-04 stop-zone defect): m1 vs m4 through the REAL engine on the recorded
2026-12-21 frames, counting resting orders on the gold ladder that closes at 22:00Z that day.

Run from anywhere:  python3 -I research/notes/p8-maker-m4-stopzone-test-2026-12-22.py
  (-I: the repo root and scripts/ are put on sys.path below, nothing else is trusted)

What it does (nothing under data/ is written; each bot runs in a throw-away sandbox, like scripts/backtest.py):
  * frames  = data/snaps/2026-12-21/*.json.gz (the ledger's own 30-min snapshots: markets + perps), 47 frames,
              the same ones scripts/backtest.py --mode snaps uses; run through engine.runner.run_tick unchanged.
  * prints  = data/episodes/2026-12-21/steps.jsonl.gz, matched to the frame by ts and filtered with the engine/replay.py
              look-ahead guard (a print is shown only if its ts <= the frame ts), so a resting order can fill.
  * perp history (candles, 30-min bars, tape) = data/cache/perp_candles.json, data/meta/perp_bars.json, perp_tape.json,
              COPIED into the sandbox before every tick and cut at the frame time (nothing after `now` is visible).
  * it reuses scripts/backtest.py (_sandbox, _load); it edits no engine, strategy or data file.
Outputs the count of resting orders on the 22:00Z ladder per frame for m1 and m4, with the order list at the frames
the trader asked about: the first frame at/after 21:16Z (stop zone entered) and the last frame before 22:00Z.

Part 1 (REAL): recorded frames only. Part 2 (SYNTHETIC, labelled as such): the recorded frames cannot make m1 rest an
order into the stop zone, so the same real frames and engine are used with a resting order INJECTED into the sandbox
account (shaped exactly like engine/broker.py _rest output) as if the bot had posted it on the frame before the stop zone:
  SYN-A  one resting BUY on the ATM rung of the 22:00Z ladder        (the trader's scenario: a bid riding to the close)
  SYN-B  SYN-A plus a synthetic 100-YES holding and one resting SELL exit on it   (exits must survive the pull)
  SYN-C  the same BUY at 14:05Z, then the gold perp shown closed (open=0) on the 14:36Z frame   (rule 2)
"""
import datetime
import gzip
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import backtest as BT                      # noqa: E402  (reused, not edited)
from engine.runner import run_tick         # noqa: E402

DAY = "2026-12-21"
LADDER_SERIES = "KXGOLDD"
STOP_MIN = 45.0
FILES = {"m1": "strategies/p8_flow/p8_perp_ladder_maker_m1.py", "m4": "strategies/p8_flow/p8_perp_ladder_maker_m4.py"}


def hm(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%H:%M:%S")


def load_frames():
    frames = []
    for p in sorted((ROOT / "data" / "snaps" / DAY).glob("*.json.gz")):
        s = json.load(gzip.open(p, "rt"))
        frames.append(s)
    steps = {}
    for line in gzip.open(ROOT / "data" / "episodes" / DAY / "steps.jsonl.gz", "rt"):
        r = json.loads(line)
        steps[round(r["ts"], 1)] = r
    return frames, steps


def with_prints(snap, steps):
    """The frame as the engine replay would hand it over: prints of that recorder step with ts <= the frame ts."""
    st = steps.get(round(snap["ts"], 1))
    trades = {}
    if st:
        for p in st.get("trades") or []:
            if p["ts"] <= snap["ts"]:
                trades.setdefault("K:" + p["t"], []).append({"ts": p["ts"], "yp": p["yp"], "n": p["n"], "side": p["side"]})
    return trades, st is not None


def cut(rows, now, idx=0):
    return [r for r in rows if r[idx] <= now]


def seed_history(tmp, now, full):
    """Write the perp history files into the sandbox, truncated at `now` (what the live engine could have seen)."""
    data = tmp / "data"
    (data / "cache").mkdir(parents=True, exist_ok=True)
    (data / "meta").mkdir(parents=True, exist_ok=True)
    cand = {"ts": min(full["candles"]["ts"], now), "candles": {t: cut(r, now) for t, r in full["candles"]["candles"].items()}}
    bars = {t: cut(r, now) for t, r in full["bars"].items()}
    tape = {t: (cut(r, now) if isinstance(r, list) else r) for t, r in full["tape"].items()}
    json.dump(cand, open(data / "cache" / "perp_candles.json", "w"))
    json.dump(bars, open(data / "meta" / "perp_bars.json", "w"))
    json.dump(tape, open(data / "meta" / "perp_tape.json", "w"))


def atm_rung(snap, target):
    best = None
    for m in snap["markets"]:
        if m["series"] == LADDER_SERIES and m["close"] == target and m.get("yb") is not None and m.get("ya") is not None \
                and m.get("nb") is not None and m.get("na") is not None:
            d = abs((m["yb"] + m["ya"]) / 2.0 - 0.5)
            if best is None or d < best[0]:
                best = (d, m)
    return best[1]


def inject_orders(tmp, snap, target, kinds, ttl_ticks):
    """Append resting orders to the sandbox account, shaped like engine/broker.py _rest(), as if posted on `snap`'s tick."""
    from fund.sizing import market_meta
    from fund.subjects import subject_key
    ap = tmp / "data" / "accounts" / "BT-1.json"
    acct = json.load(open(ap))
    tick_no = json.load(open(tmp / "data" / "tick_state.json"))["n"]
    made = []
    for kind in kinds:
        m = atm_rung(snap, target)
        tk = m.get("tick") or 0.01
        if kind == "buy":
            limit = round(m["yb"] - 2 * tk, 6)                    # inside m1's own band (bid - 2 ticks), post-only valid
            qty, side, tok, q_ahead = 300, "buy", m["id"] + ":Y", float(m.get("ybs") or 0.0)
        else:
            # a SYNTHETIC holding of 100 YES on the ATM rung (booked like broker._apply would), then a post-only sell at the ask
            tok, qty = m["id"] + ":Y", 100
            px0 = round(m["yb"] - 0.05, 2)
            acct["pos"][tok] = {"q": float(qty), "avg": px0, "fee": 0.0, "open": snap["ts"], "real": 0.0, "mk": m["yb"],
                                "mm": market_meta(m), "subj": subject_key(m), "t": (m.get("title") or tok)[:70],
                                "close": m.get("close"), "bq": float(qty), "fsum": 0.5 * qty}
            acct["cash"] -= qty * px0
            limit, side, q_ahead = round(min(0.95, m["ya"] + 0.40), 6), "sell", 0.0      # far above the ask: real prints cannot fill it
        acct["oid"] = acct.get("oid", 0) + 1
        o = {"id": acct["oid"], "inst": tok, "side": side, "qty": qty, "limit": limit, "exp": tick_no + ttl_ticks,
             "ts": snap["ts"], "tag": "synthetic " + kind, "mm": market_meta(m), "subj": subject_key(m),
             "q_ahead": q_ahead, "fee_est": 0.0, "fair": 0.5}
        acct["orders"].append(o)
        made.append((kind, tok, limit, qty, o["exp"]))
    json.dump(acct, open(ap, "w"))
    return made


def run_bot(key, frames, steps, full, target, inject=None, mutate=None):
    """inject = (frame index, kinds) -> after that frame's tick the orders are added; mutate = {frame index: fn(snap)}."""
    modname, cls = BT._load(str(ROOT / FILES[key]))
    tmp = BT._sandbox(modname, cls.POD)
    out, made = [], []
    try:
        for i, snap in enumerate(frames):
            snap = json.loads(json.dumps(snap))                      # fresh copy: run_tick edits the snapshot
            snap["trades"], matched = with_prints(snap, steps)
            snap.setdefault("ext", {})
            snap["resolved"] = {}
            if mutate and i in mutate:
                mutate[i](snap)
            seed_history(tmp, snap["ts"], full)
            s = run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=False)
            if inject and i == inject[0]:
                made = inject_orders(tmp, snap, target, inject[1], int(cls.PARAMS["ttl"]))
            acct_p = tmp / "data" / "accounts" / "BT-1.json"
            acct = json.load(open(acct_p)) if acct_p.exists() else {}
            close_of = {m["id"]: m["close"] for m in snap["markets"] if m["series"] == LADDER_SERIES}
            perp = (snap.get("perps") or {}).get("P:KXGOLDPERP") or {}
            orders = []
            for o in acct.get("orders", []):
                mid = o["inst"].rsplit(":", 1)[0]
                if mid in close_of:
                    orders.append({"inst": o["inst"], "close": close_of[mid], "side": o["side"], "qty": o["qty"],
                                   "limit": o["limit"], "tag": o.get("tag"), "exp": o.get("exp")})
            pos = {k: v["q"] for k, v in (acct.get("pos") or {}).items() if k.split(":")[1].startswith(LADDER_SERIES)}
            out.append({"ts": snap["ts"], "orders": orders, "pos": pos, "errors": [e["err"] for e in s["errors"] if e.get("bot") == "BT-1"],
                        "rej": acct.get("rej", 0), "last_reject": acct.get("last_reject"), "perp_open": perp.get("open"),
                        "matched_prints": matched, "n_prints": sum(len(v) for v in snap["trades"].values())})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out, made


def main():
    frames, steps = load_frames()
    full = {"candles": json.load(open(ROOT / "data" / "cache" / "perp_candles.json")),
            "bars": json.load(open(ROOT / "data" / "meta" / "perp_bars.json")),
            "tape": json.load(open(ROOT / "data" / "meta" / "perp_tape.json"))}
    closes = sorted({m["close"] for s in frames for m in s["markets"] if m["series"] == LADDER_SERIES and m.get("close")})
    day0 = datetime.datetime.strptime(DAY, "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc).timestamp()
    target = [c for c in closes if abs(c - (day0 + 22 * 3600)) < 1][0]          # the ladder that closes 22:00Z on DAY
    stop_ts = target - STOP_MIN * 60.0
    # frames to be run: everything up to the last one strictly before the close
    frames = [f for f in frames if f["ts"] < target]
    first_stop = next(f for f in frames if f["ts"] >= stop_ts)
    last_pre = frames[-1]
    print("# P8 maker stop-zone test: m1 vs m4 on the real engine, recorded frames of", DAY)
    print(f"gold ladder under test closes {hm(target)}Z; stop zone starts {hm(stop_ts)}Z; frames {len(frames)} "
          f"({hm(frames[0]['ts'])}Z .. {hm(last_pre['ts'])}Z); first frame in the stop zone {hm(first_stop['ts'])}Z; last frame before the close {hm(last_pre['ts'])}Z")
    nxt = sorted({m["close"] for m in first_stop["markets"] if m["series"] == LADDER_SERIES and m["close"] > target})
    print(f"next ladder on the board at {hm(first_stop['ts'])}Z: close {[hm(c) + 'Z +' + format((c - first_stop['ts']) / 3600, '.1f') + 'h' for c in nxt]} "
          f"(m1 quotes it once within max_hours 30)")
    print("perp open flag per frame (gold):", sorted({str(x) for x in [(f.get('perps') or {}).get('P:KXGOLDPERP', {}).get('open') for f in frames]}))
    res = {k: run_bot(k, frames, steps, full, target)[0] for k in ("m1", "m4")}
    print("\nframe(Z)  to-close  prints | resting on the 22:00Z ladder: m1 (buy/sell) | m4 (buy/sell)")
    for i, f in enumerate(frames):
        a, b = res["m1"][i], res["m4"][i]
        def cnt(r):
            o = [x for x in r["orders"] if x["close"] == target]
            return f"{len(o):2d} ({sum(1 for x in o if x['side'] == 'buy')}/{sum(1 for x in o if x['side'] == 'sell')})"
        zone = "STOP" if f["ts"] >= stop_ts else "    "
        print(f"{hm(f['ts'])}  {(target - f['ts']) / 60:6.1f}m {zone}  {a['n_prints']:3d}   | {cnt(a):9s} | {cnt(b):9s}")
    for label, fr in (("FIRST FRAME AT/AFTER 21:16Z (stop zone entered)", first_stop), ("LAST FRAME BEFORE 22:00Z", last_pre)):
        i = frames.index(fr)
        print(f"\n== {label}: {hm(fr['ts'])}Z, {(target - fr['ts']) / 60:.1f} min to close ==")
        for k in ("m1", "m4"):
            o = [x for x in res[k][i]["orders"] if x["close"] == target]
            print(f"  {k}: resting orders on the 22:00Z ladder = {len(o)}")
            for x in o:
                print(f"      {x['side']} {x['inst']} qty {x['qty']} limit {x['limit']} exp-tick {x['exp']} tag {x['tag']!r}")
            print(f"      other resting orders on any {LADDER_SERIES} ladder: {len([x for x in res[k][i]['orders'] if x['close'] != target])}; "
                  f"gold ladder positions {res[k][i]['pos'] or 'none'}")
    errs = {k: sum(len(r["errors"]) for r in v) for k, v in res.items()}
    rej = {k: v[-1]["rej"] for k, v in res.items()}
    print("\nengine errors per bot:", errs, "| rejected orders (cumulative, last frame):", rej)
    stop_idx = [i for i, f in enumerate(frames) if f["ts"] >= stop_ts]
    pre = [i for i, f in enumerate(frames) if f["ts"] < stop_ts]

    def n_on(k, i, side=None):
        return sum(1 for x in res[k][i]["orders"] if x["close"] == target and (side is None or x["side"] == side))
    m1_stop = [n_on("m1", i) for i in stop_idx]
    m4_stop = [n_on("m4", i) for i in stop_idx]
    same = all(res["m1"][i]["orders"] == res["m4"][i]["orders"] and res["m1"][i]["pos"] == res["m4"][i]["pos"] for i in pre)
    print(f"frames before the stop zone with a resting order on the target ladder: m1 {sum(1 for i in pre if n_on('m1', i))} of {len(pre)}, "
          f"m4 {sum(1 for i in pre if n_on('m4', i))} of {len(pre)}; order lists and gold positions identical m1 vs m4 on all {len(pre)} pre-stop frames: {same}")
    print(f"stop-zone frames ({len(stop_idx)}): resting orders on the target ladder per frame: m1 {m1_stop}; m4 {m4_stop}")
    real_vacuous = max(m1_stop + [0]) == 0
    print("\nPART 1 RESULT (REAL recorded frames): m4 count on the 22:00Z ladder in the stop zone = %s, m1 = %s -> %s" % (
        m4_stop, m1_stop, "criterion met but VACUOUS: m1 had no resting order on that ladder either (the recorded inputs do not make "
                          "the persistent-state m1 post into the stop zone), so this part cannot show the defect or the fix" if real_vacuous
        else ("PASS" if sum(m4_stop) == 0 else "FAIL")))

    # ------------------------------------------------------------------ Part 2: SYNTHETIC (injected resting order)
    print("\n" + "=" * 100)
    print("PART 2 - SYNTHETIC: real frames and real engine, but a resting order is INJECTED into the sandbox account (not recorded).")
    i_pre = max(pre)
    fails = []

    def scenario(name, desc, inject, mutate, show, check):
        print(f"\n--- {name} (SYNTHETIC): {desc}")
        r = {k: run_bot(k, frames, steps, full, target, inject, mutate) for k in ("m1", "m4")}
        for k in ("m1", "m4"):
            print(f"  {k} injected after the {hm(frames[inject[0]]['ts'])}Z frame: {r[k][1]}")
        print("  frame(Z)  to-close | resting on the 22:00Z ladder (buys/sells): m1 | m4   (positions on gold ladders: m1 | m4)")
        for i in show:
            a, b = r["m1"][0][i], r["m4"][0][i]
            def c(x):
                o = [y for y in x["orders"] if y["close"] == target]
                return f"{sum(1 for y in o if y['side'] == 'buy')}/{sum(1 for y in o if y['side'] == 'sell')}"
            print(f"  {hm(frames[i]['ts'])}  {(target - frames[i]['ts']) / 60:6.1f}m {'STOP' if frames[i]['ts'] >= stop_ts else '    '} |  {c(a):5s} | {c(b):5s}   ({sum(a['pos'].values()):.0f} | {sum(b['pos'].values()):.0f}; perp open {a['perp_open']})")
        ok, msg = check(r)
        print("  ->", msg, "PASS" if ok else "FAIL")
        if not ok:
            fails.append(name)
        return r

    def cnt(r, k, i, side):
        return sum(1 for y in r[k][0][i]["orders"] if y["close"] == target and y["side"] == side)
    show = list(range(i_pre, len(frames)))
    scenario("SYN-A", "one resting BUY (ATM rung, bid-2 ticks, ttl 4 ticks as m1 posts) injected after the last frame before the stop zone",
             (i_pre, ["buy"]), None, show,
             lambda r: (all(cnt(r, "m4", i, "buy") == 0 and cnt(r, "m4", i, "sell") == 0 for i in stop_idx),
                        f"m4 total orders on the 22:00Z ladder in the stop zone {[cnt(r, 'm4', i, 'buy') + cnt(r, 'm4', i, 'sell') for i in stop_idx]} "
                        f"(trader criterion: 0); m1 contrast {[cnt(r, 'm1', i, 'buy') + cnt(r, 'm1', i, 'sell') for i in stop_idx]}"))
    scenario("SYN-B", "SYN-A plus a synthetic 100-YES holding on the ATM rung and one resting SELL exit (post-only, 40c above the ask so no print fills it) on it",
             (i_pre, ["buy", "sell"]), None, show,
             lambda r: (all(cnt(r, "m4", i, "buy") == 0 for i in stop_idx) and cnt(r, "m4", stop_idx[0], "sell") == 1,
                        f"m4 buys in the stop zone {[cnt(r, 'm4', i, 'buy') for i in stop_idx]} (must be 0), m4 sells {[cnt(r, 'm4', i, 'sell') for i in stop_idx]} "
                        f"(exit must survive the pull: first stop frame must show 1); m1 buys {[cnt(r, 'm1', i, 'buy') for i in stop_idx]} sells {[cnt(r, 'm1', i, 'sell') for i in stop_idx]}"))
    i_c = next(i for i, f in enumerate(frames) if hm(f["ts"]) >= "14:00:00")
    def perp_closed(snap):
        snap["perps"]["P:KXGOLDPERP"]["open"] = 0
    show_c = list(range(i_c, i_c + 3))
    scenario("SYN-C", f"a BUY injected after the {hm(frames[i_c]['ts'])}Z frame; on the next frame the gold perp is shown CLOSED (open=0), open again after",
             (i_c, ["buy"]), {i_c + 1: perp_closed}, show_c,
             lambda r: (cnt(r, "m4", i_c + 1, "buy") == 0,
                        f"m4 buys after the perp-closed frame {cnt(r, 'm4', i_c + 1, 'buy')} (must be 0); m1 {cnt(r, 'm1', i_c + 1, 'buy')} "
                        f"(m1 already cancels through its own 'not quotable' branch when fair_inputs is None, so equal counts are expected: rule 2 is "
                        f"largely redundant with m1 for rungs on the board)"))
    print("\n" + "=" * 100)
    print("OVERALL: part 1 (real frames) " + ("vacuous (m1 never rests into the stop zone with these inputs)" if real_vacuous else "non-vacuous")
          + "; part 2 (synthetic) " + ("all scenarios PASS" if not fails else "FAILED: " + ", ".join(fails)))
    return 1 if fails or (not real_vacuous and sum(m4_stop) > 0) else 0


if __name__ == "__main__":
    sys.exit(main())
