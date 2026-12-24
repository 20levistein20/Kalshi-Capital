"""P8 note: hazard-curve (term-structure) coherence of the KXHORMUZNORM-26MAR17 deadline ladder.
Stdlib only; run: python3 -I research/notes/p8-hormuz-norm-hazard-2026-12-24.py
Reads only data/snaps/2026-12-24 (newest frame). Writes nothing.
Deadline of rung = 00:00 ET on the date in the ticker suffix B27MMDD01 -> 20YY-MM-01 ("before <deadline> (ET)").
Time origin of the first interval = frame timestamp (the ladder is unresolved, so no rung has fired up to now).
"""
import gzip, json, glob, math, os, datetime as dt
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
frames = sorted(glob.glob(os.path.join(ROOT, "data/snaps/2026-12-24/*.json.gz")))
fn = frames[-1]
d = json.load(gzip.open(fn))
ts = d["ts"]
UTC = dt.timezone.utc
print("frame:", os.path.relpath(fn, ROOT), "ts", dt.datetime.fromtimestamp(ts, UTC).isoformat())
ET = ZoneInfo("America/New_York")
rows = []
for m in d["markets"]:
    i = m.get("id", "")
    if not i.startswith("K:KXHORMUZNORM-26MAR17-B"):
        continue
    s = i.rsplit("-B", 1)[1]            # 270101
    yy, mm = int(s[:2]), int(s[2:4])
    dl = dt.datetime(2000 + yy, mm, 1, tzinfo=ET).astimezone(UTC)
    rows.append(dict(id=i[-8:], dl=dl, close=dt.datetime.fromtimestamp(m["close"], UTC),
                     yb=m.get("yb"), ya=m.get("ya"), ybs=m.get("ybs"), yas=m.get("yas"),
                     last=m.get("last"), vol24=m.get("vol24"), oi=m.get("oi"), fee=m.get("fee"), status=m.get("status")))
rows.sort(key=lambda r: r["dl"])
print("rungs:", len(rows), " total OI %.0f" % sum(r["oi"] or 0 for r in rows))
print()
print("%-8s %-10s %-16s %6s %6s %9s %9s %6s %7s %10s" % ("rung", "deadline", "close_time", "yb", "ya", "ybs", "yas", "last", "vol24", "oi"))
for r in rows:
    print("%-8s %-10s %-16s %6.3f %6.3f %9.1f %9.1f %6.3f %7.1f %10.0f" % (
        r["id"], r["dl"].date(), r["close"].strftime("%Y-%m-%d %H:%M"), r["yb"], r["ya"], r["ybs"], r["yas"], r["last"], r["vol24"], r["oi"]))

DAY = 86400.0
MONTH = 30.4375
now = dt.datetime.fromtimestamp(ts, UTC)

def hz(F0, F1):
    return (F1 - F0) / (1 - F0) if F0 < 1 else float("nan")

print("\nHazard between consecutive deadlines (mid CDF; lo/hi use bid/ask: lo = F_i bid vs F_{i-1} ask, hi = F_i ask vs F_{i-1} bid)")
print("h = (F_i-F_{i-1})/(1-F_{i-1}); h_m = 1-(1-h)^(30.4375/gap_days) = per-30.4-day-month equivalent")
print("%-8s %6s %7s %7s %7s %8s %8s %8s %8s %6s" % ("rung", "mid", "gapdays", "h", "h_m", "h_m_lo", "h_m_hi", "ratio", "flag", ""))
prev_t = now; prevmid = 0.0; prevb = 0.0; preva = 0.0; prev_hm = None
out = []
for r in rows:
    mid = (r["yb"] + r["ya"]) / 2
    gap = (r["dl"] - prev_t).total_seconds() / DAY
    h = hz(prevmid, mid)
    def pm(h_): return 1 - (1 - max(h_, 0)) ** (MONTH / gap)
    hm = pm(h)
    lo = pm(hz(preva, r["yb"])) if r["yb"] > preva else 0.0
    hi = pm(hz(prevb, r["ya"]))
    ratio = (hm / prev_hm) if (prev_hm and prev_hm > 0) else float("nan")
    flag = ""
    if h < -1e-12: flag = "NONMONO"
    elif prev_hm and prev_hm > 0 and (ratio > 2 or ratio < 0.5):
        # is it distinguishable from quote noise? interval non-overlap with previous interval
        flag = "JUMP" + ("" if (lo > out[-1][6] or hi < out[-1][5]) else "(in-spread)")
    out.append((r["id"], mid, gap, h, hm, lo, hi))
    print("%-8s %6.4f %7.1f %7.4f %8.4f %8.4f %8.4f %8.2f %s" % (r["id"], mid, gap, h, hm, lo, hi, ratio, flag))
    prev_t, prevmid, prevb, preva, prev_hm = r["dl"], mid, r["yb"], r["ya"], hm

# first interval re-based: hazard per month needs the first gap (frame -> 2027-01-01)
print("\nNote: first rung gap is frame time -> deadline (%.1f days), not since issuance." % ((rows[0]['dl'] - now).total_seconds() / DAY))
print("Note: deadlines are NOT equal months; Sep-27 -> Nov-27 is two months (no Oct rung), Jan-28 -> Jul-28 is 6 months, Jul-28 -> Jan-29 is 12 months.")
print("Rungs with thin displayed size on either side (< 100 lots):", [r["id"] for r in rows if min(r["ybs"] or 0, r["yas"] or 0) < 100])

# Edge arithmetic for the nearest two rungs (no model probability available: see note) -> breakeven fair values
def fee(C, P):
    return math.ceil(round(0.07 * C * P * (1 - P) * 100, 9)) / 100.0   # dollars, ceil to cent; maker fee 0 (fee ['k',1.0,0])
print("\nBreak-even fair P(YES) for a TAKER entry at displayed top of book (fee ceil(0.07*C*P*(1-P)) to cent, total $ then per contract)")
for r in rows[:2]:
    ya, yb = r["ya"], r["yb"]; na = round(1 - yb, 3)
    for side, px, size in (("buy YES @ya", ya, r["yas"]), ("buy NO  @na", na, r["ybs"])):
        # sizes: YES ask size = yas; NO ask size (selling into YES bid) = ybs
        for C in (1, 100, int(size)):
            f = fee(C, px)
            cost = px + f / C
            if side.startswith("buy YES"):
                print("%s %s C=%7d px %.3f fee $%7.2f -> %.5f/ct: need fair P(YES) > %.5f" % (r["id"], side, C, px, f, f / C, cost))
            else:
                print("%s %s C=%7d px %.3f fee $%7.2f -> %.5f/ct: need fair P(YES) < %.5f" % (r["id"], side, C, px, f, f / C, 1 - cost))
