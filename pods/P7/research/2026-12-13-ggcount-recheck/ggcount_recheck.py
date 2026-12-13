"""EVENTS-006 recheck (P7 researcher, 2026-12-13 ~11:10-11:19Z). Paper only, public Kalshi reads only.

Same method as ../2026-12-11-ggcount-implied/ggcount_model.py (copied here as prior_ggcount_model_20261211.py):
independent Poisson-binomial over a film's KXGGWINNER legs, scheme A normalisation (mids incl. Tie; scale down
only if the category sums > 1; Tie never credited), plus comonotone / Gaussian-copula / all-legs-at-ask bounds.
New here: every leg re-priced live, two more categories (CACTR27, ANI27), eight more films whose count strikes
have a mid in 0.20-0.80, full-depth count books, and the actionable NO (and YES) edge net of the fund's taker fee
(engine/fees.py kalshi_fee, series KXGGCOUNT fee_type quadratic, multiplier 1.0 per data/cache/kalshi_series.json).

Every price below is copied from a tool response; the fetch time is on each block (UTC, 2026-12-13).
A null YES bid is entered as 0.00.
"""
import math
import os
import sys
from statistics import NormalDist

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")))
from engine.fees import kalshi_fee  # read-only use of the fund's fee function  # noqa: E402

# ---------------------------------------------------------------- KXGGWINNER legs (get_event_odds) ----------
# event -> (fetched_at, {leg: (yes_bid, yes_ask)}); ALL legs of each event incl. Tie
EVENTS = {
    "COM27":   ("11:11:30Z", {"WIL": (.35, .38), "TIE": (0, .01), "PRO": (.08, .09), "OBS": (.01, .04),
                              "IPLA": (0, .06), "INV": (.44, .45), "DEB": (.07, .08)}),
    "DIR27":   ("11:11:30Z", {"JEIS": (.01, .03), "TIE": (0, .01), "OWIL": (.01, .04), "MMCD": (.01, .02),
                              "JAMB": (.22, .24), "CNOL": (.67, .68), "AINA": (.01, .03)}),
    "DRA27":   ("11:11:39Z", {"CLU": (0, .02), "TIE": (0, .01), "POS": (.06, .09), "ODY": (.39, .41),
                              "FJO": (0, .01), "BOL": (.50, .52), "ALL": (.02, .03)}),
    "SCR27":   ("11:11:39Z", {"WIL": (.18, .23), "TIE": (0, .01), "POS": (.04, .05), "INV": (.39, .45),
                              "DEB": (.01, .02), "BOL": (.20, .29), "ALL": (.01, .02)}),
    "DACTR27": ("11:11:44Z", {"EBLU": (.01, .06), "VEIF": (.07, .12), "TIE": (0, .01), "SHUL": (.09, .18),
                              "RREI": (.01, .02), "LSEY": (0, .02), "JDOY": (.69, .77)}),
    "DACTO27": ("11:11:44Z", {"TIE": (0, .02), "SSTA": (0, .03), "RPAT": (0, .03), "PPAS": (0, .04),
                              "MDAM": (.18, .21), "JOH": (0, .09), "ASCO": (.72, .79)}),
    "CACTO27": ("11:11:49Z", {"YBOR": (.01, .02), "TIE": (0, .01), "TCRU": (.03, .05), "SROG": (.01, .02),
                              "RGOS": (0, .01), "JMAL": (.83, .84), "AIPP": (.09, .15)}),
    "CACTR27": ("11:11:49Z", {"HEIN": (.01, .02), "ZEN": (0, .04), "TIE": (0, .01), "OWIL": (.01, .05),
                              "OCOL": (.01, .03), "JMOR": (.83, .85), "INAV": (.12, .18)}),
    "SACTR27": ("11:11:53Z", {"TOKA": (.17, .23), "TIE": (0, .05), "SMOR": (.04, .11), "SHUL": (.01, .02),
                              "PCRU": (.44, .54), "KOFL": (0, .01), "AHAT": (.22, .23)}),
    "SACTO27": ("11:11:53Z", {"AGAR": (.22, .28), "TIE": (0, .03), "SROC": (.02, .08), "PGIA": (.32, .38),
                              "JLEG": (.07, .12), "GUI": (.21, .23), "ENOR": (0, .05)}),
    "NEL27":   ("11:11:57Z", {"TIE": (0, .03), "POS": (.13, .22), "MIN": (.01, .06), "LAB": (.69, .76),
                              "FJO": (.01, .07), "FAT": (.01, .06), "ALL": (.01, .09)}),
    "BOX27":   ("11:11:57Z", {"YOU": (.49, .57), "TOY": (.01, .06), "TIE": (.01, .05), "THE": (.15, .23),
                              "SPI": (.01, .08), "OBS": (.10, .19), "MIC": (.01, .06), "GOD": (.01, .05),
                              "BAC": (.01, .05)}),
    "SCORE27": ("11:12:03Z", {"TIE": (.01, .05), "THE": (.52, .62), "PRO": (.03, .12), "LAB": (.03, .12),
                              "DUN": (.05, .14), "BEH": (.08, .17), "ART": (.01, .08)}),
    "SONG27":  ("11:12:03Z", {"YOU": (.05, .10), "WHE": (.01, .05), "TIE": (.01, .05), "THI": (.08, .14),
                              "THE": (.01, .05), "LAN": (.58, .60), "IKN": (.21, .31)}),
    "ANI27":   ("11:17:40Z", {"IRO": (.01, .03), "COY": (.01, .05), "WIL": (.94, .95), "TOY": (0, .02),
                              "TIE": (0, .02), "TAN": (0, .06), "RAY": (0, .04)}),
}

