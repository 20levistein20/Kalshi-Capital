"""P6 ledger screen: every 2- and 3-leg same-game lock over spread / total / team-total ladders (read-only on data/).

Unlike the earlier P6 screens (one named identity each), this enumerates EVERY combination of 2 or 3 legs,
each YES or NO, drawn from one game's spread, total and team-total rungs of one scope (full game, or 1H only),
and keeps a combination only if it is a true lock: at least one leg pays $1 in EVERY final score (H, A) on an
integer grid. That covers, among others, the 3-leg Frechet bounds no earlier screen measured:
    team totals vs game total     H > a  and  A > b  =>  H + A > t          (YES T, NO H, NO A)
                                  H + A > t          =>  H > a  or  A > b   (NO T, YES H, YES A)
    spread and total vs team      H - A > s and H + A > t  =>  H > a       (YES H, NO D, NO T), and the
                                  three sign/side variants, plus |H - A| <= H + A (spread vs total, 2 legs).
Predicates come from the `strike.floor` field (strictly greater than floor) and the ticker suffix (team code).
3-leg locks that contain a 2-leg lock are dropped as non-minimal.
Gross = 1 - sum of asks (YES leg at ya, NO leg at na). Net subtracts the taker fee 0.07*P*(1-P) per leg
(before the cent ceiling, so net is an upper bound). Size = min displayed size across legs.
Moneylines are left out (tie rules differ by series). Grid: 0..MAX per team, by sport and scope.
Usage (repo root): python3 -W ignore pods/P6/research/p6_score_grid_lock_screen.py [snap files...]
Default: every data/snaps/<day>/<HHMM>.json.gz. Writes nothing.
"""
import glob, gzip, itertools, json, re, sys
from collections import Counter, defaultdict

FEE = 0.07
SPORTS = ["KXNCAAWB", "KXNCAAMB", "KXNCAAF", "KXNFL", "KXNBA", "KXNHL"]
CAP = 1.05  # enumerate combos whose total ask is <= CAP; locks above 1.00 are near-misses, reported
GRID = {"KXNBA": 200, "KXNCAAMB": 170, "KXNCAAWB": 160, "KXNFL": 90, "KXNCAAF": 110, "KXNHL": 20}


def parse(m):
    """-> (sport, scope, game, kind, team, floor) or None."""
    s, t = m.get("series") or "", (m.get("id") or "").split(":")[-1]
    sport = next((p for p in SPORTS if s.startswith(p)), None)
    st = m.get("strike") or {}
    if not sport or st.get("type") != "greater" or st.get("floor") is None:
        return None
    rest = s[len(sport):]
    scope = "1H" if rest.startswith("1H") else ""
    rest = rest[len(scope):]
    parts = t.split("-")
    if rest not in ("SPREAD", "TOTAL", "TEAMTOTAL") or len(parts) != 3:
        return None
    game = parts[1]
    if rest == "TOTAL":
        return (sport, scope, game, "T", "", float(st["floor"]))
    g = re.match(r"^([A-Z]+)(\d+)$", parts[2])
    if not g:
        return None
    return (sport, scope, game, "D" if rest == "SPREAD" else "TT", g.group(1), float(st["floor"]))


def start_of(m):
    """Scheduled start: close - 48 h when close - exp >= 24 h (rules text: 48 h postponement window), else exp - 3 h."""
    exp, close = m.get("exp"), m.get("close")
    if exp and close and close - exp >= 86400:
        return close - 48 * 3600
    return (exp - 3 * 3600) if exp else None


def fam_of(tk):
    return "TT" if "TEAMTOTAL" in tk else ("T" if "TOTAL" in tk else "D")


def bits(pred, n):
    """Bitset over (h, a) in [0..n]^2 where pred(h, a) is true."""
    v, i = 0, 0
    for h in range(n + 1):
        for a in range(n + 1):
            if pred(h, a):
                v |= 1 << i
            i += 1
    return v


