"""DEV ONLY: convert PredictionMarketBench (Oddpool, MIT) parquet episodes into the fund's episode format.

Not part of the fund runtime. Needs pandas + pyarrow, which are dev-only dependencies and must never be
imported by engine/, fund/ or strategies/. Output format: docs/EPISODES.md.

    python3 -I scripts/dev/convert_pmb.py <pmb_episodes_dir> <out_dir> [--source-commit SHA] [--event-meta FILE]

<pmb_episodes_dir> holds one folder per episode with metadata.json, orderbook.parquet, trades.parquet and
settlement.json. Each episode is written to <out_dir>/<episode_id>/.

What the conversion does (and drops):
  * 60 s step grid from the first book snapshot (rounded up to the minute) to the last settlement time
    (rounded up). Snapshots and prints after that are dropped.
  * books: for every market, the last PMB snapshot with ts <= step ts, top 5 levels per side, best first,
    prices in dollars. A market is left out of a step before its first snapshot and after its settlement.
  * trades: prints with prev_step_ts < ts <= step_ts. PMB's price_cents is the YES price of the print (checked
    against the books: ~90% of prints sit at the touch on the YES-price reading, ~0% on the mirrored one),
    so yp = price_cents / 100 for both taker sides. Prints before the first step's window are dropped.
  * settlement: PMB "YES"/"NO" -> 1.0 / 0.0.
  * metadata: PMB carries no titles, strikes, close times or fees. Event fields come from EVENT_META (taken
    from the official read-only Kalshi connector) and fees from the Kalshi fee schedule effective
    7 Jul 2026. strike is null: per-market strike_type was not retrievable for these settled markets, and it
    must never be inferred from the ticker.
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

STEP_S = 60
TOP_N = 5

# Event metadata from the Kalshi connector (get_event_odds, fetched 2026-12-01). GET of the individual settled
# markets returned 404, so market-level strike_type/floor/cap/close_time are unknown.
# fee = ['k', fee_multiplier, maker01] from the Kalshi fee schedule "Last updated and effective: July 7, 2026":
# KXNFLGAME and KXNCAAF are listed with maker multiplier 1 and taker multiplier 1; KXBTCD and KXHIGHNY are not
# listed, so the default applies (taker multiplier 1, maker multiplier 0).
EVENT_META = {
    "KXBTCD-26JAN2017": {"series": "KXBTCD", "title": "Bitcoin price on Jan 20, 2026 at 5pm EST?",
                         "mutually_exclusive": False, "strike_date": "2026-01-20T22:00:00Z",
                         "fee": ["k", 1.0, 0]},
    "KXHIGHNY-26JAN20": {"series": "KXHIGHNY", "title": "Highest temperature in NYC on Jan 20, 2026?",
                         "mutually_exclusive": True, "strike_date": "2026-01-21T04:59:00Z",
                         "fee": ["k", 1.0, 0]},
    "KXNFLGAME-26JAN11BUFJAC": {"series": "KXNFLGAME", "title": "Buffalo at Jacksonville",
                                "mutually_exclusive": True, "strike_date": None, "fee": ["k", 1.0, 1]},
    "KXNCAAF-26": {"series": "KXNCAAF", "title": "College Football Championship: Miami vs Indiana",
                   "mutually_exclusive": True, "strike_date": None, "fee": ["k", 1.0, 1]},
}


def unix(iso):
    return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()


def ceil_step(t):
    return int(math.ceil(t / STEP_S) * STEP_S)


def ladder(raw):
    """PMB JSON ladder -> [[price_dollars, size], ...] best (highest) first, top 5, valid levels only."""
    out = []
    for lvl in json.loads(raw) if raw else []:
        pc, sz = int(lvl.get("price_cents", 0)), int(lvl.get("size", 0))
        if 0 < pc < 100 and sz > 0:
            out.append([round(pc / 100.0, 2), sz])
    out.sort(key=lambda x: -x[0])
    return out[:TOP_N]


def convert_episode(ep_dir: Path, out_dir: Path, source_commit: str, event_meta: dict) -> dict:
    meta = json.loads((ep_dir / "metadata.json").read_text())
    settle_raw = json.loads((ep_dir / "settlement.json").read_text())
    ob = pd.read_parquet(ep_dir / "orderbook.parquet").sort_values("ts", kind="stable")
    tr = pd.read_parquet(ep_dir / "trades.parquet").sort_values("ts", kind="stable")
    name = meta["episode_id"]
    event = meta.get("event_slug") or name
    tickers = list(meta["tickers"])
    em = event_meta.get(event, {})

    settled = {t: unix(v["settled_ts"]) for t, v in settle_raw.items() if v.get("result") and v.get("settled_ts")}
    payout = {t: (1.0 if str(v["result"]).upper() == "YES" else 0.0)
              for t, v in settle_raw.items() if v.get("result") in ("YES", "NO", "yes", "no")}
    missing = [t for t in tickers if t not in payout]
    if missing:
        raise SystemExit(f"{name}: no settlement for {missing}")

    ob_s = ob.ts.astype("int64").to_numpy() / 1e9
    tr_s = tr.ts.astype("int64").to_numpy() / 1e9
    t0 = ceil_step(float(ob_s.min()))
    t_end = ceil_step(max(settled.values()))
    steps = list(range(t0, t_end + 1, STEP_S))

    # books: per ticker, index of last snapshot <= step ts
    books_by_step = [dict() for _ in steps]
    for tk, g in ob.groupby("ticker", sort=False):
        if tk not in tickers:
            continue
        ts_arr = g.ts.astype("int64").to_numpy()
        yes_raw, no_raw = g.yes_bids.to_numpy(), g.no_bids.to_numpy()
        cache = {}
        step_ns = pd.Series([s * 1_000_000_000 for s in steps], dtype="int64").to_numpy()
        idx = ts_arr.searchsorted(step_ns, side="right") - 1
        for k, (s, i) in enumerate(zip(steps, idx)):
            if i < 0 or s > settled[tk]:
                continue
            if i not in cache:
                cache[i] = {"yes": ladder(yes_raw[i]), "no": ladder(no_raw[i])}
            books_by_step[k][tk] = cache[i]

    # trades: (prev_step, step]
    trades_by_step = [[] for _ in steps]
    dropped_early = dropped_late = dropped_other = 0
    for ts_v, row in zip(tr_s, tr.itertuples(index=False)):
        tk = row.ticker
        if tk not in tickers:
            dropped_other += 1
            continue
        k = (ceil_step(ts_v) - t0) // STEP_S
        if k < 0:
            dropped_early += 1
            continue
        if k >= len(steps) or ts_v > settled[tk]:
            dropped_late += 1
            continue
        pc = int(row.price_cents)
        if not 0 < pc < 100 or int(row.count) <= 0:
            dropped_other += 1
            continue
        trades_by_step[k].append({"t": tk, "ts": round(float(ts_v), 3), "yp": round(pc / 100.0, 2),
                                  "n": int(row.count), "side": str(row.taker_side).lower()})

    dst = out_dir / name
    dst.mkdir(parents=True, exist_ok=True)
    with gzip.open(dst / "steps.jsonl.gz", "wt", encoding="utf-8", compresslevel=9) as fh:
        for s, books, trades in zip(steps, books_by_step, trades_by_step):
            fh.write(json.dumps({"ts": s, "books": books, "trades": trades}, separators=(",", ":")) + "\n")
    (dst / "settlement.json").write_text(json.dumps({t: payout[t] for t in tickers}, indent=1) + "\n")

    close_default = unix(em["strike_date"]) if em.get("strike_date") else None
    prefix = event + "-"
    markets = {}
    for tk in tickers:
        suffix = tk[len(prefix):] if tk.startswith(prefix) else tk
        markets[tk] = {
            "title": f"{em.get('title') or event} [{suffix}]",
            "event": event,
            "series": em.get("series") or event.split("-")[0],
            "close": int(close_default if close_default is not None else settled[tk]),
            "strike": None,
            "fee": list(em.get("fee") or ["k", 1.0, 0]),
        }
    md = {
        "name": name, "source": "pmb", "license": "MIT", "step_s": STEP_S, "start_ts": t0, "end_ts": t_end,
        "markets": markets,
        "notes": (
            f"Converted from Oddpool/PredictionMarketBench@{source_commit} episodes/{name} by "
            "scripts/dev/convert_pmb.py. Books: last PMB snapshot <= step ts, top 5 per side; market omitted "
            "before its first snapshot and after its settlement. Trades: prints in (prev step, step]; yp is the "
            "YES price (PMB price_cents). "
            f"Dropped prints: {dropped_early} before the first step window, {dropped_late} after the last step "
            f"or after settlement, {dropped_other} invalid/unknown ticker. "
            f"Event: '{em.get('title')}', mutually_exclusive={em.get('mutually_exclusive')} (Kalshi connector). "
            "close = event strike_date when Kalshi publishes one, else PMB settled_ts (proxy). strike = null: "
            "per-market strike_type not retrievable for these settled markets; do not infer it from the ticker. "
            "fee from the Kalshi fee schedule effective 2026-07-07 (current schedule, not the Jan-2026 one). "
            "Title suffix is the raw ticker suffix, not Kalshi's yes_sub_title."
        ),
    }
    (dst / "metadata.json").write_text(json.dumps(md, indent=1) + "\n")
    return {"name": name, "steps": len(steps), "markets": len(tickers),
            "trades": sum(len(x) for x in trades_by_step),
            "dropped": [dropped_early, dropped_late, dropped_other]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("input_dir", type=Path)
    ap.add_argument("output_dir", type=Path)
    ap.add_argument("--source-commit", default="unknown")
    ap.add_argument("--event-meta", type=Path, help="JSON {event_ticker: {...}} overriding EVENT_META")
    a = ap.parse_args(argv)
    event_meta = dict(EVENT_META)
    if a.event_meta:
        for k, v in json.loads(a.event_meta.read_text()).items():
            if not k.startswith("_"):
                event_meta[k] = {**event_meta.get(k, {}), **v}
    eps = sorted(p for p in a.input_dir.iterdir() if p.is_dir() and (p / "metadata.json").exists())
    if not eps:
        raise SystemExit(f"no episodes under {a.input_dir}")
    for ep in eps:
        print(json.dumps(convert_episode(ep, a.output_dir, a.source_commit, event_meta)))


if __name__ == "__main__":
    sys.exit(main())
