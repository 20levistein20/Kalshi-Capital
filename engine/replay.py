"""Replay a strategy over recorded episodes (the fund's own and PredictionMarketBench's) through the
real runner, broker and maker queue. Look-ahead guard: a step's snapshot only contains what was
known at its timestamp, and a settlement is only revealed at the first step at or after the market's
close (never earlier)."""
from __future__ import annotations

from .recorder import read_episode


def episode_snapshots(path, every=1, frames=False):
    """Frames (recorder close frames: a few markets, no trades, extra timestamps) are skipped unless frames=True, so
    the gate's replay set and `every` striding are exactly what they were before frames existed."""
    meta, steps, settlement = read_episode(path)
    if not frames:
        steps = [s for s in steps if not s.get("frame")]
    mk = meta.get("markets") or {}
    revealed = set()
    out = []
    carried = []
    for i, s in enumerate(steps):
        if i % every and i != len(steps) - 1:
            carried.extend(s.get("trades") or [])        # prints between emitted steps are kept
            continue
        s = dict(s, trades=carried + list(s.get("trades") or []))
        carried = []
        ts = s["ts"]
        markets = []
        for t, b in (s.get("books") or {}).items():
            info = mk.get(t) or {}
            yes, no = b.get("yes") or [], b.get("no") or []
            yb = yes[0][0] if yes else None
            nb = no[0][0] if no else None
            m = {"id": "K:" + t, "title": info.get("title") or t, "event": info.get("event") or ("K:" + t.rsplit("-", 1)[0]),
                 "series": info.get("series") or t.split("-")[0], "close": info.get("close"), "status": "active",
                 "yb": yb, "ybs": yes[0][1] if yes else 0.0, "nb": nb, "nbs": no[0][1] if no else 0.0,
                 "ya": round(1 - nb, 6) if nb else None, "yas": no[0][1] if no else 0.0,
                 "na": round(1 - yb, 6) if yb else None, "nas": yes[0][1] if yes else 0.0,
                 "fee": info.get("fee") or ["k", 1.0, 0], "tick": 0.01, "lv": {"yes": yes, "no": no}}
            for k in ("strike", "und", "mx", "exp", "cat"):
                if info.get(k) is not None:
                    m[k] = info[k]
            if m["close"] and m["close"] <= ts:
                continue
            markets.append(m)
        trades = {}
        for p in s.get("trades") or []:
            if p["ts"] <= ts:
                trades.setdefault("K:" + p["t"], []).append({"ts": p["ts"], "yp": p["yp"], "n": p["n"], "side": p["side"]})
        resolved = {}
        for t, pay in settlement.items():
            close = (mk.get(t) or {}).get("close")
            if t not in revealed and close is not None and close <= ts:
                resolved["K:" + t] = pay
                revealed.add(t)
        if i == len(steps) - 1:          # end of episode: settle everything that has a result,
            for t, pay in settlement.items():          # and take those markets off the board first
                if t not in revealed:
                    resolved["K:" + t] = pay
            markets = [m for m in markets if m["id"] not in resolved]
            trades = {k: v for k, v in trades.items() if k not in resolved}
        out.append({"ts": ts, "ok": True, "markets": markets, "resolved": resolved, "trades": trades, "ext": {}})
    return meta, out