def screen(f, agg, cache):
    d = json.load(gzip.open(f))
    if not d.get("ok", True):
        return
    games = defaultdict(list)
    for m in d["markets"]:
        if m.get("status") not in (None, "active"):
            continue
        p = parse(m)
        if p:
            games[p[:3]].append((p[3], p[4], p[5], m))
    agg["snaps"] += 1
    snap_ts = d.get("ts")
    if isinstance(snap_ts, str):
        from datetime import datetime
        snap_ts = datetime.fromisoformat(snap_ts.replace("Z", "+00:00")).timestamp()
    for (sport, scope, game), legs in games.items():
        teams = sorted({tm for _, tm, _, _ in legs if tm})
        kinds = {k for k, _, _, _ in legs}
        if len(teams) != 2 or len(kinds) < 2:
            if len(teams) > 2:
                agg["skipped_games"] += 1
            continue
        X, Y = teams
        starts = [start_of(m) for _, _, _, m in legs]
        starts = [t for t in starts if t]
        phase = "pre" if starts and snap_ts < min(starts) else "inplay?"
        n = GRID[sport] // (2 if scope else 1)
        full = (1 << ((n + 1) ** 2)) - 1
        opts = []  # (label, pays-bitset, ask, size)
        for kind, tm, fl, m in legs:
            key = (n, kind, tm == X if tm else None, fl)
            if key not in cache:
                if kind == "T":
                    pr = lambda h, a, fl=fl: h + a > fl
                elif kind == "TT":
                    pr = (lambda h, a, fl=fl: h > fl) if tm == X else (lambda h, a, fl=fl: a > fl)
                else:
                    pr = (lambda h, a, fl=fl: h - a > fl) if tm == X else (lambda h, a, fl=fl: a - h > fl)
                yes = bits(pr, n)
                cache[key] = (yes, full & ~yes)
            yes, no = cache[key]
            tk = m["id"].split(":")[-1]
            if m.get("ya") is not None:
                opts.append((("Y", tk), yes, m["ya"], m.get("yas")))
            if m.get("yb") is not None:
                opts.append((("N", tk), no, round(1 - m["yb"], 4), m.get("ybs")))
        tag = (sport, scope or "FG")
        opts.sort(key=lambda c: c[2])
        k = len(opts)
        for i in range(k):
            if opts[i][2] * 2 > CAP:
                break
            for j in range(i + 1, k):
                cij = opts[i][2] + opts[j][2]
                if cij > CAP:
                    break
                cands = [(opts[i], opts[j])]
                for l in range(j + 1, k):
                    if cij + opts[l][2] > CAP:
                        break
                    cands.append((opts[i], opts[j], opts[l]))
                for combo in cands:
                    if len({c[0][1] for c in combo}) < len(combo):
                        continue  # both sides of one market is the trivial complement
                    agg["combos"][tag] += 1
                    u = 0
                    for c in combo:
                        u |= c[1]
                    if u != full:
                        continue
                    if len(combo) == 3 and any((a[1] | b[1]) == full for a, b in itertools.combinations(combo, 2)):
                        agg["nonminimal"][tag] += 1
                        continue  # a 2-leg lock plus a spare leg: counted under its pair
                    cost = sum(c[2] for c in combo)
                    gross = 1 - cost
                    net = gross - sum(FEE * c[2] * (1 - c[2]) for c in combo)
                    size = min((c[3] or 0) for c in combo)
                    agg["locks"][tag] += 1
                    agg["best"][tag] = max(agg["best"].get(tag, -9), gross)
                    fam = (len(combo), "+".join(sorted(fam_of(c[0][1]) for c in combo)))
                    agg["fam_n"][fam] += 1
                    agg["fam_best"][fam] = max(agg["fam_best"].get(fam, -9), gross)
                    if phase == "pre":
                        agg["fam_pre"][fam] += 1
                        agg["fam_best_pre"][fam] = max(agg["fam_best_pre"].get(fam, -9), gross)
                    if gross > 1e-9:
                        agg["fam_gross"][fam] += 1
                    if gross > 1e-9:
                        agg["gross_pos"][tag] += 1
                        agg["gross_phase"][phase] += 1
                    if net > 0:
                        agg["net_pos"][tag] += 1
                        agg["net_phase"][phase] += 1
                    agg["rows"].append((round(net, 4), round(gross, 4), f[-20:], [c[0] for c in combo],
                                        [c[2] for c in combo], size, phase))


def best_locks(agg):
    return sorted(agg["rows"], key=lambda r: -r[0])


def main():
    files = sys.argv[1:] or sorted(glob.glob("data/snaps/*/*.json.gz"))
    agg = {"snaps": 0, "skipped_games": 0, "combos": Counter(), "locks": Counter(), "gross_pos": Counter(),
           "net_pos": Counter(), "best": {}, "rows": [], "nonminimal": Counter(), "gross_phase": Counter(), "net_phase": Counter(), "fam_pre": Counter(), "fam_best_pre": {},
           "fam_n": Counter(), "fam_best": {}, "fam_gross": Counter()}
    cache = {}
    for f in files:
        screen(f, agg, cache)
    print(f"snaps: {agg['snaps']} ({files[0]} .. {files[-1]}); games skipped (team parse): {agg['skipped_games']}")
    print(f"tag | combos with total ask <= {CAP} | true locks among them | gross > 0 | net > 0 | best gross")
    for tag in sorted(agg["combos"]):
        print(tag, agg["combos"][tag], agg["locks"][tag], agg["gross_pos"][tag], agg["net_pos"][tag],
              round(agg["best"].get(tag, float("nan")), 3))
    print("gross>0 by phase:", dict(agg["gross_phase"]), "| net>0 by phase:", dict(agg["net_phase"]))
    print("by family (legs, kinds) | locks with total ask <= CAP | gross > 0 | best gross | pre-game locks | best pre-game gross")
    for fam in sorted(agg["fam_n"]):
        print(" ", fam, agg["fam_n"][fam], agg["fam_gross"][fam], round(agg["fam_best"][fam], 3), agg["fam_pre"][fam],
              round(agg["fam_best_pre"].get(fam, float("nan")), 3))
    print("closest 3-leg locks:")
    for r in [r for r in best_locks(agg) if len(r[3]) == 3][:10]:
        print(" ", r)
    print("closest locks (net, gross, snap, legs, asks, min displayed size, phase vs scheduled start):")
    for r in best_locks(agg)[:25]:
        print(" ", r)


if __name__ == "__main__":
    main()
