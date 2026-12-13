#!/usr/bin/env python3
"""P4-09 audit: is the NWS short-lead hourly forecast a usable pre-dawn FLOOR, and did the obs feed the bot
already held contradict it? Leak-free: every forecast is the one archived in a `data` commit at or before the
moment it is scored; the realised pre-dawn max comes from obs timestamped inside [00, 07) LST.

Usage (needs a scratch bare clone of the `data` branch):
  git init --bare $S/databare && git -C $S/databare remote add origin <repo url>
  git -C $S/databare fetch --shallow-since="2026-12-08 20:00" origin data:refs/heads/data
  python3 pods/P4/research/predawn_floor_cal.py $S/databare

Per city-day (LST midnight b0) and per archived forecast fetched in the bot's window [b0-6h, b0+6h):
  fc_floor = max(fc hours in [b0, b0+7h) with t >= now-1h and t-now <= 8h) - bias 1F   (exactly P4-09 m1)
  obs_floor = max observed temp (5-min METAR, degF) in [b0, b0+7h)                      (what settlement sees)
  z = (obs_floor - fc_floor) / 2.5   -> under the bot's model P(z < -1) = 0.159.
Also: latest obs at fetch time (<= 75 min old) minus the forecast for that obs's hour (the obs check m1 lacks).
"""
import json
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone

H = 3600.0
CITIES = {"nyc": -5, "chi": -6, "mia": -5, "aus": -6, "den": -7, "lax": -8, "phl": -5}
SIG, BIAS, GAP = 2.5, 1.0, 1.0


