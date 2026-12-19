"""LONGSHOT-011 supply census: player-prop tail legs in the engine's synced frames (read-only).

For every player-prop series (NBA/NFL threshold props, their PROT twins, NFL first-TD buckets), over every
data/snaps/*/*.json.gz frame:
  * presence: frames seen, unique legs, whether the series is a mandate series (config universe.series_by_pod,
    kept with no volume gate) or only reaches the frame through the close-time windows (min_vol24 / max_spread /
    max_markets rank by vol24);
  * the band: two-sided book, YES mid in [0.03, 0.20];
  * timing: start = close - 48 h (checked against the same game's KXNBAGAME/KXNFLGAME), pre-game = observed
    between start - 26 h and start - PULL (PULL = 1.5 h, the NFL inactives clock; see the idea file);
  * per in-band pre-game leg (last such observation): spread, vol24, YES-ask size (= the NO-bid queue a
    join-the-touch post-only NO joins), maker-fee flag;
  * the subject key fund/subjects.py would give it (imported read-only), next to the game-line subject.
Writes pods/P1/audits/longshot011_legs.csv (one row per in-band pre-game leg, last pre-pull quote) for scoring.
Note: runner.py keeps only markets with vol24 > 0 in data/snaps (LESSONS P7-04), so counts are lower bounds.

Usage: python3 pods/P1/audits/longshot011_supply.py > pods/P1/audits/longshot011_supply.out.txt
"""
import collections, csv, datetime, glob, gzip, json, re, statistics, sys

sys.path.insert(0, ".")
from fund.subjects import subject_key  # read-only use

PROP = re.compile(r"^KX(NBA(PTS|REB|AST|3PT|PRA|STL|BLK|2D|3D)|NFL(TD|1HTD|PASSYDS|RSHYDS|RECYDS|REC|RRYDS|PASSTDS|"
                  r"PASSATT|PASSCOMP|PASSINT|RSHATT|LONGREC|LONGRSH|FIRSTTD))(PROT)?$")
LO, HI, PULL_H, WIN_H = 0.03, 0.20, 1.5, 26.0


