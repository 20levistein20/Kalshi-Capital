"""Live-input replay of strategies/p4_fuel/p4_gas_ladder_drift.py over the ledger's recorded frames (LESSONS batch-1 rule 2).

Read-only on data/ and the repo (a temp sandbox holds all writes). Run from the repo root:
    python3 research/notes/p4-gas-ladder-drift-2026-12-21/replay.py [--params '{"margin": 0.9}'] [--results FILE] [--out FILE]

What is real here: the engine's own run_tick drives the bot (runner, broker, gate, limits, perp bar store); every
frame in data/snaps is one slow tick, in time order, with live id shapes.
What mimics the live input path:
  * ctx.settled: snap["resolved"] holds a result ONLY for an id the bot watches, holds or rests in (the engine's
    fetch.must filter) and only once the result is known (data/meta/settled.json first-seen time, or --results).
  * perp history: perp_bars.json is rebuilt by the engine from the frames themselves (so the bot sees only the bars the
    ledger had at that tick); the hourly candle cache is cut to candles stamped at or before the frame (no look-ahead).
  * the bot is seated at the first frame with an empty account and an empty watch list.
Writes nothing under data/. Prints the funnel at every gate, the earliest order tick, per-frame eligibility and a
frozen-state projection of the next five days."""
import argparse
import collections
import datetime
import gzip
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from backtest import _sandbox  # noqa: E402  (existing helper, not modified)
from engine.runner import run_tick  # noqa: E402

MOD = "strategies.p4_fuel.p4_gas_ladder_drift"
UTC = datetime.timezone.utc


def fmt(ts, f="%m-%d %H:%MZ"):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime(f)


def frames(patch_nas=True):
    out = []
    for p in sorted((ROOT / "data" / "snaps").glob("*/*.json.gz")):
        s = json.load(gzip.open(p, "rt"))
        if s.get("ok"):
            for m in (s["markets"] if patch_nas else []):       # the recorder drops nbs/nas; the live adapter derives them from the YES side (kalshi.py:122)
                if "nas" not in m:
                    m["nas"] = m.get("ybs", 0.0) if m.get("na") is not None else 0.0
                if "nbs" not in m:
                    m["nbs"] = m.get("yas", 0.0) if m.get("nb") is not None else 0.0
            out.append(s)
    out.sort(key=lambda s: s["ts"])
    return out


def known_results(extra):
    """{id: (pay, first_seen_ts)} from the ledger's settled.json plus an optional public-read results file."""
    res = {}
    sj = ROOT / "data" / "meta" / "settled.json"
    if sj.exists():
        for k, v in json.load(open(sj)).items():
            res[k] = (v[0], v[1])
    for k, v in (extra or {}).items():
        res[k] = (v[0], v[1])
    return res


