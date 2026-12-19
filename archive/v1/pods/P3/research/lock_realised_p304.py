"""P3-04 lock legs: what the locks actually earned, versus the 'held to settlement' view (read-only, ledger only).

Written 2026-12-10 22:2xZ by the PM (Ilse Varga). lock_vintage_p304.py values every lock leg as if it were held to
settlement. It is not: quote() offers ANY held token back at fair + 1c ("offer inventory back"), and a lock's bracket
leg is a held token like any other. So a complete lock can be unwound by the bot's own offer within minutes, which
leaves the two threshold legs as a naked threshold spread. This script measures that.

Attribution, per lock token (event = one lock tick):
  - qty bought with tag "lock" at that tick;
  - later SELL fills of the same token (any tag) are charged to the lock quantity first (LIFO: the lock is the
    newest buy and quote() offers the whole held quantity), capped at the lock quantity;
  - the remainder is valued at the market's settlement outcome (own settlement rows, data/meta/settled.json,
    pods/P3/research/p304_exit_outcomes.csv; a market with no outcome yet is reported as pending);
  - taker fees on the lock buys are charged in full.
'held' = every lock leg held to settlement (lock_vintage_p304.py's view). 'realised' = with the bot's own sells.

Usage: python3 pods/P3/research/lock_realised_p304.py
"""
import collections
import csv
import datetime as dt
import glob
import json

ROOT = "/home/claude/kalshi-capital"
BOT = "P3-04"


def hm(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%M:%S")


def outcomes(rows):
    out = {}
    for r in rows:
        if r.get("tag") == "settlement":
            mid, side = r["inst"][:-2], r["inst"][-1]
            out[mid] = r["px"] if side == "Y" else 1.0 - r["px"]
    for mid, v in json.load(open(f"{ROOT}/data/meta/settled.json")).items():
        out.setdefault(mid, float(v[0]))
    for row in csv.DictReader(open(f"{ROOT}/pods/P3/research/p304_exit_outcomes.csv")):
        if row["result"] in ("yes", "no"):
            out.setdefault("K:" + row["market"], 1.0 if row["result"] == "yes" else 0.0)
    return out


def main():
    rows = [json.loads(line) for f in sorted(glob.glob(f"{ROOT}/data/fills/*.jsonl")) for line in open(f)]
    rows = [r for r in rows if r.get("bot") == BOT]
    rows.sort(key=lambda r: r["ts"])
    oc = outcomes(rows)
    events = collections.OrderedDict()
    for r in rows:
        if r.get("tag") == "lock" and r.get("side") == "buy":
            events.setdefault(round(r["ts"]), []).append(r)
    sells = collections.defaultdict(list)
    for r in rows:
        if r.get("side") == "sell":
            sells[r["inst"]].append(r)
    used = collections.defaultdict(float)            # sell qty already charged to an earlier lock of that token
    tot_h = tot_r = 0.0
    pend = 0
    print(f"{BOT} lock legs, held-to-settlement vs realised (bot's own later sells charged to the lock qty first)\n")
    print(f"{'tick':15s} {'legs':>4s} {'lock qty':>16s} {'sold back':>16s} {'held $':>8s} {'realised $':>10s}")
    for t, legs in events.items():
        agg = collections.OrderedDict()
        for r in legs:
            a = agg.setdefault(r["inst"], {"q": 0.0, "cost": 0.0, "fee": 0.0})
            a["q"] += float(r["qty"])
            a["cost"] += float(r["qty"]) * float(r["px"])
            a["fee"] += float(r.get("fee") or 0.0)
        held = real = 0.0
        sold_txt, q_txt, pending = [], [], False
        for tok, a in agg.items():
            mid, side = tok[2:-2], tok[-1]
            y = oc.get("K:" + mid)
            if y is None:
                pending = True
                continue
            v = y if side == "Y" else 1.0 - y
            held += a["q"] * v - a["cost"] - a["fee"]
            left, proceeds = a["q"], 0.0
            for s in sells.get(tok, []):
                if s["ts"] <= t or left < 1e-9:
                    continue
                avail = float(s["qty"]) - used[(tok, s["ts"])]
                take = min(avail, left)
                if take <= 0:
                    continue
                used[(tok, s["ts"])] += take
                proceeds += take * float(s["px"]) - float(s.get("fee") or 0.0) * take / float(s["qty"])
                left -= take
            sold = a["q"] - left
            if sold > 0:
                sold_txt.append(f"{mid.split('-')[-1]}:{side} {sold:.0f}")
            q_txt.append(f"{a['q']:.0f}")
            real += proceeds + left * v - a["cost"] - a["fee"]
        if pending:
            pend += 1
            print(f"{hm(t):15s} {len(agg):4d}  pending outcome")
            continue
        tot_h += held
        tot_r += real
        print(f"{hm(t):15s} {len(agg):4d} {'/'.join(q_txt):>16s} {', '.join(sold_txt) or '-':>16s} {held:+8.2f} {real:+10.2f}")
    print(f"\nTOTAL over {len(events) - pend} lock ticks: held-to-settlement {tot_h:+.2f}  realised {tot_r:+.2f}  "
          f"(difference = the bot's own unwinds {tot_r - tot_h:+.2f}); pending {pend}")


if __name__ == "__main__":
    main()
