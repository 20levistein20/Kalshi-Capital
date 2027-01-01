#!/usr/bin/env python3
"""Diagnostics for MAKER-825 (m1 base, --perp-lag 0, --prints volume, gas and diesel): WHY the stale exits lose, and whether the
broker's no-averaging-down rule blocked the second legs. Not a new variant: the same runs as `m1 base lag0` in the main script
(`research/notes/p4-pair-lock-2027-01-01.py`), with the broker's rejects split by order tag and the exited lots listed.

Reproduce: python3 research/notes/p4-pair-lock-2027-01-01-diag.py > research/notes/p4-pair-lock-2027-01-01-diag.out.txt   (about 4 minutes)

Definitions: an exited lot = a lot removed from the unmatched part of its side by a "stale exit" sale (oldest unmatched first, the rule the
bot books with); entry = the maker fill of the lot, exit = the taker sale. Loss per contract = entry price - exit price + fees. With an
unchanged book a lot bought AT the best bid and sold AT the best bid loses only the taker fee (it does not cross the spread), so
everything above the fee column is the ladder's move between the two instants."""
import collections
import datetime as dt
import importlib.util
import statistics
import sys

spec = importlib.util.spec_from_file_location("pl", "research/notes/p4-pair-lock-2027-01-01.py")
pl = importlib.util.module_from_spec(spec)
sys.modules["pl"] = pl
spec.loader.exec_module(pl)
from engine import broker as _broker  # noqa: E402

_rej = collections.Counter()
_orig_rest = _broker.Broker._rest


def _rest2(self, acct, tok, m, bside, side, qty, limit, order):
    r0 = acct.get("rej", 0)
    out = _orig_rest(self, acct, tok, m, bside, side, qty, limit, order)
    if acct.get("rej", 0) > r0:
        why = (acct.get("last_reject") or "")
        _rej[((order.get("tag") or "-").split()[0], "no averaging down" if "no averaging down" in why else why[:50])] += 1
    return out


_broker.Broker._rest = _rest2   # wraps the main script's own wrapper; both count


def exited_lots(fills):
    """[(rung, side, qty, entry ts, entry px, exit ts, exit px, exit fee per contract)] by replaying each rung's fills in time order."""
    by = collections.defaultdict(list)
    for f in fills:
        if f.get("perp"):
            continue
        if f.get("side") == "sell" or (f.get("side") == "buy" and f.get("maker")):
            by[f["inst"].rsplit(":", 1)[0]].append(f)
    out = []
    for mid, rows in by.items():
        lots = {"Y": [], "N": []}
        for f in sorted(rows, key=lambda f: (f["ts"], 0 if f["side"] == "buy" else 1)):
            side = f["inst"].rsplit(":", 1)[1]
            if f["side"] == "buy":
                lots[side].append([f["ts"], f["qty"], f["px"], f.get("fee") or 0.0])
            else:
                o = "N" if side == "Y" else "Y"
                ts_, to_ = sum(l[1] for l in lots[side]), sum(l[1] for l in lots[o])
                before = [l[:] for l in lots[side]]
                lots[side], removed = pl.lots_drop(lots[side], to_ if ts_ > to_ + 1e-9 else 0.0, f["qty"])
                # the removed lots' entry times: walk `before` the same way
                skip, seen, left = (to_ if ts_ > to_ + 1e-9 else 0.0), 0.0, f["qty"]
                for ts, q, px, _fee in before:
                    inside = max(0.0, min(q, skip - seen))
                    seen += q
                    cut = min(q - inside, left)
                    left -= cut
                    if cut > 1e-9:
                        out.append((mid, side, cut, ts, px, f["ts"], f["px"], (f.get("fee") or 0.0) / f["qty"]))
    return out


def u(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%M")


def run(series):
    _rej.clear()
    rr, fills, open_pos, meta = pl.replay(pl.MUT, series, "volume", 0, None)
    lots = exited_lots(fills)
    return series, dict(_rej), lots, meta


def main():
    import multiprocessing
    with multiprocessing.get_context("fork").Pool(2) as pool:
        res = pool.map(run, pl.SERIES, chunksize=1)
    print("MAKER-825 diagnostics: m1 base, --perp-lag 0, --prints volume (the `m1 base lag0` runs of the main script)")
    print("=" * 110)
    allots = []
    for series, rej, lots, meta in res:
        print(f"{series}: broker rejects of buys, by order tag (first = first leg, lock = second leg): "
              + ("; ".join(f"{t}: {why} x{n}" for (t, why), n in sorted(rej.items())) or "none"))
        for x in lots:
            allots.append((series, meta[x[0]][2], x))
    print("=" * 110)
    print("EXITED LOTS (every lot sold by the stale exit, settled or not): entry -> exit, minutes held, contracts, loss per contract in cents (price + fee)")
    for series, close, (mid, side, q, t0, p0, t1, p1, fee) in sorted(allots, key=lambda r: (r[0], r[2][3])):
        print(f"  {series} {mid.rsplit('-', 1)[-1]:<8} close {u(close)} {side} {q:g} @ {p0:.2f} at {u(t0)} -> sold {p1:.2f} at {u(t1)} "
              f"({(t1 - t0) / 60:.0f} min, {(close - t0) / 3600:.1f} h before the close): {100 * (p0 - p1 + fee):+.1f}c (of which taker fee {100 * fee:.1f}c)")
    print("=" * 110)
    print("SUMMARY of the exited lots (contract-weighted; loss = entry - exit + taker fee, positive = a loss):")
    for series in list(pl.SERIES) + ["both"]:
        rows = [x for s, _c, x in allots if series in (s, "both")]
        if not rows:
            continue
        tq = sum(x[2] for x in rows)
        loss = [(x[2], 100 * (x[4] - x[6] + x[7])) for x in rows]
        mean = sum(q * l for q, l in loss) / tq
        fee = sum(x[2] * x[7] for x in rows) / tq * 100
        srt = sorted(l for q, l in loss for _ in range(int(q)))
        delay = sum(x[2] * (x[5] - x[3]) / 60 for x in rows) / tq
        print(f"  {series:<10} {tq:g} contracts in {len(rows)} lots: mean loss {mean:+.2f}c a contract, of which taker fee {fee:.2f}c (the rest, {mean - fee:+.2f}c, is the move "
              f"between entry and exit); median {statistics.median(srt):+.1f}c; lots losing over 5c: {sum(q for q, l in loss if l > 5):g} contracts, over 10c: {sum(q for q, l in loss if l > 10):g}, "
              f"gaining: {sum(q for q, l in loss if l < 0):g}; mean minutes held {delay:.0f}")
        for side in ("Y", "N"):
            rs = [x for x in rows if x[1] == side]
            if rs:
                tq2 = sum(x[2] for x in rs)
                print(f"             side {side}: {tq2:g} contracts, mean loss {sum(x[2] * 100 * (x[4] - x[6] + x[7]) for x in rs) / tq2:+.2f}c "
                      f"({'YES bought, ladder fell' if side == 'Y' else 'NO bought, ladder rose'} = a loss)")
    print("=" * 110)


if __name__ == "__main__":
    main()
