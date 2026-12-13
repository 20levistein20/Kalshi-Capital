"""KXGGCOUNT implied-value check from KXGGWINNER category legs (snapshot 2026-12-11 ~15:10-15:11Z).

Every number below was copied from a get_event_odds response (yes_bid_dollars / yes_ask_dollars).
A missing YES bid (null) is entered as 0.00, so that leg's mid = ask/2.
"""
import math
from itertools import product
from statistics import NormalDist

# event -> {leg ticker suffix: (yes_bid, yes_ask)}  -- ALL legs of each event, incl. Tie
EVENTS = {
    "KXGGWINNER-DRA27": {"CLU": (0.00, 0.02), "TIE": (0.00, 0.01), "POS": (0.05, 0.09), "ODY": (0.39, 0.40),
                          "FJO": (0.00, 0.01), "BOL": (0.49, 0.52), "ALL": (0.02, 0.03)},
    "KXGGWINNER-COM27": {"WIL": (0.35, 0.40), "TIE": (0.00, 0.01), "PRO": (0.08, 0.10), "OBS": (0.01, 0.02),
                          "IPLA": (0.00, 0.02), "INV": (0.45, 0.50), "DEB": (0.07, 0.09)},
    "KXGGWINNER-DIR27":  {"JEIS": (0.00, 0.03), "TIE": (0.00, 0.01), "OWIL": (0.00, 0.04), "MMCD": (0.01, 0.02),
                          "JAMB": (0.21, 0.26), "CNOL": (0.71, 0.72), "AINA": (0.00, 0.01)},
    "KXGGWINNER-SCR27":  {"WIL": (0.29, 0.31), "TIE": (0.00, 0.01), "POS": (0.07, 0.08), "INV": (0.21, 0.24),
                          "DEB": (0.01, 0.02), "BOL": (0.32, 0.33), "ALL": (0.02, 0.09)},
    "KXGGWINNER-DACTR27": {"EBLU": (0.01, 0.05), "VEIF": (0.06, 0.08), "TIE": (0.00, 0.01), "SHUL": (0.09, 0.14),
                           "RREI": (0.01, 0.02), "LSEY": (0.00, 0.02), "JDOY": (0.79, 0.84)},
    "KXGGWINNER-DACTO27": {"TIE": (0.00, 0.02), "SSTA": (0.00, 0.03), "RPAT": (0.00, 0.03), "PPAS": (0.00, 0.04),
                           "MDAM": (0.18, 0.21), "JOH": (0.00, 0.09), "ASCO": (0.72, 0.78)},
    "KXGGWINNER-CACTO27": {"YBOR": (0.01, 0.02), "TIE": (0.00, 0.02), "TCRU": (0.02, 0.05), "SROG": (0.01, 0.02),
                           "RGOS": (0.00, 0.04), "JMAL": (0.84, 0.87), "AIPP": (0.11, 0.16)},
    "KXGGWINNER-SACTR27": {"TOKA": (0.17, 0.23), "TIE": (0.00, 0.05), "SMOR": (0.05, 0.12), "SHUL": (0.01, 0.07),
                           "PCRU": (0.36, 0.43), "KOFL": (0.00, 0.05), "AHAT": (0.22, 0.27)},
    "KXGGWINNER-SACTO27": {"AGAR": (0.22, 0.25), "TIE": (0.00, 0.03), "SROC": (0.02, 0.07), "PGIA": (0.32, 0.38),
                           "JLEG": (0.10, 0.13), "GUI": (0.22, 0.23), "ENOR": (0.00, 0.04)},
    "KXGGWINNER-NEL27":  {"TIE": (0.00, 0.05), "POS": (0.27, 0.36), "MIN": (0.01, 0.06), "LAB": (0.45, 0.48),
                          "FJO": (0.02, 0.11), "FAT": (0.01, 0.07), "ALL": (0.03, 0.12)},
    "KXGGWINNER-BOX27":  {"YOU": (0.52, 0.57), "TOY": (0.01, 0.06), "TIE": (0.01, 0.05), "THE": (0.16, 0.24),
                          "SPI": (0.01, 0.09), "OBS": (0.11, 0.18), "MIC": (0.01, 0.06), "GOD": (0.01, 0.05),
                          "BAC": (0.01, 0.05)},
    "KXGGWINNER-SCORE27": {"TIE": (0.01, 0.05), "THE": (0.52, 0.61), "PRO": (0.03, 0.12), "LAB": (0.03, 0.12),
                           "DUN": (0.05, 0.14), "BEH": (0.08, 0.17), "ART": (0.01, 0.08)},
    "KXGGWINNER-SONG27": {"YOU": (0.04, 0.11), "WHE": (0.01, 0.06), "TIE": (0.01, 0.05), "THI": (0.01, 0.06),
                          "THE": (0.01, 0.06), "LAN": (0.54, 0.63), "IKN": (0.21, 0.30)},
}

# film -> list of (event, [leg suffixes belonging to the film in that event])
FILMS = {
    "AAS (All of a Sudden)": {"k": 1, "dlp": (0.36, 0.46), "legs": [
        ("KXGGWINNER-DRA27", ["ALL"]), ("KXGGWINNER-NEL27", ["ALL"]), ("KXGGWINNER-DACTR27", ["VEIF"]),
        ("KXGGWINNER-SACTR27", ["TOKA"]), ("KXGGWINNER-SCR27", ["ALL"])]},
    "ODY (The Odyssey)": {"k": 3, "dlp": (0.58, 0.68), "legs": [
        ("KXGGWINNER-DRA27", ["ODY"]), ("KXGGWINNER-BOX27", ["THE"]), ("KXGGWINNER-DACTO27", ["MDAM"]),
        ("KXGGWINNER-SACTR27", ["AHAT", "SMOR"]), ("KXGGWINNER-SACTO27", ["JLEG"]), ("KXGGWINNER-DIR27", ["CNOL"]),
        ("KXGGWINNER-SCORE27", ["THE"]), ("KXGGWINNER-SONG27", ["WHE"])]},
    "WHN (Wild Horse Nine)": {"k": 2, "dlp": (0.55, 0.65), "legs": [
        ("KXGGWINNER-COM27", ["WIL"]), ("KXGGWINNER-CACTO27", ["JMAL"]), ("KXGGWINNER-SACTO27", ["SROC"]),
        ("KXGGWINNER-DIR27", ["MMCD"]), ("KXGGWINNER-SCR27", ["WIL"])]},
}


