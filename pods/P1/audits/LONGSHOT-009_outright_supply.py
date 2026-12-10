"""LONGSHOT-009 helper: pre-start vs in-play supply of sports outright ("who wins event X") legs in the synced
engine frames (read-only; data/snaps/*/*.json.gz). Run from the repo root:

    python3 pods/P1/audits/LONGSHOT-009_outright_supply.py

R1 start times are NOT a Kalshi field. The dates come from the sources in research/ideas/LONGSHOT-009.md
(Q-School final stage Dec 10-13, pgatour.com; Mauritius Open Thu-Sun and Grant Thornton Fri-Sun, La Nacion
2026-12-08). The tee HOURS are assumptions (Mauritius 08:00 local = 04:00Z; Florida 08:00 ET = 13:00Z) and unverified.
"""
import collections, datetime as dt, glob, gzip, json, statistics as st

UTC = dt.timezone.utc
START = {  # event -> assumed first-round tee time (UTC)
    "K:KXDPWORLDTOUR-AFBMO26": dt.datetime(2026, 12, 10, 4, tzinfo=UTC).timestamp(),
    "K:KXPGATOUR-PGTQPBKF26": dt.datetime(2026, 12, 10, 13, tzinfo=UTC).timestamp(),
    "K:KXPGATOUR-GRTI26": dt.datetime(2026, 12, 11, 13, tzinfo=UTC).timestamp(),
}
LO, HI = 0.03, 0.25


def main():
    frames = sorted(glob.glob("data/snaps/*/*.json.gz"))
    rows, legs, meta = collections.defaultdict(list), collections.defaultdict(list), {}
    for f in frames:
        d = json.load(gzip.open(f))
        ts = d["ts"]
        for ev, s0 in START.items():
            ms = [m for m in d["markets"] if m["event"] == ev]
            if not ms:
                continue
            pre = ts < s0
            inb = [m for m in ms if m.get("yb") and m.get("ya") and m["yb"] >= LO and m["ya"] <= HI]
            rows[(ev, pre)].append((len(ms), len(inb), sum(m.get("yb") or 0 for m in ms), sum(m.get("ya") or 0 for m in ms)))
            for m in inb:
                legs[(ev, pre)].append((m["ya"] - m["yb"], m.get("ybs") or 0, m.get("yas") or 0, m.get("vol24") or 0, m["id"], m.get("tick")))
            m0 = ms[0]
            meta[ev] = (m0.get("open"), m0.get("close"), m0.get("exp"), m0.get("fee"))
    print(f"frames: {len(frames)} ({frames[0]} .. {frames[-1]})")
    for ev, (op, cl, ex, fee) in meta.items():
        f = lambda x: dt.datetime.fromtimestamp(x, UTC).strftime("%m-%d %H:%MZ") if x else None
        print(f"{ev}: open {f(op)} R1(assumed) {f(START[ev])} exp {f(ex)} close {f(cl)} fee {fee} "
              f"| listing->R1 {(START[ev] - op) / 3600:.0f} h, R1->exp {(ex - START[ev]) / 3600:.0f} h")
    for k in sorted(rows):
        r, L = rows[k], legs[k]
        print(f"{k[0]} {'PRE-START' if k[1] else 'IN-PLAY  '} frames {len(r):3d} legs/frame {st.median(x[0] for x in r):5.1f} "
              f"in-band(3-25c, 2-sided)/frame med {st.median(x[1] for x in r):.0f} max {max(x[1] for x in r)} "
              f"distinct {len({x[4] for x in L})} | frame sum yb {st.median(x[2] for x in r):.2f} ya {st.median(x[3] for x in r):.2f}")
        if L:
            sp = sorted(x[0] for x in L)
            print(f"      in-band: spread med {st.median(sp) * 100:.2f}c p90 {sp[int(.9 * len(sp))] * 100:.2f}c | YES-bid size med "
                  f"{st.median(x[1] for x in L):.0f} | YES-ask size (queue ahead of a NO bid at the touch) med "
                  f"{st.median(x[2] for x in L):.0f} | vol24 med {st.median(x[3] for x in L):.0f} | ticks {collections.Counter(x[5] for x in L)}")


if __name__ == "__main__":
    main()
