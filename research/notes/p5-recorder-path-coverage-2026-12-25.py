#!/usr/bin/env python3
"""p5-recorder-path-coverage-2026-12-25: are P5's path/touch markets in the pre-close frames data/snaps/<d>/<hhmm>.json.gz?
Read-only on data/. Run: python3 -I research/notes/p5-recorder-path-coverage-2026-12-25.py
Sections: 1 per-series/day frame coverage; 2 engine-seen-but-never-framed + at-risk list (close < 2027-01-03, no frame in last 48 h);
3 settle-join feasibility; 4 flicker (vol24>0 gaps) for framed markets; 5 retention. Connector (public read) tallies are in CONNECTOR below
(copied from search_markets/get_market results on 2026-12-25 ~13:00Z; the shell cannot reach Kalshi)."""
import glob, gzip, json, os, collections, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
D = os.path.join(ROOT, "data")
CFG = json.load(open(os.path.join(ROOT, "config", "fund.json")))
P5 = CFG["universe"]["series_by_pod"]["P5"]
EXTRA = ["KXWTIDIRY", "KXAAAGASMAX", "KXAAAGASMIN", "KXDIESELMAXY", "KXDIESELMINY", "KXNGASMAX", "KXNGASMIN",
         "KXPLATINUMHIGHM", "KXPLATINUMLOWM", "KXPALLADIUMHIGHM", "KXPALLADIUMLOWM", "KXGOLDDIRY",
         "KXAAAGASMAXCA", "KXAAAGASMAXFL", "KXAAAGASMAXNY", "KXAAAGASMAXTX", "KXAAAGASMINCA", "KXAAAGASMINFL", "KXAAAGASMINNY", "KXAAAGASMINTX"]
SCOPE = list(dict.fromkeys(P5 + EXTRA))
LIM = dt.datetime(2027, 1, 3, tzinfo=dt.timezone.utc).timestamp()
ser = lambda i: i[2:].split("-")[0]
iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%m-%d %H:%MZ")

frames = []
for f in sorted(glob.glob(os.path.join(D, "snaps", "*", "*.json.gz"))):
    try:
        j = json.load(gzip.open(f, "rt"))
    except Exception:
        continue
    frames.append((j["ts"], f.split("/")[-2], j["markets"]))
frames.sort(key=lambda x: x[0])
NOW = frames[-1][0]
print(f"frames={len(frames)} first={iso(frames[0][0])} last={iso(NOW)} (NOW for this script = last frame)")
perday = collections.Counter(d for _, d, _ in frames)
print("frames per day:", dict(perday))

# ---- 1. per series/day
rows = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, set()]))  # series -> day -> [frames with row, ids]
allids = collections.defaultdict(set)
for ts, d, ms in frames:
    seen = collections.defaultdict(int)
    for m in ms:
        s = m["series"]
        if s in SCOPE:
            rows[s][d][1].add(m["id"]); allids[s].add(m["id"]); seen[s] += 1
    for s in seen:
        rows[s][d][0] += 1
days = sorted(perday)
print("\n== 1. per series: frames-with-row / frames-that-day per day, then distinct ids ever in frames ==")
print("series".ljust(18) + "".join(d[5:].rjust(9) for d in days) + "  ids_ever")
for s in SCOPE:
    line = s.ljust(18)
    for d in days:
        line += f"{rows[s][d][0]}/{perday[d]}".rjust(9)
    print(line + f"  {len(allids[s])}")

# ---- 2. engine-seen universe vs frames
pend = json.load(open(os.path.join(D, "meta", "outcomes_pending.json")))["ids"]   # every market in the raw snapshot (vol24>=0), engine/outcomes.py
rules = json.load(open(os.path.join(D, "meta", "rules.json")))
settled = json.load(open(os.path.join(D, "meta", "settled.json")))
sv = json.load(open(os.path.join(D, "meta", "settle_values.json")))
last_seen_max = max(v[3] for v in pend.values())
print(f"\n== 2. engine-seen universe (outcomes_pending ids={len(pend)}, last_seen max={iso(last_seen_max)}) ==")
framed_all = set().union(*[set(x) for x in allids.values()])
t48 = NOW - 48 * 3600
frames48 = [fr for fr in frames if fr[0] >= t48]
framed48 = collections.Counter()
for ts, d, ms in frames48:
    for m in ms:
        framed48[m["id"]] += 1
print(f"frames in last 48h: {len(frames48)}")
at_risk = []
print("series".ljust(18) + "seen  framed_ever  open_now  open_now<01-03  open<01-03_framed48  open<01-03_ZERO48  already_settled_of_seen")
tot = collections.Counter()
for s in SCOPE:
    ids = [i for i in pend if ser(i) == s]
    for i in rules:
        if ser(i) == s and i not in pend and i not in ids:
            ids.append(i)
    open_now = [i for i in ids if i in pend and pend[i][3] >= last_seen_max - 1800 and pend[i][0] > NOW]
    lt = [i for i in open_now if pend[i][0] < LIM]
    f48 = [i for i in lt if framed48[i] > 0]
    z48 = [i for i in lt if framed48[i] == 0]
    at_risk += z48
    st = [i for i in ids if i in settled]
    print(f"{s.ljust(18)}{len(ids):<6}{len([i for i in ids if i in framed_all]):<13}{len(open_now):<10}{len(lt):<15}{len(f48):<20}{len(z48):<18}{len(st)}")
    for k, v in (("seen", len(ids)), ("framed", len([i for i in ids if i in framed_all])), ("open", len(open_now)), ("lt", len(lt)), ("f48", len(f48)), ("z48", len(z48))):
        tot[k] += v
print("TOTAL", dict(tot))
print(f"\nrules.json ids in scope not in outcomes_pending: {len([i for i in rules if ser(i) in SCOPE and i not in pend])}")

print("\n-- open markets (as of last engine scan) closing < 2027-01-03 with ZERO frames in last 48h --")
for i in sorted(at_risk, key=lambda i: (pend[i][0], i)):
    ff = [(ts) for ts, d, ms in frames if any(m["id"] == i for m in ms)]
    print(f"{i} close={iso(pend[i][0])} frames_ever={len(ff)} last_framed={iso(ff[-1]) if ff else 'never'} settled={'Y' if i in settled else 'n'}")

# ---- 3. settle join
print("\n== 3. settle-join: at-risk ids ==")
c = collections.Counter()
for i in at_risk:
    ever = i in framed_all
    c[("framed_ever" if ever else "never_framed", "in_settled" if i in settled else "not_yet_settled")] += 1
print(dict(c))
print("settled.json key format example:", next(iter(settled)), "| frame id format example:", frames[-1][2][0]["id"], "(same K: prefix => exact-key join)")
print("settle_values.json rows for scope series:", sum(1 for e, v in sv.items() if v.get("series") in SCOPE))
print("Join needs BOTH a frame row for the id before close AND settled[id]; never_framed ids have settled[id] later but no quote to score.")

