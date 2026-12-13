"""P6 ledger screen: every 2- and 3-leg same-game lock in SOCCER, over the 3-way result, exact score, BTTS, total,
team-total and spread markets of one game and one scope (full-game regulation, or 1st half). Read-only on data/.

Why: p6_score_grid_lock_screen.py covers spread/total/team-total in US sports only. Soccer adds families none of
P6's screens has measured: exact-score cells (KX<league>SCORE, mutually exclusive), Both Teams To Score, and the
3-way regulation result with TIE. Each leg is a set of final scores (H, A) on a 0..MAXG grid; a combination is a
true lock when at least one leg pays in EVERY score on the grid (exact bitset check). Examples it can find:
    exact score s priced above an event that contains it   NO s + YES A, A contains s           (subset violation)
    BTTS vs team totals                                    YES BTTS + NO H>0.5 + NO A>0.5        (3-leg partition)
    tie vs exact draws / spread vs result                  YES TIE + YES H by>0.5 ... etc.
Grid truncation: a team scoring > MAXG is ignored (P ~ 0 at MAXG = 9). 3-leg locks that contain a 2-leg lock are
dropped as non-minimal. Gross = 1 - sum of asks (YES at ya, NO at 1 - yb). Net subtracts the taker fee
0.07*P*(1-P) per leg (before the cent ceiling, so an upper bound). Size = min displayed size across legs.
Phase: "pre" when the snap is earlier than every leg's scheduled start (close - 48 h if close - exp >= 24 h,
else exp - 3 h; the same convention as p6_start_guard_check.py), else "inplay?".
Scope guard: a GAME leg is used only when its event lists a TIE leg (3-way = regulation). Legs whose title says
"Reg Time" and legs without it are kept apart (scope key), so extra-time cup markets never mix with regulation ones.
Usage (repo root): python3 -W ignore pods/P6/research/p6_soccer_grid_lock_screen.py [snap files...]
  --plant   add a planted subset violation (exact 1-1 YES bid above the TIE ask) to every game as a control.
"""
import glob, gzip, itertools, json, re, sys
from collections import Counter, defaultdict
from datetime import datetime

FEE = 0.07
CAP = 1.05
MAXG = 9
US = ("KXNBA", "KXNFL", "KXNCAA", "KXNHL", "KXMLB", "KXWNBA", "KXMLS1")  # not soccer (OT / no TIE)
KINDS = ("1HTEAMTOTAL", "1HSPREAD", "1HTOTAL", "1HSCORE", "1HBTTS", "TEAMTOTAL", "SPREAD", "TOTAL", "SCORE", "BTTS",
         "GAME", "1H")
N = MAXG + 1
FULL = (1 << (N * N)) - 1


def bits(pred):
    v = 0
    for h in range(N):
        for a in range(N):
            if pred(h, a):
                v |= 1 << (h * N + a)
    return v


def split_kind(series):
    if series.startswith(US):
        return None, None
    for k in KINDS:
        if series.endswith(k) and len(series) > len(k) + 2:
            return series[: -len(k)], k
    return None, None


def start_of(m):
    exp, close = m.get("exp"), m.get("close")
    if exp and close and close - exp >= 86400:
        return close - 48 * 3600
    return (exp - 3 * 3600) if exp else None


