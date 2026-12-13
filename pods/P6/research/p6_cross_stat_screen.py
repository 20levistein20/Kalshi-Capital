"""P6 ledger screen: player- and game-keyed CROSS-SERIES dominance locks (read-only on data/).

Every earlier P6 screen compared rungs inside one stat (one ladder) or one score grid. This one compares
DIFFERENT stat series that must nest, keyed by the same game and the same player (or team):

  2-leg subset  A => B   lock = YES B @ ya(B) + NO A @ 1-yb(A);   gross = yb(A) - ya(B)
  2-leg disjoint A => not B  lock = NO A + NO B;                   gross = yb(A) + yb(B) - 1
  3-leg Frechet A and B => C  lock = YES C + NO A + NO B;          gross = yb(A) + yb(B) - ya(C) - 1

Families (k means "k+", from the titles; only strict implications, all components non-negative):
  NBA  PTS k => PRA k; REB k => PRA k; AST k => PRA k; 3PT k => PTS 3k; 3D => 2D;
       PTS(A) k => PTSCOMBINED(A,B) k; Frechet PTS(A) a & PTS(B) b => PTSCOMBINED a+b;
       Frechet PTS a & REB b => PRA a+b (also PTS&AST, REB&AST); Frechet PTS 10 & REB 10 => 2D (and pairs);
       quarter/half totals: 1Q k => 1H k; 1H k, 1Q k, 2Q k, 3Q k, 4Q k => FG k (FG includes OT);
       Frechet 1Q a & 2Q b => 1H a+b.
  NFL  PASSCOMP k => PASSATT k; Frechet RECYDS a & RSHYDS b => RRYDS a+b (RRYDS = sum; RECYDS k =>
       RRYDS k is NOT strict: rushing yards can be negative, so it is left out); FIRSTTD(P) => TD(P) 1;
       FIRSTTD(P) => TEAMFIRSTTD(team,P); TEAMFIRSTTD(team,P) => TD(P) 1; FIRSTTD(P) => FIRSTTDTEAM(team);
       TIE => OT; 1HFT XY => 1H X and => GAME Y (GAME pays 0.50 on a tie, but 1HFT XY means Y won);
       WINMARGIN T a..b => SPREAD T k (k <= a); WINMARGIN T a..b disjoint SPREAD T k (k > b) and any
       SPREAD of the other team.
  NHL  GOAL k => PTS k; FIRSTGOAL(P) => GOAL(P) 1; 1PTOTAL k => TOTAL k.
(Protected 'PROT' series have their own settlement rules and are left out.)
Net subtracts the taker fee 0.07*P*(1-P) per leg (before the cent ceiling, an upper bound on net).
Size = min displayed size of the legs actually bought (YES leg: yas; NO leg: ybs).
Planted control: a copy of one snap with a PTS rung's bid forced 6c over its PRA ask must fire.
Usage (repo root): python3 -W ignore pods/P6/research/p6_cross_stat_screen.py [snap files...]
"""
import calendar, copy, glob, time, gzip, json, re, sys
from collections import Counter, defaultdict

FEE = 0.07


def fee(p):
    return FEE * p * (1 - p)


def tick(m):
    return (m.get("id") or "").split(":")[-1]


def index(markets):
    """-> dict (series, game, key, k) -> market. key = player/team code or ''. k = int or None."""
    ix = {}
    for m in markets:
        s, t = m.get("series") or "", tick(m)
        p = t.split("-")
        if len(p) < 3 or "PROT" in s:
            continue
        game = p[1]
        if len(p) == 4 and p[3].isdigit():          # SERIES-GAME-PLAYER-K
            ix[(s, game, p[2], int(p[3]))] = m
        elif len(p) == 4:                           # TEAMFIRSTTD: SERIES-GAME-TEAM-PLAYER
            ix[(s, game, p[2] + "|" + p[3], None)] = m
        elif len(p) == 3 and p[2].isdigit():        # SERIES-GAME-K (totals)
            ix[(s, game, "", int(p[2]))] = m
        elif len(p) == 3:                           # SERIES-GAME-CODE (2D/3D/FIRSTTD/OT/TIE/1HFT/...)
            ix[(s, game, p[2], None)] = m
    return ix


def legs_yes(m):   # buying YES
    return m.get("ya"), m.get("yas")


def legs_no(m):    # buying NO at 1 - yes bid
    yb = m.get("yb")
    return (None if yb is None else round(1 - yb, 4)), m.get("ybs")


def phase(buys, snap_ts):
    """'pre' if the snapshot is before the scheduled start (close - 48 h, the P6 start-guard convention)."""
    closes = [m.get("close") for m, _ in buys if m.get("close")]
    if not closes or snap_ts is None:
        return "?"
    return "pre" if snap_ts < min(closes) - 48 * 3600 else "in-play"


