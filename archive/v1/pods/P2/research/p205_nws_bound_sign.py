"""P2-05 NWS sanity-bound sign audit (WEATHER-009 / CRO P4-06 + P4-09 lessons). Read-only on the ledger.

Question (pre-registered in NOTES 2026-12-13 07:25Z): P2-05 (p2_wx_ladder) skips a bucket when its ladder fair is more
than nws_gap (25pp) from a Normal(NWS hourly max, 3F) bucket probability. NWS highs run ~1.5F cold (WEATHER-009),
so does the bound skip one side of the ladder (warm buckets) more than the other, per station? A one-sided skip
would turn a two-sided maker into a side-picker on exactly the model's error.

Method: every compact snap in data/snaps; per KXHIGH city ladder, P2-05's own eligibility (full ladder, fee-free,
before its obs-day cutoff, in-band fair 20-70c, spread >= 2c) using the strategy module's own helpers; the NWS
frame = the newest archived cache/ext.json nws_<city> frame fetched at or before the snap (git history of the data
branch; no look-ahead). Each eligible bucket-sighting is labelled WARM/COLD by bucket centre vs the ladder-normalised
mean, and PASS/SKIP by P2-05's own bound. Also per station: model max - ladder mean (the input the bound compares).
Content age (updateTime vs fetch) is reported as the P4-09 lesson asks.

Usage: python3 pods/P2/research/p205_nws_bound_sign.py <bare clone of the data branch>
"""
import collections, glob, gzip, json, subprocess, sys, os
R = os.path.dirname(os.path.abspath(__file__)).rsplit("/pods/", 1)[0]
sys.path.insert(0, R)
from engine.sdk import norm_cdf
from strategies.p2_maker import p2_wx_ladder as W

P = W.WeatherLadderMaker.PARAMS
CITY = {k: v.split("_")[1] for k, v in W.NWS_KEY.items()}


def frames(bare):
    revs = subprocess.run(["git", "-C", bare, "log", "--reverse", "--format=%H", "data"], capture_output=True,
                          text=True, check=True).stdout.split()
    raw = subprocess.run(["git", "-C", bare, "cat-file", "--batch"], input="".join(f"{r}:cache/ext.json\n" for r in revs).encode(),
                         capture_output=True, check=True).stdout
    out, i = collections.defaultdict(dict), 0
    while i < len(raw):
        nl = raw.index(b"\n", i); hdr = raw[i:nl].split()
        if len(hdr) < 3 or hdr[1] != b"blob":
            i = nl + 1; continue
        n = int(hdr[2]); body = raw[nl + 1:nl + 1 + n]; i = nl + 2 + n
        try:
            ext = json.loads(body)
        except ValueError:
            continue
        for c in set(CITY.values()):
            f = ext.get(f"nws_{c}") or {}
            if f.get("ts") and f.get("data"):
                out[c][f["ts"]] = f["data"]
    return {c: sorted(v.items()) for c, v in out.items()}


def nws_max(data, date):
    t = [float(p["temperature"]) for p in ((data.get("properties") or {}).get("periods") or [])
         if isinstance(p.get("startTime"), str) and p["startTime"][:10] == date and isinstance(p.get("temperature"), (int, float))]
    return max(t) if len(t) >= 6 else None


def age_h(data, ts):
    u = (data.get("properties") or {}).get("updateTime") or ""
    try:
        from datetime import datetime
        return (ts - datetime.fromisoformat(u.replace("Z", "+00:00")).timestamp()) / 3600
    except ValueError:
        return None


class M:   # attribute view of a compact snap market, for W.side_px
    def __init__(s, d): s.__dict__.update(d)
    def __getattr__(s, k): return None   # compact snaps omit null fields


