"""LONGSHOT-010 supply census: tail legs of non-weather/macro/crypto numeric count ladders in data/snaps (read-only).

For each candidate series and each synced frame: events, legs, and 'in-band' legs = two-sided book (yb >= 0.01,
ya <= 0.99) with YES mid in [0.03, 0.25]; also the 3-15c core band. Prints spread, vol24, OI, maker-fee flag.
Usage: python3 pods/P1/audits/longshot010_supply.py
"""
import collections, glob, gzip, json, statistics as st

CANDS = ["KXTSAD", "KXTSAW", "KXAAAGASD", "KXAAAGASW", "KXDIESELD", "KXDIESELW", "KXRT", "KXYTVIEWSW",
         "KXTRUTHSOCIAL", "KXTRUTHSOCIALD", "KXSPACEXCOUNT", "KXEOWEEK", "KXTRUMPNOMNUM", "KXWEEKSNUM1",
         "KXALBUMEQUIV", "KXNETFLIXTOPVIEWSMOVIE", "KXOPENVREQ", "KXGOOGVREQ", "KXANTHVREQ", "KXDEEPVREQ",
         "KXANTHVSPEND", "KXOPENVSPEND", "KXGOOGVSPEND", "KXZAIVSPEND", "KXMOONVSPEND", "KXOSSPEND",
         "KXTRUMPLAGODAYS", "KXHORMUZWEEKLY", "KXSUEZWEEKLY", "KXPANAMAWEEKLY", "KXBABELMANDEBWEEKLY",
         "KXTRUMPPHOTOD", "KXGTA6UNITS", "KXTXERCOTPEAKD", "KXTXERCOTPEAK", "KXSAVTEU", "KXSCPORTTEU",
         "KXMOBILETEU", "KX30YMORTW", "KXEHSALES", "KXBIGGESTQUAKE", "KXSNOWDAYS"]


def main():
    frames = sorted(glob.glob("data/snaps/*/*.json.gz"))
    per = collections.defaultdict(lambda: collections.defaultdict(list))  # series -> frame -> rows
    meta = {}
    for f in frames:
        d = json.load(gzip.open(f))
        for m in d["markets"]:
            s = m["series"]
            if s not in CANDS:
                continue
            per[s][f].append(m)
            meta[s] = (m.get("cat"), m.get("fee"), m["title"][:70])
    print(f"frames: {len(frames)} ({frames[0][11:]} .. {frames[-1][11:]})")
    print(f"{'series':22s} fr  ev/fr  legs/fr  band3-25/fr  band3-15/fr  med_spr  med_vol24(band)  med_oi(band)  fee")
    for s in CANDS:
        if s not in per:
            print(f"{s:22s} absent from all frames")
            continue
        fr = per[s]
        evs, legs, b25, b15, spr, v24, oi = [], [], [], [], [], [], []
        for f, rows in fr.items():
            evs.append(len({r["event"] for r in rows}))
            legs.append(len(rows))
            band = [r for r in rows if r.get("yb", 0) >= 0.01 and r.get("ya", 1) <= 0.99
                    and 0.03 <= (r["yb"] + r["ya"]) / 2 <= 0.25]
            b25.append(len(band))
            b15.append(sum(1 for r in band if (r["yb"] + r["ya"]) / 2 <= 0.15))
            for r in band:
                spr.append(r["ya"] - r["yb"]); v24.append(r.get("vol24", 0)); oi.append(r.get("oi", 0))
        md = lambda x: st.median(x) if x else float("nan")
        print(f"{s:22s} {len(fr):3d} {md(evs):5.1f} {md(legs):7.1f} {md(b25):10.1f} {md(b15):11.1f}  "
              f"{md(spr)*100:5.1f}c  {md(v24):12.0f}  {md(oi):10.0f}  {meta[s][1]}  {meta[s][0]} | {meta[s][2]}")


if __name__ == "__main__":
    main()
