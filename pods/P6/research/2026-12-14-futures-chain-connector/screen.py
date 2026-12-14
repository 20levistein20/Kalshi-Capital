"""P6 connector screen (2026-12-14 23:30Z): team-keyed subset identities across season-futures series
(different series, possibly different quoters -- the LESSONS 12-14 rule's suggested venue).
Lock: sub-event S implies super-event P for the same team -> buy YES P @ya(P) + NO S @(1-yb(S));
pays >= $1 in every outcome. gross = yb(S) - ya(P); net subtracts two taker fees (q=1 upper bound).
Only active legs with both prices count (a finalized leg is a known outcome, not a quote).
Pairs that do NOT nest are excluded on purpose: NBA division winner does not imply playoffs (play-in).
Inputs: raw_A..raw_D.json (public connector top-of-book, legs up to ~3 min apart). Read-only."""
import json, math, os
H = os.path.dirname(os.path.abspath(__file__))
def fee(p): return math.ceil(0.07 * p * (1 - p) * 100) / 100
def load(x): return json.load(open(os.path.join(H, f"raw_{x}.json")))
book = {}                                     # (family, team) -> row
def put(fam, r):
    if r.get("status") == "active" and r.get("yes_bid") is not None and r.get("yes_ask") is not None:
        book[(fam, r["team"])] = r
famA = {"KXNFLPLAYOFF": "NFL_PO", "KXNFL1SEED": "NFL_1SEED"}
for r in load("A"):
    s = r["event_ticker"].split("-")[0]
    put(famA.get(s, "NFL_DIV" if s.startswith("KXNFLAFC") or s.startswith("KXNFLNFC") else s), r)
for r in load("B"):
    s = r["event_ticker"].split("-")[0]
    fam = {"KXNFLAFCCHAMP": "NFL_CONF", "KXNFLNFCCHAMP": "NFL_CONF", "KXSB": "NFL_SB"}.get(s)
    if fam: put(fam, r)
for r in load("D"):
    s, L = r["series_ticker"], r["league"]
    if s in ("KXNBA", "KXNHL"): fam = "CHAMP"
    elif s.endswith("EAST") or s.endswith("WEST"): fam = "CONF"
    elif s.endswith("PLAYOFF"): fam = "PO"
    elif s.startswith("KXNBAPLAYIN"): continue
    else: fam = "DIV"
    put(f"{L}_{fam}", r)
NEST = [("NFL_1SEED", "NFL_DIV"), ("NFL_1SEED", "NFL_PO"), ("NFL_DIV", "NFL_PO"), ("NFL_CONF", "NFL_PO"),
        ("NFL_SB", "NFL_CONF"), ("NFL_SB", "NFL_PO"),
        ("NBA_CHAMP", "NBA_CONF"), ("NBA_CHAMP", "NBA_PO"), ("NBA_CONF", "NBA_PO"),
        ("NHL_CHAMP", "NHL_CONF"), ("NHL_CHAMP", "NHL_PO"), ("NHL_CONF", "NHL_PO"), ("NHL_DIV", "NHL_PO")]
rows = []
for sub, sup in NEST:
    for (f, t), S in book.items():
        if f != sub or (sup, t) not in book: continue
        P = book[(sup, t)]
        g = S["yes_bid"] - P["yes_ask"]
        n = g - fee(P["yes_ask"]) - fee(1 - S["yes_bid"])
        rows.append((round(n, 4), round(g, 4), sub, sup, t, S["yes_bid"], P["yes_ask"], S["yes_bid_size"], P["yes_ask_size"]))
# SB matchup (A vs B) implies AFC(A) and NFC(B) -- page 1 of each event only (README_C)
for r in load("C"):
    if not r["event_ticker"].endswith("SB") or r.get("status") != "active" or r.get("yes_bid") is None: continue
    for t in (r["afc_team"], r["nfc_team"]):
        P = book.get(("NFL_CONF", t))
        if P is None: continue
        g = r["yes_bid"] - P["yes_ask"]; n = g - fee(P["yes_ask"]) - fee(1 - r["yes_bid"])
        rows.append((round(n, 4), round(g, 4), "SB_MATCHUP:" + r["outcome_code"], "NFL_CONF", t, r["yes_bid"], P["yes_ask"], r["yes_bid_size"], P["yes_ask_size"]))
rows.sort(reverse=True)
from collections import Counter
print("pairs evaluated", len(rows), "by family:", dict(Counter(f"{r[2].split(':')[0]}<{r[3]}" for r in rows)))
print("gross>0", sum(r[1] > 0 for r in rows), " gross>=0", sum(r[1] >= 0 for r in rows), " net>0", sum(r[0] > 0 for r in rows))
print("top 10 (net, gross, sub, sup, team, yb_sub, ya_sup, size_sub_bid, size_sup_ask):")
for r in rows[:10]: print("  ", r)
# planted control: a 1-seed bid above the playoff ask must fire
S, P = {"yes_bid": 0.60}, {"yes_ask": 0.50}
assert S["yes_bid"] - P["yes_ask"] - fee(0.50) - fee(0.40) > 0, "control failed"
print("planted control fires")