def utc(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%m-%d %H:%MZ")


def med(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 3) if xs else None


def main():
    u = json.load(open("config/fund.json"))["universe"]
    mandate = {s: p for p, ss in u["series_by_pod"].items() for s in ss}
    files = sorted(glob.glob("data/snaps/*/*.json.gz"))
    print(f"frames: {len(files)}  {files[0]} -> {files[-1]}")
    seen = collections.defaultdict(set)        # series -> frames
    legs = collections.defaultdict(set)        # series -> tickers
    obs = collections.defaultdict(list)        # ticker -> [(ts, m)]
    game_start = {}                            # game code -> moneyline start (close - 48h)
    nframe_total = []
    for f in files:
        d = json.load(gzip.open(f))
        ts = d["ts"]
        nprop = 0
        for m in d["markets"]:
            s = m["series"]
            if s in ("KXNBAGAME", "KXNFLGAME") and m.get("close"):
                game_start[m["event"].split("-")[1]] = m["close"] - 48 * 3600
            if not PROP.match(s):
                continue
            nprop += 1
            seen[s].add(f)
            legs[s].add(m["id"])
            obs[m["id"]].append((ts, m))
        nframe_total.append((f[11:-8], len(d["markets"]), nprop))
    print("prop legs per frame (frame, all markets, prop legs) - every 8th:", nframe_total[::8])

    # timing check: close - 48h vs moneyline; close - exp
    dexp, dml = collections.Counter(), collections.Counter()
    for t, ob in obs.items():
        m = ob[-1][1]
        if m.get("exp"):
            dexp[round((m["close"] - m["exp"]) / 3600, 2)] += 1
        g = m["event"].split("-")[1]
        if g in game_start:
            dml[round((m["close"] - 48 * 3600 - game_start[g]) / 3600, 2)] += 1
    print("\nclose - exp (h) over prop legs:", dict(dexp.most_common(6)))
    print("prop start (close-48h) minus same-game moneyline start (h):", dict(dml.most_common(6)))

    rows, per_series, per_game = [], collections.defaultdict(list), collections.defaultdict(set)
    for t, ob in obs.items():
        s = ob[-1][1]["series"]
        start = ob[-1][1]["close"] - 48 * 3600
        pre = [(ts, m) for ts, m in ob if start - WIN_H * 3600 <= ts <= start - PULL_H * 3600
               and m.get("yb") is not None and m.get("ya") is not None and m["yb"] > 0]
        inb = [(ts, m) for ts, m in pre if LO <= (m["yb"] + m["ya"]) / 2 <= HI]
        if not inb:
            continue
        ts, m = inb[-1]
        mid = (m["yb"] + m["ya"]) / 2
        r = dict(ticker=t[2:], series=s, game=m["event"].split("-")[1], start=utc(start), obs_ts=utc(ts),
                 h_before=round((start - ts) / 3600, 2), yb=m["yb"], ya=m["ya"], mid=round(mid, 3),
                 spread=round(m["ya"] - m["yb"], 2), vol24=round(m.get("vol24") or 0), queue_no=round(m.get("yas") or 0),
                 maker_fee=(m.get("fee") or [None, None, None])[2], subject=subject_key(m), title=m.get("title", ""))
        rows.append(r)
        per_series[s].append(r)
        per_game[(s[:5], r["game"], r["start"][:5])].add(t)

    print(f"\n== per series (band: two-sided, YES mid {LO:.2f}-{HI:.2f}; pre-game = start-{WIN_H:.0f}h .. start-{PULL_H}h; "
          f"last such quote per leg) ==")
    print(f"{'series':20s} {'scan':10s} {'frames':>6s} {'legs':>6s} {'inband':>6s} {'games':>5s} {'spread':>6s} {'vol24':>7s} "
          f"{'queueNO':>8s} {'q/vol':>6s} {'mkrfee':>6s}")
    for s in sorted(legs, key=lambda x: -len(per_series.get(x, []))):
        rs = per_series.get(s, [])
        qv = [r["queue_no"] / r["vol24"] for r in rs if r["vol24"]]
        fees = sorted({str(r["maker_fee"]) for r in rs})
        print(f"{s:20s} {('P' + mandate[s][1:] + ' list') if s in mandate else 'window':10s} {len(seen[s]):6d} "
              f"{len(legs[s]):6d} {len(rs):6d} {len({r['game'] for r in rs}):5d} {str(med([r['spread'] for r in rs])):>6s} "
              f"{str(med([r['vol24'] for r in rs])):>7s} {str(med([r['queue_no'] for r in rs])):>8s} {str(med(qv)):>6s} "
              f"{','.join(fees):>6s}")

    print("\n== in-band pre-game legs per game (league, game, start) ==")
    by_league_day = collections.defaultdict(lambda: [0, set()])
    for (lg, g, day), ts_ in sorted(per_game.items(), key=lambda x: (x[0][2], x[0][1])):
        by_league_day[(lg, day)][0] += len(ts_)
        by_league_day[(lg, day)][1].add(g)
    for (lg, day), (n, gs) in sorted(by_league_day.items()):
        print(f"  {lg} game day {day}: {n} in-band legs over {len(gs)} games ({n / max(1, len(gs)):.1f}/game)")

    # threshold props only (exclude first-TD buckets, which are exclusive buckets: LONGSHOT-006 territory)
    thr = [r for r in rows if "FIRSTTD" not in r["series"] and not r["series"].endswith("PROT")]
    print(f"\nthreshold, non-PROT in-band pre-game legs: {len(thr)} on {len({r['game'] for r in thr})} games; "
          f"spread median {med([r['spread'] for r in thr])}, 1c books {sum(r['spread'] <= 0.011 for r in thr)}; "
          f"vol24 median {med([r['vol24'] for r in thr])}; NO-bid queue median {med([r['queue_no'] for r in thr])}; "
          f"queue/vol24 median {med([r['queue_no'] / r['vol24'] for r in thr if r['vol24']])}")
    for lo, hi in ((0.03, 0.06), (0.06, 0.10), (0.10, 0.15), (0.15, 0.20)):
        b = [r for r in thr if lo <= r["mid"] < hi or (hi == 0.20 and r["mid"] == 0.20)]
        print(f"  mid {lo:.2f}-{hi:.2f}: n {len(b):4d}  vol24 med {med([r['vol24'] for r in b])}  queue med "
              f"{med([r['queue_no'] for r in b])}")

    # subjects: do one player's PTS/REB/AST legs share a subject, and is it distinct from the moneyline's?
    print("\n== subject keys (fund/subjects.py) ==")
    by_subj = collections.defaultdict(set)
    for r in thr:
        by_subj[r["subject"]].add(r["series"])
    multi = [(k, v) for k, v in by_subj.items() if len(v) > 1]
    print(f"  {len(by_subj)} subjects; {len(multi)} carry legs from >1 prop series, e.g. {multi[:3]}")
    print("  examples:", [(r["ticker"], r["subject"]) for r in thr[:4]])
    print("  moneyline subject for comparison:", subject_key({"id": "K:KXNBAGAME-26DEC10INDWAS-IND",
                                                              "event": "K:KXNBAGAME-26DEC10INDWAS"}))

    with open("pods/P1/audits/longshot011_legs.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in sorted(rows, key=lambda r: (r["start"], r["game"], r["ticker"])):
            w.writerow(r)
    print(f"\nwrote pods/P1/audits/longshot011_legs.csv ({len(rows)} rows)")


if __name__ == "__main__":
    main()