# ---- 4. flicker among framed scope markets that close < LIM and are open
print("\n== 4. framed open scope markets closing < 01-03: share of last-48h frames containing the id (flicker = vol24 hitting 0) ==")
by_series = collections.defaultdict(list)
for i in framed48:
    if ser(i) in SCOPE and i in pend and pend[i][0] > NOW and pend[i][0] < LIM:
        by_series[ser(i)].append(framed48[i] / len(frames48))
for s, v in sorted(by_series.items()):
    v.sort()
    print(f"{s.ljust(18)} n={len(v)} min={v[0]:.2f} median={v[len(v)//2]:.2f} max={v[-1]:.2f} n_below_0.9={sum(x < 0.9 for x in v)}")
vol0 = 0
last = frames[-1][2]
print("last frame: rows with vol24==0 (kept only because held/watched):", sum(1 for m in last if (m.get("vol24") or 0) == 0), "of", len(last))
mn = min((m.get("vol24") or 0) for m in last if (m.get("vol24") or 0) > 0)
print("last frame min positive vol24:", mn)

# ---- 5. retention
print("\n== 5. retention ==")
print("snapshot_retention_days =", CFG["tick"]["snapshot_retention_days"], "(engine/store.py prune_snapshots: drops day dirs < day(now-7d))")
for close_day in ("2026-12-31", "2027-01-02"):
    t = dt.datetime.fromisoformat(close_day).replace(tzinfo=dt.timezone.utc)
    print(f"frames of {close_day} are deleted once day(now-7d) > {close_day}, i.e. from {(t + dt.timedelta(days=8)).date()} 00:00Z")

# ---- 3b. historical join check: settled scope markets vs frames
print("\n== 3b. already-settled scope ids (settled.json): framed at all? ==")
st_scope = [i for i in settled if ser(i) in SCOPE]
print("settled ids in scope:", len(st_scope), "| with >=1 frame:", len([i for i in st_scope if i in framed_all]))
for i in st_scope[:50]:
    print("  ", i, settled[i], "frames_ever=%d" % sum(1 for _, _, ms in frames if any(m["id"] == i for m in ms)))