def evaluate(fam, buys, snap, agg):
    """buys: list of (market, 'Y'|'N'). Every combination listed is a lock by construction."""
    snap, snap_ts = snap if isinstance(snap, tuple) else (snap, None)
    ph = phase(buys, snap_ts)
    px, sz = [], []
    for m, side in buys:
        p, s = legs_yes(m) if side == "Y" else legs_no(m)
        if p is None or p <= 0:
            agg["onesided"][fam] += 1
            return
        px.append(p)
        sz.append(s or 0)
    gross = 1 - sum(px)
    net = gross - sum(fee(p) for p in px)
    agg["n"][fam] += 1
    if gross > agg["best"].get(fam, (-9,))[0]:
        agg["best"][fam] = (round(gross, 4), round(net, 4), min(sz), snap,
                            [(tick(m), side, p) for (m, side), p in zip(buys, px)])
    if gross > 0:
        agg["gross_pos"][fam] += 1
        agg["gross_pos_pre"][fam] += ph == "pre"
        agg["rows"].append((fam, snap, ph, round(gross, 4), round(net, 4), min(sz),
                            [(tick(m), side, p) for (m, side), p in zip(buys, px)]))
    if net > 0:
        agg["net_pos"][fam] += 1
        agg["net_pos_pre"][fam] += ph == "pre"
        if min(sz) >= 10 and ph == "pre":
            agg["net_pos_sized"][fam] += 1


def subset(fam, a, b, snap, agg):          # a => b
    evaluate(fam, [(b, "Y"), (a, "N")], snap, agg)


def disjoint(fam, a, b, snap, agg):        # a => not b
    evaluate(fam, [(a, "N"), (b, "N")], snap, agg)


def frechet(fam, a, b, c, snap, agg):      # a and b => c
    evaluate(fam, [(c, "Y"), (a, "N"), (b, "N")], snap, agg)


SPLIT2 = re.compile(r"^([A-Z]+\d+)([A-Z]+\d+)$")