def legs_of(markets):
    """-> {(league, game, scope, regtag): [(label, kind, yes_bits, m)]}, unparsed Counter."""
    by_event = defaultdict(list)
    for m in markets:
        if m.get("status") not in (None, "active"):
            continue
        league, kind = split_kind(m.get("series") or "")
        if not kind:
            continue
        by_event[(league, kind, (m.get("event") or "").split(":")[-1])].append(m)
    games, unparsed = defaultdict(list), Counter()
    for (league, kind, ev), ms in by_event.items():
        parts = ev.split("-")
        if len(parts) != 2:
            continue
        gm = re.match(r"^\d{2}[A-Z]{3}\d{2}(\d{4})?([A-Z0-9]+)$", parts[1])
        if not gm:
            unparsed["game code"] += len(ms)
            continue
        teams = gm.group(2)
        scope = "1H" if kind.startswith("1H") else "FG"
        base = kind[2:] if kind.startswith("1H") and kind != "1H" else ("GAME" if kind == "1H" else kind)
        sufs = [m["id"].split(":")[-1].split("-")[-1] for m in ms]
        if base == "GAME" and "TIE" not in sufs:
            unparsed["2-way result (no TIE leg)"] += len(ms)
            continue
        for m, suf in zip(ms, sufs):
            reg = "REG" if "reg time" in (m.get("title") or "").lower() else "STD"
            key = (league, parts[1], scope, reg)
            st = m.get("strike") or {}
            fl = st.get("floor")
            yes = None
            if base == "SCORE":
                sm = re.match(r"^([A-Z][A-Z0-9]*?)(\d+)([A-Z][A-Z0-9]*?)(\d+)$", suf)
                if sm and sm.group(1) + sm.group(3) == teams:
                    h, a = int(sm.group(2)), int(sm.group(4))
                    yes = bits(lambda x, y, h=h, a=a: x == h and y == a)
            elif base == "BTTS" and suf == "BTTS":
                yes = bits(lambda x, y: x >= 1 and y >= 1)
            elif base == "TOTAL" and fl is not None:
                yes = bits(lambda x, y, fl=fl: x + y > fl)
            elif base == "GAME":
                if suf == "TIE":
                    yes = bits(lambda x, y: x == y)
                elif teams.startswith(suf):
                    yes = bits(lambda x, y: x > y)
                elif teams.endswith(suf):
                    yes = bits(lambda x, y: y > x)
            elif base in ("SPREAD", "TEAMTOTAL") and fl is not None:
                tm = re.match(r"^([A-Z][A-Z0-9]*?)\d+$", suf)
                code = tm.group(1) if tm else None
                home = bool(code) and len(code) < len(teams) and teams.startswith(code)
                away = bool(code) and len(code) < len(teams) and teams.endswith(code) and not home
                if home or away:
                    if base == "SPREAD":
                        yes = bits((lambda x, y, fl=fl: x - y > fl) if home else (lambda x, y, fl=fl: y - x > fl))
                    else:
                        yes = bits((lambda x, y, fl=fl: x > fl) if home else (lambda x, y, fl=fl: y > fl))
            if yes is None:
                unparsed[f"{base}:{suf[:12]}"] += 1
                continue
            games[key].append((m["id"].split(":")[-1], base, yes, m))
    # soccer only: a game must carry a soccer marker (exact score, BTTS or a 3-way TIE leg); basketball leagues
    # (KXCBA, KXKBL, ...) also list SPREAD/TOTAL but their scores do not fit a 0..MAXG grid.
    soccer = {}
    for key, legs in games.items():
        if any(b in ("SCORE", "BTTS") or tk.endswith("-TIE") for tk, b, _, _ in legs):
            soccer[key] = legs
        else:
            unparsed["non-soccer game (no SCORE/BTTS/TIE)"] += len(legs)
    return soccer, unparsed


