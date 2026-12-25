"""Novelty + power census for the metals / cross-asset / event-vs-perp corner (bell A 2026-12-25). Read-only.
(1) which existing ideas already cover each candidate corner (keyword counts over research/ideas/*.md, idea ids listed),
(2) what the ledger really holds per metals series: frames, distinct events (= independent settle clusters), closes before the
    last frame, rungs in settled.json, and
(3) the clusters needed to detect a +3c per-contract edge at one-sided 5% / 80% power given a cluster sd of 0.34 per contract
    (the figure used in SPREADMR-213/LADDERFAIR-108: cluster sd ~0.34), and the clusters the ledger will hold by 2027-01-15.
Run: python3 -I research/notes/spreadmr-metals-20261225-census.py"""
import glob, gzip, json, re, math, collections, datetime as dt, os
UTC = dt.UTC
ideas = {os.path.basename(p)[:-3]: open(p).read() for p in sorted(glob.glob("research/ideas/*.md"))}
corners = {
 "Dec-31 / year-end metal ladders (DIRY, MON, 26DEC31)": r"KX(GOLD|SILVER|COPPER)(DIRY|MON)|Dec[- ]31|12-31",
 "Sunday / holiday reopen window": r"[Rr]eopen|23:00Z reopen|Sunday reopen",
 "perp ref vs settle source (basis) on a near-money rung": r"settle[sd]? (on|near)|settlement basis|settle-basis|Pyth",
 "thin tails / far-wing sells on metals ladders": r"far[- ]wing|longshot|tail",
 "Thursday 08-10Z halt": r"Thursday .*halt|08-10Z|08:00-10:00Z|maintenance",
 "silver perp ref frozen after CME close (stale-ref across closure)": r"ref.{0,40}frozen|frozen.{0,40}ref|stale ref",
 "path/touch (HIGHM/LOWM/HIT) vs terminal on metals": r"KX(GOLD|SILVER|COPPER|PLATINUM)(HIGHM|LOWM|HIT)",
}
print("== 1. coverage of each candidate corner in research/ideas (ideas whose text matches; count)")
for name, rx in corners.items():
    hit = [k for k, t in ideas.items() if re.search(rx, t) and re.search(r"^desk:.*(P5|P6|P7)", t, re.M)]
    print(f"- {name}: {len(hit)} P5/P6/P7 ideas match; examples {', '.join(hit[:10])}")
snaps = sorted(glob.glob("data/snaps/*/*.json.gz"))
frames = [json.load(gzip.open(f, "rt")) for f in snaps]
last = frames[-1]["ts"]
print(f"\n== 2. ledger: {len(frames)} frames, {dt.datetime.fromtimestamp(frames[0]['ts'],UTC):%m-%d %H:%MZ} .. {dt.datetime.fromtimestamp(last,UTC):%m-%d %H:%MZ}; UTC days {len({dt.datetime.fromtimestamp(f['ts'],UTC).date() for f in frames})}")
S = json.load(open("data/meta/settled.json"))
ev = collections.defaultdict(dict)
for fr in frames:
    for m in fr["markets"]:
        if re.match(r"KX(GOLD|SILVER|COPPER|PLATINUM|PALLADIUM|ALUM)", m["series"]):
            ev[m["series"]][m["event"]] = m["close"]
print(f"{'series':16s} {'events seen':>11s} {'closed by last frame':>20s}  {'rungs in settled.json':>21s}  event closes")
for s in sorted(ev):
    cl = sorted(ev[s].items(), key=lambda kv: kv[1])
    nclosed = sum(1 for _, c in cl if c <= last)
    ns = sum(1 for k in S if k.startswith("K:" + s + "-"))
    print(f"{s:16s} {len(cl):11d} {nclosed:20d}  {ns:21d}  " + ", ".join(f"{e.split('-',1)[1]}@{dt.datetime.fromtimestamp(c,UTC):%m-%d}" for e, c in cl)[:110])
print("\n== 3. power: clusters needed for a true +3c/contract net edge, cluster sd 0.34/ct, one-sided 5%, 80% power")
sd, z = 0.34, 1.645 + 0.8416
for edge in (0.03, 0.05, 0.10):
    print(f"   edge {edge*100:.0f}c: n = {math.ceil((z*sd/edge)**2)} independent clusters")
# clusters the ledger will hold by 2027-01-15 for the daily metals ladders: gold/silver/copper D each Mon-Thu + Fri? (listing days seen)
print("\n== 4. calendar: independent metals settle DATES expected 2026-12-28 .. 2027-01-15 (Mon-Fri, minus 2027-01-01) = ",
      sum(1 for i in range(0, 19) if (dt.date(2026,12,28)+dt.timedelta(i)).weekday() < 5 and (dt.date(2026,12,28)+dt.timedelta(i)) != dt.date(2027,1,1)),
      "dates; metals series on each date are one common-factor cluster (pairwise corr 0.16-0.36 per LADDERFAIR-108), so effective clusters per date ~2-3 at most")