gaps = [round((b[0] - a[0]) / 60) for a, b in zip(frames, frames[1:])]
print("frame cadence min: median", sorted(gaps)[len(gaps) // 2], "| gaps >45 min:", [g for g in gaps if g > 45])
print("markets per frame (all series), last 48h: min/median/max =", min(len(f[2]) for f in frames48), sorted(len(f[2]) for f in frames48)[len(frames48) // 2], max(len(f[2]) for f in frames48), "(recorder cap max_markets=%d applies to trade GETs, not to frames)" % CFG["recorder"]["max_markets"])

# ---- 6. connector (public get_event_odds, 2026-12-25 ~13:00Z; limit=50, more_available=False in every event => complete open list per event)
CONNECTOR = json.loads(r'''{"KXAAAGASMAX-26DEC31":{"fetched_at":"2026-12-25T12:52:21","m":{"K:KXAAAGASMAX-26DEC31-4.60":[1798698300.0,4025.0,null,0.01,"active"],"K:KXAAAGASMAX-26DEC31-4.80":[1798698300.0,467.0,null,0.01,"active"],"K:KXAAAGASMAX-26DEC31-5.00":[1798698300.0,233.99,null,0.01,"active"],"K:KXAAAGASMAX-26DEC31-5.20":[1798698300.0,0.0,null,0.01,"active"],"K:KXAAAGASMAX-26DEC31-5.40":[1798698300.0,0.0,null,0.01,"active"],"K:KXAAAGASMAX-26DEC31-5.60":[1798698300.0,0.0,null,0.01,"active"],"K:KXAAAGASMAX-26DEC31-5.80":[1798698300.0,0.0,null,0.01,"active"],"K:KXAAAGASMAX-26DEC31-6.00":[1798698300.0,0.0,null,0.01,"active"],"K:KXAAAGASMAX-26DEC31-6.20":[1798698300.0,0.0,null,0.01,"active"],"K:KXAAAGASMAX-26DEC31-6.40":[1798698300.0,0.0,null,0.01,"active"],"K:KXAAAGASMAX-26DEC31-6.60":[1798698300.0,487.0,null,0.01,"active"],"K:KXAAAGASMAX-26DEC31-6.80":[1798698300.0,0.0,null,0.01,"active"],"K:KXAAAGASMAX-26DEC31-7.00":[1798698300.0,0.0,null,0.01,"active"]},"more":false},"KXAAAGASMAXM-26DEC31":{"fetched_at":"2026-12-25T12:52:35","m":{"K:KXAAAGASMAXM-26DEC31-3.55":[1798693140.0,860.86,0.01,0.03,"active"],"K:KXAAAGASMAXM-26DEC31-3.60":[1798693140.0,8694.79,null,0.01,"active"],"K:KXAAAGASMAXM-26DEC31-3.65":[1798693140.0,1289.48,null,0.02,"active"],"K:KXAAAGASMAXM-26DEC31-3.70":[1798693140.0,18.5,null,0.01,"active"],"K:KXAAAGASMAXM-26DEC31-3.75":[1798693140.0,0.0,null,0.01,"active"],"K:KXAAAGASMAXM-26DEC31-3.80":[1798693140.0,0.0,null,0.01,"active"],"K:KXAAAGASMAXM-26DEC31-3.85":[1798693140.0,0.0,null,0.01,"active"],"K:KXAAAGASMAXM-26DEC31-3.90":[1798693140.0,0.0,null,0.01,"active"],"K:KXAAAGASMAXM-26DEC31-3.95":[1798693140.0,0.0,null,0.01,"active"],"K:KXAAAGASMAXM-26DEC31-4.00":[1798693140.0,0.0,null,0.01,"active"],"K:KXAAAGASMAXM-26DEC31-4.05":[1798693140.0,0.0,null,0.01,"active"],"K:KXAAAGASMAXM-26DEC31-4.10":[1798693140.0,93.51,null,0.01,"active"]},"more":false},"KXAAAGASMIN-26DEC31":{"fetched_at":"2026-12-25T12:52:22","m":{"K:KXAAAGASMIN-26DEC31-2.00":[1798698300.0,0.0,null,0.01,"active"],"K:KXAAAGASMIN-26DEC31-2.20":[1798698300.0,0.0,null,0.01,"active"],"K:KXAAAGASMIN-26DEC31-2.40":[1798698300.0,0.0,null,0.01,"active"],"K:KXAAAGASMIN-26DEC31-2.60":[1798698300.0,0.0,null,0.01,"active"],"K:KXAAAGASMIN-26DEC31-2.80":[1798698300.0,0.0,null,0.01,"active"],"K:KXAAAGASMIN-26DEC31-3.00":[1798698300.0,91.01,null,0.02,"active"],"K:KXAAAGASMIN-26DEC31-3.20":[1798698300.0,9.12,null,0.02,"active"]},"more":false},"KXAAAGASMINM-26DEC31":{"fetched_at":"2026-12-25T12:52:21","m":{"K:KXAAAGASMINM-26DEC31-2.80":[1798693140.0,3573.15,null,0.02,"active"],"K:KXAAAGASMINM-26DEC31-2.85":[1798693140.0,2633.11,null,0.02,"active"],"K:KXAAAGASMINM-26DEC31-2.90":[1798693140.0,0.0,null,0.01,"active"],"K:KXAAAGASMINM-26DEC31-2.95":[1798693140.0,0.0,null,0.01,"active"],"K:KXAAAGASMINM-26DEC31-3.00":[1798693140.0,0.0,null,0.01,"active"],"K:KXAAAGASMINM-26DEC31-3.05":[1798693140.0,0.0,null,0.01,"active"],"K:KXAAAGASMINM-26DEC31-3.10":[1798693140.0,0.0,null,0.01,"active"],"K:KXAAAGASMINM-26DEC31-3.15":[1798693140.0,5.0,null,0.01,"active"],"K:KXAAAGASMINM-26DEC31-3.20":[1798693140.0,2287.94,null,0.01,"active"],"K:KXAAAGASMINM-26DEC31-3.25":[1798693140.0,5075.54,null,0.01,"active"],"K:KXAAAGASMINM-26DEC31-3.30":[1798693140.0,2204.93,0.17,0.2,"active"]},"more":false},"KXBRENTHIGHM-31DEC26":{"fetched_at":"2026-12-25T12:52:38","m":{"K:KXBRENTHIGHM-31DEC26-T102":[1798779599.0,0.0,null,0.99,"active"],"K:KXBRENTHIGHM-31DEC26-T106":[1798779599.0,0.0,null,null,"active"],"K:KXBRENTHIGHM-31DEC26-T110":[1798779599.0,0.0,null,0.99,"active"],"K:KXBRENTHIGHM-31DEC26-T90":[1798779599.0,0.0,0.83,0.99,"active"],"K:KXBRENTHIGHM-31DEC26-T92":[1798779599.0,0.0,0.03,0.99,"active"],"K:KXBRENTHIGHM-31DEC26-T94":[1798779599.0,0.0,0.01,0.99,"active"],"K:KXBRENTHIGHM-31DEC26-T96":[1798779599.0,0.0,null,null,"active"],"K:KXBRENTHIGHM-31DEC26-T98":[1798779599.0,0.0,null,null,"active"]},"more":false},"KXBRENTLOWM-31DEC26":{"fetched_at":"2026-12-25T12:52:38","m":{"K:KXBRENTLOWM-31DEC26-T68":[1798779599.0,0.0,null,0.99,"active"],"K:KXBRENTLOWM-31DEC26-T72":[1798779599.0,0.0,null,null,"active"],"K:KXBRENTLOWM-31DEC26-T76":[1798779599.0,0.0,null,null,"active"],"K:KXBRENTLOWM-31DEC26-T80":[1798779599.0,0.0,0.02,0.99,"active"],"K:KXBRENTLOWM-31DEC26-T82":[1798779599.0,0.0,0.75,null,"active"],"K:KXBRENTLOWM-31DEC26-T84":[1798779599.0,0.0,0.98,null,"active"],"K:KXBRENTLOWM-31DEC26-T86":[1798779599.0,0.0,0.99,null,"active"],"K:KXBRENTLOWM-31DEC26-T88":[1798779599.0,2.0,0.99,null,"active"]},"more":false},"KXCOPPERHIGHM-31DEC26":{"fetched_at":"2026-12-25T12:52:21","m":{"K:KXCOPPERHIGHM-31DEC26-T5P7":[1798779599.0,0.0,0.18,0.28,"active"],"K:KXCOPPERHIGHM-31DEC26-T5P8":[1798779599.0,0.0,0.03,0.13,"active"],"K:KXCOPPERHIGHM-31DEC26-T5P9":[1798779599.0,0.0,null,0.07,"active"],"K:KXCOPPERHIGHM-31DEC26-T6":[1798779599.0,0.0,null,0.06,"active"],"K:KXCOPPERHIGHM-31DEC26-T6P1":[1798779599.0,0.0,null,0.05,"active"],"K:KXCOPPERHIGHM-31DEC26-T6P3":[1798779599.0,0.0,null,0.05,"active"],"K:KXCOPPERHIGHM-31DEC26-T6P5":[1798779599.0,0.0,null,0.05,"active"],"K:KXCOPPERHIGHM-31DEC26-T6P7":[1798779599.0,0.0,null,0.05,"active"]},"more":false},"KXCOPPERLOWM-31DEC26":{"fetched_at":"2026-12-25T12:52:57","m":{"K:KXCOPPERLOWM-31DEC26-T4P6":[1798779599.0,0.0,null,0.05,"active"],"K:KXCOPPERLOWM-31DEC26-T4P8":[1798779599.0,0.0,null,0.05,"active"],"K:KXCOPPERLOWM-31DEC26-T5":[1798779599.0,0.0,null,0.09,"active"],"K:KXCOPPERLOWM-31DEC26-T5P2":[1798779599.0,0.0,null,0.09,"active"],"K:KXCOPPERLOWM-31DEC26-T5P3":[1798779599.0,0.0,0.95,null,"active"],"K:KXCOPPERLOWM-31DEC26-T5P4":[1798779599.0,0.0,0.95,null,"active"],"K:KXCOPPERLOWM-31DEC26-T5P5":[1798779599.0,0.0,0.95,null,"active"],"K:KXCOPPERLOWM-31DEC26-T5P6":[1798779599.0,0.0,0.95,null,"active"]},"more":false},"KXDIESELMAXY-26DEC31":{"fetched_at":"2026-12-25T12:52:53","m":{"K:KXDIESELMAXY-26DEC31-T6.60":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMAXY-26DEC31-T6.80":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMAXY-26DEC31-T7.00":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMAXY-26DEC31-T7.20":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMAXY-26DEC31-T7.40":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMAXY-26DEC31-T7.60":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMAXY-26DEC31-T7.80":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMAXY-26DEC31-T8.00":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMAXY-26DEC31-T8.20":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMAXY-26DEC31-T8.40":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMAXY-26DEC31-T8.60":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMAXY-26DEC31-T8.80":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMAXY-26DEC31-T9.00":[1798693140.0,0.0,null,0.01,"active"]},"more":false},"KXDIESELMINY-26DEC31":{"fetched_at":"2026-12-25T12:52:21","m":{"K:KXDIESELMINY-26DEC31-T3.50":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMINY-26DEC31-T3.70":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMINY-26DEC31-T3.90":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMINY-26DEC31-T4.10":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMINY-26DEC31-T4.30":[1798693140.0,0.0,null,0.01,"active"],"K:KXDIESELMINY-26DEC31-T4.50":[1798693140.0,935.19,null,0.01,"active"],"K:KXDIESELMINY-26DEC31-T4.70":[1798693140.0,1013.81,0.01,0.02,"active"],"K:KXDIESELMINY-26DEC31-T4.90":[1798693140.0,4088.73,0.97,0.98,"active"]},"more":false},"KXGOLDDIRY-26DEC31H1700":{"fetched_at":"2026-12-25T12:52:21","m":{"K:KXGOLDDIRY-26DEC31H1700-T3200":[1798754400.0,522.84,0.95,0.99,"active"],"K:KXGOLDDIRY-26DEC31H1700-T3300":[1798754400.0,642.07,0.94,0.99,"active"],"K:KXGOLDDIRY-26DEC31H1700-T3400":[1798754400.0,0.0,0.96,0.98,"active"],"K:KXGOLDDIRY-26DEC31H1700-T3500":[1798754400.0,1478.58,0.94,0.95,"active"],"K:KXGOLDDIRY-26DEC31H1700-T3600":[1798754400.0,5847.17,0.76,0.79,"active"],"K:KXGOLDDIRY-26DEC31H1700-T3700":[1798754400.0,1614.86,0.36,0.38,"active"],"K:KXGOLDDIRY-26DEC31H1700-T3800":[1798754400.0,1249.04,0.05,0.07,"active"],"K:KXGOLDDIRY-26DEC31H1700-T3900":[1798754400.0,155.47,0.02,0.04,"active"],"K:KXGOLDDIRY-26DEC31H1700-T4000":[1798754400.0,779.68,null,0.02,"active"],"K:KXGOLDDIRY-26DEC31H1700-T4100":[1798754400.0,431.84,0.01,0.02,"active"],"K:KXGOLDDIRY-26DEC31H1700-T4200":[1798754400.0,262.51,null,0.01,"active"],"K:KXGOLDDIRY-26DEC31H1700-T4300":[1798754400.0,0.0,null,0.01,"active"],"K:KXGOLDDIRY-26DEC31H1700-T4400":[1798754400.0,0.0,null,0.01,"active"],"K:KXGOLDDIRY-26DEC31H1700-T4500":[1798754400.0,0.0,null,0.01,"active"],"K:KXGOLDDIRY-26DEC31H1700-T4600":[1798754400.0,0.0,null,0.01,"active"],"K:KXGOLDDIRY-26DEC31H1700-T4700":[1798754400.0,0.0,null,0.01,"active"],"K:KXGOLDDIRY-26DEC31H1700-T4800":[1798754400.0,0.0,null,0.01,"active"],"K:KXGOLDDIRY-26DEC31H1700-T4900":[1798754400.0,0.0,null,0.01,"active"],"K:KXGOLDDIRY-26DEC31H1700-T5000":[1798754400.0,0.0,null,0.01,"active"],"K:KXGOLDDIRY-26DEC31H1700-T5100":[1798754400.0,0.0,null,0.01,"active"],"K:KXGOLDDIRY-26DEC31H1700-T5200":[1798754400.0,0.0,null,0.01,"active"],"K:KXGOLDDIRY-26DEC31H1700-T5300":[1798754400.0,0.0,null,0.01,"active"],"K:KXGOLDDIRY-26DEC31H1700-T5400":[1798754400.0,0.0,null,0.01,"active"],"K:KXGOLDDIRY-26DEC31H1700-T5500":[1798754400.0,0.0,null,0.01,"active"]},"more":false},"KXGOLDHIGHM-31DEC26":{"fetched_at":"2026-12-25T12:52:42","m":{"K:KXGOLDHIGHM-31DEC26-T3850":[1798779599.0,155.27,0.12,0.2,"active"],"K:KXGOLDHIGHM-31DEC26-T3900":[1798779599.0,0.0,null,0.1,"active"],"K:KXGOLDHIGHM-31DEC26-T3950":[1798779599.0,0.0,null,0.07,"active"],"K:KXGOLDHIGHM-31DEC26-T4000":[1798779599.0,0.0,null,0.06,"active"],"K:KXGOLDHIGHM-31DEC26-T4050":[1798779599.0,0.0,null,0.05,"active"],"K:KXGOLDHIGHM-31DEC26-T4150":[1798779599.0,0.0,null,0.05,"active"],"K:KXGOLDHIGHM-31DEC26-T4250":[1798779599.0,0.0,null,0.05,"active"],"K:KXGOLDHIGHM-31DEC26-T4350":[1798779599.0,0.0,null,0.05,"active"]},"more":false},"KXGOLDLOWM-31DEC26":{"fetched_at":"2026-12-25T12:52:21","m":{"K:KXGOLDLOWM-31DEC26-T3300":[1798779599.0,11.25,null,0.08,"active"],"K:KXGOLDLOWM-31DEC26-T3400":[1798779599.0,6.26,null,0.11,"active"],"K:KXGOLDLOWM-31DEC26-T3500":[1798779599.0,0.0,0.17,0.27,"active"],"K:KXGOLDLOWM-31DEC26-T3600":[1798779599.0,2.0,0.18,null,"active"],"K:KXGOLDLOWM-31DEC26-T3650":[1798779599.0,0.0,0.95,null,"active"],"K:KXGOLDLOWM-31DEC26-T3700":[1798779599.0,0.0,0.95,null,"active"],"K:KXGOLDLOWM-31DEC26-T3750":[1798779599.0,0.0,0.95,null,"active"],"K:KXGOLDLOWM-31DEC26-T3800":[1798779599.0,0.0,0.95,null,"active"]},"more":false},"KXNATGASHIGHM-31DEC26":{"fetched_at":"2026-12-25T12:52:44","m":{"K:KXNATGASHIGHM-31DEC26-T3P5":[1798779599.0,0.0,0.95,null,"active"],"K:KXNATGASHIGHM-31DEC26-T3P6":[1798779599.0,0.0,0.95,0.99,"active"],"K:KXNATGASHIGHM-31DEC26-T3P7":[1798779599.0,272.14,0.03,0.13,"active"],"K:KXNATGASHIGHM-31DEC26-T3P8":[1798779599.0,0.0,null,0.08,"active"],"K:KXNATGASHIGHM-31DEC26-T3P9":[1798779599.0,0.0,null,0.05,"active"],"K:KXNATGASHIGHM-31DEC26-T4P1":[1798779599.0,0.0,null,0.05,"active"],"K:KXNATGASHIGHM-31DEC26-T4P3":[1798779599.0,0.0,null,0.05,"active"],"K:KXNATGASHIGHM-31DEC26-T4P5":[1798779599.0,0.0,null,0.05,"active"]},"more":false},"KXNATGASLOWM-31DEC26":{"fetched_at":"2026-12-25T12:52:21","m":{"K:KXNATGASLOWM-31DEC26-T2P4":[1798779599.0,0.0,null,0.05,"active"],"K:KXNATGASLOWM-31DEC26-T2P6":[1798779599.0,0.0,null,0.05,"active"],"K:KXNATGASLOWM-31DEC26-T2P8":[1798779599.0,106.49,0.07,0.15,"active"],"K:KXNATGASLOWM-31DEC26-T3":[1798779599.0,0.0,0.49,0.59,"active"],"K:KXNATGASLOWM-31DEC26-T3P1":[1798779599.0,0.0,0.12,null,"active"],"K:KXNATGASLOWM-31DEC26-T3P2":[1798779599.0,0.0,0.23,null,"active"],"K:KXNATGASLOWM-31DEC26-T3P3":[1798779599.0,0.0,0.17,null,"active"],"K:KXNATGASLOWM-31DEC26-T3P4":[1798779599.0,0.0,0.95,null,"active"]},"more":false},"KXNGASMAX-26DEC31":{"fetched_at":"2026-12-25T12:52:55","m":{"K:KXNGASMAX-26DEC31-P4.00":[1798779540.0,673.03,0.02,0.1,"active"],"K:KXNGASMAX-26DEC31-P4.50":[1798779540.0,330.8,0.03,0.09,"active"],"K:KXNGASMAX-26DEC31-P5.00":[1798779540.0,203.0,0.02,0.1,"active"],"K:KXNGASMAX-26DEC31-P5.50":[1798779540.0,45.81,0.02,0.03,"active"],"K:KXNGASMAX-26DEC31-P6.00":[1798779540.0,143.28,null,0.03,"active"],"K:KXNGASMAX-26DEC31-P6.50":[1798779540.0,25.0,null,0.03,"active"],"K:KXNGASMAX-26DEC31-P7.00":[1798779540.0,0.0,null,0.03,"active"]},"more":false},"KXNGASMIN-26DEC31":{"fetched_at":"2026-12-25T12:52:21","m":{"K:KXNGASMIN-26DEC31-N1.60":[1798779540.0,0.0,null,0.02,"active"],"K:KXNGASMIN-26DEC31-N1.80":[1798779540.0,0.0,null,0.01,"active"],"K:KXNGASMIN-26DEC31-N2.00":[1798779540.0,0.0,null,0.03,"active"],"K:KXNGASMIN-26DEC31-N2.20":[1798779540.0,0.0,null,0.06,"active"],"K:KXNGASMIN-26DEC31-N2.40":[1798779540.0,83.45,0.03,0.09,"active"]},"more":false},"KXSILVERHIGHM-31DEC26":{"fetched_at":"2026-12-25T12:52:49","m":{"K:KXSILVERHIGHM-31DEC26-T48":[1798779599.0,0.0,null,0.09,"active"],"K:KXSILVERHIGHM-31DEC26-T49":[1798779599.0,0.0,null,0.07,"active"],"K:KXSILVERHIGHM-31DEC26-T50":[1798779599.0,0.0,null,0.05,"active"],"K:KXSILVERHIGHM-31DEC26-T51":[1798779599.0,0.0,null,0.05,"active"],"K:KXSILVERHIGHM-31DEC26-T52":[1798779599.0,0.0,null,0.05,"active"],"K:KXSILVERHIGHM-31DEC26-T54":[1798779599.0,0.0,null,0.05,"active"],"K:KXSILVERHIGHM-31DEC26-T56":[1798779599.0,0.0,null,0.05,"active"],"K:KXSILVERHIGHM-31DEC26-T58":[1798779599.0,0.0,null,0.05,"active"]},"more":false},"KXSILVERLOWM-31DEC26":{"fetched_at":"2026-12-25T12:52:47","m":{"K:KXSILVERLOWM-31DEC26-T37":[1798779599.0,0.0,null,0.07,"active"],"K:KXSILVERLOWM-31DEC26-T39":[1798779599.0,0.0,0.04,0.14,"active"],"K:KXSILVERLOWM-31DEC26-T41":[1798779599.0,0.0,0.03,0.99,"active"],"K:KXSILVERLOWM-31DEC26-T43":[1798779599.0,0.0,0.95,null,"active"],"K:KXSILVERLOWM-31DEC26-T44":[1798779599.0,0.0,0.95,null,"active"],"K:KXSILVERLOWM-31DEC26-T45":[1798779599.0,0.0,0.95,null,"active"],"K:KXSILVERLOWM-31DEC26-T46":[1798779599.0,0.0,0.95,null,"active"],"K:KXSILVERLOWM-31DEC26-T47":[1798779599.0,0.0,0.95,null,"active"]},"more":false},"KXWHENGOLDHIT-4000-14DEC261700":{"fetched_at":"2026-12-25T12:52:21","m":{"K:KXWHENGOLDHIT-4000-14DEC261700-01APR270000":[1806552000.0,0.0,0.39,0.49,"active"],"K:KXWHENGOLDHIT-4000-14DEC261700-01FEB270000":[1801458000.0,0.0,0.18,0.28,"active"],"K:KXWHENGOLDHIT-4000-14DEC261700-01JAN270000":[1798779600.0,0.0,null,0.06,"active"],"K:KXWHENGOLDHIT-4000-14DEC261700-01JUL270000":[1814414400.0,0.0,0.53,0.63,"active"],"K:KXWHENGOLDHIT-4000-14DEC261700-01JUN270000":[1811822400.0,0.0,0.49,0.59,"active"],"K:KXWHENGOLDHIT-4000-14DEC261700-01MAR270000":[1803877200.0,0.0,0.31,0.41,"active"],"K:KXWHENGOLDHIT-4000-14DEC261700-01MAY270000":[1809144000.0,0.0,0.45,0.55,"active"]},"more":false},"KXWHENSILVERHIT-50-14DEC261700":{"fetched_at":"2026-12-25T12:52:21","m":{"K:KXWHENSILVERHIT-50-14DEC261700-01APR270000":[1806552000.0,2.0,0.42,0.51,"active"],"K:KXWHENSILVERHIT-50-14DEC261700-01FEB270000":[1801458000.0,0.0,0.19,0.29,"active"],"K:KXWHENSILVERHIT-50-14DEC261700-01JAN270000":[1798779600.0,0.0,null,0.05,"active"],"K:KXWHENSILVERHIT-50-14DEC261700-01JUL270000":[1814414400.0,0.0,0.54,0.64,"active"],"K:KXWHENSILVERHIT-50-14DEC261700-01JUN270000":[1811822400.0,0.0,0.51,0.61,"active"],"K:KXWHENSILVERHIT-50-14DEC261700-01MAR270000":[1803877200.0,0.0,0.32,0.42,"active"],"K:KXWHENSILVERHIT-50-14DEC261700-01MAY270000":[1809144000.0,0.0,0.47,0.57,"active"]},"more":false},"KXWHENWTIHIT-90-14DEC261700":{"fetched_at":"2026-12-25T12:52:21","m":{"K:KXWHENWTIHIT-90-14DEC261700-01APR270000":[1806552000.0,0.0,0.47,0.57,"active"],"K:KXWHENWTIHIT-90-14DEC261700-01FEB270000":[1801458000.0,0.0,0.23,0.33,"active"],"K:KXWHENWTIHIT-90-14DEC261700-01JAN270000":[1798779600.0,0.0,null,0.07,"active"],"K:KXWHENWTIHIT-90-14DEC261700-01JUL270000":[1814414400.0,0.0,0.6,0.7,"active"],"K:KXWHENWTIHIT-90-14DEC261700-01JUN270000":[1811822400.0,0.0,0.57,0.67,"active"],"K:KXWHENWTIHIT-90-14DEC261700-01MAR270000":[1803877200.0,0.0,0.38,0.48,"active"],"K:KXWHENWTIHIT-90-14DEC261700-01MAY270000":[1809144000.0,0.0,0.53,0.63,"active"]},"more":false},"KXWTIDIRY-26DEC31H1430":{"fetched_at":"2026-12-25T12:52:35","m":{"K:KXWTIDIRY-26DEC31H1430-T100":[1798745400.0,356.79,0.01,0.02,"active"],"K:KXWTIDIRY-26DEC31H1430-T105":[1798745400.0,0.0,null,0.02,"active"],"K:KXWTIDIRY-26DEC31H1430-T110":[1798745400.0,20.0,null,0.01,"active"],"K:KXWTIDIRY-26DEC31H1430-T115":[1798745400.0,20.0,null,0.01,"active"],"K:KXWTIDIRY-26DEC31H1430-T120":[1798745400.0,0.0,null,0.02,"active"],"K:KXWTIDIRY-26DEC31H1430-T125":[1798745400.0,0.0,null,0.02,"active"],"K:KXWTIDIRY-26DEC31H1430-T75":[1798745400.0,31.51,0.94,0.96,"active"],"K:KXWTIDIRY-26DEC31H1430-T80":[1798745400.0,1710.32,0.59,0.62,"active"],"K:KXWTIDIRY-26DEC31H1430-T85":[1798745400.0,409.24,0.06,0.12,"active"],"K:KXWTIDIRY-26DEC31H1430-T90":[1798745400.0,503.96,0.06,0.09,"active"],"K:KXWTIDIRY-26DEC31H1430-T95":[1798745400.0,47.03,0.01,0.04,"active"]},"more":false},"KXWTIHIGHM-31DEC26":{"fetched_at":"2026-12-25T12:52:21","m":{"K:KXWTIHIGHM-31DEC26-T102":[1798779599.0,0.0,null,0.05,"active"],"K:KXWTIHIGHM-31DEC26-T84":[1798779599.0,187.03,0.99,null,"active"],"K:KXWTIHIGHM-31DEC26-T86":[1798779599.0,80.34,0.1,0.16,"active"],"K:KXWTIHIGHM-31DEC26-T88":[1798779599.0,18.81,0.03,0.1,"active"],"K:KXWTIHIGHM-31DEC26-T90":[1798779599.0,0.0,null,0.07,"active"],"K:KXWTIHIGHM-31DEC26-T94":[1798779599.0,6.0,null,0.05,"active"],"K:KXWTIHIGHM-31DEC26-T98":[1798779599.0,0.0,null,0.05,"active"]},"more":false},"KXWTILOWM-31DEC26":{"fetched_at":"2026-12-25T12:52:21","m":{"K:KXWTILOWM-31DEC26-T60":[1798779599.0,0.0,null,0.02,"active"],"K:KXWTILOWM-31DEC26-T64":[1798779599.0,0.0,null,0.05,"active"],"K:KXWTILOWM-31DEC26-T68":[1798779599.0,0.0,null,0.06,"active"],"K:KXWTILOWM-31DEC26-T72":[1798779599.0,0.0,null,0.06,"active"],"K:KXWTILOWM-31DEC26-T74":[1798779599.0,0.0,null,0.07,"active"],"K:KXWTILOWM-31DEC26-T76":[1798779599.0,0.0,0.96,null,"active"],"K:KXWTILOWM-31DEC26-T78":[1798779599.0,2.0,0.99,null,"active"],"K:KXWTILOWM-31DEC26-T80":[1798779599.0,2.0,0.99,null,"active"]},"more":false},"KXWTIMAX-26DEC31":{"fetched_at":"2026-12-25T12:52:21","m":{"K:KXWTIMAX-26DEC31-T115":[1798745400.0,10375.81,0.001,0.005,"active"],"K:KXWTIMAX-26DEC31-T120":[1798745400.0,6033.03,0.001,0.005,"active"],"K:KXWTIMAX-26DEC31-T125":[1798745400.0,800.0,0.002,0.004,"active"],"K:KXWTIMAX-26DEC31-T130":[1798745400.0,2051.0,0.002,0.003,"active"],"K:KXWTIMAX-26DEC31-T135":[1798745400.0,1413.0,0.001,0.004,"active"],"K:KXWTIMAX-26DEC31-T140":[1798745400.0,2404.0,0.002,0.003,"active"],"K:KXWTIMAX-26DEC31-T150":[1798745400.0,0.0,0.001,0.004,"active"],"K:KXWTIMAX-26DEC31-T160":[1798745400.0,850.0,0.002,0.003,"active"],"K:KXWTIMAX-26DEC31-T180":[1798745400.0,5219.04,0.001,0.002,"active"],"K:KXWTIMAX-26DEC31-T200":[1798745400.0,5500.0,0.002,0.003,"active"]},"more":false},"KXWTIMIN-26DEC31":{"fetched_at":"2026-12-25T12:51:59","m":{"K:KXWTIMIN-26DEC31-T50":[1798745400.0,0.0,null,0.02,"active"],"K:KXWTIMIN-26DEC31-T55":[1798745400.0,0.0,null,0.01,"active"],"K:KXWTIMIN-26DEC31-T56":[1798745400.0,0.0,null,0.02,"active"],"K:KXWTIMIN-26DEC31-T57":[1798745400.0,0.0,null,0.02,"active"],"K:KXWTIMIN-26DEC31-T58":[1798745400.0,0.0,null,0.01,"active"],"K:KXWTIMIN-26DEC31-T59":[1798745400.0,0.0,null,0.01,"active"],"K:KXWTIMIN-26DEC31-T60":[1798745400.0,140.0,null,0.01,"active"],"K:KXWTIMIN-26DEC31-T61":[1798745400.0,0.0,null,0.04,"active"],"K:KXWTIMIN-26DEC31-T62":[1798745400.0,0.0,null,0.02,"active"],"K:KXWTIMIN-26DEC31-T63":[1798745400.0,0.0,null,0.02,"active"],"K:KXWTIMIN-26DEC31-T64":[1798745400.0,0.0,null,0.02,"active"],"K:KXWTIMIN-26DEC31-T65":[1798745400.0,23.39,0.01,0.02,"active"]},"more":false}}''')
_drop = sum(1 for e in CONNECTOR.values() for r in e["m"].values() if r[0] >= LIM)
for e in CONNECTOR.values():
    e["m"] = {i: r for i, r in e["m"].items() if r[0] < LIM}      # KXWHEN*HIT events carry Feb-Jul deadline rungs: out of the 8-day window
print("connector rungs dropped for close >= 2027-01-03 (WHEN*HIT later deadlines):", _drop)
print("\n== 6. connector: open markets per event (get_event_odds, one call per event; calls that returned HTTP 429 were retried; platinum/palladium and per-state AAA events NOT queried) ==")
print("events queried:", len(CONNECTOR), "| any more_available:", any(e["more"] for e in CONNECTOR.values()))
last_frame_ids = {m["id"] for m in frames[-1][2]}
hdr = "event".ljust(32) + "closeZ".ljust(13) + "open  engSeen vol24>0 inLast48h  stable>=50%  flicker<50%  vol0&zero48  noquote(not in engine queue)"
print(hdr)
tot = collections.Counter()
LOST, FLICK, STABLE = [], [], []
for ev, e in sorted(CONNECTOR.items(), key=lambda kv: min(r[0] for r in kv[1]["m"].values())):
    m = e["m"]
    close = min(r[0] for r in m.values())
    eng = [i for i in m if i in pend]
    v = [i for i in m if (m[i][1] or 0) > 0]
    inf = [i for i in m if framed48[i] > 0]
    stable = [i for i in m if framed48[i] >= 0.5 * len(frames48)]
    flick = [i for i in m if 0 < framed48[i] < 0.5 * len(frames48)]
    z = [i for i in m if framed48[i] == 0 and (m[i][1] or 0) == 0]
    noq = [i for i in m if i not in pend]
    inside = close < LIM
    line = f"{ev.ljust(32)}{iso(close).ljust(13)}{len(m):<6}{len(eng):<8}{len(v):<8}{len(inf):<11}{len(stable):<13}{len(flick):<13}{len(z):<12}{len(noq)}"
    print(line + ("" if inside else "   (close >= 01-03: outside 8-day window)"))
    if inside:
        for k, x in (("open", m), ("eng", eng), ("vol", v), ("f48", inf), ("stable", stable), ("flick", flick), ("zero", z), ("noq", noq)):
            tot[k] += len(x)
        STABLE += stable; FLICK += flick; LOST += z
print("TOTAL inside window:", dict(tot))
print(f"share of connector-open rungs (close<01-03) that are stable in frames: {len(STABLE)}/{tot['open']}; flicker: {len(FLICK)}/{tot['open']}; vol24==0 and no frame in 48h: {len(LOST)}/{tot['open']}")
# consistency of the rule vol24>0 -> in frame, using the connector vol24 and the last frame (13:00Z connector vs 12:38Z frame: a rung that traded in between can differ)
vpos = [i for e in CONNECTOR.values() for i, r in e["m"].items() if (r[1] or 0) > 0 and r[0] < LIM]
print("connector vol24>0 rungs (close<01-03):", len(vpos), "| of those in the last frame:", len([i for i in vpos if i in last_frame_ids]))
vzero_in = [i for e in CONNECTOR.values() for i, r in e["m"].items() if (r[1] or 0) == 0 and r[0] < LIM and i in last_frame_ids]
print("connector vol24==0 rungs present in last frame (kept only because held/watched or traded since):", len(vzero_in))
# quote state of the dark (vol24==0, not framed) rungs
dark = [(i, e["m"][i]) for e in CONNECTOR.values() for i in e["m"] if i in set(LOST)]
print("dark rungs:", len(dark), "| with a two-sided quote:", len([1 for i, r in dark if r[2] is not None and r[3] is not None]), "| ask-only:", len([1 for i, r in dark if r[2] is None and r[3] is not None]), "| bid-only:", len([1 for i, r in dark if r[2] is not None and r[3] is None]))
twos = [(i, r) for i, r in dark if r[2] is not None and r[3] is not None]
print("dark two-sided rungs, mid in [0.03,0.97] (the recorder's reserve band would take them if their series were reserved):", len([1 for i, r in twos if 0.03 <= (r[2] + r[3]) / 2 <= 0.97]))

# ---- 7. events settling in the next 8 days: scorable vs lost
print("\n== 7. verdict table: event closing in the next 8 days (NOW=%s + 8d = %s) ==" % (iso(NOW), iso(NOW + 8 * 86400)))
for ev, e in sorted(CONNECTOR.items(), key=lambda kv: min(r[0] for r in kv[1]["m"].values())):
    m = e["m"]; close = min(r[0] for r in m.values())
    if close > NOW + 8 * 86400:
        continue
    stable = [i for i in m if framed48[i] >= 0.5 * len(frames48)]
    anyf = [i for i in m if framed48[i] > 0]
    print(f"{ev.ljust(32)} close {iso(close)} rungs {len(m):>2} | stable-in-frames {len(stable):>2} | any-frame-48h {len(anyf):>2} | missing-from-frames {len(m) - len(anyf):>2}")

# ---- 8. dark rungs by quote class, reserved-series check, episodes (the other recorded quote source)
print("\n== 8. dark rungs (connector vol24==0, no frame in 48h, close<01-03) by quote class ==")
cls = collections.Counter()
for i, r in dark:
    yb, ya = r[2], r[3]
    if yb is not None and ya is not None: c = "two-sided"
    elif yb is None and ya is not None: c = "ask-only, ask<=0.05" if ya <= 0.05 else ("ask-only, ask>=0.95" if ya >= 0.95 else "ask-only, 0.05<ask<0.95")
    elif yb is not None: c = "bid-only, bid>=0.95" if yb >= 0.95 else "bid-only, bid<0.95"
    else: c = "no quote"
    cls[c] += 1
print(dict(cls))
sys_path = __import__("sys").path
sys_path.insert(0, ROOT)
from engine.fetch import reserved_series
RES = reserved_series(CFG)
print("reserved series (engine/fetch.py reserved_series; they get trade-GET/episode slots regardless of vol24):", len(RES))
print("P5 mandate series NOT reserved (no recorder slot unless vol24 ranks them in the top max_markets):", sorted(s for s in P5 if s not in RES))
print("scope series reserved:", sorted(s for s in SCOPE if s in RES))
darkset = {i for i, _ in dark}
res_dark = [i for i in darkset if ser(i) in RES]
print("dark rungs in reserved series:", len(res_dark), "| in non-reserved series:", len(darkset) - len(res_dark))
# episodes: which dark rungs have book rows in data/episodes steps (last 48h, per step presence)
ep = collections.Counter(); nsteps = 0; ep_first = {}
for f in sorted(glob.glob(os.path.join(D, "episodes", "*", "steps.jsonl.gz"))):
    for line in gzip.open(f, "rt"):
        try:
            st_ = json.loads(line)
        except Exception:
            continue
        if st_.get("frame") or st_["ts"] < t48:
            continue
        nsteps += 1
        for t in st_["books"]:
            ep["K:" + t] += 1
print("episode steps in last 48h:", nsteps, "| markets per step max_markets cap:", CFG["recorder"]["max_markets"])
print("dark rungs with >=1 episode book row in last 48h:", len([i for i in darkset if ep[i] > 0]), "of", len(darkset), "| reserved-series dark:", len([i for i in res_dark if ep[i] > 0]), "of", len(res_dark), "| non-reserved dark:", len([i for i in darkset if i not in res_dark and ep[i] > 0]), "of", len(darkset) - len(res_dark))
allopen = [i for e in CONNECTOR.values() for i in e["m"]]
print("ALL connector-open rungs (close<01-03): frame>=1 in 48h:", len([i for i in allopen if framed48[i] > 0]), "| episode>=1 in 48h:", len([i for i in allopen if ep[i] > 0]), "| frame OR episode:", len([i for i in allopen if framed48[i] > 0 or ep[i] > 0]), "| neither:", len([i for i in allopen if framed48[i] == 0 and ep[i] == 0]), "of", len(allopen))
bys = collections.defaultdict(lambda: [0, 0, 0])
for i in allopen:
    b = bys[ser(i)]; b[0] += 1; b[1] += 1 if (framed48[i] > 0 or ep[i] > 0) else 0; b[2] += 1 if (framed48[i] == 0 and ep[i] == 0) else 0
print("series".ljust(18), "open  frame_or_episode  neither  reserved")
for s_, b in sorted(bys.items()):
    print(s_.ljust(18), str(b[0]).ljust(5), str(b[1]).ljust(15), str(b[2]).ljust(8), "Y" if s_ in RES else "n")
print("\nneither-source rungs (id, close, yb, ya):")
for e in CONNECTOR.values():
    for i, r in e["m"].items():
        if framed48[i] == 0 and ep[i] == 0:
            print(" ", i, iso(r[0]), r[2], r[3])
# slots needed: how many extra ids if the 5 non-reserved P5 series and their dark two-sided/ask-only rungs were added
need = [i for i in darkset if framed48[i] == 0 and ep[i] == 0]
print("\nrungs with neither a frame nor an episode row in 48h:", len(need), "| of these two-sided mid in [0.03,0.97]:", len([i for i in need if any(i == k and r[2] is not None and r[3] is not None and 0.03 <= (r[2] + r[3]) / 2 <= 0.97 for e in CONNECTOR.values() for k, r in e["m"].items())]))

# ---- 9. informative dark rungs, sizing, and the code lines that decide (section 4 evidence)
print("\n== 9. sizing ==")
informative = [i for i, r in dark if (r[2] is not None and r[3] is not None) or (r[2] is None and r[3] is not None and 0.05 < r[3] < 0.95) or (r[3] is None and r[2] is not None and r[2] < 0.95)]
print("dark rungs with an informative quote (two-sided, or one-sided price strictly inside 0.05..0.95):", len(informative), "of", len(dark))
by = collections.Counter(ser(i) for i in informative)
print("informative dark rungs per series:", dict(sorted(by.items())))
print("uninformative dark rungs (ask-only <=0.05, bid-only >=0.95, ask-only >=0.95, no quote):", len(dark) - len(informative))
fz = os.path.getsize(os.path.join(D, "snaps", frames[-1][1], frames[-1][2][0] and sorted(os.listdir(os.path.join(D, "snaps", frames[-1][1])))[-1]))
print(f"last frame: {len(frames[-1][2])} rows, {fz} bytes gz = {fz / len(frames[-1][2]):.0f} B/row; +{len(dark)} rows/frame = +{len(dark) * fz / len(frames[-1][2]) / 1024:.1f} KiB/frame, +{len(dark) * fz / len(frames[-1][2]) * 48 / 1024:.0f} KiB/day (48 frames), x7 retention days = {len(dark) * fz / len(frames[-1][2]) * 48 * 7 / 1048576:.2f} MiB")
nonres = [(i, r) for e in CONNECTOR.values() for i, r in e["m"].items() if ser(i) not in RES]
tsb = [i for i, r in nonres if r[2] is not None and r[3] is not None and 0.03 <= (r[2] + r[3]) / 2 <= 0.97]
print("episode-slot demand: two-sided, mid in [0.03,0.97] rungs of NON-reserved scope series (close<01-03):", len(tsb), "| of them already in an episode step in last 48h:", len([i for i in tsb if ep[i] > 0]))
print("recorder now (health/ticks rs field): targets=180 fetched=180 deadline_skipped=0 errors=4 fetch_ms 73.7-85.2 s (last two slow ticks; recorder_gate: NOT YET, 2 of 8 slow ticks carry stats)")
rs = [json.loads(l).get("rs") for l in open(os.path.join(D, "ticks.jsonl"))]
print("rs rows:", [x for x in rs if x])
print("\n== 4. code lines (found by text search at run time) ==")
def find(path, needle):
    for n, l in enumerate(open(os.path.join(ROOT, path)), 1):
        if needle in l:
            return f"{path}:{n}: {l.strip()[:150]}"
for path, needle in (("engine/runner.py", "comp = _compact(snap)"), ("engine/runner.py", "(m.get(\"vol24\") or 0) > 0 or m[\"id\"] in keep_ids"),
                     ("engine/runner.py", "keep_ids = {split_token"), ("engine/runner.py", "if record and is_slow:"), ("engine/runner.py", "if not m.get(\"stale\")]}"),
                     ("engine/adapters/kalshi.py", "if n[\"yb\"] is None and n[\"ya\"] is None and t not in need:"), ("engine/adapters/kalshi.py", "keep = t in need or t in priority"),
                     ("engine/adapters/kalshi.py", "if ranked >= u[\"max_markets\"]"),
                     ("engine/fetch.py", "def reserved_series"), ("engine/fetch.py", "def plan_recorder"), ("engine/fetch.py", "DEFAULT_RESERVE_PODS ="), ("engine/fetch.py", "rc.get(\"reserve_pods\", DEFAULT_RESERVE_PODS)"),
                     ("engine/fetch.py", "def rung_ok"), ("engine/fetch.py", "lo = float((cfg.get(\"recorder\")"), ("engine/recorder.py", "chosen = recorder_targets(markets, cfg, first)"),
                     ("engine/store.py", "def prune_snapshots")):
    print(find(path, needle))
print("config/fund.json: recorder.max_markets=%s reserve_max=%s reserve_min_mid=%s reserve_pods=%s tick.snapshot_retention_days=%s universe.min_vol24=%s universe.max_markets=%s" % (
    CFG["recorder"]["max_markets"], CFG["recorder"]["reserve_max"], CFG["recorder"]["reserve_min_mid"], CFG["recorder"]["reserve_pods"], CFG["tick"]["snapshot_retention_days"], CFG["universe"]["min_vol24"], CFG["universe"]["max_markets"]))

# ---- 10. subtotal for the P5 charter series only (config universe.series_by_pod.P5) and event classes
print("\n== 10. P5-charter series only (22 in config) vs the extra related series queried ==")
for name, sel in (("P5 charter", lambda s: s in P5), ("extra (KXWTIDIRY, AAAGAS MAX/MIN, DIESEL MAXY/MINY, NGAS MAX/MIN, GOLDDIRY)", lambda s: s not in P5)):
    rungs = [i for e in CONNECTOR.values() for i in e["m"] if sel(ser(i))]
    z = [i for i in rungs if framed48[i] == 0]
    st = [i for i in rungs if framed48[i] >= 0.5 * len(frames48)]
    fl = [i for i in rungs if 0 < framed48[i] < 0.5 * len(frames48)]
    print(f"{name}: open rungs {len(rungs)} | stable {len(st)} | flicker {len(fl)} | zero-frame-48h {len(z)} | in neither frames nor episodes: {len([i for i in z if ep[i] == 0])}")
print("\nevent classes (rungs with any frame in last 48h / open rungs): scorable >=80% and >=3 stable; partial 30-80%; lost <30%")
for ev, e in sorted(CONNECTOR.items(), key=lambda kv: min(r[0] for r in kv[1]["m"].values())):
    m = e["m"]; n = len(m); a = len([i for i in m if framed48[i] > 0]); stb = len([i for i in m if framed48[i] >= 0.5 * len(frames48)])
    cl = "SCORABLE" if a / n >= 0.8 and stb >= 3 else ("PARTIAL" if a / n >= 0.3 else "LOST")
    print(f"{cl:9}{ev.ljust(32)} {a}/{n} any-frame, {stb} stable")
