"""LONGSHOT-010 evidence: closed beat events in data/snaps, legs whose two-sided YES mid sat in 3-25c at the FIRST frame
the leg was seen; outcome = connector get_market `result` where fetched (FETCHED), else inferred from the last
pre-close frame (yes bid >= 0.97 -> yes, ask <= 0.03 -> no). Read-only. Usage: python3 pods/P1/audits/longshot010_evidence.py
"""
import collections, glob, gzip, json, time

BEAT = ("KXTRUTHSOCIAL", "KXTSAD", "KXTSAW", "KXAAAGASD", "KXAAAGASW", "KXDIESELD", "KXRT", "KXSUEZWEEKLY",
        "KXBABELMANDEBWEEKLY", "KXHORMUZWEEKLY", "KXPANAMAWEEKLY", "KXYTVIEWSW", "KXALBUMEQUIV", "KXNETFLIX")
FETCHED = {"KXTSAD-26DEC08-T1900000": 1, "KXTSAD-26DEC09-T2100000": 0, "KXTRUTHSOCIALD-26DEC09-T5": 0}
NOW = time.time()


def main():
    obs = collections.defaultdict(list)
    for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
        d = json.load(gzip.open(f))
        for m in d["markets"]:
            if m["series"].startswith(BEAT):
                obs[m["id"][2:]].append((d["ts"], m.get("yb"), m.get("ya"), m["close"]))
    rows = []
    for t, v in obs.items():
        if v[-1][3] > NOW:
            continue
        ts, yb, ya, close = v[0]
        if not (yb and ya and 0.03 <= (yb + ya) / 2 <= 0.25):
            continue
        lb, la = v[-1][1], v[-1][2]
        if t in FETCHED:
            o, src = FETCHED[t], "fetched"
        elif lb and lb >= 0.97:
            o, src = 1, "inferred"
        elif la and la <= 0.03:
            o, src = 0, "inferred"
        else:
            o, src = None, "unknown"
        rows.append((t, (yb + ya) / 2, (close - ts) / 3600, o, src))
    for r in sorted(rows):
        print(f"{r[0]:34s} mid {r[1]*100:5.1f}c  {r[2]:5.1f} h before close  outcome {r[3]}  ({r[4]})")
    k = [r for r in rows if r[3] is not None]
    if k:
        print(f"n={len(k)} legs in {len({r[0].rsplit('-',1)[0] for r in k})} events: mean price {sum(r[1] for r in k)/len(k)*100:.1f}c, "
              f"YES rate {sum(r[3] for r in k)/len(k)*100:.1f}%")


if __name__ == "__main__":
    main()