def screen_markets(markets, snap, agg):
    ix = index(markets)
    by = defaultdict(dict)   # (series, game, key) -> {k: m}
    for (s, g, key, k), m in ix.items():
        by[(s, g, key)][k] = m
    games = defaultdict(set)
    for (s, g, key) in by:
        games[g].add(s)

    def ladder(s, g, key):
        return by.get((s, g, key), {})

    for (s, g, key), lad in list(by.items()):
        # ---------- NBA player stats ----------
        if s in ("KXNBAPTS", "KXNBAREB", "KXNBAAST"):
            pra = ladder("KXNBAPRA", g, key)
            for k, m in lad.items():
                for k2, m2 in pra.items():
                    if k2 <= k:
                        subset(f"NBA {s[5:]} k => PRA k'<=k", m, m2, snap, agg)
        if s == "KXNBA3PT":
            pts = ladder("KXNBAPTS", g, key)
            for k, m in lad.items():
                for k2, m2 in pts.items():
                    if k2 <= 3 * k:
                        subset("NBA 3PT k => PTS <=3k", m, m2, snap, agg)
        if s == "KXNBA3D" and (m2 := ladder("KXNBA2D", g, key).get(None)):
            subset("NBA 3D => 2D", lad[None], m2, snap, agg)
        if s == "KXNBAPTSCOMBINED":
            mm = SPLIT2.match(key)
            if mm:
                pl = {}
                for (s2, g2, key2) in by:
                    if s2 == "KXNBAPTS" and g2 == g:
                        for c in mm.groups():
                            if key2.endswith(c) and key2[: -len(c)].isalpha() and 2 <= len(key2) - len(c) <= 4:
                                pl[c] = ladder("KXNBAPTS", g, key2)
                if len(pl) == 2:
                    A, B = (pl[c] for c in mm.groups())
                    for kc, mc in lad.items():
                        for side in (A, B):
                            for k, m in side.items():
                                if k >= kc:
                                    subset("NBA PTS(A) k => COMBINED <=k", m, mc, snap, agg)
                        for ka, ma in A.items():
                            for kb, mb in B.items():
                                if ka + kb >= kc and ka < kc and kb < kc:
                                    frechet("NBA PTS(A) a & PTS(B) b => COMBINED <=a+b", ma, mb, mc, snap, agg)
        if s == "KXNBAPTS":
            pra = ladder("KXNBAPRA", g, key)
            dd = ladder("KXNBA2D", g, key).get(None)
            for other in ("KXNBAREB", "KXNBAAST"):
                o = ladder(other, g, key)
                for ka, ma in lad.items():
                    for kb, mb in o.items():
                        for kc, mc in pra.items():
                            if ka + kb >= kc and ka < kc and kb < kc:
                                frechet(f"NBA PTS a & {other[5:]} b => PRA <=a+b", ma, mb, mc, snap, agg)
                        if dd and ka >= 10 and kb >= 10:
                            frechet(f"NBA PTS10 & {other[5:]}10 => 2D", ma, mb, dd, snap, agg)
        if s == "KXNBAREB":
            pra = ladder("KXNBAPRA", g, key)
            dd = ladder("KXNBA2D", g, key).get(None)
            o = ladder("KXNBAAST", g, key)
            for ka, ma in lad.items():
                for kb, mb in o.items():
                    for kc, mc in pra.items():
                        if ka + kb >= kc and ka < kc and kb < kc:
                            frechet("NBA REB a & AST b => PRA <=a+b", ma, mb, mc, snap, agg)
                    if dd and ka >= 10 and kb >= 10:
                        frechet("NBA REB10 & AST10 => 2D", ma, mb, dd, snap, agg)
        # ---------- period totals (NBA quarters/halves, NHL 1st period) ----------
        if key == "" and s.endswith("TOTAL") and s not in ("KXNBATOTAL", "KXNHLTOTAL", "KXNBATEAMTOTAL"):
            sport = "KXNBA" if s.startswith("KXNBA") else ("KXNHL" if s.startswith("KXNHL") else None)
            per = s[len(sport):-len("TOTAL")] if sport else None
            if sport == "KXNBA" and per in ("1Q", "2Q", "3Q", "4Q", "1H"):
                targets = [("KXNBATOTAL", "FG")] + ([("KXNBA1HTOTAL", "1H")] if per == "1Q" else [])
                for ts, tn in targets:
                    for k, m in lad.items():
                        for k2, m2 in ladder(ts, g, "").items():
                            if k2 <= k:
                                subset(f"NBA {per} k => {tn} <=k", m, m2, snap, agg)
                if per == "1Q":
                    for ka, ma in lad.items():
                        for kb, mb in ladder("KXNBA2QTOTAL", g, "").items():
                            for kc, mc in ladder("KXNBA1HTOTAL", g, "").items():
                                if ka + kb >= kc and ka < kc and kb < kc:
                                    frechet("NBA 1Q a & 2Q b => 1H <=a+b", ma, mb, mc, snap, agg)
            if sport == "KXNHL" and per == "1P":
                for k, m in lad.items():
                    for k2, m2 in ladder("KXNHLTOTAL", g, "").items():
                        if k2 <= k:
                            subset("NHL 1P k => FG <=k", m, m2, snap, agg)
        # ---------- NFL ----------
        if s == "KXNFLPASSCOMP":
            for k, m in lad.items():
                for k2, m2 in ladder("KXNFLPASSATT", g, key).items():
                    if k2 <= k:
                        subset("NFL PASSCOMP k => PASSATT <=k", m, m2, snap, agg)
        if s == "KXNFLRECYDS":
            for ka, ma in lad.items():
                for kb, mb in ladder("KXNFLRSHYDS", g, key).items():
                    for kc, mc in ladder("KXNFLRRYDS", g, key).items():
                        if ka + kb >= kc and ka < kc and kb < kc:
                            frechet("NFL RECYDS a & RSHYDS b => RRYDS <=a+b", ma, mb, mc, snap, agg)
        if s == "KXNFLFIRSTTD" and None in lad:
            a = lad[None]
            if (m2 := ladder("KXNFLTD", g, key).get(1)):
                subset("NFL FIRSTTD(P) => TD(P) 1", a, m2, snap, agg)
            for (s2, g2, key2), lad2 in by.items():
                if g2 != g or None not in lad2:
                    continue
                if s2 == "KXNFLTEAMFIRSTTD":
                    team, pl = key2.split("|")
                    if key == team + pl:
                        subset("NFL FIRSTTD(P) => TEAMFIRSTTD(P)", a, lad2[None], snap, agg)
                if s2 == "KXNFLFIRSTTDTEAM" and key.startswith(key2) and key[len(key2):][:1].isalpha():
                    subset("NFL FIRSTTD(P) => FIRSTTDTEAM(team)", a, lad2[None], snap, agg)
        if s == "KXNFLTEAMFIRSTTD" and None in lad:
            team, pl = key.split("|")
            if (m2 := ladder("KXNFLTD", g, team + pl).get(1)):
                subset("NFL TEAMFIRSTTD(P) => TD(P) 1", lad[None], m2, snap, agg)
        if s == "KXNFLTIE" and key == "Y" and (m2 := ladder("KXNFLOT", g, "Y").get(None)):
            subset("NFL TIE => OT", lad[None], m2, snap, agg)
        if s == "KXNFL1HFT" and None in lad:
            teams = {k2 for (s2, g2, k2) in by if s2 == "KXNFLGAME" and g2 == g}
            for x in teams:
                if key.startswith(x) and key[len(x):] in teams:
                    y = key[len(x):]
                    if (m2 := ladder("KXNFLGAME", g, y).get(None)):
                        subset("NFL 1HFT XY => GAME Y", lad[None], m2, snap, agg)
                    if (m2 := ladder("KXNFL1H", g, x).get(None)):
                        subset("NFL 1HFT XY => 1H X", lad[None], m2, snap, agg)
        if s == "KXNFLWINMARGIN" and None in lad:
            mm = re.match(r"^([A-Z]+?)(\d+)TO(\d+)$", key)
            if mm:
                t, lo, hi = mm.group(1), int(mm.group(2)), int(mm.group(3))
                for (s2, g2, k2), lad2 in by.items():
                    if s2 != "KXNFLSPREAD" or g2 != g:
                        continue
                    sm = re.match(r"^([A-Z]+?)(\d+)$", k2)
                    if not sm or None not in lad2:
                        continue
                    t2, k = sm.group(1), int(sm.group(2))   # T2 wins by >= k
                    if t2 == t and k <= lo:
                        subset("NFL WINMARGIN T a..b => SPREAD T k<=a", lad[None], lad2[None], snap, agg)
                    elif t2 == t and k > hi:
                        disjoint("NFL WINMARGIN T a..b vs SPREAD T k>b", lad[None], lad2[None], snap, agg)
                    elif t2 != t:
                        disjoint("NFL WINMARGIN T vs SPREAD other", lad[None], lad2[None], snap, agg)
        # ---------- NHL ----------
        if s == "KXNHLGOAL":
            for k, m in lad.items():
                for k2, m2 in ladder("KXNHLPTS", g, key).items():
                    if k2 <= k:
                        subset("NHL GOAL k => PTS <=k", m, m2, snap, agg)
        if s == "KXNHLFIRSTGOAL" and None in lad and (m2 := ladder("KXNHLGOAL", g, key).get(1)):
            subset("NHL FIRSTGOAL(P) => GOAL(P) 1", lad[None], m2, snap, agg)