def screen(f, agg, plant=False):
    d = json.load(gzip.open(f))
    if not d.get("ok", True):
        return
    agg["snaps"] += 1
    ts = d.get("ts")
    if isinstance(ts, str):
        ts = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    games, unparsed = legs_of(d["markets"])
    agg["unparsed"].update(unparsed)
    for key, legs in games.items():
        if plant:
            tie = next((l for l in legs if l[0].endswith("-TIE")), None)
            if tie and tie[3].get("ya") is not None:
                fake = dict(tie[3], yb=round(tie[3]["ya"] + 0.03, 2), ybs=50, ya=None)
                legs = legs + [("PLANT-1-1", "SCORE", bits(lambda x, y: x == 1 and y == 1), fake)]
        kinds = {l[1] for l in legs}
        if len(legs) < 2:
            continue
        agg["games"][key[2]] += 1
        agg["game_ids"].add(key[:2])
        starts = [s for s in (start_of(l[3]) for l in legs) if s]
        phase = "pre" if starts and ts < min(starts) else "inplay?"
        opts = []
        for tk, base, yes, m in legs:
            if m.get("ya") is not None:
                opts.append((("Y", tk), base, yes, m["ya"], m.get("yas") or 0))
            if m.get("yb") is not None:
                opts.append((("N", tk), base, FULL & ~yes, round(1 - m["yb"], 4), m.get("ybs") or 0))
        opts.sort(key=lambda o: o[3])
        k = len(opts)
        for i in range(k):
            if opts[i][3] * 2 > CAP:
                break
            for j in range(i + 1, k):
                cij = opts[i][3] + opts[j][3]
                if cij > CAP:
                    break
                cands = [(opts[i], opts[j])]
                for l in range(j + 1, k):
                    if cij + opts[l][3] > CAP:
                        break
                    cands.append((opts[i], opts[j], opts[l]))
                for combo in cands:
                    if len({c[0][1] for c in combo}) < len(combo):
                        continue
                    u = 0
                    for c in combo:
                        u |= c[2]
                    agg["combos"][key[2]] += 1
                    if u != FULL:
                        continue
                    if len(combo) == 3 and any((a[2] | b[2]) == FULL for a, b in itertools.combinations(combo, 2)):
                        continue
                    cost = sum(c[3] for c in combo)
                    gross = 1 - cost
                    net = gross - sum(FEE * c[3] * (1 - c[3]) for c in combo)
                    size = min(c[4] for c in combo)
                    fam = (key[2], len(combo), "+".join(sorted(c[1] for c in combo)))
                    agg["fam_n"][fam] += 1
                    agg["fam_best"][fam] = max(agg["fam_best"].get(fam, -9), gross)
                    if phase == "pre":
                        agg["fam_pre"][fam] += 1
                        agg["fam_best_pre"][fam] = max(agg["fam_best_pre"].get(fam, -9), gross)
                    if gross > 1e-9:
                        agg["gross_pos"][(phase, fam)] += 1
                    if net > 0:
                        agg["net_pos"][(phase, fam)] += 1
                    agg["rows"].append((round(net, 4), round(gross, 4), f[-20:], phase,
                                        [c[0] for c in combo], [c[3] for c in combo], size))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    plant = "--plant" in sys.argv
    files = args or sorted(glob.glob("data/snaps/*/*.json.gz"))
    agg = {"snaps": 0, "games": Counter(), "game_ids": set(), "combos": Counter(), "unparsed": Counter(),
           "fam_n": Counter(), "fam_best": {}, "fam_pre": Counter(), "fam_best_pre": {}, "gross_pos": Counter(),
           "net_pos": Counter(), "rows": []}
    for f in files:
        screen(f, agg, plant)
    print(f"snaps {agg['snaps']} ({files[0]} .. {files[-1]}) plant={plant}")
    print(f"distinct soccer games {len(agg['game_ids'])}; game-snaps by scope {dict(agg['games'])}; "
          f"combos with ask sum <= {CAP}: {dict(agg['combos'])}")
    print("unparsed/skipped legs:", agg["unparsed"].most_common(12))
    print("family (scope, legs, kinds) | true locks <= CAP | best gross | pre-game locks | best pre-game gross")
    for fam in sorted(agg["fam_n"]):
        print(" ", fam, agg["fam_n"][fam], round(agg["fam_best"][fam], 3), agg["fam_pre"][fam],
              round(agg["fam_best_pre"].get(fam, float("nan")), 3))
    print("gross>0 by (phase, family):", dict(agg["gross_pos"]))
    print("net>0 by (phase, family):", dict(agg["net_pos"]))
    rows = sorted(agg["rows"], key=lambda r: -r[0])
    print("closest pre-game locks (net, gross, snap, phase, legs, asks, size):")
    for r in [r for r in rows if r[3] == "pre"][:12]:
        print(" ", r)
    print("closest locks overall:")
    for r in rows[:12]:
        print(" ", r)


if __name__ == "__main__":
    main()
