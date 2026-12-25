"""Dated re-test calendar for the spreadmr / crack / basismr / ratiomr families, built mechanically (read-only; python3 -I).
Part 1: data freshness (which pre-registered re-tests have their data yet). Part 2: seated-bot idle-rule dates from data/accounts
(FUND/RISK: idle = no fill in 5 days, Referee checks once per UTC day, `paused` ignored per pods/P2/NOTES.md 2026-12-21/12-24).
Part 3: every ISO date 2026-12-25..2027-01-16 in the 'Kill'/'Reopen'-bearing lines of the family idea files (regex, so it is a pointer list, not a verdict)."""
import json, re, glob, os, datetime as dt
UTC = dt.UTC
iso = lambda t: dt.datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%d %H:%MZ")
C = json.load(open("data/cache/perp_candles.json"))
print("1. DATA FRESHNESS")
print("  perp_candles.json refreshed", iso(C["ts"]), "; last hourly candle (HH, Pt):", iso(C["candles"]["KXHHGASFUTURE"][-1][0]), iso(C["candles"]["KXPLATINUMPERP"][-1][0]))
T = json.load(open("data/meta/perp_tape.json"))
print("  perp_tape rows", len(T["KXHHGASFUTURE"]), iso(T["KXHHGASFUTURE"][0][0]), "->", iso(T["KXHHGASFUTURE"][-1][0]), "| KXTTFFUTURE in tape/candles:", "KXTTFFUTURE" in T, "KXTTFFUTURE" in C["candles"])
frames = sorted(glob.glob("data/snaps/*/*.json.gz")); print("  snaps frames", len(frames), frames[0][11:], "->", frames[-1][11:])
print("\n2. SEATED-BOT IDLE-RULE DATES (5 days from the later of birth / last fill, then the next 00:00Z Referee check)")
for b in ("P2-03", "P2-04", "P3-02"):
    a = json.load(open(f"data/accounts/{b}.json")); ref = a["last_fill"] or a["born"]
    due = ref + 5 * 86400; chk = (int(due // 86400) + 1) * 86400
    print(f"  {b} {a['name']}: status {a['status']} paused {a['paused']} fills {a['n_fills']} closed {a['n_closed']} wins {a['n_wins']} real {a['real']:+.2f} fees {a['fees']:.2f} | clock starts {iso(ref)} -> 5 d {iso(due)} -> Referee check {iso(chk)}")
print("\n3. DATE POINTERS 2026-12-25..2027-01-16 in kill/reopen lines (regex pointer list)")
lo, hi = "2026-12-25", "2027-01-16"; pat = re.compile(r"(2026-12-(?:2[5-9]|3[01])|2027-01-(?:0[1-9]|1[0-6]))")
rows = []
for f in sorted(glob.glob("research/ideas/SPREADMR-*.md") + glob.glob("research/ideas/CRACK-*.md") + glob.glob("research/ideas/BASISMR-*.md") + glob.glob("research/ideas/RATIOMR-*.md")):
    txt = open(f).read(); st = re.search(r"^status:\s*(\w+)", txt, re.M).group(1); i = os.path.basename(f)[:-3]
    sec = re.split(r"^## ", txt, flags=re.M); keep = [s for s in sec if s.lower().startswith(("kill", "reopen"))]
    ds = sorted({d for s in keep for d in pat.findall(s)})
    if ds: rows.append((i, st, ds))
for i, st, ds in rows: print(f"  {i:12s} {st:9s} {', '.join(ds)}")
due = [r for r in rows if r[2][0] <= "2026-12-28"]
print("\n  with a date on or before 2026-12-28 in the kill/reopen section:", [r[0] for r in due])