# ---------------------------------------------------------------- film -> its legs ---------------------------
# Film-named legs (picture, screenplay, score, box office, animated, non-English) carry the film in the Kalshi
# title. Person legs (acting, director) and song legs do not: mapped from the published nominee list
# (ABC7 "2027 Golden Globes: Every nominee in film, television and podcast", stored copy retrieved 2026-12-12
# 16:49Z; the KUOW/NPR list used on 12-11 could not be fetched this run). Every film's leg count equals its
# GGCOUNT ladder length (Kalshi lists strikes 1..n_categories), which cross-checks the mapping.
FILMS = {
    "AAS": ("All of a Sudden", [("DRA27", ["ALL"]), ("NEL27", ["ALL"]), ("DACTR27", ["VEIF"]),
                                ("SACTR27", ["TOKA"]), ("SCR27", ["ALL"])]),
    "ODY": ("The Odyssey", [("DRA27", ["ODY"]), ("BOX27", ["THE"]), ("DACTO27", ["MDAM"]),
                            ("SACTR27", ["AHAT", "SMOR"]), ("SACTO27", ["JLEG"]), ("DIR27", ["CNOL"]),
                            ("SCORE27", ["THE"]), ("SONG27", ["WHE"])]),
    "WHN": ("Wild Horse Nine", [("COM27", ["WIL"]), ("CACTO27", ["JMAL"]), ("SACTO27", ["SROC"]),
                                ("DIR27", ["MMCD"]), ("SCR27", ["WIL"])]),
    "INV": ("The Invite", [("COM27", ["INV"]), ("CACTR27", ["OWIL"]), ("CACTO27", ["SROG"]),
                           ("SACTR27", ["PCRU"]), ("SACTO27", ["ENOR"]), ("DIR27", ["OWIL"]), ("SCR27", ["INV"])]),
    "POS": ("Possible Love", [("DRA27", ["POS"]), ("NEL27", ["POS"]), ("DACTR27", ["JDOY"]), ("SCR27", ["POS"])]),
    "DEB": ("The Debut", [("COM27", ["DEB"]), ("CACTR27", ["JMOR"]), ("SACTO27", ["PGIA"]), ("DIR27", ["JEIS"]),
                          ("SCR27", ["DEB"]), ("SONG27", ["THI"])]),
    "LBN": ("La Bola Negra", [("DRA27", ["BOL"]), ("NEL27", ["LAB"]), ("SACTO27", ["GUI"]), ("DIR27", ["JAMB"]),
                              ("SCR27", ["BOL"]), ("SCORE27", ["LAB"]), ("SONG27", ["LAN"])]),
    "TS5": ("Toy Story 5", [("ANI27", ["TOY"]), ("BOX27", ["TOY"]), ("SONG27", ["IKN"])]),
    "PHM": ("Project Hail Mary", [("COM27", ["PRO"]), ("CACTO27", ["RGOS"]), ("SCORE27", ["PRO"])]),
    "OBS": ("Obsession", [("COM27", ["OBS"]), ("BOX27", ["OBS"]), ("CACTR27", ["INAV"])]),
    "ART": ("Artificial", [("CACTO27", ["YBOR"]), ("SACTO27", ["AGAR"]), ("SCORE27", ["ART"])]),
}
LADDER_LEN = {"AAS": 5, "ODY": 8, "WHN": 5, "INV": 7, "POS": 4, "DEB": 6, "LBN": 7, "TS5": 3, "PHM": 3,
              "OBS": 3, "ART": 3}