def main(bare):
    fr = frames(bare)
    rows, ages, seen_ev = [], collections.defaultdict(list), set()
    for fp in sorted(glob.glob(f"{R}/data/snaps/*/*.json.gz")):
        s = json.load(gzip.open(fp)); now = s["ts"]; lad = collections.defaultdict(list)
        for d in s["markets"]:
            if d.get("cat") == "weather" and d.get("series") in P["series"] and d.get("event"):
                lad[d["event"]].append(M(d))
        for ev, ms in sorted(lad.items()):
            if len(ms) < P["min_legs"] or any((m.yb is None and m.ya is None) or not m.strike or (m.fee or [0, 0, 0])[2] for m in ms):
                continue
            rng = [W.bucket_range(m.strike) for m in ms]
            if any(r is None for r in rng):
                continue
            o = sorted(range(len(ms)), key=lambda i: rng[i][0] if rng[i][0] is not None else -1e9)
            ms, rng = [ms[i] for i in o], [rng[i] for i in o]
            date = W.obs_date(ev.split(":", 1)[-1]) or W.obs_date(ev)
            close = min(m.close or 0 for m in ms)
            if date is None or not close:
                continue
            off = ((int(close // 3600) % 24) - 1) % 24
            if now >= min(W.day_ts(date) + (P["obs_start_local_h"] + off) * 3600.0, close - 3600.0):
                continue
            mids = []
            for m in ms:
                b = W.side_px(m.yb, m.ybs or 0.0, None, P["min_level"]); a = W.side_px(m.ya, m.yas or 0.0, None, P["min_level"])
                if b is not None and a is not None and (m.ybs or 0) + (m.yas or 0) > 0:
                    mids.append((b * m.yas + a * m.ybs) / (m.ybs + m.yas))
                else:
                    mids.append(((m.yb or 0.0) + (m.ya if m.ya is not None else 1.0)) / 2.0)
            tot = sum(mids)
            if not (P["sum_ok"][0] <= tot <= P["sum_ok"][1]):
                continue
            fair = [x / tot for x in mids]
            cen = [(lo + hi) / 2 if lo is not None and hi is not None else (hi - 1 if lo is None else lo + 1) for lo, hi in rng]
            mean = sum(c * f for c, f in zip(cen, fair))
            city = CITY[ms[0].series]
            fs = [d for t, d in fr.get(city, []) if t <= now]
            if not fs:
                continue
            fts = max(t for t, d in fr[city] if t <= now)
            tmax = nws_max(fs[-1], date)
            if tmax is None:
                continue
            if (ev, fts) not in seen_ev:
                seen_ev.add((ev, fts)); a = age_h(fs[-1], fts)
                if a is not None: ages[city].append(a)
            for i, m in enumerate(ms):
                f = fair[i]
                if m.yb is None or m.ya is None or not (P["band"][0] <= f <= P["band"][1]) or m.ya - m.yb < P["min_spread"] - 1e-9:
                    continue
                lo, hi = rng[i]
                pa = 1.0 if lo is None else 1.0 - norm_cdf((lo - tmax) / P["nws_sd"])
                pb = 0.0 if hi is None else 1.0 - norm_cdf((hi - tmax) / P["nws_sd"])
                rows.append(dict(f=f, city=city, ev=ev, id=m.id, ts=now, side="WARM" if cen[i] > mean else "COLD",
                                 gap=f - (pa - pb), skip=abs(f - (pa - pb)) > P["nws_gap"], d=tmax - mean))
    print(f"eligible bucket-sightings {len(rows)}, distinct buckets {len({r['id'] for r in rows})}, "
          f"ladders {len({r['ev'] for r in rows})}, snaps {len(glob.glob(f'{R}/data/snaps/*/*.json.gz'))}")
    print("city  n_sight  model-ladder mean F (ladder-level)  WARM skip/n   COLD skip/n   max|gap|  nws content age h (med, max)")
    for c in sorted({r["city"] for r in rows}):
        rs = [r for r in rows if r["city"] == c]
        ds = {r["ev"]: r["d"] for r in rs}
        w = [r for r in rs if r["side"] == "WARM"]; k = [r for r in rs if r["side"] == "COLD"]
        a = sorted(ages[c])
        print(f"{c:4s}  {len(rs):6d}  {sum(ds.values()) / len(ds):+6.2f} over {len(ds):2d} ladders            "
              f"{sum(r['skip'] for r in w):3d}/{len(w):<4d}     {sum(r['skip'] for r in k):3d}/{len(k):<4d}     "
              f"{max(abs(r['gap']) for r in rs):.3f}    {a[len(a) // 2] if a else float('nan'):.1f}, {a[-1] if a else float('nan'):.1f}")
    sk = [r for r in rows if r["skip"]]
    print(f"ALL skips {len(sk)}/{len(rows)}; WARM {sum(r['side'] == 'WARM' for r in sk)}, COLD {sum(r['side'] == 'COLD' for r in sk)}")
    st = [r for r in sk if r["f"] > 0.5112]
    print(f"structural skips (fair > 0.511 = max Normal(sd 3) mass on a 2F bucket, skipped whatever the model says): {len(st)}/{len(sk)}; "
          f"model-driven skips: WARM {sum(r['side'] == 'WARM' for r in sk if r['f'] <= 0.5112)}, COLD {sum(r['side'] == 'COLD' for r in sk if r['f'] <= 0.5112)}")
    for c in sorted({r["city"] for r in rows}):
        m = [r for r in sk if r["city"] == c and r["f"] <= 0.5112]
        print(f"  {c}: model-driven skips WARM {sum(r['side'] == 'WARM' for r in m)}, COLD {sum(r['side'] == 'COLD' for r in m)}")
    for r in sorted(sk, key=lambda r: r["ts"])[:40]:
        print("  skip", r["id"], r["side"], f"gap {r['gap']:+.3f} model-ladder {r['d']:+.1f}F")


if __name__ == "__main__":
    main(sys.argv[1])