def new_agg():
    return {"n": Counter(), "onesided": Counter(), "gross_pos": Counter(), "net_pos": Counter(),
            "net_pos_sized": Counter(), "gross_pos_pre": Counter(), "net_pos_pre": Counter(), "best": {}, "rows": []}


def control(f):
    d = json.load(gzip.open(f))
    ms = copy.deepcopy(d["markets"])
    ix = index(ms)
    for (s, g, key, k), m in ix.items():
        if s == "KXNBAPTS" and (m2 := ix.get(("KXNBAPRA", g, key, k))) and 0.1 <= (m2.get("ya") or 0) <= 0.85:
            m["yb"], m["ybs"] = round(m2["ya"] + 0.06, 2), 50
            agg = new_agg()
            screen_markets(ms, "control", agg)
            return tick(m), tick(m2), agg["net_pos"]["NBA PTS k => PRA k'<=k"]
    return None


def main():
    files = sys.argv[1:] or sorted(glob.glob("data/snaps/*/*.json.gz"))
    agg = new_agg()
    for f in files:
        d = json.load(gzip.open(f))
        if not d.get("ok", True):
            continue
        day, hm = f.split("snaps/")[-1].replace(".json.gz", "").split("/")
        ts = calendar.timegm(time.strptime(day + hm, "%Y-%m-%d%H%M"))
        screen_markets(d["markets"], (f.split("snaps/")[-1], ts), agg)
    print(f"snaps: {len(files)} ({files[0]} .. {files[-1]})")
    print("| family | checks | one-sided | gross>0 (pre-game) | net>0 (pre-game) | net>0 pre-game size>=10 | best gross | its net | size | snap |")
    for fam in sorted(set(agg["n"]) | set(agg["onesided"])):
        b = agg["best"].get(fam)
        print(f"| {fam} | {agg['n'][fam]} | {agg['onesided'][fam]} | {agg['gross_pos'][fam]} "
              f"({agg['gross_pos_pre'][fam]}) | {agg['net_pos'][fam]} ({agg['net_pos_pre'][fam]}) | {agg['net_pos_sized'][fam]} | "
              + (f"{b[0]:+.3f} | {b[1]:+.3f} | {b[2]} | {b[3]} |" if b else "- | - | - | - |"))
    print("\nbest combo per family:")
    for fam, b in sorted(agg["best"].items()):
        print(" ", fam, b[3], b[4])
    print(f"\ngross>0 rows ({len(agg['rows'])}, first 40):")
    for r in sorted(agg["rows"], key=lambda r: -r[4])[:40]:
        print(" ", r)
    for f in reversed(files):
        c = control(f)
        if c:
            print("\nplanted control (PTS bid := PRA ask + 6c, size 50):", f, c, "-> fires" if c[2] else "-> MISSED")
            break


if __name__ == "__main__":
    main()
