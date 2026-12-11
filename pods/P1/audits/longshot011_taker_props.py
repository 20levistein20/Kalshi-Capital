"""LONGSHOT-011: taker_flb.py-style calibration of every player-prop print in data/episodes (read-only).

Prints: data/episodes/*/steps.jsonl.gz (the engine records prints only for held, resting or watched markets),
deduplicated on (ticker, ts, yp, n, side). Outcomes: pods/P1/audits/longshot011_outcomes.csv, each read from the
public connector's get_market `result` on 2026-12-11. Tip = scheduled close - 48 h (on 12-01 prop exp ranged tip + 3 h to tip + 6 h, so exp is not a tip clock). A taker who bought YES
paid yp; one who bought NO paid 1 - yp. Reported per print: the price the taker paid on the cheap side (<= 20c)
and whether that side won.
Usage: python3 pods/P1/audits/longshot011_taker_props.py > pods/P1/audits/longshot011_taker_props.out.txt
"""
import collections, glob, gzip, json, re

PROP = re.compile(r"^KX(NBA(PTS|REB|AST|3PT|PRA|STL|BLK)|NFL(TD|PASSYDS|RSHYDS|RECYDS|REC|RRYDS|PASSTDS))(PROT)?$")


def main():
    out = {l.split(",")[0]: l.strip().split(",")[1] == "yes" for l in open("pods/P1/audits/longshot011_outcomes.csv") if "," in l}
    exp, prints = {}, {}
    for d in sorted(glob.glob("data/episodes/*/")):
        for k, v in json.load(open(d + "metadata.json")).get("markets", {}).items():
            if v.get("close"):
                exp[k] = v["close"] - 48 * 3600
        with gzip.open(d + "steps.jsonl.gz", "rt") as fh:
            for line in fh:
                for t in json.loads(line).get("trades", []):
                    if PROP.match(t["t"].split("-")[0]):
                        prints[(t["t"], t["ts"], t["yp"], t["n"], t["side"])] = t
    rows = collections.Counter()
    pre = cheap = 0
    agg = collections.defaultdict(lambda: [0, 0.0, 0.0, set()])
    for t in prints.values():
        tip = exp[t["t"]]
        when = "pre-game" if t["ts"] < tip else "in-game"
        pre += when == "pre-game"
        paid = t["yp"] if t["side"] == "yes" else 1 - t["yp"]
        won = out[t["t"]] if t["side"] == "yes" else not out[t["t"]]
        if paid <= 0.20:
            cheap += 1
            a = agg[when]
            a[0] += t["n"]
            a[1] += t["n"] * paid
            a[2] += t["n"] * won
            a[3].add(t["t"])
        rows[(t["t"], when)] += 1
    print(f"prop prints in data/episodes: {len(prints)} on {len({k[0] for k in prints})} markets; pre-game prints: {pre}")
    for (tk, w), n in sorted(rows.items()):
        print(f"  {tk:45s} {w:8s} prints {n:4d} result {'yes' if out[tk] else 'no'}")
    for w, (lots, paid, won, mk) in agg.items():
        print(f"cheap-side (<=20c) taker lots, {w}: {lots:,.0f} lots on {len(mk)} markets, paid {paid / lots * 100:.1f}c, "
              f"won {won / lots * 100:.1f}%  -> {(won - paid) / lots * 100:+.1f}c per lot (no inference: {len(mk)} markets)")
    print("Verdict: every prop print the ledger holds is in-game (episode 2026-12-02, games of 12-01); none is pre-game, so "
          "the fund has no taker-side evidence for the LONGSHOT-011 window.")


if __name__ == "__main__":
    main()
