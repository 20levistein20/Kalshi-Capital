"""STORAGE-306 step 1: extract the NWS hourly-forecast history that the engine's ctx.ext carried (data/cache/ext.json) from the
`data` branch history into a small file. READ-ONLY on the ledger: the caller makes a blobless clone OUTSIDE the repo
  git clone --bare --single-branch --branch data --depth 400 --filter=blob:none <origin> <clone>
and passes it in. Every 3rd commit is read (134 of 400 commits, 2026-12-20T16:45Z to 2026-12-22T07:20Z).
Usage: python3 -I research/notes/storage_306_extract_nws.py <clone> research/notes/storage_306_nws_hdd_series.json
Per NWS update (unique generatedAt per city): HDD65 of each local calendar day with >= 22 hourly points (daily mean of hourly temps).
Nothing here looks at prices."""
import json, subprocess, sys, collections
clone, out = sys.argv[1], sys.argv[2]
log = subprocess.run(["git","-C",clone,"log","--format=%H %cI","data"],capture_output=True,text=True,check=True).stdout.split("\n")
rows = [l.split() for l in log if l.strip()]
rows = rows[::3]
seen = {}
n_ok = 0
for sha, ci in rows:
    r = subprocess.run(["git","-C",clone,"show",f"{sha}:cache/ext.json"],capture_output=True,text=True)
    if r.returncode: continue
    d = json.loads(r.stdout); n_ok += 1
    for city in ("nws_nyc","nws_chi"):
        pr = d[city]["data"]["properties"]
        key = (city, pr["generatedAt"])
        if key in seen: 
            seen[key]["seen_last"] = ci; continue
        days = collections.defaultdict(list)
        for p in pr["periods"]:
            t = p["temperature"]
            if p.get("temperatureUnit") == "C": t = t*9/5+32
            days[p["startTime"][:10]].append(t)
        hdd = {day: round(max(0.0, 65 - sum(v)/len(v)),3) for day, v in days.items() if len(v) >= 22}
        seen[key] = {"city": city, "generatedAt": pr["generatedAt"], "updateTime": pr["updateTime"], "first_seen_commit": ci, "seen_last": ci, "hdd": hdd}
res = sorted(seen.values(), key=lambda x: (x["city"], x["generatedAt"]))
json.dump(res, open(out,"w"), indent=0)
print("commits read ok", n_ok, "unique (city, generatedAt) updates", len(res))
for c in ("nws_nyc","nws_chi"):
    g = [x for x in res if x["city"]==c]
    print(c, len(g), g[0]["generatedAt"], g[-1]["generatedAt"])