# ---------------------------------------------------------------- KXGGCOUNT books (get_market_orderbook) -----
# Bid ladders as returned (ascending; best bid last). YES ask = 1 - best NO bid; NO ask = 1 - best YES bid.
# Fetched 11:17:4x-11:18:45Z (see books_raw.txt for per-batch times). vol24 from get_event_odds 11:10:34-11:11:15Z.
BOOKS = {
    "AAS-1": ("11:17:56Z", [(.35, 5), (.37, 300), (.38, 5)], [(.33, 49), (.34, 5), (.54, 200)], 0),
    "AAS-2": ("11:18:15Z", [(.05, 200), (.07, 5)], [(.30, 150), (.62, 100), (.85, 200)], 0),
    "AAS-3": ("11:18:15Z", [(.01, .01)], [(.28, 145), (.94, 200)], 0),
    "AAS-4": ("11:18:19Z", [(.01, .01)], [(.51, 312), (.95, 200)], 0),
    "AAS-5": ("11:18:19Z", [(.01, .01)], [(.23, 151), (.95, 200)], 0),
    "ODY-1": ("11:18:08Z", [(.50, 278), (.78, 5), (.92, 200)], [(.02, 100), (.03, 1)], 0),
    "ODY-2": ("11:18:01Z", [(.57, 20), (.79, 200), (.80, 5)], [(.03, 1), (.12, 444)], 0),
    "ODY-3": ("11:17:56Z", [(.28, 5), (.58, 200), (.59, 5)], [(.32, 200), (.33, 100), (.34, 200)], 0),
    "ODY-4": ("11:18:01Z", [(.11, 54), (.29, 200), (.30, 5)], [(.33, 50), (.34, 47), (.61, 200)], 0),
    "ODY-5": ("11:18:08Z", [(.03, 100), (.09, 200), (.11, 5)], [(.45, 53), (.56, 80), (.81, 200)], 0),
    "ODY-6": ("11:18:24Z", [(.01, 1234.01), (.02, 5)], [(.36, 56), (.92, 200)], 0),
    "ODY-7": ("11:18:24Z", [(.01, .01)], [(.56, 48), (.95, 200)], 0),
    "ODY-8": ("11:18:24Z", [(.01, .01)], [(.40, 394), (.95, 200)], 0),
    "WHN-1": ("11:18:08Z", [(.55, 100), (.90, 200), (.91, 5)], [(.01, .01), (.03, 1)], 0),
    "WHN-2": ("11:17:56Z", [(.25, 44), (.52, 200), (.56, 5)], [(.17, 49), (.18, 33), (.38, 200)], 0),
    "WHN-3": ("11:18:01Z", [(.02, 35), (.12, 200), (.16, 5)], [(.43, 54), (.44, 4), (.78, 200)], 0),
    "WHN-4": ("11:18:15Z", [(.01, .01)], [(.16, 151), (.94, 200)], 0),
    "WHN-5": ("11:18:19Z", [(.01, .01)], [(.32, 148), (.95, 200)], 0),
    "INV-1": ("11:18:30Z", [(.36, 52), (.64, 200), (.66, 30), (.67, 5)], [(.13, 95), (.26, 200), (.27, 356)], 40),
    "INV-2": ("11:18:30Z", [(.13, 60), (.28, 200), (.29, 5)], [(.63, 100), (.64, 256)], 0),
    "LBN-3": ("11:18:30Z", [(.12, 146), (.48, 200), (.49, 5)], [(.22, 57), (.25, 8.97), (.42, 200)], 0),
    "LBN-4": ("11:18:35Z", [(.05, 100), (.09, 5), (.22, 324)], [(.41, 49), (.50, 80), (.69, 200)], 0),
    "POS-1": ("11:18:35Z", [(.19, 5), (.67, 200), (.68, 5)], [(.10, 156), (.11, 145), (.23, 200)], 0),
    "POS-2": ("11:18:40Z", [(.03, 42), (.15, 200), (.16, 5)], [(.14, 661), (.15, 148), (.75, 200)], 0),
    "DEB-2": ("11:18:35Z", [(.10, 45), (.34, 200), (.35, 5)], [(.17, 49), (.18, 348), (.56, 200)], 0),
    "TS5-1": ("11:18:40Z", [(.05, 42), (.26, 200), (.27, 5)], [(.33, 109), (.34, 5), (.65, 300)], 0),
    "PHM-1": ("11:18:40Z", [(.08, 1), (.16, 205), (.17, 5)], [(.38, 5), (.45, 50), (.74, 200)], 0),
    "OBS-1": ("11:18:45Z", [(.04, 39), (.17, 200), (.18, 5)], [(.06, 1586), (.07, 100), (.73, 200)], 0),
    "ART-1": ("11:18:45Z", [(.06, 152), (.08, 60), (.21, 200), (.22, 5)], [(.10, 751), (.11, 150), (.69, 200)], 0),
}
# Only the top 2-4 levels of each side are kept above (the full returned ladders are in books_raw.txt);
# deeper levels sit >= 20c away from the touch and do not change any number below.


