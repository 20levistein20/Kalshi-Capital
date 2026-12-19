"""P3-06/P3-07: were crypto tail NO buys filled while the spot/vol model would have refused to POST them?

manage() withdraws a resting bid only near close or when the Kalshi price fades (+3c YES); it never re-runs
the model veto (min_sd, model prob <= fair). So a bid posted when the bucket was far can sit and fill after
spot has drifted toward it. This joins every BTC/ETH tail buy of P3-06/P3-07 in data/fills to the latest
30-min snapshot at most 32 min earlier, and asks whether failopen_p3.py's T1 listed that market as
"admitted only without a model" (i.e. the model vetoes it) at that snapshot.

Read-only: data/fills and the output of failopen_p3.py (run it first; pass its output path).
Usage: python3 pods/P3/research/failopen_p3.py > /tmp/fo.out; python3 pods/P3/research/resting_veto_p306.py /tmp/fo.out
"""
import glob
import json
import re
import sys
from datetime import datetime, timezone

MAX_LAG = 1900  # s: the snapshot must precede the fill by at most ~32 min


def snaps_from(path):
    out = []
    for line in open(path):
        m = re.match(r"(\d\d-\d\d \d\d:\d\dZ)\s+(\d+)\s+(\d+)\s+(\d+)\s*(.*)", line)
        if not m:
            continue
        t = datetime.strptime("2026-" + m.group(1), "%Y-%m-%d %H:%MZ").replace(tzinfo=timezone.utc).timestamp()
        ex = {a: float(b) for a, b in re.findall(r"(KX\S+) ya=\S+ ([\d.]+)sd", m.group(5))}
        out.append((t, ex, m.group(1)))
    return out


def main():
    snaps = snaps_from(sys.argv[1])
    fills = []
    for f in sorted(glob.glob("data/fills/*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            if r.get("bot") in ("P3-06", "P3-07") and r["side"] == "buy" and ("KXBTC" in r["inst"] or "KXETH" in r["inst"]):
                fills.append(r)
    print("snapshots %d (%s .. %s); crypto tail buys %d" % (len(snaps), snaps[0][2], snaps[-1][2], len(fills)))
    n, veto = 0, []
    for r in fills:
        prev = [s for s in snaps if s[0] <= r["ts"] and r["ts"] - s[0] <= MAX_LAG]
        if not prev:
            continue
        n += 1
        s = prev[-1]
        tk = r["inst"][2:-2]
        if tk in s[1]:
            veto.append((datetime.fromtimestamp(r["ts"], timezone.utc).strftime("%m-%d %H:%MZ"), r["bot"], tk,
                         r["qty"], r["px"], s[2], s[1][tk]))
    print("buys with a snapshot <= 32 min before: %d; model would veto at that snapshot: %d" % (n, len(veto)))
    for v in veto:
        print("  fill %s %s %s qty %s @%.2f | snap %s |c-spot|/sd %.2f" % v)


if __name__ == "__main__":
    main()