def iso(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def hourly(data):
    out = []
    for q in ((data or {}).get("properties") or {}).get("periods") or []:
        t, v = iso(q.get("startTime")), q.get("temperature")
        if isinstance(v, dict):
            v = v.get("value")
            v = None if v is None else v * 9 / 5 + 32
        if t is not None and v is not None:
            out.append((t, float(v)))
    return out


def obs_list(data):
    out = []
    for f in (data or {}).get("features") or []:
        p = f.get("properties") or {}
        t, v = iso(p.get("timestamp")), (p.get("temperature") or {}).get("value")
        if t is not None and v is not None:
            out.append((t, v * 9 / 5 + 32))
    return out


def main(bare):
    revs = subprocess.run(["git", "-C", bare, "log", "--reverse", "--format=%H", "data"],
                          capture_output=True, text=True, check=True).stdout.split()
    inp = "".join(f"{r}:cache/ext.json\n" for r in revs).encode()
    raw = subprocess.run(["git", "-C", bare, "cat-file", "--batch"], input=inp, capture_output=True, check=True).stdout
    fcs = defaultdict(dict)   # city -> fetch ts -> hourly
    obs = defaultdict(dict)   # city -> obs ts -> degF
    i = 0
    while i < len(raw):
        nl = raw.index(b"\n", i)
        hdr = raw[i:nl].split()
        if len(hdr) < 3 or hdr[1] != b"blob":
            i = nl + 1
            continue
        n = int(hdr[2])
        body = raw[nl + 1:nl + 1 + n]
        i = nl + 1 + n + 1
        try:
            ext = json.loads(body)
        except ValueError:
            continue
        for c in CITIES:
            f, o = ext.get(f"nws_{c}") or {}, ext.get(f"obs_{c}") or {}
            if f.get("ts") and f.get("data"):
                fcs[c][f["ts"]] = hourly(f["data"])
            for t, v in obs_list(o.get("data")):
                obs[c][t] = v
    rows = []
    for c, off in CITIES.items():
        ots = sorted(obs[c].items())
        if not ots:
            continue
        d0 = int((ots[0][0] + off * H) // 86400) + 1
        d1 = int((ots[-1][0] + off * H) // 86400)
        for d in range(d0, d1 + 1):
            b0 = d * 86400.0 - off * H
            pre = [v for t, v in ots if b0 <= t < b0 + 7 * H]
            span = [t for t, v in ots if b0 <= t < b0 + 7 * H]
            if len(pre) < 20 or span[0] - b0 > 1200 or b0 + 7 * H - span[-1] > 1800:
                continue   # obs coverage of the pre-dawn window must be near-complete
            ofl = max(pre)
            for ft, hrs in sorted(fcs[c].items()):
                if not (b0 - 6 * H <= ft < b0 + 6 * H):
                    continue
                day = [v for t, v in hrs if b0 + 7 * H <= t < b0 + 19 * H]
                night = [v for t, v in hrs if b0 <= t < b0 + 86400 and (t < b0 + 7 * H or t >= b0 + 19 * H)]
                flag = len(day) >= 10 and bool(night) and max(night) >= max(day) - GAP
                near = [v for t, v in hrs if b0 <= t < b0 + 7 * H and t >= ft - H and t - ft <= 8 * H]
                if not near:
                    continue
                ffl = max(near) - BIAS
                last = [(t, v) for t, v in ots if ft - 75 * 60 <= t <= ft]
                chk = None
                if last:
                    lt, lv = last[-1]
                    fh = [v for t, v in hrs if t <= lt < t + H]
                    chk = lv - fh[0] if fh else None
                rows.append(dict(city=c, day=datetime.fromtimestamp(b0 - off * H, timezone.utc).strftime("%m-%d"),
                                 lead_h=round((b0 - ft) / H, 1), flag=flag, fc_floor=ffl, obs_floor=ofl,
                                 z=(ofl - ffl) / SIG, obs_minus_fc_now=chk))
    return rows


def summarize(rows):
    def stats(rs, lab):
        if not rs:
            print(f"{lab}: n=0")
            return
        zs = [r["z"] for r in rs]
        cd = len({(r['city'], r['day']) for r in rs})
        below = sum(z < -1 for z in zs) / len(zs)
        mean = sum(zs) / len(zs)
        print(f"{lab}: frames {len(rs)} city-days {cd}  mean z {mean:+.2f} (err {mean * SIG:+.2f}F)  "
              f"P(z<-1) {below:.2f} vs model 0.16")
    stats(rows, "all frames")
    stats([r for r in rows if r["flag"]], "window-day frames (bot's flag)")
    for r in rows:
        r["_cd"] = (r["city"], r["day"])
    # per city-day, the frame the bot would act on first (earliest in window)
    first = {}
    for r in sorted(rows, key=lambda r: -r["lead_h"]):
        first.setdefault(r["_cd"], r)
    print("\nper city-day, earliest frame in the bot window (lead = hours before LST midnight):")
    for k, r in sorted(first.items()):
        chk = "" if r["obs_minus_fc_now"] is None else f"{r['obs_minus_fc_now']:+.1f}"
        print(f"  {r['city']} {r['day']} lead {r['lead_h']:+5.1f} flag {int(r['flag'])} fc_floor {r['fc_floor']:5.1f} "
              f"obs_floor {r['obs_floor']:5.1f} z {r['z']:+.2f} obs-fc(now) {chk}")
    ok = [r for r in rows if r["flag"] and r["obs_minus_fc_now"] is not None]
    if ok:
        bad = [r for r in ok if r["obs_minus_fc_now"] <= -2]
        print(f"\nwindow-day frames with a fresh obs: {len(ok)}; obs >= 2F below the forecast for its hour: {len(bad)}; "
              f"of those, obs_floor < fc_floor: {sum(r['obs_floor'] < r['fc_floor'] for r in bad)}")
        good = [r for r in ok if r["obs_minus_fc_now"] > -2]
        print(f"  the rest: {len(good)}; obs_floor < fc_floor: {sum(r['obs_floor'] < r['fc_floor'] for r in good)}")


if __name__ == "__main__":
    rs = main(sys.argv[1])
    summarize(rs)