def mids(ev):
    m = {k: (b + a) / 2 for k, (b, a) in EVENTS[ev][1].items()}
    s = sum(m.values())
    return ({k: v / s for k, v in m.items()} if s > 1 else m), s


def film_ps(film, which="A"):
    out = []
    for ev, legs in FILMS[film][1]:
        if which == "A":
            m, _ = mids(ev)
            out.append(sum(m[x] for x in legs))
        else:  # raw YES bid ("bid") or YES ask ("ask"), unnormalised
            i = 0 if which == "bid" else 1
            out.append(min(1.0, sum(EVENTS[ev][1][x][i] for x in legs)))
    return out


def pb(ps):
    dist = [1.0]
    for p in ps:
        new = [0.0] * (len(dist) + 1)
        for j, q in enumerate(dist):
            new[j] += q * (1 - p)
            new[j + 1] += q * p
        dist = new
    return dist


def atleast(ps, k):
    return sum(pb(ps)[k:])


def comonotone(ps, k):
    s = sorted(ps, reverse=True)
    return s[k - 1] if k <= len(s) else 0.0


def copula(ps, k, rho, n=400):
    N = NormalDist()
    th = [N.inv_cdf(min(max(p, 1e-9), 1 - 1e-9)) for p in ps]
    tot = wsum = 0.0
    for i in range(n):
        z = -6 + 12 * (i + 0.5) / n
        w = math.exp(-z * z / 2)
        tot += w * atleast([N.cdf((t - math.sqrt(rho) * z) / math.sqrt(1 - rho)) for t in th], k)
        wsum += w
    return tot / wsum


def upper_any_dep(ps, k):
    s = sorted(ps)
    n = len(s)
    return min(min(1.0, sum(s[: n - j]) / (k - j)) for j in range(k))


def book_view(key):
    _, yes, no, vol = BOOKS[key]
    yb, ybs = yes[-1]
    nb, nbs = no[-1]
    no_asks = [(round(1 - p, 2), s) for p, s in reversed(yes)]   # NO ask levels, best first
    yes_asks = [(round(1 - p, 2), s) for p, s in reversed(no)]   # YES ask levels, best first
    return yb, ybs, round(1 - nb, 2), nbs, nb, nbs, round(1 - yb, 2), ybs, no_asks, yes_asks, vol


def fee_pc(px, qty):
    """Fund taker fee per contract on one order of qty at px (engine/fees.kalshi_fee, M=1)."""
    q = max(1, int(round(qty))) if qty >= 1 else 1
    return kalshi_fee(px, q, mult=1.0) / q


