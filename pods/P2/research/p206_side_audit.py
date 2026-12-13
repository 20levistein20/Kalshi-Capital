"""P2-06 warm/cold shoulder audit (CRO P4-06 lesson, WEATHER-009 sign table). Read-only on the ledger.
Every P2-06-eligible shoulder quote (KXHIGH ladder, >=6 legs, 25 h < close <= 3 d, YES ask 13-18c, share < 20%),
labelled WARM or COLD by bucket centre vs the ladder-normalised mean, with the Kalshi result.
Results: data/meta/settled.json, else pods/P2/research/p206_results_extra.json (public get_market, hand-copied).
Results hand-copied from public get_market 2026-12-13 07:10Z (status finalized; CHI 12-12 B53.5 closed, result empty, left out).
The NWS veto cannot be replayed (compact snaps carry no ext). Instead, per shoulder: the model shift d (mu = ladder mean + d,
sigma_f 3.0, P2-06's own Normal) at which the veto first lets the quote through, scanning |d| up to 8F. "need" = the
smallest such |d| and its sign; COLD-needed = the veto passes only if the model sits colder than the ladder."""
import glob, gzip, json, math, collections, os
R = "/home/claude/kalshi-capital"
SER = {"KXHIGHAUS", "KXHIGHCHI", "KXHIGHDEN", "KXHIGHLAX", "KXHIGHMIA", "KXHIGHNY", "KXHIGHPHIL"}
settled = {k: v[0] for k, v in json.load(open(f"{R}/data/meta/settled.json")).items()}
xp = f"{R}/pods/P2/research/p206_results_extra.json"
extra = json.load(open(xp)) if os.path.exists(xp) else {}
ncdf = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
def edges(s):
    t, f, c = s.get("type"), s.get("floor"), s.get("cap")
    if t == "between": return f - 0.5, c + 0.5
    if t == "greater": return f + 0.5, None
    if t == "less": return None, c - 0.5
first = {}   # market id -> first eligible sighting
for fp in sorted(glob.glob(f"{R}/data/snaps/*/*.json.gz")):
    s = json.load(gzip.open(fp)); now = s["ts"]; lad = collections.defaultdict(list)
    for m in s["markets"]:
        if m.get("cat") == "weather" and m.get("series") in SER and m.get("event") and m.get("strike"):
            lad[m["event"]].append(m)
    for ev, ms in lad.items():
        close = min(m.get("close") or 0 for m in ms)
        if len(ms) < 6 or now >= close - 25 * 3600 or close - now > 3 * 86400: continue
        if any(edges(m["strike"]) is None for m in ms): continue
        raw = [((m.get("yb") or 0) + (m["ya"] if m.get("ya") is not None else 1)) / 2 for m in ms]
        tot = sum(raw)
        cen = []
        for m in ms:
            lo, hi = edges(m["strike"]); cen.append((lo + hi) / 2 if lo is not None and hi is not None else (hi - 1 if lo is None else lo + 1))
        mean = sum(c * r for c, r in zip(cen, raw)) / tot
        for m, r, c in zip(ms, raw, cen):
            ya = m.get("ya")
            if ya is None or m.get("yb") is None or r / tot >= 0.20 or not (0.13 - 1e-9 <= ya <= 0.18 + 1e-9): continue
            if m["id"] in first: continue
            lo, hi = edges(m["strike"])
            pn = lambda mu: (1.0 if hi is None else ncdf((hi - mu) / 3.0)) - (0.0 if lo is None else ncdf((lo - mu) / 3.0))
            need = next((d for k in range(0, 81) for d in (k / 10, -k / 10) if pn(mean + d) <= ya), None)
            first[m["id"]] = dict(ts=now, ev=ev, ya=ya, side="WARM" if c > mean else "COLD", dist=round(c - mean, 1),
                                  tail=m["strike"]["type"] != "between", need=need, veto=pn(mean - 1.32 + 1.0) > ya,
                                  res=settled.get(m["id"], extra.get(m["id"])))
rows = list(first.values())
print("eligible distinct shoulders", len(rows), "ladders", len({r["ev"] for r in rows}),
      "unresolved", sorted(k for k, r in first.items() if r["res"] is None))
for lab, sel in [("ALL", lambda r: True), ("veto passes @WX009 mean", lambda r: not r["veto"])]:
    for side in ("WARM", "COLD"):
        rs = [r for r in rows if r["side"] == side and sel(r)]; d = [r for r in rs if r["res"] is not None]
        if not rs: continue
        won = sum(r["res"] for r in d); ask = sum(r["ya"] for r in d)
        pnl = sum(r["ya"] - r["res"] for r in d)   # NO bought at 1-ya pays 1-res
        print(f"{lab:22s} {side}: n {len(rs):3d} decided {len(d):3d} YES won {won:.0f} (ask-implied {ask:.2f}) "
              f"NO pnl/ct {100 * pnl / max(1, len(d)):+.1f}c  vetoed share {sum(r['veto'] for r in rs)}/{len(rs)}")
for k, r in sorted(first.items(), key=lambda kv: kv[1]["ts"]):
    if r["res"] == 1.0: print("  YES won:", k, r["side"], "dist", r["dist"], "ya", r["ya"], "veto~", r["veto"])
print("veto pass needs (side, sign of d, |d|):")
for side in ("WARM", "COLD"):
    rs = [r for r in rows if r["side"] == side]
    print(f"  {side}: model colder than ladder {sum(1 for r in rs if r['need'] is not None and r['need'] < 0)}, warmer "
          f"{sum(1 for r in rs if r['need'] is not None and r['need'] > 0)}, never {sum(1 for r in rs if r['need'] is None)}; "
          f"|d| median {sorted(abs(r['need']) for r in rs if r['need'] is not None)[len(rs) // 2] if rs else None}")
