"""P1 crude, the last two hours of a daily ladder on the recorded two-minute books (read-only).

For each crude daily close named on the command line, prints every frame in the last 2 h in which a rung has a YES
mid in the shoulder band, with the NO taker price, the displayed size, the fee and the net per contract of buying NO
there and holding to the result; then the decision of the seated spec (h 0.6-1.25, mid 0.10-0.25, spread <= 0.05,
fair = 0.60 x mid, edge_min 0.04) frame by frame. Nothing is fitted; the numbers are the ledger's.

  python3 -I research/notes/code/p1_crude_close_anatomy.py K:KXBRENTD-26DEC2817 K:KXWTI-26DEC2818
"""
import calendar, sys, time, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from _common import DATA
from engine import panel
from engine.fees import kalshi_fee

def fee(px):  # taker fee per contract on a 100 lot, as cell.py
    return kalshi_fee(px, 100, 1.0) / 100

def main(events):
    out = panel.outcomes(DATA)
    for ev in events:
        rungs, close = {}, None
        t0 = None
        for f in panel.frames(DATA, fine=True):
            for m in f["markets"]:
                if m["event"] == ev:
                    close = m["close"]
                    rungs.setdefault(m["id"], []).append((f["ts"], m.get("yb"), m.get("ya"), m.get("ybs") or 0, m.get("yas") or 0, m.get("fine", f.get("fine", 0))))
        if not rungs:
            print(ev, "no frames"); continue
        print(f"\n== {ev}  close {time.strftime('%m-%d %H:%MZ', time.gmtime(close))}  rungs {len(rungs)}")
        fills = []
        for mid, rows in sorted(rungs.items()):
            res = out.get(mid, [None])[0]
            for ts, yb, ya, bs, as_, fn in rows:
                h = (close - ts) / 3600
                if h > 2.0 or h < 0 or yb is None or ya is None or not (0 < yb < ya < 1):
                    continue
                m_ = 0.5 * (yb + ya)
                if not (0.08 <= m_ <= 0.30):
                    continue
                noask = round(1 - yb, 4); f_ = fee(noask)
                net = None if res is None else (1.0 if res == 0.0 else 0.0) - noask - f_
                fair = 0.60 * m_
                edge = (1 - fair) - noask - f_
                inwin = 0.6 <= h <= 1.25 and 0.10 <= m_ < 0.25 and round(ya - yb, 4) <= 0.05
                print(f"  {mid.split('-')[-1]:>7} h{h:4.2f} yb{yb:.2f} ya{ya:.2f} mid{m_:.3f} bidsz{bs:7.1f} noask{noask:.2f} fee{f_:.4f} net{'' if net is None else f'{net*100:+.1f}c'} edge{edge:+.3f} {'IN-WINDOW' if inwin else ''}{' FIRES' if inwin and edge >= 0.04 else ''}")
                if inwin and edge >= 0.04:
                    fills.append((mid, h))
        print("  spec would fire on:", fills or "nothing")

if __name__ == "__main__":
    main(sys.argv[1:])