if __name__ == "__main__":
    print("== Category sums of mids incl. Tie (normaliser applied when > 1) ==")
    for ev in EVENTS:
        print(f"  {ev:8s} {EVENTS[ev][0]}  sum={mids(ev)[1]:.3f}")
    print()
    print("== Film legs (scheme A normalised mid | YES bid/ask) ==")
    for f, (name, legs) in FILMS.items():
        ps = film_ps(f)
        assert len(legs) == LADDER_LEN[f], f
        parts = ", ".join(f"{ev}-{'+'.join(l)} {p:.3f}" for (ev, l), p in zip(legs, ps))
        print(f"  {f} {name}: n={len(legs)} (ladder {LADDER_LEN[f]}) E[wins]={sum(ps):.3f} :: {parts}")
    print()
    hdr = ("strike  | YES bid xsz / YES ask xsz | NO bid xsz / NO ask xsz | v24 | indep  com    cop.3  "
           "ask-ind bid-ind anyUB | NO edge@ask (after fee, 1-lot / full-lot) | NO size with edge>=3c | "
           "YES edge@ask")
    print(hdr)
    rows = []
    for key in BOOKS:
        f, k = key.split("-")
        k = int(k)
        ps = film_ps(f)
        ind = atleast(ps, k)
        com = comonotone(ps, k)
        cop = {r: copula(ps, k, r) for r in (0.1, 0.3, 0.5)}
        ask_ind = atleast(film_ps(f, "ask"), k)
        bid_ind = atleast(film_ps(f, "bid"), k)
        ub = upper_any_dep(ps, k)
        yb, ybs, ya, yas, nb, nbs, na, nas, no_asks, yes_asks, vol = book_view(key)
        # conservative YES fair for a NO buyer: the highest of indep / comonotone / copula(rho<=0.5)
        hi = max(ind, com, *cop.values())
        lo = min(ind, com, *cop.values())
        no_edge_1 = (1 - ind) - na - fee_pc(na, 1)
        no_edge_full = (1 - ind) - na - fee_pc(na, nas)
        no_edge_cons = (1 - hi) - na - fee_pc(na, nas)
        no_edge_askb = (1 - ask_ind) - na - fee_pc(na, nas)
        # size on the NO side whose edge (indep fair, fee on that level's own lot) is >= 3c
        sz3 = sum(s for p, s in no_asks if (1 - ind) - p - fee_pc(p, s) >= 0.03)
        yes_edge = ind - ya - fee_pc(ya, yas)
        yes_edge_cons = lo - ya - fee_pc(ya, yas)
        rows.append((key, ind, com, cop, ask_ind, bid_ind, ub, yb, ybs, ya, yas, nb, nbs, na, nas, vol,
                     no_edge_1, no_edge_full, no_edge_cons, no_edge_askb, sz3, yes_edge, yes_edge_cons))
        print(f"{key:7s} | {yb:.2f}x{ybs:g} / {ya:.2f}x{yas:g} | {nb:.2f}x{nbs:g} / {na:.2f}x{nas:g} | {vol:g} | "
              f"{ind:.3f} {com:.3f} {cop[0.3]:.3f} {ask_ind:.3f} {bid_ind:.3f} {ub:.3f} | "
              f"{100*no_edge_1:+.1f}c / {100*no_edge_full:+.1f}c (cons {100*no_edge_cons:+.1f}c, legs@ask "
              f"{100*no_edge_askb:+.1f}c) | {sz3:g} | {100*yes_edge:+.1f}c (cons {100*yes_edge_cons:+.1f}c)")
    print()
    mid_gap = []
    for r in rows:
        key, ind = r[0], r[1]
        mid = (r[7] + r[9]) / 2
        mid_gap.append((key, mid, ind, 100 * (mid - ind)))
    print("== Count mid minus independent implied (the EVENTS-006 'gap'), strikes with mid in [0.20, 0.80] ==")
    for key, mid, ind, g in mid_gap:
        if 0.20 <= mid <= 0.80:
            print(f"  {key:7s} mid {mid:.3f}  implied {ind:.3f}  gap {g:+.1f}c  {'>=3c' if abs(g) >= 3 else '<3c'}")
    print()
    print("== NO-buy test as pre-declared (NO ask <= 1 - fair - fee - 3c), fair = independent ==")
    hits = [r for r in rows if r[17] >= 0.03]
    for r in hits:
        print(f"  PASS {r[0]}: NO ask {r[13]:.2f} x{r[14]:g}  edge {100*r[17]:+.1f}c  (conservative fair "
              f"{100*r[18]:+.1f}c, legs-at-ask {100*r[19]:+.1f}c)")
    if not hits:
        print("  none")
    print()
    print("== NO ask ladder, level by level (fee on that level's whole lot), for every strike passing above ==")
    print("   fair columns: indep | Gaussian copula rho=0.3 | comonotone (w=1) | all film legs at YES ask (indep)")
    for r in hits:
        key = r[0]
        f, k = key.split("-")
        k = int(k)
        ps = film_ps(f)
        fairs = (r[1], r[3][0.3], r[2], r[4])
        cum = 0
        for p, s in book_view(key)[8][:3]:
            cum += s
            fe = fee_pc(p, s)
            e = [100 * ((1 - fv) - p - fe) for fv in fairs]
            print(f"  {key:6s} NO @{p:.2f} x{s:g} (cum {cum:g}) fee {100*fe:.2f}c/ct -> edge "
                  f"{e[0]:+.1f} | {e[1]:+.1f} | {e[2]:+.1f} | {e[3]:+.1f} c")
    print()
    print("== YES-buy (reverse) check: YES ask <= fair - fee - 3c ==")
    yh = [r for r in rows if r[21] >= 0.03]
    for r in yh:
        print(f"  PASS {r[0]}: YES ask {r[9]:.2f} x{r[10]:g}  edge {100*r[21]:+.1f}c (cons {100*r[22]:+.1f}c)")
    if not yh:
        print("  none")