def mids(ev, scheme):
    """Per-leg probability for one category event.
    A: mids incl. Tie leg; if sum > 1 scale all down to sum 1 (else leave). Tie never counts for the film.
    B: drop Tie leg; same rule on the named nominees only.
    C: raw mids, no normalisation."""
    m = {k: (b + a) / 2 for k, (b, a) in EVENTS[ev].items()}
    if scheme == "B":
        m = {k: v for k, v in m.items() if k != "TIE"}
    s = sum(m.values())
    if scheme in ("A", "B") and s > 1:
        m = {k: v / s for k, v in m.items()}
    return m, s


def film_ps(film, scheme):
    out = []
    for ev, legs in FILMS[film]["legs"]:
        m, _ = mids(ev, scheme)
        out.append(sum(m[l] for l in legs))
    return out


def pb_atleast(ps, k):
    dist = [1.0]
    for p in ps:
        new = [0.0] * (len(dist) + 1)
        for j, q in enumerate(dist):
            new[j] += q * (1 - p)
            new[j + 1] += q * p
        dist = new
    return sum(dist[k:]), dist


def comonotone_atleast(ps, k):
    s = sorted(ps, reverse=True)
    return s[k - 1] if k <= len(s) else 0.0


def gauss_copula_atleast(ps, k, rho, n=400):
    """One-factor Gaussian copula, equicorrelation rho; marginals kept exactly. Gauss-Hermite-free:
    integrate over the common factor Z on a fine grid."""
    N = NormalDist()
    th = [N.inv_cdf(p) for p in ps]
    tot, wsum = 0.0, 0.0
    for i in range(n):
        z = -6 + 12 * (i + 0.5) / n
        w = math.exp(-z * z / 2)
        cps = [N.cdf((t - math.sqrt(rho) * z) / math.sqrt(1 - rho)) for t in th]
        tot += w * pb_atleast(cps, k)[0]
        wsum += w
    return tot / wsum


def solve(f, target, lo, hi):
    flo, fhi = f(lo) - target, f(hi) - target
    if flo * fhi > 0:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        fm = f(mid) - target
        if flo * fm <= 0:
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    return (lo + hi) / 2


if __name__ == "__main__":
    print("== Category event sums of mids (incl. Tie) and normaliser ==")
    for ev in EVENTS:
        _, s = mids(ev, "C")
        _, sB = mids(ev, "B")
        print(f"{ev:22s} sum(mid, incl Tie)={s:.3f}  sum(named only)={sB:.3f}")
    print()
    for film, spec in FILMS.items():
        k, (db, da) = spec["k"], spec["dlp"]
        dlp_mid = (db + da) / 2
        print(f"== {film}: P(count >= {k}); GGCOUNT DLP {db:.2f}/{da:.2f} mid {dlp_mid:.3f} ==")
        for (ev, legs), pA, pB, pC in zip(spec["legs"], film_ps(film, "A"), film_ps(film, "B"), film_ps(film, "C")):
            raw = " + ".join(f"{ev}-{l} {EVENTS[ev][l][0]:.2f}/{EVENTS[ev][l][1]:.2f}" for l in legs)
            print(f"   {raw:60s} mid {pC:.4f}  normA {pA:.4f}  normB {pB:.4f}")
        for sc in "ABC":
            ps = film_ps(film, sc)
            v, dist = pb_atleast(ps, k)
            print(f"   scheme {sc}: E[wins]={sum(ps):.3f}  P(>= {k}) indep = {v:.4f}  "
                  f"diff vs DLP mid = {100 * (v - dlp_mid):+.2f}c   dist={[round(x, 4) for x in dist]}")
        ps = film_ps(film, "A")
        ind = pb_atleast(ps, k)[0]
        com = comonotone_atleast(ps, k)
        print(f"   [scheme A] comonotone (max + dependence) P(>= {k}) = {com:.4f}")
        for w in (0.1, 0.25, 0.5):
            v = (1 - w) * ind + w * com
            print(f"   [scheme A] mixture w={w:.2f} (w comonotone 'sweep night', 1-w indep): {v:.4f}  "
                  f"diff {100 * (v - dlp_mid):+.2f}c")
        for rho in (0.1, 0.2, 0.3, 0.5):
            v = gauss_copula_atleast(ps, k, rho)
            print(f"   [scheme A] Gaussian 1-factor copula rho={rho:.1f}: {v:.4f}  diff {100 * (v - dlp_mid):+.2f}c")
        w_star = solve(lambda w: (1 - w) * ind + w * com, dlp_mid, 0.0, 1.0)
        r_star = solve(lambda r: gauss_copula_atleast(ps, k, r), dlp_mid, 0.0, 0.95)
        print(f"   dependence that would reconcile with DLP mid: mixture w*={w_star}  copula rho*={r_star}")
        for lo, hi, lab in ((db, db, "DLP bid"), (da, da, "DLP ask")):
            pass
        print()