def run(params, extra=None, backtest_like=False):
    cands = json.load(open(ROOT / "data" / "cache" / "perp_candles.json"))
    fr = frames(patch_nas=not backtest_like)
    results = known_results(extra)
    tmp = _sandbox(MOD, "P4", params or None, alloc=10000.0)
    rows, fills_seen = [], 0
    try:
        for i, snap in enumerate(fr):
            ts = snap["ts"]
            cdir = tmp / "data" / "cache"
            cdir.mkdir(parents=True, exist_ok=True)
            cut = {} if backtest_like else {t: [r for r in rr if r[0] <= ts] for t, rr in cands["candles"].items()}
            json.dump({"ts": min(cands["ts"], ts), "candles": cut, "err": {}}, open(cdir / "perp_candles.json", "w"))
            apath = tmp / "data" / "accounts" / "BT-1.json"
            acct = json.load(open(apath)) if apath.exists() else {}
            need = set(acct.get("watch") or []) | {t[: t.rfind(":")] for t in (acct.get("pos") or {})}
            need |= {o["inst"][: o["inst"].rfind(":")] for o in acct.get("orders") or []}
            snap = dict(snap)
            snap["resolved"] = {k: v[0] for k, v in results.items() if k in need and v[1] <= ts}
            s = run_tick(tmp / "root", tmp / "data", now=ts, snapshot=snap, build_site=False, record=False)
            acct = json.load(open(apath))
            mem = acct.get("mem") or {}
            fl = []
            fdir = tmp / "data" / "fills"
            if fdir.exists():
                for fp in sorted(fdir.glob("*.jsonl")):
                    fl += [json.loads(x) for x in open(fp) if x.strip()]
            fl = [f for f in fl if f.get("bot") == "BT-1" and f["side"] in ("buy", "sell")]
            rows.append({"i": i, "ts": ts, "cnt": mem.get("cnt") or {}, "last": mem.get("last") or {}, "fn": dict(mem.get("fn") or {}),
                         "efn": dict(mem.get("efn") or {}), "need": mem.get("need"), "why": dict(mem.get("why") or {}), "want": mem.get("want"), "watch": list(acct.get("watch") or []),
                         "notes": acct.get("notes") or [], "new_fills": fl[fills_seen:], "errors": [e["err"] for e in s["errors"]],
                         "rej": acct.get("rej", 0), "last_reject": acct.get("last_reject"), "settled_n": len(mem.get("prt") or {}), "mirror_ok": list(mem.get("wat") or []) == list(acct.get("watch") or [])})
            fills_seen = len(fl)
        acct = json.load(open(tmp / "data" / "accounts" / "BT-1.json"))
        return rows, acct
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def report(rows, acct, out=None):
    P = lambda *a: print(*a, file=out or sys.stdout)       # noqa: E731
    n = len(rows)
    P(f"frames replayed: {n}  ({fmt(rows[0]['ts'])} .. {fmt(rows[-1]['ts'])})   errors: {sum(len(r['errors']) for r in rows)}   "
      f"rejects: {rows[-1]['rej']} {rows[-1]['last_reject'] or ''}")
    tick = collections.Counter(r["cnt"].get("gate", "(no cnt)") for r in rows)
    order = ("no_bars", "no_anchor", "margin_off", "no_events_beyond", "no_cross", "close_soon", "shift_small", "gap_too_big",
             "held", "blocked", "edge_small", "no_size", "sized_ok")
    P("\n== tick-level funnel (the furthest gate each frame reached) ==")
    for g in order:
        P(f"  {g:18s} {tick.get(g, 0):4d}")
    P(f"  (sum {sum(tick.values())} of {n})")
    ef = collections.Counter()
    for r in rows:
        ef.update(r["cnt"].get("ev", {}).values())
    P("== event-level funnel (one count per open event beyond the anchor per frame) ==")
    for g in order:
        if ef.get(g):
            P(f"  {g:18s} {ef[g]:4d}")
    P(f"  no_anchor split (cumulative counters in memory): {rows[-1]['why']}")
    P("\n== inputs per frame ==")
    wat = [r["cnt"].get("watched", 0) for r in rows]
    P(f"  watched ids: first frame {wat[0]}, max {max(wat)}, last {wat[-1]} (cap 20)   prints in memory (last frame): {rows[-1]['cnt'].get('prints')}"
      f"   margin obs: {rows[-1]['cnt'].get('obs')}   margin used {rows[-1]['cnt'].get('margin')}")
    P(f"  memory watch mirror == engine watch list on {sum(1 for r in rows if r['mirror_ok'])} of {n} frames; watch list changed on "
      f"{sum(1 for a, b in zip(rows, rows[1:]) if a['watch'] != b['watch'])} frames; RBOB curve points / last ref (last frame): {rows[-1]['cnt'].get('rbob')}")
    ids = rows[-1]["cnt"].get("ids")
    P(f"  D/W market ids seen vs unparsable in the last frame: {ids}   RBOB bars in store: {rows[-1]['cnt'].get('bars')}")
    anc = [r for r in rows if r["cnt"].get("anchor") is not None]
    P(f"  frames with a ladder anchor: {len(anc)} of {n}   first {fmt(anc[0]['ts']) if anc else '-'}  last {fmt(anc[-1]['ts']) if anc else '-'}")
    beyond = [r for r in rows if r["cnt"].get("ev")]
    P(f"  frames with at least one event beyond the anchor: {len(beyond)}")
    P("\n== per-frame eligibility (frames with an anchor): event, days past anchor, model centre, ladder crossing, shift, need, rungs passing edge, gate ==")
    for r in anc:
        c = r["cnt"]
        parts = []
        for ev, g in c.get("ev", {}).items():
            L = r["last"].get(ev[-10:])
            parts.append(f"{ev[-10:]} d+{L[5]} mu {L[0]:.4f} x {L[1]:.4f} shift {L[2] * 100:+.2f}c need {L[3] * 100:.2f}c cand {L[4]} -> {g}" if L else f"{ev[-10:]} -> {g}")
        P(f"  {fmt(r['ts'])} anchor {c['anchor']:.4f} wat {c['watched']:2d} prints {c['prints']} | " + (" ; ".join(parts) or c["gate"]))
    first = next((r for r in rows if r["new_fills"]), None)
    sized = next((r for r in rows if r["cnt"].get("gate") == "sized_ok"), None)
    P("\n== earliest order ==")
    P(f"  first frame whose gate is sized_ok: {fmt(sized['ts']) if sized else 'none in the recorded frames'}")
    P(f"  first frame with a fill:            {fmt(first['ts']) if first else 'none in the recorded frames'}")
    for r in rows:
        for f in r["new_fills"]:
            P(f"    fill {fmt(r['ts'])} {f['side']} {f['qty']} {f.get('inst') or f.get('tok')} @ {f['px']} fair {f.get('fair')} fee {f.get('fee')} edge {f.get('edge')}")
    P(f"\n== final account: cash {acct['cash']:.2f}, positions {len(acct.get('pos') or {})}, fills {acct.get('n_fills')}, status {acct.get('status')} ==")
    for tok, q in (acct.get("pos") or {}).items():
        P(f"  open {tok} q {q['q']:.0f} avg {q['avg']:.3f} mark(bid) {q.get('mk')} unrealised {q['q'] * ((q.get('mk') or q['avg']) - q['avg']):+.2f} (a mark, not a result)")
    P("last notes:", rows[-1]["notes"])
    P("memory size (bytes):", len(json.dumps(acct.get("mem"))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", default=None)
    ap.add_argument("--results", default=None, help="JSON {id: [pay, first_known_ts]} from public reads (optional scenario)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--backtest-like", action="store_true", help="no candle cache and no nas/nbs patch, as in scripts/backtest.py snaps mode")
    a = ap.parse_args()
    extra = json.load(open(a.results)) if a.results else None
    rows, acct = run(json.loads(a.params) if a.params else None, extra, a.backtest_like)
    if a.out:
        with open(a.out, "w") as fh:
            report(rows, acct, fh)
        json.dump(rows, open(a.out + ".json", "w"), indent=0, default=str)
    report(rows, acct)


if __name__ == "__main__":
    main()
