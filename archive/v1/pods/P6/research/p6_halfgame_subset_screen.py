"""P6 ledger screen: same-game "first half / first TD implies full game" subset pairs (read-only on data/).

Identity (keyed by ONE game, and by ONE player or ONE team where the series is per-player/per-team):
    SUB  => SUP, so  P(SUB) <= P(SUP).  Lock = buy YES SUP at its ask + buy NO SUB at 1 - (SUB yes bid);
    it pays >= $1 in every state. Gross per contract = yb(SUB) - ya(SUP); net subtracts the quadratic
    taker fee 0.07*P*(1-P) on both legs (per contract, before the cent ceiling: an upper bound on net).
Pairs screened (sub k >= sup k on threshold ladders):
    <SPORT>1HTOTAL-<g>-k        => <SPORT>TOTAL-<g>-k'        (1H points >= k  =>  game points >= k)
    <SPORT>1HTEAMTOTAL-<g>-Tk   => <SPORT>TEAMTOTAL-<g>-Tk'   (same team T)
    KXNFL1HTD-<g>-<P>-k         => KXNFLTD-<g>-<P>-k'          (same player code P)
    KXNFLFIRSTTD-<g>-<P>        => KXNFLTD-<g>-<P>-1
Usage (repo root):  python3 -W ignore pods/P6/research/p6_halfgame_subset_screen.py [snap files...]
Default: every data/snaps/<day>/<HHMM>.json.gz. Writes nothing.
"""
import glob, gzip, json, re, sys
from collections import Counter, defaultdict

FEE = 0.07
SPORTS = ["KXNFL", "KXNBA", "KXNCAAMB", "KXNCAAF", "KXNCAAWB", "KXNHL"]


def parse(m):
    """-> (kind, sport, game, key, k) or None. key = player/team code ('' for game totals)."""
    s, t = m.get("series") or "", (m.get("id") or "").split(":")[-1]
    sport = next((p for p in sorted(SPORTS, key=len, reverse=True) if s.startswith(p)), None)
    if not sport:
        return None
    rest = s[len(sport):]
    parts = t.split("-")
    if len(parts) < 3:
        return None
    game = parts[1]
    if rest in ("1HTOTAL", "TOTAL"):
        if not parts[2].isdigit():
            return None
        return ("TOTAL", rest.startswith("1H"), sport, game, "", int(parts[2]))
    if rest in ("1HTEAMTOTAL", "TEAMTOTAL"):
        g = re.match(r"^([A-Z]+)(\d+)$", parts[2])
        if not g:
            return None
        return ("TEAMTOTAL", rest.startswith("1H"), sport, game, g.group(1), int(g.group(2)))
    if rest in ("1HTD", "TD") and len(parts) >= 4 and parts[3].isdigit():
        return ("TD", rest.startswith("1H"), sport, game, parts[2], int(parts[3]))
    if rest == "FIRSTTD" and parts[2] != "NONE":
        return ("TD", True, sport, game, parts[2], 1)  # first TD scorer => that player has >= 1 TD
    return None


def screen(f, agg):
    d = json.load(gzip.open(f))
    if not d.get("ok", True):
        return
    sub, sup = defaultdict(list), defaultdict(list)
    for m in d["markets"]:
        p = parse(m)
        if not p:
            continue
        kind, is_sub, sport, game, key, k = p
        (sub if is_sub else sup)[(kind, sport, game, key)].append((k, m))
    for gk, subs in sub.items():
        for ks, ms in subs:
            for kp, mp in sup.get(gk, []):
                if ks < kp:
                    continue
                yb, ya = ms.get("yb"), mp.get("ya")
                tag = (gk[0], gk[1], ms["series"].replace(gk[1], ""))
                agg["pairs"][tag] += 1
                if yb is None or ya is None:
                    agg["onesided"][tag] += 1
                    continue
                na = 1 - yb
                gross = yb - ya
                net = gross - FEE * (ya * (1 - ya) + na * (1 - na))
                agg["best"][tag] = max(agg["best"].get(tag, -9), gross)
                if gross > 0:
                    agg["gross_pos"][tag] += 1
                    agg["rows"].append((f, ms["id"], mp["id"], yb, ms.get("ybs"), ya, mp.get("yas"),
                                        round(gross, 4), round(net, 4)))
                if net > 0:
                    agg["net_pos"][tag] += 1


def main():
    files = sys.argv[1:] or sorted(glob.glob("data/snaps/*/*.json.gz"))
    agg = {"pairs": Counter(), "onesided": Counter(), "gross_pos": Counter(), "net_pos": Counter(),
           "best": {}, "rows": []}
    for f in files:
        screen(f, agg)
    print(f"snaps: {len(files)} ({files[0]} .. {files[-1]})")
    for tag in sorted(agg["pairs"]):
        print(tag, "pairs", agg["pairs"][tag], "one-sided", agg["onesided"][tag], "gross>0",
              agg["gross_pos"][tag], "net>0", agg["net_pos"][tag], "best gross",
              round(agg["best"].get(tag, float("nan")), 3))
    print("gross>0 rows (snap, sub, sup, sub yb, size, sup ya, size, gross, net):")
    for r in agg["rows"][:40]:
        print(" ", r)


if __name__ == "__main__":
    main()
